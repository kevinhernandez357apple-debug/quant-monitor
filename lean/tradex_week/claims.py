"""Aggregate numbered target announcements against the observable liquidation quote."""

import argparse
import json
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
TICK = np.dtype([("ms", "<i8"), ("bid", "<f8"), ("ask", "<f8")])
CLAIM = re.compile(r"^\s*(?:Hit\s+)?TP\s*([1-9])\b", re.IGNORECASE)


def microseconds(text):
    delta = datetime.fromisoformat(text) - EPOCH
    return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds


def check(versions, received, number, quotes):
    """The interval starts with the latest uninterrupted availability of this side/target."""
    cutoff = microseconds(received)
    prior = [v for v in versions if microseconds(v["received"]) <= cutoff]
    if not prior:
        return "no_level"
    levels = prior[-1]["levels"]
    if len(levels["tp"]) < number:
        return "no_level"
    side = levels["side"]
    if side not in ("buy", "sell") or "target_punteggiatura_ambigua" in levels["flags"]:
        return "ambiguous"
    target = levels["tp"][number - 1]
    for version in reversed(prior):
        previous = version["levels"]
        if (
            previous["side"] != side
            or len(previous["tp"]) < number
            or previous["tp"][number - 1] != target
        ):
            break
        start = microseconds(version["received"])
    # Exchange ticks have millisecond resolution. Keep both boundaries inside the interval.
    lo, hi = (start + 999) // 1000, cutoff // 1000
    times = quotes["ms"]
    segment = quotes[times.searchsorted(lo) : times.searchsorted(hi, side="right")]
    if not len(segment):
        return "no_quotes"
    if side == "buy" and np.any(segment["bid"] >= target):
        return "touched"
    if side == "sell" and np.any(segment["ask"] <= target):
        return "touched"
    if np.diff(np.r_[lo, segment["ms"], hi]).max() > 30000:
        return "gap"
    return "not_seen_by_receipt"


def aggregate(ideas, quotes):
    if not len(quotes) or np.any(np.diff(quotes["ms"]) < 0):
        raise ValueError("A sorted, nonempty quote tape is required")
    if (
        not np.isfinite(quotes["bid"]).all()
        or not np.isfinite(quotes["ask"]).all()
        or np.any(quotes["bid"] <= 0)
        or np.any(quotes["bid"] > quotes["ask"])
    ):
        raise ValueError("Invalid bid/ask prices")
    result = {}
    seen = set()
    for idea in ideas:
        room = idea["room"]
        counts = result.setdefault(room, Counter())
        versions = sorted(idea["versions"], key=lambda v: microseconds(v["received"]))
        for update in idea["updates"]:
            label = CLAIM.match(update["text"])
            if label:
                key = room, update["id"]
                if key in seen:
                    raise ValueError(
                        "A target announcement was associated more than once"
                    )
                seen.add(key)
                counts[check(versions, update["received"], int(label[1]), quotes)] += 1
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "ideas", type=Path, help="Local reviewed idea/version/updates JSON"
    )
    parser.add_argument(
        "tapes",
        nargs="+",
        type=Path,
        help="XAUUSD daily binary tapes in chronological order",
    )
    args = parser.parse_args()
    tape = np.concatenate([np.memmap(p, dtype=TICK, mode="r") for p in args.tapes])
    print(
        json.dumps(
            aggregate(json.loads(args.ideas.read_text()), tape),
            indent=2,
            sort_keys=True,
        )
    )
