"""Esegue i due lotti registrati in protocollo.json. Holdout chiuso durante sviluppo/validazione."""
import argparse
import csv
from datetime import date, datetime, timedelta
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import fcntl
from statistics import fmean, stdev
import tempfile

import numpy as np

from engine import (BASE, STRESS, PAIRS, DAY, decision_series, events, load_quotes,
                    simulate, Bar, Quotes, stamp)
ROOT = Path(__file__).resolve().parent
HOME = Path.home() / ".local/share/quant-monitor/forex"
CONFIGS = [(f, h) for f in ("trend", "breakout", "reversion") for h in (1, 4)] + [("relative_strength", 4)]
ORDER_FIELDS = ["decision_utc", "fill_utc", "pair", "action", "base_units", "bid", "ask",
                "fill", "fee_usd", "half_spread_usd", "slippage_usd", "realized_net_usd"]


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write_json(path, value):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
    os.replace(f.name, path)


def read_json(path):
    return json.loads(path.read_text())


def vt_data(path, allowed=None):
    rows = {}
    with path.open() as f:
        for row in csv.DictReader(f):
            day = date.fromisoformat(row["date"])
            if allowed is None:
                rows[day] = None   # partizioni basate solo sul calendario
            elif day in allowed:
                price = float(row["adjusted_close"])
                if not math.isfinite(price) or price <= 0:
                    raise ValueError(f"VT prezzo non valido {day}")
                rows[day] = (price, stamp(row["close_utc"]))
    return rows


def benchmark(sessions, monthly):
    nav = []
    units = fees = 0.0
    last_month = None
    for d, (price, _) in sessions.items():
        month = (d.year, d.month)
        flow = monthly if last_month is not None and month != last_month else 0
        buy = 10000 if not nav else flow
        fee = buy * 0.0001
        fees += fee
        units += (buy - fee) / price
        nav.append((d, units * price, flow))
        last_month = month
    return nav, fees


def irr(nav):
    first = nav[0][0]
    flows = [(0, -10000)]
    flows.extend(((d - first).days / 365, -flow) for d, _, flow in nav if flow)
    flows.append(((nav[-1][0] - first).days / 365, nav[-1][1]))
    def npv(lograte):
        return sum(amount * math.exp(-lograte * t) for t, amount in flows)
    if flows[-1][0] <= 0 or npv(-10) < 0 or npv(10) > 0:
        return None
    lo, hi = -10, 10
    for _ in range(96):
        mid = (lo + hi) / 2
        if npv(mid) > 0:
            lo = mid
        else:
            hi = mid
    return math.expm1((lo + hi) / 2)


def metrics(nav):
    prev = invested = 10000.0
    level = peak = 1.0
    dd = 0.0
    daily = []
    annual = {}
    for day, value, flow in nav:
        r = (value - flow) / prev - 1
        if not math.isfinite(r) or r <= -1:
            raise ValueError("NAV non valido")
        daily.append(r)
        annual[day.year] = annual.get(day.year, 1.0) * (1 + r)
        level *= 1 + r
        peak = max(peak, level)
        dd = max(dd, 1 - level / peak)
        prev = value
        invested += flow
    returns = daily[1:]   # prima valorizzazione alla chiusura: solo eventuale costo iniziale
    sd = stdev(returns) if len(returns) > 1 else 0
    down = math.sqrt(fmean(min(0, x) ** 2 for x in returns)) if returns else 0
    years = (nav[-1][0] - nav[0][0]).days / 365
    mean = fmean(returns) if returns else 0
    return dict(final=prev, contributed=invested, profit=prev-invested, twr=level-1,
                annualized_twr=level**(1/years)-1 if years>0 else None, xirr=irr(nav),
                drawdown=dd, volatility=sd*math.sqrt(252),
                sharpe=mean/sd*math.sqrt(252) if sd else None,
                sortino=mean/down*math.sqrt(252) if down else None,
                calendar_year_twr={k:v-1 for k,v in annual.items()}), daily


def inference(diff):
    # Tutte le colonne condividono gli indici di ricampionamento e il riferimento.
    arr = np.asarray(diff, dtype=float).T
    n, k = arr.shape
    if n < 40:
        return None
    rng = np.random.default_rng(27112026)
    means = np.empty((1999, k))
    for i in range(len(means)):
        starts = rng.integers(0, n, size=math.ceil(n / 20))
        idx = ((starts[:, None] + np.arange(20)) % n).ravel()[:n]
        means[i] = arr[idx].mean(axis=0)
    observed = arr.mean(axis=0)
    critical = np.quantile((means-observed).max(axis=1), 0.95)
    return [dict(mean_log_daily=float(m), simultaneous_lower=float(m-critical),
                 annual_log_edge=float(252*m),
                 marginal_95_annual_log=np.quantile(252*means[:,i],[0.025,0.975]).tolist())
            for i,m in enumerate(observed)]


