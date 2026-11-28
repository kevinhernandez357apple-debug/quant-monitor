"""Ventisei regole long o liquidità su barre XAU/USD bid/ask M15 ordinate."""
from collections import deque
from datetime import datetime, timezone
from math import fsum, log, sqrt

from segnali_xau import LONDON


MOMENTUM = {"MOM63": 63, "MOM126": 126, "MOM252": 252}
MOVING = {"SMA50": 50, "SMA100": 100, "SMA200": 200}
CROSSES = {"X20_100": (20, 100), "X50_200": (50, 200)}
CHANNELS = {"DON20_10": (20, 10), "DON55_20": (55, 20), "DON120_60": (120, 60)}
OPENING = {"ORB30": 2, "ORB60": 4, "ORB60_REG": 4}
GROUPS = {
    "Momentum": (*MOMENTUM, "VOTO"),
    "Calendario e trend stagionale": ("MISTO", "GENAGO"),
    "Medie mobili": (*MOVING, *CROSSES),
    "Rottura di canali": tuple(CHANNELS),
    "Ritorno alla media e falsa rottura": ("RSI2", "RSI2_REG", "BANDA15", "BANDA20_REG", "SPRING20"),
    "Volatilità e dimensionamento": ("VOL_REG", "SEMIVOTO", "NUCLEO"),
    "Sessioni di Londra": (*OPENING, "NOTTE"),
}
FAMILIES = {name: family for family, names in GROUPS.items() for name in names}
RULES = tuple(FAMILIES)


def mean(prices):
    return fsum(prices) / len(prices)


def deviation(prices):
    center = mean(prices)
    return sqrt(fsum((p - center) ** 2 for p in prices) / len(prices))


def monthly_targets(closes, month):
    current = closes[-1]
    targets = {name: int(len(closes) > period and current > closes[-1 - period])
               for name, period in MOMENTUM.items()}
    seasonal = month in (1, 8)
    ready = len(closes) >= 253
    votes = sum(targets.values())
    targets.update(
        GENAGO=int(seasonal),
        VOTO=int(ready and votes >= 2),
        MISTO=int(ready and (seasonal or votes >= 2)),
        SEMIVOTO=(1 if votes == 3 else 0.5 if votes == 2 else 0) if ready else 0,
        NUCLEO=(1 if votes >= 2 else 0.5) if ready else 0,
    )
    targets["VOL_REG"] = 0
    if len(closes) >= 127:
        recent = closes[-121:]
        returns = [log(b / a) for a, b in zip(recent, recent[1:])]
        targets["VOL_REG"] = int(targets["MOM126"] and deviation(returns[-20:]) <= deviation(returns))
    return targets


