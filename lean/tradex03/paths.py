"""Replay the frozen 02 opening decisions with independent pending and holding clocks."""

from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import numpy as np
from lean.tradex_audit.history import ROOT as ORIGINAL
from lean.tradex_audit.parser import collect, ms
from lean.tradex_audit.paths import GAP, Prices, path
from quant_monitor.sources import ROOMS

PUBLIC = Path("risultati/TRADEX-03")
PRIVATE = ORIGINAL.parent / "tradex-03"
HOUR = 3600000
FINAL = {"tp1", "tp2", "sl", "manual", "time"}


def save(file, obj):
    stage = file.with_suffix(".tmp")
    with stage.open("wb") as stream:
        raw = (json.dumps(obj, ensure_ascii=False, allow_nan=False) + "\n").encode()
        if file.suffix == ".gz":
            raw = gzip.compress(raw, mtime=0)
        stream.write(raw)
    stage.replace(file)


def cohort(room, transform=None):
    _, signals, messages, _, _ = collect(room, transform=transform)
    old = json.loads((ORIGINAL / "archivio-27" / (room + ".json")).read_text())
    updates = defaultdict(list)
    for u in messages:
        if u["root"] is not None:
            updates[u["root"]].append(u)
    for o in old["signals"]:
        s = signals.get(o["id"])
        t = ms(o["ed"] or o["t"]) // 1000 * 1000 + 1000
        if s is None or not (t <= ms(old["cutoff"]) < s["known"]):
            continue
        early = dict(
            s,
            known=t,
            lo=o["lo"],
            hi=o["hi"],
            sl=o["sl"],
            targets=o["targets"] or [o["tp1"]],
            edited=o["ed"] is not None,
        )
        if any(early[k] != s[k] for k in ("lo", "hi", "sl", "targets")):
            updates[o["id"]].append(
                dict(id=o["id"], at=s["known"], ops=[("levels", s)])
            )
        signals[o["id"]] = early
    return signals, updates


def with_fallback(p, prices, end, cutoff):
    if "entered" not in p or p["status"] in FINAL:
        return p
    sym = p["symbol"]
    entered = p["entered"]
    if p["status"] == "gap_open":
        q = prices.interval("exness", sym, entered, end)
        breaks = np.flatnonzero(np.diff(q["ms"]) > GAP)
        at = int(q["ms"][breaks[0] if len(breaks) else -1]) + GAP
    else:
        at = int(p.get("uncertain_at", entered))
    fresh = prices.interval("exness", sym, at, at + 7 * 24 * HOUR)
    p["uncertain_at"] = at
    p["observation_end"] = min(end, cutoff)
    p["account_exit"] = (
        dict(
            at=int(fresh[0]["ms"]),
            price=float(fresh[0]["bid" if p["side"] == 1 else "ask"]),
        )
        if len(fresh)
        else None
    )
    return p


def compute(s, ops, prices, mode, rule, cutoff, *, allow_widen=True):
    wait, origin, held = rule
    start = s["known"]

    def replay(end):
        q = prices.interval("exness", s["symbol"], start, end + GAP + 1)
        return path(s, q, ops, mode, horizon_ms=end - start, allow_widen=allow_widen)

    end = start + wait * HOUR
    p = replay(end)
    if "entered" in p and origin != "from_levels":
        # Re-evaluate closures only if the first pass ended on the observation boundary.
        if origin == "from_fill":
            new_end = p["entered"] + held * HOUR
            if new_end != end and p["status"] in {"time", "gap_open"}:
                p = replay(new_end)
            end = new_end
        else:
            while p["status"] in {"time", "gap_open"} and end <= cutoff:
                # An internal gap remains censoring under every longer clock.
                if p["status"] == "gap_open":
                    q = prices.interval("exness", s["symbol"], p["entered"], end)
                    if len(q) and (
                        np.any(np.diff(q["ms"]) > GAP) or end - int(q[-1]["ms"]) > GAP
                    ):
                        break
                new_end = min(cutoff + 1, start + 2 * (end - start))
                if new_end <= end:
                    break
                end = new_end
                p = replay(end)
    return with_fallback(p, prices, end, cutoff)


def main():
    prices = Prices()
    cutoff = {
        s: max(int(q[-1]["ms"]) for q in arrays)
        for (f, s), arrays in prices.sets.items()
        if f == "exness"
    }
    design = json.loads((PUBLIC / "protocollo.json").read_text())
    cohort_data = {n: cohort(n) for n in ROOMS}
    save(
        PRIVATE / "chronology.json.gz",
        {
            n: [dict(signal=s, updates=u[i]) for i, s in sig.items()]
            for n, (sig, u) in cohort_data.items()
        },
    )
    summary = {}
    for clock, rule in design["clocks"].items():
        for mode in design["modes"]:
            books = {}
            for n, (sig, u) in cohort_data.items():
                books[n] = [
                    compute(s, u[i], prices, mode, rule, cutoff[s["symbol"]])
                    for i, s in sig.items()
                ]
            f = PRIVATE / "paths" / f"{clock}-{mode}.json.gz"
            save(f, books)
            summary[f.stem.replace(".json", "")] = dict(
                sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
                rooms={
                    n: dict(Counter(x["status"] for x in a)) for n, a in books.items()
                },
            )
            print(clock, mode, flush=True)
    books = {
        room: [
            compute(
                s,
                u[i],
                prices,
                "managed",
                design["clocks"]["e4h24"],
                cutoff[s["symbol"]],
                allow_widen=False,
            )
            for i, s in sig.items()
        ]
        for room, (sig, u) in cohort_data.items()
    }
    f = PRIVATE / "paths/e4h24-no_widen.json.gz"
    save(f, books)
    summary["e4h24-no_widen"] = dict(
        sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
        rooms={n: dict(Counter(x["status"] for x in a)) for n, a in books.items()},
    )
    save(PUBLIC / "trajectories.json", summary)


if __name__ == "__main__":
    main()
