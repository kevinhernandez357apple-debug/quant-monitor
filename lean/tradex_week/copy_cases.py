"""Reconstruct selected, isolated, intraday XAU/USD copy sequences.

Case selection and the scope of supported management instructions require manual review.
The reconstructed legs do not represent returns of the complete copy account.

The case file is intentionally local. Results represent isolated conditional paths.
"""

import argparse
import hashlib
import json
import math
import re
from datetime import datetime
from pathlib import Path

import numpy as np

from lean.tradex_week.claims import TICK, microseconds


def receipt(s):
    return (microseconds(s) + 999) // 1000


def replay(idea, tape, delay, spec, until):
    versions = idea["versions"]
    side = {"buy": 1, "sell": -1}[versions[0]["levels"]["side"]]
    fee = spec["commission_separate"]
    slip = spec["market_slip_usd_per_ounce"]
    qty = spec["fixed_ounces_per_leg"]
    cash = spec["cash_assumed"]
    events = [
        (receipt(v["received"]) + delay * 1000, "levels", v["levels"]) for v in versions
    ]
    events += [
        (receipt(v["received"]) + delay * 1000, "update", v["text"])
        for v in idea["updates"]
    ]
    events.sort(key=lambda e: e[0])
    times = tape["ms"]
    first = events[0][0]
    ticks = tape[np.searchsorted(times, first) : np.searchsorted(times, until)]
    active, pending, log = {}, {}, []
    tps, stop, anchor = [], None, None
    initialized = staged = touched = False
    previous = first
    i = 0

    def close(which, price, why):
        nonlocal cash
        entry = active.pop(which)["entry"]
        pnl = qty * side * (price - entry) - qty * fee
        cash += pnl
        log.append({"ms": t, "leg": which, "event": why, "price": price, "pnl": pnl})

    def enter(which, price):
        nonlocal cash
        equity = cash + sum(qty * side * (out - a["entry"]) for a in active.values())
        if (len(active) + 1) * qty * quote * spec[
            "margin_fraction"
        ] > equity - qty * fee:
            log.append(
                {"ms": t, "leg": which, "event": "margin_rejected", "price": price}
            )
            return
        cash -= qty * fee
        active[which] = {
            "entry": price,
            "stop": stop if stop is not None else price - side * 10,
        }
        log.append({"ms": t, "leg": which, "event": "entry", "price": price})

    def protect_at_be():
        for leg in active.values():
            if side * (out - anchor) > 0 and side * (out - leg["entry"]) > 0:
                leg["stop"] = side * max(side * leg["stop"], side * leg["entry"])

    for r in ticks:
        t = int(r["ms"])
        quote, out = (
            (float(r["ask"]), float(r["bid"]))
            if side == 1
            else (float(r["bid"]), float(r["ask"]))
        )
        if (active or pending or not initialized) and t - previous > 1000 * spec[
            "max_quote_gap_seconds"
        ]:
            return {"status": "quote_gap", "events": log, "asof_ms": previous}
        previous = t
        # Work resting at the previous tick has priority over changes arriving at this tick.
        for leg, position in list(active.items()):
            if side * (out - position["stop"]) <= 0:
                close(leg, out - side * slip, "stop")
            elif tps and side * (out - tps[-1]) >= 0:
                close(leg, out, "last_target")
        if tps and side * (out - tps[0]) >= 0 and not touched:
            touched = True
            if pending:
                log.append(
                    {"ms": t, "event": "cancel_pending_at_tp1", "count": len(pending)}
                )
                pending.clear()
        for leg, price in list(pending.items()):
            if side * (quote - price) <= 0:
                enter(leg, quote)
                del pending[leg]
        while i < len(events) and events[i][0] <= t:
            _, kind, payload = events[i]
            i += 1
            if kind == "levels":
                if not initialized:
                    initialized = True
                    enter("first", quote + side * slip)
                    if "first" not in active:
                        return {"status": "initial_margin", "events": log}
                    anchor = active["first"]["entry"]
                if (
                    payload["sl"] is None
                    or not payload["tp"]
                    or payload["lo"] is None
                    or payload["hi"] is None
                ):
                    continue
                new_stop = payload["sl"]
                if 5 <= side * (anchor - new_stop) <= 15 and stop != new_stop:
                    stop = new_stop
                    for a in active.values():
                        a["stop"] = stop
                tps = payload["tp"]
                if not staged:
                    staged = True
                    pending["middle"] = (payload["lo"] + payload["hi"]) / 2
                    pending["edge"] = payload["lo"] if side == 1 else payload["hi"]
            elif match := re.search(r"^\s*SL to (\d{4}(?:\.\d+)?)", payload, re.IGNORECASE):
                stop = float(match[1])
                for a in active.values():
                    a["stop"] = stop
            elif "close partial" in payload.lower():
                if active:
                    best = max(
                        active, key=lambda leg: side * (out - active[leg]["entry"])
                    )
                    if side * (out - active[best]["entry"]) > 0:
                        close(best, out - side * slip, "partial_best")
                if "set be" in payload.lower():
                    protect_at_be()
            elif "set be" in payload.lower():
                protect_at_be()
            elif (
                "all in blue" in payload.lower()
                or "all entries blue" in payload.lower()
            ):
                for a in active.values():
                    protective = (
                        a["entry"]
                        if side * (out - a["entry"]) > 0
                        else (a["stop"] + a["entry"]) / 2
                    )
                    if side * (out - protective) > 0:
                        a["stop"] = side * max(side * a["stop"], side * protective)
        if "first" in active:
            a = active["first"]
            rise = side * (out - anchor)
            if rise >= 3:
                lock = anchor + side * (math.floor(rise + 1e-10) - 3)
                a["stop"] = side * max(side * a["stop"], side * lock)
        if staged and not active and not pending:
            break
    if not ticks.size:
        return {"status": "no_quotes", "events": log}
    if (active or pending) and until - previous > 1000 * spec["max_quote_gap_seconds"]:
        return {"status": "incomplete_quote_tail", "events": log, "asof_ms": previous}
    floating = sum(qty * side * (out - a["entry"]) for a in active.values())
    realized = cash - spec["cash_assumed"]
    return {
        "status": "open" if active or pending else "flat",
        "cash": cash,
        "realized": realized,
        "floating_at_quote": floating,
        "open_legs": list(active),
        "pending": list(pending),
        "events": log,
        "asof_ms": previous,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cases", "ideas", "tape", "output"):
        parser.add_argument(name, type=Path)
    opt = parser.parse_args()
    spec = json.loads(opt.cases.read_text())
    for source in (opt.ideas, opt.tape):
        with source.open("rb") as f:
            if (
                hashlib.file_digest(f, "sha256").hexdigest()
                != spec["inputs"][source.name]
            ):
                raise ValueError(f"Frozen input changed: {source.name}")
    ideas = sorted(
        (i for i in json.loads(opt.ideas.read_text()) if i["room"] == spec["room"]),
        key=lambda i: receipt(i["first_receipt"]),
    )
    tape = np.memmap(opt.tape, dtype=TICK, mode="r")
    if (
        len(tape) == 0
        or np.any(np.diff(tape["ms"]) < 0)
        or not np.isfinite(tape["bid"]).all()
        or not np.isfinite(tape["ask"]).all()
        or np.any(tape["ask"] < tape["bid"])
        or np.any(tape["bid"] <= 0)
    ):
        raise ValueError("Invalid bid/ask tape")
    rows = []
    for ident in spec["roots"]:
        k = next(n for n, idea in enumerate(ideas) if idea["root"] == ident)
        idea = ideas[k]
        if datetime.fromisoformat(idea["first_receipt"]) < datetime.fromisoformat(
            spec["published_rules"]
        ):
            raise ValueError("Instruction postdates case")
        end = receipt(idea["first_receipt"]) + 3600000
        if k + 1 < len(ideas):
            end = min(end, receipt(ideas[k + 1]["first_receipt"]))
        for delay in spec["delays_seconds"]:
            result = replay(idea, tape, delay, spec, end)
            rows.append(dict(root=ident, delay=delay, **result))
    with opt.output.open("x") as f:
        json.dump(rows, f, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
