"""Backtest spot collateralizzato in USD, con decisioni su barre concluse e fill bid/ask."""
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
import csv
import gzip
import math
from pathlib import Path
from statistics import fmean, pstdev
from zoneinfo import ZoneInfo

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
PAIRS = ("EURUSD", "GBPUSD", "USDJPY")
CURRENCIES = ("EUR", "GBP", "JPY", "USD")
FIELDS = tuple(side + "_" + field for side in ("bid", "ask") for field in ("open", "high", "low", "close"))
BASE = (0.15, 30, 0.04)
STRESS = (0.50, 60, 0.10)
HOUR = 3600
DAY = 86400


def stamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def isotime(seconds):
    return datetime.fromtimestamp(seconds, UTC).isoformat()


@dataclass(frozen=True, slots=True)
class Bar:
    t: int
    values: tuple
    first: float
    last: float

    def mid(self, column):
        return (self.values[column] + self.values[column + 4]) / 2


class Quotes:
    def __init__(self, bars):
        self.bars = bars
        self.hours = sorted(bars)
        self.closes = [bars[t].last for t in self.hours]

    def next_open(self, target):
        i = bisect_left(self.hours, target)
        return self.bars[self.hours[i]] if i < len(self.hours) else None

    def sides_at(self, when):
        hour = int(when // HOUR) * HOUR
        current = self.bars.get(hour)
        if current and current.first <= when:
            if current.last <= when:
                return current.values[3], current.values[7]
            return current.values[0], current.values[4]
        i = bisect_right(self.closes, when) - 1
        if i < 0:
            raise ValueError("Nessuna quotazione di valutazione")
        previous = self.bars[self.hours[i]]
        return previous.values[3], previous.values[7]


def load_quotes(path, stop_date):
    cutoff = datetime.combine(stop_date + timedelta(days=1), time.min, UTC).timestamp()
    bars = {}
    with gzip.open(path, "rt") as f:
        for r in csv.DictReader(f):
            t = int(stamp(r["time"]))
            if t >= cutoff:
                break
            values = tuple(float(r[k]) for k in FIELDS)
            first = stamp(r["first_tick_utc"]) if r.get("first_tick_utc") else t
            last = stamp(r["last_tick_utc"]) if r.get("last_tick_utc") else t + 3599.999
            if (t % HOUR or t in bars or not t <= first <= last < t + HOUR
                or not all(math.isfinite(v) and v > 0 for v in values)
                or values[0] > values[4] or values[3] > values[7]):
                raise ValueError(f"Quotazione non valida in {path.name} a {t}")
            bars[t] = Bar(t, values, first, last)
    return Quotes(bars)


def decision_series(q, hours):
    """Ogni osservazione restituita termina alle 08 UTC. H4 richiede quattro ore presenti."""
    hist = deque(maxlen=48)
    signals = {}
    for t in q.hours:
        if t % (hours * HOUR):
            continue
        parts = [q.bars.get(t + k * HOUR) for k in range(hours)]
        if not all(parts):
            continue
        c = parts[-1].mid(3)
        end = t + hours * HOUR
        hist.append((max(b.mid(1) for b in parts), min(b.mid(2) for b in parts), c))
        if end % DAY != 8 * HOUR or len(hist) < 48:
            continue
        rows = list(hist)
        prev = rows[-21:-1]
        close = [b[2] for b in rows]
        mean = fmean(b[2] for b in prev)
        dev = pstdev(b[2] for b in prev)
        z = (c - mean) / dev if dev > 0 else 0
        delta = fmean(close[-12:]) - fmean(close)
        signals[end] = {
            "trend": (delta > 0) - (delta < 0),
            "breakout": int(c > max(b[0] for b in prev)) - int(c < min(b[1] for b in prev)),
            "reversion": int(z <= -1.5) - int(z >= 1.5),
            "relative_strength": math.log(c / close[-13]),
        }
    return signals


def decisions(signals, hour, family):
    rows = {pair: series.get(hour) for pair, series in signals.items()}
    if family != "relative_strength":
        return {pair: row[family] for pair, row in rows.items() if row}
    if not all(rows.values()):
        return {}
    order = sorted((row[family] * (-1 if p == "USDJPY" else 1), p) for p, row in rows.items())
    if order[0][0] == order[1][0] or order[1][0] == order[2][0]:
        return {}
    result = {}
    for rank, strength in ((0, -1), (-1, 1)):
        pair = order[rank][1]
        result[pair] = strength * (-1 if pair == "USDJPY" else 1)
    return result


def usd_quote(pair, amount, bid, ask):
    if pair == "USDJPY":
        return amount / (ask if amount >= 0 else bid)
    return amount


def base_value(pair, mid):
    return 1.0 if pair == "USDJPY" else mid


@dataclass
class Position:
    pair: str
    units: int
    fill: float
    opened: float
    initial_notional: float
    start_equity: float
    entry_fee: float
    rollover: float = 0


def events(quotes, signals, family, sessions):
    first, last = min(sessions), max(sessions)
    last_cut = sessions[last][1]
    result = []
    day = first
    while day <= last:
        midnight = int(datetime.combine(day, time.min, UTC).timestamp())
        if day.weekday() < 5:
            enter = midnight + 8 * HOUR
            if day > first:
                for pair, direction in decisions(signals, enter, family).items():
                    if not direction:
                        continue
                    b = quotes[pair].bars.get(enter)
                    if b is None:
                        result.append((enter, 2, pair, (None, direction, enter)))
                        continue
                    result.append((b.first, 2, pair, (b, direction, enter)))
                    exit_bar = quotes[pair].next_open(midnight + 16 * HOUR)
                    if exit_bar:
                        result.append((exit_bar.first, 0, pair, (exit_bar, b.first)))
            reset = datetime.combine(day, time(17), NY).timestamp()
            result.append((reset, 3, "", 3 if day.weekday() == 2 else 1))
        if day in sessions:
            result.append((sessions[day][1], 4, "", day))
        day += timedelta(days=1)
    return [e for e in sorted(result, key=lambda e: e[:3]) if e[0] <= last_cut]


def order_terms(pair, signed, bar, costs):
    bid, ask = bar.values[0], bar.values[4]
    mid = (bid + ask) / 2
    sign = 1 if signed > 0 else -1
    slip = costs[0] * (0.01 if pair == "USDJPY" else 0.0001)
    side = ask if sign == 1 else bid
    fill = side + sign * slip
    notional = abs(signed) * base_value(pair, mid)
    fee = notional * costs[1] / 1e6
    divisor = mid if pair == "USDJPY" else 1
    return fill, fee, notional, abs(signed) * (ask - bid) / (2 * divisor), abs(signed) * slip / divisor


def simulate(quotes, stream, sessions, monthly, costs, collect=False):
    positions, nav, trades = {}, [], []
    stats = Counter()
    leg_pnl, yearly, costs_by_day = Counter(), Counter(), defaultdict(Counter)
    max_currency = {k: 0.0 for k in CURRENCIES}
    cash = 10000.0
    last_month = None
    daily_cost = Counter()
    last_balance = {}
    def balance(at):
        v = cash
        for p, pos in positions.items():
            bid, ask = quotes[p].sides_at(at)
            mark = bid if pos.units > 0 else ask
            v += usd_quote(p, pos.units * (mark - pos.fill), bid, ask)
        return v

    def exposures(at):
        by_currency = Counter()
        gross = 0
        for p, pos in positions.items():
            b, a = quotes[p].sides_at(at)
            m = (a + b) / 2
            signed = pos.units * base_value(p, m)
            by_currency[p[:3]] += signed
            by_currency[p[3:]] -= signed
            gross += abs(signed)
        return gross, by_currency

    for at, kind, pair, val in stream:
        if kind == 3:
            for p, pos in positions.items():
                debit = pos.initial_notional * costs[2] * val / 365
                pos.rollover += debit
                cash -= debit
                stats["funding"] += debit
                stats["rollovers"] += 1
                daily_cost["funding"] += debit
        elif kind == 4:
            day = val
            month = (day.year, day.month)
            flow = monthly if last_month is not None and month != last_month else 0
            value = balance(at)
            cash += flow
            nav.append((day, value + flow, flow))
            costs_by_day[day.isoformat()] = daily_cost
            daily_cost = Counter()
            last_month = month
        else:
            if kind == 2:
                b, direction, intended = val
                if b is None or pair in positions:
                    stats["missing_entry" if b is None else "occupied"] += 1
                    continue
                equity = balance(at)
                gross, _ = exposures(at)
                # Same declared 30% sleeve for all simultaneous orders. The opening equity
                # is captured before trading costs on another pair at this same event time.
                decision_equity = last_balance.setdefault(intended, equity)
                mid = b.mid(0)
                budget = max(0, min(0.30 * decision_equity, 0.90 * equity - gross))
                units = direction * int(budget / (1000 * base_value(pair, mid))) * 1000
                if not units:
                    stats["too_small"] += 1
                    continue
            else:
                b, origin = val
                if pair not in positions or positions[pair].opened != origin:
                    continue
                units = -positions[pair].units
                intended = (int(origin) // DAY) * DAY + 16 * HOUR
            fill, fee, notional, spread, slip = order_terms(pair, units, b, costs)
            for key, value in (("commission", fee), ("spread", spread), ("slippage", slip), ("turnover", notional)):
                stats[key] += value
                daily_cost[key] += value
            cash -= fee
            realized = None
            if kind == 2:
                positions[pair] = Position(pair, units, fill, at, notional, decision_equity, fee)
            else:
                pos = positions.pop(pair)
                pnl = usd_quote(pair, pos.units * (fill - pos.fill), b.values[0], b.values[4])
                cash += pnl
                realized = pnl - pos.entry_fee - fee - pos.rollover
                leg_pnl[pair] += realized
                yearly[datetime.fromtimestamp(at, UTC).year] += realized
                stats["holding_fraction_seconds"] += (at - pos.opened) * pos.initial_notional / pos.start_equity
                stats["max_exit_delay_seconds"] = max(stats["max_exit_delay_seconds"], at - intended)
                stats["trades"] += 1
                stats["wins"] += int(realized > 0)
                stats["gross_wins" if realized > 0 else "gross_losses"] += abs(realized)
            if collect:
                trades.append((isotime(intended), isotime(at), pair, "open" if kind == 2 else "close", units,
                               b.values[0], b.values[4], fill, fee, spread, slip, realized))
            eq = balance(at)
            gross, by_ccy = exposures(at)
            if eq <= 0:
                raise ValueError("Capitale esaurito")
            stats["peak_gross"] = max(stats["peak_gross"], gross / eq)
            for name, v in by_ccy.items():
                max_currency[name] = max(max_currency[name], abs(v / eq))
    stats["ending_positions"] = len(positions)
    return nav, dict(stats), trades, dict(leg_pnl), max_currency, dict(costs_by_day)
