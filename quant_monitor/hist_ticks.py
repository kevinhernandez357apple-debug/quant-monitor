"""Paired HistData tick quotes aggregated to M1, keeping the provider separate."""
import argparse
import asyncio
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
import hashlib
from http.cookiejar import CookieJar
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener
from zipfile import ZipFile

import asyncpg

from .common import STATE, db_options, initialize
from .histdata import DownloadForm, EST, SITE
from .market import FX

SCHEMA = """
CREATE TABLE IF NOT EXISTS histdata_tick_minutes (
    symbol text NOT NULL REFERENCES instruments, at timestamptz NOT NULL,
    bid_open numeric NOT NULL, bid_high numeric NOT NULL, bid_low numeric NOT NULL, bid_close numeric NOT NULL,
    ask_open numeric NOT NULL, ask_high numeric NOT NULL, ask_low numeric NOT NULL, ask_close numeric NOT NULL,
    PRIMARY KEY(symbol, at)
);
CREATE TABLE IF NOT EXISTS histdata_tick_archives (
    symbol text NOT NULL REFERENCES instruments, month date NOT NULL,
    url text NOT NULL, csv_hash text NOT NULL, ticks bigint NOT NULL, bars integer NOT NULL,
    excluded_minutes integer NOT NULL, first_at timestamptz NOT NULL, last_at timestamptz NOT NULL,
    imported timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(symbol,month)
);
"""
MAX_ZIP = 180_000_000
MAX_CSV = 1_500_000_000


def archive_url(symbol, month):
    return f"{SITE}/download-free-forex-historical-data/?/ascii/tick-data-quotes/{symbol.lower()}/{month:%Y/%m}"


def download(symbol, month, path):
    client = build_opener(HTTPCookieProcessor(CookieJar()))
    url = archive_url(symbol, month)
    form = DownloadForm()
    with client.open(url, timeout=15) as reply:
        form.feed(reply.read(1_000_000).decode())
    expected = dict(platform="ASCII", timeframe="T", fxpair=symbol, datemonth=f"{month:%Y%m}")
    if any(form.fields.get(k) != v for k, v in expected.items()) or not form.fields.get("tk"):
        raise ValueError("Archivio mensile tick non pubblicato")
    request = Request(SITE + "/get.php", urlencode(form.fields).encode(), headers={"Referer": url})
    with client.open(request, timeout=40) as reply, NamedTemporaryFile(dir=path.parent, delete=False) as out:
        temp = Path(out.name)
        try:
            while block := reply.read(1 << 20):
                if out.tell() + len(block) > MAX_ZIP:
                    raise ValueError("Archivio tick troppo grande")
                out.write(block)
            out.close()
            with ZipFile(temp) as z:
                z.getinfo(f"DAT_ASCII_{symbol}_T_{month:%Y%m}.csv")
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def aggregate(stream, symbol, month, now):
    """Build OHLC by timestamp, retaining file order for ties and rejecting stale replayed minutes."""
    values = {}
    rejected = set()
    num_ticks = 0
    digest = hashlib.sha256()
    prefix = month.strftime("%Y%m").encode()
    newest = b""
    for line in stream:
        digest.update(line)
        stamp, bid_col, ask_col, _ = line.split(b",")
        if len(stamp) != 18 or not stamp.startswith(prefix) or not stamp[13:].isdigit() or stamp[13:14] > b"5":
            raise ValueError("Timestamp tick HistData invalido")
        key = stamp[:13]
        num_ticks += 1
        if stamp < newest:
            # Both 2026 XAUUSD archives contain adjacent-second inversions, including
            # across minute boundaries. Exclude longer backward jumps as possible replays.
            high_time = datetime.strptime(newest.decode("ascii"), "%Y%m%d %H%M%S%f")
            tick_time = datetime.strptime(stamp.decode("ascii"), "%Y%m%d %H%M%S%f")
            if high_time - tick_time > timedelta(seconds=1):
                rejected.add(key)
        else:
            newest = stamp
        bid = Decimal(bid_col.decode("ascii"))
        ask = Decimal(ask_col.decode("ascii"))
        if not bid.is_finite() or not ask.is_finite() or not 0 < bid <= ask:
            rejected.add(key)
        if key in rejected:
            continue
        current = values.get(key)
        if current is None:
            values[key] = [stamp, stamp, bid, bid, bid, bid, ask, ask, ask, ask]
            continue
        if stamp < current[0]:
            current[0], current[2], current[6] = stamp, bid, ask
        if stamp >= current[1]:
            current[1], current[5], current[9] = stamp, bid, ask
        if bid > current[3]:
            current[3] = bid
        if bid < current[4]:
            current[4] = bid
        if ask > current[7]:
            current[7] = ask
        if ask < current[8]:
            current[8] = ask

    # A partly published month may end midway through its last minute.
    if newest and (now.astimezone(EST).year, now.astimezone(EST).month) == (month.year, month.month):
        rejected.add(newest[:13])
    rows = []
    for key in sorted(values.keys() - rejected):
        at = datetime.strptime(key.decode("ascii"), "%Y%m%d %H%M").replace(tzinfo=EST).astimezone(UTC)
        if at + timedelta(minutes=1) <= now:
            rows.append((symbol, at, *values[key][2:]))
    if not rows:
        raise ValueError("Archivio tick senza minuti utilizzabili")
    return rows, digest.hexdigest(), num_ticks, len(rejected)


