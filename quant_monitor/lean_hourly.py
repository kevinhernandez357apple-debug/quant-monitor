"""Build LEAN's XAUUSD hourly benchmark from the private UTC minute quote archives."""
import argparse
import os
from datetime import datetime
from decimal import Decimal
from itertools import groupby
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


PROVENANCE = b"Quant Monitor: UTC XAUUSD hourly quotes aggregated from local LEAN minute archives"


def minute_rows(day, path):
    """Yield (UTC hour, bid/ask OHLC and last quote sizes) without filling gaps."""
    last_ms = -1
    with ZipFile(path) as z, z.open(f"{day}_xauusd_minute_quote.csv") as csv:
        for line_num, line in enumerate(csv, 1):
            fields = line.decode("ascii").strip().split(",")
            if len(fields) != 11:
                raise ValueError(f"{path}:{line_num}: attese 11 colonne")
            stamp = int(fields[0])
            if not last_ms < stamp < 86400000 or stamp % 60000:
                raise ValueError(f"{path}:{line_num}: minuto UTC non valido o non crescente")
            last_ms = stamp
            yield stamp // 3600000, tuple(Decimal(value) for value in fields[1:])


def build_hourly(data):
    minute_dir = data / "cfd/oanda/minute/xauusd"
    daily = sorted(minute_dir.glob("[0-9]" * 8 + "_quote.zip"))
    if not daily:
        raise ValueError(f"Nessuna quotazione LEAN XAUUSD al minuto in {minute_dir}")
    target = data / "cfd/oanda/hour/xauusd.zip"
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if target.exists():
        with ZipFile(target) as existing:
            if existing.comment != PROVENANCE:
                raise ValueError(f"Esiste già uno storico orario di altra provenienza in {target}")
    hour_count = minute_count = 0
    # Stable entry metadata makes the archive reproducible; atomic rename keeps
    # readers on a complete old or new file, also in case conversion is interrupted.
    member = ZipInfo("xauusd.csv", (1980, 1, 1, 0, 0, 0))
    member.compress_type = ZIP_DEFLATED
    with NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
        staged = Path(tmp.name)
    try:
        with ZipFile(staged, "w") as out, out.open(member, "w") as stream:
            out.comment = PROVENANCE
            for path in daily:
                day = path.stem.removesuffix("_quote")
                datetime.strptime(day, "%Y%m%d")
                for hour, group in groupby(minute_rows(day, path), key=lambda row: row[0]):
                    rows = [row[1] for row in group]
                    hour_count += 1
                    minute_count += len(rows)
                    values = []
                    for side in (0, 5):
                        values.extend((rows[0][side], max(r[side + 1] for r in rows),
                                       min(r[side + 2] for r in rows), rows[-1][side + 3],
                                       rows[-1][side + 4]))
                    prices = ",".join(format(v, "f") for v in values)
                    stream.write(f"{day} {hour:02d}:00,{prices}\n".encode("ascii"))
        if hour_count == 0:
            raise ValueError("Gli archivi giornalieri non contengono quotazioni.")
        os.replace(staged, target)
    finally:
        staged.unlink(missing_ok=True)
    return target, hour_count, minute_count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    path, hours, minutes = build_hourly(parser.parse_args().data)
    print(f"{path}: {hours} H1 da {minutes} M1")
