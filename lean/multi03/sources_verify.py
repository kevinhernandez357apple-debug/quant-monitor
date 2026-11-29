"""Verify frozen CSVs and compare timestamp-aligned log returns across sources."""

import csv
import itertools
import json
import math
import statistics
from datetime import date, timedelta

from lean.multiasset.data import encoded

from .sources import CUT, PREVIOUS, PUBLIC, ROOT, SNAPSHOT, dump, sha


def checked(path, expected):
    actual = sha(path.read_bytes())
    if actual != expected:
        raise ValueError(("hash mismatch", path.name, actual, expected))


def bars(path):
    prices = {}
    with path.open() as f:
        for r in csv.DictReader(f):
            d = date.fromisoformat(r["date"])
            px = float(r["close"])
            if d > CUT or d in prices or not (math.isfinite(px) and px > 0):
                raise ValueError((path, d, px))
            if r["open"]:
                op, hi, lo = map(float, [r["open"], r["high"], r["low"]])
                if not (0 < lo <= min(op, px) and hi >= max(op, px)):
                    raise ValueError(("OHLC", path, d))
            elif r["high"] or r["low"]:
                raise ValueError(("partial OHLC", path, d))
            prices[d] = px
    if list(prices) != sorted(prices):
        raise ValueError(("unordered", path))
    return prices


def comparison(a, b, *, crypto=False, levels=True, since=None):
    ds = sorted(d for d in a.keys() & b.keys() if since is None or d >= since)
    if len(ds) < 3:
        raise ValueError("short overlap")
    pairs = [
        (x, y)
        for x, y in itertools.pairwise(ds)
        if (y - x).days <= (1 if crypto else 7)
    ]
    left = [math.log(a[y] / a[x]) for x, y in pairs]
    right = [math.log(b[y] / b[x]) for x, y in pairs]
    gaps = sorted(abs(u - v) * 10000 for u, v in zip(left, right))
    result = {
        "days": len(ds),
        "first": str(ds[0]),
        "last": str(ds[-1]),
        "pairs": len(pairs),
        "correlation": statistics.correlation(left, right),
        "median_absolute_log_return_difference_bps": statistics.median(gaps),
        "p95_absolute_log_return_difference_bps": gaps[int(0.95 * (len(gaps) - 1))],
    }
    if levels:
        diff = sorted(abs(a[d] / b[d] - 1) * 10000 for d in ds)
        result["median_absolute_level_difference_bps"] = statistics.median(diff)
        result["p95_absolute_level_difference_bps"] = diff[int(0.95 * (len(diff) - 1))]
    if crypto:
        other = {
            d: math.log(b[d] / b[d - timedelta(days=1)])
            for d in b
            if d - timedelta(days=1) in b
        }
        first = {
            d: math.log(a[d] / a[d - timedelta(days=1)])
            for d in a
            if d - timedelta(days=1) in a
        }
        result["return_correlation_first_d_second_d_plus_calendar_offset"] = {}
        for offset in (-1, 0, 1):
            shift = timedelta(days=offset)
            s = [
                (first[d], other[d + shift])
                for d in ds
                if d in first and d + shift in other
            ]
            result["return_correlation_first_d_second_d_plus_calendar_offset"][
                str(offset)
            ] = {"pairs": len(s), "rho": statistics.correlation(*zip(*s))}
    return result


def read_public(name):
    return json.loads((PUBLIC / name).read_text())


def main():
    checks = {}

    def add(path, receipt):
        checked(path, receipt["sha256"])
        series = bars(path)
        expected = (receipt["rows"], receipt["first"], receipt["last"])
        if (len(series), str(min(series)), str(max(series))) != expected:
            raise ValueError(("bad coverage", path, expected))
        checks[str(path.relative_to(ROOT))] = series

    for asset, meta in read_public("fonti.json")["instruments"].items():
        add(ROOT / "data" / (asset + ".csv"), meta)
    for place, assets in read_public("fonti-venue.json").items():
        for asset, r in assets.items():
            path = ROOT / "venues" / place / (asset + ".csv")
            add(path, r)
            checked(path.with_suffix(".volume.csv"), r["volume_sha256"])
    for asset, r in read_public("fonti-etf.json").items():
        for place, meta in r["series"].items():
            add(ROOT / "venues" / place / (asset + ".csv"), meta)
        checked(
            ROOT / "venues/YAHOO_QUOTES" / (asset + ".events.json"), r["events_sha256"]
        )
    for name, place in (
        ("fonti-fed.json", "FED"),
        ("fonti-fx-quotazioni.json", "HISTDATA"),
    ):
        for asset, r in read_public(name).items():
            path = ROOT / "venues" / place / (asset + ".csv")
            add(path, r)
            if place == "HISTDATA":
                checked(path.with_suffix(".quotes.csv"), r["sides_sha256"])
    for k, place in (("nav", "INVESCO_NAV"), ("nominal_nav", "INVESCO_NAV_QUOTES")):
        add(
            ROOT / "venues" / place / "NASDAQ100.csv",
            read_public("fonti-qqq-emittente.json")[k],
        )
    manifest = json.loads((SNAPSHOT / "manifest.json").read_text())
    frozen_hashes = {asset: r["sha256"] for asset, r in manifest["instruments"].items()}
    if sha(encoded(frozen_hashes)) != PREVIOUS or manifest["version"] != PREVIOUS:
        raise ValueError("prior native set differs from frozen version")
    for asset, r in manifest["instruments"].items():
        checked(SNAPSHOT / (asset + ".csv"), r["sha256"])
    blobs = []
    for path in sorted((ROOT / "source-blobs").glob("*.json")):
        receipt = json.loads(path.read_bytes())
        checked(path.with_suffix(".raw"), receipt["sha256"])
        blobs.append(receipt)

    def run(place_a, place_b, asset, **options):
        a = checks[place_a + "/" + asset + ".csv"]
        b = checks[place_b + "/" + asset + ".csv"]
        return comparison(a, b, **options)

    comparisons = {}
    for asset in ("BTC", "ETH"):
        comparisons[asset] = {}
        for a, b in (
            ("data", "venues/BITSTAMP"),
            ("data", "venues/KRAKEN"),
            ("venues/BITSTAMP", "venues/KRAKEN"),
        ):
            comparisons[asset][a + "--" + b] = run(a, b, asset, crypto=True)
    for asset in ("EURUSD", "GBPUSD", "JPYUSD"):
        comparisons[asset] = {
            x: run(
                "data",
                "venues/" + x,
                asset,
                since=date(2009, 5, 25) if x == "HISTDATA" else None,
            )
            for x in ("HISTDATA", "FED")
        }
    for asset in ("GLOBAL", "SP500", "NASDAQ100"):
        comparisons[asset] = {
            x: run("data", "venues/" + x, asset, levels=False)
            for x in (
                ("YAHOO_TR", "INVESCO_NAV") if asset == "NASDAQ100" else ("YAHOO_TR",)
            )
        }
    dump(
        PUBLIC / "fonti-verifica.json",
        {
            "validated_price_files": len(checks),
            "previous_snapshot": PREVIOUS,
            "previous_native_files": len(manifest["instruments"]),
            "raw_receipts": blobs,
            "comparisons": comparisons,
            "return_comparison": "Common observed dates only. Consecutive UTC calendar days for crypto; at most seven days between observed endpoints for other assets. Rates are correlations, not execution evidence. Indicative and exchange levels compared at each series' own fixing time. No gap interpolation.",
        },
    )
    print("Verified", len(checks), "series and", len(blobs), "source receipts")


if __name__ == "__main__":
    main()
