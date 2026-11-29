"""Observe the same transparent clock and invert both sides of USD/JPY correctly."""

import csv
import gzip
import io
import json
from collections import Counter
from datetime import datetime
from decimal import Decimal
from statistics import median
from zoneinfo import ZoneInfo

from .sources import CUT, PUBLIC, ROOT, STATE, atomic, close_rows, dump, save_bars, sha


def build():
    folder = STATE / "forex/fx-h1"
    manifest = json.loads((folder / "fx-manifest.json").read_text())
    results = {}
    for raw, asset in (
        ("USDJPY", "JPYUSD"),
        ("GBPUSD", "GBPUSD"),
        ("EURUSD", "EURUSD"),
    ):
        f = folder / (raw + ".csv.gz")
        digest = sha(f.read_bytes())
        if digest != manifest["pairs"][raw]["csv_gz_sha256"]:
            raise ValueError(raw)
        mid = {}
        two = io.StringIO(newline="")
        out = csv.writer(two, lineterminator="\n")
        out.writerow(("date", "bid", "ask", "observed_utc", "source_bid", "source_ask"))
        excluded = Counter()
        spreads = []
        by_year = Counter()
        max_lag = 0.0
        with gzip.open(f, "rt") as input_file:
            for bar in csv.DictReader(input_file):
                bar_time = datetime.fromisoformat(bar["time"])
                berlin = bar_time.astimezone(ZoneInfo("Europe/Berlin"))
                d = berlin.date()
                if d > CUT or d.weekday() > 4 or berlin.hour != 16:
                    continue
                stamp = datetime.fromisoformat(bar["first_tick_utc"])
                age = (stamp - bar_time).total_seconds()
                if (
                    not 0 <= age <= 60
                    or int(bar["ticks"]) < 2
                    or int(bar["minutes_rejected"]) > 0
                ):
                    excluded["stale_sparse_or_crossed_minutes"] += 1
                    continue
                bid, ask = Decimal(bar["bid_open"]), Decimal(bar["ask_open"])
                if ask < bid or bid <= 0:
                    raise ValueError(bar_time)
                b, a = (1 / ask, 1 / bid) if raw == "USDJPY" else (bid, ask)
                m = (a + b) / 2
                if d in mid:
                    raise ValueError(d)
                mid[d] = m
                spreads.append(float((a - b) / m * 10000))
                by_year[d.year] += 1
                max_lag = max(max_lag, age)
                out.writerow((d, b, a, stamp.isoformat(), bid, ask))
        target = ROOT / "venues/HISTDATA" / (asset + ".csv")
        info = save_bars(target, close_rows(mid))
        raw_sides = two.getvalue().encode()
        atomic(target.with_suffix(".quotes.csv"), raw_sides)
        gaps = sorted((b - a).days for a, b in zip(sorted(mid), sorted(mid)[1:]))
        results[asset] = dict(
            info,
            sides_sha256=sha(raw_sides),
            source_sha256=digest,
            excluded=excluded,
            days_by_year=by_year,
            median_spread_bps=median(spreads),
            max_quote_delay_s=max_lag,
            max_gap_calendar_days=gaps[-1],
            estimated_clock=manifest["source_timezone"],
            availability="First timestamped paired bid/ask no more than 60s after the 16:00 Europe/Berlin H1 start label. Source OTC quotations from irregular snapshot, no depth or broker fill evidence. Same-day time differs from the ECB fixing.",
        )
    dump(PUBLIC / "fonti-fx-quotazioni.json", results)
    print(
        [
            (k, v["first"], v["last"], v["rows"], v["max_gap_calendar_days"])
            for k, v in results.items()
        ]
    )


if __name__ == "__main__":
    build()