def read_archive(path, symbol, month, *, as_of=None):
    with ZipFile(path) as archive:
        member = archive.getinfo(f"DAT_ASCII_{symbol}_T_{month:%Y%m}.csv")
        if not 0 < member.file_size <= MAX_CSV:
            raise ValueError("Dimensione CSV tick invalida")
        with archive.open(member) as stream:
            return aggregate(stream, symbol, month, as_of or datetime.now(UTC))


async def save(database, symbol, month, result):
    con = await asyncpg.connect(**db_options(database))
    try:
        await con.execute(SCHEMA)
        rows, checksum, ticks, excluded = result
        async with con.transaction():
            await con.execute("SELECT pg_advisory_xact_lock(hashtextextended($1,0))",
                              f"histdata-ticks:{symbol}:{month}")
            old = await con.fetchrow("SELECT bars,csv_hash FROM histdata_tick_archives WHERE symbol=$1 AND month=$2",symbol,month)
            if old and ((old["csv_hash"] == checksum and old["bars"] == len(rows)) or old["bars"] > len(rows)):
                return
            start = datetime(month.year,month.month,1,tzinfo=EST)
            end = (start + timedelta(days=32)).replace(day=1)
            await con.execute("DELETE FROM histdata_tick_minutes WHERE symbol=$1 AND at >= $2 AND at < $3",symbol,start,end)
            await con.copy_records_to_table("histdata_tick_minutes", records=rows)
            await con.execute("""INSERT INTO histdata_tick_archives
                (symbol,month,url,csv_hash,ticks,bars,excluded_minutes,first_at,last_at)
                VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9) ON CONFLICT(symbol,month) DO UPDATE SET
                url=excluded.url, csv_hash=excluded.csv_hash,ticks=excluded.ticks,bars=excluded.bars,
                excluded_minutes=excluded.excluded_minutes,first_at=excluded.first_at,last_at=excluded.last_at,imported=now()""",
                symbol,month,archive_url(symbol,month),checksum,ticks,len(rows),excluded,rows[0][1],rows[-1][1])
    finally:
        await con.close()


async def sync(symbol, month, local_zip=None):
    directory = STATE / "market-downloads"
    directory.mkdir(mode=0o700,exist_ok=True)
    if local_zip is None:
        with NamedTemporaryFile(dir=directory, suffix=".zip",delete=False) as output:
            path = Path(output.name)
        try:
            await asyncio.to_thread(download, symbol, month, path)
            result = await asyncio.to_thread(read_archive, path, symbol, month)
            with path.open("rb") as source:
                zipped_sha = hashlib.file_digest(source,"sha256").hexdigest()
            preserved = directory / f"DAT_ASCII_{symbol}_T_{month:%Y%m}-{zipped_sha}.zip"
            path.replace(preserved)
        finally:
            path.unlink(missing_ok=True)
    else:
        result = await asyncio.to_thread(read_archive, local_zip, symbol, month)
    names = ("aurum","sniper","apex","ninja") if symbol == "XAUUSD" else ("titan",)
    for name in names:
        await save("qm_"+name,symbol,month,result)
    rows, checksum, ticks, excluded = result
    print(symbol,month, "ticks",ticks,"bars",len(rows),"excluded",excluded,rows[0][1],rows[-1][1],checksum,flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("symbol", choices=("XAUUSD",*FX))
    parser.add_argument("month", type=date.fromisoformat)
    parser.add_argument("--local-zip", type=Path)
    args = parser.parse_args()
    if args.month.day != 1:
        parser.error("Specificare il primo giorno del mese")
    initialize()
    asyncio.run(sync(args.symbol,args.month,args.local_zip))
