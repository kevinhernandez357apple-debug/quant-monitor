"""Replica contabile dei componenti G092/G093 con capitale segregato; scenario base-500."""
import argparse
import hashlib
from html import escape
import json
import math
import os
from pathlib import Path
import sqlite3
import tempfile

import numpy as np
from .funding_check import ROOT, checked_package, digest


IDS = ("G092-01-LF","G092-02-LF","G093-01-LF","G093-02-LF")
REFERENCE = ("G018-01-LF","G009-01-LF","G067-04-LF")


def equal(a,b):
    if not math.isclose(a,b,rel_tol=1e-11,abs_tol=2e-6):
        raise ArithmeticError(f"Importi o rendimenti discordanti: {a}, {b}")


def join_accounts(legs, capital):
    """Somma di conti eseguiti separatamente con lotti interi, flussi simultanei."""
    flows={}
    for a,b in zip(legs[0]["flows"],legs[1]["flows"],strict=True):
        if a[0]!=b[0]:
            raise ArithmeticError("Date di versamento discordanti")
        day=int(a[0]//86400)
        if day in flows:
            raise ArithmeticError("Più flussi nello stesso giorno")
        flows[day]=(a[1]+b[1],a[2]+b[2])
    from datetime import date
    epoch=date(1970,1,1)
    units=capital
    unit=1.
    annual={}
    peak=1.
    dd=0.
    year=None
    for a,b in zip(legs[0]["curve"],legs[1]["curve"],strict=True):
        if a[0]!=b[0]:
            raise ArithmeticError("Curve non sincronizzate")
        dt=date.fromisoformat(a[0])
        if year!=dt.year:
            year=dt.year
            start_unit=unit
        nav=a[1]+b[1]
        day=(dt-epoch).days
        if day in flows:
            flow,pre_nav=flows.pop(day)
            equal(flow,a[2]+b[2])
            units+=flow*units/pre_nav
        else:
            equal(a[2]+b[2],0)
        unit=nav/units
        peak=max(peak,unit)
        dd=max(dd,1-unit/peak)
        annual[str(year)]={"end_nav":nav,"twr":unit/start_unit-1}
    if flows:
        raise ArithmeticError("Flussi fuori dal calendario")
    for yr,row in annual.items():
        books=[l["annual"][yr] for l in legs]
        for key in ("start_nav","flows","profit","gross_market_pnl","liquidation_reserve_change","executions"):
            row[key]=sum(a[key] for a in books)
        row["costs"]={key:sum(a["costs"][key] for a in books) for key in books[0]["costs"]}
        equal(row["profit"],row["end_nav"]-row["start_nav"]-row["flows"])
    equal(math.prod(1+a["twr"] for a in annual.values()),unit)
    return {"final":nav,"twr":unit-1,"drawdown":dd,"annual":annual}


def atomic(path,contents):
    with tempfile.NamedTemporaryFile("w",dir=path.parent,delete=False,encoding="utf-8") as f:
        f.write(contents)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)


