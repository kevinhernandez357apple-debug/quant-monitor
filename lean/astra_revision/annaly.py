"""Clock and whole-ounce controls on an immutable archive. No raw Telegram records are exported."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from collections import Counter
from pathlib import Path
from .design import save
from lean.annaly import replay as r


@lru_cache(None)
def inputs():
    get = lambda name: json.loads((r.ROOT / name).read_text())
    raw = get("signals.json")
    dup = get("duplicate-map.json")
    signals = r.consolidate(raw, dup)
    edited = {dup.get(str(q["id"]), q["id"]) for q in raw if q["edited"]}
    strict = [
        dict(q, updates=[u for u in q["updates"] if not u["edited"]])
        for q in signals
        if q["id"] not in edited
    ]
    feed = r.Quotes()
    return {"all": signals, "unedited": strict}, feed, r.timelines(feed)


def run(job):
    cohort, entry, hold, tariff = job
    sets, feed, minutes = inputs()
    cost = dict(r.COST[tariff], latency_s=5 if tariff == "base" else 60)
    paths = [
        r.path(s, feed, cost, entry_hours=entry, hold_hours=hold) for s in sets[cohort]
    ]
    rows = {}
    for dep in (0, 500):
        for early in (False, True) if (entry, hold) == (4, 24) else (False,):
            a, done = r.account(paths, feed, cost, dep, minutes, early_residue=early)
            key = f"{dep}-" + ("early" if early else "original")
            a.update(
                size_oz=dict(sorted(Counter(q["entry_oz"] for q in done).items())),
                leg_patterns=dict(Counter(str(q["initial_legs"]) for q in done)),
            )
            rows[key] = a
            if cohort == "unedited" and (entry, hold) == (4, 24):
                save(r.ROOT / f"revision-account-{tariff}-{key}.json", done)
    return dict(
        cohort=cohort,
        entry_hours=entry,
        hold_hours=hold,
        cost=tariff,
        signals=len(paths),
        updates=sum(len(q["updates"]) for q in sets[cohort]),
        states=dict(Counter(p["state"] for p in paths)),
        accounts=rows,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    a = p.parse_args()
    jobs = [
        (k, e, h, t)
        for k in ("all", "unedited")
        for e in (1, 4, 8)
        for h in (6, 24, 48)
        for t in ("base", "adverse")
    ]
    with ProcessPoolExecutor(4) as workers:
        rows = list(workers.map(run, jobs))
    save(a.out, rows)
