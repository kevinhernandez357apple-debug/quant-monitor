"""Run independent data quality checks. No strategy or future-period returns."""
import argparse
import csv
from datetime import date, datetime, timedelta
import gzip
import json
from pathlib import Path
import re
from statistics import median
import subprocess
from zoneinfo import ZoneInfo

from lean.forex.benchmark import CALENDAR, sessions
from lean.gold.clock_transitions import corrected_hour
from . import data

ARCHIVE = "f1a36afb962731c387bb03982758ab0103063da5"
BULLETINS = {
    "2025-04-02": "2025-04-01", "2025-07-01": "2025-06-30",
    "2025-09-02": "2025-09-01", "2025-01-27": "2025-01-24",
}
FIRST, LAST = date(2019, 1, 1), date(2025, 12, 31)
BERLIN = ZoneInfo("Europe/Berlin")


def dispersion(values):
    ordered = sorted(values)
    if not ordered:
        raise ValueError("No paired observations")
    return {"observations": len(ordered), "median_abs_bp": round(median(ordered), 5),
            "p95_abs_bp_nearest_rank": round(ordered[(95 * len(ordered) + 99) // 100 - 1], 5)}


def difference(a, b):
    return abs(float(a) / float(b) - 1) * 10000


def local_quotes(path, marks, local_close_hour, divisor, clock="fixed"):
    """Return dated errors. The H1 files use raw time plus five hours all year."""
    values = {}
    with gzip.open(path, "rt", newline="") as stream:
        for row in csv.DictReader(stream):
            opened = datetime.fromisoformat(row["time"])
            closed = opened + timedelta(hours=1)
            nominal = closed.astimezone(BERLIN)
            d = nominal.date()
            if not (FIRST <= d <= LAST and d in marks and
                    nominal.hour in (local_close_hour, local_close_hour + 1)):
                continue
            # Fractional seconds and distance from the boundary survive re-labelling.
            lag = (closed - datetime.fromisoformat(row["last_tick_utc"])).total_seconds()
            actual_end = datetime.fromtimestamp(
                corrected_hour(opened.timestamp(), clock) + 3600, BERLIN)
            if actual_end.date() == d and actual_end.hour == local_close_hour and 0 <= lag <= 60:
                if d in values:
                    raise ValueError(f"Duplicate reference hour for {d}")
                mid = (float(row["bid_close"]) + float(row["ask_close"])) / (2 * divisor)
                values[d] = difference(marks[d], mid)
    return values


def auxiliary(raw_root, name, url, download):
    path = raw_root / name
    if not path.exists() and download:
        # Retrieval is optional for a public clone; existing archives stay immutable.
        payload = data.fetch(url)
        with path.open("xb") as file:
            file.write(payload)
    return path


def audit(root, snapshot, download=False):
    current = root / "data-versions" / snapshot
    manifest = json.loads((current / "manifest.json").read_bytes())
    marks = {a: data.read_series(current / f"{a}.csv") for a in manifest["instruments"]}
    blobs = root / "source-blobs"
    raw_root = root / "raw"
    raw_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    output = {"dataset": snapshot, "cross_check_window": [str(FIRST), str(LAST)]}
    calendar = json.loads(CALENDAR.read_bytes())["entries"]["Equity-usa-[*]"]
    expected = set(sessions(calendar, date(2017, 1, 1), LAST))
    etfs = {}
    for asset in data.ETF:
        observed = {d for d in marks[asset] if date(2017, 1, 1) <= d <= LAST}
        payload = json.loads((blobs / manifest["instruments"][asset]["raw_sha256"]).read_bytes())
        etfs[asset] = {"sessions_expected": len(expected), "missing": len(expected - observed),
                       "unscheduled": len(observed - expected), "source_checks": payload["checks"]}
    output["etf_trading_sessions_2017_2025"] = etfs
    coins = {}
    for coin in data.COINS:
        url = f"https://raw.githubusercontent.com/coinmetrics/data/{ARCHIVE}/csv/{coin.lower()}.csv"
        p = auxiliary(raw_root, f"{coin.lower()}-{ARCHIVE}.csv", url, download)
        errors = []
        with p.open(newline="") as f:
            for row in csv.DictReader(f):
                day = date.fromisoformat(row["time"])
                if FIRST <= day <= LAST and day in marks[coin] and row["PriceUSD"]:
                    errors.append(difference(marks[coin][day], row["PriceUSD"]))
        coins[coin] = {"archive_sha256": data.sha(p.read_bytes()), "source": url,
                       "over_one_bp": sum(v > 1 for v in errors), **dispersion(errors)}
    output["coinmetrics_same_provider_archive"] = coins
    fx_path = root.parent / "forex/fx-h1/EURUSD.csv.gz"
    gold_path = root.parent / "gold/data/XAUUSD.csv.gz"
    fx_clock = json.loads(fx_path.with_name("fx-manifest.json").read_bytes())["source_timezone"]
    gold_clock = json.loads(gold_path.with_name("manifest.json").read_bytes())["source_clock"]
    if fx_clock != "UTC-05:00 fixed (no DST)" or gold_clock != "UTC-05:00, fixed":
        raise ValueError("Unexpected input clock; inspect historical marks before comparison")
    fx = local_quotes(fx_path, marks["EURUSD"], 14, 1)
    output["eurusd_ecb_vs_histdata_1400_berlin"] = {
        "comparator_sha256": data.sha(fx_path.read_bytes()), "clock_as_ingested": fx_clock,
        "instrument_clock_independently_verified": False, **dispersion(fx.values())}
    gold = local_quotes(gold_path, marks["GOLD_ETC"], 17, 31.1034768)
    output["etc_usd_vs_histdata_gold_1700_berlin"] = {
        "comparator_sha256": data.sha(gold_path.read_bytes()), "clock_as_ingested": gold_clock,
        **dispersion(gold.values())}
    corrected = local_quotes(gold_path, marks["GOLD_ETC"], 17, 31.1034768, clock="EU")
    common = gold.keys() & corrected.keys()
    exact_years = {d for d in common if d.year in (2023, 2024)}
    output["etc_usd_vs_histdata_clock_sensitivity_1700_berlin"] = {
        "model": "raw+5h in European winter; raw+4h in European summer",
        "first_common": str(min(common)), "last_common": str(max(common)),
        "dates_with_only_fixed": len(gold.keys() - common),
        "dates_with_only_european": len(corrected.keys() - common),
        "fixed_common": dispersion([gold[d] for d in common]),
        "european_common": dispersion([corrected[d] for d in common]),
        "directly_checked_transition_years_2023_2024": {
            "fixed_common": dispersion([gold[d] for d in exact_years]),
            "european_common": dispersion([corrected[d] for d in exact_years])}}
    prices = {d: val / marks["EURUSD"][d] for d, val in marks["GOLD_ETC"].items()}
    bulletins = []
    for day, previous in sorted(BULLETINS.items()):
        url = ("https://www.boerse-hamburg.de/dokument-download/hamburg/kursblatt/"
               f"Kursblatt-Hamburg-{day.replace('-', '.')}.pdf")
        p = auxiliary(raw_root, day + ".pdf", url, download)
        pdf = subprocess.check_output(["pdftotext", "-layout", p, "-"]).decode()
        page = next(page for page in pdf.split("\f") if "DE000A0S9GB0" in page and "Put/Call" in page)
        stamp = date.fromisoformat(previous).strftime("%d.%m.%Y")
        line = next(s for s in page.splitlines() if "DE000A0S9GB0" in s and "Put/Call" in s)
        price = re.search(r"Put/Call\s+(\d+,\d+)\s+([GB])?\s+\d", line)
        if not price or not re.search(rf"Stückzahl\s+{re.escape(stamp)}\s+", page):
            raise ValueError("Unrecognized Hamburg bulletin or date " + day)
        item = {"bulletin": day, "date_of_previous_price": previous, "url": url,
                "sha256": data.sha(p.read_bytes()), "quote_flag": price[2]}
        if not price[2]:
            item["absolute_difference_bp"] = round(difference(prices[date.fromisoformat(previous)],
                                                             price[1].replace(",", ".")), 5)
        bulletins.append(item)
    output["etc_same_isin_hamburg_last_price"] = bulletins
    return output


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--root", type=Path, default=data.ROOT)
    arg.add_argument("--version")
    arg.add_argument("--download-auxiliary", action="store_true")
    args = arg.parse_args()
    version = args.version or (args.root / "daily").resolve().name
    print(data.encoded(audit(args.root, version, args.download_auxiliary)).decode(), end="")


if __name__ == "__main__":
    main()
