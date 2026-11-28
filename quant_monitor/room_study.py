"""Compare native Telegram search references to independent prices, retaining aggregate results."""
from datetime import timedelta
from statistics import mean, median

import asyncpg

from .common import db_options


def comparison_inputs(candidates, buys, timestamps, instruments):
    requests = []
    edits = {"edited_total": 0, "edited_before_start": 0, "edited_after_start": 0, "edited_after_24h": 0}
    unknown = 0
    for msg in candidates:
        stamp, modified = timestamps[msg]
        start = stamp.replace(second=0, microsecond=0) + timedelta(minutes=1)
        if modified is not None:
            edits["edited_total"] += 1
            if modified >= start:
                edits["edited_after_start"] += 1
                edits["edited_after_24h"] += int(modified - stamp >= timedelta(days=1))
                continue
            edits["edited_before_start"] += 1
        symbols = instruments.get(msg, set())
        if len(symbols) != 1:
            unknown += 1
            continue
        requests.append((next(iter(symbols)), start, 1 if msg in buys else -1))
    return requests, edits, unknown


async def market_comparison(name, candidates, buys, timestamps, instruments):
    requests, edits, unknown = comparison_inputs(candidates, buys, timestamps, instruments)
    changes = []
    if requests:
        con = await asyncpg.connect(**db_options("qm_" + name.lower()))
        try:
            rows = await con.fetch("""
                SELECT r.sign * (b.last_open / b.first_open - 1) * 10000 AS bps
                FROM unnest($1::text[], $2::timestamptz[], $3::int[]) AS r(symbol, start_at, sign)
                CROSS JOIN LATERAL (
                    SELECT count(*) AS bars,
                           max(open) FILTER (WHERE at=r.start_at) AS first_open,
                           max(open) FILTER (WHERE at=r.start_at + interval '15 minutes') AS last_open
                    FROM histdata_bid
                    WHERE symbol=r.symbol AND at BETWEEN r.start_at AND r.start_at + interval '15 minutes'
                ) AS b
                WHERE b.bars=16 AND b.first_open IS NOT NULL AND b.last_open IS NOT NULL
            """, *[list(col) for col in zip(*requests)])
            changes = [r["bps"] for r in rows]
        finally:
            await con.close()
    return dict(**edits, unknown_instrument=unknown, incomplete_prices=len(requests)-len(changes),
                compared=len(changes), favorable=sum(x > 0 for x in changes),
                adverse=sum(x < 0 for x in changes), unchanged=sum(x == 0 for x in changes),
                median_signed_bps=round(float(median(changes)), 4) if changes else None,
                mean_signed_bps=round(float(mean(changes)), 4) if changes else None)
