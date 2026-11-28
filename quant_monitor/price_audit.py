"""Aggregate a prospective, four-hour, two-sided quote simulation for visible signal versions."""
from collections import Counter, defaultdict
from datetime import timedelta
from decimal import Decimal

import asyncpg

from .common import db_options

MINUTE = timedelta(minutes=1)
WINDOW = 240
# Both queries return a minute and OHLC price values, bid first and ask second.
DUKASCOPY = """
    SELECT b.at, b.open, b.high, b.low, b.close, a.open, a.high, a.low, a.close
      FROM prices b JOIN prices a ON a.symbol=b.symbol AND a.at=b.at AND a.side='ASK'
     WHERE b.side='BID' AND b.symbol=$1 AND b.at >= $2 AND b.at < $3
       AND b.open <= a.open AND b.high <= a.high AND b.low <= a.low AND b.close <= a.close
"""
HISTDATA = """
    SELECT at,bid_open,bid_high,bid_low,bid_close,ask_open,ask_high,ask_low,ask_close
      FROM histdata_tick_minutes WHERE symbol=$1 AND at >= $2 AND at < $3
"""


def start_minute(signal):
    known = signal["edited"] or signal["published"]
    return known.replace(second=0, microsecond=0) + MINUTE


def coverage(series, start):
    for i in range(WINDOW):
        if start+i*MINUTE not in series:
            return i
    return WINDOW


def exit_return(side, price, entry, stop):
    signed = 1 if side == "BUY" else -1
    returns = [signed*(price-value)/abs(value-stop) for value in entry]
    return min(returns), max(returns)


def simulate(signal, series, n_minutes):
    """Use only the contiguous prefix, never inferring ordering from within-minute extrema."""
    side = signal["side"]
    buy = side == "BUY"
    low, high, stop, target = (Decimal(str(signal[key])) for key in
                                ("entry_low", "entry_high", "stop", "target"))
    if not (side in ("BUY", "SELL") and all(v.is_finite() and v>0 for v in (low,high,stop,target))
            and (stop<low<=high<target if buy else target<low<=high<stop)):
        return "invalid_levels", None
    if not n_minutes:
        return "no_start_prices", None
    entry = None
    start = start_minute(signal)
    for i in range(n_minutes):
        bar = series[start+i*MINUTE]
        bid, ask = bar[:4], bar[4:]
        enter, exit_side = (ask, bid) if buy else (bid, ask)
        open_exit, high_exit, low_exit, close_exit = exit_side
        target_hit = high_exit >= target if buy else low_exit <= target
        stop_hit = low_exit <= stop if buy else high_exit >= stop

        if entry is None:
            op, bar_high, bar_low, close = enter
            if bar_high < low or bar_low > high:
                continue
            if not any(low <= v <= high for v in enter):
                # A candle straddling the whole zone can also represent a price jump.
                return "entry_unconfirmed", None
            entry = (op,op) if low<=op<=high else (max(low,bar_low), min(high,bar_high))
            if target_hit or stop_hit:
                return "ambiguous_entry_bar", None
        else:
            if target_hit and stop_hit:
                return "ambiguous_exit_order", None
            if target_hit:
                return "tp1_first", exit_return(side,target,entry,stop)
            if stop_hit:
                # Gap past a stop at the open: use the worse opening quote.
                price = min(stop,open_exit) if buy else max(stop,open_exit)
                return "sl_first", exit_return(side,price,entry,stop)

    if n_minutes < WINDOW:
        return ("gap_after_entry" if entry else "gap_before_entry"), None
    if entry is None:
        return "no_entry", None
    return "time_exit", exit_return(side,close_exit,entry,stop)


def blank():
    return {"signals":0, "outcomes":Counter(), "price_sources":Counter(),
            "priced_exits":0, "r_low":Decimal(0), "r_high":Decimal(0)}


def record(bucket, provider, outcome, net):
    bucket["signals"] += 1
    bucket["price_sources"][provider] += 1
    bucket["outcomes"][outcome] += 1
    if net is not None:
        bucket["priced_exits"] += 1
        bucket["r_low"] += net[0]
        bucket["r_high"] += net[1]


def summarize(bucket):
    n = bucket["priced_exits"]
    return {"signals":bucket["signals"], "price_sources":dict(bucket["price_sources"]),
            "outcomes":dict(bucket["outcomes"]), "priced_exits":n,
            "sum_r_low":round(float(bucket["r_low"]),4) if n else None,
            "sum_r_high":round(float(bucket["r_high"]),4) if n else None,
            "mean_r_low":round(float(bucket["r_low"]/n),4) if n else None,
            "mean_r_high":round(float(bucket["r_high"]/n),4) if n else None}


async def evaluate(room, signals):
    """No inputs are persisted. Select one provider per signal, solely by quote coverage."""
    groups = {"unedited":blank(), "after_last_edit":blank()}
    by_source = {key:defaultdict(blank) for key in groups}
    symbols = defaultdict(list)
    for s in signals:
        symbols[s["symbol"]].append(s)
    if room not in ("TITAN","AURUM","SNIPER","APEX","NINJA"):
        raise ValueError("Sala sconosciuta")
    con = await asyncpg.connect(**db_options("qm_"+room.lower()))
    try:
        has_hist = await con.fetchval("SELECT to_regclass('histdata_tick_minutes') IS NOT NULL")
        for symbol, group in symbols.items():
            times = [start_minute(s) for s in group]
            bounds = (symbol,min(times),max(times)+WINDOW*MINUTE)
            feeds = {}
            for label,query in [("dukascopy",DUKASCOPY),("histdata",HISTDATA)]:
                if label == "histdata" and not has_hist:
                    continue
                rows = await con.fetch(query,*bounds)
                feeds[label] = {r[0]:tuple(r)[1:] for r in rows}
            for signal in group:
                cohort = "after_last_edit" if signal["edited"] else "unedited"
                start = start_minute(signal)
                # Prefer Dukascopy on ties. Do not select by prices, fill or outcome.
                prefix = {label:coverage(series,start) for label,series in feeds.items()}
                provider = max(prefix,key=prefix.get)
                count = prefix[provider]
                outcome, net = simulate(signal, feeds[provider],count)
                provider_key = provider if count else "none"
                record(groups[cohort], provider_key, outcome, net)
                record(by_source[cohort][provider_key], provider_key, outcome, net)
    finally:
        await con.close()
    return {"window_minutes":WINDOW, "cohorts":{k:summarize(v) for k,v in groups.items()},
            "by_source":{k:{provider:summarize(v) for provider,v in buckets.items()}
                         for k,buckets in by_source.items()}}
