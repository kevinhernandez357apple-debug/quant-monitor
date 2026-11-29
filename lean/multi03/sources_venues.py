"""Independent venue observations and the observable size limits of early Bitcoin markets."""

import csv
import io
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from statistics import median
from urllib.parse import urlencode

from .sources import CUT, PUBLIC, ROOT, STATE, atomic, dump, payload, save_bars, sha


def from_unix(stamp):
    if int(stamp) % 86400:
        raise ValueError("daily UTC bars expected")
    return datetime.fromtimestamp(int(stamp), timezone.utc).date()


def save(venue, asset, bars, vols):
    path = ROOT / "venues" / venue / (asset + ".csv")
    summary = save_bars(path, bars)
    actual = dict(sorted(vols.items()))
    yearly = {}
    for year in sorted({d.year for d in bars}):
        rows = [d for d in bars if d.year == year]
        # The highs bound total possible traded dollar value from above. If even
        # that bound is below the budget, a full 10k purchase was impossible.
        hi = [float(Decimal(bars[d][1]) * actual[d][0]) for d in rows]
        lo = [float(Decimal(bars[d][2]) * actual[d][0]) for d in rows]
        yearly[str(year)] = {
            "positive_volume_days": len(rows),
            "days_dollar_upper_bound_below_10000": sum(v < 10000 for v in hi),
            "days_dollar_upper_bound_below_500": sum(v < 500 for v in hi),
            "median_daily_turnover_lower_usd": median(lo),
            "median_daily_turnover_upper_usd": median(hi),
        }
    data = io.StringIO(newline="")
    w = csv.writer(data, lineterminator="\n")
    w.writerow(
        (
            "date",
            "base_volume",
            "trades_if_reported",
            "daily_lower_usd",
            "daily_upper_usd",
        )
    )
    for d, (volume, trades) in actual.items():
        w.writerow(
            (
                str(d),
                str(volume),
                trades,
                *[str(volume * Decimal(bars[d][i])) for i in (2, 1)],
            )
        )
    raw = data.getvalue().encode()
    atomic(path.with_suffix(".volume.csv"), raw)
    return dict(
        summary,
        volume_sha256=sha(raw),
        yearly=yearly,
        missing_between_first_and_last=(max(bars) - min(bars)).days + 1 - len(bars),
    )


def ohlc(values):
    o, h, l, c = map(Decimal, values)
    if (
        min(o, c) < l
        or h < max(o, c)
        or l <= 0
        or not all(v.is_finite() for v in (o, h, l, c))
    ):
        raise ValueError(values)
    return (o, h, l, c)


def bitstamp(asset):
    start = date(2011, 8, 18) if asset == "BTC" else date(2017, 1, 1)
    dates = [
        start + timedelta(days=900 * i) for i in range((CUT - start).days // 900 + 1)
    ]
    bars = {}
    vols = {}
    zero = []
    input_files = []

    def load(d):
        stop = min(CUT, d + timedelta(days=899))
        args = urlencode(
            {
                "step": 86400,
                "limit": (stop - d).days + 1,
                "start": (d - date(1970, 1, 1)).days * 86400,
            }
        )
        key = f"bitstamp-{asset}-{d}"
        url = f"https://www.bitstamp.net/api/v2/ohlc/{asset.lower()}usd/?" + args
        rec = json.loads(payload(key, url))["data"]
        if rec["pair"] != asset + "/USD":
            raise ValueError(rec["pair"])
        return d, stop, key, rec["ohlc"]

    with ThreadPoolExecutor(3) as pool:
        pages = list(pool.map(load, dates))
    for d, stop, key, items in pages:
        input_files.append(key)
        for row in items:
            t = from_unix(row["timestamp"])
            if not d <= t <= stop:
                continue
            vol = Decimal(row["volume"])
            if vol == 0:
                zero.append(t)
                continue
            if vol < 0 or t in bars:
                raise ValueError((t, vol))
            bars[t] = ohlc(row[k] for k in ("open", "high", "low", "close"))
            vols[t] = (vol, "")
    summary = save("BITSTAMP", asset, bars, vols)
    return dict(
        summary,
        raw_sources=input_files,
        zero_volume_candles_removed=len(zero),
        first_liquidity_10k_bound=next(
            str(d) for d in sorted(bars) if vols[d][0] * bars[d][1] >= 10000
        ),
    )


def kraken(asset):
    if asset == "BTC":
        folder = STATE / "tradingview-revision/rev2/market"
        pair = "XBTUSD"
        recent = "XBTUSD_1440_recent.json"
    else:
        folder = STATE / "multiasset/eth-kraken-02"
        pair = "ETHUSD"
        recent = "recent.json"
    f = folder / (pair + "_1440.csv")
    rf = folder / recent
    receipt = json.loads((folder / "receipt.json").read_text())
    hashes = next(
        v
        for k, v in receipt.items()
        if isinstance(v, dict) and f.name in v and len(v[f.name]) == 64
    )
    if sha(f.read_bytes()) != hashes[f.name]:
        raise ValueError(pair)
    bars = {}
    vols = {}
    common = 0
    gap = 0.0
    max_volume_error = 0.0
    for row in csv.reader(f.open()):
        d = from_unix(row[0])
        if d > CUT or Decimal(row[5]) <= 0 or int(row[6]) <= 0:
            continue
        if d in bars:
            raise ValueError(d)
        bars[d] = ohlc(row[1:5])
        vols[d] = (Decimal(row[5]), int(row[6]))
    recent_raw = rf.read_bytes()
    if recent in hashes and sha(recent_raw) != hashes[recent]:
        raise ValueError(recent)
    rec = json.loads(recent_raw)
    if rec["error"]:
        raise ValueError(rec["error"])
    items = rec["result"]["XXBTZUSD" if asset == "BTC" else "XETHZUSD"]
    for row in items:
        d = from_unix(row[0])
        if d > CUT or Decimal(row[6]) <= 0 or int(row[7]) == 0:
            continue
        prices = ohlc(row[1:5])
        if d in bars:
            common += 1
            gap = max(
                gap, max(float(abs(a / b - 1) * 10000) for a, b in zip(prices, bars[d]))
            )
            max_volume_error = max(
                max_volume_error, abs(float(Decimal(row[6]) - vols[d][0]))
            )
            continue
        bars[d] = prices
        vols[d] = (Decimal(row[6]), int(row[7]))
    if common == 0 or gap > 2:
        raise ValueError(("Kraken archive/REST mismatch", common, gap))
    return dict(
        save("KRAKEN", asset, bars, vols),
        archive_sha256=sha(f.read_bytes()),
        recent_sha256=sha(rf.read_bytes()),
        archive_rest_common=common,
        archive_rest_max_ohlc_gap_bps=gap,
        archive_rest_max_volume_difference=max_volume_error,
        archive_member=f.name,
        manifest_url="https://assets.kraken.com/marketing/institutions/OHLCVT_Full_PARTS_SHA256SUMS.txt",
        rest_url=f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval=1440",
    )


def main():
    outputs = {}
    with ThreadPoolExecutor(2) as p:
        for venue, fn in (("BITSTAMP", bitstamp), ("KRAKEN", kraken)):
            outputs[venue] = dict(zip(("BTC", "ETH"), p.map(fn, ("BTC", "ETH"))))
    dump(PUBLIC / "fonti-venue.json", outputs)
    print(
        {
            v: {k: (m["first"], m["last"], m["rows"]) for k, m in assets.items()}
            for v, assets in outputs.items()
        }
    )


if __name__ == "__main__":
    main()
