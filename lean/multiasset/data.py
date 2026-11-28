"""Daily multiasset research marks in USD, frozen sources and append-only updates."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import fcntl
import hashlib
from html.parser import HTMLParser
import io
import json
import os
from pathlib import Path
import tempfile
from urllib.request import Request, urlopen

ROOT = Path.home() / ".local/share/quant-monitor/multiasset"
ETF = {"GLOBAL": "VT", "SP500": "SPY", "NASDAQ100": "QQQ"}
COINS = ("BTC", "ETH")
ECB = "https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?startPeriod=2008-01-01&format=csvdata"
XETRA = "https://charts3.equitystory.com/chart/dbcommodities_new/English/history/"
XETRA_PAGE = "https://www.xetra-gold.com/en/gold-price/history/"
USER_AGENT = "QuantMonitor/1.0 (personal noncommercial research)"
HEADER = ("date", "open", "high", "low", "close")
UTC = timezone.utc


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(doc):
    return (json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()


def add(series, day, amount):
    d = date.fromisoformat(day)
    value = Decimal(str(amount))
    if not value.is_finite() or value <= 0 or d in series:
        raise ValueError(f"Invalid or duplicate mark on {d}")
    series[d] = value


def equity(raw, ticker):
    record = json.loads(raw)
    if (record["schemaVersion"] != 1 or record["ticker"] != ticker or
            "tri" not in record["cite"]["etfiq_fields"] or record["source"]["tri"] != "ETFIQ"):
        raise ValueError(f"Unexpected ETFIQ instrument or field rights for {ticker}")
    result = {}
    for day, value in zip(record["dates"], record["tri"], strict=True):
        add(result, day, value)
    if (len(result) != record["count"] or min(result).isoformat() != record["first"] or
            max(result).isoformat() != record["last"]):
        raise ValueError(f"Inconsistent ETFIQ coverage for {ticker}")
    return result


def crypto(raw, symbol):
    record = json.loads(raw)
    if record.get("next_page_url"):
        raise ValueError(f"Incomplete page for {symbol}")
    result = {}
    for row in record["data"]:
        stamp = row["time"]
        if row["asset"] != symbol.lower() or stamp[10:] != "T00:00:00.000000000Z":
            raise ValueError(f"Unexpected daily observation for {symbol}")
        add(result, stamp[:10], row["PriceUSD"])
    if len(result) != (max(result) - min(result)).days + 1:
        raise ValueError(f"Missing calendar dates in spot series {symbol}")
    return result


def ecb(raw):
    result = {}
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        if row["KEY"] != "EXR.D.USD.EUR.SP00.A":
            raise ValueError("Unexpected ECB conversion")
        if row["OBS_STATUS"] == "H" and not row["OBS_VALUE"]:
            continue
        if row["OBS_STATUS"] != "A":
            raise ValueError(f"Review ECB status {row['OBS_STATUS']}")
        add(result, row["TIME_PERIOD"], row["OBS_VALUE"])
    return result


class ClosingTable(HTMLParser):
    """Read only the issuer's published table of dated market closes and trade sizes."""
    def __init__(self):
        super().__init__()
        self.active = False
        self.rows = []
        self.row = []
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.active = "tickdatatable" in dict(attrs).get("class", "").split()
        elif self.active and tag == "tr":
            self.row = []
        elif self.active and tag in ("th", "td"):
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if self.active and tag in ("th", "td") and self.cell is not None:
            self.row.append("".join(self.cell).strip())
            self.cell = None
        elif self.active and tag == "tr":
            self.rows.append(self.row)
        elif tag == "table":
            self.active = False


