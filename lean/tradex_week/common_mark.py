"""Value the observed accounts at one common time, using the last liquidation quote."""

import argparse
import csv
import json
from datetime import datetime
from pathlib import Path

import numpy as np

from .claims import TICK, microseconds


def summaries(folder, scenarios, at):
    if datetime.fromisoformat(at).utcoffset() is None:
        raise ValueError("An explicit timezone is required")
    t = microseconds(at) // 1000
    day = str(np.datetime64(t, "ms"))[:10]
    ledgers = json.loads((folder / "private/ledger.json").read_text())
    paths = json.loads((folder / "private/paths.json").read_text())
    coverage = json.loads((folder / "public/conti.json").read_text())
    manifest = json.loads((folder / "public/input-manifest.json").read_text())
    if not (
        microseconds(manifest["start_utc"]) // 1000
        <= t
        <= microseconds(manifest["cutoff_utc"]) // 1000
    ):
        raise ValueError("Instant is outside the frozen study window")
    tapes = {}
    for scenario in scenarios:
        for name, book in ledgers[scenario].items():
            unknown = coverage[scenario][name]["coverage"].get("pending_from_ms")
            if unknown is not None and t >= unknown:
                raise ValueError(
                    f"{scenario}/{name}: censored before the requested instant"
                )
            ledger = book["ledger"]
            initial = ledger["summary"]["initial_usd"]
            cash = initial + sum(e["delta"] for e in ledger["events"] if e["at"] <= t)
            open_count = closed = 0
            floating = 0.0
            max_age = None
            for ticket in book["details"]:
                if not ticket["admitted"] or ticket["entry_ms"] > t:
                    continue
                exits = [
                    e
                    for e in ticket["exits"]
                    if e["at"] <= t and e["kind"] != "carry_estimate"
                ]
                units = ticket["quantity"] - sum(e["qty"] for e in exits)
                if abs(units) < 1e-8:
                    closed += 1
                    continue
                if units < 0:
                    raise ValueError("Exit quantity exceeded entry")
                open_count += 1
                key = f"{ticket['room']}-{ticket['root']}"
                symbol = paths[scenario][key]["root"]["symbol"]
                if not symbol.endswith("USD"):
                    raise ValueError("Only USD-quoted instruments are supported")
                if symbol not in tapes:
                    source = folder / "private/quotes" / symbol / (day + ".ticks")
                    tapes[symbol] = np.memmap(source, dtype=TICK, mode="r")
                tape = tapes[symbol]
                i = tape["ms"].searchsorted(t, side="right") - 1
                if i < 0 or t - tape[i]["ms"] > 60000:
                    raise ValueError("No current quote at the common cutoff")
                age = int(t - tape[i]["ms"])
                max_age = age if max_age is None else max(age, max_age)
                side = ticket["direction"]
                price = float(tape[i]["bid" if side == 1 else "ask"])
                floating += units * side * (price - ticket["model_entry"])
            yield {
                "scenario": scenario,
                "account": name,
                "asof": at,
                "initial_usd": initial,
                "closed": closed,
                "open": open_count,
                "cash_usd": round(cash, 6),
                "realized_usd": round(cash - initial, 6),
                "floating_usd": round(floating, 6),
                "nav_usd": round(cash + floating, 6),
                "oldest_mark_ms": max_age,
            }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("asof")
    p.add_argument("output", type=Path)
    p.add_argument("scenarios", nargs="+")
    args = p.parse_args()
    rows = list(summaries(args.folder, args.scenarios, args.asof))
    with args.output.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
