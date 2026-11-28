"""Private, reproducible HistData paired-tick → hourly spot quotes (UTC). Run as a module."""
import argparse
import calendar
import csv
import gzip
import hashlib
import io
import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from quant_monitor.common import STATE
from quant_monitor.hist_ticks import MAX_CSV, archive_url, download
from quant_monitor.histdata import EST
from quant_monitor.lean_quotes import month_arg, months

PAIRS = ("EURUSD", "GBPUSD", "USDJPY")
PRICES = [side + "_" + field for side in ("bid", "ask") for field in ("open", "high", "low", "close")]
HEADER = ["time", *PRICES, "first_tick_utc", "last_tick_utc", "ticks", "minutes_present", "minutes_rejected"]
COUNTS = ["ticks", "inversions", "late_over_1s", "invalid_prices", "adjacent_same_time",
          "adjacent_identical_quotes", "excluded_minutes"]
HOUR = timedelta(hours=1)
NY = ZoneInfo("America/New_York")
REDUCER = Path(__file__).with_name("histdata_hours.cpp")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def compile_reducer(work):
    binary = work / ("reduce-" + sha(REDUCER))
    if not binary.exists():
        with TemporaryDirectory(dir=work) as tmp:
            produced = Path(tmp) / "reduce"
            subprocess.run(["g++", "-std=c++17", "-O3", str(REDUCER), "-o", str(produced)], check=True)
            produced.replace(binary)
    return binary


def archive_for(root, pair, month, allow_network):
    name = f"DAT_ASCII_{pair}_T_{month:%Y%m}"
    cache = root / "archives" / (name + ".zip")
    if cache.is_file():
        return cache
    old = sorted((STATE / "market-downloads").glob(name + "*.zip"))
    if old:
        return old[0]
    if not allow_network:
        raise FileNotFoundError(cache)
    for attempt in range(3):
        try:
            download(pair, month, cache)
            return cache
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(1 + attempt)


def iso(t):
    return t.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def reduce_month(root, pair, month, binary, network):
    stamp = f"{month:%Y%m}"
    source = archive_for(root, pair, month, network)
    archive_hash = sha(source)
    # Include converter version, not only input hash, in reusable shard key.
    version = sha(Path(__file__))[:12] + binary.name[-12:]
    prefix = f"{pair}-{stamp}-{archive_hash[:16]}-{version}"
    out = root / "shards" / (prefix + ".csv")
    meta = out.with_suffix(".json")
    if meta.exists():
        metadata = json.loads(meta.read_text())
        if sha(out) != metadata["shard_sha256"]:
            raise ValueError(f"corrupt shard: {out}")
        return out, metadata
    days = calendar.monthrange(month.year, month.month)[1]
    first = datetime.combine(month, datetime.min.time(), tzinfo=EST).astimezone(UTC)
    digest = hashlib.sha256()
    with TemporaryDirectory(dir=out.parent) as temporary:
        temp = Path(temporary)
        with ZipFile(source) as archive, (temp/"reduced").open("wb") as result:
            member = archive.getinfo(f"DAT_ASCII_{pair}_T_{stamp}.csv")
            if not 0 < member.file_size <= MAX_CSV:
                raise ValueError(f"invalid member size: {member}")
            with archive.open(member) as ticks, subprocess.Popen(
                [str(binary), stamp, str(days)], stdin=subprocess.PIPE, stdout=result,
                stderr=subprocess.PIPE,
            ) as process:
                with process.stdin:
                    while data := ticks.read(1 << 20):
                        digest.update(data)
                        process.stdin.write(data)
                errors = process.stderr.read().decode()
                if process.wait():
                    raise ValueError(f"{source}: {errors}")
        stats = dict(zip(COUNTS, map(int, errors.split()), strict=True))
        with (temp/"bars").open("w", newline="") as target, (temp/"reduced").open() as hours:
            writer = csv.writer(target, lineterminator="\n")
            for index, *fields in csv.reader(hours):
                at = first + int(index) * HOUR
                entry = at + timedelta(milliseconds=int(fields[8]))
                last = at + timedelta(milliseconds=int(fields[9]))
                writer.writerow((iso(at), *fields[:8], iso(entry), iso(last), *fields[10:]))
        metadata = dict(pair=pair, month=stamp, source=archive_url(pair, month), zip_sha256=archive_hash,
                        csv_sha256=digest.hexdigest(), csv_bytes=member.file_size,
                        shard_sha256=sha(temp/"bars"), **stats)
        (temp/"meta").write_text(json.dumps(metadata))
        (temp/"bars").replace(out)
        (temp/"meta").replace(meta)
        return out, metadata


def regular_hour(at):
    local = at.astimezone(NY)
    weekday = local.weekday()
    return (weekday < 4 or (weekday == 4 and local.hour < 17)
            or (weekday == 6 and local.hour >= 17))


