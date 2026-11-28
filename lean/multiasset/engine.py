"""Backtest spot a chiusura successiva della campagna MULTI-01, senza collegamenti a broker."""
import argparse
from bisect import bisect_left
from calendar import monthrange
import csv
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from . import design


def file_sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass
class Series:
    dates: list
    prices: np.ndarray


def load_series(path, cutoff=None):
    dates, prices = [], []
    with path.open(newline="", encoding="utf-8-sig") as fp:
        for row in csv.DictReader(fp):
            d = date.fromisoformat(row["date"])
            if cutoff and d > cutoff:
                break
            price = float(row["close"])
            if (dates and d <= dates[-1]) or not math.isfinite(price) or price <= 0:
                raise ValueError(f"Quotazione duplicata, fuori sequenza o non valida: {path.name} {d}")
            dates.append(d)
            prices.append(price)
    if len(dates) <= 252:
        raise ValueError(f"Storico insufficiente: {path.name}")
    return Series(dates, np.asarray(prices, dtype=float))


def lag_mean(x, n):
    answer = np.full(len(x), np.nan)
    if len(x) >= n:
        sums = np.r_[0.0, np.cumsum(x)]
        answer[n - 1:] = (sums[n:] - sums[:-n]) / n
    return answer


def ema(x, n):
    answer = np.empty(len(x))
    alpha = 2 / (n + 1)
    level = x[0]
    for i, value in enumerate(x):
        level += alpha * (value - level)
        answer[i] = level
    return answer


def raw_targets(prices, method, p, crypto=False):
    """Index i uses only closes at or before i. The simulation executes index i-1."""
    x = np.asarray(prices, dtype=float)
    result = np.zeros(len(x))
    if method in ("sma", "ema_cross"):
        average = lag_mean if method == "sma" else ema
        a, b = average(x, p["fast"]), average(x, p["slow"])
        result = (a > b).astype(float)
        result[:p["slow"] - 1] = 0
    elif method == "momentum":
        n = p["lookback"]
        result[n:] = x[n:] > x[:-n]
    elif method == "consensus":
        for n in (p["short"], p["mid"], p["long"]):
            result[n:] += (x[n:] > x[:-n]) / 3
        result[:p["long"]] = 0
    elif method == "breakout":
        enter, exit_n = p["enter"], p["exit"]
        state = 0
        for i in range(max(enter, exit_n), len(x)):
            if x[i] > np.max(x[i - enter:i]):
                state = 1
            elif x[i] < np.min(x[i - exit_n:i]):
                state = 0
            result[i] = state
    elif method == "reversion":
        n = p["window"]
        state = 0
        for i in range(n, len(x)):
            prior = x[i - n:i]
            mean, sd = prior.mean(), prior.std(ddof=1)
            if sd > 0 and x[i] < mean - p["sigma"] * sd:
                state = 1
            elif x[i] >= mean:
                state = 0
            result[i] = state
    elif method == "vol_budget":
        n = p["window"]
        log_changes = np.diff(np.log(x))
        annualizer = math.sqrt(365.25 if crypto else 252)
        if len(log_changes) >= n:
            blocks = np.lib.stride_tricks.sliding_window_view(log_changes, n)
            vol = blocks.std(axis=1, ddof=1) * annualizer
            # Four investable steps limit the amount of trading on small changes.
            ratio = np.minimum(1, p["annual_target"] / np.maximum(vol, 1e-12))
            result[n:] = np.floor(4 * ratio + 1e-12) / 4
    elif method == "drawdown":
        state, n = 1, p["window"]
        for i in range(n - 1, len(x)):
            drop = 1 - x[i] / max(x[i - n + 1:i + 1])
            if drop >= p["off"]:
                state = 0
            elif drop <= p["on"]:
                state = 1
            result[i] = state
    elif method == "passive":
        result.fill(1)
    else:
        raise ValueError(f"Metodo sconosciuto: {method}")
    return result


def targets(series, config):
    w = raw_targets(series.prices, config["method"], config["params"], config["asset"] in ("BTC", "ETH"))
    cap = float(config.get("weight_cap", 1))
    count = config.get("confirm_days", 1)
    band = float(config.get("rebalance_band", 0))
    if not 0 < cap <= 1 or not isinstance(count, int) or count < 1 or not 0 <= band < 1:
        raise ValueError("Limite, conferma o banda fuori intervallo")
    w = np.minimum(w, cap)
    if count == 1:
        return w
    pending, streak, accepted = None, 0, 0.0
    for i, value in enumerate(w):
        if value != pending:
            pending, streak = value, 0
        streak += 1
        if streak >= count:
            accepted = value
        w[i] = accepted
    return w


