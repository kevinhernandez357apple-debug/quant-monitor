"""Scalar, event-ordered portfolio independent of the C++ account and primary signal engine."""

from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from math import floor, log, sqrt
from statistics import stdev

DAY = timedelta(days=1)
PARENTS = {"BTC": ("EMA16", "MOM12"), "ETH": ("EMA16", "EMA16-confirm2")}
CHILDREN = ("gate", "trail", "vol40", "strength")


def lag_year(day):
    try:
        return day.replace(year=day.year - 1)
    except ValueError:
        return date(day.year - 1, 2, 28)


def signals(daily, label, crypto=True):
    dates = list(daily)
    close = [bar[3] for bar in daily.values()]
    parent, _, variant = label.partition(":")
    out, regimes, warm = [], [], None
    fast = slow = close[0]
    previous_cross = confirm = previous_parent = active = False
    logs = [0.0]
    for i, (d, c) in enumerate(zip(dates, close)):
        fast += (c - fast) * 2 / 17
        slow += (c - slow) * 2 / 65
        cross = i >= 63 and fast > slow
        if i >= 1 and cross == previous_cross:
            confirm = cross
        previous_cross = cross
        if i:
            logs.append(log(c) - log(close[i - 1]))
        ratio = c / close[i - 126] if i >= 126 else None
        regime = (
            "unknown"
            if ratio is None
            else ("bull" if ratio > 1.1 else ("bear" if ratio < 0.9 else "sideways"))
        )
        regimes.append(regime)
        if parent == "EMA16":
            base, valid = cross, i >= 63
        elif parent == "EMA16-confirm2":
            base, valid = confirm, i >= 64
        elif parent == "MOM12":
            j = bisect_right(dates, lag_year(d)) - 1
            base, valid = j >= 0 and c > close[j], j >= 0
        elif parent in ("PAC", "PAC75", "PACvol12"):
            base, valid = True, True
        else:
            raise ValueError(parent)
        if variant == "gate":
            valid = valid and i >= 126
            if not base:
                active = False
            elif not previous_parent:
                active = valid and ratio >= 0.9
            w = float(active)
        elif variant == "trail":
            valid = valid and i >= 19
            if not base:
                active = False
            elif valid:
                hit = c <= 0.88 * max(close[i - 19 : i + 1])
                if not previous_parent:
                    active = not hit
                elif hit:
                    active = False
            w = float(active)
        elif variant == "vol40" or parent == "PACvol12":
            valid = valid and i >= 30
            w = 0.0
            if valid and base:
                sd = stdev(logs[i - 29 : i + 1]) * sqrt(365.25 if crypto else 252.0)
                budget = 0.40 if variant else 0.12
                w = floor(10 * min(1.0, budget / sd if sd else 1.0) + 1e-12) / 10
        elif variant == "strength":
            valid = valid and i >= 126
            w = (
                (1.0 if regime == "bull" else 0.25 if regime == "bear" else 0.5)
                if valid and base
                else 0.0
            )
        elif variant:
            raise ValueError(variant)
        else:
            w = float(base) * (0.75 if parent == "PAC75" else 1.0)
        out.append(w if valid else 0.0)
        if valid and warm is None:
            warm = i
        previous_parent = base
    if warm is None:
        raise ValueError("no warmup")
    return out, regimes, dates[warm if parent in ("PAC", "PAC75") else warm + 1]


@dataclass
class Draw:
    high: float = 1.0
    max_dd: float = 0.0

    def mark(self, value):
        self.high = max(self.high, value)
        self.max_dd = max(self.max_dd, 1 - value / self.high)

    def interval(self, low, high, upper):
        if upper:
            self.mark(high)
            self.mark(low)
        else:
            self.mark(low)
            self.mark(high)


