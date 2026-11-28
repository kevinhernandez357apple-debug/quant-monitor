"""Daily EUR reference rates kept separately from executable bid/ask quotes."""
import asyncio
import csv
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from io import StringIO
from urllib.request import urlopen

CURRENCIES = ("USD", "JPY", "CHF", "GBP", "AUD", "CAD", "NZD")
BASE = "https://data-api.ecb.europa.eu/service/data/EXR/D." + "+".join(CURRENCIES) + ".EUR.SP00.A"


def reference_rows(start):
    url = f"{BASE}?startPeriod={start.isoformat()}&format=csvdata"
    with urlopen(url, timeout=15) as response:
        data = response.read(3_000_001)
    if len(data) > 3_000_000:
        raise ValueError("Risposta BCE inattesa")
    rows = []
    for row in csv.DictReader(StringIO(data.decode("utf-8-sig"))):
        code = row["CURRENCY"]
        if code in CURRENCIES and row["KEY"] == f"EXR.D.{code}.EUR.SP00.A" and row["OBS_VALUE"]:
            value = Decimal(row["OBS_VALUE"])
            if value.is_finite() and value > 0:
                rows.append((code,date.fromisoformat(row["TIME_PERIOD"]),value))
    return rows


async def sync(con, today):
    await con.execute("""CREATE TABLE IF NOT EXISTS ecb_daily(
        currency text,day date,units_per_eur numeric NOT NULL,checked timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY(currency,day))""")
    latest = await con.fetchrow("SELECT max(day) AS day,max(checked) AS checked FROM ecb_daily")
    if latest["checked"] and latest["checked"] > datetime.now(UTC) - timedelta(hours=3):
        return
    start = latest["day"] - timedelta(days=7) if latest["day"] else (today.replace(day=1)-timedelta(days=1)).replace(day=1)
    rows = await asyncio.to_thread(reference_rows, start)
    if rows:
        await con.executemany("""INSERT INTO ecb_daily(currency,day,units_per_eur) VALUES($1,$2,$3)
            ON CONFLICT(currency,day) DO UPDATE SET units_per_eur=excluded.units_per_eur,checked=now()""",rows)