def split_calendar(fx, vt):
    meta = read_json(fx / "fx-manifest.json")
    for p in PAIRS:
        if digest(fx / (p+".csv.gz")) != meta["pairs"][p]["csv_gz_sha256"]:
            raise ValueError("Digest FX discordante: " + p)
    dates = sorted(vt_data(vt))
    quality = read_json(fx / "quality-monthly.json")
    onset = date.fromisoformat(quality["first_reliable_common_utc"][:10])
    first = max([dates[0], onset]+[date.fromisoformat(meta["pairs"][p]["first_start_utc"][:10]) for p in PAIRS])
    # La chiusura del giorno deve rientrare nella copertura di tutte le coppie.
    last_tick = min(stamp(meta["pairs"][p]["last_bar_end_utc"]) for p in PAIRS)
    with vt.open() as f:
        dates = [date.fromisoformat(r["date"]) for r in csv.DictReader(f)
                 if date.fromisoformat(r["date"]) >= first + timedelta(days=9) and stamp(r["close_utc"]) <= last_tick]
    if len(dates) < 150:
        raise ValueError("Campione insufficiente per tre partizioni")
    a, b = int(0.55*len(dates)), int(0.80*len(dates))
    return {"sviluppo":dates[:a], "validazione":dates[a:b], "holdout":dates[b:]}


