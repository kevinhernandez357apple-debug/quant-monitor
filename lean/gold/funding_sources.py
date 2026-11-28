"""Quote pubbliche del calendario BVI mostrato dal widget OANDA Global Markets, senza account."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date, datetime, time, timedelta, timezone
import gzip
import hashlib
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import time as timer
from zoneinfo import ZoneInfo

from .attribution import write_atomic

URL = "https://labs-api.oanda.com/v1/financing-rates"
SOURCE = "https://www.oanda.com/bvi-en/cfds/financing-costs/"
NY = ZoneInfo("America/New_York")


def quote(day):
    query = urlencode({"divisionId": 13, "tradingGroupId": 1, "time": f"{day}T12:00:00.000Z"})
    req = Request(URL + "?" + query, headers={"Accept-Encoding": "gzip"})
    for attempt in range(3):
        try:
            with urlopen(req, timeout=18) as reply:
                raw = reply.read()
                if reply.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                result = json.loads(raw)
                break
        except HTTPError as exc:
            if exc.code not in (429, 502, 503, 504) or attempt == 2:
                raise
            timer.sleep(min(30., float(exc.headers.get("Retry-After", 1+attempt))))
        except (TimeoutError, URLError):
            if attempt == 2:
                raise
            timer.sleep(1+attempt)
    items = [item for item in result["financingRates"] if item["instrument"] == "XAU/USD"]
    if len(items) != 1 or str(result["divisionId"]) != "13" or str(result["tradingGroupId"]) != "1":
        raise ValueError(f"Scope del tasso non verificato per {day}")
    item = items[0]
    official = datetime.fromisoformat(result["timestamp"].replace("Z","+00:00"))
    local = official.astimezone(NY)
    if local.date() != day or local.hour != 17 or local.minute != 0 or local.second != 0:
        raise ValueError(f"Data effettiva {local} diversa da {day}")
    if item["currency"] != "USD" or item["units"] != 10:
        raise ValueError(f"Unità diverse a {day}")
    return dict(date=day.isoformat(), official_time_utc=official.isoformat(), cutoff_ny=local.strftime("%H:%M"),
                long_rate_fraction=item["longRate"], short_rate_fraction=item["shortRate"],
                long_daily_usd_10oz=item["longCharge"], short_daily_usd_10oz=item["shortCharge"],
                days=item["days"], units_oz=item["units"], response_sha256=hashlib.sha256(raw).hexdigest())


def main(start, end, dest):
    if start > end or datetime.combine(end, time(17), NY) >= datetime.now(timezone.utc):
        raise ValueError("Servono date già finalizzate al cutoff di New York")
    p = [start + timedelta(days=i) for i in range((end-start).days+1)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(quote, p))
    dest.mkdir(exist_ok=True, parents=True)
    target = dest / "oanda-bvi-xauusd.csv"
    def write(f):
        w = csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    write_atomic(target, write)
    manifest = dict(source=SOURCE, public_widget_api=URL, division_id=13, trading_group_id=1,
                    first=rows[0]["date"], last=rows[-1]["date"], calendar_days=len(rows),
                    positive_settlement_days=sum(v["days"]>0 for v in rows),
                    cutoff_new_york=sorted({v["cutoff_ny"] for v in rows}),
                    field_note="Tassi annuali firmati in frazione, negativo a debito. days = giorni di regolamento. Importi del widget in USD per 10 once. Ogni digest è quello del JSON ufficiale della singola data, decodificato dall'eventuale gzip.",
                    collected_utc=datetime.now(timezone.utc).isoformat(),
                    csv_sha256=hashlib.sha256(target.read_bytes()).hexdigest())
    write_atomic(dest/"oanda-bvi-manifest.json", lambda f:json.dump(manifest,f,ensure_ascii=False,indent=2))
    print(json.dumps(manifest,ensure_ascii=False))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("start",type=date.fromisoformat)
    cli.add_argument("end",type=date.fromisoformat)
    cli.add_argument("destination",type=Path)
    args=cli.parse_args()
    main(args.start,args.end,args.destination)
