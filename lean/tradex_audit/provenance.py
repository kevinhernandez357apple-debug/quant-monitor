"""Aggregated public provenance and member-only source inventories."""

from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
import hashlib, json
from .history import ROOT
from .paths import Prices
from quant_monitor.sources import ROOMS


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save():
    dest = Path("risultati/TRADEX-02")
    m = ROOT / "markets"
    market = Prices()
    coverage = {}
    sources = json.loads((m / "sources.json").read_text())
    for (provider, sym), parts in market.sets.items():
        first = min(int(a["ms"][0]) for a in parts)
        last = max(int(a["ms"][-1]) for a in parts)
        utc = lambda t: datetime.fromtimestamp(t / 1000, timezone.utc).isoformat()
        coverage[provider + "_" + sym] = dict(
            start_utc=utc(first),
            end_utc=utc(last),
            ticks=sum(len(a) for a in parts),
            days_missing="actual tick gaps tested on each signal path",
        )
    gold = ROOT.parent / "annaly/market"
    extra = [
        dict(file=p.name, sha256=sha(p))
        for p in sorted(gold.glob("2026-*.ticks"))
        if p.stem >= "2026-10"
    ]
    extra += [
        dict(file=p.name, sha256=sha(p))
        for p in sorted(gold.glob("Exness_XAUUSD_2026_1*.zip"))
        if p.name != "Exness_XAUUSD_2026_11.zip"
    ]
    media = json.loads((ROOT / "media/ocr.json").read_text())
    meta = Counter(x["room"] for x in media if x["status"] == 0)
    public = dict(
        coverage=coverage,
        histdata_sources=json.loads((m / "histdata.json").read_text()),
        exness_sources=sources,
        xau_source_files=extra,
        dates="Telegram dates are UTC. Dynamic expiry and join are in UTC; financing New York; Europe/Rome as a separate recap check. HistData ASCII nominal fixed UTC-5 independently tested against the ISO-Z Exness raw feed.",
        media=dict(
            ocr_by_room=dict(meta),
            visual_inventory=dict(
                TITAN={
                    "price_charts": 15,
                    "macro_calendar": 1,
                    "positioning_graphic": 1,
                },
                SNIPER={"price_charts": 13, "news": 1, "city_photo": 1},
                NINJA={"price_charts": 4},
                APEX={},
                AURUM={},
            ),
            assessment="36 native historical photos examined. Charts mark prices and hypothetical directions; none identifies simultaneous broker fills with actual quantities, complete exits, deposits or a full account history. Five current pins were referral promotions.",
        ),
        broker=dict(
            published="Bullwaves Standard STP states zero separate trading commissions. Individual account type, dated contract specs, execution feed, historic swaps and stop-out policies are unknown.",
            reference="https://bullwaves.com/helpcenter/what-is-a-standard-stp-account",
            assumptions="1 oz gold, 1000 base units FX, 0.01 BTC step; 5% margin; spreads from observed Exness or HistData; modeled market-order slippage and funding, no broker fills.",
        ),
        sources={
            "exness": "https://www.exness.com/tick-history/",
            "histdata": "https://www.histdata.com/f-a-q/data-files-detailed-specification/",
            "bullwaves_metals": "https://bullwaves.com/markets/metals",
        },
        snapshot_sha256={n: sha(ROOT / "storico" / (n + ".jsonl")) for n in ROOMS},
    )
    (dest / "fonti.json").write_text(
        json.dumps(public, indent=2, ensure_ascii=False) + "\n"
    )


if __name__ == "__main__":
    save()
