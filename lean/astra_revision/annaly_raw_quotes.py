"""Second decoding of historical quotes. Parse CSV and ISO timestamps independently of the production C++ reader."""

from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from hashlib import file_digest
from struct import Struct
from tempfile import NamedTemporaryFile
from zipfile import ZipFile
import csv
import io

from .annaly_match import PRIVATE
from lean.annaly.quotes import MARKET

RECORD = Struct("<qdd")


def month(m):
    target = PRIVATE / f"raw-2026-{m:02}.ticks"
    if m < 11:
        archives = [MARKET / f"Exness_XAUUSD_2026_{m:02}.zip"]
    else:
        archives = sorted(MARKET.glob("Exness_XAUUSD_2026_11_??.zip"))
    if not archives:
        raise FileNotFoundError(f"No daily raw quote source for {m}")
    if not target.is_file():
        with NamedTemporaryFile(dir=PRIVATE) as tmp:
            for f in archives:
                with ZipFile(f) as z, z.open(f.stem + ".csv") as raw:
                    rows = csv.reader(
                        io.TextIOWrapper(raw, encoding="ascii", newline="")
                    )
                    assert next(rows) == ["Exness", "Symbol", "Timestamp", "Bid", "Ask"]
                    buf = bytearray()
                    for venue, symbol, t, b, a in rows:
                        if (
                            venue != "exness"
                            or symbol != "XAUUSD"
                            or not t.endswith("Z")
                        ):
                            raise ValueError("Different market or unsigned clock")
                        timestamp = round(datetime.fromisoformat(t).timestamp() * 1000)
                        buf.extend(RECORD.pack(timestamp, float(b), float(a)))
                        if len(buf) >= 1 << 20:
                            tmp.write(buf)
                            buf.clear()
                    tmp.write(buf)
            tmp.flush()
            # Leave the named temporary file to close/unlink its temporary name.
            import os

            os.link(tmp.name, target)
    with target.open("rb") as h, (MARKET / f"2026-{m:02}.ticks").open("rb") as src:
        a = file_digest(h, "sha256").hexdigest()
        expected = file_digest(src, "sha256").hexdigest()
    if a != expected:
        raise ArithmeticError(
            "Independent text-decoded market differs from primary binary"
        )
    return dict(
        month=m,
        sha256=a,
        ticks=target.stat().st_size // RECORD.size,
        archives=len(archives),
    )


if __name__ == "__main__":
    from .design import save

    with ProcessPoolExecutor(3) as pool:
        result = list(pool.map(month, (9, 10, 11)))
    save(PRIVATE / "market-audit.json", result)
    print(result)
