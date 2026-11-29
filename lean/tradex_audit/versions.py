"""Build a follower timeline once per native root, from local receipt time and retained versions."""

from collections import Counter, defaultdict
from pathlib import Path
from datetime import datetime, timezone, timedelta
import argparse
import re
import numpy as np
from lean.annaly.quotes import DT
from lean.tradex03.parser_correction import prospective_text
from lean.tradex04.management import actions
from lean.astra_revision.design import save
from lean.astra_revision.prospective import collection
from .account import run
from contextlib import closing
import json, sqlite3
from .parser import fields, ms, instructions
from .history import ROOT
from .paths import HORIZON, Prices, path


def change(a, b):
    if a is None:
        return ["completion"] if b else ["insufficient"]
    if b is None:
        return ["removed_or_comment"]
    keys = {
        "side": "direction",
        "symbol": "instrument",
        "lo": "zone",
        "hi": "zone",
        "sl": "stop",
        "targets": "target",
        "style": "order_type",
    }
    out = {name for k, name in keys.items() if a[k] != b[k]}
    return sorted(out) or ["same_economic_fields"]


# The historical decoder stays unchanged for instructions rooted before the release.
STOP_REPLY_V4_MS = ms("2026-11-29T01:05:00+00:00")


def native_reply_root(room, row, known_rows, roots):
    parent = row["reply"]
    seen = {row["id"]}
    while parent and parent not in seen:
        if (room, parent) in roots:
            return room, parent
        seen.add(parent)
        ancestor = known_rows.get((room, parent))
        if not isinstance(ancestor, int):
            break
        parent = ancestor
    return None


def assemble(revisions, baseline, *, apply_stop_v4=False):
    roots = {}
    ops = defaultdict(list)
    counts = Counter()
    known_rows = {}
    previous = {}
    seen_ops = {}
    server_times = {}
    for r in sorted(revisions, key=lambda v: (ms(v["received"]), v["seq"])):
        data = json.loads(r["payload"])
        room = r["room"]
        i = data["id"]
        key = (room, i)
        at = ms(r["received"]) + 1000
        if ms(data["date"]) < baseline:
            continue
        if not data["post"] or data["forward"] or data["cross_reply"]:
            continue
        # Post-activation edits seen without an earlier version never establish a follower entry.
        if key not in known_rows and data["edit"] and r["kind"] != "new":
            known_rows[key] = "first_version_missing"
            counts["first_version_missing"] += 1
        if known_rows.get(key) == "first_version_missing":
            continue
        server = ms(data["edit"] or data["date"])
        if server < server_times.get(key, 0):
            counts["older_version_received_late"] += 1
            continue
        server_times[key] = server
        material = (data["text"], data["edit"], data["media_id"])
        if previous.get(key) == material:
            continue
        prior = previous.get(key)
        previous[key] = material
        parsed = instructions(data["text"])
        linked = native_reply_root(room, data, known_rows, roots) if data["reply"] else None
        if apply_stop_v4 and linked and roots[linked]["published"] >= STOP_REPLY_V4_MS:
            item = actions(data["text"])
            if item and item[0] == "stop" and item not in parsed and (
                roots[linked]["symbol"] not in {"BTCUSD", "XAUUSD"} or item[1] >= 100
            ):
                parsed.append(item)
        new_ops = [op for op in parsed if op not in seen_ops.get(key, [])]
        seen_ops[key] = parsed
        if prior:
            if (
                re.sub(r"\W+", "", prior[0]).casefold()
                == re.sub(r"\W+", "", data["text"]).casefold()
            ):
                counts["format_or_metadata"] += 1
            elif re.search(
                r"(?i)\bTP\s*\d+\s*(?:HIT|REACHED|✅)|[+−-]\s*\d+\s*PIPS", data["text"]
            ):
                counts["contains_result_update"] += 1
            for op, _ in new_ops:
                counts["edit_operation_" + op] += 1
        if data["reply"]:
            known_rows[key] = data["reply"]
            if linked and new_ops:
                ops[linked].append(dict(id=r["seq"], at=at, ops=new_ops))
            continue
        known_rows[key] = "seen"
        current = fields(dict(data, text=prospective_text(data)))
        if key not in roots:
            if current:
                current["known"] = at
                current["first_receipt"] = r["received"]
                roots[key] = current
                counts["first_complete"] += 1
            else:
                counts["incomplete_observation"] += 1
                if new_ops:
                    candidates = [
                        k
                        for k, signal in roots.items()
                        if k[0] == room
                        and k[1] < i
                        and 0 <= ms(data["date"]) - signal["published"] < HORIZON
                    ]
                    if len(candidates) == 1:
                        ops[candidates[0]].append(dict(id=r["seq"], at=at, ops=new_ops))
                        counts["context_management"] += 1
                    else:
                        counts["unassigned_management"] += 1
            continue
        prev = known_rows.get((room, i, "last"), roots[key])
        labels = change(prev, current)
        counts.update(labels)
        if current and labels != ["same_economic_fields"]:
            ops[key].append(dict(id=r["seq"], at=at, ops=[("levels", current)]))
        if new_ops:
            ops[key].append(dict(id=r["seq"], at=at, ops=new_ops))
        elif current is None and labels == ["removed_or_comment"]:
            counts["unresolved_semantic_revision"] += 1
        if current:
            known_rows[room, i, "last"] = current
    return roots, ops, counts


