"""Adatta il campione di sviluppo HistData per il collaudo LEAN del conto FX-01."""
import argparse
import csv
from datetime import datetime, timedelta
import gzip
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


PAIRS = ("EURUSD", "GBPUSD", "USDJPY")
FIRST = "2010-01-03"
LAST = "2010-01-29"


def write_zip(path, name, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "x", compression=ZIP_DEFLATED) as archive:
        archive.writestr(name, "\n".join(lines) + "\n")


def convert(source, destination):
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("Serve una nuova directory per gli input del collaudo.")
    manifest = {}
    for pair in PAIRS:
        name = pair.lower()
        hourly = []
        ticks = {}
        first_time = None
        last_time = None
        source_file = source / (pair + ".csv.gz")
        with gzip.open(source_file, "rt") as stream:
            for row in csv.DictReader(stream):
                day = row["time"][:10]
                if day > LAST:
                    break
                if day < FIRST:
                    continue
                t = datetime.fromisoformat(row["time"])
                first = datetime.fromisoformat(row["first_tick_utc"])
                if not t <= first < t + timedelta(hours=1):
                    raise ValueError(f"Tick di apertura incoerente in {source_file} {t}")
                b = [row["bid_" + k] for k in ("open", "high", "low", "close")]
                a = [row["ask_" + k] for k in ("open", "high", "low", "close")]
                hourly.append(",".join([t.strftime("%Y%m%d %H:%M"), *b, "0", *a, "0"]))
                millis = (first.hour * 3600 + first.minute * 60 + first.second) * 1000 + first.microsecond // 1000
                ticks.setdefault(first.strftime("%Y%m%d"), []).append(f"{millis},{b[0]},{a[0]}")
                first_time = first_time or row["time"]
                last_time = row["time"]
        if not hourly:
            raise ValueError(f"Mancano i dati reali per {pair}")
        market = destination / "forex/oanda"
        write_zip(market / "hour" / (name + ".zip"), name + ".csv", hourly)
        for d, lines in sorted(ticks.items()):
            write_zip(market / "tick" / name / (d + "_quote.zip"), f"{d}_{name}_tick_quote.csv", lines)
        manifest[pair] = dict(start=first_time, last=last_time, hour_bars=len(hourly),
                              first_ticks=sum(map(len,ticks.values())),
                              hour_csv_sha256=hashlib.sha256(("\n".join(hourly)+"\n").encode()).hexdigest(),
                              opening_ticks_sha256=hashlib.sha256("\n".join(f"{d}:{line}" for d, rows in sorted(ticks.items()) for line in rows).encode()).hexdigest())
    (destination/"selection.json").write_text(json.dumps(manifest, indent=2)+"\n")
    return manifest


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("destination", type=Path)
    args = cli.parse_args()
    convert(args.source,args.destination)
