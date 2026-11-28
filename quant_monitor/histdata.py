"""Public monthly HistData bid archives. Source times are fixed EST, including summer."""
import asyncio
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
import hashlib
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from io import BytesIO
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPCookieProcessor, Request
from zipfile import ZipFile

EST = timezone(timedelta(hours=-5))
SITE = "https://www.histdata.com"


class DownloadForm(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.fields = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            self.active = attrs.get("action") == "/get.php"
        if self.active and tag == "input" and attrs.get("type") == "hidden":
            self.fields[attrs["name"]] = attrs["value"]

    def handle_endtag(self, tag):
        if tag == "form":
            self.active = False


def monthly_file(symbol, month):
    url = f"{SITE}/download-free-forex-historical-data/?/ascii/1-minute-bar-quotes/{symbol.lower()}/{month:%Y/%m}"
    client = build_opener(HTTPCookieProcessor(CookieJar()))
    form = DownloadForm()
    with client.open(url, timeout=12) as response:
        form.feed(response.read(1_000_000).decode())
    expected = dict(platform="ASCII", timeframe="M1", fxpair=symbol, datemonth=month.strftime("%Y%m"))
    if any(form.fields.get(k) != v for k,v in expected.items()) or not form.fields.get("tk"):
        raise ValueError("Archivio mensile non pubblicato")
    request = Request(SITE + "/get.php", urlencode(form.fields).encode(), headers={"Referer": url})
    with client.open(request, timeout=20) as response:
        blob = response.read(8_000_001)
    if len(blob) > 8_000_000:
        raise ValueError("Archivio troppo grande")
    with ZipFile(BytesIO(blob)) as archive:
        member = archive.getinfo(f"DAT_ASCII_{symbol}_M1_{month:%Y%m}.csv")
        if member.file_size > 8_000_000:
            raise ValueError("CSV troppo grande")
        payload = archive.read(member)
    return url, hashlib.sha256(payload).hexdigest(), payload


def bid_rows(symbol, month, payload):
    minutes = {}
    conflicts = set()
    for line in payload.decode("ascii").splitlines():
        stamp, op, high, low, close, _ = line.split(";")
        stamp = datetime.strptime(stamp, "%Y%m%d %H%M%S").replace(tzinfo=EST)
        values = [Decimal(v) for v in (op, high, low, close)]
        op, high, low, close = values
        if (stamp.year != month.year or stamp.month != month.month or stamp.second or
                not all(v.is_finite() for v in values)
                or not (0 < low <= min(op,close) <= max(op,close) <= high)):
            raise ValueError("Dati M1 HistData incoerenti")
        if stamp in minutes and minutes[stamp] != values:
            conflicts.add(stamp)
        minutes[stamp] = values
    rows = [(symbol, stamp.astimezone(UTC), *minutes[stamp]) for stamp in sorted(minutes)
            if stamp not in conflicts]
    if not rows:
        raise ValueError("Archivio HistData vuoto")
    return rows, len(conflicts)


async def sync(rooms, today):
    current = today.replace(day=1)
    prior = (current - timedelta(days=1)).replace(day=1)
    pending = {}
    for con in rooms.values():
        for month in (current, prior):
            keys = await con.fetch("""SELECT i.symbol FROM instruments i LEFT JOIN histdata_files f
                ON f.symbol=i.symbol AND f.month=$1 WHERE f.checked IS NULL OR
                (f.checked < ($1::date + interval '1 month 7 days') AND f.checked<now()-interval '1 day')""", month)
            for row in keys:
                pending.setdefault((row["symbol"],month), []).append(con)
    for (symbol, month), destinations in sorted(pending.items(), key=lambda k:(k[0][0]!='XAUUSD',k[0][0],-k[0][1].toordinal())):
        try:
            url, sha, payload = await asyncio.to_thread(monthly_file, symbol, month)
            rows, conflicts = await asyncio.to_thread(bid_rows, symbol, month, payload)
        except Exception as exc:
            print("HistData",symbol,month,type(exc).__name__,flush=True)
            if getattr(exc,"code",0) == 429:
                raise
            continue
        start = datetime(month.year,month.month,1,tzinfo=EST)
        end = (start+timedelta(days=32)).replace(day=1)
        for con in destinations:
            async with con.transaction():
                old = await con.fetchrow("SELECT bars,sha256 FROM histdata_files WHERE symbol=$1 AND month=$2",
                                         symbol,month)
                if old and len(rows) < old["bars"]:
                    continue
                if not old or old["sha256"] != sha:
                    await con.execute("DELETE FROM histdata_bid WHERE symbol=$1 AND at>=$2 AND at<$3",symbol,start,end)
                    await con.copy_records_to_table("histdata_bid", records=rows)
                await con.execute("""INSERT INTO histdata_files(symbol,month,url,sha256,bars,conflicting_minutes)
                    VALUES($1,$2,$3,$4,$5,$6) ON CONFLICT(symbol,month) DO UPDATE SET
                    url=excluded.url,sha256=excluded.sha256,bars=excluded.bars,
                    conflicting_minutes=excluded.conflicting_minutes,checked=now()""",
                                  symbol,month,url,sha,len(rows),conflicts)
        print("HistData",symbol,month,len(rows),flush=True)
        await asyncio.sleep(0.4)