def write_csv(path, header, rows):
    with gzip.open(path, "wt", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def visible_prefix(quotes, cutoff):
    result = {}
    for p, q in quotes.items():
        available = {}
        for t, b in q.bars.items():
            if b.first > cutoff:
                continue
            if b.last <= cutoff:
                available[t] = b
            else:
                # In una barra non ancora conclusa sono disponibili soltanto le due aperture.
                sides = (b.values[0],) * 4 + (b.values[4],) * 4
                available[t] = Bar(t, sides, b.first, b.first)
        result[p] = Quotes(available)
    return result


def prefix_check(quotes, sections):
    dates = list(sections)
    prefix = dates[:min(120, max(10, len(dates)//2))]
    sub = {k: sections[k] for k in prefix}
    cutoff = sub[prefix[-1]][1]
    shorter = visible_prefix(quotes,cutoff)
    checks = {}
    for h in (1,4):
        full = {p:decision_series(q,h) for p,q in quotes.items()}
        short = {p:decision_series(q,h) for p,q in shorter.items()}
        for p in PAIRS:
            assert {t:v for t,v in short[p].items() if t<=cutoff} == {t:v for t,v in full[p].items() if t<=cutoff}
        for family, tf in CONFIGS:
            if h != tf:
                continue
            left = simulate(quotes,events(quotes,full,family,sections),sections,500,BASE,True)
            right = simulate(shorter,events(shorter,short,family,sub),sub,500,BASE,True)
            # Solo la parte comune; assenza di liquidazione forzata a fine campione.
            assert left[0][:len(prefix)] == right[0]
            assert [r for r in left[2] if stamp(r[1]) <= cutoff] == right[2]
            checks[family+"-"+str(h)] = len(right[2])
    return {"end":str(prefix[-1]),"sessions":len(prefix),"matching_fills":checks}


def run(args):
    os.umask(0o077)
    out, fx, vt = args.output, args.fx, args.vt
    if digest(vt) != read_json(vt.with_name("vt.manifest.json"))["csv_sha256"]:
        raise ValueError("Digest VT discordante")
    parts = split_calendar(fx, vt)
    files = [ROOT/"engine.py", ROOT/"campagna.py", ROOT/"protocollo.json", fx/"fx-manifest.json", fx/"quality-monthly.json", vt, vt.with_name("vt.manifest.json")]
    book = {"campaign":"FX-01","sha256":{p.name:digest(p) for p in files},
            "inputs":{"fx":str(fx.resolve()),"vt":str(vt.resolve())},
            "split":{k:[str(ds[0]),str(ds[-1]),len(ds)] for k,ds in parts.items()}}
    out.mkdir(parents=True,exist_ok=True)
    fixed = out/"freeze.json"
    if fixed.exists():
        if read_json(fixed) != book:
            raise ValueError("Cronologia o codice differenti: conservare il registro esistente, usare un nuovo output esplicitamente versionato")
    else:
        if any(out.iterdir()):
            raise ValueError("Directory non vuota senza freeze")
        write_json(fixed,book)
    if (out/"summary.json").exists():
        print("Campagna già completata:", out)
        return
    checkpoint = out/"checkpoint.json"
    state = {"holdout":"riservato","completed":[],"configurations":7,"run_count":0,"prefix_checked":False}
    write_json(checkpoint,state)
    dev, val = parts["sviluppo"], parts["validazione"]
    allowed = vt_data(vt,set(dev+val))
    quotes = {p:load_quotes(fx/(p+".csv.gz"),val[-1]) for p in PAIRS}
    devsessions = {d:allowed[d] for d in dev}
    # Il controllore di prefisso riceve soltanto dati entro il termine dello sviluppo.
    dev_stop = int(devsessions[dev[-1]][1])
    devquotes = visible_prefix(quotes,dev_stop)
    check_file = out/"prefix.json"
    if not check_file.exists():
        write_json(check_file,prefix_check(devquotes,devsessions))
    state["prefix_checked"] = True
    signals = {h:{p:decision_series(q,h) for p,q in quotes.items()} for h in (1,4)}
    summary, extra = {}, {}
    curves = {}
    for stage in ("sviluppo","validazione"):
        sessions = {d:allowed[d] for d in parts[stage]}
        stage_dir = out/stage
        stage_dir.mkdir(exist_ok=True)
        for monthly in (0,500):
            nav, fees = benchmark(sessions,monthly)
            m, r = metrics(nav)
            key = f"{stage}/VT-{monthly}"
            summary[key] = {**m,"commission":fees}
            curves[key] = r
            write_csv(stage_dir/f"VT-{monthly}.csv.gz",["date","equity","flow","return"],[(*v,x) for v,x in zip(nav,r)])
    # Lotto A completo prima di B. Tutte le varianti erano congelate prima delle prove.
    for family,h in CONFIGS:
        name = f"{family}-H{h}"
        for stage in ("sviluppo","validazione"):
            sessions = {d:allowed[d] for d in parts[stage]}
            stage_dir = out/stage
            stream = events(quotes,signals[h],family,sessions)
            for label,costs in (("base",BASE),("avverso",STRESS)):
                for monthly in (0,500):
                    tag = f"{name}-{label}-{monthly}"
                    key = f"{stage}/{tag}"
                    saved = stage_dir/(tag+".json")
                    if saved.exists():
                        detail = read_json(saved)
                        with gzip.open(stage_dir/(tag+".csv.gz"),"rt") as f:
                            r = [float(row["return"]) for row in csv.DictReader(f)]
                    else:
                        nav, stats, ledger, legs, by_ccy, per_cost = simulate(quotes,stream,sessions,monthly,costs,True)
                        m,r = metrics(nav)
                        years = (nav[-1][0]-nav[0][0]).days*DAY
                        detail = {**m,**stats,"pair_net_usd":legs,"peak_currency_abs_equity":by_ccy,
                            "mean_gross_wall_clock":stats.get("holding_fraction_seconds",0)/years if years else None,
                            "win_rate":stats.get("wins",0)/stats["trades"] if stats.get("trades") else None,
                            "profit_factor":stats.get("gross_wins",0)/stats["gross_losses"] if stats.get("gross_losses") else None}
                        write_csv(stage_dir/(tag+"-ordini.csv.gz"),ORDER_FIELDS,ledger)
                        write_csv(stage_dir/(tag+".csv.gz"),["date","equity","flow","return","commission","spread","slippage","funding","turnover"],
                                  [(*v,x,*(per_cost[v[0].isoformat()].get(k,0) for k in ("commission","spread","slippage","funding","turnover"))) for v,x in zip(nav,r)])
                        write_json(saved,detail)
                    summary[key],curves[key] = detail,r
                    state["run_count"] += 1
        state["completed"].append(name)
        write_json(checkpoint,state)
        print("Completata",name,flush=True)
    diffs = []
    for family,h in CONFIGS:
        k = f"validazione/{family}-H{h}-base-0"
        diffs.append(np.log1p(curves[k][1:])-np.log1p(curves["validazione/VT-0"][1:]))
    bounds = inference(diffs) or [None]*len(diffs)
    for (family,h),bound in zip(CONFIGS,bounds):
        name = f"{family}-H{h}"
        def get(k):return summary["validazione/"+k]
        fxm,pm = get(name+"-base-0"),get("VT-0")
        passed = fxm["twr"]>pm["twr"]
        gates = dict(base_excess=passed,
            monthly=get(name+"-base-500")["final"]>get("VT-500")["final"],
            adverse=all(get(name+f"-avverso-{n}")["final"]>get("VT-"+str(n))["final"] for n in (0,500)),
            drawdown=fxm["drawdown"]<=0.15,sessions=len(val)>=252,trades=fxm.get("trades",0)>=50,
            uncertainty=bound is not None and bound["simultaneous_lower"]>0,
            complete=not fxm.get("ending_positions") and fxm.get("funding",0) <= 10)
        decision = "scartata" if not passed else ("promettente in validazione" if all(gates.values()) else "inconcludente")
        extra[name] = {"decision":decision,"checks":gates,"bootstrap":bound}
    eligible = [k for k,v in extra.items() if v["decision"]=="promettente in validazione"]
    candidate = max(eligible,key=lambda k:extra[k]["bootstrap"]["mean_log_daily"]) if eligible else None
    write_json(out/"summary.json", {"runs":summary,"inference":extra,"candidate":candidate})
    state.update(holdout="riservato",candidate=candidate,finished=True)
    write_json(checkpoint,state)
    print("Riepilogo",out/"summary.json","candidata",candidate)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fx",type=Path,default=HOME/"fx-h1")
    p.add_argument("--vt",type=Path,default=HOME/"data/vt.csv")
    p.add_argument("--output",type=Path,default=HOME/"FX-01")
    args = p.parse_args()
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with (args.output.parent/("."+args.output.name+".lock")).open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        run(args)
