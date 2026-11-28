"""Confronto di regole XAUUSD M15 e verifica cronologica con quotazioni bid/ask."""
import argparse
import json
import math
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from typing import NamedTuple

from verifica import epoch, load_rows, point_features

RULES = ("BO96", "BO480", "PB48", "PB240")
CAPITAL = 10_000.0
TICK = 0.001


class Setup(NamedTuple):
    entry: int
    exit_long: bool
    exit_short: bool
    stop: float


def prior_levels(bars, length):
    highs, lows = deque(), deque()
    for i, row in enumerate(bars):
        while highs and highs[0][0] < i - length:
            highs.popleft()
        while lows and lows[0][0] < i - length:
            lows.popleft()
        yield (highs[0][1], lows[0][1]) if i >= length else (None, None)
        while highs and highs[-1][1] <= row[2]:
            highs.pop()
        while lows and lows[-1][1] >= row[3]:
            lows.pop()
        highs.append((i, row[2]))
        lows.append((i, row[3]))


def setups(bars, features, rule):
    breakout = rule.startswith("BO")
    length = 48 if rule in ("PB48", "BO96") else 240
    signals = []
    previous = 0
    atr = None
    initial_tr = []
    for i, (row, trigger, barrier) in enumerate(zip(
            bars, prior_levels(bars, 2 * length), prior_levels(bars, length))):
        close = row[4]
        previous_close = bars[max(0, i - 1)][4]
        true_range = max(row[2] - row[3], abs(row[2] - previous_close), abs(row[3] - previous_close))
        if i < 70:
            initial_tr.append(true_range)
            if i == 69:
                atr = sum(initial_tr) / 70
        else:
            atr += (true_range - atr) / 70
        if features[i] is None or barrier[0] is None or trigger[0] is None:
            signals.append(None)
            continue
        sides = features[i][0]
        if breakout:
            aligned = sides[0]
            side = aligned if (aligned == 1 and close > trigger[0]) or (aligned == -1 and close < trigger[1]) else 0
            event = side if side != previous else 0
            previous = side
        else:
            event = sides[4]
        stop = max(1, math.floor(3 * atr / TICK + .5)) * TICK
        signals.append(Setup(event, close < barrier[1], close > barrier[0], stop) if i >= 959 else None)
    return signals


