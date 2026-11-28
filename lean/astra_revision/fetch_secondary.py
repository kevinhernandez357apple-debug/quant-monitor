"""Keep secondary market data private. Refuse to overwrite the historical raw snapshot."""

from datetime import datetime, timezone
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen
import json
from .design import ROOT, save, sha


def fetch(root):
    root.mkdir(mode=0o700, exist_ok=True)
    rows = []
    for sym in ("VT", "4GLD.DE", "EURUSD=X"):
        params = urlencode(
            dict(
                period1=1546300800,
                period2=1767312000,
                interval="1d",
                events="div,splits",
            )
        )
        url = (
            "https://query1.finance.yahoo.com/v8/finance/chart/"
            + quote(sym)
            + "?"
            + params
        )
        file = root / (sym + ".json")
        if not file.exists():
            with urlopen(
                Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=45
            ) as res:
                raw = res.read()
            j = json.loads(raw)["chart"]["result"][0]
            if len(j["timestamp"]) < 1500:
                raise ValueError("insufficient coverage")
            with file.open("xb") as out:
                out.write(raw)
        j = json.loads(file.read_bytes())["chart"]["result"][0]
        m = j["meta"]
        rows.append(
            dict(
                asset=sym,
                url=url,
                sha256=sha(file),
                currency=m["currency"],
                timezone=m["exchangeTimezoneName"],
                exchange=m["exchangeName"],
                market_data_points=len(j["timestamp"]),
            )
        )
    save(
        root / "receipt.json",
        dict(checked_utc=datetime.now(timezone.utc).isoformat(), sources=rows),
    )


if __name__ == "__main__":
    fetch(ROOT / "astra-secondary")
