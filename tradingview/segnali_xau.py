"""Segnali causali su candele bid XAU/USD M15. Il simulatore gestisce gli ordini."""
from collections import deque
from datetime import datetime
from math import fsum, sqrt
from zoneinfo import ZoneInfo


LONDON = ZoneInfo("Europe/London")
MODELS = ("MOM", "MA", "ORB", "MR", "PASSIVO")
OPENING_RANGE = (480, 495, 510, 525)
SESSION_CLOSE_BAR = 15 * 60 + 45
FLAT = (0, None)


def bands(prices):
    mean = fsum(prices) / len(prices)
    deviation = sqrt(fsum((price - mean) ** 2 for price in prices) / len(prices))
    return mean, 2 * deviation


def signals(bars, start, end):
    """Generate (bar, targets) for [start, end), Unix seconds at bar open.

    Bars before start warm the price windows. None leaves the position unchanged.
    Targets are evaluated at the close and are eligible at the next observed open.
    """
    daily = deque(maxlen=127)
    recent = deque(maxlen=20)
    previous_zone = None
    month_decided = None
    passive_started = False
    day = None
    opening = {}
    orb_used = mr_used = orb_open = False
    mr_side = 0
    for bar in bars:
        t, _, high, low, close = bar[:5]
        if t >= end:
            break
        live = t >= start
        targets = dict.fromkeys(MODELS)
        local = datetime.fromtimestamp(t, LONDON)
        if local.weekday() >= 5:
            if live:
                yield bar, targets
            continue
        minute = local.hour * 60 + local.minute
        if local.date() != day:
            if orb_open:
                targets["ORB"] = FLAT
            if mr_side:
                targets["MR"] = FLAT
            day = local.date()
            opening.clear()
            orb_used = mr_used = orb_open = False
            mr_side = 0
        if live and not passive_started:
            targets["PASSIVO"] = (1, None)
            passive_started = True

        if minute == SESSION_CLOSE_BAR:
            daily.append(close)
            month = (local.year, local.month)
            if live and len(daily) == 127 and month != month_decided:
                targets["MOM"] = (int(close > daily[0]), None)
                month_decided = month
            if live and len(daily) >= 100:
                samples = list(daily)
                fast = fsum(samples[-20:]) / 20
                slow = fsum(samples[-100:]) / 100
                targets["MA"] = (int(fast > slow) - int(fast < slow), None)

        if minute in OPENING_RANGE:
            opening[minute] = (high, low)
        entry_time = 540 <= minute <= 705
        if live and entry_time and not orb_used and len(opening) == 4:
            top = max(v[0] for v in opening.values())
            bottom = min(v[1] for v in opening.values())
            side = int(close > top) - int(close < bottom)
            if side and top > bottom:
                targets["ORB"] = (side, top - bottom)
                orb_used = orb_open = True

        if len(recent) == 20:
            mean, width = bands(recent)
            zone = int(close > mean + width) - int(close < mean - width)
            if live and mr_side and mr_side * (close - mean) >= 0:
                targets["MR"] = FLAT
                mr_side = 0
            elif (live and entry_time and not mr_used and targets["MR"] is None
                  and previous_zone and zone == 0 and width > 0):
                mr_side = -previous_zone
                targets["MR"] = (mr_side, width)
                mr_used = True
            previous_zone = zone
        recent.append(close)

        if live and minute >= SESSION_CLOSE_BAR:
            targets["ORB"] = targets["MR"] = FLAT
            orb_open = False
            mr_side = 0
        if live:
            yield bar, targets