def replay(bars, signals, start, end, stressed=False):
    fee = .15 if stressed else .05
    cash = nav = peak = year_peak = CAPITAL
    total_dd = year_dd = max_exposure = 0.0
    quantity = 0
    rejected = 0
    trades = []
    orders = []
    annual = {}
    active_year = None
    previous_t = None
    pending = None
    last_row = None

    def mark(value):
        nonlocal nav, peak, year_peak, total_dd, year_dd
        nav = value
        peak = max(peak, nav)
        year_peak = max(year_peak, nav)
        total_dd = max(total_dd, 100 * (1 - nav / peak))
        year_dd = max(year_dd, 100 * (1 - nav / year_peak))

    def snapshot():
        annual[str(active_year)].update(
            end_nav=round(nav, 4), return_pct=100 * (nav / year_base - 1),
            dd_pct=year_dd, closed_trades=len(trades) - year_trades)

    def close_trade(timestamp, price, reason):
        nonlocal cash, quantity
        cash += quantity * (price - fill) - abs(quantity) * fee
        trades.append((entry_time, timestamp, quantity, fill, price, reason))
        quantity = 0
        mark(cash)

    def check_exposure(price):
        nonlocal max_exposure
        equity = cash + quantity * (price - fill) - abs(quantity) * fee
        if equity <= 0:
            raise ValueError("Patrimonio esaurito")
        max_exposure = max(max_exposure, abs(quantity) * price / equity)

    for row, signal in zip(bars, signals):
        t, bid, high, low, cl, ask, ask_high, _, ask_cl = row
        if t < start:
            continue
        if t >= end:
            break
        year = datetime.fromtimestamp(t, timezone.utc).year
        if year != active_year:
            if active_year is not None:
                snapshot()
            active_year = year
            year_base = year_peak = nav
            year_dd = 0.0
            year_trades = len(trades)
            annual[str(year)] = {"start_nav": round(year_base, 4)}
        if stressed and quantity and previous_t is not None:
            days = t // 86400 - previous_t // 86400
            cash -= abs(quantity) * previous_mark * .04 * days / 365
        if pending is not None:
            new_size, distance = pending
            pending = None
            if quantity:
                close_trade(t, bid if quantity > 0 else ask, "inversione" if new_size else "canale")
            if new_size:
                price = ask if new_size > 0 else bid
                if abs(new_size) * (price + fee) > cash:
                    rejected += 1
                else:
                    fill, quantity, entry_time = price, new_size, t
                    cash -= abs(quantity) * fee
                    stop = fill - math.copysign(distance, quantity)
                    check_exposure(fill)
        if quantity:
            if quantity > 0:
                check_exposure(high)
                if low <= stop:
                    close_trade(t, min(bid, stop), "stop")
            else:
                stopped = ask_high >= stop
                check_exposure(max(ask, stop) if stopped else ask_high)
                if stopped:
                    close_trade(t, max(ask, stop), "stop")
        previous_mark = cl if quantity >= 0 else ask_cl
        mark(cash + (quantity * (previous_mark - fill) - abs(quantity) * fee if quantity else 0))
        if signal is not None:
            entered = False
            if signal.entry and signal.entry * quantity <= 0:
                units = math.floor(min(.85 * nav / cl, .0075 * nav / signal.stop))
                if units > 0:
                    pending = signal.entry * units, signal.stop
                    orders.append((t, signal.entry, units))
                    entered = True
            if not entered and ((quantity > 0 and signal.exit_long) or (quantity < 0 and signal.exit_short)):
                pending = 0, 0
        previous_t, last_row = t, row
    if active_year is None:
        raise ValueError("Finestra senza dati")
    if quantity:
        close_trade(last_row[0]+900, last_row[4] if quantity > 0 else last_row[8], "fine periodo")
    snapshot()
    return dict(annual=annual, trades=len(trades), max_dd_pct=total_dd, end_equity=nav,
                max_exposure_pct=100*max_exposure, refused=rejected), trades, orders


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("selezione", "verifica", "continuo"))
    p.add_argument("history", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--recent", type=Path)
    p.add_argument("--rule", choices=RULES)
    args = p.parse_args()
    bars = load_rows(args.history)
    if args.stage == "selezione":
        bars = [r for r in bars if r[0] < epoch(2018)]
    elif args.recent:
        bars += load_rows(args.recent)
    assert all(b[0] > a[0] for a,b in zip(bars,bars[1:]))
    feat = point_features(bars)
    result = {}
    if args.stage == "selezione":
        scores = {}
        for rule in RULES:
            metrics, _, _ = replay(bars, setups(bars, feat, rule), epoch(2014), epoch(2018))
            result[rule] = metrics
            returns = [v["return_pct"] for v in metrics["annual"].values()]
            scores[rule] = (metrics["trades"] >= 20, sum(r >= 15 for r in returns), min(returns), median(returns))
        result["rule"] = max(RULES, key=scores.get)
    else:
        if not args.rule or not args.recent:
            p.error("Per la verifica occorrono il modello congelato e --recent.")
        sig = setups(bars, feat, args.rule)
        windows = (("riservato", 2018, 2022), ("recente", 2022, 2027))
        if args.stage == "continuo":
            windows = (("continuo", 2018, 2027),)
        for label, first, last in windows:
            for stress in (False, True):
                key = f"{label}-{'stress' if stress else 'base'}"
                result[key], ledger, _ = replay(bars, sig, epoch(first), epoch(last), stress)
                args.out.with_name(f"{key}-eseguiti.json").write_text(json.dumps(ledger, separators=(",", ":")))
        result["rule"] = args.rule
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(result["rule"])


if __name__ == "__main__":
    main()
