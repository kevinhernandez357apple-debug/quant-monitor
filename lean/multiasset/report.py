"""Dashboard autonoma e indici di confronto generati dai registri MULTI-01."""
import fcntl
import json
import os
from pathlib import Path
from urllib.parse import quote

from lean.forex.report import atomic_replace

NAMES = {"GLOBAL":"ETF globale · VT","SP500":"ETF S&P 500 · SPY","NASDAQ100":"ETF Nasdaq-100 · QQQ",
         "BTC":"Bitcoin spot","ETH":"Ether spot","GOLD_ETC":"Xetra-Gold · 4GLD","EURUSD":"EUR/USD spot"}
METHODS = {"sma":"Medie mobili semplici","ema_cross":"Medie mobili esponenziali","momentum":"Momentum",
           "breakout":"Breakout","reversion":"Ritorno alla media","vol_budget":"Obiettivo di volatilità",
           "consensus":"Tre orizzonti di momentum","drawdown":"Filtro di drawdown"}
HERE = Path(__file__).resolve().parent
WINDOWS = ("train","holdout","full")


def load(path):
    return json.loads(path.read_text())


def all_rows(root):
    return [r for path in sorted((root/"batches").glob("*.json")) for r in load(path)["configs"]]


def totals(items):
    labels = ("own","global","both","annual_risk")
    tallies = {}
    for tariff in ("base","stress"):
        tallies[tariff] = {}
        for k in WINDOWS:
            a = [r["scenarios"][tariff][k] for r in items]
            counts = (sum(x["delta_own"]>1e-6 for x in a),sum(x["delta_global"]>1e-6 for x in a),
                      sum(x["beats_both"] for x in a),sum(x["annual_and_risk"] for x in a))
            tallies[tariff][k] = dict(zip(labels,counts))
    return tallies


def usd(q):
    return f"{q:,.2f}".replace(",","_").replace(".",",").replace("_",".")


def annual_link(root):
    from lean.gold.dashboard import MAIN, REAL, ANCHOR
    if not MAIN.exists():
        return
    target = quote(os.path.relpath(root/"dashboard.html", MAIN.parent))
    start, stop = "<!-- multiasset-begin -->", "<!-- multiasset-end -->"
    block = start+'<section><h2>Ricerca multiasset</h2><p><a href="'+target+'">Confronta le strategie con il PAC dello strumento e il PAC globale</a></p></section>'+stop
    with (REAL/"dashboard.lock").open("a") as fp:
        fcntl.flock(fp,fcntl.LOCK_EX)
        old = MAIN.read_text()
        if old.count(ANCHOR)!=1 or old.count(start)!=old.count(stop) or old.count(start)>1:
            raise ValueError("Struttura dashboard principale non riconosciuta")
        if start in old:
            a,tail=old.split(start,1)
            new=a+block+tail.split(stop,1)[1]
        else:
            new=old.replace(ANCHOR,block+"\n"+ANCHOR,1)
        if old!=new:
            atomic_replace(MAIN,new.encode())


