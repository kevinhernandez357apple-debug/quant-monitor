"""Cross-venue raw XAU/USD and EUR/USD clock checks across asynchronous DST changes."""

import argparse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import json

import numpy as np
from .independent import digest, dump, read_market

WEEKS = {
    "before_europe": ["2026-10-19", "2026-10-23"],
    "europe_changed": ["2026-10-26", "2026-10-30"],
    "us_changed": ["2026-11-02", "2026-11-06"],
}


def minute_returns(q):
    if not len(q):
        return np.array([]), np.array([])
    mins = q["ms"] // 60000
    end = np.r_[np.flatnonzero(np.diff(mins) != 0), len(q) - 1]
    stamps = mins[end]
    mids = (q["bid"][end] + q["ask"][end]) / 2
    consecutive = np.flatnonzero(np.diff(stamps) == 1)
    return stamps[consecutive + 1], np.diff(np.log(mids))[consecutive]


def score(x, dx, y, dy, lag):
    _, i, j = np.intersect1d(x + lag, y, assume_unique=True, return_indices=True)
    if len(i) < 400:
        return {"n": len(i), "correlation": None}
    a, b = dx[i], dy[j]
    z = np.corrcoef(a, b)[0, 1]
    return {
        "n": len(i),
        "correlation": float(z),
        "median_abs_difference_bps": float(10000 * np.median(np.abs(a - b))),
    }


def main(args):
    w = args.private / "independent"
    pp = w / "clock-protocol.json"
    if not pp.exists():
        dump(
            pp,
            dict(
                utc=datetime.now(timezone.utc).isoformat(),
                weeks=WEEKS,
                symbols=["XAUUSD", "EURUSD"],
                method="Midpoint of last raw bid/ask of UTC minute on each feed, adjacent non-imputed one-minute returns. Test shifts of HistData UTC series to Exness from -300 to +300 minutes in 30-minute steps plus -2,-1,0,1,2. Rank positive Pearson correlation among overlaps >=400. Require lag 0 in all three workweeks to support same clock in these windows. This tests feed-to-feed time only.",
            ),
        )
    out = {}
    sources = {}
    days = set()
    for start, end in WEEKS.values():
        a = date.fromisoformat(start)
        b = date.fromisoformat(end)
        days.update(
            (a + timedelta(days=i)).isoformat() for i in range(1 + (b - a).days)
        )
    for sym in ("XAUUSD", "EURUSD"):
        q, raw = read_market(sym, days, args.histdata, "histdata")
        x, dx = minute_returns(q)
        del q
        sources.update(raw)
        q, raw = read_market(
            sym, days, args.gold if sym == "XAUUSD" else args.fx, "exness"
        )
        y, dy = minute_returns(q)
        del q
        sources.update(raw)
        out[sym] = {}
        for name, (a, b) in WEEKS.items():
            begin = (
                int(datetime.fromisoformat(a).replace(tzinfo=timezone.utc).timestamp())
                // 60
            )
            end = (
                int(
                    (
                        datetime.fromisoformat(b).replace(tzinfo=timezone.utc)
                        + timedelta(days=1)
                    ).timestamp()
                )
                // 60
            )
            ia = (x >= begin) & (x < end)
            ib = (y >= begin) & (y < end)
            lags = sorted(set(range(-300, 301, 30)) | {-2, -1, 0, 1, 2})
            scores = {
                str(lag): score(x[ia], dx[ia], y[ib], dy[ib], lag) for lag in lags
            }
            eligible = sorted(
                (v["correlation"], int(k))
                for k, v in scores.items()
                if v["correlation"] is not None
            )
            out[sym][name] = dict(
                best_shift_minutes=eligible[-1][1] if eligible else None,
                all_scores=scores,
            )
    dump(
        args.public,
        dict(
            hypothesis=json.loads(pp.read_text()),
            protocol_sha256=digest(pp),
            ranking=out,
            raw_zip_sha256=sources,
            limits="UTC conversions evaluated against another provider. Tests neither the true exchange tick nor an individual broker fill, and gaps outside sampled sessions remain unresolved.",
        ),
    )
    print(
        {
            s: {
                k: (
                    p["best_shift_minutes"],
                    round(p["all_scores"]["0"]["correlation"], 5),
                )
                for k, p in v.items()
            }
            for s, v in out.items()
        }
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    for n in ["private", "public", "gold", "fx", "histdata"]:
        a.add_argument("--" + n, type=Path, required=True)
    main(a.parse_args())
