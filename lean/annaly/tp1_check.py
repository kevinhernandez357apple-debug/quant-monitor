"""Sensibilità retrospettiva Annaly alla chiusura integrale sul primo target."""

import argparse
import json
from pathlib import Path

from .qa_accounts import run as check_account
from .replay import COST, ROOT, Quotes, account, consolidate, path, timelines


def close_first_target(ticket):
    exits = []
    for order in ticket["exits"]:
        if order["action"] == "target":
            if order["leg"] != 0:
                continue
            exits.append({**order, "action": "close"})
            break
        exits.append(order)
        if order["action"] in ("stop", "close", "expiry"):
            break
    return {**ticket, "exits": exits}


def main(output):
    signals = consolidate(
        json.loads((ROOT / "signals.json").read_text()),
        json.loads((ROOT / "duplicate-map.json").read_text()),
    )
    feed = Quotes()
    minutes = timelines(feed)
    reference = json.loads((output / "replay.json").read_text())["scenarios"]
    results = []
    for tariff in ("base", "adverse"):
        cost = COST[tariff]
        for tp in (50, 100):
            paths = [path(s, feed, cost, tp1=tp) for s in signals]
            if tp == 50:
                original, _ = account(paths, feed, cost, 0, minutes)
                assert (
                    abs(
                        original["ending_usd"]
                        - reference[tariff]["accounts"]["0"]["ending_usd"]
                    )
                    < 1e-6
                )
            cut = [close_first_target(item) for item in paths]
            outcome, fills = account(cut, feed, cost, 0, minutes)
            independent = check_account(
                cut,
                ROOT.parent / "market",
                minutes,
                0,
                cost["spread_multiplier"],
                cost["slippage_per_oz_side"],
                cost["commission_per_oz_side"],
                cost["funding_pa"],
                False,
            )
            for field in (
                "ending_usd",
                "closed",
                "win_rate",
                "profit_factor",
                "drawdown_1m",
                "funding_usd",
                "commission_usd",
            ):
                assert abs(outcome[field] - independent[field]) < 1e-6, field
            assert (
                not outcome["open_positions"]
                and abs(outcome["net_usd"] - sum(t["pnl"] for t in fills)) < 1e-6
            )
            results.append(
                dict(
                    tariff=tariff,
                    first_target_pips=tp,
                    profitable_trades=int(sum(t["pnl"] > 0 for t in fills)),
                    **outcome,
                )
            )
    summary = dict(
        period_utc=["2026-09-03", "2026-11-28"],
        distinct_instructions=len(signals),
        study="Retrospective sensitivity. Close all remaining quantity on the first target. "
        "Same stop, explicit updates, costs and sizing as original replay. No deposits. "
        "The global risk budget is recalculated as positions close. "
        "A pip is assumed to be 0.10 USD/oz. The follower's actual execution is unknown.",
        independent_accounting_reconciled=True,
        scenarios=results,
    )
    (output / "verifica-tp1.json").write_text(
        json.dumps(
            summary, indent=2, allow_nan=False, default=lambda value: value.item()
        )
        + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
