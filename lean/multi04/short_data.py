"""Frozen public-feed snapshots for the unleveraged-equivalent perpetual experiment."""

import csv
import hashlib
import io
import json
import math
import os
import time
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path.home() / ".local/share/quant-monitor/multi04/short"
OUT = Path(__file__).resolve().parents[2] / "risultati/MULTI-04/short"
START, END = date(2020, 1, 1), date(2026, 11, 27)
HOUR = 3_600_000
DAY = 24 * HOUR
API = "https://fapi.binance.com/fapi/v1/"
SPOT = Path.home() / ".local/share/quant-monitor/multi03/data"


def timestamp(d):
    return (d - date(1970, 1, 1)).days * DAY


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(content)
        tmp = Path(f.name)
    os.replace(tmp, path)


def dump(path, obj):
    save(
        path,
        (
            json.dumps(
                obj, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2
            )
            + "\n"
        ).encode(),
    )


def fetch(key, url, prefix=None):
    rawpath = ROOT / "raw" / f"{key}.raw"
    receipt = rawpath.with_suffix(".json")
    if receipt.exists():
        r = json.loads(receipt.read_bytes())
        raw = rawpath.read_bytes()
        if r["sha256"] != digest(raw) or r["url"] != url:
            raise ValueError(key)
        return raw
    headers = {"User-Agent": "Quant-Monitor/1.0; personal quantitative research"}
    if prefix:
        headers["Range"] = f"bytes=0-{prefix - 1}"
    for i in range(3):
        try:
            with urlopen(Request(url, headers=headers), timeout=20) as f:
                if prefix and f.status != 206:
                    raise ValueError((key, "expected partial ZIP", f.status))
                raw = f.read(prefix or -1)
                ranged = f.headers.get("Content-Range")
            break
        except HTTPError as ex:
            if i == 2 or ex.code not in [408, 429, 500, 502, 503, 504]:
                raise
            time.sleep(1 + 2 * i)
        except (TimeoutError, OSError):
            if i == 2:
                raise
            time.sleep(1 + 2 * i)
    save(rawpath, raw)
    dump(
        receipt,
        {
            "key": key,
            "url": url,
            "sha256": digest(raw),
            "length": len(raw),
            "content_range": ranged,
            "at": datetime.now(timezone.utc).isoformat(),
        },
    )
    return raw


def dates(start, end):
    return [start + timedelta(days=x) for x in range((end - start).days + 1)]


