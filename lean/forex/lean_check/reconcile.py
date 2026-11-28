"""Confronta gli eseguiti della campagna con l'esecuzione indipendente in LEAN."""
import argparse
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
import json
import math
from pathlib import Path
from lean.forex import engine


def check(run, data):
    sample = json.loads((run / "storage/check.json").read_text())
    summary = json.loads((run / "QuantMonitor-summary.json").read_text())
    if summary["state"]["Status"] != "Completed" or sample["open_positions"]:
        raise ValueError("Il controllo richiede un backtest completato e posizioni chiuse.")
    first, last = date(2010, 1, 11), date(2010, 1, 29)
    # Il PAC non partecipa a questo collaudo degli ordini. Si riutilizzano le chiusure
    # della borsa USA per le sole osservazioni giornaliere. Il 18/1 era chiusa per MLK.
    sessions = {}
    d = first
    while d <= last:
        if d.weekday() < 5 and d != date(2010,1,18):
            sessions[d] = (None, datetime.combine(d, time(21), timezone.utc).timestamp())
        d += timedelta(days=1)
    quotes = {p: engine.load_quotes(data/(p+".csv.gz"), last) for p in engine.PAIRS}
    signals = {p: engine.decision_series(q,1) for p,q in quotes.items()}
    stream = engine.events(quotes, signals, "trend", sessions)
    nav, stats, log, by_pair, _, _ = engine.simulate(quotes, stream, sessions, 0, engine.BASE, True)
    def key(stamp, pair, side):
        return datetime.fromisoformat(stamp), pair, side
    simulated = {key(t[1],t[2],t[3]):t for t in log}
    filled = {key(t["time"],t["pair"],t["action"]):t for t in sample["orders"]}
    if len(filled) != len(sample["orders"]) or len(simulated) != len(log):
        raise ValueError("Chiavi ordine duplicate, confronto ambiguo.")
    same = simulated.keys() & filled.keys()
    unmatched = [str(x) for x in sorted(simulated.keys() ^ filled.keys())]
    delta = Counter()
    by_currency = Counter()
    entry_price = {}
    fee_total = 0.0
    for k, o in sorted(filled.items()):
        pnl_ccy = o["pair"][3:]
        if o["action"] == "open":
            entry_price[o["pair"]] = o
        else:
            entry = entry_price.pop(o["pair"])
            by_currency[pnl_ccy] += entry["base_units"] * (o["fill"] - entry["fill"])
        fee_total += o["fee_usd"]
        if k in same:
            s = simulated[k]
            for label, field, i in (("units","base_units",4),("bid","bid",5),("ask","ask",6),
                                    ("fill","fill",7),("fee_usd","fee_usd",8)):
                delta[label] = max(delta[label], abs(o[field]-s[i]))
    expected_usd = 10000 + by_currency["USD"] - fee_total
    cash = sample["cash"]
    if not math.isclose(expected_usd, cash["USD"]["amount"], abs_tol=1e-7):
        raise ValueError("Perdite, utili e commissioni non quadrano con i contanti USD in LEAN.")
    if not math.isclose(by_currency["JPY"], cash["JPY"]["amount"], abs_tol=1e-7):
        raise ValueError("Utile/perdita JPY non quadra con i contanti LEAN.")
    expected_lean = expected_usd + by_currency["JPY"] * cash["JPY"]["usd_rate"]
    if not math.isclose(expected_lean, sample["end_value_usd"], abs_tol=1e-7):
        raise ValueError("Valore finale LEAN non riconciliato.")
    if entry_price or stats.get("ending_positions") or stats.get("rollovers"):
        raise ValueError("Posizioni incomplete o overnight sul campione di collaudo.")
    out = dict(window=[first.isoformat(),last.isoformat()], strategy="FX-01 trend H1 costi base",
               lean_fills=len(filled), campaign_fills=len(simulated), matching_time_pair_action=len(same),
               unmatched=unmatched, absolute_max_order_differences=dict(delta), realised_before_fees_by_currency=dict(by_currency),
               fees_usd=fee_total, campaign_fees_usd=stats["commission"], lean_final_usd=sample["end_value_usd"],
               reconciled_lean_final_usd=expected_lean, campaign_final_usd=nav[-1][1], campaign_profit_by_pair_usd=by_pair,
               lean_yen_final_conversion=cash["JPY"]["usd_rate"])
    if unmatched or any(v>1e-7 for v in delta.values()) or len(filled)==0:
        raise ValueError("Disallineamento tra ordini\n"+json.dumps(out, indent=2))
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("lean_run",type=Path)
    p.add_argument("canonical_csv",type=Path)
    args = p.parse_args()
    print(json.dumps(check(args.lean_run,args.canonical_csv), indent=2))