def compute(root):
    from contextlib import closing
    with closing(sqlite3.connect(f"file:{root/'queue.sqlite3'}?mode=ro",uri=True)) as db:
        records={}
        for alias in IDS+REFERENCE:
            rec=db.execute("SELECT id,artifact,version FROM jobs WHERE alias=? AND artifact IS NOT NULL ORDER BY rowid DESC LIMIT 1",(alias,)).fetchone()
            if not rec:
                raise RuntimeError("Risultato registrato ancora mancante: "+alias)
            path=Path(rec[1])
            records[alias]=(json.loads(path.read_text()),json.loads((root/"specs"/(rec[0]+".json")).read_text()),digest(path))
    freeze=records[IDS[0]][1]["freeze"]
    for alias,(res,spec,_) in records.items():
        if spec["id"]!=res["id"] or spec["freeze"]["version"]!=res["source_release"]:
            raise ValueError("Identità discordante: "+alias)
        if alias in IDS and spec["freeze"]!=freeze:
            raise ValueError("Confronto richiede un solo congelamento del lotto")
        for field in ("start","end","full_years","warmup_epoch"):
            if spec["freeze"][field]!=freeze[field]:
                raise ValueError("Periodi diversi: "+alias)
        if spec["freeze"]["inputs"][spec["freeze"]["grid"]]!=freeze["inputs"][freeze["grid"]]:
            raise ValueError("Feed diverso: "+alias)
    if digest(Path(freeze["grid"]))!=freeze["inputs"][freeze["grid"]]:
        raise ValueError("Prezzi diversi dal congelamento")
    runner,engine=checked_package(root/"versions"/freeze["version"],freeze)
    with np.load(freeze["grid"],allow_pickle=False) as raw:
        mask=raw["time"]>=freeze["warmup_epoch"]
        bars={k:raw[k][mask] for k in raw.files}
    plan=engine.prepare(bars,freeze["start"],freeze["end"])
    orders={}
    for alias in REFERENCE[:2]:
        res,spec,_=records[alias]
        orders[alias]=runner.build_orders(bars,spec["config"])
        payload=runner.json_bytes(sorted((int(t),v) for t,v in orders[alias].items()))
        if hashlib.sha256(payload).hexdigest()!=res["signal_digest"]:
            raise ArithmeticError("Sequenza diversa dal controllo congelato: "+alias)
    core="ORO-100-D1"
    orders[core]={t:dict(v,target=1.) for t,v in orders["G018-01-LF"].items()}

    cache={}
    def replay(alias,weight):
        key=(alias,weight)
        if key not in cache:
            prev=engine.INITIAL
            try:
                engine.INITIAL=10000*weight
                acct=engine._account(plan,orders[alias],500*weight,engine.SCENARIOS["base"],False)
                engine.audit_account(acct,plan,"base")
                cache[key]=acct
            finally:
                engine.INITIAL=prev
        return cache[key]

    full_core=replay(core,1.)
    for reference in REFERENCE[:2]:
        reproduced=replay(reference,1.)
        original=records[reference][0]["scenarios"]["base-500"]["strategy"]
        equal(reproduced["summary"]["final"],original["summary"]["final"])
        for y,row in original["annual"].items():
            equal(row["twr"],reproduced["annual"][y]["twr"])
    result=[]
    for alias in IDS:
        raw,spec,_=records[alias]
        actual=raw["scenarios"]["base-500"]
        cfg=spec["config"]
        first=core if cfg["card"]=="G092" else "G009-01-LF"
        tactical=1-cfg["params"]["core"] if first==core else cfg["params"]["reversion_weight"]
        labels=(first,"G018-01-LF")
        weights=(1-tactical,tactical)
        legs=[replay(name,w) for name,w in zip(labels,weights,strict=True)]
        segregated=join_accounts(legs,10000)
        full=[full_core if label==core else records[label][0]["scenarios"]["base-500"]["strategy"] for label in labels]
        annual={}
        for y,m in segregated["annual"].items():
            a=actual["strategy"]["annual"][y]; p=actual["pac"]["annual"][y]
            equal(m["flows"],a["flows"])
            pnl_delta=a["profit"]-m["profit"]
            market=a["gross_market_pnl"]-m["gross_market_pnl"]
            cost_diff={k:a["costs"][k]-m["costs"][k] for k in a["costs"]}
            reserve=a["liquidation_reserve_change"]-m["liquidation_reserve_change"]
            equal(pnl_delta,market-sum(cost_diff.values())-reserve)
            legs_view=[]
            for label,w,leg,whole in zip(labels,weights,legs,full,strict=True):
                started=leg["annual"][y]
                legs_view.append(dict(component=label,weight=w,start_nav=started["start_nav"],end_nav=started["end_nav"],
                    flows=started["flows"],profit=started["profit"],twr=started["twr"],
                    full_size_twr=whole["annual"][y]["twr"],full_size_end_nav=whole["annual"][y]["end_nav"]))
            annual[y]=dict(required=int(y) in freeze["full_years"],pooled=a,segregated=m,
                delta_twr_pp=100*(a["twr"]-m["twr"]),difference_end_usd=a["end_nav"]-m["end_nav"],
                delta_profit_usd=pnl_delta,gross_market_difference_usd=market,cost_difference_usd=cost_diff,
                liquidation_reserve_difference_usd=reserve,pac_end=p["end_nav"],pac_twr=p["twr"],components=legs_view)
        summary=actual["strategy"]["summary"]
        linear=sum(w*x["summary"]["final"] for w,x in zip(weights,full,strict=True))
        result.append(dict(config=alias,job=raw["id"],components=dict(zip(labels,weights,strict=True)),
            pooled_final=summary["final"],pooled_twr=summary["twr"],pooled_dd=summary["drawdown"],
            segregated_final=segregated["final"],segregated_twr=segregated["twr"],segregated_dd=segregated["drawdown"],
            segregated_difference_usd=summary["final"]-segregated["final"],weighted_standalone_finals=linear,
            arithmetic_difference_usd=summary["final"]-linear,annual=annual))
    return dict(release=freeze["version"],scenario="base-500",capital=10000,monthly=500,
        chart_source_sha256=freeze["inputs"][freeze["grid"]],required_years=freeze["full_years"],results=result,
        source_results_sha256={alias:record[2] for alias,record in records.items()},
        separate_component_ledger_replays=len(cache),core_comparison=dict(
            pure_daily=full_core["summary"]["final"],
            monthly_rebalance=records["G067-04-LF"][0]["scenarios"]["base-500"]["strategy"]["summary"]["final"],
            contribution_pac=records[IDS[0]][0]["scenarios"]["base-500"]["pac"]["summary"]["final"]))


