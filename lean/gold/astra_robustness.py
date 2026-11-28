"""Sensibilità di esecuzione congelata per G088-01 e una prova del ciclo Astra A–H."""
import argparse
from datetime import datetime, timezone
import inspect
import json
import math
from pathlib import Path
import sqlite3

import numpy as np

from . import quarters
from .astra_controls import (DAY, G088, HOUR, ROLES, FrozenStudy, archived_book,
                             atomic_json, audit_account, independent_schedule, same)
from .funding_check import ROOT, digest

TAGS = ("base-500","base-0","adverse-500","adverse-0","neutral-500","neutral-0")
MODES = (("H1",0), ("H1",3600), ("M15",0), ("M15",3600))


def read_grid(freeze):
    directory = Path(freeze["grid"]).parent.parent / "data-m15"
    path = directory/"XAUUSD.npz"
    manifest_path = directory/"manifest.json"
    manifest = json.loads(manifest_path.read_text())
    if (freeze["inputs"].get(str(path)) != digest(path) or manifest["npz_sha256"] != digest(path)
        or freeze["inputs"].get(str(manifest_path)) != digest(manifest_path)):
        raise ValueError("Griglia M15 o manifesto diversi dal congelamento")
    with np.load(path, allow_pickle=False) as snapshot:
        full = {k:snapshot[k] for k in manifest["names"]}
    matrix = np.column_stack([full[k] for k in manifest["names"]])
    n = quarters.reconcile(freeze["grid"], matrix)
    return full, dict(h1_reconciled=n, quarters=len(matrix), source_zip_count=manifest["source_zip_count"],
                      h1_sha256=freeze["inputs"][freeze["grid"]], m15_sha256=manifest["npz_sha256"],
                      m15_manifest_sha256=digest(manifest_path))


