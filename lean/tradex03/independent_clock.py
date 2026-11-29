"""Direct static TP1 audit from original message text, dated snapshots and raw tick CSVs."""

from collections import Counter
from pathlib import Path
import json
import numpy as np
from lean.tradex_audit.independent import digest
from lean.tradex_audit.independent_trajectory import supplementary
from .independent_quotes import QuoteBook, WORK
from .independent_run import dump, reader

CLOCKS = {
    "legacy4": (4, None),
    "e4h4": (4, 4),
    "e4h24": (4, 24),
    "e1h24": (1, 24),
    "e24h24": (24, 24),
    "e4h_open": (4, 0),
}
H = 3600000


def replay(t, q, start, wait, hold):
    d = t.side
    clock = q["ms"]
    a = int(clock.searchsorted(start))
    deadline = start + wait * H
    b = int(clock.searchsorted(deadline))
    if a >= b or clock[a] - start > 60000:
        return dict(status="no_quotes")
    obs = q[a:b]
    entry = obs["ask" if d == 1 else "bid"]
    gates = np.flatnonzero((entry >= t.low) & (entry <= t.high))
    gaps = np.flatnonzero(np.diff(obs["ms"]) > 60000) + 1
    limit = int(gaps[0]) if len(gaps) else len(obs)
    if not len(gates) or gates[0] >= limit:
        return dict(
            status="gap_before_entry"
            if limit != len(obs) or deadline - obs["ms"][-1] > 60000
            else "no_entry"
        )
    pos = a + int(gates[0])
    stamp = int(clock[pos])
    same_end = int(clock.searchsorted(stamp, side="right"))
    band = q["ask" if d == 1 else "bid"][pos:same_end]
    band = band[(band >= t.low) & (band <= t.high)]
    price = float(np.max(band) if d == 1 else np.min(band))
    if d * (price - t.stop) <= 0 or d * (t.target - price) <= 0:
        return dict(status="market_outside_bracket")
    result = dict(entered=stamp, entry=price)
    cutoff = (
        deadline if hold is None else (stamp + hold * H if hold else int(clock[-1]) + 1)
    )
    tail = int(clock.searchsorted(cutoff))
    # Only materialize a day of ticks at a time for the open-ended clock.
    while pos < tail:
        end = min(tail, int(clock.searchsorted(int(clock[pos]) + 24 * H, side="right")))
        quote = q[pos:end]
        time = quote["ms"]
        exit_side = quote["bid" if d == 1 else "ask"]
        disrupted = np.flatnonzero(
            np.diff(
                time,
                prepend=(
                    clock[pos - 1]
                    if pos > 0 and int(clock[pos]) != stamp
                    else clock[pos]
                ),
            )
            > 60000
        )
        sup = np.flatnonzero(
            (d * (exit_side - t.stop) <= 0) | (d * (exit_side - t.target) >= 0)
        )
        if len(disrupted) and (not len(sup) or disrupted[0] <= sup[0]):
            return dict(result, status="gap_open")
        if len(sup):
            e = int(sup[0])
            at = int(time[e])
            # At the fill timestamp only quotes observable from the first eligible entry are usable.
            first = max(pos, int(clock.searchsorted(at)))
            endidx = int(clock.searchsorted(at, side="right"))
            prices = q["bid" if d == 1 else "ask"][first:endidx]
            stops = prices[d * (prices - t.stop) <= 0]
            targets = prices[d * (prices - t.target) >= 0]
            if (len(stops) and len(targets)) or (
                at == stamp and len(np.unique(q[first:endidx])) > 1
            ):
                return dict(result, status="ambiguous_same_ms")
            if len(targets):
                return dict(result, status="tp1", ended=at, exit=t.target)
            return dict(
                result,
                status="sl",
                ended=at,
                exit=float(stops.min() if d == 1 else stops.max()),
            )
        pos = end
    if not hold and hold is not None:
        return dict(result, status="gap_open")
    if tail == len(q) or clock[tail] - clock[tail - 1] > 60000:
        return dict(result, status="gap_open")
    sec = q[tail : int(clock.searchsorted(clock[tail], side="right"))]
    price = float(sec["bid"].min() if d == 1 else sec["ask"].max())
    return dict(result, status="time", ended=int(clock[tail]), exit=price)


