"""USD-denominated rollover per 100,000 EUR, published by OANDA division 13 group 1."""

import gzip
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

STATE = Path.home() / ".local/share/quant-monitor"
LOCAL = STATE / "multi04/margin"
OUT = Path(__file__).resolve().parents[2] / "risultati/MULTI-04/margine"
URL = "https://labs-api.oanda.com/v1/financing-rates"
FIRST = date(2025, 12, 1)
END = date(2026, 11, 13)
NY = ZoneInfo("America/New_York")


def sha(blob):
    return sha256(blob).hexdigest()


def save(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    blob = (
        doc
        if isinstance(doc, bytes)
        else (
            json.dumps(
                doc, indent=2, allow_nan=False, ensure_ascii=False, sort_keys=True
            )
            + "\n"
        ).encode()
    )
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(blob)
        temp = f.name
    os.replace(temp, path)


def get(d):
    path = LOCAL / "bvi" / f"{d}.json"
    rec = path.with_suffix(".receipt")
    u = (
        URL
        + "?"
        + urlencode(
            {"divisionId": 13, "tradingGroupId": 1, "time": f"{d}T12:00:00.000Z"}
        )
    )
    if rec.exists():
        blob = path.read_bytes()
        meta = json.loads(rec.read_bytes())
        if sha(blob) != meta["sha256"] or u != meta["url"]:
            raise ValueError(d)
    else:
        blob = None
        for i in range(3):
            try:
                with urlopen(
                    Request(u, headers={"Accept-Encoding": "gzip"}), timeout=14
                ) as f:
                    blob = f.read()
                    if f.headers.get("Content-Encoding") == "gzip":
                        blob = gzip.decompress(blob)
                break
            except (OSError, HTTPError) as e:
                if i == 2 or (
                    isinstance(e, HTTPError) and e.code not in [429, 502, 503, 504]
                ):
                    raise
                time.sleep(i + 1)
        meta = {
            "url": u,
            "sha256": sha(blob),
            "retrieved": datetime.now(timezone.utc).isoformat(),
        }
        save(path, blob)
        save(rec, meta)
    reply = json.loads(blob)
    cut = datetime.fromisoformat(reply["timestamp"]).astimezone(NY)
    if (
        str(reply["divisionId"]) != "13"
        or str(reply["tradingGroupId"]) != "1"
        or cut.date() != d
        or (cut.hour, cut.minute) != (17, 0)
    ):
        raise ValueError(d)
    rows = [r for r in reply["financingRates"] if r["instrument"] == "EUR/USD"]
    if (
        len(rows) != 1
        or rows[0]["currency"] != "USD"
        or rows[0]["units"] != 100000
        or rows[0]["days"] < 0
    ):
        raise ValueError((d, rows))
    r = rows[0]
    return {
        "day": str(d),
        "cut": int(cut.timestamp()),
        "long": float(r["longCharge"]),
        "short": float(r["shortCharge"]),
        "days": r["days"],
    }, meta


def main():
    days = [
        FIRST + timedelta(days=i)
        for i in range((END - FIRST).days + 1)
        if (FIRST + timedelta(days=i)).weekday() < 5
    ]
    with ThreadPoolExecutor(2) as workers:
        all_rows = list(workers.map(get, days))
    rows, meta = zip(*all_rows)
    p = LOCAL / "eurusd-financing.json"
    save(p, rows)
    save(
        OUT / "finanziamento-eurusd.json",
        {
            "first": str(FIRST),
            "last": str(END),
            "weekdays": len(days),
            "source": "OANDA Global Markets Ltd, USD per 100,000 EUR, signed cash amount including settlement days at New York 17:00",
            "calendar_source": "https://www.oanda.com/bvi-en/cfds/financing-costs/",
            "output_sha256": sha(p.read_bytes()),
            "positive_settlement_days": sum(r["days"] > 0 for r in rows),
            "receipts": meta,
        },
    )
    print(len(rows), "signed archived weekday financing records")


if __name__ == "__main__":
    main()
