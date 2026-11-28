"""Black-box comparison to the original 62441da replay after independent results are frozen."""

import argparse
import asyncio
from collections import Counter
from contextlib import ExitStack, closing
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import tarfile
import tempfile
import io
import sys

import asyncpg

LEGACY = "62441da72d20651900c016e559be04090b308114"


async def main(private, result):
    from quant_monitor.common import db_options
    from quant_monitor.history_study import parse_opening
    from quant_monitor.tick_replay import build_reader, replay, symbol_sources

    loc = private / "independent"
    ind = json.loads((loc / "results.json").read_text())
    sample = json.loads((loc / "sample.json").read_text())["sample"]
    independent = {
        (v["channel"], v["msg"]): v
        for v in ind
        if v["feed"] == "histdata" and v["sample"]
    }
    counts = Counter()
    rows = []
    for room in sorted({v["channel"] for v in sample}):
        raw = {
            r["id"]: r
            for r in map(
                json.loads,
                (private / "storico" / (room + ".jsonl")).read_text().splitlines(),
            )
        }
        chosen = [v for v in sample if v["channel"] == room]
        con = await asyncpg.connect(**db_options("qm_" + room.lower()))
        try:
            with ExitStack() as stack:
                readers = {}
                for sym in {v["symbol"] for v in chosen}:
                    ix, valid = await symbol_sources(con, sym)
                    sources = [
                        (
                            a,
                            b,
                            stack.enter_context(
                                closing(
                                    sqlite3.connect(p.as_uri() + "?mode=ro", uri=True)
                                )
                            ),
                        )
                        for a, b, p in ix
                    ]
                    readers[sym] = build_reader(valid, sources)
                for t in chosen:
                    v = raw[t["msg"]]
                    reason, s = parse_opening(v["text"])
                    a = independent[room, t["msg"]]
                    if s is None:
                        counts["legacy_parser_excluded"] += 1
                        rows.append(
                            dict(
                                channel=room,
                                msg=t["msg"],
                                independent=a["status"],
                                legacy_parser=reason,
                            )
                        )
                        continue
                    s.update(
                        published=datetime.fromisoformat(v["date"]),
                        edited=datetime.fromisoformat(v["edit"]) if v["edit"] else None,
                    )
                    fills = []
                    old, r = replay(s, readers[s["symbol"]], trades=fills)
                    new = a["status"]
                    match = {
                        "no_quotes": "no_start_prices",
                        "gap_after_entry": "gap_after_entry",
                    }.get(new, new) == old
                    if (
                        not match
                        and new == "gap_before_entry"
                        and old == "no_start_prices"
                    ):
                        counts["boundary_different_gap_label"] += 1
                    elif not match:
                        counts["different_outcome"] += 1
                    else:
                        counts["same_status"] += 1
                    prices = tuple(float(x) for x in r) if r else None
                    discrepancy = (
                        max(abs(x - y) for x, y in zip(prices, a["r"]))
                        if prices and "r" in a
                        else None
                    )
                    if discrepancy is not None:
                        counts["resolved_both"] += 1
                        if discrepancy > 1e-8:
                            counts["different_R"] += 1
                    rows.append(
                        dict(
                            channel=room,
                            msg=t["msg"],
                            independent=new,
                            legacy=old,
                            r=prices,
                            r_max_error=discrepancy,
                        )
                    )
        finally:
            await con.close()
    f = loc / "blackbox-legacy.json"
    f.write_text(json.dumps(rows, indent=2) + "\n")
    result.write_text(
        json.dumps(
            dict(
                counts=counts,
                legacy_commit=LEGACY,
                private_report_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
                method="The independent parser and raw-CSV simulator were run first. The second pass invokes the old parser, SQL minute whitelist and original replay on those same posts. No primary ledger is passed to the oracle.",
            ),
            indent=2,
        )
        + "\n"
    )
    print(counts)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("private", type=Path)
    p.add_argument("result", type=Path)
    o = p.parse_args()
    repo = Path(__file__).resolve().parents[2]
    archive = subprocess.check_output(
        ["git", "-C", str(repo), "archive", "--format=tar", LEGACY, "quant_monitor"]
    )
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as zipped:
            zipped.extractall(path=tmp, filter="data")
        sys.path.insert(0, tmp)
        asyncio.run(main(o.private, o.result))
