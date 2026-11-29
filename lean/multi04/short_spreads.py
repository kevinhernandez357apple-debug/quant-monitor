"""Verify best bid/ask and displayed size at the model execution clock on archive dates."""

import csv
import io
import json
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from urllib.request import Request, urlopen

from .short_data import HOUR, OUT, ROOT, digest, dump, save, timestamp


def window(blob, tick):
    begin = (
        30
        + int.from_bytes(blob[26:28], "little")
        + int.from_bytes(blob[28:30], "little")
    )
    if blob[:4] != b"PK\x03\x04" or int.from_bytes(blob[8:10], "little") != 8:
        raise ValueError("ZIP type")
    txt = zlib.decompressobj(-15).decompress(blob[begin:]).decode("ascii")
    previous = None
    first = None
    matched = []
    for r in csv.DictReader(io.StringIO(txt[: txt.rfind("\n") + 1])):
        event = int(r["event_time"])
        if event < tick:
            previous = r
            continue
        if first is None:
            first = r
        if event > tick + 1000:
            break
        matched.append(r)
    if not previous or not first or not matched or event <= tick + 1000:
        raise ValueError("incomplete clock interval")
    return previous, first, matched


def download(symbol, d, url, t):
    limit = 32 * 1024**2
    req = Request(
        url,
        headers={"Range": f"bytes=0-{limit - 1}", "User-Agent": "Quant-Monitor/1.0"},
    )
    path = ROOT / "quote-depth" / f"{symbol}-{d}.zip.part"
    receipt = path.with_suffix(".json")
    if receipt.exists():
        meta = json.loads(receipt.read_text())
        blob = path.read_bytes()
        if digest(blob) != meta["sha256"] or url != meta["url"]:
            raise ValueError(path)
        return window(blob, t), meta
    for attempt in range(2):
        try:
            with urlopen(req, timeout=20) as source:
                if source.status != 206:
                    raise ValueError(source.status)
                # Stop as soon as some events are after the target second. Retain
                # the exact prefix read. No full-day or full monthly archive needed.
                blob = bytearray()
                inflater = zlib.decompressobj(-15)
                carry = b""
                while len(blob) < limit:
                    chunk = source.read(65536)
                    if not chunk:
                        break
                    if not blob:
                        offset = (
                            30
                            + int.from_bytes(chunk[26:28], "little")
                            + int.from_bytes(chunk[28:30], "little")
                        )
                        compressed = chunk[offset:]
                    else:
                        compressed = chunk
                    blob.extend(chunk)
                    rows = (carry + inflater.decompress(compressed)).split(b"\n")
                    carry = rows.pop()
                    if rows and int(rows[-1].split(b",")[-1].strip()) > t + 1500:
                        break
                by = bytes(blob)
                meta = {
                    "day": d,
                    "symbol": symbol,
                    "url": url,
                    "server_range": source.headers.get("Content-Range"),
                    "consumed_bytes": len(by),
                    "sha256": digest(by),
                    "at": datetime.now(timezone.utc).isoformat(),
                }
            result = window(by, t)
            save(path, by)
            dump(receipt, meta)
            return result, meta
        except OSError:
            if attempt:
                raise
            time.sleep(1)


def process(args):
    symbol, d = args
    t = timestamp(date.fromisoformat(d)) + HOUR
    url = f"https://data.binance.vision/data/futures/um/daily/bookTicker/{symbol}/{symbol}-bookTicker-{d}.zip"
    (before, after, sample), meta = download(symbol, d, url, t)
    with (ROOT / (symbol + ".csv")).open() as f:
        op = next(float(r["open"]) for r in csv.DictReader(f) if int(r["hour"]) == t)

    def summary(r):
        bid, ask = float(r["best_bid_price"]), float(r["best_ask_price"])
        if not 0 < bid <= ask:
            raise ValueError(r)
        return {
            "offset_ms": int(r["event_time"]) - t,
            "full_spread_bp": (ask - bid) / ((ask + bid) / 2) * 10000,
            "buy_slip_vs_first_print_bp": (ask / op - 1) * 10000,
            "sell_slip_vs_first_print_bp": (1 - bid / op) * 10000,
            "top_bid_capacity_usdt": bid * float(r["best_bid_qty"]),
            "top_ask_capacity_usdt": ask * float(r["best_ask_qty"]),
        }

    vals = [summary(r) for r in sample]
    return {
        "receipt": meta,
        "immediately_preceding": summary(before),
        "first_at_or_after": summary(after),
        "first_second_events": len(vals),
        "first_second_worst_spread_bp": max(v["full_spread_bp"] for v in vals),
    }


def main():
    source = json.loads((OUT / "sources.json").read_text())
    jobs = [
        (sym, d)
        for sym, r in source["products"].items()
        for d in r["books"]["unique_days"]
    ]
    with ThreadPoolExecutor(2) as pool:
        result = list(pool.map(process, jobs))
    dump(
        OUT / "spread-verifica.json",
        {
            "method": "Diagnostic on the four predesignated accessible dates each symbol, day 01:00 UTC, at actual rebalance clock. Timestamp event_time. First inside quotes and size observed, not personal fills; first print from official hourly candle. Dates with monthly contributions can trigger rebalancing. Positive slippage values are adverse. No full-history substitution.",
            "observations": result,
        },
    )
    print(len(result), "actual 01:00 UTC quote windows")


if __name__ == "__main__":
    main()
