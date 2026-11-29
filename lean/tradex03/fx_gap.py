"""Isolate the 60s quiet-quote assumption after an already financed FX entry."""

import gzip, json
import numpy as np
from .accounts import Market, books
from .paths import PRIVATE, PUBLIC, ROOMS, HOUR, cohort, save
from lean.tradex_audit.paths import path


def main():
    with gzip.open(PRIVATE / "paths/e4h24-managed.json.gz", "rt") as f:
        paths = json.load(f)
    market = Market()
    marks = []
    for room in ROOMS:
        signals, updates = cohort(room)
        for i, old in enumerate(paths[room]):
            if old["status"] != "gap_open" or old["symbol"] not in (
                "EURUSD",
                "GBPUSD",
                "USDCAD",
            ):
                continue
            s = signals[old["id"]]
            start = s["known"]
            end = old["entered"] + 24 * HOUR
            quotes = market.interval("exness", s["symbol"], start, end + 180001)
            new = path(
                s,
                quotes,
                updates[old["id"]],
                "managed",
                horizon_ms=end - start,
                gap_ms=180000,
            )
            if new.get("entered") != old["entered"] or new.get("entry") != old["entry"]:
                raise ArithmeticError("The quiet-quote sensitivity changed the entry")
            if new["status"] not in ("tp1", "sl", "manual", "time"):
                after = market.interval("exness", s["symbol"], old["entered"], end)
                breaks = np.flatnonzero(np.diff(after["ms"]) > 180000)
                at = (
                    int(after["ms"][breaks[0] if len(breaks) else -1]) + 180000
                    if new["status"] == "gap_open"
                    else new["uncertain_at"]
                )
                quote = market.interval("exness", s["symbol"], at, at + 7 * 24 * HOUR)
                new.update(
                    uncertain_at=at,
                    observation_end=min(end, market.latest[s["symbol"]]),
                    account_exit=dict(
                        at=int(quote[0]["ms"]),
                        price=float(quote[0]["bid" if s["side"] == 1 else "ask"]),
                    )
                    if len(quote)
                    else None,
                )
            paths[room][i] = new
            marks.append(
                dict(
                    room=room,
                    original_gap_seconds=(
                        old["account_exit"]["at"] - old["uncertain_at"] + 60000
                    )
                    / 1000
                    if old["account_exit"]
                    else None,
                    new_state=new["status"],
                )
            )
    save(PRIVATE / "fx-gap-paths.json.gz", paths)
    save(
        PUBLIC / "fx-gap.json",
        dict(path_changes=marks, books=books(market, paths, "e4h24-fx180")),
    )


if __name__ == "__main__":
    main()
