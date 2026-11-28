"""Replay timestamped public bid/ask quotes. Keep market prices only in the local index."""
import asyncio
from collections import defaultdict
from contextlib import ExitStack, closing
from datetime import datetime
from decimal import Decimal
from functools import lru_cache
from hashlib import sha256
from itertools import groupby
from pathlib import Path
import os
import sqlite3
from struct import Struct
from tempfile import NamedTemporaryFile
from zipfile import ZipFile
from zlib import compress, decompress

import asyncpg

from .common import STATE, db_options
from .histdata import EST
from .price_audit import WINDOW, blank, record, summarize

# Milliseconds since the start of the minute, bid and ask in millionths.
TICK = Struct(">HQQ")
UNITS = 1_000_000


def millionths(value):
    amount = Decimal(str(value)) * UNITS
    if not amount.is_finite() or amount != amount.to_integral_value() or amount <= 0:
        raise ValueError("Prezzo non rappresentabile")
    return int(amount)


def price_bytes(field):
    whole, point, fraction = field.partition(b".")
    if point and len(fraction) == 6 and whole.isdigit() and fraction.isdigit():
        return int(whole + fraction)
    return millionths(field.decode("ascii"))


def make_index(archive, symbol, month, digest, destination):
    """Keep all contiguous chunks, including delayed rows for an earlier minute."""
    with NamedTemporaryFile(dir=destination.parent,delete=False) as temp:
        draft = Path(temp.name)
    try:
        with closing(sqlite3.connect(draft)) as con:
            con.execute("PRAGMA journal_mode=OFF")
            con.execute("CREATE TABLE chunks(minute INTEGER NOT NULL,payload BLOB NOT NULL)")
            con.execute("CREATE TABLE origin(csv_sha256 TEXT NOT NULL)")
            current, epoch_minute, payload = None, None, bytearray()
            checksum = sha256()
            with ZipFile(archive) as zipped, zipped.open(f"DAT_ASCII_{symbol}_T_{month:%Y%m}.csv") as source:
                for line in source:
                    checksum.update(line)
                    stamp, bid, ask, _ = line.split(b",")
                    key = stamp[:13]
                    if key != current:
                        if payload:
                            con.execute("INSERT INTO chunks VALUES(?,?)",(epoch_minute,compress(payload,1)))
                            payload.clear()
                        local_time = datetime.strptime(key.decode("ascii"),"%Y%m%d %H%M").replace(tzinfo=EST)
                        epoch_minute = int(local_time.timestamp()) // 60
                        current = key
                    offset = int(stamp[13:])
                    if len(stamp) != 18 or not 0 <= offset < 60000:
                        raise ValueError("Timestamp tick non valido")
                    payload.extend(TICK.pack(offset,price_bytes(bid),price_bytes(ask)))
                if payload:
                    con.execute("INSERT INTO chunks VALUES(?,?)",(epoch_minute,compress(payload,1)))
            if checksum.hexdigest() != digest:
                raise ValueError("Archivio diverso dal file verificato nel database")
            con.execute("CREATE INDEX chunk_minute ON chunks(minute)")
            con.execute("INSERT INTO origin VALUES(?)",(digest,))
            con.commit()
        os.replace(draft,destination)
    finally:
        draft.unlink(missing_ok=True)


def market_index(symbol, month, digest):
    folder = STATE / "market-downloads"
    path = folder/f"tick-index-v1-{symbol}-{month:%Y%m}-{digest}.sqlite"
    if path.exists():
        return path
    for archive in sorted(folder.glob(f"DAT_ASCII_{symbol}_T_{month:%Y%m}*.zip")):
        try:
            make_index(archive,symbol,month,digest,path)
        except ValueError as exc:
            if str(exc) == "Archivio diverso dal file verificato nel database":
                continue
            raise
        return path
    return None


def build_reader(valid, sources):
    @lru_cache(maxsize=240)
    def read(minute):
        if minute not in valid:
            return None
        for first, last, con in sources:
            if not first <= minute <= last:
                continue
            chunks = con.execute("SELECT payload FROM chunks WHERE minute=?",(minute,))
            ticks = [q for data, in chunks for q in TICK.iter_unpack(decompress(data))]
            # Database whitelist excludes minutes with invalid quotes. Recheck when loading.
            if not ticks or any(bid <= 0 or bid > ask for _,bid,ask in ticks):
                return None
            ticks.sort(key=lambda q:q[0])
            return ticks
        return None
    return read


def tick_r_bounds(buy, entry_range, stop, exit_range):
    """At fixed stop, signed R is monotone in each price over the admissible zone."""
    signed = 1 if buy else -1
    outcomes = [Decimal(signed*(price-entry))/abs(entry-stop)
                for entry in entry_range for price in exit_range]
    return min(outcomes), max(outcomes)


