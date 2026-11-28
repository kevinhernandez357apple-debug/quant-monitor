"""Freeze ETFIQ's ex-dividend total-return series for VT with LEAN exchange close times."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import tempfile
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

URL = "https://etfiq.com/data/series/vt.json"
FACTSHEET = "https://fund-docs.vanguard.com/F3141.pdf"
CALENDAR = (Path.home() / ".local/opt/quant-monitor-lean/source/Data/"
            "market-hours/market-hours-database.json")
DATA = Path.home() / ".local/share/quant-monitor/forex/data"
NY = ZoneInfo("America/New_York")
INCEPTION = date(2008, 6, 24)
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
# Development-era ex-dates and cash per share: independent Marilux published table.
DISTRIBUTIONS_2016 = {"2016-03-15": .222, "2016-06-14": .466,
                      "2016-09-13": .311, "2016-12-20": .457}
DIVIDEND_SOURCE = "https://marilux.dev/en/data/VT/dividends"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def calendar_day(value: str) -> date:
    return datetime.strptime(value, "%m/%d/%Y").date()


def sessions(lean_entry: dict, start: date, end: date) -> dict[date, datetime]:
    """Return core-session closes, including exchange holidays, special closes and DST."""
    if lean_entry["exchangeTimeZone"] != NY.key:
        raise ValueError("unexpected exchange time zone")
    closed = {calendar_day(x) for x in lean_entry["holidays"]}
    early = {calendar_day(k): time.fromisoformat(v) for k, v in lean_entry["earlyCloses"].items()}
    result = {}
    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        schedule = [p for p in lean_entry[WEEKDAYS[day.weekday()]] if p["state"] == "market"]
        if schedule and day not in closed:
            until = early.get(day, max(time.fromisoformat(p["end"]) for p in schedule))
            result[day] = datetime.combine(day, until, NY).astimezone(timezone.utc)
    return result


def export_series(payload: dict, calendar: dict, as_of: date) -> tuple[bytes, dict]:
    if (payload["ticker"] != "VT" or payload["schemaVersion"] != 1
            or "tri" not in payload["cite"]["etfiq_fields"]
            or payload["source"]["tri"] != "ETFIQ"):
        raise ValueError("unexpected instrument, series schema, authorship or licence")
    dates = list(map(date.fromisoformat, payload["dates"]))
    tri = payload["tri"]
    closes = payload["close"]
    if not (len(dates) == len(tri) == len(closes) == payload["count"] and dates):
        raise ValueError("incomplete series")
    if (dates != sorted(set(dates)) or dates[0] < INCEPTION
            or dates[0].isoformat() != payload["first"] or dates[-1].isoformat() != payload["last"]
            or dates[-1] > date.fromisoformat(payload["asOf"]) or payload["gaps"]):
        raise ValueError("invalid source coverage, order or published gaps")
    # A future physical snapshot must never masquerade as an older as-of release.
    if date.fromisoformat(payload["asOf"]) > as_of:
        raise ValueError("use a source snapshot available at the specified as-of date")
    if any(not math.isfinite(x) or x <= 0 for x in tri):
        raise ValueError("nonpositive or nonfinite index level")
    if (payload["base"]["on"] != payload["first"]
            or not math.isclose(tri[0], 100) or not math.isclose(payload["base"]["tri"], 100)):
        raise ValueError("inconsistent index base")
    by_day = sessions(calendar, dates[0], dates[-1])
    missing = sorted(set(by_day) - set(dates))
    unexpected = sorted(set(dates) - set(by_day))
    if missing or unexpected:
        raise ValueError(f"NYSE calendar discrepancy; missing={missing}, unexpected={unexpected}")
    # Check four distinct ex-dates against public per-share dividends. Only these
    # fixed historical rows use split-adjusted vendor closes; they are not exported.
    errors_bps = {}
    for exdate, dividend in DISTRIBUTIONS_2016.items():
        event = date.fromisoformat(exdate)
        if not (dates[0] < event <= dates[-1]):
            continue
        i = dates.index(event)
        reconstructed = (closes[i] + dividend) / closes[i-1]
        difference = abs(tri[i] / tri[i-1] - reconstructed) * 10_000
        if not math.isfinite(difference) or difference > .15:
            raise ValueError(f"distribution check failed for {exdate}: {difference:.4f} bp")
        errors_bps[exdate] = round(difference, 6)
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(("date", "adjusted_close", "close_utc"))
    for day, level in zip(dates, tri, strict=True):
        writer.writerow((day, level, by_day[day].isoformat()))
    next_sessions = sessions(calendar, dates[-1]+timedelta(days=1), as_of)
    # as_of is an inclusive research DATE, not a claim that an intraday session is complete.
    checks = {
        "nyse_calendar_sessions": len(by_day), "missing_sessions_inside_coverage": 0,
        "early_closes": sum(dt.astimezone(NY).hour < 16 for dt in by_day.values()),
        "later_calendar_sessions_through_as_of": [d.isoformat() for d in next_sessions],
        "independently_checked_distribution_dates_abs_error_bps": errors_bps,
        "distribution_crosscheck_source": DIVIDEND_SOURCE,
        "provider_reported_checks": payload["checks"],
    }
    return output.getvalue().encode("ascii"), checks


def freeze(path: Path, content: bytes) -> None:
    """Install one immutable artifact; reject conflicts, permit identical reruns."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as fout:
        tmp = Path(fout.name)
        try:
            fout.write(content)
            fout.flush()
            os.fsync(fout.fileno())
            try:
                os.link(tmp, path)
            except FileExistsError:
                if path.read_bytes() != content:
                    raise ValueError(f"{path} already contains a different snapshot; use a new --data directory")
        finally:
            tmp.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--calendar", type=Path, default=CALENDAR)
    parser.add_argument("--source-file", type=Path, help="Reuse a frozen private source JSON")
    parser.add_argument("--as-of", type=date.fromisoformat, required=True)
    args = parser.parse_args()
    if args.source_file:
        raw = args.source_file.read_bytes()
    else:
        request = Request(URL, headers={"User-Agent": "QuantMonitor personal research"})
        with urlopen(request, timeout=25) as response:
            raw = response.read()
    cal = args.calendar.read_bytes()
    payload = json.loads(raw)
    out, checks = export_series(payload, json.loads(cal)["entries"]["Equity-usa-[*]"], args.as_of)
    metadata = {
        "campaign_as_of": args.as_of.isoformat(), "coverage_first": payload["first"],
        "coverage_last": payload["last"], "observations": payload["count"],
        "ticker": "VT", "exchange": "NYSE Arca", "currency": "USD",
        "fund_inception": INCEPTION.isoformat(), "fund_factsheet": FACTSHEET,
        "benchmark_index": "FTSE All-World through 2011-12-18; FTSE Global All Cap thereafter",
        "basis": "Adjusted_close is ETFIQ's 100-based USD total return INDEX. Fractional units in a PAC use ratios only. Not a share price, not an order fill. Dividends reinvested on ex-date, no investor-specific withholding; fund expenses embedded.",
        "source": URL, "source_attribution": payload["cite"], "source_as_of": payload["asOf"],
        "calendar_sha256": digest(cal), "calendar_entry": "Equity-usa-[*]",
        "source_sha256": digest(raw), "csv_sha256": digest(out), "validation": checks,
        "availability": "Retrospective close-to-close benchmark valuation at regular New York session close on actual exchange dates. Data release at end of day, not an intraday trading signal.",
        "limitations": "Source starts at first available exchange close, two days after fund inception. Actual second-market bid/ask, broker commissions, individual tax and reinvestment lag are outside this index; PAC execution friction is charged by the runner. Non-ETFIQ vendor closes stay in the private input snapshot.",
    }
    filename = args.data / "vt.csv"
    freeze(args.data / "vt-sources" / (digest(raw) + ".json"), raw)
    freeze(filename, out)
    freeze(args.data / "vt.manifest.json", (json.dumps(metadata, indent=2) + "\n").encode())
    print(f"{filename}: {payload['count']} NYSE sessions, {payload['first']} to {payload['last']}; sha256 {digest(out)}")


if __name__ == "__main__":
    main()
