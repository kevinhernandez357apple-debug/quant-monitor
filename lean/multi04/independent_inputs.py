"""Parse the venues' original public responses without using either primary loader or ledger."""

import csv
import hashlib
import json
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STORE = Path.home() / ".local/share/quant-monitor"
OUT = ROOT / "risultati/MULTI-04/verifica"
STOP = date(2026, 11, 27)
DAY_SECONDS = 86400


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(path, digest):
    if sha(path) != digest:
        raise ValueError(f"Source changed: {path.name}")


def as_day(timestamp):
    return datetime.fromtimestamp(int(timestamp), timezone.utc).date()


def from_ohlcv(values):
    o, h, l, c, v = map(float, values)
    if min(o, c) < l or max(o, c) > h or l <= 0 or v <= 0:
        raise ValueError("invalid price/volume")
    return (o, h, l, c, v)


def kraken(asset):
    folder = STORE / (
        "tradingview-revision/rev2/market"
        if asset == "BTC"
        else "multiasset/eth-kraken-02"
    )
    pair = "XBTUSD" if asset == "BTC" else "ETHUSD"
    native = folder / (pair + "_1440.csv")
    hourly = folder / (pair + "_60.csv")
    recent = folder / ("XBTUSD_1440_recent.json" if asset == "BTC" else "recent.json")
    receipt = json.loads((folder / "receipt.json").read_text())
    hashes = receipt["files" if asset == "BTC" else "sha256"]
    for path in [native, hourly]:
        check(path, hashes[path.name])
    manifest = json.loads((ROOT / "risultati/MULTI-03/fonti-venue.json").read_text())
    check(recent, manifest["KRAKEN"][asset]["recent_sha256"])
    daily, hours = {}, {}
    for path, dest in [(native, daily), (hourly, hours)]:
        last_stamp = -1
        with path.open() as f:
            for row in csv.reader(f):
                stamp = int(row[0])
                day = as_day(stamp)
                if day > STOP or float(row[5]) <= 0 or int(row[6]) <= 0:
                    continue
                if stamp <= last_stamp:
                    raise ValueError("archive out of order")
                last_stamp = stamp
                bar = from_ohlcv(row[1:6])
                if dest is daily:
                    daily[day] = bar
                else:
                    hours.setdefault(day, []).append(bar)
    result = json.loads(recent.read_bytes())["result"]
    key = "XXBTZUSD" if asset == "BTC" else "XETHZUSD"
    for row in result[key]:
        d = as_day(row[0])
        if d <= STOP and float(row[6]) > 0 and int(row[7]) > 0:
            bar = from_ohlcv([*row[1:5], row[6]])
            if d in daily:
                if any(abs(bar[i] / daily[d][i] - 1) > 0.0002 for i in range(4)):
                    raise ValueError("REST vs archive mismatch")
            else:
                daily[d] = bar
    # Hourly envelopes can restrict the daily bounds only with independently reconciled daily extremes.
    accepted, conflicts = {}, 0
    for d, bars in hours.items():
        if d not in daily:
            conflicts += 1
            continue
        agg = (
            bars[0][0],
            max(b[1] for b in bars),
            min(b[2] for b in bars),
            bars[-1][3],
            sum(b[4] for b in bars),
        )
        if all(abs(a / b - 1) <= 2e-7 for a, b in zip(agg, daily[d])):
            accepted[d] = bars
        else:
            conflicts += 1
    return (
        dict(sorted(daily.items())),
        accepted,
        dict(
            rows=len(daily),
            hourly_days_verified=len(accepted),
            hourly_days_conflict=conflicts,
            hourly_bars_verified=sum(map(len, accepted.values())),
            hourly_first=str(min(accepted)),
            hourly_last=str(max(accepted)),
            inputs={p.name: sha(p) for p in (native, hourly, recent)},
        ),
    )


def bitstamp(asset):
    folder = STORE / "multi03/source-blobs"
    daily, hashes = {}, {}
    for path in sorted(folder.glob(f"bitstamp-{asset}-*.raw")):
        rec = json.loads(path.with_suffix(".json").read_bytes())
        check(path, rec["sha256"])
        hashes[path.name] = rec["sha256"]
        page = json.loads(path.read_bytes())["data"]
        if page["pair"] != asset + "/USD":
            raise ValueError("pair mismatch")
        for row in page["ohlc"]:
            d = as_day(row["timestamp"])
            if d > STOP or float(row["volume"]) <= 0:
                continue
            bar = from_ohlcv(row[k] for k in ["open", "high", "low", "close", "volume"])
            if d in daily and daily[d] != bar:
                raise ValueError("conflicting bars")
            daily[d] = bar
    return dict(sorted(daily.items())), {}, dict(rows=len(daily), inputs=hashes)


def normalized(asset, folder=None):
    path = (
        STORE
        / "multi03"
        / (("venues/" + folder) if folder else "data")
        / (asset + ".csv")
    )
    data = {}
    with path.open() as f:
        for row in csv.DictReader(f):
            d = date.fromisoformat(row["date"])
            if d <= STOP:
                c = float(row["close"])
                data[d] = (
                    float(row.get("open") or c),
                    float(row.get("high") or c),
                    float(row.get("low") or c),
                    c,
                    None,
                )
    return (
        data,
        {},
        dict(
            rows=len(data),
            inputs={path.name: sha(path)},
            type="shared normalized input; independent wallet and signal",
        ),
    )


def check_normalized(asset, venue, daily):
    folder = STORE / "multi03/venues" / venue
    with (folder / (asset + ".csv")).open() as f:
        prices = {
            date.fromisoformat(r["date"]): [
                float(r[k]) for k in ["open", "high", "low", "close"]
            ]
            for r in csv.DictReader(f)
        }
    with (folder / (asset + ".volume.csv")).open() as f:
        volumes = {
            date.fromisoformat(r["date"]): float(r["base_volume"])
            for r in csv.DictReader(f)
        }
    if prices.keys() != daily.keys() or volumes.keys() != daily.keys():
        raise ValueError((venue, asset, "different dates", set(prices) ^ set(daily)))
    return max(
        max(abs(a - b) for a, b in zip([*prices[d], volumes[d]], bar))
        for d, bar in daily.items()
    )
