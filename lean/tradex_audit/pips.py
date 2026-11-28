"""Match claims to an individual root and a time without adding successive target reports."""

from collections import Counter, defaultdict
from pathlib import Path
import json
from .history import ROOT
from .account import usd, SLIP
from .parser import collect
from .paths import Prices, GAP
import numpy as np
from quant_monitor.sources import ROOMS


def analyze():
    feed = Prices()
    out = {}
    for room in ROOMS:
        _, signals, _, claims, _ = collect(room)
        book = json.loads(
            (ROOT / "ledger" / f"{room}-exness_all_zone-managed.json").read_text()
        )
        paths = {p["id"]: p for p in book["paths"]}
        acct = book["account"]
        results = Counter()
        fills = defaultdict(list)
        selected = {}
        unit_checks = defaultdict(Counter)
        claims_by_symbol = defaultdict(Counter)
        for e in acct["events"]:
            fills[e["id"]].append(e)
        for c in sorted(claims, key=lambda c: (c["at"], c["id"])):
            k = c["root"]
            if k not in paths or not c["pips"]:
                continue
            p = paths[k]
            sym = p["symbol"]
            if sym == "BTCUSD":
                results["BTC_pip_undefined"] += 1
                continue
            value = c["pips"][0]
            if value <= 0 or "entered" not in p:
                continue
            if c["at"] < p["entered"]:
                results["claim_before_model_entry"] += 1
                continue
            if c["at"] - p["entered"] > 86400000:
                results["claim_beyond_24h"] += 1
                continue
            # First positive signed claim only. Do not sum repeated or running pip reports.
            if k in selected:
                results["repeated_reports_for_root"] += 1
                continue
            selected[k] = value
            claims_by_symbol[sym]["distinct_positive_claims"] += 1
            q = feed.interval("exness", sym, p["entered"], c["at"] + 1)
            if not len(q) or np.any(
                np.diff(q["ms"], prepend=p["entered"], append=c["at"]) > GAP
            ):
                results["path_unknown"] += 1
                continue
            excursion = float(
                max(
                    p["side"]
                    * ((q["bid"] if p["side"] == 1 else q["ask"]) - p["entry"])
                )
            )
            after = [
                e
                for e in p["events"]
                if e["kind"] != "set_stop" and e.get("fraction") == 1
            ]
            if after and c["at"] >= after[-1]["at"]:
                results["claim_after_full_model_exit"] += 1
            for step in (0.1, 0.01) if sym == "XAUUSD" else (0.0001,):
                unit_checks[f"{sym}_{step}"][
                    "reached_by_claim"
                    if excursion + 1e-9 >= value * step
                    else "not_reached_by_claim"
                ] += 1
            if str(k) in acct["closed"]:
                net = acct["closed"][str(k)]["net"]
                results[
                    "positive_claim_net_loss"
                    if net < 0
                    else "positive_claim_net_flat_or_win"
                ] += 1
                claims_by_symbol[sym]["linked_closed"] += 1
        reconciliation = {}
        for sym in sorted({p["symbol"] for p in paths.values()}):
            fee = total = gross = 0.0
            pip_unweighted = pip_weighted = 0.0
            n = 0
            positive = negative = 0
            for key, v in acct["closed"].items():
                k = int(key)
                p = paths[k]
                if p["symbol"] != sym:
                    continue
                events = fills[k]
                entry = next(x for x in events if x["kind"] == "entry")
                n += 1
                per = 0.0
                for x in events:
                    if x["kind"] == "entry":
                        continue
                    if x["kind"] == "carry_estimate":
                        fee -= x["delta"]
                        continue
                    outpx = x["price"] + (
                        0 if x["kind"].startswith("tp") else p["side"] * SLIP[sym]
                    )
                    move = (outpx - p["entry"]) * p["side"]
                    gross += usd(x["qty"] * move, sym, outpx)
                    per += x["qty"] / entry["qty"] * move
                    if sym != "BTCUSD":
                        pip_weighted += (
                            x["qty"] * move / (0.1 if sym == "XAUUSD" else 0.0001)
                        )
                if sym != "BTCUSD":
                    pip_unweighted += per / (0.1 if sym == "XAUUSD" else 0.0001)
                total += v["net"]
                positive += v["net"] > 0
                negative += v["net"] < 0
            reconciliation[sym] = dict(
                n=n,
                profitable=positive,
                losses=negative,
                gross_bidask_usd=gross,
                model_slippage_including_conversion_usd=gross - total - fee,
                carry_usd=fee,
                net_usd=total,
                sum_size_weighted_exit_pips_per_ticket=pip_unweighted
                if sym != "BTCUSD"
                else None,
                position_units_times_pips=pip_weighted if sym != "BTCUSD" else None,
            )
        assert (
            abs(
                sum(x["net_usd"] for x in reconciliation.values())
                - (acct["summary"]["cash_usd"] - 1000)
            )
            < 1e-6
            or acct["summary"]["open_positions"]
        )
        out[room] = dict(
            claim_filter="First explicitly signed positive pip statement per linked root only, within 24h of model entry. Compare cumulative executable-side excursion up to claim including time after model exit. A compatible movement does not certify a fill.",
            claims_by_symbol=dict(claims_by_symbol),
            results=dict(results),
            pip_convention_sensitivity=dict(unit_checks),
            realized_by_instrument=reconciliation,
        )
    Path("risultati/TRADEX-02/pip-e-denaro.json").write_text(
        json.dumps(out, indent=2) + "\n"
    )


if __name__ == "__main__":
    analyze()
