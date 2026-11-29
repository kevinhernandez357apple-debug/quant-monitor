"""Directly reconstruct the targeted new native stop replies from archived text and bid/ask."""

from collections import defaultdict
from datetime import datetime
import json
import re
import numpy as np
from lean.tradex_audit.independent import parse, digest
from lean.tradex03.independent_quotes import QuoteBook
from lean.tradex03.independent_run import dump, reader
from .replay import ORIGINAL, PRIVATE, PUB, ROOMS


def available(row):
    return (
        int(datetime.fromisoformat(row["edit"] or row["date"]).timestamp()) * 1000
        + 1000
    )


def amend(row):
    parts = row["text"].casefold().split()
    if parts[:2] != ["adjust", "sl"]:
        return None
    nums = parts[2:]
    if nums[:1] == ["to"]:
        nums = nums[1:]
    if len(nums) != 1 or not re.fullmatch(r"\d{3,}(?:\.\d+)?", nums[0]):
        return None
    return float(nums[0])


def sweep(ticket, replies, q):
    start = ticket.known_ms()
    q = q[q["ms"].searchsorted(start) : q["ms"].searchsorted(start + 28 * 3600000)]
    side = ticket.side
    entry_field, exit_field = ("ask", "bid") if side == 1 else ("bid", "ask")
    actions = sorted(
        (available(row), row["id"], price, ratio) for row, price, ratio in replies
    )
    stop = ticket.stop
    opened = None
    deal = None
    events = []
    cursor = 0
    if not len(q):
        raise ValueError("Missing quotes for amended ticket")
    for stamp, rows in batches(q):
        if stamp - (cursor or start) > 60000:
            raise ValueError("Gap in amended ticket")
        cursor = stamp
        if opened is None:
            if stamp >= start + 4 * 3600000:
                raise ValueError("No entry in wait window")
            elig = [
                float(v[entry_field])
                for v in rows
                if ticket.low <= v[entry_field] <= ticket.high
            ]
            if elig:
                opened = stamp
                deal = max(elig) if side == 1 else min(elig)
        if opened is not None:
            if stamp >= opened + 24 * 3600000:
                raise ValueError("No closure in holding window")
            out = rows[exit_field]
            sl = out[side * (out - stop) <= 0]
            target = out[side * (out - ticket.target) >= 0]
            if len(target) and len(sl):
                raise ValueError("Ambiguous tick for amended ticket")
            if len(target) or len(sl):
                events.append(
                    (
                        "sl" if len(sl) else "tp1",
                        stamp,
                        float(min(sl) if side == 1 else max(sl))
                        if len(sl)
                        else ticket.target,
                        1.0,
                    )
                )
                return dict(entered=opened, entry=deal, events=events)
        while actions and actions[0][0] <= stamp:
            _, _, price, ratio = actions.pop(0)
            if price is not None:
                stop = price
                if opened is not None:
                    events.append(("set_stop", stamp, price, None))
            elif opened is not None:
                values = rows[exit_field]
                events.append(
                    (
                        "partial",
                        stamp,
                        float(min(values) if side == 1 else max(values)),
                        ratio,
                    )
                )
    raise ValueError("Censored amended sample")


def batches(q):
    stamps = q["ms"]
    indices = np.flatnonzero(np.diff(stamps)) + 1
    prev = 0
    for end in indices:
        yield int(stamps[prev]), q[prev:end]
        prev = end
    yield int(stamps[prev]), q[prev:]


def main():
    market = QuoteBook()
    # Freeze the reconstruction before accessing the outputs being checked.
    private = {}
    for room in ROOMS:
        raw = [
            json.loads(line)
            for line in (ORIGINAL / "storico" / (room + ".jsonl")).open()
        ]
        by_id = {r["id"]: r for r in raw}
        changes = defaultdict(list)
        for r in raw:
            if not r["post"] or r["forward"] or r["cross_reply"]:
                continue
            price = amend(r)
            parent = by_id.get(r["reply"])
            if price is None or not parent:
                continue
            t = parse(parent, room)
            if t and t.known_ms() <= available(r):
                changes[t].append((r, price, None))
        for t, replies in changes.items():
            for row in raw:
                if (
                    row["reply"] == t.msg
                    and row["post"]
                    and not row["forward"]
                    and not row["cross_reply"]
                ):
                    if re.fullmatch(
                        r"close partial or overall(?: profit)?[.!]?",
                        row["text"].strip().casefold(),
                    ):
                        replies.append((row, None, 0.5))
            private[room + "-" + str(t.msg)] = sweep(t, replies, market.raw[t.symbol])
    sha = dump(PRIVATE / "native-original-check.json.gz", private)
    evidence = reader(PRIVATE / "S1-sources.json.gz")
    expected = {
        room + "-" + str(k)
        for room, items in evidence.items()
        for k in items["changes"]
    }
    if expected != private.keys() or not expected:
        raise ValueError(
            "Directly discovered native stops differ from primary source set"
        )
    profiles = reader(PRIVATE / "S1-paths.json.gz")
    matches = {}
    for room, items in profiles.items():
        for path in items:
            key = room + "-" + str(path["id"])
            if key not in private:
                continue
            item = private[key]
            ops = [
                (e["kind"], e["at"], e["price"], e.get("fraction"))
                for e in path["events"]
            ]
            if (item["entry"], item["entered"], item["events"]) != (
                path["entry"],
                path["entered"],
                ops,
            ):
                raise ValueError("Independent direct path disagrees for " + key)
            matches[room] = matches.get(room, 0) + 1
    dump(
        PUB / "controllo-messaggi.json",
        dict(
            decoded_and_matched=matches,
            paths=len(private),
            events_compared=sum(len(x["events"]) for x in private.values()),
            private_trace_sha256=sha,
            quote_index_sha256=digest(market_file()),
            scope="Direct reply and raw opening text, as-of edited version, independent previously decoded native CSV tick cache, stop/partial/TP events and first-fill time/price. Original channel prices remain private. This specific comparison covers all S1 affected paths. Other scenarios share the derived pre-sizing path between accounting engines.",
        ),
    )


def market_file():
    from lean.tradex03.independent_quotes import WORK

    return WORK / "source-index.json"


if __name__ == "__main__":
    main()
