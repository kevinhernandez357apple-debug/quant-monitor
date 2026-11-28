"""Preregistrazione immutabile della campagna MULTI-01. Non legge prezzi o risultati."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile

ASSETS = ("GLOBAL", "SP500", "NASDAQ100", "BTC", "ETH", "GOLD_ETC", "EURUSD")
INPUT = Path.home() / ".local/share/quant-monitor/multiasset/daily"
OUT = INPUT.parent / "campaign-01"
METHODS = {
    "sma": ({"fast": 1, "slow": 200}, {"fast": 50, "slow": 200}),
    "momentum": ({"lookback": 126}, {"lookback": 252}),
    "breakout": ({"enter": 55, "exit": 20}, {"enter": 100, "exit": 50}),
    "reversion": ({"window": 10, "sigma": 1.5}, {"window": 20, "sigma": 2.0}),
    "vol_budget": ({"window": 21, "annual_target": 0.12}, {"window": 63, "annual_target": 0.18}),
    "ema_cross": ({"fast": 16, "slow": 64}, {"fast": 32, "slow": 128}),
}

PROTOCOL = {
    "version": "MULTI-01-1", "assets": list(ASSETS),
    "currency": "USD", "initial": 10000, "contribution": 500,
    "windows": {"train": ["2019-01-01", "2022-12-31"], "holdout": ["2023-01-01", "2025-12-31"],
                "full": ["2019-01-01", "2025-12-31"]},
    "cashflows": "All accounts credited on calendar day one from month two in each restarted window. Initial 10000 at first date.",
    "execution": "Asset-native daily close, signal on an earlier native close. Market-specific first eligible close after deposit. Fractional, unlevered fully funded long/flat. Fourteen decimal precision in calculations by float64. No borrow.",
    "signal": "Targets based on each native daily price history available before the execution close, indicators initialized in prehistory. Reallocate when approved target changes or a new contribution needs placement. No forced cash interest.",
    "target": "Clamp to 0..1 and optional cap; optional confirmation delay counts consecutive native closes with identical proposed weight. Optional band suppresses a rebalance below the specified absolute weight gap.",
    "valuation": "End of each calendar day at latest native close. First/last event coverage checked. Liquidation value net of closing cost. Interest/exposure drag on EUR only in stress, calendar day count /365.25. Adjusted ETF units model fund dividends reinvested before investor taxes; no double TER.",
    "fees": {
        "base": {"GLOBAL":[3,1], "SP500":[2,1], "NASDAQ100":[3,1], "GOLD_ETC":[8,4],
                 "BTC":[85,0], "ETH":[85,0], "EURUSD":[1,2]},
        "stress": {"GLOBAL":[6,2], "SP500":[4,2], "NASDAQ100":[6,2], "GOLD_ETC":[16,8],
                   "BTC":[125,0], "ETH":[125,0], "EURUSD":[2,4]},
    },
    "fee_units": "One-way variable all-in bps plus flat USD per order. Illustrative retail spread, slippage and commission; both PAC use their own instrument tariff. Spot crypto base 80 bp taker plus 5 bp friction.",
    "fx_long_daily_drag_apr": {"base": 0.0, "stress": 0.02},
    "fx_scope": "Unlevered fully-funded EUR cash vs non-interest-bearing USD. Stress charges EUR exposure an adverse 2% pa. No carried CFD, leverage, financing credit, tax or yield on cash.",
    "risk": "Maximum close-to-close drawdown of time-weighted net liquidation NAV indexed to 1 before initial costs; calendar days include crypto weekends.",
    "holdout": "Reset portfolio and all flows in each window, warm signals with prior history. Historical fixed validation, not prospective. Follow-up selection from train only, holdout reused for batch reports.",
    "flag": "Terminal wealth above both PAC (USD tolerance 1e-6), separately train, holdout and full. Annual superiority means annual TWR beats both each complete year. Risk test peak-to-trough daily TWR drawdown <=35%.",
    "metrics": "Annual TWR (external flows at start of calendar day); train/holdout/full separately restarted. Sharpe annualized from calendar returns, rf zero; market-specific nontrading days unchanged.",
    "sources": {"sma": "https://mebfaber.com/timing-model/", "momentum": "https://doi.org/10.1016/j.jfineco.2011.11.003",
                "breakout": "https://doi.org/10.1111/j.1540-6261.1992.tb04681.x", "vol_budget": "https://www.nber.org/papers/w22208",
                "ema_cross": "Carver (2023), Advanced Futures Trading Strategies, strategies 5–9",
                "reversion": "Carver (2023), Advanced Futures Trading Strategies, strategies 26–27",
                "drawdown": "Research control on path-dependent risk, not a published alpha",
                "consensus": "Carver (2023), Advanced Futures Trading Strategies, strategy 9; research adaptation"},
    "cost_sources": ["https://www.kraken.com/pro/fees", "https://www.interactivebrokers.com/en/pricing/commissions-spot-currencies.php",
                     "https://www.interactivebrokers.com/en/pricing/commissions-stocks.php"],
    "asset_selection": "Seven preselected instruments/lines. EURUSD a separate spot currency experiment. For GLOBAL the two benchmarks are identical.",
}


def utc():
    return datetime.now(timezone.utc).isoformat()


def digest(obj):
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def atomic_create(path, data):
    """Publish only a complete object, with first-writer-wins semantics."""
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
            os.link(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def initial():
    configs = []
    for asset_index, asset in enumerate(ASSETS):
        for method, pairs in METHODS.items():
            for variant, params in enumerate(pairs, 1):
                configs.append({"id": f"{asset}-{method}-{variant}", "asset": asset, "method": method, "params": dict(params)})
        configs.append({"id": f"{asset}-drawdown-1", "asset": asset, "method": "drawdown",
                        "params": {"window": 126, "off": 0.15, "on": 0.05}})
        if asset_index < 5:
            configs.append({"id": f"{asset}-consensus-1", "asset": asset, "method": "consensus",
                            "params": {"short": 63, "mid": 126, "long": 252}})
    by_asset = [[c for c in configs if c["asset"] == a] for a in ASSETS]
    mixed = [rows[i] for i in range(max(map(len, by_asset))) for rows in by_asset if i < len(rows)]
    for i, c in enumerate(mixed):
        c["batch"] = 1 + i // 12
    assert len(mixed) == len({c["id"] for c in mixed}) == 96
    return mixed


def freeze(path, configs, protocol=None, extra=None):
    path = Path(path)
    payload = {"configs": configs, "protocol": PROTOCOL if protocol is None else protocol, "extra": {} if extra is None else extra}
    if not configs or len({c["id"] for c in configs}) != len(configs):
        raise ValueError("Configurazioni vuote o alias duplicati")
    obj = {**payload, "registered_utc": utc()}
    obj["sha256"] = digest(obj)
    try:
        atomic_create(path, (json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode())
    except FileExistsError:
        obj = read_design(path)
        if any(obj[k] != v for k, v in payload.items()):
            raise ValueError(f"Preregistrazione già occupata: {path.name}")
    return obj


def read_design(path):
    obj = json.loads(Path(path).read_text())
    if digest({k: v for k, v in obj.items() if k != "sha256"}) != obj["sha256"]:
        raise ValueError("Preregistrazione alterata")
    return obj


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=OUT / "prereg/initial-96.json")
    args = p.parse_args()
    result = freeze(args.out, initial())
    print(result["registered_utc"], result["sha256"], len(result["configs"]))