def main(summary_path):
    private = ROOT / "prospettico-inizio.json"
    if not private.exists():
        raise FileNotFoundError(private)
    with closing(
        sqlite3.connect((ROOT / "arrivi.sqlite3").as_uri() + "?mode=ro", uri=True)
    ) as db:
        db.row_factory = sqlite3.Row
        rows = list(db.execute("select * from revisions order by seq"))
    start = json.loads(private.read_text())["activation_ms"]
    roots, updates, counts = assemble(rows, start)
    market = Prices()
    # Daily files are immutable inputs once published by the feed. Until the
    # entire horizon is covered, do not book a loss or an artificial expiry.
    today = datetime.now(timezone.utc).date()
    cached = {}
    books = defaultdict(dict)
    for (room, i), s in roots.items():
        first = datetime.fromtimestamp(s["known"] / 1000, timezone.utc).date()
        end = s["known"] + HORIZON + 60001
        last = datetime.fromtimestamp(end / 1000, timezone.utc).date()
        symbol = s["symbol"]
        day = first
        complete = True
        while day <= last:
            k = (symbol, day)
            if k not in cached:
                folder = ROOT / "forward-quotes" / symbol
                folder.mkdir(mode=0o700, parents=True, exist_ok=True)
                file = collection(day, folder, symbol) if day < today else None
                cached[k] = bool(file and file.stat().st_size)
                if cached[k]:
                    market.sets["forward", symbol].append(np.memmap(file, DT, "r"))
            complete &= cached[k]
            day += timedelta(days=1)
        for mode in ("static", "managed"):
            if complete:
                q = market.interval("forward", symbol, s["known"], end)
                result = path(s, q, updates[room, i], mode, "instruction")
            else:
                result = dict(id=i, status="waiting_for_daily_quotes")
            books[room].setdefault(mode, []).append(result)
    save(ROOT / "prospective-paths.json", books)
    accounts = {
        room: {
            mode: run(paths, market, "forward")["summary"]
            for mode, paths in models.items()
        }
        for room, models in books.items()
    }
    summary = dict(
        activation_ms=start,
        last_received=max((r["received"] for r in rows), default=None),
        retained=dict(Counter(r["kind"] for r in rows)),
        distinct_rooms=len({r["room"] for r in rows}),
        post_activation_counts=dict(counts),
        complete_follower_tickets=len(roots),
        states={
            mode: dict(
                Counter(x["status"] for models in books.values() for x in models[mode])
            )
            for mode in ("static", "managed")
        },
        accounts_usd=accounts,
        latency_rule="actual observed timestamp plus one second simulated order delay; a first edited recovery cannot backdate a signal",
    )
    save(summary_path, summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--summary", type=Path, default=ROOT / "prospective-summary.json"
    )
    main(parser.parse_args().summary)