def collect(pair):
    start = timestamp(START)
    stop = timestamp(END) + DAY
    klines = {}
    for method in ("klines", "markPriceKlines"):
        store = {}
        for t in range(start, stop, 40 * DAY):
            end = min(stop, t + 40 * DAY)
            args = urlencode(
                {
                    "symbol": pair,
                    "interval": "1h",
                    "startTime": t,
                    "endTime": end - 1,
                    "limit": 1000,
                }
            )
            key = f"{pair}-{method}-{t}"
            rows = json.loads(fetch(key, API + method + "?" + args))
            for row in rows:
                s = int(row[0])
                ohlc = list(map(float, row[1:5]))
                if (
                    not t <= s < end
                    or s % HOUR
                    or s in store
                    or int(row[6]) != s + HOUR - 1
                ):
                    raise ValueError((pair, method, row[:3]))
                o, h, l, c = ohlc
                if not 0 < l <= min(o, c) <= max(o, c) <= h:
                    raise ValueError((pair, s, ohlc))
                if method == "klines" and (float(row[5]) <= 0 or int(row[8]) <= 0):
                    continue
                store[s] = ohlc
        klines[method] = store
    rates = {}
    for t in range(start, stop, 240 * DAY):
        end = min(stop, t + 240 * DAY)
        args = urlencode(
            {"symbol": pair, "startTime": t, "endTime": end - 1, "limit": 1000}
        )
        rows = json.loads(fetch(f"{pair}-fundingRate-{t}", API + "fundingRate?" + args))
        if len(rows) >= 1000:
            raise ValueError("potentially incomplete page")
        for row in rows:
            s = int(row["fundingTime"])
            hour = (s // HOUR) * HOUR
            if (
                not t <= s < end
                or s - hour > 60000
                or row["symbol"] != pair
                or hour in rates
                or row.get("rateType", "Regular") != "Regular"
            ):
                raise ValueError((pair, row))
            price = row.get("markPrice")
            rates[hour] = (
                s,
                float(row["fundingRate"]),
                float(price) if price and float(price) > 0 else None,
            )
    agreed = set(klines["klines"]) & set(klines["markPriceKlines"])
    out = io.StringIO(newline="")
    w = csv.writer(out, lineterminator="\n")
    w.writerow(
        (
            "hour",
            "open",
            "high",
            "low",
            "close",
            "mark_open",
            "mark_high",
            "mark_low",
            "mark_close",
            "settle_ms",
            "rate",
            "settlement_mark",
        )
    )
    for s in sorted(agreed):
        rr = rates.get(s, ("", "", ""))
        w.writerow([s, *klines["klines"][s], *klines["markPriceKlines"][s], *rr])
    raw = out.getvalue().encode()
    save(ROOT / (pair + ".csv"), raw)
    # Spot-check both machine endpoints against the exchange's SHA-256 signed-by-publication archives.
    for side in ("klines", "markPriceKlines", "fundingRate"):
        mon = "2024-02"
        rate = side == "fundingRate"
        tf = "" if rate else "1h/"
        name = pair + "-" + ("fundingRate" if rate else "1h") + "-" + mon + ".zip"
        stem = f"https://data.binance.vision/data/futures/um/monthly/{side}/{pair}/{tf}{name}"
        b = fetch(pair + "-archive-" + side, stem)
        cs = (
            fetch(pair + "-checksum-" + side, stem + ".CHECKSUM")
            .decode()
            .strip()
            .split()[0]
        )
        if digest(b) != cs:
            raise ValueError(name)
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            rec = list(csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))))
        rec = [i for i in rec if i and i[0].isdigit()]
        if not rec:
            raise ValueError(name)
        for r in rec:
            s = int(r[0])
            h = s // HOUR * HOUR
            if rate:
                if rates[h][1] != float(r[2]):
                    raise ValueError((pair, side, h))
            elif list(map(float, r[1:5])) != klines[side][s]:
                raise ValueError((pair, side, s))
    return {
        "rows": len(agreed),
        "missing_trade_hours": (stop - start) // HOUR - len(klines["klines"]),
        "missing_mark_hours": (stop - start) // HOUR - len(klines["markPriceKlines"]),
        "expected_funding_hours": 8,
        "funding_records": len(rates),
        "missing_hourly_rate_8h_grid": [
            str(datetime.fromtimestamp(h / 1000, timezone.utc))
            for h in range(start, stop, 8 * HOUR)
            if h not in rates
        ],
        "off_grid": [v[0] for t, v in rates.items() if t % (8 * HOUR) != 0],
        "event_marks": sum(v[2] is not None for v in rates.values()),
        "first_event_mark": min(v[0] for v in rates.values() if v[2]),
        "sha256": digest(raw),
        "official_feb_2024_archive_match": True,
    }


