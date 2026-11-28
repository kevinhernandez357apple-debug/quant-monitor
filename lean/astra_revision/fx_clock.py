"""Check FX execution sides at a preregistered European clock using archived bid/ask ticks."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import date, datetime, timedelta, time, timezone
from zoneinfo import ZoneInfo
from collections import defaultdict
import zipfile, sys, statistics, re
import numpy as np
from .design import ROOT, DATA, sha, freeze, save
from .rotation import book, secondary, Market, Series
from lean.multi02.run import Run, read


def get_month(job):
    ym, days = job
    z = ROOT / "forex/archives" / f"DAT_ASCII_EURUSD_T_{ym}.zip"
    with zipfile.ZipFile(z) as archive:
        raw = archive.read(z.stem + ".csv")
    result = {}
    fixed = timezone(timedelta(hours=-5))
    targets = {}
    for d in days:
        # Last trading day of December can have shortened hours; use 14:00 as stated scenario.
        early = d.month == 12 and d.day >= 28 and d == max(days)
        t = datetime.combine(
            d,
            time(14 if early else 17, 0 if early else 30),
            tzinfo=ZoneInfo("Europe/Berlin"),
        )
        target = t.astimezone(fixed)
        targets[d.strftime("%Y%m%d").encode()] = (
            d,
            target,
            target.strftime("%Y%m%d %H%M%S000").encode(),
        )
    # Scan all rows in both candidate minutes. Packet inversions cannot hide a later quote.
    minutes = set()
    for d, target, cut in targets.values():
        for offset in (0, 60):
            minutes.add((target - timedelta(seconds=offset)).strftime("%H%M").encode())
    pattern = re.compile(
        rb"(?m)^("
        + ym.encode()
        + rb"\d\d) ((?:"
        + b"|".join(sorted(minutes))
        + rb")\d{5}),([^,\r\n]+),([^,\r\n]+),"
    )
    latest = {}
    for hit in pattern.finditer(raw):
        day, clock, bid, ask = hit.groups()
        if day not in targets:
            continue
        stamp = day + b" " + clock
        if stamp <= targets[day][2] and (day not in latest or stamp >= latest[day][0]):
            latest[day] = (stamp, bid, ask)
    for day, row in latest.items():
        d, target, _ = targets[day]
        stamp = datetime.strptime(row[0].decode(), "%Y%m%d %H%M%S%f").replace(
            tzinfo=fixed
        )
        lag = (target - stamp).total_seconds()
        b, a = map(float, row[1:3])
        if 0 <= lag <= 60 and 0.6 < b <= a < 1.8:
            result[d] = (b, a, lag)
    return result, z.name, sha(z)


def main(out):
    freeze(
        out / "protocollo-cambio.json",
        dict(
            local_clock="17:30 Europe/Berlin; 14:00 on last Xetra day of December, diagnostic clock (no actual auction timestamps)",
            rate="latest HistData fixed UTC-5 EURUSD bid/ask at/before clock. Maximum 60s old, range .6–1.8. Exclude dates without accepted ticks from execution, carry last mark. Whole VT and Xetra units. Mark at mid, buy EUR at ask, sell at bid, add frozen tariffs. Original rotation signals kept fixed to isolate execution. Two windows x four profiles.",
            hypothesis="After first daily-FX check, isolate time-of-day and spread of currency conversion.",
        ),
    )
    p = read(out.parent / "MULTI-02/core/prereg.json")["protocol"]
    r = Run(p, DATA)
    alt, _, divs, _ = secondary(p)
    j = read(ROOT / "astra-secondary/4GLD.DE.json")["chart"]["result"][0]
    dates = [
        datetime.fromtimestamp(x, timezone.utc)
        .astimezone(ZoneInfo("Europe/Berlin"))
        .date()
        for x in j["timestamp"]
    ]
    euro = {
        d: x
        for d, x in zip(dates, j["indicators"]["quote"][0]["close"])
        if x and date(2021, 1, 1) <= d <= date(2025, 12, 31)
    }
    groups = defaultdict(list)
    for d in euro:
        groups[d.strftime("%Y%m")].append(d)
    ticks = {}
    hashes = {}
    with ThreadPoolExecutor(3) as pool:
        for rows, n, h in pool.map(get_month, groups.items()):
            ticks.update(rows)
            hashes[n] = h
    marks = {d: euro[d] * (b + a) / 2 for d, (b, a, lag) in ticks.items()}
    dates = sorted(marks)
    venue = Market(
        p, dict(alt.series, GOLD_ETC=Series(dates, np.array([marks[d] for d in dates])))
    )
    half = {d: (a - b) / (a + b) for d, (b, a, _) in ticks.items()}
    result = {}
    for year in (2022, 2023):
        for t in ("base", "stress"):
            for dep in (0, 500):
                group = {}
                for arm in ("rotation", "gold", "VT", "flows50", "rebalance50"):
                    b = book(
                        venue,
                        r.market,
                        arm,
                        date(year, 1, 1),
                        t,
                        dep,
                        dividends=divs,
                        whole=True,
                        gold_fx_half=half,
                    )
                    group[arm] = {k: v for k, v in b.items() if k != "monthly"}
                result[f"{year}/{t}-{dep}"] = group
    save(
        out / "cambio-intraday.json",
        dict(
            raw_sha256=hashes,
            matched=len(ticks),
            excluded=sorted(str(d) for d in euro.keys() - ticks.keys()),
            median_age_seconds=statistics.median(a[2] for a in ticks.values()),
            max_age_seconds=max(a[2] for a in ticks.values()),
            median_fx_full_spread_bps=statistics.median(half.values()) * 20000,
            cases=result,
        ),
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
