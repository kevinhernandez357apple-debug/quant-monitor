"""Disegno iniziale. Nessun accesso ai prezzi o a risultati di mercato."""

from datetime import datetime, timezone
from pathlib import Path
from lean.multiasset.design import atomic_create, digest
import json

DESIGN = {
    "study": "TELEGRAM-ANNALY-01",
    "scope": "Every accessible message in frozen census of 2026-09-03 through 2026-11-28. No private, VIP or deleted message inferred.",
    "clock": "Unedited posted text may be simulated from publication; latest visible edited content only from edit time. Distinguish this retrospective assumption from an actual prior capture. Reply updates effective only from own available timestamps.",
    "market": "Primary Exness public XAUUSD millisecond bid/ask with literal Z in tick file. Validate monotonic date/time and quote sides, no fabricated ticks. Source-specific indicative quotes. No market claim from channel screenshots.",
    "entry": "Only explicit numeric zone and protective stop. First ask (buy) or bid (sell) in inclusive zone after actionable time plus latency. An instruction without published expiry defaults experimentally to 4 hours entry and 24 hours holding; limited to observable data and session breaks. Market price must genuinely enter zone.",
    "plan": "One position. Split into equal tranches for explicit TP levels. In pip format TP1 interval 50–100, primary uses 50; sensitivity uses 100. Explicit 200 and 500 use one target each. Leave an explicitly open tranche unmanaged until stop, actionable instruction or time exit. No default automatic breakeven. Missing/unreadable updates are reported. Evaluate absolute-price targets directly when all required levels are explicit.",
    "risk": "Model only. Each eligible trade targets 0.5% of current liquidation equity at initial stop with global concurrent initial-risk budget 2%. Additional cap 3x equity in gross notional across trades, 1 oz quantity increments representing 0.01 of a 100 oz contract, fractional allocation across exits implemented using integer ounces. No claim about channel sizing. Cashflow 10000 plus zero or 500 at start of subsequent UTC months.",
    "frictions": {
        "base": {
            "latency_s": 5,
            "spread_multiplier": 1,
            "slippage_per_oz_side": 0.05,
            "commission_per_oz_side": 0.035,
            "funding_pa": 0.05,
        },
        "adverse": {
            "latency_s": 60,
            "spread_multiplier": 1.5,
            "slippage_per_oz_side": 0.20,
            "commission_per_oz_side": 0.07,
            "funding_pa": 0.08,
        },
    },
    "latency_control": "Hold base costs fixed and compare 5 to 60 and 300 seconds. Charge experimental overnight carry on absolute held notional per UTC rollover. Benchmark unlevered same-quote XAU PAC and USD cash with equal deposits.",
    "pip": "Use explicitly corroborated convention if available, model 0.10 USD per oz as primary regardless and 0.01 alternative. These are experimental definitions, not execution evidence. No independent pip win from multiple TPs in one position.",
    "claims": "Separate chronological availability, price reachability, actual broker execution. Supported only for specified accessible assertion on a specified feed. Map only unambiguous links; exclude an unknown original version. For claimed result by time t test attainable bid/ask after actionable entry by t, before a stop where the claim requires same live position. Unknown timing, orphaned claims and ambiguous links remain unverifiable.",
    "coverage": "Outside feed coverage stays indeterminate. Holes >15 minutes during a position or pending entry flag price-order uncertainty; closed-session gaps also reported and not bridged as if a fill. Keep model replay and verified subset separate.",
    "reconstruction": "Three independent long/short H1 hypotheses. Compute last completed H1 then act at next available hour. (1) close crosses SMA20 vs SMA100 trend crossover; (2) first breakout of preceding 20 closed H1 highs/lows, only when state changes side; (3) mean reversion first crossing previous 20 H1 mean +/-2 sample std. Use net risk 1 ATR14 stop, 2 ATR reward, max 24h, actual quote sides and base/adverse. Train Sep-Oct; freeze before Nov testing; report both unexplained channel events and extra algorithm alerts in Nov using one-to-one same-side matching within +/-60 minutes, chronological split fixed, real trader strategy unknown.",
    "sources": [
        "https://www.exness.com/tick-history/",
        "https://doi.org/10.1111/j.1540-6261.1992.tb04681.x",
        "Ernest Chan, Algorithmic Trading (2013), chapters 2–3 and 6; simple price-based hypotheses not an attribution to this channel.",
    ],
}
if __name__ == "__main__":
    import sys

    path = Path(sys.argv[1])
    a = {"registered_utc": datetime.now(timezone.utc).isoformat(), "protocol": DESIGN}
    a["sha256"] = digest(a)
    atomic_create(path, (json.dumps(a, ensure_ascii=False, indent=2) + "\n").encode())
