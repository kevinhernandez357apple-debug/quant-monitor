"""Confronti appaiati Astra: verifica di duplicati e attribuzione prima/dopo una modifica."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile

import numpy as np

from . import astra_wave
from .funding_check import checked_package, digest
from .run_job import json_bytes

ROOT=Path.home()/".local/share/quant-monitor/gold/GOLD-01"
ENGINE_RELEASE="b39a7e65e58521020d37"
PAIRS=(("G105-03-LF","G105-01-LF"),("G105-04-LF","G105-02-LF"))
SCENARIOS=("base","adverse","neutral")
CASE_NAMES=[f"{s}-{m}" for s in SCENARIOS for m in (500,0)]


def write(path, obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    data=json_bytes(obj)
    if path.suffix==".gz":
        data=gzip.compress(data,compresslevel=6,mtime=0)
    with NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
        tmp.write(data)
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name,path)


def _thash(obj):
    return hashlib.sha256(json_bytes(obj)).hexdigest()


def verify_duration(root):
    destination=root/"verifiche/astra/duplicati-G105"
    freeze=json.loads((root/"versions"/ENGINE_RELEASE/"freeze.json").read_text())
    runner,engine=checked_package(root/"versions"/ENGINE_RELEASE,freeze)
    # Solo la nuova regola dei target viene aggiunta; gli import relativi usano
    # il pacchetto originale verificato, inclusi motore, segnali e calendario.
    source=Path(astra_wave.__file__)
    code=destination/"codice"
    code.mkdir(parents=True,exist_ok=True)
    for original in (source,Path(__file__)):
        target=code/original.name
        if not target.exists():
            target.write_bytes(original.read_bytes())
    source=code/source.name
    spec=importlib.util.spec_from_file_location(runner.__package__+".astra_duration_check",source)
    wave=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wave)
    grid=Path(freeze["grid"])
    if digest(grid)!=freeze["inputs"][str(grid)]:
        raise ValueError("SHA-256 griglia diversa dal congelamento")
    prereg={"engine_release":ENGINE_RELEASE,"start":freeze["start"],"end":freeze["end"],"grid_sha256":digest(grid),
            "signal_module_sha256":digest(source),"verification_script_sha256":digest(code/Path(__file__).name),
            "cases":CASE_NAMES,"pairs":PAIRS,"selection":"Due coppie con immagine completa identica degli ordini eseguibili.",
            "rule":"Confronto esatto di ordini eseguibili, trades, posizioni, curve giornaliere, funding, costi, flussi, annuali e saldo di entrambi i conti.",
            "configs":wave.configs(),"paired_controls":wave.paired_controls(),"reserves":wave.reserve_configs()}
    prereg_path=destination/"prereg.json"
    if prereg_path.is_file():
        saved=json.loads(prereg_path.read_text())
        if saved["definition_sha256"]!=_thash(prereg):
            raise ValueError("Confronto congelato differente: usare una nuova revisione")
        if (destination/"audit.json").is_file():
            return
    else:
        write(prereg_path,dict(definition=prereg,definition_sha256=_thash(prereg),
                               registered_utc=datetime.now(timezone.utc).isoformat()))
    with np.load(grid,allow_pickle=False) as ar:
        mask=ar["time"]>=freeze["warmup_epoch"]
        bars={k:ar[k][mask] for k in ar.files}
    plan=engine.prepare(bars,freeze["start"],freeze["end"])
    configurations={c["id"]:c for c in wave.configs()}
    results={}
    for dupe,ref in PAIRS:
        pair={}
        orders={key:wave.build_orders(bars,configurations[key]) for key in (ref,dupe)}
        a,rej_a=engine._assign_orders(plan,orders[dupe])
        b,rej_b=engine._assign_orders(plan,orders[ref])
        if a!=b or rej_a!=rej_b:
            raise AssertionError("I calendari delle opportunità non coincidono")
        for scenario in SCENARIOS:
            for monthly in (500,0):
                case=f"{scenario}-{monthly}"
                evidence={}
                for key in (ref,dupe):
                    result=engine.evaluate(bars,orders[key],freeze["start"],freeze["end"],freeze["full_years"],
                                           scenario=scenario,monthly=monthly,plan=plan,max_drawdown=.35)
                    audit={r:runner.reconcile(result[r],scenario) for r in ("strategy","pac")}
                    evidence[key]={"comparison_sha256":_thash(result["comparison"]),"reconciliation_error":audit}
                    for role in ("strategy","pac"):
                        acc=result[role]
                        evidence[key][role]={name:_thash(acc[name]) for name in
                                             ("trades","funding","flows","curve","annual","summary")}
                    if key==dupe:
                        ledger={role:{name:result[role][name] for name in ("trades","funding","flows","curve")}
                                for role in ("strategy","pac")}
                        write(destination/key/(case+".json.gz"),ledger)
                        comparison=result["comparison"]
                        metrics=dict(final=result["strategy"]["summary"]["final"],pac_final=result["pac"]["summary"]["final"],
                                     dd=result["strategy"]["summary"]["drawdown"],
                                     **{k:comparison[k] for k in ("end_delta_usd","years_won","years_lost","worst_excess_pp")})
                if evidence[ref]!=evidence[dupe]:
                    raise AssertionError((ref,dupe,case))
                pair[case]={"identical":True,"hashes":evidence[ref],"metrics":metrics}
                print(dupe,ref,case,"ok",flush=True)
        results[dupe]=dict(reference=ref,requests_each=len(orders[dupe]),assigned=len(a),rejected_each=rej_a,
                           cases=pair,classification="duplicato economico sul campione GOLD-01, non identità matematica generale")
    write(destination/"audit.json",dict(completed_utc=datetime.now(timezone.utc).isoformat(),pairs=results,
             engine_release=ENGINE_RELEASE,prereg_sha256=digest(prereg_path),scope="GOLD-01 conto continuo e sei scenari"))


def _change(active, ref):
    ca,cr=active["comparison"],ref["comparison"]
    sa,sr=active["strategy"]["summary"],ref["strategy"]["summary"]
    keys=("final","turnover","executions","exposure","net_exposure","drawdown","gross_market_pnl","liquidation_reserve")
    change={k:sa[k]-sr[k] for k in keys}
    change["costs_usd"]={k:sa["costs"][k]-sr["costs"][k] for k in sa["costs"]}
    residual=change["final"]-(change["gross_market_pnl"]-sum(change["costs_usd"].values())-change["liquidation_reserve"])
    if abs(residual)>3e-6:
        raise ArithmeticError(f"Eccesso patrimoniale non riconciliato: {residual}")
    change["attribution_error_usd"]=residual
    yearly={}
    for x,y in zip(ca["annual"],cr["annual"],strict=True):
        if (x["year"],x["required"],x["complete"])!=(y["year"],y["required"],y["complete"]):
            raise ValueError("Calendario annuale differente")
        if x["required"]:
            yearly[str(x["year"])]=x["excess_pp"]-y["excess_pp"]
    change["annual_change_in_excess_pp"]=yearly
    change["years_above_pac_difference"]=len(ca["years_won"])-len(cr["years_won"])
    return change


def _summary_table(rows, primary, missing):
    lines=["# Effetto delle modifiche rispetto ai controlli",
           "",
           "GOLD-01, dal 21 maggio 2010 al 13 novembre 2026. I valori sono differenze fra la configurazione e il controllo appaiato indicato. "
           "Ciascun confronto conserva il PAC originale, con identici costi e flussi per quel caso. "
           "L’identificativo identifica una specifica congelata; i job, le versioni, le differenze annuali di TWR e tutti e sei gli scenari figurano nel [registro JSON](confronti-appaiati.json).",
           "",
           "Nel caso base con 500 USD mensili, lo scarto finale si riconcilia con la differenza di risultato lordo delle posizioni meno la differenza di attriti e la variazione della riserva finale di liquidazione. "
           "Il risultato lordo dipende anche da quando si è esposti. L’esposizione media da sola non identifica un effetto causale.",
           "",
           "| Lotto | Configurazione | Controllo | Δ saldo USD | Δ anni sopra PAC | Δ drawdown pp | Δ esposizione pp | Δ lordo USD | Δ costi USD | Δ turnover USD | Δ esecuzioni |",
           "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in primary:
        key=c["id"]+"/"+c["paired_control"]
        if key not in rows:
            continue
        row=rows[key]; v=row["cases"]["base-500"]
        left=f"[{c['id']}](../../jobs/{row['active_job']}/result.json)"
        right=f"[{c['paired_control']}](../../jobs/{row['reference_job']}/result.json)"
        lines.append(f"| {c['research_batch']} | {left} | {right} | {v['final']:+.2f} | {v['years_above_pac_difference']:+d} | "
                     f"{100*v['drawdown']:+.2f} | {100*v['exposure']:+.2f} | {v['gross_market_pnl']:+.2f} | "
                     f"{sum(v['costs_usd'].values()):+.2f} | {v['turnover']:+.2f} | {v['executions']:+d} |")
    lines.extend(["", f"Configurazioni ammesse nel ciclo: {len(primary)}. Confronti appaiati principali disponibili: "
                  f"{sum(c['id']+'/'+c['paired_control'] in rows for c in primary)}. Confronti primari o aggiuntivi ancora privi di un esito: {len(missing)}."])
    return "\n".join(lines)+"\n"


def compare_completed(root):
    with sqlite3.connect(f"file:{root/'queue.sqlite3'}?mode=ro",uri=True) as db:
        records={alias:dict(job=job,version=release,path=Path(path)) for alias,job,release,path in
                 db.execute("SELECT alias,id,version,artifact FROM jobs WHERE artifact IS NOT NULL")}
        candidates=[json.loads(cfg) for cfg, in db.execute("SELECT config FROM proposals WHERE tranche BETWEEN 1 AND 5 ORDER BY tranche,rowid")]
        replacements=dict(db.execute("SELECT original,replacement FROM proposal_replacements"))
    rows={}
    pending={}
    contents={}
    def read(key):
        if key not in contents:
            contents[key]=json.loads(records[key]["path"].read_text())
        return contents[key]
    for c in candidates:
        alias=c["id"]
        references=list(dict.fromkeys([c["paired_control"],*c["controls"]]))
        for ref in references:
            if ref==alias:
                continue
            if alias not in records or ref not in records:
                pending[alias+"/"+ref]=[k for k in (alias,ref) if k not in records]
                continue
            a,r=read(alias),read(ref)
            assert a["config"]==alias and r["config"]==ref
            changes={}
            for name in CASE_NAMES:
                x,y=a["scenarios"][name],r["scenarios"][name]
                if x["pac"]["summary"]!=y["pac"]["summary"] or x["pac"]["annual"]!=y["pac"]["annual"]:
                    raise ValueError("Il benchmark o il contratto differisce: "+alias+"/"+ref)
                changes[name]=_change(x,y)
            rows[alias+"/"+ref]=dict(alias=alias,reference=ref,role=c["research_kind"],group=c["research_group"],
                                   active_job=a["id"],reference_job=r["id"],active_release=a["source_release"],
                                   reference_release=r["source_release"],cases=changes)
    output=root/"verifiche/astra/confronti-appaiati.json"
    write(output,dict(utc=datetime.now(timezone.utc).isoformat(),comparisons=rows,pending=pending,replacements=replacements,
                      orientation="Differenze attivo−controllo; esposizione e drawdown in frazioni, costi e turnover USD, anni in punti percentuali.",
                      source="Job canonici di GOLD-01, cinque lotti; controlli economici e varianti sostitutive prespecificati."))
    text=_summary_table(rows,candidates,pending)
    with NamedTemporaryFile("w",dir=output.parent,encoding="utf8",delete=False) as tmp:
        tmp.write(text)
    os.replace(tmp.name,output.with_suffix(".md"))
    print(output,len(rows),len(pending),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task",choices=("duration","compare"))
    parser.add_argument("--root",type=Path,default=ROOT)
    args=parser.parse_args()
    (verify_duration if args.task=="duration" else compare_completed)(args.root)