def publish_local(root):
    rows = all_rows(root)
    audits = sorted((root/"monitor/calendar-2026").glob("*/batches/001.json"))
    forward = sorted((root/"monitor/forward").glob("*/batches/001.json"))
    views = {k:load(paths[-1]) for k,paths in (("calendar",audits),("forward",forward)) if paths}
    initial = [r for r in rows if r["batch"]<=8]
    extra = [r for r in rows if r["batch"]>8]
    by_asset = {asset:totals([r for r in rows if r["asset"]==asset]) for asset in NAMES}
    summary = dict(configurations=len(rows), initial=len(initial), offspring=len(extra), counts=totals(rows),
                   initial_counts=totals(initial), offspring_counts=totals(extra), by_asset=by_asset)
    for k, v in views.items():
        g=v["configs"]
        summary[k] = {"count":len(g),"by_tariff":{t:[r["id"] for r in g if r["scenarios"][t]["full"]["beats_both"]]
                                                   for t in ("base","stress")}}
    atomic_replace(root/"summary.json",(json.dumps(summary,ensure_ascii=False,indent=2)+"\n").encode())
    lines=["# Confronti MULTI-01", "",
           "Le differenze in USD confrontano il saldo di liquidazione con i due PAC dopo commissioni. "
           "Sviluppo 2019–2022, validazione storica 2023–2025 e periodo 2019–2025 hanno conti distinti. Per Xetra-Gold lo sviluppo comprende solo il 2022 e il conto continuo parte dal 2022. "
           "Ciascuno parte da 10.000 USD e riceve 500 USD al mese a partire dal secondo mese. "
           "Sull’ETF globale i due PAC coincidono.", "",
           "| Insieme | Finestra | Costo | Sopra PAC proprio | Sopra PAC globale | Sopra entrambi | Tutti gli anni e DD ≤35% |",
           "|---|---|---|---:|---:|---:|---:|"]
    for label, field in (("96 iniziali","initial_counts"),(f"{len(extra)} successive","offspring_counts"),(f"Tutte ({len(rows)})","counts")):
        for t in ("base","stress"):
            for k,n in (("holdout","2023–25"),("full","2019–25")):
                c=summary[field][t][k]
                lines.append(f'| {label} | {n} | {t} | {c["own"]} | {c["global"]} | {c["both"]} | {c["annual_risk"]} |')
    lines+=["","## Tutte le configurazioni","",
            "Il segno dei due eccessi identifica quali battono ciascun PAC. La tabella è ordinata per strumento e identificativo. La dashboard permette di cambiare periodo e costi e di aprire la curva di ogni regola.","",
            "| Regola | Lotto | Eccesso su proprio, continuo USD | Eccesso su globale, continuo USD | Eccesso su proprio 2023–25 USD | Eccesso su globale 2023–25 USD | DD 2023–25 | Anni vinti su entrambi 2023–25 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in sorted(rows,key=lambda v:(list(NAMES).index(v["asset"]),v["id"])):
        full, test = (r["scenarios"]["base"][k] for k in ("full","holdout"))
        link=f'[\u0060{r["id"]}\u0060](batches/{r["batch"]:03}.json)'
        vals=[usd(v[key]) for v in (full,test) for key in ("delta_own","delta_global")]
        lines.append(f'| {link} | {r["batch"]} | '+" | ".join(vals)+f' | {test["strategy"]["max_dd"]:.1%} | {len(test["annual_wins_both"])}/3 |')
    choice={v["id"]:v for v in load(root/"monitor/selection.json")["candidates"]}
    for key,v in views.items():
        study = audits[-1] if key=="calendar" else forward[-1]
        lines += ["","## " + ("Verifica separata del 2026" if key=="calendar" else "Osservazione prospettica"),
                  "",f"Ultima data comune {study.parents[1].name}. Una regola per strumento, selezionata sui soli risultati di sviluppo (2019–2022, solo 2022 per l’ETC). I controlli diagnostici sono identificati nella tabella.","",
                  "| Regola scelta | Motivo | Δ proprio USD | Δ globale USD | Drawdown |", "|---|---|---:|---:|---:|"]
        for r in v["configs"]:
            w=r["scenarios"]["base"]["full"]
            lines.append(f'| {r["id"]} | '+("Controllo diagnostico" if choice[r["id"]]["diagnostic"] else "Supera il filtro di sviluppo")+
                         f' | {usd(w["delta_own"])} | {usd(w["delta_global"])} | {w["strategy"]["max_dd"]:.1%} |')
    atomic_replace(root/"confronti.md",("\n".join(lines)+"\n").encode())
    # Store monthly simulated account values once per distinct curve; detailed journals remain available as JSON.
    curves, ref = [], {}
    def series(metric):
        s = [[k,round(v,2)] for k,v in metric["monthly_nav"].items()]
        code = json.dumps(s,separators=(",",":"))
        if code not in ref:
            ref[code]=len(curves)
            curves.append(s)
        return ref[code]
    def tile(w):
        acc=w["strategy"]
        return [round(w["delta_own"],2),round(w["delta_global"],2),round(acc["max_dd"]*100,2),
                len(w["annual_wins_both"]),len(w["complete_years"]),round(acc["fees"],2),
                *[series(w[n]) for n in ("strategy","own","global")]]
    cards=[]
    for r in rows:
        d={t:{k:tile(w) for k,w in windows.items()} for t,windows in r["scenarios"].items()}
        for name,v in views.items():
            match=next((x for x in v["configs"] if x["id"]==r["id"]),None)
            if match:
                for t in d:d[t][name]=tile(match["scenarios"][t]["full"])
        p = r["params"]
        short = {
            "sma":lambda:f'{p["fast"]}/{p["slow"]} sedute', "ema_cross":lambda:f'{p["fast"]}/{p["slow"]} sedute',
            "momentum":lambda:f'{p["lookback"]} sedute', "breakout":lambda:f'{p["enter"]}/{p["exit"]} sedute',
            "reversion":lambda:f'{p["window"]} sedute, {p["sigma"]} deviazioni standard',
            "vol_budget":lambda:f'{p["window"]} sedute, obiettivo annuo {p["annual_target"]:.0%}',
            "drawdown":lambda:f'{p["window"]} sedute, soglie {p["off"]:.0%} e {p["on"]:.0%}',
            "consensus":lambda:f'{p["short"]}/{p["mid"]}/{p["long"]} sedute',
        }[r["method"]]()
        if "confirm_days" in r:
            short += f' · conferma di {r["confirm_days"]} sedute'
        if "weight_cap" in r:
            short += f' · esposizione massima {r["weight_cap"]:.0%}'
        if "rebalance_band" in r:
            short += f' · banda di ribilanciamento {r["rebalance_band"]:.0%}'
        cards.append({"id":r["id"],"asset":r["asset"],"method":r["method"],"batch":r["batch"],"rule":short,"values":d})
    data=json.dumps(dict(items=cards,curves=curves,assets=NAMES,methods=METHODS),ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    html=(HERE/"dashboard.html").read_text().replace("/*MULTI_DATA*/",data)
    atomic_replace(root/"dashboard.html",html.encode())
    from .design import OUT
    if root.resolve()==OUT.resolve():
        annual_link(root)