def xetra(raw, rates):
    tab = ClosingTable()
    tab.feed(raw.decode("utf-8"))
    if not tab.rows or tab.rows[0][:3] != ["Date", "Last price of the day", "Daily traded units"]:
        raise ValueError("Issuer price table changed")
    result = {}
    excluded = Counter()
    for stamp, price, units, turnover in tab.rows[1:]:
        day = datetime.strptime(stamp, "%d.%m.%Y").date()
        if int(units.replace(",", "")) <= 0 or Decimal(turnover.replace(",", "")) <= 0:
            excluded["without_trades"] += 1
        elif day not in rates:
            excluded["without_same_date_ecb"] += 1
        else:
            add(result, day.isoformat(), Decimal(price.replace(",", "")) * rates[day])
    return result, dict(excluded)


def source_urls(asof):
    urls = {a: f"https://etfiq.com/data/series/{t.lower()}.json" for a, t in ETF.items()}
    for symbol in COINS:
        urls[symbol] = (f"https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets={symbol.lower()}"
                        f"&metrics=PriceUSD&start_time=2015-01-01&end_time={asof.isoformat()}&page_size=10000")
    return {**urls, "EURUSD": ECB, "GOLD_ETC": XETRA}


def fetch(url):
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    with urlopen(req, timeout=40) as response:
        return response.read()


def raw_cache(folder, data):
    """Content addressing also retains yesterday's source when providers revise history."""
    digest = sha(data)
    path = folder / digest
    if not path.exists():
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
            f.write(data)
        os.replace(f.name, path)
    return digest


def csvbytes(series):
    body = io.StringIO(newline="")
    writer = csv.writer(body, lineterminator="\n")
    writer.writerow(HEADER)
    for day, value in sorted(series.items()):
        writer.writerow((day.isoformat(), "", "", "", format(value, "f")))
    return body.getvalue().encode()


def read_series(path):
    out = {}
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            add(out, row["date"], row["close"])
    return out


def append_marks(prior, new):
    if not prior:
        return new, {"rows_retained_from_previous": 0, "overlap_revisions_kept_frozen": 0}
    last = max(prior)
    if last not in new or abs(new[last] / prior[last] - 1) > Decimal("0.001"):
        raise ValueError("Series bridge absent or last common mark revised by more than 10 bp")
    changes = sum(new[d] != prior[d] for d in prior.keys() & new.keys())
    return {**prior, **{d: value for d, value in new.items() if d > last}}, {
        "rows_retained_from_previous": len(prior), "overlap_revisions_kept_frozen": changes}


def decode_markets(payloads):
    rates = ecb(payloads["EURUSD"])
    gold, excluded = xetra(payloads["GOLD_ETC"], rates)
    market = {a: equity(payloads[a], t) for a, t in ETF.items()}
    market.update({a: crypto(payloads[a], a) for a in COINS})
    market.update({"EURUSD": rates, "GOLD_ETC": gold})
    return market, excluded


def verify(root, version=None):
    """Rebuild this version offline from its frozen inputs and verify its predecessor."""
    snapshots = root / "data-versions"
    current = (root / "daily").resolve(strict=True) if version is None else snapshots / version
    visited = set()
    while True:
        doc = json.loads((current / "manifest.json").read_bytes())
        info = doc["instruments"]
        digests = {a: i["sha256"] for a, i in info.items()}
        if (set(info) != set(source_urls(date.fromisoformat(doc["as_of"]))) or
                sha(encoded(digests)) != current.name or current.name != doc["version"] or
                current.name in visited):
            raise ValueError("Invalid snapshot identifier, lineage or instrument set")
        visited.add(current.name)
        payloads = {}
        for asset, item in info.items():
            raw = (root / "source-blobs" / item["raw_sha256"]).read_bytes()
            if sha(raw) != item["raw_sha256"]:
                raise ValueError(f"Source checksum mismatch for {asset}")
            payloads[asset] = raw
        market, ignored = decode_markets(payloads)
        if ignored != doc["xetra_exclusions"]:
            raise ValueError("ETC exclusion counts differ")
        prev = snapshots / doc["previous"] if doc["previous"] else None
        for asset, marks in market.items():
            earlier = read_series(prev / f"{asset}.csv") if prev else {}
            fresh = {d: v for d, v in marks.items() if d.isoformat() <= doc["as_of"]}
            series, revisions = append_marks(earlier, fresh)
            result = csvbytes(series)
            item = info[asset]
            if (sha(result) != item["sha256"] or (current / f"{asset}.csv").read_bytes() != result or
                    len(series) != item["rows"] or min(series).isoformat() != item["first"] or
                    max(series).isoformat() != item["last"] or
                    any(item[key] != val for key, val in revisions.items())):
                raise ValueError(f"Snapshot replay differs for {asset}")
        if prev is None:
            return len(visited)
        current = prev


