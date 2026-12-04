"""Reconcile five room ledgers using available message revisions and immutable bid/ask snapshots."""

import argparse
import csv
import hashlib
import json
import re
import sqlite3
from collections import Counter, defaultdict
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from unittest.mock import patch

from lean.tradex03.accounts import FACTOR, ROOMS, intraposition
from lean.tradex04 import forward
from lean.tradex04.management import actions
from lean.tradex_audit import account
from lean.tradex_audit.history import ROOT
from lean.tradex_audit.parser import ms
from lean.tradex_audit.paths import path
from lean.tradex_audit.versions import STOP_REPLY_V4_MS, assemble

START = ms("2026-11-29T23:00:00+00:00")
END = ms("2026-12-02T00:07:00+00:00")


def dumps(p, value):
    p.write_text(
        json.dumps(
            value,
            indent=2,
            allow_nan=False,
            default=lambda v: v.item() if hasattr(v, "item") else str(v),
        )
    )


def wall(t):
    return datetime.fromtimestamp(t / 1000, UTC).isoformat()


def data(datafile, end=END):
    with sqlite3.connect(datafile.as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        return [
            dict(r)
            for r in db.execute(
                "select * from revisions where received<=? order by seq", (wall(end),)
            )
        ]


def context(rows, lookback_hours=1):
    remembered = {}
    assigned = set()
    out = []
    for r in sorted(rows, key=lambda a: (ms(a["received"]), a["seq"])):
        d = json.loads(r["payload"])
        t = d["text"]
        room = r["room"]
        key = (room, d["id"])
        at = ms(r["received"])
        if (
            room == "NINJA"
            and d["post"]
            and not (d["reply"] or d["forward"] or d["cross_reply"])
            and ms(d["date"]) >= START
        ):
            has_symbol = re.search(
                r"\b(XAU\s*/?\s*USD|GOLD|BTC\s*/?\s*USD)\b", t, re.IGNORECASE
            )
            explicit_dir = re.search(
                r"(?im)^\s*(?:(?:XAUUSD!?|GOLD|BTCUSD!?)\s+)?(?:BUY|SELL)(?:\s+(?:GOLD|BTCUSD|XAUUSD))?\s+NOW\b",
                t,
            )
            implicit = re.search(r"(?im)^\s*(?:BUY|SELL)\s+NOW\s*(?=\d|$)", t)
            if has_symbol and explicit_dir:
                remembered[room] = (
                    at,
                    "gold" if "BTC" not in has_symbol[1].upper() else "btc",
                )
            if (
                not has_symbol
                and implicit
                and (
                    key in assigned
                    or (
                        room in remembered
                        and 0 <= at - remembered[room][0] <= lookback_hours * 3600000
                        and remembered[room][1] == "gold"
                    )
                )
            ):
                assigned.add(key)
                d = dict(d, text="XAUUSD! " + t)
                r = dict(r, payload=json.dumps(d))
        out.append(r)
    return out, assigned


def weekly(rows, end=END):
    roots, up, counts = assemble(rows, STOP_REPLY_V4_MS, apply_stop_v4=True)
    return (
        {
            k: v
            for k, v in roots.items()
            if START <= v["published"] <= end and v["known"] <= end
        },
        up,
        counts,
    )


def linked_controls(rows, roots, up, links, end=END):
    # Quantity never uses a price that has not yet been received: annotate half-size only on paths whose entry occurs later.
    up = {k: [dict(x, ops=list(x["ops"])) for x in ops] for k, ops in up.items()}
    hints = {}
    seq_lut = {}
    new_ops = Counter()
    whitelist = defaultdict(set)
    for x in links:
        if x["room"] != "SNIPER" or not x.get("radice"):
            continue
        whitelist[x["id"]].add(x["radice"])
    for row in rows:
        d = json.loads(row["payload"])
        ("SNIPER", d["id"])
        at = ms(row["received"]) + 1000
        if row["room"] != "SNIPER" or at > end or ms(d["date"]) < START:
            continue
        if not (d["post"] and not d["forward"] and not d["cross_reply"]):
            continue
        seq_lut[row["seq"]] = d["id"]
        # The manually associated native text must also pass the parser. Never convert outcome-only text to a fill.
        for root in whitelist[d["id"]]:
            k = ("SNIPER", root)
            if k not in roots or at < roots[k]["known"]:
                continue
            from lean.tradex_audit.parser import instructions

            parsed = instructions(d["text"])
            alt = actions(d["text"])
            if alt and alt[0] == "stop" and alt[1] > 100 and alt not in parsed:
                parsed.append(alt)
            if not parsed:
                continue
            current = up.setdefault(k, [])
            if any(
                seq_lut.get(u["id"]) == d["id"] and u["ops"] == parsed for u in current
            ):
                continue
            current.append({"at": at, "id": row["seq"], "ops": parsed})
            new_ops["associations"] += 1
    # Timing comes only from the instruction receipts, assigned offline then gated again by actual entry.
    for row in rows:
        d = json.loads(row["payload"])
        if (
            row["room"] != "SNIPER"
            or ms(d["date"]) < START
            or not re.search(r"met[àa]\s+size", d["text"], re.IGNORECASE)
        ):
            continue
        # Explicit pre-announcement immediately prior to a root, or immediately following the root.
        for k, r in roots.items():
            if (
                k[0] != "SNIPER"
                or abs(d["id"] - r["id"]) != 1
                or abs(ms(d["date"]) - r["published"]) > 90000
            ):
                continue
            hints[k] = min(hints.get(k, end + 1), ms(row["received"]) + 1000)
    return up, hints, dict(new_ops)


def account_detail(paths, market, initial, finance):
    b = finance(paths, market, "exness", initial=initial)
    idpath = {p["id"]: p for p in paths}
    events = defaultdict(list)
    for item in b["events"]:
        events[item["id"]].append(item)
    ticks = intraposition(b, paths, market, {})
    details = []
    for k, p in idpath.items():
        fill = events[k]
        entry = next((x for x in fill if x["kind"] == "entry"), {})
        status = p["status"]
        target = p.get("tp1_touched", False)
        row = {
            "room": ROOMS[k // FACTOR],
            "root": k % FACTOR,
            "path": status,
            "price_tp1": target,
            "entry_ms": p.get("entered"),
            "closed": k in b["closed"],
            "admitted": bool(entry),
            "quantity": entry.get("qty", 0),
            "realized": sum(x["delta"] for x in fill),
            "model_entry": entry.get("price"),
            "exits": [
                {a: x[a] for a in ("at", "kind", "qty", "price", "delta")}
                for x in fill
                if x["kind"] not in ("entry", "carry_estimate")
            ],
            "known": p.get("known"),
            "risk_share": p.get("risk_share", 1),
            "sl": p.get("sl"),
            "direction": p.get("side"),
        }
        if entry:
            row["reason"] = b["closed"].get(k, {}).get("reason", "open")
        elif p.get("entered") is None:
            row["reason"] = status
        else:
            row["reason"] = "risk_margin_or_minimum"
        details.append(row)
    summary = b["summary"] | {
        "tick_drawdown": ticks["max_tick_drawdown"],
        "widening": ticks["widening_events"],
        "max_open": ticks["max_overlapping_positions"],
        "max_rooms": ticks["max_distinct_rooms"],
        "opposite_hours": ticks["opposite_sides_same_asset_hours"],
        "initial": initial,
        "tp1_position_closes": sum(
            1 for c in b["closed"].values() if c["reason"] == "tp1"
        ),
        "price_paths_tp1": sum(bool(p.get("tp1_touched")) for p in paths),
        "nonzero_partial_fills": sum(e["kind"] == "partial" for e in b["events"]),
    }
    return summary, details, b


def execute(directory, end=END, manual_path=None):
    (directory / "public").mkdir(mode=0o700, parents=True, exist_ok=True)
    (directory / "private").mkdir(mode=0o700, parents=True, exist_ok=True)
    rows = data(ROOT / "arrivi.sqlite3", end)
    qdir = directory / "private/quotes"
    market = forward.ForwardMarket(qdir, qdir, end, fetch=lambda *args: None)
    old, up, _count = weekly(rows, end)
    r2, _keys = context(rows)
    aug, up2, _ = weekly(r2, end)
    r4, _ks = context(rows, 4)
    wide, up4, _ = weekly(r4, end)
    manual_path = manual_path or directory.parent / "independent/associazioni.json"
    associations = json.loads(manual_path.read_text())
    mgmt, hints, adds = linked_controls(rows, aug, up2, associations, end)
    mgmt4, _hints4, _adds4 = linked_controls(rows, wide, up4, associations, end)
    out, trace, privpaths = {}, {}, {}
    for config, root_map, updates, model, method, custom, half in [
        ("zone_static", old, up, "static", "zone", False, False),
        ("zone_S1", old, up, "managed", "zone", False, False),
        ("zone_symbol1h", aug, up2, "managed", "zone", False, False),
        ("zone_symbol4h", wide, up4, "managed", "zone", False, False),
        ("now_symbol4h", wide, up4, "managed", "instruction", False, False),
        ("now_S1", old, up, "managed", "instruction", False, False),
        ("now_context", aug, up2, "managed", "instruction", False, False),
        ("now_links", aug, mgmt, "managed", "instruction", False, False),
        ("now_sizing", aug, up2, "managed", "instruction", False, True),
        ("now_management", aug, mgmt, "managed", "instruction", False, True),
        ("now_risk", aug, mgmt, "managed", "instruction", True, True),
        ("now_risk4h", wide, mgmt4, "managed", "instruction", True, True),
    ]:
        finance = account.run
        if custom:
            from .stop_risk import run

            finance = run

        replay = partial(path, entry_model=method)
        ordered = sorted(root_map.items(), key=lambda z: (z[1]["known"], z[0]))
        with patch.object(forward, "path", replay):
            evaluated = {
                k: forward.resolve(s, updates.get(k, []), market, model)
                for k, s in ordered
            }
        for k, (p, reason) in evaluated.items():
            if (
                p is not None
                and half
                and k in hints
                and p.get("entered", 0) >= hints[k]
            ):
                p["risk_share"] = 0.5
        privpaths[config] = {
            f"{k[0]}-{k[1]}": {
                "root": s,
                "path": evaluated[k][0],
                "unresolved": evaluated[k][1],
                "updates": updates.get(k, []),
            }
            for k, s in ordered
        }
        out[config] = {}
        trace[config] = {}
        for name in (*ROOMS, "shared1000", "shared5000"):
            pooled = name.startswith("shared")
            subset = [(k, s) for k, s in ordered if pooled or k[0] == name]
            paths, progress = forward.prefix(subset, evaluated)
            initial = 5000 if name == "shared5000" else 1000
            summary, details, book = account_detail(paths, market, initial, finance)
            out[config][name] = {
                "summary": summary,
                "coverage": progress,
                "full_week": not progress["pending"],
            }
            trace[config][name] = {"details": details, "ledger": book}
    dumps(directory / "public/conti.json", out)
    dumps(directory / "private/paths.json", privpaths)
    dumps(directory / "private/ledger.json", trace)
    with (directory / "private/tickets.csv").open("w") as f:
        cols = [
            "version",
            "account",
            "room",
            "root",
            "path",
            "reason",
            "admitted",
            "closed",
            "price_tp1",
            "entry_ms",
            "quantity",
            "model_entry",
            "realized",
            "known",
            "risk_share",
            "sl",
            "direction",
        ]
        w = csv.DictWriter(f, cols, extrasaction="ignore")
        w.writeheader()
        for v, books in trace.items():
            for n, b in books.items():
                for row in b["details"]:
                    w.writerow(row | {"version": v, "account": n})
    bumps = {
        "originals": len(old),
        "symbol_context_4h": len(wide),
        "symbol_context": len(aug),
        "changes_by_room": dict(Counter(k[0] for k in set(aug) - set(old))),
        "half_hints": len(hints),
        "context_actions": adds,
    }
    dumps(directory / "public/changes.json", bumps)
    print(bumps)
    source_hash = hashlib.sha256()
    for row in rows:
        source_hash.update(
            json.dumps(
                row, sort_keys=True, ensure_ascii=False, separators=(",", ":")
            ).encode()
            + b"\n"
        )
    dumps(
        directory / "public/input-manifest.json",
        {
            "receipt_rows_through_cutoff": len(rows),
            "receipt_rows_sha256": source_hash.hexdigest(),
            "manual_links_private_sha256": hashlib.sha256(
                manual_path.read_bytes()
            ).hexdigest(),
            "rules_origin": "c7ac611",
            "start_utc": wall(START),
            "cutoff_utc": wall(end),
        },
    )
    for v, books in out.items():
        print(
            v,
            {
                n: (
                    round(z["summary"]["final_equity_usd"], 2),
                    z["summary"]["closed"],
                    z["coverage"]["pending"],
                )
                for n, z in books.items()
            },
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument(
        "--until",
        type=ms,
        default=END,
        help="Receipt and price cutoff, ISO 8601 with offset",
    )
    p.add_argument("--links", type=Path, help="Frozen private manual associations")
    a = p.parse_args()
    execute(a.directory, a.until, a.links)