def render(data):
    fmt=lambda x:f"{x:,.2f}".replace(",","X").replace(".",",").replace("X",".")
    sections=['<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Componenti G092 e G093</title><style>body{font:16px system-ui;max-width:1200px;padding:2rem;margin:auto;color:#182820}table{border-collapse:collapse;width:100%;margin:1rem 0 3rem}th,td{padding:.45rem;text-align:right;border-bottom:1px solid #bbb}th:first-child,td:first-child{text-align:left}p{max-width:850px}</style><main><h1>Come contribuiscono i componenti di G092 e G093</h1>',
      '<p>Scenario base con 10.000 USD iniziali e 500 USD mensili. Il conto di strategia aggrega i pesi dei segnali ed esegue un unico ordine netto. Il confronto segregato divide il capitale e ogni versamento nelle proporzioni iniziali ed esegue ciascun componente su un conto distinto con once intere. Fra i conti segregati i profitti non vengono trasferiti. Il loro TWR deriva dalla curva dei NAV sommati e dal NAV effettivo appena prima di ogni versamento.</p>',
      '<p>La differenza incorpora la riallocazione del capitale, gli effetti dei lotti minimi, la compensazione degli ordini, i costi e il finanziamento. Nel JSON la media ponderata dei saldi completi costituisce anche un controllo aritmetico separato. I costi e il profitto monetario sono riconciliati per ciascun anno.</p>',
      '<p>Il nucleo giornaliero usa le stesse date di G018. Il suo saldo a capitale pieno è '+fmt(data["core_comparison"]["pure_daily"])+' USD. G067 al 100% ribilancia mensilmente e termina a '+fmt(data["core_comparison"]["monthly_rebalance"])+' USD. Il PAC comune compra sui versamenti e termina a '+fmt(data["core_comparison"]["contribution_pac"])+' USD. Le cifre includono gli anni parziali.</p>']
    for row in data["results"]:
        sections.append('<h2>'+escape(row["config"])+'</h2><p>'+escape(" · ".join(k+" "+str(round(100*w))+"%" for k,w in row["components"].items()))+
            '</p><p>Conto unico '+fmt(row["pooled_final"])+' USD · segregato '+fmt(row["segregated_final"])+' USD · differenza '+fmt(row["segregated_difference_usd"])+' USD.</p>')
        sections.append('<table><thead><tr><th>Anno</th><th>TWR conto unico</th><th>TWR segregato</th><th>TWR PAC</th><th>Δ TWR unico−segregato (pp)</th><th>Δ P/L annuo (USD)</th><th>Saldo unico (USD)</th><th>Saldo segregato (USD)</th></tr></thead><tbody>')
        for y,a in row["annual"].items():
            values=[y+('' if a["required"] else ' parziale'),fmt(100*a["pooled"]["twr"])+'%',fmt(100*a["segregated"]["twr"])+'%',fmt(100*a["pac_twr"])+'%',fmt(a["delta_twr_pp"]),fmt(a["delta_profit_usd"]),fmt(a["pooled"]["end_nav"]),fmt(a["segregated"]["end_nav"])]
            sections.append('<tr>'+''.join('<td>'+escape(v)+'</td>' for v in values)+'</tr>')
        sections.append('</tbody></table>')
    sections.append('<p><a href="componenti-lotto-24.json">Dati, costi e contributi dei singoli componenti</a></p></main></html>')
    return ''.join(sections)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=ROOT)
    args=p.parse_args()
    data=compute(args.root)
    dest=args.root/"verifiche"
    dest.mkdir(exist_ok=True)
    archive=dest/"componenti-lotto-24.json"
    if archive.exists() and json.loads(archive.read_text())!=data:
        raise FileExistsError("Risultati diversi dal controllo pubblicato. Scegliere un archivio versionato.")
    atomic(archive,json.dumps(data,ensure_ascii=False,allow_nan=False,indent=2))
    atomic(dest/"componenti-lotto-24.html",render(data))
