"""Collect unsigned, public Dukascopy minute bars in one PostgreSQL database per room."""
import argparse
import asyncio
from contextlib import AsyncExitStack
from datetime import UTC, date, datetime, time, timedelta
import hashlib
import lzma
import math
from pathlib import Path
import struct
import urllib.error
import urllib.request
from email.utils import parsedate_to_datetime

import asyncpg

from .common import db_options, initialize
from . import ecb, histdata
from .sources import ROOMS

FX = ("EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD")
SCHEMA = Path(__file__).with_name("market_schema.sql")
RECORD = struct.Struct(">5If")
BASE = "https://www.dukascopy.com/datafeed"


def retry_time(header):
    now = datetime.now(UTC)
    try:
        requested = now + timedelta(seconds=int(header))
    except (TypeError, ValueError, OverflowError):
        try:
            requested = parsedate_to_datetime(header).astimezone(UTC)
        except (TypeError, ValueError, AttributeError, OverflowError):
            requested = now + timedelta(hours=1)
    return max(requested, now + timedelta(minutes=15))


def decode(blob, day, now):
    raw = lzma.decompress(blob) if blob else b""
    if len(raw) % RECORD.size or len(raw) > 1440 * RECORD.size:
        raise ValueError("Dimensione file M1 non valida")
    midnight = datetime.combine(day, time.min, UTC)
    rows = []
    previous = -60
    for seconds, op, close, low, high, volume in RECORD.iter_unpack(raw):
        if seconds <= previous or seconds >= 86400 or seconds % 60:
            raise ValueError("Sequenza M1 non valida")
        previous = seconds
        if not math.isfinite(volume) or volume < 0:
            raise ValueError("Volume non valido")
        if volume == 0:
            continue  # Provider pads minutes without price updates.
        if not (0 < low <= min(op, close) <= max(op, close) <= high):
            raise ValueError("Prezzi M1 non validi")
        stamp = midnight + timedelta(seconds=seconds)
        if stamp + timedelta(minutes=1) <= now:
            rows.append((stamp, op, high, low, close, volume))
    return rows


def fetch(symbol, day, side):
    url = f"{BASE}/{symbol}/{day.year}/{day.month-1:02}/{day.day:02}/{side}_candles_min_1.bi5"
    with urllib.request.urlopen(url, timeout=12) as response:
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}")
        blob = response.read(200_001)
    if len(blob) > 200_000:
        raise ValueError("File M1 oltre la dimensione prevista")
    rows = decode(blob, day, datetime.now(UTC))
    return url, hashlib.sha256(blob).hexdigest(), rows


async def save(con, symbol, day, side, url, checksum, rows, recheck):
    async with con.transaction():
        # Replace the same provider file atomically, including corrected historical bars.
        start = datetime.combine(day, time.min, UTC)
        await con.execute("DELETE FROM market_minutes WHERE symbol=$1 AND side=$2 AND at >= $3 AND at < $4",
                          symbol, side, start, start + timedelta(days=1))
        if rows:
            await con.copy_records_to_table("market_minutes", records=[
                (symbol, stamp, side, *ohlcv) for stamp, *ohlcv in rows])
        await con.execute("""INSERT INTO market_files(symbol,day,side,url,sha256,bars,recheck)
            VALUES ($1,$2,$3,$4,$5,$6,$7) ON CONFLICT(symbol,day,side) DO UPDATE SET
            url=excluded.url,sha256=excluded.sha256,bars=excluded.bars,fetched=now(),recheck=excluded.recheck""",
                          symbol, day, side, url, checksum, len(rows), recheck)


async def connect_rooms(stack, admin, start):
    rooms = {}
    for name in ROOMS:
        dbname = "qm_" + name.lower()
        if not await admin.fetchval("SELECT EXISTS(SELECT 1 FROM pg_database WHERE datname=$1)", dbname):
            await admin.execute(f'CREATE DATABASE "{dbname}"')
        con = await asyncpg.connect(**db_options(dbname))
        stack.push_async_callback(con.close)
        await con.execute(SCHEMA.read_text())
        symbols = FX if name == "TITAN" else ("XAUUSD",)
        async with con.transaction():
            await con.execute("""INSERT INTO room VALUES($1,$2) ON CONFLICT(name) DO UPDATE
                SET start_day=least(room.start_day,excluded.start_day)""", name, start)
            await con.executemany("INSERT INTO instruments VALUES($1,$2) ON CONFLICT DO NOTHING",
                                  [(s,1000 if s in ("XAUUSD","USDJPY") else 100000) for s in symbols])
        rooms[name] = con
    return rooms