def account(
    daily,
    weights,
    regimes,
    start,
    end,
    *,
    fee,
    flat=0.0,
    deposit=0.0,
    cap=None,
    hourly=None,
    capture=False,
    first_weight=0.0,
    impact_bps=0.0,
    log_returns=None,
):
    days = list(daily)
    idx = bisect_right(days, start - DAY) - 1
    last_price = daily[days[idx]][3] if idx >= 0 else daily[days[0]][0]
    cash, units = 10000.0, 0.0
    previous_goal = None
    previous_nav = cash
    twr = 1.0
    pending = False
    fees = turnover = exposed = highest_part = impact_total = 0.0
    requested_amount = filled_amount = 0.0
    counts = Counter()
    contributions = 10000.0
    factors, regime_days = {}, Counter()
    yearly = {}
    led = []
    daily_dd, lo_dd, hi_dd = Draw(), Draw(), Draw()
    hourly_lo, hourly_hi = Draw(), Draw()
    hourly_covered = 0

    def liquid(price):
        return cash + max(0.0, units * price * (1 - fee - impact_bps / 10000) - flat)

    def bounds(bars, lower, upper, scale):
        for o, h, l, c, _ in bars:
            for measure, worst in ((lower, False), (upper, True)):
                measure.mark(liquid(o) * scale)
                measure.interval(liquid(l) * scale, liquid(h) * scale, worst)
                measure.mark(liquid(c) * scale)

    day = start
    while day <= end:
        flow = deposit if day.day == 1 and day > start else 0.0
        cash += flow
        contributions += flow
        denom = previous_nav + flow
        scale = twr / denom
        regime = regimes[idx] if idx >= 0 else "unknown"
        if day in daily:
            i = idx + 1
            bar = daily[day]
            p = bar[3]
            goal = weights[idx] if idx >= 0 else first_weight
            bounds([bar], lo_dd, hi_dd, scale)
            if hourly is not None:
                observations = hourly.get(day)
                hourly_covered += int(bool(observations))
                bounds(observations or [bar], hourly_lo, hourly_hi, scale)
            if previous_goal != goal or flow or pending:
                side = None
                before_cash, before_units = cash, units
                # Solve target w = new units * close / post-fee net assets.
                delta = goal * (cash + units * p - flat) - units * p
                sign = 1 if delta > 0 else -1
                want = abs(delta / (p * (1 + sign * fee * goal)))
                want = min(
                    want,
                    (max(0.0, cash - flat) / (p * (1 + fee))) if sign > 0 else units,
                )
                capacity = (
                    (daily[days[idx]][4] * cap if idx >= 0 else 0.0)
                    if cap is not None
                    else want
                )
                actual = min(want, capacity)
                surcharge = 0.0
                if impact_bps and actual > 0:
                    if cap is None or not capacity > 0:
                        raise ValueError("impact needs a positive volume cap")

                    # Trades move the portfolio weight (cash plus asset valued at the venue close).
                    # Solve q*(1 + direction*w*(fee+impact(q)))*price = abs(delta).
                    def shortfall(qty):
                        return impact_bps / 10000 * sqrt(qty / capacity)

                    def budget(qty):
                        extra = shortfall(qty)
                        return qty * p * (1 + sign * goal * (fee + extra))

                    upper = min(
                        capacity,
                        units if sign < 0 else max(0.0, cash - flat) / (p * (1 + fee)),
                    )
                    if budget(upper) <= abs(delta):
                        actual = upper
                    else:
                        low, high = 0.0, upper
                        for _ in range(55):
                            mid = (low + high) / 2
                            if budget(mid) > abs(delta):
                                high = mid
                            else:
                                low = mid
                        actual = low
                    surcharge = shortfall(actual) * actual * p
                retry = pending
                limited = (
                    (capacity < want - 1e-8 / max(p, 1e-5))
                    if not impact_bps
                    else (
                        capacity > 0
                        and actual >= capacity * (1.0 - 1e-11)
                        and budget(actual) < abs(delta) - 1e-8
                        if actual > 0
                        else want > 0 and capacity <= 0
                    )
                )
                pending = limited
                if want * p > max(1e-7, flat):
                    side = "buy" if sign > 0 else "sell"
                    counts["attempts_" + side] += 1
                    counts["retry_" + side] += int(retry)
                    counts["limited_" + side] += int(limited)
                    requested_amount += want * p
                    if actual * p > max(1e-7, flat):
                        commission = flat + actual * p * fee
                        cash -= sign * actual * p + commission + surcharge
                        impact_total += surcharge
                        units += sign * actual
                        if cash < -max(1e-6, 1e-13 * before_cash) or units < -1e-9:
                            raise ArithmeticError((cash, units))
                        cash = max(0.0, cash)
                        units = max(0.0, units)
                        if sign < 0 and abs(actual - before_units) <= 1e-14 * max(
                            1.0, before_units
                        ):
                            units = 0.0
                        fees += commission
                        turnover += actual * p
                        counts["fills_" + side] += 1
                        if bar[4] is not None:
                            share = actual / bar[4]
                            highest_part = max(highest_part, share)
                            counts["above_1pct_realized_" + side] += share > 0.01
                            counts["above_entire_realized_" + side] += share > 1.0
                        filled_amount += actual * p
                    else:
                        counts["zero_fill_" + side] += 1
                    if capture:
                        led.append(
                            [
                                str(day),
                                str(days[idx]) if idx >= 0 else None,
                                goal,
                                side,
                                want,
                                actual,
                                p,
                                max(0.0, fees),
                                cash,
                                units,
                                retry,
                                limited,
                            ]
                        )
                previous_goal = goal
            last_price = p
            idx = i
        elif flow:
            pending = True
        nav = liquid(last_price)
        change = nav / denom
        if log_returns is not None:
            log_returns.append(log(change))
        twr *= change
        factors[regime] = factors.get(regime, 1.0) * change
        regime_days[regime] += 1
        yearly[day.year] = yearly.get(day.year, 1.0) * change
        previous_nav = nav
        daily_dd.mark(twr)
        for tracker in (lo_dd, hi_dd, hourly_lo, hourly_hi):
            tracker.mark(twr)
        exposed += units * last_price / (cash + units * last_price)
        day += DAY
    n = (end - start).days + 1
    ans = dict(
        start=str(start),
        end=str(end),
        final=nav,
        contributions=contributions,
        cagr=twr ** (365.25 / n) - 1,
        twr=twr - 1,
        dd=daily_dd.max_dd,
        fees=fees,
        impact_cost=impact_total,
        closing_reserve=cash + units * last_price - nav,
        turnover=turnover,
        orders=counts["fills_buy"] + counts["fills_sell"],
        exposure=exposed / n,
        counts=dict(counts),
        max_realized_participation=highest_part,
        requested_usd_sum_with_retries=requested_amount,
        filled_usd=filled_amount,
        pending_at_end=pending,
        daily_ohlc_dd_lower=lo_dd.max_dd,
        daily_ohlc_dd_upper=hi_dd.max_dd,
        regimes={
            r: dict(days=regime_days[r], linked_return=f - 1)
            for r, f in factors.items()
        },
        years={str(k): v - 1 for k, v in yearly.items()},
    )
    if hourly is not None:
        ans.update(
            hourly_verified_days=hourly_covered,
            hourly_with_daily_fallback_dd_lower=hourly_lo.max_dd,
            hourly_with_daily_fallback_dd_upper=hourly_hi.max_dd,
        )
    return ans, led