@dataclass
class Account:
    cash: float
    units: float = 0.0
    fees: float = 0.0
    orders: int = 0
    turnover: float = 0.0
    carry: float = 0.0

    def liquidation(self, price, fee, flat):
        marked = self.units * price
        return self.cash + max(0, marked * (1 - fee) - flat) if marked > 0 else self.cash

    def rebalance(self, price, weight, fee, flat, band):
        marked = self.units * price
        value = self.cash + marked
        if value <= flat or abs(weight - marked / value) + 1e-12 < band:
            return False
        # The final weight refers to marked NAV after paying the actual fee.
        difference = weight * (value - flat) - marked
        direction = 1 if difference > 0 else -1
        notional = abs(difference / (1 + direction * weight * fee))
        if direction == 1:
            notional = min(notional, max(0, self.cash - flat) / (1 + fee))
        else:
            notional = min(notional, marked)
        if notional <= max(1e-7, flat):
            return False
        cost = flat + fee * notional
        self.cash -= direction * notional + cost
        self.units += direction * notional / price
        if self.cash < -1e-7 or self.units * price < -1e-7:
            raise ArithmeticError("Conto spot con cassa o posizione negativa")
        self.cash = max(0.0, self.cash)
        self.units = max(0.0, self.units)
        if self.units * price < 1e-9:
            self.units = 0.0
        self.orders += 1
        self.fees += cost
        self.turnover += notional
        return True


def simulate(series, weights, start, end, tariff, initial, contribution, band=0, holding_apr=0):
    """The valuation calendar includes all dates; no fills on days without a source observation."""
    index = bisect_left(series.dates, start)
    if index < 252 or end < start:
        raise ValueError("Campione senza warm-up di 252 sedute o intervallo invertito")
    stop = bisect_left(series.dates, end + timedelta(days=1))
    if index >= stop or (series.dates[index] - start).days > 7 or (end - series.dates[stop - 1]).days > 7:
        raise ValueError(f"La serie non copre l’intervallo richiesto {start}..{end}")
    gaps = [(b - a).days for a, b in zip(series.dates[index - 1:stop - 1], series.dates[index:stop])]
    if max(gaps) > 14:
        raise ValueError("Lacuna superiore a due settimane")
    fee, flat = tariff[0] / 10000, tariff[1]
    wallet = Account(float(initial))
    nav, index_nav, peak, max_dd = float(initial), 1., 1., 0.
    annual_start = 1.
    prev_target = None
    price = series.prices[index - 1]
    pending_flow = True
    flows = float(initial)
    returns, exposure, annual, monthly = [], 0.0, {}, {}
    d = start
    while d <= end:
        flow = contribution if d.day == 1 and d > start else 0.0
        if flow:
            wallet.cash += flow
            flows += flow
            pending_flow = True
        if holding_apr and wallet.units > 0:
            charged_units = wallet.units * holding_apr / 365.25
            wallet.units -= charged_units
            wallet.carry += charged_units * price
        if index < stop and d == series.dates[index]:
            requested = weights[index - 1]
            price = series.prices[index]
            if pending_flow or requested != prev_target:
                # If the band suppresses an intended change, recheck on the next quote.
                applied = wallet.rebalance(price, requested, fee, flat, band)
                gross = wallet.cash + wallet.units * price
                current_weight = wallet.units * price / gross
                if applied or abs(requested - current_weight) < 1e-9 or band == 0:
                    prev_target = requested
                    pending_flow = False
            index += 1
        value = wallet.liquidation(price, fee, flat)
        daily = value / (nav + flow) - 1
        index_nav *= 1 + daily
        nav = value
        peak = max(peak, index_nav)
        max_dd = max(max_dd, 1 - index_nav / peak)
        returns.append(daily)
        exposure += wallet.units * price / (wallet.cash + wallet.units * price)
        if d.day == monthrange(d.year, d.month)[1] or d == end:
            monthly[d.isoformat()] = round(nav, 6)
        if (d.month, d.day) == (12, 31) or d == end:
            annual[str(d.year)] = index_nav / annual_start - 1
            annual_start = index_nav
        d += timedelta(days=1)
    vol = float(np.std(returns, ddof=1)) if len(returns) > 1 else 0
    return dict(end_nav=float(nav), initial=initial, deposited=flows, years=annual, twr=index_nav - 1,
                cagr=index_nav ** (365.25 / len(returns)) - 1, max_dd=max_dd, orders=wallet.orders,
                fees=wallet.fees, closing_reserve=wallet.cash + wallet.units * price - nav,
                carry=wallet.carry, turnover=wallet.turnover, mean_exposure=exposure / len(returns),
                sharpe=float(np.mean(returns) / vol * math.sqrt(365.25)) if vol > 1e-14 else None,
                monthly_nav=monthly)


