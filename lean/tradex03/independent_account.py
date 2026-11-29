"""USD portfolio audit, sizing each admission in indivisible contract packets.

Consumes uncapitalized entry and protection events, plus a raw quote interface.
Inputs contain no primary cash balances, order volumes, funded fills or outcomes.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from itertools import groupby
import math
from zoneinfo import ZoneInfo

import numpy as np

LOTS = {
    "BTCUSD": (0.01, 2.0),
    "XAUUSD": (1.0, 0.05),
    "USDCAD": (1000.0, 0.00002),
    "GBPUSD": (1000.0, 0.00002),
    "EURUSD": (1000.0, 0.00002),
}
NY = ZoneInfo("America/New_York")
FINAL = {"tp1", "tp2", "sl", "time", "manual"}


def dollars(value, sym, mark):
    return value / mark if sym == "USDCAD" else value


@dataclass
class Holding:
    symbol: str
    direction: int
    opening: float
    stop: float
    packets: int
    last_mark: float
    admitted: int

    @property
    def qty(self):
        return self.packets * LOTS[self.symbol][0]

    def marked(self, mark):
        return dollars(
            self.direction * self.qty * (mark - self.opening), self.symbol, mark
        )


def steps(symbol, requested):
    return max(0, math.floor((requested + 1e-12) / LOTS[symbol][0]))


def schedule(candidates, quotes):
    events = []
    excluded = {}
    for key, p in candidates.items():
        if "entered" not in p:
            excluded[key] = p["status"]
            continue
        start = p["entered"]
        end = start
        events.append((start, 2, key, 0, "entry", p))
        exits = list(p["events"])
        if exits:
            end = exits[-1]["at"]
        if p["status"] not in FINAL:
            # For old paths with no explicit gap instant recover it from the quotes.
            recovered = quotes.recovery(p, end)
            if "account_exit" in p:
                claim = p["account_exit"]
                if (claim is None) != (recovered is None):
                    raise ValueError("Divergent gap coverage")
                if claim and (claim["at"], claim["price"]) != recovered:
                    raise ValueError("Divergent gap quote")
            if recovered:
                end, price = recovered
                exits.append(
                    dict(at=end, price=price, kind="uncertainty_exit", fraction=1.0)
                )
            else:
                end = max(end, p.get("observation_end", p["known"] + 14400000))
                if "observation_end" in p:
                    events.append((end, 4, key, 0, "asof_mark", None))
        for i, e in enumerate(exits):
            priority = 3 if e["at"] == start else 1
            events.append((e["at"], priority, key, i, e["kind"], e))
        day = datetime.fromtimestamp(start / 1000, NY).date()
        until = datetime.fromtimestamp(end / 1000, NY).date()
        while day <= until:
            ts = int(datetime.combine(day, time(17), NY).timestamp() * 1000)
            if start < ts <= end and (day.weekday() < 5 or p["symbol"] == "BTCUSD"):
                days = 3 if day.weekday() == 2 and p["symbol"] != "BTCUSD" else 1
                events.append((ts, 0, key, 0, "funding", days))
            day += timedelta(days=1)
    return sorted(events, key=lambda v: v[:4]), excluded


class Drawdown:
    def __init__(self, initial):
        self.peak = initial
        self.max_dd = 0.0
        self.observations = 0
        self.skipped = 0

    def add(self, values):
        if len(values):
            peak = np.maximum.accumulate(np.maximum(values, self.peak))
            self.max_dd = max(self.max_dd, float(np.max(1.0 - values / peak)))
            self.peak = float(peak[-1])
            self.observations += len(values)

    def open_interval(self, quotes, positions, cash, start, end):
        """Pre-fill open-book NAV, including the exit timestamp, in exchange milliseconds."""
        if not positions or end <= start:
            return
        syms = {o.symbol for o in positions.values()}
        streams = []
        for sym in syms:
            ts = quotes.times[sym]
            first, last = ts.searchsorted([start, end], side="right")
            streams.append(ts[first:last])
        calendar = np.unique(np.concatenate(streams))
        if not len(calendar):
            return
        nav = np.full(len(calendar), cash)
        good = np.ones(len(calendar), dtype=bool)
        for sym in syms:
            ts = quotes.times[sym]
            ix = ts.searchsorted(calendar, side="right") - 1
            good &= (ix >= 0) & (calendar - ts[np.maximum(ix, 0)] <= 60000)
            qr = quotes.raw[sym][np.maximum(ix, 0)]
            for o in positions.values():
                if o.symbol == sym:
                    nav += o.marked(qr["bid"] if o.direction == 1 else qr["ask"])
        self.skipped += int(np.count_nonzero(~good))
        self.add(nav[good])


class Account:
    def __init__(self, initial, quotes, fine, *, high_leverage=False, carry=0.08):
        self.margin_rates = {
            s: (0.002 if high_leverage and s != "BTCUSD" else 0.05) for s in LOTS
        }
        self.carry = carry
        self.start = self.cash = float(initial)
        self.quotes = quotes
        self.fine = Drawdown(self.start) if fine else None
        self.positions = {}
        self.fills = []
        self.nav = []
        self.exclusions = Counter()
        self.decisions = {}
        self.closed = {}
        self.profit = Counter()

    def valuation(self, t):
        equity, margin, risk = self.cash, 0.0, 0.0
        fresh = True
        for o in self.positions.values():
            current = self.quotes.mark(o.symbol, o.direction, t)
            if current is None:
                fresh = False
            else:
                o.last_mark = current
            m = o.last_mark
            equity += o.marked(m)
            margin += self.margin_rates[o.symbol] * dollars(o.qty * m, o.symbol, m)
            risk += max(
                0.0, -dollars(o.direction * o.qty * (o.stop - o.opening), o.symbol, m)
            )
        return equity, margin, risk, fresh

    def book(self, key, t, kind, qty, px, amount):
        self.cash += amount
        self.profit[key] += amount
        self.fills.append((key, t, kind, qty, px, amount))

    def apply(self, key, t, kind, values):
        if kind == "asof_mark":
            return
        if kind == "entry":
            sym = values["symbol"]
            step, slippage = LOTS[sym]
            sign = values["side"]
            px = values["entry"] + sign * slippage
            eq, margin, risk, fresh = self.valuation(t)
            stop = values["sl"]
            unit_loss = dollars(abs(px - stop), sym, px)
            margin_unit = self.margin_rates[sym] * dollars(px, sym, px)
            if not fresh or eq <= 0 or unit_loss <= 0:
                result = "stale_or_no_equity"
            else:
                remaining_risk = max(
                    0.0,
                    min(0.03 * eq - risk, 0.01 * eq * values.get("risk_share", 1.0)),
                )
                max_units = min(
                    remaining_risk / unit_loss, max(0.0, eq - margin) / margin_unit
                )
                n = steps(sym, max_units)
                if n:
                    self.positions[key] = Holding(sym, sign, px, stop, n, px, n)
                    self.decisions[key] = n * step
                    self.book(key, t, "entry", n * step, px, 0.0)
                    return
                result = "risk_margin_or_minimum"
            self.decisions[key] = result
            self.exclusions[result] += 1
            return
        o = self.positions.get(key)
        if o is None:
            return
        if kind == "funding":
            mark = self.quotes.mark(o.symbol, o.direction, t)
            px = o.last_mark if mark is None else mark
            charge = dollars(o.qty * px, o.symbol, px) * self.carry * values / 365
            self.book(key, t, "carry_estimate", o.qty, px, -charge)
        elif kind == "set_stop":
            o.stop = values["price"]
        else:
            n = (
                o.packets
                if values["fraction"] == 1
                else steps(o.symbol, o.qty * values["fraction"])
            )
            if n == 0:
                self.exclusions["partial_below_min"] += 1
                return
            q = n * LOTS[o.symbol][0]
            market_slip = 0.0 if kind.startswith("tp") else LOTS[o.symbol][1]
            px = values["price"] - o.direction * market_slip
            amount = dollars(o.direction * q * (px - o.opening), o.symbol, px)
            self.book(key, t, kind, q, px, amount)
            o.packets -= n
            if o.packets == 0:
                self.closed[key] = self.profit[key]
                del self.positions[key]

    def simulate(self, paths):
        events, unfillable = schedule(paths, self.quotes)
        self.decisions.update(unfillable)
        self.exclusions.update(unfillable.values())
        previous = None
        for t, rows in groupby(events, key=lambda e: e[0]):
            if self.fine and previous is not None:
                self.fine.open_interval(
                    self.quotes, self.positions, self.cash, previous, t
                )
            for _, _, key, _, kind, data in rows:
                self.apply(key, t, kind, data)
            eq, margin, risk, fresh = self.valuation(t)
            self.nav.append([t, self.cash, eq, margin, risk, not fresh])
            if self.fine and fresh:
                self.fine.add([eq])
            previous = t
        assert math.isclose(
            self.start + math.fsum(x[-1] for x in self.fills), self.cash, abs_tol=1e-7
        )
        return self


def summary(a):
    nav = [a.start] + [v[2] for v in a.nav]
    v = np.asarray(nav)
    wins = sum(v > 0 for v in a.closed.values())
    return dict(
        initial=a.start,
        final=nav[-1],
        cash=a.cash,
        open=len(a.positions),
        closed=len(a.closed),
        profitable=wins,
        admitted=sum(isinstance(q, float) for q in a.decisions.values()),
        executions=len(a.fills),
        exclusions=dict(a.exclusions),
        carry=-sum(x[-1] for x in a.fills if x[2] == "carry_estimate"),
        event_dd=float(max(1.0 - v / np.maximum.accumulate(v))),
        tick_dd=a.fine.max_dd if a.fine else None,
        tick_observations=a.fine.observations if a.fine else None,
        stale_marks_skipped=a.fine.skipped if a.fine else None,
    )
