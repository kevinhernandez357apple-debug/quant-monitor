"""Importa quotazioni XAG/USD per il solo segnale intermarket, dallo storico ufficiale HistData."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date, datetime, timedelta
import fcntl
import gzip
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from lean.forex.fxdata import HEADER, REDUCER, compile_reducer, reduce_month, scan, sha
from lean.gold.data import CUTOFF, LAST, expected
from quant_monitor.common import STATE
from quant_monitor.lean_quotes import months

PAIR = "XAGUSD"
FIRST = date(2009, 5, 1)
SOURCE = "https://www.histdata.com/download-free-forex-historical-data/?/ascii/tick-data-quotes/xagusd"


def coverage(csv_path):
    observed, expected_hours, days = {}, {}, {}
    first = last = None
    with gzip.open(csv_path, "rt") as f:
        for row in csv.DictReader(f):
            t = datetime.fromisoformat(row["time"])
            a = datetime.fromisoformat(row["first_tick_utc"])
            b = datetime.fromisoformat(row["last_tick_utc"])
            if not t <= a <= b < t + timedelta(hours=1):
                raise ValueError(f"Tick fuori intervallo a {t}")
            key = t.strftime("%Y-%m")
            first = first or t
            last = t
            days.setdefault(key, set()).add(t.day)
            observed[key] = observed.get(key, 0) + int(expected(t))
    t = first
    while t <= last:
        key = t.strftime("%Y-%m")
        expected_hours[key] = expected_hours.get(key, 0) + int(expected(t))
        t += timedelta(hours=1)
    return {k: {"utc_days":len(days.get(k,())), "nominal_hours":total,
                "observed_nominal_hours":observed.get(k, 0),
                "coverage":observed.get(k, 0)/total if total else None}
            for k,total in expected_hours.items()}


def build(root, network):
    dest = root/"external/xagusd"
    if dest.exists():
        raise FileExistsError(dest)
    for path in (dest.parent, root/"archives", root/"shards"):
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    binary = compile_reducer(root/"shards")
    periods = list(months(FIRST, LAST))
    def one(month):
        return reduce_month(root, PAIR, month, binary, network)
    with ThreadPoolExecutor(2) as pool:
        inputs = []
        for i, part in enumerate(pool.map(one, periods), 1):
            inputs.append(part)
            if i % 12 == 0:
                print(f"{i}/{len(periods)} archivi verificati", flush=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        out = Path(tmp)/"snapshot"
        out.mkdir()
        path = out/"XAGUSD.csv.gz"
        stats = scan(path, inputs, PAIR, CUTOFF)
        extra = coverage(path)
        requested = {p.strftime("%Y-%m") for p in periods}
        if set(extra) != requested or not all(r["utc_days"] for r in extra.values()):
            raise ValueError("Mesi privi di quotazioni nell'archivio XAG")
        info = dict(version="XAG-H1-1", symbol=PAIR, role="Indicatore ausiliario per XAUUSD; nessuna posizione in XAG.",
                    source_url=SOURCE, source_guide="https://www.histdata.com/f-a-q/",
                    license="Uso personale locale dei download gratuiti pubblici. Nessun diritto di ridistribuzione presunto.",
                    unit="USD per oncia troy", columns=HEADER, source_clock="UTC-5 fisso",
                    use="Disponibilità dell'OHLC a time+3600 UTC. Usare l'ultima seduta comune XAU/XAG conclusa e mantenere un ulteriore ritardo di una seduta sul rapporto, senza interpolare dati assenti.",
                    quality="Le percentuali mensili usano le ore nominali metalli 18:05–16:59 di New York. I contatori legacy scan che contengono regular_session usano invece la sessione nominale FX delle 17.",
                    as_of_utc=CUTOFF.isoformat(), csv_sha256=sha(path), reducer_sha256=sha(REDUCER),
                    converter_sha256=sha(Path(__file__)), monthly=extra,
                    total_source_ticks=sum(p[1]["ticks"] for p in inputs), **stats)
        (out/"manifest.json").write_text(json.dumps(info, indent=2)+"\n")
        out.rename(dest)
        print(f"{dest}: {stats['hours']} H1 {stats['first_start_utc']} - {stats['last_bar_end_utc']}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=STATE/"gold")
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    args.root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (args.root/".silver.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        build(args.root, args.download)