def books(pair):
    # The provider's bookTicker archive is large. Read the initial DEFLATE block
    # only, as explicitly identified by the archive byte-range receipt. Diagnostic.
    samples = []
    missing = []
    for d in [
        "2023-06-01",
        "2023-09-01",
        "2023-12-01",
        "2024-03-01",
        "2024-06-01",
        "2024-09-01",
        "2024-12-01",
        "2025-03-01",
        "2025-06-01",
        "2026-03-01",
    ]:
        url = f"https://data.binance.vision/data/futures/um/daily/bookTicker/{pair}/{pair}-bookTicker-{d}.zip"
        try:
            b = fetch(f"{pair}-book-{d}", url, prefix=16384)
        except HTTPError as e:
            if e.code not in (403, 404):
                raise
            missing.append(d)
            continue
        if b[:4] != b"PK\x03\x04" or int.from_bytes(b[8:10], "little") != 8:
            raise ValueError("ZIP header")
        start = (
            30 + int.from_bytes(b[26:28], "little") + int.from_bytes(b[28:30], "little")
        )
        data = zlib.decompressobj(-15).decompress(b[start:]).decode().splitlines()[:-1]
        rows = list(csv.reader(data))
        header = rows[0]
        if header[0].isdigit():
            raise ValueError(("unknown columns", header))
        fields = {v.strip(): i for i, v in enumerate(header)}
        for r in rows[1:]:
            bid = float(r[fields["best_bid_price"]])
            ask = float(r[fields["best_ask_price"]])
            if not 0 < bid <= ask:
                raise ValueError("crossed book")
            samples.append((d, 10000 * (ask - bid) / ((bid + ask) / 2)))
    if not samples:
        return {"samples": 0, "missing": missing}
    values = sorted(y for _, y in samples)
    return {
        "samples": len(values),
        "unique_days": sorted({d for d, _ in samples}),
        "median_full_bps": values[len(values) // 2],
        "max_full_bps": values[-1],
        "missing": missing,
        "method": "First complete snapshots in 16 KiB ZIP prefix UTC midnight of predetermined dates. Serially dependent. No contemporaneous executable spread archive at 01:00 for all orders.",
    }


def main():
    with ThreadPoolExecutor(2) as ex:
        product = dict(
            zip(("BTCUSDT", "ETHUSDT"), ex.map(collect, ("BTCUSDT", "ETHUSDT")))
        )
    info = json.loads(fetch("exchangeInfo", API + "exchangeInfo"))
    table = json.loads(
        fetch(
            "brackets",
            "https://www.binance.com/bapi/futures/v1/friendly/future/common/brackets",
        )
    )
    u = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?" + urlencode(
        {
            "assets": "usdt",
            "metrics": "PriceUSD",
            "start_time": "2019-12-30",
            "end_time": str(END),
            "page_size": 10000,
        }
    )
    fx = json.loads(fetch("usdt-usd", u))
    assert not fx["next_page_url"] if "next_page_url" in fx else True
    fxr = {r["time"][:10]: float(r["PriceUSD"]) for r in fx["data"]}
    if len(fxr) != len(dates(date(2019, 12, 30), END)) or not all(
        math.isfinite(p) and p > 0 for p in fxr.values()
    ):
        raise ValueError("incomplete USDT/USD")
    dump(ROOT / "conversion.json", fxr)
    for pair, q in product.items():
        q["contract"] = next(
            {
                k: r[k]
                for k in [
                    "symbol",
                    "pair",
                    "contractType",
                    "marginAsset",
                    "quoteAsset",
                    "liquidationFee",
                    "filters",
                    "onboardDate",
                ]
            }
            for r in info["symbols"]
            if r["symbol"] == pair
        )
        entries = table["data"]
        if isinstance(entries, dict):
            entries = entries.get("brackets", entries.get("symbols", entries))
        q["tiers"] = next(r for r in entries if r["symbol"] == pair)
        q["books"] = books(pair)
    dump(
        OUT / "sources.json",
        {
            "products": product,
            "conversion_sha": digest((ROOT / "conversion.json").read_bytes()),
            "funding_archive": "https://data.binance.vision/?prefix=data/futures/um/monthly/fundingRate/",
            "inputs": [
                json.loads(p.read_bytes())
                for p in sorted((ROOT / "raw").glob("*.json"))
            ],
        },
    )
    print(
        {
            p: {k: v for k, v in q.items() if k not in ("contract", "tiers")}
            for p, q in product.items()
        },
        flush=True,
    )


if __name__ == "__main__":
    main()
