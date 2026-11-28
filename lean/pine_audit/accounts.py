"""Replay exposure instructions known at a close on the next observed open."""
from collections import defaultdict
from datetime import datetime, timezone
import math


def simulate(bars, decisions, start, end, monthly, fee, increment=1e-8, *, initial_long=False, min_quantity=0., min_notional=0.):
    """Long/cash with identical flows and end liquidation reserve. No external order I/O."""
    assert 0 <= fee < 1 and increment > 0
    cash = equity = supplied = 10_000.
    position = 0.
    units = 10_000.
    peak_unit = 1.
    max_dd = exposed = total_seconds = costs = 0.
    last_ts = last_weight = None
    last_month = request = None
    invested = initial_long
    fills = signals = 0
    annual = defaultdict(list)
    for stamp, opening, high, low, closing, volume in bars:
        day = datetime.fromtimestamp(stamp, timezone.utc)
        if not start <= day.date() <= end:
            continue
        if last_ts is not None:
            dt = stamp - last_ts
            exposed += last_weight * dt
            total_seconds += dt
        new_month = last_month != (day.year, day.month)
        if new_month:
            if last_month is not None and monthly:
                nav = cash + position * opening * (1-fee)
                units += monthly / (nav/units)
                cash += monthly
                supplied += monthly
            last_month = day.year,day.month
        if request is not None:
            invested = request
        if invested and (new_month or request is not None):
            qty = math.floor(cash / (opening*(1+fee)*increment))*increment
        else:
            qty = 0. if invested else -position
        if abs(qty) >= max(min_quantity, increment*(1-1e-7)) and abs(qty)*opening >= min_notional:
            fee_amount = abs(qty)*opening*fee
            cash -= qty*opening + fee_amount
            position += qty
            costs += fee_amount
            fills += 1
        equity = cash + position*closing*(1-fee)
        if equity<=0 or cash < -1e-6:
            raise ArithmeticError('Cash or equity below the funded model limit')
        unit = equity / units
        peak_unit=max(peak_unit,unit)
        max_dd=max(max_dd,1-unit/peak_unit)
        last_weight=position*closing*(1-fee)/equity
        last_ts=stamp
        request=decisions.get(stamp)
        signals += request is not None
        annual[day.year].append(unit)
    if not annual:
        raise ValueError('No market coverage')
    prev=1.
    years={}
    for y,v in annual.items():
        years[str(y)]=v[-1]/prev-1
        prev=v[-1]
    return dict(final=equity,contributed=supplied,twr=equity/units-1,mdd=max_dd,
                exposure=exposed/total_seconds if total_seconds else None,fees_paid=costs,
                liquidation_reserve=position*closing*fee,executions=fills,signal_closes=signals,annual=years)