async def collect(start=None):
    now = datetime.now(UTC)
    today = now.date()
    start = start or today - timedelta(days=7)
    if start > today:
        raise ValueError("Data futura")
    async with AsyncExitStack() as stack:
        admin = await asyncpg.connect(**db_options())
        stack.push_async_callback(admin.close)
        if not await admin.fetchval("SELECT pg_try_advisory_lock(81511874)"):
            return
        rooms = await connect_rooms(stack, admin, start)
        await admin.execute("""CREATE TABLE IF NOT EXISTS qm_market_state (
            singleton boolean PRIMARY KEY CHECK(singleton), retry_after timestamptz);
            ALTER TABLE qm_market_state ADD COLUMN IF NOT EXISTS histdata_after timestamptz;
            INSERT INTO qm_market_state(singleton) VALUES(true) ON CONFLICT DO NOTHING""")
        try:
            await ecb.sync(rooms["TITAN"], today)
        except (OSError, ValueError) as exc:
            print("BCE", type(exc).__name__, flush=True)
        if not await admin.fetchval("SELECT histdata_after > now() FROM qm_market_state"):
            try:
                await histdata.sync(rooms, today)
            except urllib.error.HTTPError as exc:
                if exc.code != 429:
                    raise
                await admin.execute("UPDATE qm_market_state SET histdata_after=$1",
                                    retry_time(exc.headers.get("Retry-After")))
        if await admin.fetchval("SELECT retry_after > now() FROM qm_market_state"):
            return
        pending = {}
        for con in rooms.values():
            keys = await con.fetch("""SELECT i.symbol, d::date AS day, s.side
                FROM instruments i CROSS JOIN generate_series((SELECT min(start_day) FROM room)::timestamp,
                $1::date::timestamp, interval '1 day') d CROSS JOIN (VALUES ('BID'),('ASK')) s(side)
                LEFT JOIN market_files f ON (f.symbol,f.day,f.side)=(i.symbol,d::date,s.side)
                WHERE extract(isodow FROM d) <> 6 AND (f.recheck IS NULL OR f.recheck<=now())""", today)
            for k in keys:
                pending.setdefault(tuple(k), []).append(con)
        # First complete the most recent closed UTC day; prioritize gold (four rooms).
        def priority(key):
            symbol, day, side = key
            return (0 if day == today - timedelta(days=1) else 1 if day == today else 2,
                    -day.toordinal(), symbol != "XAUUSD", symbol, side)
        missing = 0
        for symbol, day, side in sorted(pending, key=priority):
            try:
                url, checksum, rows = await asyncio.to_thread(fetch, symbol, day, side)
            except urllib.error.HTTPError as exc:
                if exc.code == 429:
                    print("Limite Dukascopy: raccolta sospesa", flush=True)
                    # The scheduler calls again. Persist a provider-wide cooldown across runs.
                    await admin.execute("UPDATE qm_market_state SET retry_after=$1",
                                        retry_time(exc.headers.get("Retry-After")))
                    return
                print(symbol, day, side, f"HTTP {exc.code}", flush=True)
                missing += 1
                continue
            except (OSError, ValueError, lzma.LZMAError) as exc:
                print(symbol, day, side, type(exc).__name__, flush=True)
                missing += 1
                continue
            checked = datetime.now(UTC)
            recent = day >= today - timedelta(days=1)
            if not rows or recent:
                delay = timedelta(minutes=15) if day == today else timedelta(hours=12 if recent else 72)
                recheck = checked + delay
            else:
                recheck = datetime.max.replace(tzinfo=UTC)
            for con in pending[symbol, day, side]:
                # An empty file during publication must not erase a previously valid day.
                old = await con.fetchval("SELECT bars FROM market_files WHERE symbol=$1 AND day=$2 AND side=$3",
                                         symbol,day,side)
                if old and (not rows or (day == today and len(rows) < old)):
                    continue
                await save(con,symbol,day,side,url,checksum,rows,recheck)
            print(symbol, day, side, len(rows), flush=True)
            await asyncio.sleep(0.35)
        if missing:
            print(f"File in attesa al prossimo ciclo: {missing}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-day", type=date.fromisoformat)
    initialize()
    asyncio.run(collect(parser.parse_args().from_day))
