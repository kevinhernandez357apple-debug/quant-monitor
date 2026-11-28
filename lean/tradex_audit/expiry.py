"""Run both versions on identical, timestamped tickets and retain non-private changes."""

import asyncio, json, sqlite3, subprocess, types
from collections import Counter
from contextlib import ExitStack, closing
from datetime import datetime
from pathlib import Path
import asyncpg
from quant_monitor.common import db_options
from quant_monitor import tick_replay as fixed
from quant_monitor.history_study import parse_opening
from .history import ROOT


def original():
    raw = subprocess.check_output(
        ["git", "show", "62441da:quant_monitor/tick_replay.py"]
    )
    m = types.ModuleType("quant_monitor.frozen_tick_replay")
    m.__package__ = "quant_monitor"
    exec(compile(raw, "62441da/tick_replay.py", "exec"), m.__dict__)
    return m


async def check():
    old = original()
    result = {}
    for f in sorted((ROOT / "storico").glob("*.jsonl")):
        room = f.stem
        con = await asyncpg.connect(**db_options("qm_" + room.lower()))
        history = json.loads(
            sorted(
                (ROOT.parent / "reports").glob("backtest-" + room.lower() + "-*.json")
            )[-1].read_text()
        )
        end = history["latest"]
        cases = []
        for row in map(json.loads, f.read_text().splitlines()):
            if not row["post"] or row["forward"] or row["reply"] or row["date"] > end:
                continue
            _, s = parse_opening(row["text"])
            if s:
                cases.append(
                    {
                        **s,
                        "published": datetime.fromisoformat(row["date"]),
                        "edited": datetime.fromisoformat(row["edit"])
                        if row["edit"]
                        else None,
                    }
                )
        counts = Counter()
        deltas = []
        rtot = [0.0, 0.0]
        try:
            with ExitStack() as context:
                for sym in sorted({s["symbol"] for s in cases}):
                    indexes, valid = await fixed.symbol_sources(con, sym)
                    source = [
                        (
                            a,
                            b,
                            context.enter_context(
                                closing(
                                    sqlite3.connect(p.as_uri() + "?mode=ro", uri=True)
                                )
                            ),
                        )
                        for a, b, p in indexes
                    ]
                    read = fixed.build_reader(valid, source)
                    for s in cases:
                        if s["symbol"] != sym:
                            continue
                        before = []
                        after = []
                        aa = old.replay(s, read, trades=before)
                        bb = fixed.replay(s, read, trades=after)
                        counts["tickets"] += 1
                        counts["priced_before"] += bool(before)
                        counts["priced_after"] += bool(after)
                        if aa != bb or before != after:
                            deltas.append(
                                dict(
                                    before=aa[0],
                                    after=bb[0],
                                    r_before=list(map(float, aa[1])) if aa[1] else None,
                                    r_after=list(map(float, bb[1])) if bb[1] else None,
                                    time_difference_ms=after[0]["closed_ms"]
                                    - before[0]["closed_ms"]
                                    if before and after
                                    else None,
                                )
                            )
                        if before and after:
                            for i in range(2):
                                rtot[i] += float(bb[1][i] - aa[1][i])
        finally:
            await con.close()
        result[room] = dict(counts=dict(counts), changes=deltas, r_difference=rtot)
    Path("risultati/TRADEX-02/correzione-scadenza.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )
    print(result)


if __name__ == "__main__":
    asyncio.run(check())