def scan(out, members, pair, as_of):
    """Join file shards; gap counts are diagnostics, never reconstructed candles."""
    latest_month = as_of.astimezone(EST).strftime("%Y%m")
    profile = dict(hours=0, within_regular_session_missing=0, observed_outside_regular=0,
                   partial_last_hour_excluded=0, hours_with_rejected_minutes=0,
                   first_quote_after_1min=0, final_quote_before_minute_59=0,
                   hours_with_below_10_ticks=0, hours_with_zero_spread_at_open=0)
    range_summary = []
    first_seen = last_seen = None
    contributors = []
    with out.open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as gz, \
            io.TextIOWrapper(gz, encoding="ascii", newline="") as target:
        writer = csv.writer(target, lineterminator="\n")
        writer.writerow(HEADER)
        for shard, metadata in members:
            chunk = shard.read_text().splitlines()
            contributors.append(metadata)
            for i, row in enumerate(csv.reader(chunk)):
                at = datetime.fromisoformat(row[0])
                if at + HOUR > as_of:
                    continue
                # Latest published fragment can stop before an intramonth hour closes.
                if metadata["month"] == latest_month and i == len(chunk)-1:
                    last = datetime.fromisoformat(row[10])
                    if last < at + timedelta(minutes=59):
                        profile["partial_last_hour_excluded"] += 1
                        continue
                bo,bh,bl,bc,ao,ah,al,ac = map(float,row[1:9])
                if not (0<bl<=bo<=bh and bl<=bc<=bh and 0<al<=ao<=ah and al<=ac<=ah
                        and bo<=ao and bc<=ac and bl<=al and bh<=ah):
                    raise ValueError(f"invalid quote OHLC {pair} {at}")
                if last_seen:
                    if at <= last_seen:
                        raise ValueError(f"duplicate or reversed H1 {at}")
                    if at != last_seen + HOUR:
                        missing = int((at-last_seen) / HOUR)-1
                        expected = sum(regular_hour(last_seen + i*HOUR) for i in range(1,missing+1))
                        if expected:
                            range_summary.append([iso(last_seen),iso(at),missing,expected])
                        profile["within_regular_session_missing"] += expected
                first_seen = first_seen or at
                last_seen = at
                profile["hours"] += 1
                profile["observed_outside_regular"] += not regular_hour(at)
                profile["first_quote_after_1min"] += datetime.fromisoformat(row[9])-at >= timedelta(minutes=1)
                profile["final_quote_before_minute_59"] += datetime.fromisoformat(row[10])-at < timedelta(minutes=59)
                profile["hours_with_rejected_minutes"] += int(row[13])>0
                profile["hours_with_below_10_ticks"] += int(row[11])<10
                profile["hours_with_zero_spread_at_open"] += bo==ao
                writer.writerow(row)
    if not first_seen:
        raise ValueError(f"no quotes for {pair}")
    profile.update(first_start_utc=iso(first_seen), last_start_utc=iso(last_seen),
                   last_bar_end_utc=iso(last_seen+HOUR), csv_gz_sha256=sha(out),
                   gap_columns=["last_observed_start","next_observed_start","absent_clock_hours","regular_hours_missing"],
                   gaps_with_regular_missing=range_summary, sources=contributors)
    return profile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first", type=month_arg, required=True)
    parser.add_argument("--last", type=month_arg, required=True)
    parser.add_argument("--as-of", type=datetime.fromisoformat, required=True)
    parser.add_argument("--root", type=Path, default=STATE/"forex")
    parser.add_argument("--output", type=Path, help="New snapshot directory, default ROOT/data")
    parser.add_argument("--workers", type=int, default=5, choices=range(1,9))
    parser.add_argument("--download", action="store_true", help="Use the official public monthly download if absent.")
    args = parser.parse_args()
    if args.as_of.tzinfo is None or args.last > args.as_of.astimezone(EST).date().replace(day=1):
        parser.error("Specify a timezone-aware cutoff at or after the requested last month.")
    os.umask(0o077)
    root = args.root
    for name in ["archives","shards"]:
        (root/name).mkdir(mode=0o700,parents=True,exist_ok=True)
    output = args.output or root/"data"
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Pass a new --output to preserve snapshot {output}")
    output.parent.mkdir(parents=True,exist_ok=True)
    binary = compile_reducer(root/"shards")
    periods = list(months(args.first,args.last))
    tasks = [(pair,month) for month in periods for pair in PAIRS]
    def run(job):
        return reduce_month(root,*job,binary,args.download)
    grouped = {p:[] for p in PAIRS}
    with ThreadPoolExecutor(args.workers) as pool:
        for index,(job,member) in enumerate(zip(tasks,pool.map(run,tasks),strict=True),1):
            grouped[job[0]].append(member)
            if index%36==0: print(f"{index}/{len(tasks)} archives",flush=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        ready = Path(tmp)/"snapshot"
        ready.mkdir()
        metadata = dict(provider="HistData.com",instrument_type="OTC spot FX indicative paired quotes",
            source_guide="https://www.histdata.com/f-a-q/",license="Private backtest using published free downloads. No redistribution license asserted.",
            source_timezone="UTC-05:00 fixed (no DST)",as_of_utc=iso(args.as_of.astimezone(UTC)),
            first_requested_month=str(args.first),last_requested_month=str(args.last),
            market_hours_diagnostic="Sunday 17:00 to Friday 17:00 America/New_York; holidays counted as expected absences, not repaired.",
            methodology="H1 labelled by UTC start, full OHLC available at end. Sides taken from the same ticks. Equal timestamps retain file order. Exact duplicates do not alter OHLC. Source inversions <=1s sorted, greater inversions/crossed ticks invalidate their minute as in Quant Monitor hist_ticks; other valid minutes in that hour remain and invalid count is flagged. No price imputation or outlier clipping.",
            columns=HEADER,converter_sha256=sha(Path(__file__)),reducer_sha256=sha(REDUCER),pairs={})
        for pair in PAIRS:
            metadata["pairs"][pair]=scan(ready/(pair+".csv.gz"),grouped[pair],pair,args.as_of)
        (ready/"fx-manifest.json").write_text(json.dumps(metadata,indent=2)+"\n")
        if output.exists(): output.rmdir()  # only our empty destination is permissible
        ready.rename(output)
    print(output,flush=True)


if __name__ == "__main__":
    main()