def refresh(root, asof):
    if asof >= datetime.now(UTC).date():
        raise ValueError("Use completed UTC dates only")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    archives = root / "source-blobs"
    snapshots = root / "data-versions"
    for folder in (archives, snapshots):
        folder.mkdir(exist_ok=True, mode=0o700)
    with (root / "data-refresh.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        urls = source_urls(asof)
        with ThreadPoolExecutor(max_workers=3) as pool:
            payloads = dict(zip(urls, pool.map(fetch, urls.values()), strict=True))
        source_hashes = {a: raw_cache(archives, b) for a, b in payloads.items()}
        market, ignored = decode_markets(payloads)
        live = root / "daily"
        previous = live.resolve(strict=True) if live.exists() else None
        if previous and date.fromisoformat(json.loads((previous / "manifest.json").read_bytes())["as_of"]) > asof:
            raise ValueError("A dated rebuild requires a separate root")
        info = {}
        files = {}
        for asset, values in market.items():
            fresh = {d: v for d, v in values.items() if d <= asof}
            if len(fresh) < 252 or (asof - max(fresh)).days > (3 if asset in COINS else 7):
                raise ValueError(f"Insufficient / stale {asset} source")
            prior = read_series(previous / f"{asset}.csv") if previous else {}
            series, revisions = append_marks(prior, fresh)
            files[asset] = csvbytes(series)
            info[asset] = dict(sha256=sha(files[asset]), rows=len(series), first=min(series).isoformat(),
                               last=max(series).isoformat(), source_first=min(fresh).isoformat(),
                               source_last=max(fresh).isoformat(), source_url=urls[asset],
                               raw_sha256=source_hashes[asset], **revisions)
        set_id = sha(encoded({a: i["sha256"] for a, i in info.items()}))
        dest = snapshots / set_id
        if not dest.exists():
            with tempfile.TemporaryDirectory(dir=snapshots) as temp:
                stage = Path(temp) / "daily"
                stage.mkdir(mode=0o700)
                for asset, data in files.items():
                    (stage / f"{asset}.csv").write_bytes(data)
                manifest = dict(as_of=asof.isoformat(), built_utc=datetime.now(UTC).isoformat(),
                                version=set_id, previous=previous.name if previous else None,
                                xetra_exclusions=ignored, instruments=info)
                (stage / "manifest.json").write_bytes(encoded(manifest))
                stage.rename(dest)
        # A single symlink rename publishes all seven instruments together.
        with tempfile.TemporaryDirectory(dir=root) as temp:
            link = Path(temp) / "daily"
            link.symlink_to(dest.relative_to(root))
            os.replace(link, live)
        return json.loads((dest / "manifest.json").read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["refresh", "verify"])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--version", help="dataset SHA-256 to replay offline (default: daily)")
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(UTC).date() - timedelta(days=1))
    args = parser.parse_args()
    if args.action == "verify":
        print(json.dumps({"verified_versions": verify(args.root, args.version)}))
        return
    if args.version:
        parser.error("--version belongs to verify")
    data = refresh(args.root, args.as_of)
    print(json.dumps({"version": data["version"], "last": {k: v["last"] for k,v in data["instruments"].items()}}))


if __name__ == "__main__":
    main()
