"""Single-asset discovery rules. Results always include failing candidates."""

from pathlib import Path
from datetime import date, datetime, timezone
from bisect import bisect_right
import argparse
import numpy as np
from lean.multiasset.engine import simulate
from lean.multi02.portfolio import END, public_account, holding_apr
from lean.multi02.run import Run, read, compare
from .design import DATA, save, sha


def target(prices, name):
    p = np.asarray(prices)
    w = np.zeros(len(p))
    if name.startswith("H52"):
        n = 365 if name == "H52-BTC" else 252
        for i in range(n - 1, len(p)):
            w[i] = p[i] >= 0.95 * max(p[i - n + 1 : i + 1])
    else:
        r = np.diff(np.log(p))
        for i in range(63, len(p)):
            z = r[i - 63 : i]
            v = np.var(z, ddof=1)
            w[i] = v > 0 and np.var(z[1:] + z[:-1], ddof=1) < 2 * v and p[i] < p[i - 5]
    return w


def breadth(runner, solo):
    native = runner.series["GLOBAL"].dates
    w = np.zeros(len(native))
    old = 0
    for i in range(len(native) - 1):
        decision = native[i + 1]
        if (native[i].month, native[i].year) != (decision.month, decision.year):
            cutoff = decision.replace(day=1)
            votes = []
            for a in ("GLOBAL",) if solo else ("GLOBAL", "SP500", "NASDAQ100"):
                s = runner.series[a]
                j = bisect_right(s.dates, cutoff.fromordinal(cutoff.toordinal() - 1))
                votes.append(
                    j >= 200 and s.prices[j - 1] > np.mean(s.prices[j - 200 : j])
                )
            old = sum(votes) > len(votes) // 2
        w[i] = old
    w[-1] = old
    return w


def variance(series):
    w = np.zeros(len(series.dates))
    last = 0.0
    for i in range(len(w) - 1):
        d, n = series.dates[i : i + 2]
        if (d.year, d.month) != (n.year, n.month):
            begin = bisect_right(series.dates, d.replace(day=1)) - 1
            if begin > 0:
                r = np.diff(np.log(series.prices[begin - 1 : i + 1]))
                if len(r) >= 20 and np.var(r, ddof=1) > 0:
                    last = min(1.0, 0.4**2 / (365.25 * np.var(r, ddof=1)))
        w[i] = last
    w[-1] = last
    return w


def main(out, queue=None, destination=None):
    protocol = read(out / "ipotesi.json")
    r = Run(read(out.parent / "MULTI-02/core/prereg.json")["protocol"], DATA)
    specs = [
        (x["id"], x["asset"])
        for x in protocol["protocol"]["studies"]
        if x["id"] != "TV-ETH"
    ]
    if queue == "variance":
        specs = [("BTC-VAR-MONTH", "BTC")]
    elif queue:
        specs = [("BREADTH-VT", "GLOBAL"), ("SMA200-VT-control", "GLOBAL")]
    result = []
    for name, a in specs:
        s = r.series[a]
        if queue == "variance":
            w = variance(s)
        elif queue:
            w = breadth(r, name.startswith("SMA"))
        else:
            w = target(s.prices, name)
            for end in (len(w) // 2, len(w) * 4 // 5):
                assert np.array_equal(w[:end], target(s.prices[:end], name))
        for year in (2022, 2023):
            for t in ("base", "stress"):
                for dep in (0, 500):
                    start = date(year, 1, 1)
                    acct = public_account(
                        simulate(
                            s,
                            w,
                            start,
                            END,
                            r.protocol["fees"][t][a],
                            10000,
                            dep,
                            holding_apr=holding_apr(r.protocol, a, t),
                        ),
                        start,
                        END,
                        dep,
                    )
                    own = r.market.passive((a,), (1,), start, END, t, dep)
                    glob = r.market.passive(("GLOBAL",), (1,), start, END, t, dep)
                    row = compare(acct, own, glob, None)
                    row.update(
                        id=name,
                        start=str(start),
                        tariff=t,
                        monthly_usd=dep,
                        years_vs={
                            k: {
                                y: (
                                    "above"
                                    if v > bench["years"][y] + 1e-10
                                    else "below"
                                    if v < bench["years"][y] - 1e-10
                                    else "equal"
                                )
                                for y, v in acct["years"].items()
                            }
                            for k, bench in [("own", own), ("VT", glob)]
                        },
                    )
                    result.append(row)
    save(
        destination or out / ("lotto-breadth.json" if queue else "lotto-famiglie.json"),
        dict(
            protocol_sha=sha(out / "ipotesi.json"),
            completed_utc=datetime.now(timezone.utc).isoformat(),
            rows=result,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--queue", action="store_true")
    a = p.parse_args()
    main(a.out, a.queue)