def run(work=WORK, corrected=False):
    from .parser_correction import AMBIGUOUS_PUNCTUATION, correct

    legacy = work.parents[1] / "tradex-02"
    quotes = QuoteBook(work)
    inputhash = {}
    opens = {}
    for file in (legacy / "storico").glob("*.jsonl"):
        room = file.stem
        rows = map(json.loads, file.read_text().splitlines())
        if corrected:
            rows = (
                dict(row, text=correct(row["text"]))
                for row in rows
                if not AMBIGUOUS_PUNCTUATION.search(row["text"])
            )
        tickets = {t.msg: t for row in rows if (t := supplementary(row, room))}
        archive = legacy / "archivio-27" / (room + ".json")
        snap = json.loads(archive.read_text())
        prev = {v["id"]: v for v in snap["signals"]}
        inputhash[room] = dict(raw=digest(file), archive=digest(archive))
        from datetime import datetime

        seal = int(datetime.fromisoformat(snap["cutoff"]).timestamp() * 1000)
        for i, t in tickets.items():
            st = t.known_ms()
            if i in prev and seal < st:
                v = prev[i]
                old = (
                    int(datetime.fromisoformat(v["ed"] or v["t"]).timestamp()) * 1000
                    + 1000
                )
                if old <= seal and (t.low, t.high, t.stop, t.target) == (
                    v["lo"],
                    v["hi"],
                    v["sl"],
                    v["tp1"],
                ):
                    st = old
            opens[(room, i)] = (t, st)
    all_rows = {}
    counters = {}
    for clock, (wait, held) in CLOCKS.items():
        observed = {
            key: replay(t, quotes.raw[t.symbol], st, wait, held)
            for key, (t, st) in opens.items()
        }
        # Only now compare raw reconstruction against the primary path timestamps.
        case_dir = work.parent / "corrected" if corrected else work.parent
        primary = reader(case_dir / "paths" / (clock + "-static.json.gz"))
        p = {(room, s["id"]): s for room, rows in primary.items() for s in rows}
        audit = []
        for key in sorted(set(p) & set(observed)):
            own = observed[key]
            other = p[key]
            fail = []
            if own["status"] != other["status"]:
                fail.append("status")
            if own.get("entered") != other.get("entered") or own.get(
                "entry"
            ) != other.get("entry"):
                fail.append("entry")
            if "ended" in own:
                if not other["events"] or (own["ended"], own["exit"]) != (
                    other["events"][-1]["at"],
                    other["events"][-1]["price"],
                ):
                    fail.append("exit")
            audit.append(
                dict(
                    key=key,
                    same=not fail,
                    mismatch=fail,
                    status=own["status"],
                    primary_status=other["status"],
                )
            )
        all_rows[clock] = audit
        counters[clock] = dict(
            decoded=len(observed),
            primary=len(p),
            common=len(audit),
            same=sum(x["same"] for x in audit),
            extra_independent=len(set(observed) - set(p)),
            extra_primary=len(set(p) - set(observed)),
            mismatch_types=dict(Counter(t for x in audit for t in x["mismatch"])),
            closed_both=sum(
                x["status"] in {"time", "tp1", "sl"} and x["same"] for x in audit
            ),
        )
    stub = dump(
        work
        / (
            "raw-clock-cases-corrected.json.gz"
            if corrected
            else "raw-clock-cases.json.gz"
        ),
        all_rows,
    )
    public = dict(
        raw_inputs=inputhash,
        raw_cases_sha256=stub,
        by_clock=counters,
        population="All independently decoded zone+stop+TP1 roots on the member-visible 02 snapshot. Static rules only; chronological match includes both fill dates and both prices when resolved.",
    )
    folder = Path("risultati/TRADEX-03")
    if corrected:
        folder = folder / "parser-corretto"
    dump(folder / "indipendente-messaggi.json", public)
    print(counters)


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--corrected", action="store_true")
    run(corrected=p.parse_args().corrected)