class DailyState:
    def __init__(self):
        self.closes = deque(maxlen=253)
        self.highs = deque(maxlen=120)
        self.lows = deque(maxlen=120)
        self.entries = {}
        self.index = 0
        self.uptrend = False
        self.last_day = self.decision_month = None
        self.high = self.low = None

    def price_range(self, high, low):
        self.high = high if self.high is None else max(self.high, high)
        self.low = low if self.low is None else min(self.low, low)

    def position(self, name, enter, exit_signal=False, max_age=None):
        if name in self.entries:
            expired = max_age is not None and self.index - self.entries[name] >= max_age
            if exit_signal or expired:
                del self.entries[name]
        elif enter:
            self.entries[name] = self.index
        return int(name in self.entries)

    def snapshot(self, close, day, live):
        if self.last_day is not None and (day - self.last_day).days > 10:
            month_already_evaluated = self.decision_month
            self.__init__()
            self.decision_month = month_already_evaluated
        past_highs, past_lows = list(self.highs), list(self.lows)
        current_low = self.low
        if self.last_day is not None:
            self.highs.append(self.high)
            self.lows.append(self.low)
        self.high = self.low = None
        self.last_day = day
        self.index += 1
        self.closes.append(close)
        prices = list(self.closes)
        averages = {n: mean(prices[-n:]) for n in (20, 50, 100, 200) if len(prices) >= n}
        self.uptrend = 200 in averages and close > averages[200]
        if not live:
            return {}

        targets = {name: int(n in averages and close > averages[n]) for name, n in MOVING.items()}
        targets.update({name: int(slow in averages and averages[fast] > averages[slow])
                        for name, (fast, slow) in CROSSES.items()})
        for name, (long_period, short_period) in CHANNELS.items():
            ready = len(past_highs) >= long_period
            enter = ready and close > max(past_highs[-long_period:])
            leave = len(past_lows) >= short_period and close < min(past_lows[-short_period:])
            targets[name] = self.position(name, enter, leave)

        rsi = 50.
        if len(prices) >= 3:
            first = prices[-2] - prices[-3]
            second = close - prices[-2]
            total = abs(first) + abs(second)
            if total > 0:
                rsi = 100 * (max(first, 0) + max(second, 0)) / total
        for name in ("RSI2", "RSI2_REG"):
            enter = rsi < 10 and (name == "RSI2" or self.uptrend)
            targets[name] = self.position(name, enter, rsi > 70, 5)

        prior = prices[-21:-1]
        ready = len(prior) == 20
        center = mean(prior) if ready else close
        sigma = deviation(prior) if ready else 0.
        for name, width in (("BANDA15", 1.5), ("BANDA20_REG", 2.0)):
            enter = ready and close < center - width * sigma and (name == "BANDA15" or self.uptrend)
            targets[name] = self.position(name, enter, close >= center, 10)
        spring = len(past_lows) >= 20 and current_low < min(past_lows[-20:]) < close
        targets["SPRING20"] = self.position("SPRING20", spring, max_age=5)

        month = day.year, day.month
        if month != self.decision_month:
            targets.update(monthly_targets(prices, day.month))
            self.decision_month = month
        return targets


def stream_targets(bars, start, end):
    """Yield (bar, changed targets) for [start,end); timestamps are UTC seconds.

    Each value is the fraction (0, 0.5 or 1) of the account exposure budget.
    A missing key keeps its previous target. All accounts start at target zero.
    Pre-start bars warm indicators and opening ranges but cannot trigger trades.
    Orders may be filled only after the bar that produced the decision.
    """
    daily = DailyState()
    last_targets = dict.fromkeys(RULES, 0)
    day = night_entry = None
    opening_highs = {}
    used = set()
    active = set()
    previous_stamp = None
    for bar in bars:
        t, _, high, low, close = bar[:5]
        if t >= end:
            break
        if previous_stamp is not None and t <= previous_stamp:
            raise ValueError("Le barre M15 devono essere ordinate e prive di duplicati.")
        previous_stamp = t
        utc = datetime.fromtimestamp(t, timezone.utc)
        if (utc.month, utc.day) in ((1, 1), (12, 25)):
            continue
        local = datetime.fromtimestamp(t, LONDON)
        today = local.date()
        minute = local.hour * 60 + local.minute
        weekday = local.weekday()
        live = t >= start
        decisions = {}
        daily.price_range(high, low)

        if today != day:
            decisions.update(dict.fromkeys(active, 0))
            active.clear()
            opening_highs.clear()
            used.clear()
            day = today

        if weekday < 5:
            if minute in (480, 495, 510, 525):
                opening_highs[minute] = high
            if live:
                for name, count in OPENING.items():
                    if (name in used or minute < 480 + 15 * count or minute > 705
                            or (name == "ORB60_REG" and not daily.uptrend)):
                        continue
                    slots = range(480, 480 + 15 * count, 15)
                    if all(i in opening_highs for i in slots) and close > max(opening_highs[i] for i in slots):
                        used.add(name)
                        active.add(name)
                        decisions[name] = 1
                if minute >= 945:
                    decisions.update(dict.fromkeys(active, 0))
                    active.clear()
                if night_entry is not None and today > night_entry and (minute >= 465 or (today - night_entry).days > 1):
                    decisions["NOTTE"] = 0
                    night_entry = None

            if minute == 945:
                decisions.update(daily.snapshot(close, today, live))
                if live and weekday < 4 and night_entry is None and "NOTTE" not in decisions:
                    decisions["NOTTE"] = 1
                    night_entry = today

        if live:
            changed = {name: value for name, value in decisions.items() if value != last_targets[name]}
            last_targets.update(changed)
            yield bar, changed
