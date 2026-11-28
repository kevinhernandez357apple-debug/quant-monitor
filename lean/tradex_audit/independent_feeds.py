"""Verify every sign reversal when only the price feed changes, on strict preselected shared roots."""

import argparse
import json
from pathlib import Path
from collections import Counter
from .independent import date_keys, digest, dump, simulate
from .independent_signs import price_file, direction
from .independent_trajectory import supplementary


def audit(o):
    w = o.private / "independent"
    f = o.private / "ledger/primary-static.json"
    matched = {}
    for p in json.loads(f.read_text()):
        if (
            p.get("entry") is None
            or p["status"] not in ("tp1", "sl", "time")
            or not p.get("events")
        ):
            continue
        net = p["side"] * (p["events"][-1]["price"] - p["entry"])
        matched.setdefault((p["channel"], p["id"]), {})[p["feed"]] = net
    matched = {k: v for k, v in matched.items() if len(v) == 2}
    selected = {k: v for k, v in matched.items() if v["histdata"] * v["exness"] < 0}
    roots = {}
    for path in (o.private / "storico").glob("*.jsonl"):
        for v in map(json.loads, path.read_text().splitlines()):
            k = (path.stem, v["id"])
            if k in selected and (t := supplementary(v, path.stem)):
                roots[k] = t
    rows = {k: {} for k in selected}
    for feed in ("histdata", "exness"):
        for sym, days in date_keys(roots.values()).items():
            q = price_file(o, w, feed, sym, days)
            for k, t in roots.items():
                if t.symbol != sym:
                    continue
                a = simulate(t, q)
                interval = a.get("pnl_per_unit")
                rows[k][feed] = dict(
                    status=a["status"],
                    independent_range=interval,
                    same_sign=bool(
                        interval
                        and all(
                            direction(i) == direction(selected[k][feed])
                            for i in interval
                        )
                    ),
                )
    rs = [
        dict(channel=k[0], msg=k[1], primary=selected[k], independent=rows[k])
        for k in selected
    ]
    path = w / "feed-signs.json"
    dump(path, rs)
    pub = dict(
        common_both_resolved=len(matched),
        opposed_gross_sign=len(rs),
        independent_confirms_both=sum(
            len(r["independent"]) == 2
            and all(x["same_sign"] for x in r["independent"].values())
            for r in rs
        ),
        by_channel=dict(Counter(r["channel"] for r in rs)),
        primary_source_sha=digest(f),
        private_check_sha=digest(path),
        limits="This is a same-ticket, same-clock, same-full-TP1 sensitivity to the source of executable bid/ask prices. Conditional zone fills are hypothetical, independent of broker execution. Gross per-unit result excludes portfolio sizing.",
    )
    dump(o.public, pub)
    print(pub)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    for k in ["private", "gold", "fx", "histdata", "public"]:
        a.add_argument("--" + k, type=Path, required=True)
    audit(a.parse_args())
