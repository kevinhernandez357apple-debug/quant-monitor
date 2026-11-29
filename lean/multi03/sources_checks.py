"""Dated central-bank observations, stock-market series and hash-checked Bitcoin subsidy events."""

import hashlib
import html
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from .sources import CUT, PUBLIC, ROOT, close_rows, dump, payload, save_bars, sha


def federal(code, asset):
    rates = {}
    sources = []
    for period in ("89", "96", "00") if asset != "EURUSD" else ("96", "00"):
        url = f"https://www.federalreserve.gov/releases/h10/hist/dat{period}_{code}.htm"
        key = f"fed-{asset}-{period}"
        raw = payload(key, url)
        h = raw.decode(errors="replace")
        if asset == "JPYUSD" and not re.search(
            r"YEN.{0,30}(DOLLAR|\$US|US\$)", h, re.IGNORECASE
        ):
            raise ValueError("unverified rate direction")
        seen = 0
        for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>", h, re.IGNORECASE | re.DOTALL):
            cells = [
                html.unescape(re.sub("<[^>]*>", "", v)).strip()
                for v in re.findall(
                    r"<t[dh]\b[^>]*>(.*?)</t[dh]>", tr, re.IGNORECASE | re.DOTALL
                )
            ]
            if (
                len(cells) != 2
                or not re.fullmatch(r"\d{1,2}-[A-Za-z]{3}-\d{2}", cells[0])
                or cells[1] == "ND"
            ):
                continue
            day = datetime.strptime(cells[0], "%d-%b-%y").date()  # noqa: DTZ007 (published civil date)
            if day > CUT:
                continue
            px = Decimal(cells[1])
            if px <= 0 or day in rates:
                raise ValueError((day, cells))
            rates[day] = 1 / px if asset == "JPYUSD" else px
            seen += 1
        if not seen:
            raise ValueError((asset, period, "empty"))
        sources.append({"url": url, "valid": seen, "sha256": sha(raw)})
    report = save_bars(ROOT / "venues/FED" / (asset + ".csv"), close_rows(rates))
    return dict(report, sources=sources)


def stock(asset, symbol):
    start = int(datetime(1993, 1, 1, tzinfo=timezone.utc).timestamp())
    end = int(datetime(2026, 11, 28, tzinfo=timezone.utc).timestamp())
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?period1={start}&period2={end}&interval=1d&events=div%2Csplits%2CcapitalGains"
    key = f"etf-{symbol}-yahoo"
    raw = payload(key, url)
    obj = json.loads(raw)["chart"]["result"][0]
    meta = obj["meta"]
    if (
        meta["currency"] != "USD"
        or meta["symbol"] != symbol
        or meta["instrumentType"] != "ETF"
    ):
        raise ValueError(meta["symbol"])
    q = obj["indicators"]["quote"][0]
    adj = obj["indicators"]["adjclose"][0]["adjclose"]

    def local(t):
        return datetime.fromtimestamp(int(t), ZoneInfo("America/New_York")).date()

    events = obj.get("events", {})
    cash = {}
    records = []
    for key, entries in events.items():
        for e in entries.values():
            d = local(e["date"])
            if d > CUT:
                continue
            records.append(dict(day=str(d), event=key, **e))
            if key in ("capitalGains", "dividends"):
                cash[d] = cash.get(d, 0) + float(e["amount"])
            elif key != "splits":
                raise ValueError(key)
    spot = {}
    adjusted = {}
    rebuilt = {}
    last = None
    tri = 100.0
    skipped = []
    for i, t in enumerate(obj["timestamp"]):
        day = local(t)
        if day > CUT:
            continue
        prices = tuple(q[k][i] for k in ("open", "high", "low", "close"))
        if None in prices or not adj[i] or not q["volume"][i]:
            skipped.append(str(day))
            continue
        if day in spot or min(prices) <= 0:
            raise ValueError((symbol, day))
        close = prices[-1]
        spot[day] = prices
        adjusted[day] = tuple(v * adj[i] / close for v in prices)
        if last is not None:
            tri *= (close + cash.get(day, 0.0)) / last
        rebuilt[day] = tri
        last = close
    unmatched = [d for d in cash if d not in spot]
    if unmatched:
        # No silent shifting or applying a distribution on an invented trading date.
        raise ValueError((symbol, unmatched))
    # Historical closes are split-adjusted by Yahoo. Undo subsequent splits for
    # audit of tradable dollars per contemporaneous share and whole-share sizing.
    split_events = {
        local(e["date"]): float(e["numerator"]) / float(e["denominator"])
        for e in events.get("splits", {}).values()
        if local(e["date"]) <= CUT
    }
    as_traded = {}
    multiplier = 1.0
    for day in sorted(spot, reverse=True):
        as_traded[day] = tuple(value * multiplier for value in spot[day])
        multiplier *= split_events.get(day, 1.0)
    if not split_events.keys() <= spot.keys():
        raise ValueError("Split on unobserved date")
    amounts = {}
    for place, rows in (
        ("YAHOO", adjusted),
        ("YAHOO_QUOTES", spot),
        ("YAHOO_AS_TRADED", as_traded),
        ("YAHOO_TR", close_rows(rebuilt)),
    ):
        amounts[place] = save_bars(ROOT / "venues" / place / (asset + ".csv"), rows)
    events_file = ROOT / "venues/YAHOO_QUOTES" / (asset + ".events.json")
    dump(events_file, records)
    return {
        "raw_sha256": sha(raw),
        "url": url,
        "exchange": meta["fullExchangeName"],
        "events_sha256": sha(events_file.read_bytes()),
        "dividend_events": len(events.get("dividends", {})),
        "split_events": len(events.get("splits", {})),
        "corporate_action_counts": {k: len(v) for k, v in events.items()},
        "missing_or_no_volume": skipped,
        "series": amounts,
    }