def fine_plan(engine, h1, m15):
    """Same calendar/reset rules, quarter-hour observed open and close events."""
    t = m15["time"]
    mask = (t >= h1.start*DAY) & (t < (h1.end+1)*DAY)
    a = {k:v[mask] for k,v in m15.items()}
    t, first, last = a["time"], a["first_tick_utc"], a["last_tick_utc"]
    if np.any(t%900) or np.any(first<t) or np.any(last>=t+900) or np.any(last<first):
        raise ValueError("Timestamp M15 incoerenti")
    events = [(float(stamp),1,i,0.) for i,stamp in enumerate(first)]
    for stamp,kind,nights,h1mark in h1.events:
        if kind == 0:
            i = int(np.searchsorted(last,stamp))-1
            mark = float((a["bid_close"][i]+a["ask_close"][i])/2)
            same(mark,h1mark)
            events.append((stamp,0,nights,mark))
    events.sort(key=lambda r:(r[0],r[1]))
    eod = {int(r[0]//DAY):i for i,r in enumerate(events)}
    month_first = {int(np.searchsorted(t,h1.hours[i])) for i in h1.month_first}
    for coarse,fine in zip(sorted(h1.month_first),sorted(month_first),strict=True):
        same(float(h1.first_ticks[coarse]),float(first[fine]),1e-6)
    return engine.Plan(h1.start,h1.end,a,events,month_first,
                       {i:engine.as_date(d) for d,i in eod.items()},h1.calendar,first,t)


def sizing_check(plan, assigned, account, monthly, costs, band, role):
    """Calculate all unlevered target quantities independently, including scheduled zero fills."""
    if any(r["reason"] in ("stop_close_H1","margin") for r in account["trades"]):
        raise ValueError("Il controllo di sizing richiede registri privi di fill protettivi")
    actions = {r["fill_time"]:r["qty"] for r in account["trades"]}
    if len(actions) != len(account["trades"]):
        raise ValueError("Fill simultanei non supportati")
    events = [(r[0],0,r[-1]) for r in account["funding"]]
    events.extend((r[0],1,r[1]) for r in account["flows"])
    if role == "pac":
        opportunities = {idx:(1.,"new_cash") for idx in plan.month_first if idx==0 or monthly}
    else:
        opportunities = {i:(weight,style) for i,(_,weight,style,stop) in assigned.items()}
        if any(stop is not None for _,_,_,stop in assigned.values()):
            raise ValueError("Stop non contemplato dal protocollo di sensibilità")
    events.extend((plan.first_ticks[i],2,i) for i in opportunities)
    events.sort(key=lambda x:(x[0],x[1]))
    cash, qty, executed = 10000., 0, 0
    for stamp,kind,val in events:
        if kind == 0:
            cash -= val
        elif kind == 1:
            cash += val
        else:
            bid = float(plan.bars["bid_open"][val]); ask = float(plan.bars["ask_open"][val])
            mid = (bid+ask)/2
            half = (ask-bid)/2
            friction = half*(1+costs.spread_markup) + costs.commission + costs.slippage
            nav = cash + qty*mid - abs(qty)*friction
            weight,style = opportunities[val]
            if not 0<=weight<=1 or nav<=0:
                raise ValueError("Ordine fuori dallo scope long/flat autosufficiente")
            target = (qty + math.floor(max(cash,0)/(mid+friction)) if style=="new_cash" and weight>0 else
                      qty if style=="new_cash" else math.trunc(weight*nav/mid))
            if target>qty:
                target = min(target,max(qty,math.floor((nav+2*qty*friction)/(mid+2*friction))))
            if band and role=="strategy" and abs(qty*mid/nav)<=1 and abs(qty*mid/nav-weight)<=band:
                target=qty
            change=target-qty
            recorded=actions.get(stamp,0)
            if change!=recorded:
                raise ArithmeticError(f"Ricalcolo indipendente quantità: {stamp} {change} / {recorded}")
            if change:
                executed += 1
                cash -= change*(ask if change>0 else bid) + abs(change)*(costs.commission+costs.slippage+costs.spread_markup*half)
                qty=target
    if executed!=len(actions):
        raise ArithmeticError("Esecuzione estranea al calendario")
    same(cash,account["summary"]["residual_cash"])
    return dict(target_opportunities=len(opportunities),fills_verified=executed,zero_fills_verified=len(opportunities)-executed)


def concentration(case):
    rows = [r for r in case["comparison"]["annual"] if r["required"] and r["complete"]]
    excess = [(math.log1p(r["strategy_twr"])-math.log1p(r["pac_twr"]),r["year"]) for r in rows]
    positive = sorted((r for r in excess if r[0]>0),reverse=True)
    subtotal = sum(r[0] for r in positive[:3])
    total_positive = sum(r[0] for r in positive)
    return dict(top3_positive_excess_years=[y for v,y in positive[:3]],
                top3_positive_log_excess_share=subtotal/total_positive if total_positive else None,
                remaining_log_excess=sum(v for v,y in excess)-subtotal,
                top5_winning_closed_episode_share=case["strategy"]["summary"]["top5_share_of_closed_winners"])


def one(root,job,dest):
    study=FrozenStudy(root)
    spec,archived,runner,engine,orders=study.load(job)
    freeze=spec["freeze"]
    alias=spec["config"]["id"]
    band=spec["config"].get("rebalance_band",0)
    if any(o.get("stop_distance") is not None for o in orders.values()):
        raise ValueError("Modalità stop non preregistrata")
    m15,quality=read_grid(freeze)
    plans={"H1":study.plan,"M15":fine_plan(engine,study.plan,m15)}
    rows={}
    for frequency,delay in MODES:
        label=f"{frequency}-lag{delay}"
        plan=plans[frequency]
        delayed={t+delay:r for t,r in orders.items()}
        assigned,rejected=independent_schedule(plan,delayed)
        if (assigned,rejected)!=engine._assign_orders(plan,delayed):
            raise ArithmeticError("Assegnazione ordini non coincide col motore")
        rows[label]={}
        for tag in TAGS:
            scenario,amount=tag.split("-"); monthly=int(amount)
            options=dict(monthly=monthly,scenario=scenario,plan=plan)
            if band:
                if "rebalance_band" not in inspect.signature(engine.evaluate).parameters:
                    raise ValueError("Motore congelato privo del parametro banda richiesto")
                options["rebalance_band"]=band
            case=engine.evaluate(plan.bars,delayed,freeze["start"],freeze["end"],freeze["full_years"],**options)
            base=archived["scenarios"][tag]
            original=archived_book(root/"jobs"/job,tag,archived)
            c=case["comparison"]; active=case["strategy"]["summary"]; pac=case["pac"]["summary"]
            controls={}
            for role in ROLES:
                account=case[role]
                ledger_identical=all(original[role][k]==account[k] for k in ("trades","flows","funding","curve"))
                if not ledger_identical and (frequency,delay)==("H1",0):
                    raise ValueError("Conto H1 originale non riprodotto esattamente")
                if role=="pac" and not ledger_identical and frequency=="H1":
                    raise ValueError("PAC H1 è cambiato nel controllo di ritardo del solo segnale")
                metrics,_=audit_account(account,plan,assigned,scenario,role,runner,engine)
                controls[role]=dict(ledger_equals_original=ledger_identical,ledger_audit=metrics,
                    sizing=sizing_check(plan,assigned,account,monthly,engine.SCENARIOS[scenario],band,role))
            rows[label][tag]=dict(opportunities=len(assigned),rejected_or_superseded_requests=rejected,
                strategy_final=active["final"],pac_final=pac["final"],end_delta_usd=c["end_delta_usd"],
                delta_vs_original_usd=c["end_delta_usd"]-base["comparison"]["end_delta_usd"],
                annual_excess_pp={str(r["year"]):r["excess_pp"] for r in c["annual"] if r["required"]},
                years_won=c["years_won"],years_lost=c["years_lost"],years_missing=c["years_missing"],
                max_eod_drawdown=active["drawdown"],exposure=active["exposure"],
                turnover=active["turnover"],executions=active["executions"],costs=active["costs"],
                worst_excess_pp=c["worst_excess_pp"],passed=c["passed"],concentration=concentration(case),
                accounts=controls)
        print(alias,label,"complete",flush=True)
    record=dict(utc=datetime.now(timezone.utc).isoformat(),config=alias,job=job,source_release=freeze["version"],
                signal_digest=archived["signal_digest"],grid=quality,rebalance_band=band,
                prereg_sha256=digest(dest/"prereg.json"),implementation_sha256=digest(Path(__file__)),
                working_spec_sha256=digest(root/"specs"/(job+".json")),
                archived_result_sha256=digest(root/"jobs"/job/"result.json"),
                start=freeze["start"],end=freeze["end"],cases=rows)
    atomic_json(dest/(alias+".json"),record)
    return record


def ranking(root):
    with sqlite3.connect((root/"queue.sqlite3").as_uri()+"?mode=ro",uri=True) as db:
        jobs={alias:(job,json.loads(cfg),artifact) for alias,job,cfg,artifact in db.execute(
            "SELECT alias,id,config,artifact FROM jobs")}
        proposals={alias:json.loads(cfg) for alias,cfg in db.execute("SELECT alias,config FROM proposals")}
    cycle=[cfg for cfg in proposals.values() if 1<=cfg.get("research_batch",0)<=5 and cfg.get("research_group") in tuple("ABCDEFGH")]
    if len(cycle)!=40:
        raise ValueError(f"Attendere registrazione completa del ciclo: trovate {len(cycle)} configurazioni")
    ranks=[]
    for cfg in cycle:
        alias=cfg["id"]; ref=cfg["paired_control"]
        if not all(k in jobs and jobs[k][2] for k in (alias,ref)):
            raise ValueError("Attendere risultati e controllo appaiato di "+alias)
        cases=[json.loads(Path(jobs[k][2]).read_text())["scenarios"] for k in (alias,ref)]
        deltas={}
        for tag in ("base-500","neutral-500"):
            y=[{r["year"]:r["excess_pp"] for r in c[tag]["comparison"]["annual"] if r["required"] and r["complete"]} for c in cases]
            if not all(set(r)==set(range(2011,2026)) for r in y):
                raise ValueError("Copertura annuale insufficiente per il ranking")
            deltas[tag]=np.array([y[0][yr]-y[1][yr] for yr in range(2011,2026)])
        joint=[2011+i for i in range(15) if min(v[i] for v in deltas.values())>1e-9]
        ranks.append(dict(alias=alias,group=cfg["research_group"],params=cfg["params"],
            job=jobs[alias][0],paired_control=ref,paired_job=jobs[ref][0],joint_improved_years=joint,
            n_joint=len(joint),worst_median_paired_pp=float(min(np.median(v) for v in deltas.values())),
            wins_base=len(cases[0]["base-500"]["comparison"]["years_won"]),
            study_distributed=len(joint)>=8,
            scenarios={s:dict(years_won=cases[0][s]["comparison"]["years_won"],
                              end_delta_usd=cases[0][s]["comparison"]["end_delta_usd"],
                              paired_year_differences_pp=deltas[s].tolist()) for s in deltas}))
    return sorted(ranks,key=lambda r:(-r["n_joint"],-r["worst_median_paired_pp"],-r["wins_base"],r["alias"]))


def render_summary(dest, ranked=None):
    lines=["# Sensibilità delle esecuzioni GOLD-01", "",
           "I segnali restano quelli H1/D1 congelati. Lo stress posticipa di 3.600 secondi il primo istante ammissibile della strategia e conserva la scadenza originale. Il PAC riceve e investe i versamenti ai suoi orari originari. Il confronto M15 usa lo stesso feed HistData. Il drawdown mantiene la frequenza giornaliera del protocollo.", "",
           "[Criterio congelato prima della valutazione](prereg.json)", ""]
    if ranked:
        best=ranked[0]
        label="raggiunta" if best["study_distributed"] else "non raggiunta"
        lines.extend((f"La configurazione selezionata è **{best['alias']}**. Ha migliorato l’eccesso annuale del controllo {best['paired_control']} in {best['n_joint']} anni su 15 sia nel caso base sia a finanziamento zero con versamenti. Soglia di otto anni {label}. Il confronto resta post-selezione.",
                      "", "[Tutte le 40 posizioni e i controlli, con parametri e differenze annuali](ranking.json)", ""))
    for path in sorted(dest.glob("G*-LF.json")):
        item=json.loads(path.read_text())
        lines.extend((f"## {item['config']}", "",
                      f"Periodo {item['start']} – {item['end']}, 10.000 USD iniziali e 500 USD mensili nella tabella. Il file JSON include anche i conti senza apporti e i quindici eccessi annuali, il sizing verificato e la riconciliazione dei due conti in tutti i 24 casi. [Risultati e verifiche]({path.name})", "",
                      "| Esecuzione | Scenario | Eccesso finale USD | Anni sopra PAC | Drawdown EOD | Esecuzioni | Quota top 3 anni positivi |",
                      "|---|---|---:|---:|---:|---:|---:|"))
        for mode,sims in item["cases"].items():
            for tag,r in sims.items():
                if not tag.endswith("-500"): continue
                c=r["concentration"]["top3_positive_log_excess_share"]
                share=f"{c:.2%}" if c is not None else "n.d."
                lines.append(f"| {mode} | {tag} | {r['end_delta_usd']:.2f} | {len(r['years_won'])}/15 | "
                             f"{r['max_eod_drawdown']:.2%} | {r['executions']} | {share} |")
        lines.append("")
    lines.extend(("Il motore congelato calcola i due conti. Un controllo separato ricalcola le quantità eseguibili, compresi i target con quantità aggiuntiva zero, i flussi, il finanziamento e ogni valutazione giornaliera. La replica a risoluzione più fine cambia le aperture osservate ammissibili e preserva il calendario dei segnali. I risultati quantificano la sensibilità su uno storico già osservato.", ""))
    (dest/"README.md").write_text("\n".join(lines))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["original","selezione"])
    parser.add_argument("--root",type=Path,default=ROOT)
    args=parser.parse_args()
    output=args.root/"verifiche/astra-robustezza"
    if not (output/"prereg.json").is_file():
        parser.error("Occorre la dichiarazione Astra su regole e selezione registrata prima dei risultati.")
    if args.mode=="original":
        one(args.root,G088,output)
        render_summary(output)
    else:
        ranked=ranking(args.root)
        atomic_json(output/"ranking.json",dict(prereg_sha256=digest(output/"prereg.json"),candidates=ranked))
        one(args.root,ranked[0]["job"],output)
        render_summary(output,ranked)
