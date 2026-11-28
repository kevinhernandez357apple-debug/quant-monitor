"""Convert private HistData XAUUSD ticks to LEAN minute bid/ask quotes, UTC."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, date, datetime
import hashlib
from itertools import chain, groupby
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from .common import STATE
from .hist_ticks import archive_url, download, read_archive
from .lean_hourly import build_hourly


def months(first, last):
    if last < first:
        raise ValueError("Il mese finale precede il mese iniziale.")
    while first <= last:
        yield first
        first = date(first.year + first.month // 12, first.month % 12 + 1, 1)


def convert_month(job):
    month, archive, scratch, as_of = job
    rows, csv_hash, ticks, excluded = read_archive(archive, "XAUUSD", month, as_of=as_of)
    output = scratch / month.isoformat()
    with output.open("w", encoding="ascii") as f:
        for _, stamp, bo, bh, bl, bc, ao, ah, al, ac in rows:
            ms = (stamp.hour * 60 + stamp.minute) * 60000
            f.write(f"{stamp:%Y%m%d} {ms},{bo},{bh},{bl},{bc},0,{ao},{ah},{al},{ac},0\n")
    with archive.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    return dict(month=month.isoformat(), source=archive_url("XAUUSD", month),
                zip_sha256=sha, csv_sha256=csv_hash, ticks=ticks, excluded=excluded,
                minutes=len(rows), first_utc=rows[0][1].isoformat(), last_utc=rows[-1][1].isoformat())


def lines(path):
    with path.open("rb") as f:
        yield from f


def convert(args):
    os.umask(0o077)
    target = args.data / "cfd/oanda/minute/xauusd"
    target.parent.mkdir(parents=True, exist_ok=True)
    wanted = list(months(args.start_month, args.end_month))
    as_of = args.as_of or datetime.now(UTC)
    if as_of.utcoffset() is None:
        raise ValueError("--as-of richiede un fuso orario, ad esempio +00:00")
    if target.exists():
        raise ValueError(f"Dataset già presente in {target}. Usarlo o scegliere una nuova directory --data.")
    cache = STATE / "market-downloads"
    cache.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        scratch = Path(tmp)
        ready = scratch / "ready"
        ready.mkdir()
        jobs = []
        for month in wanted:
            filename = f"DAT_ASCII_XAUUSD_T_{month:%Y%m}.zip"
            options = [d / n for d in [*args.archive_dir, cache] for n in (filename, f"hist_{month:%Y_%m}.zip")]
            archive = next((p for p in options if p.is_file()), None)
            if archive is None:
                if not args.download:
                    raise FileNotFoundError(f"{filename} mancante. Usare --archive-dir oppure --download.")
                archive = cache / filename
                download("XAUUSD", month, archive)
            jobs.append((month, archive, scratch, as_of))
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            metadata = []
            for info in pool.map(convert_month, jobs):
                metadata.append(info)
                print(info["month"], info["minutes"], "M1", flush=True)
        all_lines = chain.from_iterable(lines(scratch / m.isoformat()) for m in wanted)
        # A UTC day may straddle two source months in HistData's fixed UTC-5 clock.
        for day, group in groupby(all_lines, key=lambda row: row[:8].decode("ascii")):
            with ZipFile(ready / f"{day}_quote.zip", "x", ZIP_DEFLATED) as z:
                with z.open(f"{day}_xauusd_minute_quote.csv", "w") as member:
                    for row in group:
                        member.write(row[9:])
        manifest = dict(provider="HistData", instrument="XAUUSD", lean_market_mapping="oanda",
                        data_timezone="UTC", resolution="minute", archive_month_timezone="UTC-05:00",
                        as_of_utc=as_of.astimezone(UTC).isoformat(),
                        size="unknown, encoded as 0", sources=metadata)
        (ready / "quant-monitor-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        ready.rename(target)
    hourly, bars, _ = build_hourly(args.data)
    print(f"Dataset pronto: {target}; benchmark {hourly} ({bars} H1)")


def month_arg(value):
    return date.fromisoformat(value + "-01")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start-month", type=month_arg, required=True, metavar="YYYY-MM")
    p.add_argument("--end-month", type=month_arg, required=True, metavar="YYYY-MM")
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--archive-dir", type=Path, action="append", default=[])
    p.add_argument("--as-of", type=datetime.fromisoformat, help="Cutoff ISO con fuso orario per ripetere la stessa importazione")
    p.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    p.add_argument("--download", action="store_true", help="Fetch missing archives from HistData.")
    convert(p.parse_args())