def halving(height):
    url = "https://blockstream.info/api"
    key = f"block-{height}"
    block_id = payload(key + "-id", url + f"/block-height/{height}").decode().strip()
    block = json.loads(payload(key + "-json", url + "/block/" + block_id))
    header = bytes.fromhex(
        payload(key + "-header", url + "/block/" + block_id + "/header")
        .decode()
        .strip()
    )
    computed = hashlib.sha256(hashlib.sha256(header).digest()).digest()[::-1].hex()
    second = (
        payload(key + "-node2", "https://mempool.space/api/block-height/" + str(height))
        .decode()
        .strip()
    )
    if (
        block["height"] != height
        or block["id"] != computed
        or second != computed
        or block_id != computed
    ):
        raise ValueError(height)
    stamp = int.from_bytes(header[68:72], "little")
    if stamp != block["timestamp"]:
        raise ValueError(stamp)
    return {
        "height": height,
        "hash": computed,
        "utc": datetime.fromtimestamp(stamp, timezone.utc).isoformat(),
        "header_hex": header.hex(),
        "block_url": url + "/block/" + block_id,
        "explorer": f"https://mempool.space/block/{height}",
    }


def main():
    with ThreadPoolExecutor(4) as ex:
        stocks = {
            k: ex.submit(stock, k, v)
            for k, v in (("GLOBAL", "VT"), ("SP500", "SPY"), ("NASDAQ100", "QQQ"))
        }
        rates = {
            k: ex.submit(federal, c, k)
            for k, c in (("GBPUSD", "uk"), ("JPYUSD", "ja"), ("EURUSD", "eu"))
        }
        blocks = [ex.submit(halving, h) for h in (210000, 420000, 630000, 840000)]
        equity = {k: v.result() for k, v in stocks.items()}
        dump(PUBLIC / "fonti-etf.json", equity)
        for k, v in rates.items():
            print(k, v.result()["first"], v.result()["last"])
        dump(PUBLIC / "fonti-fed.json", {k: v.result() for k, v in rates.items()})
        dump(PUBLIC / "fonti-halving.json", [v.result() for v in blocks])


if __name__ == "__main__":
    main()
