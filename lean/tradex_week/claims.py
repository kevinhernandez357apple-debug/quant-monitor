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
ASSET = r"USD|EUR|GBP|JPY|CHF|CAD|NZD|AUD|XAU|XAG|BTC|ETH|SOL|USDT|USDC"
PAIR = re.compile(rf"\b({ASSET})\s*/?\s*({ASSET})\b", re.IGNORECASE)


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
    symbol = prior[-1].get("quote_symbol")
    if isinstance(quotes, dict):
        if symbol is None:
            return "unknown_symbol"
        if symbol not in quotes:
            return "no_quotes"
        quotes = quotes[symbol]
    for version in reversed(prior):
        previous = version["levels"]
        if (
            version.get("quote_symbol") != symbol
            or previous["side"] != side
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


def validate_quotes(quotes):
    if not len(quotes) or np.any(np.diff(quotes["ms"]) < 0):
        raise ValueError("A sorted, nonempty quote tape is required")
    if (
        not np.isfinite(quotes["bid"]).all()
        or not np.isfinite(quotes["ask"]).all()
        or np.any(quotes["bid"] <= 0)
        or np.any(quotes["bid"] > quotes["ask"])
    ):
        raise ValueError("Invalid bid/ask prices")


def versioned_symbols(versions, fallback):
    """Determine the instrument from each version as it arrives, retaining prior context."""
    symbol = fallback
    result = []
    for version in sorted(versions, key=lambda v: microseconds(v["received"])):
        text = version.get("txt", version.get("text", ""))
        pairs = {a.upper() + b.upper() for a, b in PAIR.findall(text)}
        if re.search(r"\b(?:gold|oro)\b", text, re.IGNORECASE):
            pairs.add("XAUUSD")
        explicit = version["levels"].get("symbol") or version.get("symbol")
        if explicit:
            pairs.add(explicit.upper().replace("/", ""))
        if pairs:
            symbol = next(iter(pairs)) if len(pairs) == 1 else None
        result.append({**version, "quote_symbol": symbol})
    return result


def outcomes(ideas, quotes, room_symbols=None):
    """Yield distinct numbered announcements, routing by symbol known at receipt."""
    legacy_gold_tape = not isinstance(quotes, dict)
    if legacy_gold_tape:
        # The historical positional CLI accepted XAUUSD tapes only.
        quotes = {"XAUUSD": quotes}
    for tape in quotes.values():
        validate_quotes(tape)
    if room_symbols is None:
        room_symbols = {"NINJA": "XAUUSD"}
    owners = {}
    seen = set()
    for idea_index, idea in enumerate(ideas):
        room = idea["room"]
        fallback = room_symbols.get(room, "XAUUSD" if legacy_gold_tape else None)
        versions = versioned_symbols(idea["versions"], fallback)
        for update in sorted(idea["updates"], key=lambda u: microseconds(u["received"])):
            label = CLAIM.match(update["text"])
            if label:
                key = room, update["id"]
                if owners.setdefault(key, idea_index) != idea_index:
                    raise ValueError(
                        "A target announcement was associated more than once"
                    )
                number = int(label[1])
                claim = room, update["id"], number
                if claim in seen:
                    continue
                seen.add(claim)
                yield claim, check(versions, update["received"], number, quotes)


def aggregate(ideas, quotes):
    ideas = list(ideas)
    result = {idea["room"]: Counter() for idea in ideas}
    for (room, _, _), status in outcomes(ideas, quotes):
        result[room][status] += 1
    return result


def load_tape(paths):
    parts = [np.memmap(path, dtype=TICK, mode="r") for path in paths if path.stat().st_size]
    if not parts:
        raise ValueError("No tick records in the supplied paths")
    return np.concatenate(parts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "ideas", type=Path, help="Local reviewed idea/version/updates JSON"
    )
    parser.add_argument(
        "tapes",
        nargs="*",
        type=Path,
        help="XAUUSD daily binary tapes in chronological order",
    )
    parser.add_argument("--quotes-dir", type=Path,
                        help="Directory with symbol subdirectories containing dated *.ticks files")
    args = parser.parse_args()
    if bool(args.tapes) == bool(args.quotes_dir):
        parser.error("Supply either positional XAUUSD files or --quotes-dir")
    if args.quotes_dir:
        tape = {}
        for directory in sorted(args.quotes_dir.iterdir()):
            if directory.is_dir():
                files = sorted(directory.glob("*.ticks"))
                if any(path.stat().st_size for path in files):
                    tape[directory.name.upper()] = load_tape(files)
        if not tape:
            parser.error("No symbol subdirectories with nonempty *.ticks files")
    else:
        tape = load_tape(args.tapes)
    print(
        json.dumps(
            aggregate(json.loads(args.ideas.read_text()), tape),
            indent=2,
            sort_keys=True,
        )
    )