def replay(signal, read_minute, horizon_minutes=WINDOW, *, trades=None):
    """Evaluate the first observed quote in zone. Equal timestamps have unknown ordering."""
    known = signal["edited"] or signal["published"]
    start = (int(known.timestamp()) + 1)*1000
    end = start + horizon_minutes*60000
    first, last = start//60000, (end-1)//60000
    try:
        low, high, stop, target = [millionths(signal[k]) for k in ("entry_low","entry_high","stop","target")]
    except ValueError:
        return "invalid_levels",None
    buy = signal["side"] == "BUY"
    if signal["side"] not in ("BUY","SELL") or not (stop<low<=high<target if buy else target<low<=high<stop):
        return "invalid_levels",None
    entry, entered_at, last_seen = None, None, start

    def close_trade(reason, prices, at):
        bounds = tick_r_bounds(buy, entry, stop, prices)
        if trades is not None:
            trades.append(dict(entered_ms=entered_at, closed_ms=at, reason=reason,
                               edited=signal["edited"] is not None, symbol=signal["symbol"],
                               r_low=str(bounds[0]), r_high=str(bounds[1])))
        return reason, bounds
    for minute in range(first,last+1):
        ticks = read_minute(minute)
        if not ticks:
            if minute == first:
                return "no_start_prices",None
            return ("gap_after_entry" if entry is not None else "gap_before_entry"),None
        base = minute*60000
        for ms,group in groupby(ticks, key=lambda q:q[0]):
            stamp = base+ms
            if stamp < start:
                continue
            if stamp >= end:
                break
            if stamp-last_seen > 60000:
                return ("gap_after_entry" if entry is not None else "gap_before_entry"),None
            last_seen = stamp
            quotes = {(bid,ask) for _,bid,ask in group}
            new_entry = entry is None
            if new_entry:
                entries = {(ask if buy else bid) for bid,ask in quotes if low <= (ask if buy else bid) <= high}
                if not entries:
                    continue
                entry = min(entries), max(entries)
                entered_at = stamp
            exits = {(bid if buy else ask) for bid,ask in quotes}
            hit_target = max(exits)>=target if buy else min(exits)<=target
            stops = [v for v in exits if (v<=stop if buy else v>=stop)]
            if (hit_target and stops) or (new_entry and len(quotes)>1 and (hit_target or stops)):
                return "ambiguous_event_timestamp",None
            if hit_target:
                return close_trade("tp1_first", (target,), stamp)
            if stops:
                return close_trade("sl_first", (min(stops),max(stops)), stamp)
    if end-last_seen > 60000:
        return ("stale_at_horizon" if entry is not None else "gap_before_entry"),None
    if entry is None:
        return "no_entry",None
    # The time order is sent at expiry. The last quote before expiry may no longer trade.
    for minute in range(end//60000, (end+60000)//60000+1):
        ticks = read_minute(minute)
        if not ticks:
            return "stale_at_horizon",None
        for offset, grouped in groupby(ticks,key=lambda q:q[0]):
            at = minute*60000+offset
            if at < end:
                continue
            if at-last_seen > 60000:
                return "stale_at_horizon",None
            exits = [bid if buy else ask for _,bid,ask in grouped]
            return close_trade("time_exit",(min(exits),max(exits)),at)
    return "stale_at_horizon",None


async def symbol_sources(con,symbol):
    exists = await con.fetchval("SELECT to_regclass('histdata_tick_archives') IS NOT NULL")
    if not exists:
        return [],set()
    archives = await con.fetch("SELECT month,csv_hash,first_at,last_at FROM histdata_tick_archives WHERE symbol=$1 ORDER BY month",symbol)
    valid = await con.fetch("SELECT (extract(epoch FROM at)/60)::bigint AS m FROM histdata_tick_minutes WHERE symbol=$1",symbol)
    indexes = []
    for row in archives:
        path = await asyncio.to_thread(market_index,symbol,row["month"],row["csv_hash"])
        if path:
            indexes.append((int(row["first_at"].timestamp())//60,int(row["last_at"].timestamp())//60,path))
    return indexes,{r["m"] for r in valid}


def run_symbol(signals,valid,indexes,trades=None):
    cohorts = {"unedited":blank(), "after_last_edit":blank()}
    with ExitStack() as stack:
        sources = [(first,last,stack.enter_context(closing(sqlite3.connect(f"{path.as_uri()}?mode=ro",uri=True))))
                   for first,last,path in indexes]
        read = build_reader(valid,sources)
        for signal in sorted(signals,key=lambda s:s["edited"] or s["published"]):
            cohort = "after_last_edit" if signal["edited"] else "unedited"
            outcome,rr = replay(signal,read,trades=trades)
            provider = "none" if outcome=="no_start_prices" else "histdata"
            record(cohorts[cohort],provider,outcome,rr)
        read.cache_clear()
    return cohorts


async def evaluate_ticks(room, signals, *, include_trades=False):
    if room not in ("TITAN","AURUM","SNIPER","APEX","NINJA"):
        raise ValueError("Sala sconosciuta")
    groups = {"unedited":blank(), "after_last_edit":blank()}
    trades = [] if include_trades else None
    by_symbol = defaultdict(list)
    for signal in signals:
        by_symbol[signal["symbol"]].append(signal)
    con = await asyncpg.connect(**db_options("qm_"+room.lower()))
    try:
        for symbol, subset in by_symbol.items():
            indexes,valid = await symbol_sources(con,symbol)
            results = await asyncio.to_thread(run_symbol,subset,valid,indexes,trades)
            for cohort,bucket in results.items():
                for key,value in bucket.items():
                    groups[cohort][key] += value
    finally:
        await con.close()
    result = {"source":"HistData ASCII paired ticks","window_minutes":WINDOW,
              "cohorts":{k:summarize(v) for k,v in groups.items()}}
    if trades is not None:
        result["trades"] = sorted(trades,key=lambda t:(t["closed_ms"], t["entered_ms"], t["symbol"]))
    return result


async def prepare():
    for room in ("ninja","titan"):
        con = await asyncpg.connect(**db_options("qm_"+room))
        try:
            rows = await con.fetch("SELECT symbol,month,csv_hash FROM histdata_tick_archives ORDER BY symbol,month")
            for row in rows:
                path = await asyncio.to_thread(market_index,*row)
                print(row["symbol"],row["month"],bool(path),flush=True)
        finally:
            await con.close()


if __name__ == "__main__":
    asyncio.run(prepare())
