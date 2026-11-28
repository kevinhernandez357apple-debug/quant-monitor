"""Download dei tick XAU in UTC e conversione locale in record little endian di 24 byte."""

import argparse
import calendar
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import urllib.request
import urllib.error
import zipfile

import numpy as np

MARKET = Path.home() / ".local/share/quant-monitor/annaly/market"
DT = np.dtype([("ms", "<i8"), ("bid", "<f8"), ("ask", "<f8")])
MONTHS = range(8, 12)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def build(directory=MARKET):
    directory.mkdir(parents=True, exist_ok=True)
    reader = Path(__file__).with_name("quote_reader.cpp")
    records = []
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        exe = Path(tmp) / "reader"
        subprocess.run(
            ["g++", "-std=c++17", "-O2", str(reader), "-o", str(exe)], check=True
        )

        def one(m):
            stem = f"Exness_XAUUSD_2026_{m:02}"
            url = f"https://ticks.ex2archive.com/ticks/XAUUSD/2026/{m:02}/{stem}.zip"
            z = directory / (stem + ".zip")
            if not z.exists():
                p = Path(tmp) / (stem + ".part")
                with (
                    urllib.request.urlopen(url, timeout=90) as inp,
                    p.open("wb") as out,
                ):
                    shutil.copyfileobj(inp, out)
                p.rename(z)
            stamp = int(datetime(2026, m, 1, tzinfo=timezone.utc).timestamp())
            files = [(z, stem, None)]
            daily_checks = []
            if m == 11:
                # The partial monthly archive repeats 25 November after 26 and omits 27.
                # Prefer directly dated files rather than guessing how to order overlapping rows.
                def fetch_day(day):
                    name = stem + f"_{day:02}"
                    addr = f"https://ticks.ex2archive.com/ticks/XAUUSD/2026/11/{day:02}/{name}.zip"
                    target = directory / (name + ".zip")
                    if not target.exists():
                        part = Path(tmp) / (name + ".zip")
                        try:
                            with (
                                urllib.request.urlopen(addr, timeout=90) as source,
                                part.open("wb") as out,
                            ):
                                shutil.copyfileobj(source, out)
                        except urllib.error.HTTPError as ex:
                            if ex.code in (403, 404):
                                return (
                                    None,
                                    {"day": day, "http": ex.code, "url": addr},
                                )
                            raise
                        part.replace(target)
                    return (
                        (target, name, day),
                        {"day": day, "url": addr, "sha256": sha(target)},
                    )

                with ThreadPoolExecutor(max_workers=6) as workers:
                    days = list(workers.map(fetch_day, range(1, 28)))
                files = [f for f, info in days if f]
                daily_checks = [info for f, info in days]
            raw = directory / f"2026-{m:02}.ticks"
            part = Path(tmp) / (stem + ".bin")
            with part.open("wb") as dest:
                for archive_path, basename, day in files:
                    with zipfile.ZipFile(archive_path) as archive:
                        if archive.namelist() != [basename + ".csv"]:
                            raise ValueError("Archivio inatteso")
                        with archive.open(basename + ".csv") as source:
                            args = [
                                str(exe),
                                f"2026-{m:02}",
                                str(stamp),
                                str(calendar.monthrange(2026, m)[1]),
                            ]
                            if day:
                                args.append(str(day))
                            with subprocess.Popen(
                                args, stdin=subprocess.PIPE, stdout=dest
                            ) as proc:
                                with proc.stdin as stream:
                                    shutil.copyfileobj(source, stream, 1048576)
                                if proc.wait() != 0:
                                    raise ValueError("Errore nel formato tick")
            part.replace(raw)
            a = np.memmap(raw, DT, "r")
            return dict(
                month=m,
                url=url,
                archive_sha256=sha(z),
                daily_replacement=daily_checks,
                normalized_sha256=sha(raw),
                count=len(a),
                first_utc=datetime.fromtimestamp(
                    int(a[0]["ms"]) / 1000, timezone.utc
                ).isoformat(),
                last_utc=datetime.fromtimestamp(
                    int(a[-1]["ms"]) / 1000, timezone.utc
                ).isoformat(),
            )

        with ThreadPoolExecutor(max_workers=3) as pool:
            records = list(pool.map(one, MONTHS))
    return {
        "source": "Exness XAUUSD indicative ticks, timestamp with Z, bid and ask",
        "format": "little-endian int64 UTC epoch milliseconds, float64 bid, float64 ask",
        "months": records,
    }


class Quotes:
    def __init__(self, directory=MARKET):
        self.arrays = {
            m: np.memmap(directory / f"2026-{m:02}.ticks", DT, "r") for m in MONTHS
        }

    def parts(self, start, end):
        for q in self.arrays.values():
            if end < int(q[0]["ms"]) or start > int(q[-1]["ms"]):
                continue
            a, b = q["ms"].searchsorted([start, end])
            if a < b:
                yield q[a:b]

    def interval(self, start, end):
        parts = list(self.parts(start, end))
        return (
            (parts[0] if len(parts) == 1 else np.concatenate(parts))
            if parts
            else np.empty(0, DT)
        )

    def before(self, t):
        for q in reversed(self.arrays.values()):
            if int(q[0]["ms"]) <= t:
                return q[int(q["ms"].searchsorted(t, side="right")) - 1]
        return None


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("manifest", type=Path)
    opt = p.parse_args()
    opt.manifest.write_text(json.dumps(build(), indent=2) + "\n")
