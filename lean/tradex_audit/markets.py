"""Fetch dated public Exness ZIPs, validate instrument, day, chronology and paired prices."""

import calendar
import hashlib
import json
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError
from zipfile import ZipFile

ROOT = Path.home() / ".local/share/quant-monitor/tradex-02/markets"


def sha(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build():
    ROOT.mkdir(parents=True, mode=0o700, exist_ok=True)
    reader = ROOT / "reader"
    subprocess.run(
        [
            "c++",
            "-O2",
            "-std=c++17",
            str(Path(__file__).resolve().parents[1] / "annaly/quote_reader.cpp"),
            "-o",
            str(reader),
        ],
        check=True,
    )

    def one(key):
        symbol, m, d = key
        ym = f"2026-{m:02}"
        md = f"{m:02}"
        stem = f"Exness_{symbol}_2026_{md}"
        suffix = f"_{d:02}" if d else ""
        folder = f"/{d:02}" if d else ""
        base = stem + suffix
        url = (
            f"https://ticks.ex2archive.com/ticks/{symbol}/2026/{md}{folder}/{base}.zip"
        )
        z = ROOT / (base + ".zip")
        path = ROOT / (base + ".ticks")
        if not z.is_file():
            try:
                with (
                    urlopen(url, timeout=45) as source,
                    z.with_suffix(".part").open("wb") as out,
                ):
                    shutil.copyfileobj(source, out)
            except HTTPError as exc:
                if exc.code in (403, 404):
                    return dict(symbol=symbol, month=m, day=d, url=url, status=exc.code)
                raise
            z.with_suffix(".part").replace(z)
        if not path.is_file():
            stamp = int(datetime(2026, m, 1, tzinfo=timezone.utc).timestamp())
            cmd = [
                str(reader),
                ym,
                str(stamp),
                str(calendar.monthrange(2026, m)[1]),
            ] + ([str(d)] if d else [])
            tmp = path.with_suffix(".bin")
            with (
                ZipFile(z) as archive,
                archive.open(base + ".csv") as source,
                tmp.open("wb") as out,
                subprocess.Popen(
                    cmd,
                    env={**os.environ, "QM_QUOTE_SYMBOL": symbol},
                    stdin=subprocess.PIPE,
                    stdout=out,
                    stderr=subprocess.PIPE,
                ) as proc,
            ):
                try:
                    with proc.stdin as pipe:
                        shutil.copyfileobj(source, pipe)
                except BrokenPipeError:
                    pass
                error = proc.stderr.read().decode()[:140]
                if proc.wait() != 0:
                    tmp.unlink(missing_ok=True)
                    return dict(
                        symbol=symbol,
                        month=m,
                        day=d,
                        url=url,
                        status="invalid_price_file",
                        error=error,
                    )
            tmp.replace(path)
        return dict(
            symbol=symbol,
            month=m,
            day=d,
            url=url,
            ticks=path.stat().st_size // 24,
            sha256=sha(z),
            bin_sha256=sha(path),
            file=path.name,
        )

    keys = [
        (s, m, d)
        for s in ("EURUSD", "GBPUSD", "USDCAD", "BTCUSD")
        for m, days in ((10, [0]), (11, range(1, 29)))
        for d in days
    ]
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(one, keys))
    (ROOT / "sources.json").write_text(json.dumps(results, indent=2) + "\n")
    print(len(results), sum(x.get("ticks", 0) for x in results))


if __name__ == "__main__":
    build()