def comparison(strategy, own, global_pac, start, end):
    complete = [str(year) for year in range(start.year, end.year + 1)
                if start <= date(year, 1, 1) and date(year, 12, 31) <= end]
    wins = [year for year in complete if strategy["years"][year] > max(own["years"][year], global_pac["years"][year]) + 1e-12]
    own_diff = strategy["end_nav"] - own["end_nav"]
    global_diff = strategy["end_nav"] - global_pac["end_nav"]
    return {"strategy": strategy, "own": own, "global": global_pac, "delta_own": float(own_diff),
            "delta_global": float(global_diff), "beats_both": bool(min(own_diff, global_diff) > 1e-6),
            "complete_years": complete, "annual_wins_both": wins,
            "annual_and_risk": bool(complete and wins == complete and strategy["max_dd"] <= .35)}


def execute(plan, batch, data, out):
    started = design.utc()
    doc = design.read_design(plan)
    protocol = doc["protocol"]
    configs = [c for c in doc["configs"] if c["batch"] == batch]
    if not configs:
        raise ValueError(f"Lotto {batch} vuoto")
    assets = sorted({c["asset"] for c in configs} | {"GLOBAL"})
    paths = {a: data / f"{a}.csv" for a in assets}
    fingerprints = {a: file_sha(p) for a, p in paths.items()}
    version = {name: file_sha(Path(__file__).with_name(name)) for name in ("engine.py", "design.py")}
    key = design.digest({"plan": doc["sha256"], "inputs": fingerprints, "versions": version, "batch": batch})
    dest = out / "batches" / f"{batch:03d}.json"
    if dest.exists():
        return verify_existing(dest, key)
    def selection_windows(asset):
        window_cfg = protocol.get("asset_windows", {}).get(asset, protocol["windows"])
        parsed = {w: tuple(map(date.fromisoformat, ds)) for w, ds in window_cfg.items()}
        if set(parsed) != {"train", "holdout", "full"} or any(len(v) != 2 or v[0] > v[1] for v in parsed.values()):
            raise ValueError("Finestre train/holdout/full non valide")
        return parsed

    # The hash covers the whole vintage. Price and signal calculations see only the time interval under test.
    cutoff = max(stop for a in assets for _, stop in selection_windows(a).values())
    series = {a: load_series(p, cutoff=cutoff) for a, p in paths.items()}

    def account(a, w, tariff, days, band=0.0):
        holding_apr = protocol.get("holding_cost_apr", {}).get(a, {}).get(tariff, 0.0)
        if a == "EURUSD":
            holding_apr += protocol["fx_long_daily_drag_apr"][tariff]
        return simulate(series[a], w, *days, protocol["fees"][tariff][a], protocol["initial"],
                        protocol["contribution"], band, holding_apr)

    @lru_cache(maxsize=None)
    def passive(a, tariff, days):
        return account(a, np.ones(len(series[a].prices)), tariff, days)

    records = []
    for config in configs:
        a = config["asset"]
        s = series[a]
        windows = selection_windows(a)
        w = targets(s, config)
        # Two cutoff invariance checks. Truncated histories must reproduce every earlier decision.
        for fraction in (.5, .8):
            size = int(len(s.dates) * fraction)
            partial = targets(Series(s.dates[:size], s.prices[:size]), config)
            if not np.array_equal(partial, w[:size]):
                raise ArithmeticError("Le decisioni cambiano troncando la serie storica")
        scenarios = {}
        for tariff in protocol["fees"]:
            facts = {}
            for name, days in windows.items():
                strategy = account(a, w, tariff, days, float(config.get("rebalance_band", 0)))
                facts[name] = comparison(strategy, passive(a, tariff, days), passive("GLOBAL", tariff, days), *days)
            scenarios[tariff] = facts
        records.append({**config, "windows": {k: [d.isoformat() for d in days] for k, days in windows.items()}, "scenarios": scenarios})
    if fingerprints != {a: file_sha(p) for a, p in paths.items()}:
        raise ValueError("Un input è cambiato durante il lotto")
    result = {"batch": batch, "run_key": key, "design_sha256": doc["sha256"],
              "input_sha256": fingerprints, "source_sha256": version, "started_utc": started,
              "finished_utc": design.utc(), "configs": records}
    result["sha256"] = design.digest(result)
    raw = (json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()
    try:
        design.atomic_create(dest, raw)
    except FileExistsError:
        return verify_existing(dest, key)
    return result


def verify_existing(dest, key):
    existing = json.loads(dest.read_text())
    if existing["run_key"] != key or design.digest({k: v for k, v in existing.items() if k != "sha256"}) != existing["sha256"]:
        raise ValueError(f"Lotto già occupato, diverso o alterato: {dest}")
    return existing


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--design", type=Path, default=design.OUT / "prereg/initial-96.json")
    parser.add_argument("--batch", type=int, required=True)
    parser.add_argument("--data", type=Path, default=design.INPUT)
    parser.add_argument("--out", type=Path, default=design.OUT)
    args = parser.parse_args()
    result = execute(args.design, args.batch, args.data, args.out)
    print(result["batch"], len(result["configs"]), result["sha256"], result["finished_utc"])
