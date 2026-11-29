"""Independent Exness quote index. UTC timestamps and bid/ask come from the archived raw ZIP copies."""

from datetime import date, timedelta
from pathlib import Path
import json
import numpy as np

from lean.tradex_audit.independent import read_market, digest

SYMBOLS = ("XAUUSD", "BTCUSD", "EURUSD", "GBPUSD", "USDCAD")
ROOT = Path.home() / ".local/share/quant-monitor"
WORK = ROOT / "tradex-03" / "independent"


def build(work=WORK, state=ROOT):
    """Only the date range already acquired in TRADEX-02 is eligible."""
    work.mkdir(mode=0o700, parents=True, exist_ok=True)
    dates = {
        (date(2026, 10, 19) + timedelta(days=i)).isoformat()
        for i in range((date(2026, 11, 28) - date(2026, 10, 19)).days + 1)
    }
    inputs = {}
    for symbol in SYMBOLS:
        directory = state / (
            "annaly/market" if symbol == "XAUUSD" else "tradex-02/markets"
        )
        quotes, raw = read_market(symbol, dates, directory, "exness")
        if not len(quotes) or np.any(quotes["ms"][1:] < quotes["ms"][:-1]):
            raise ValueError("Empty or unordered source for " + symbol)
        out = work / (symbol + ".npy")
        np.save(out, quotes)
        inputs[symbol] = dict(
            raw=raw,
            ticks=len(quotes),
            first_ms=int(quotes["ms"][0]),
            last_ms=int(quotes["ms"][-1]),
            cache_sha256=digest(out),
        )
        print(symbol, len(quotes), flush=True)
    (work / "source-index.json").write_text(json.dumps(inputs, indent=2) + "\n")


class QuoteBook:
    def __init__(self, folder=WORK):
        self.raw = {s: np.load(folder / (s + ".npy"), mmap_mode="r") for s in SYMBOLS}
        self.times = {s: q["ms"] for s, q in self.raw.items()}

    def mark(self, symbol, side, t):
        stamps = self.times[symbol]
        i = int(stamps.searchsorted(t, side="right")) - 1
        if i < 0 or t - int(stamps[i]) > 60000:
            return None
        return float(self.raw[symbol]["bid" if side == 1 else "ask"][i])

    def recovery(self, p, terminal):
        start = p["entered"]
        stamps = self.times[p["symbol"]]
        if "uncertain_at" in p:
            halt = p["uncertain_at"]
        elif p["status"] == "gap_open":
            max_end = p.get("deadline", p["known"] + 14400000)
            a, b = stamps.searchsorted([start, max_end])
            ts = stamps[a:b]
            gaps = np.flatnonzero(np.diff(ts) > 60000)
            if not len(ts):
                raise ValueError("Admission without quote")
            halt = int(ts[gaps[0] if len(gaps) else -1]) + 60000
        else:
            halt = p.get("uncertain_at", max(start, terminal))
        i = int(stamps.searchsorted(halt))
        if i >= len(stamps) or int(stamps[i]) - halt >= 7 * 86400000:
            return None
        return int(stamps[i]), float(
            self.raw[p["symbol"]]["bid" if p["side"] == 1 else "ask"][i]
        )


if __name__ == "__main__":
    build()
