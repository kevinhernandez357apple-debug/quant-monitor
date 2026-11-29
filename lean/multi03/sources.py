"""Rebuild the nine native-date close series and exchange validation inputs for MULTI-03."""

import csv
import hashlib
import io
import json
import math
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from lean.multiasset import data as old

STATE = Path.home() / ".local/share/quant-monitor"
ROOT = STATE / "multi03"
PUBLIC = Path(__file__).resolve().parents[2] / "risultati/MULTI-03"
CUT = date(2026, 11, 27)
PREVIOUS = "3386c7aae4423a8ade2abb0ae9af8897d8a9eb04282198e0f409592ad282ea85"
SNAPSHOT = STATE / "multiasset/data-versions" / PREVIOUS
MANIFEST = PUBLIC / "fonti.json"
DAY = timedelta(days=1)
UA = "Mozilla/5.0 (Quant Monitor; noncommercial personal historical research)"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def atomic(p, content):
    p.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=p.parent, delete=False) as f:
        f.write(content)
        temp = Path(f.name)
    temp.replace(p)


def dump(p, obj):
    atomic(
        p,
        (
            json.dumps(
                obj, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False
            )
            + "\n"
        ).encode(),
    )


def payload(key, url):
    file = ROOT / "source-blobs" / (key + ".raw")
    receipt = file.with_suffix(".json")
    if file.exists() and receipt.exists():
        meta = json.loads(receipt.read_bytes())
        raw = file.read_bytes()
        if meta["sha256"] != sha(raw) or meta["url"] != url:
            raise ValueError("Frozen source changed: " + key)
        return raw
    with urlopen(Request(url, headers={"User-Agent": UA}), timeout=50) as response:
        raw = response.read()
    atomic(file, raw)
    dump(
        receipt,
        {
            "key": key,
            "url": url,
            "sha256": sha(raw),
            "bytes": len(raw),
            "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        },
    )
    return raw


def save_bars(path, rows):
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(old.HEADER)
    for d, values in sorted(rows.items()):
        if d > CUT or not all(
            math.isfinite(float(v)) and float(v) > 0 for v in values if v != ""
        ):
            raise ValueError((path.name, d))
        writer.writerow((d.isoformat(), *values))
    content = out.getvalue().encode()
    atomic(path, content)
    return {
        "first": min(rows).isoformat(),
        "last": max(rows).isoformat(),
        "rows": len(rows),
        "sha256": sha(content),
    }


def close_rows(series):
    return {d: ("", "", "", v) for d, v in series.items()}


def base(asset):
    receipt = json.loads((SNAPSHOT / "manifest.json").read_bytes())["instruments"][
        asset
    ]
    raw = (SNAPSHOT / (asset + ".csv")).read_bytes()
    if sha(raw) != receipt["sha256"]:
        raise ValueError(asset)
    series = {
        date.fromisoformat(r["date"]): Decimal(r["close"])
        for r in csv.DictReader(io.StringIO(raw.decode()))
    }
    return series


def join(before, original, tolerance):
    overlap = sorted(before.keys() & original.keys())
    if not overlap or overlap[0] != min(original):
        raise ValueError("missing seam")
    gaps = [abs(float(before[d] / original[d] - 1)) * 10000 for d in overlap]
    if gaps[0] > tolerance:
        raise ValueError(("discontinuous seam", overlap[0], gaps[0]))
    old_end = max((d for d in before if d < min(original)), default=None)
    joined = {d: p for d, p in before.items() if d < min(original)}
    return joined | original, {
        "kept_from_original": len(original),
        "new_before": len(joined),
        "overlap_n": len(overlap),
        "last_extension": old_end.isoformat() if old_end else None,
        "first_retained": overlap[0].isoformat(),
        "seam_provider_gap_bps": gaps[0],
        "median_overlap_gap_bps": sorted(gaps)[len(gaps) // 2],
        "max_overlap_gap_bps": max(gaps),
    }


def ecb(ccy):
    key = f"EXR.D.{ccy}.EUR.SP00.A"
    url = f"https://data-api.ecb.europa.eu/service/data/EXR/D.{ccy}.EUR.SP00.A?startPeriod=1999-01-01&endPeriod={CUT}&format=csvdata"
    raw = payload("ecb-" + ccy, url)
    rates = {}
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        if row["KEY"] != key:
            raise ValueError(key)
        if row["OBS_STATUS"] == "H" and not row["OBS_VALUE"]:
            continue
        if row["OBS_STATUS"] != "A":
            raise ValueError(row["OBS_STATUS"])
        old.add(rates, row["TIME_PERIOD"], row["OBS_VALUE"])
    return rates


def equity_gold(rates):
    # The prior issuer snapshot uses a rolling window. Use only actual XETR prints
    # from the earlier vendor portion, checked against issuer closes at the seam.
    start = int(datetime(2007, 11, 20, tzinfo=timezone.utc).timestamp())
    end = int(datetime(2026, 11, 28, tzinfo=timezone.utc).timestamp())
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/4GLD.DE?period1={start}&period2={end}&interval=1d"
    rec = json.loads(payload("gold-xetr-daily", url))["chart"]["result"][0]
    m = rec["meta"]
    if m["symbol"] != "4GLD.DE" or m["currency"] != "EUR" or m["exchangeName"] != "GER":
        raise ValueError((m["symbol"], m["currency"], m["exchangeName"]))
    q = rec["indicators"]["quote"][0]
    fx = {}
    exclude = 0
    for t, c, v in zip(rec["timestamp"], q["close"], q["volume"], strict=True):
        d = datetime.fromtimestamp(t, ZoneInfo("Europe/Berlin")).date()
        if c is None or not v or d not in rates or d > CUT:
            exclude += 1
            continue
        old.add(fx, str(d), Decimal(str(c)) * rates[d])
    return fx, {
        "excluded_without_volume_or_same_day_fx": exclude,
        "venue": m["exchangeName"],
        "source": "Yahoo Finance 4GLD.DE last exchange price x same-day ECB USD/EUR",
    }


def main():
    root = ROOT / "data"
    root.mkdir(parents=True, exist_ok=True)
    summary = {
        "previous_snapshot": PREVIOUS,
        "cutoff": str(CUT),
        "instruments": {},
        "seams": {},
    }

    def add(name, s, label):
        summary["instruments"][name] = dict(
            save_bars(root / (name + ".csv"), close_rows(s)), source=label
        )

    for asset in ("GLOBAL", "SP500", "NASDAQ100", "ETH"):
        add(asset, base(asset), "Frozen MULTI-01 native series")
    btcurl = (
        "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?"
        + urlencode(
            {
                "assets": "btc",
                "metrics": "PriceUSD",
                "start_time": "2009-01-01",
                "end_time": "2015-03-31",
                "page_size": 10000,
            }
        )
    )
    early, overlap = join(
        old.crypto(payload("btc-cm-early", btcurl), "BTC"), base("BTC"), 1
    )
    add(
        "BTC",
        early,
        "Coin Metrics PriceUSD USD end-of-day reference. Native post-2014 observations preserved.",
    )
    summary["seams"]["BTC"] = overlap
    with ThreadPoolExecutor(3) as workers:
        usd, gbp, jpy = workers.map(ecb, ("USD", "GBP", "JPY"))
    early, overlap = join(usd, base("EURUSD"), 1)
    add("EURUSD", early, "ECB reference USD per EUR")
    summary["seams"]["EURUSD"] = overlap
    for name, denom in (("GBPUSD", gbp), ("JPYUSD", jpy)):
        marks = {d: usd[d] / denom[d] for d in usd.keys() & denom.keys()}
        add(name, marks, "ECB cross in USD per held foreign unit")
    prices, evidence = equity_gold(usd)
    early, overlap = join(prices, base("GOLD_ETC"), 125)
    add(
        "GOLD_ETC",
        early,
        "Issuer data retained from November 2020, precede with EUR trading-day close in USD.",
    )
    summary["seams"]["GOLD_ETC"] = dict(overlap, **evidence)
    dump(MANIFEST, summary)
    print({s: (v["first"], v["last"]) for s, v in summary["instruments"].items()})


if __name__ == "__main__":
    main()
