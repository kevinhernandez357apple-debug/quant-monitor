"""Paired XAU CFD and collateralized EUR margin transfer of the preregistered entry gate."""

import json
import math
from bisect import bisect_left, bisect_right
from datetime import date, datetime, timedelta, timezone
from functools import partial
from types import SimpleNamespace

import numpy as np
from scipy.optimize import brentq

from lean.gold import engine
from lean.gold.astra_funding import calendar
from lean.gold.grid import convert
from lean.multi03.core import Market, file_for, recovery, signals
from lean.multi03.core import save as save_compressed
from lean.multi04.longcash import targets

from .margin_sources import END, FIRST, LOCAL, OUT, STATE, save, sha

DAY = 86400
PROTOCOL = json.loads((OUT / "protocollo.json").read_text())
VT = Market("GLOBAL", file_for("GLOBAL"))


def checked(path, expected):
    if sha(path.read_bytes()) != expected:
        raise ValueError(("snapshot", path.name))


def inputs(asset):
    if asset == "XAUUSD":
        p = STATE / "gold/data/XAUUSD.npz"
        checked(p, PROTOCOL["hashes"]["XAUUSD_H1_npz"])
    else:
        src = STATE / "forex/fx-h1/EURUSD.csv.gz"
        expected = PROTOCOL["hashes"]["EURUSD_H1_csv_gz"]
        checked(src, expected)
        p = LOCAL / (expected + ".npz")
        if not p.exists():
            convert(src, p)
    with np.load(p, allow_pickle=False) as z:
        bars = {k: z[k] for k in z.files}
    if np.any(np.diff(bars["time"]) <= 0) or np.any(bars["time"] % 3600):
        raise ValueError("grid")
    return bars


def schedule(bars):
    tt = bars["time"]
    mask = (
        (tt % DAY == 15 * 3600)
        & (tt + 3600 - bars["last_tick_utc"] <= 300)
        & (bars["ticks"] >= 2)
        & (bars["minutes_rejected"] == 0)
    )
    # The weekday is obtained only from the UTC bar label.
    mask &= ((tt // DAY + 3) % 7) < 5
    # Earlier isolated FX observations precede a multi-year quotation gap.
    mask &= tt // DAY >= engine.day_number("2009-05-25")
    ix = np.flatnonzero(mask)
    days = [engine.as_date(int(x // DAY)) for x in tt[ix]]
    close = (bars["ask_close"][ix] + bars["bid_close"][ix]) * 0.5
    parent, w = signals(days, close, "MOM12")
    gate, _ = targets(parent, close, "gate", False)
    strength = np.full(len(close), np.nan)
    strength[126:] = close[126:] / close[:-126]
    first = max(126, w - 1)
    if days[first] > date(2011, 1, 3):
        raise ValueError("incomplete warmup")
    reg = {
        d: ("bull" if r > 1.1 else "bear" if r < 0.9 else "sideways")
        for d, r in zip(days[first:], strength[first:])
    }
    equality = int(
        np.sum((strength == 0.90) & (parent == 1) & (np.r_[0.0, parent[:-1]] == 0))
    )
    return {
        "days": days,
        "close": close,
        "last": bars["last_tick_utc"][ix],
        "time": tt[ix] + 3600,
        "parent": parent,
        "gate": gate,
        "pac": np.ones(len(close)),
        "first": first,
        "reg": reg,
        "equal": equality,
    }


def orders(s, which, left, right, monthly):
    book = {}
    prior = None
    month = None
    v = s[which]
    for i in range(bisect_left(s["days"], left), bisect_right(s["days"], right)):
        d = s["days"][i]
        current = v[i]
        first_of_month = (d.year, d.month) != month
        if which == "pac":
            submit = prior is None or (monthly and first_of_month)
        else:
            submit = prior != current or (monthly and first_of_month and current > 0)
        if submit:
            style = (
                "new_cash"
                if current > 0 and (which == "pac" or current == prior)
                else "target"
            )
            book[int(s["time"][i])] = {
                "decision_time": float(s["last"][i]),
                "target": float(current),
                "style": style,
            }
        prior = current
        month = (d.year, d.month)
    return book


class ForexRate:
    def __init__(self, r):
        self.days = r["days"]
        self.charge = r["long"]
        self.short = r["short"]

    def cashflow(self, units, mark):
        return abs(units) * (self.charge if units >= 0 else self.short) / 100000


class Collateral(engine.Account):
    def __init__(self, costs, asset, charge_per_million, rates, step):
        super().__init__(SimpleNamespace(**vars(costs)))
        self.rates = rates
        self.step = step
        self.ppm = charge_per_million if asset == "EURUSD" else 0.0

    def mark(self, bid, ask):
        super().mark(bid, ask)
        if self.ppm:
            self.costs.commission = (bid + ask) * 0.5 * self.ppm / 1e6

    def finance(self, t, nights, mark):
        if self.rates is None:
            super().finance(t, nights, mark)
            return
        rate = self.rates[int(t)]
        if self.qty:
            signed = rate.cashflow(self.qty * self.step, mark / self.step)
            self.cash += signed
            self.cost["funding"] -= signed
            self.episode_pnl += signed
            self.funding.append([t, self.qty, mark, rate.days, signed])


def risk_from_tickets(a, bars, plan, metric, step, tariff, asset, posted):
    events = []
    for t, amount, nav in a["flows"]:
        events.append((t, 1, amount, 0, amount / nav))
    for t in a["trades"]:
        delta = t["qty"]
        out = delta * t["fill"] + t["commission"] + t["slippage"] + t["spread_stress"]
        events.append((t["fill_time"], 2, -out, delta, 0))
    for x in a["funding"]:
        events.append((x[0], 0, x[-1] if posted else -x[-1], 0, 0))
    events.sort()
    cash = [10000.0]
    q = [0]
    unit = [10000.0]
    ts = []
    for t, _, move, dq, issue in events:
        ts.append(t)
        cash.append(cash[-1] + move)
        q.append(q[-1] + dq)
        unit.append(unit[-1] * (1 + issue))
    if (
        abs(cash[-1] - a["summary"]["residual_cash"]) > 1e-6
        or q[-1] != a["summary"]["position_oz"]
    ):
        raise ValueError("independent tickets disagree")
    si = np.searchsorted(bars["time"], plan.hours)
    stamp = plan.first_ticks
    rows = np.searchsorted(ts, stamp, side="right")
    c = np.array(cash)[rows]
    pos = np.array(q)[rows]
    u = np.array(unit)[rows]
    bid_lo, bid_hi = bars["bid_low"][si], bars["bid_high"][si]
    if np.any(pos < 0):
        raise ValueError("Unexpected short")
    prev_half = (plan.bars["ask_open"] - plan.bars["bid_open"]) / 2
    fixed = metric.slippage + metric.spread_markup * prev_half
    ppm = (30.0 if tariff == "base" else 60.0) if asset == "EURUSD" else 0.0

    def unit_at(price):
        commission = price * ppm / 1e6 if ppm else metric.commission
        return (c + pos * (price - fixed - commission)) / u

    lows, highs = unit_at(bid_lo), unit_at(bid_hi)
    hi = np.maximum.accumulate(np.r_[1.0, highs])
    minimum = float(np.max(1 - lows / hi[:-1], initial=0))
    maximum = float(np.max(1 - lows / hi[1:], initial=0))
    return {
        "lower": minimum,
        "upper": maximum,
        "quantity_cash_reconciliation_usd": abs(
            cash[-1] - a["summary"]["residual_cash"]
        ),
        "min_bid_equity_over_notional": float(
            np.min(
                (c[pos > 0] + pos[pos > 0] * bid_lo[pos > 0])
                / (pos[pos > 0] * bid_lo[pos > 0])
            )
        )
        if pos.max() > 0
        else None,
    }


def irr(first, last, flows, final):
    n = (last - first).days + 1
    a = [(float(v), (last - d).days / 365.25 + 1 / 365.25) for d, v in flows]

    def f(x):
        return (
            10000 * math.exp(x * n / 365.25)
            + sum(v * math.exp(max(-600, min(600, x * t))) for v, t in a)
            - final
        )

    return math.expm1(brentq(f, -1.0, 5.0))


def regime_stats(curve, s, l, r):
    prev = 1.0
    out = {}
    ddays = list(s["reg"])
    index_by_day = {date.fromisoformat(row[0]): row[3] for row in curve}
    for n in range((r - l).days + 1):
        d = l + timedelta(days=n)
        idx = index_by_day.get(d, prev)
        last = ddays[bisect_left(ddays, d) - 1]
        regime = s["reg"][last]
        rec = out.setdefault(regime, {"days": 0, "product": 1.0})
        rec["days"] += 1
        rec["product"] *= idx / prev
        prev = idx
    for rec in out.values():
        rec["linked_return"] = rec.pop("product") - 1
    return out


def account(asset, role, s, plan, raw, tariff, deposit, rates, step, l, r):
    met = engine.SCENARIOS["base" if tariff == "base" else "adverse"]
    PPM = 30 if tariff == "base" else 60
    if asset == "XAUUSD":
        met = engine.Costs(
            met.commission * step,
            met.slippage * step,
            met.spread_markup,
            0.05 if tariff == "base" else 0.08,
            0.02,
        )
    else:
        met = engine.Costs(
            0.0,
            (0.15 if tariff == "base" else 0.50) * 0.0001 * step,
            0.0,
            0.04 if tariff == "base" else 0.10,
            0.04,
        )
    book = orders(s, role, l, r, deposit)
    result = engine._account(
        plan,
        book,
        deposit,
        met,
        False,
        account_factory=partial(
            Collateral, asset=asset, charge_per_million=PPM, rates=rates, step=step
        ),
    )
    summary = result["summary"].copy()
    curve = result["curve"]
    funds = [
        (datetime.fromtimestamp(t, timezone.utc).date(), amt)
        for t, amt, nav in result["flows"]
    ]
    risk = risk_from_tickets(
        result, raw, plan, met, step, tariff, asset, rates is not None
    )
    tickets = result["trades"]
    ft = [v["fill_time"] for v in tickets]
    totals = 0.0
    nfund = 0
    max_age = None
    max_gap = 0.0
    fticks = plan.bars["last_tick_utc"]
    for cut, kind, nights, mark in plan.events:
        if kind:
            continue
        j = bisect_left(ft, cut) - 1
        q = tickets[j]["position"] if j >= 0 else 0
        if not q:
            continue
        if rates is not None:
            rr = rates[int(cut)]
            expected = rr.cashflow(q * step, mark / step)
            if rr.days > 0:
                k = np.searchsorted(fticks, cut, side="left") - 1
                age = float(cut - fticks[k])
                max_age = max(age, max_age or 0.0)
        else:
            expected = (
                -abs(q)
                * mark
                * (met.long_rate if q > 0 else met.short_rate)
                * nights
                / 365
            )
        totals += expected
        nfund += 1
    if abs(totals + summary["costs"]["funding"]) > 1e-6:
        raise ValueError("funding independent quantities at resets")
    daily = np.array([row[3] for row in curve])
    max_gap = max(
        (
            t["fill_time"] - t["decision_time"]
            for t in tickets
            if t["decision_time"] is not None
        ),
        default=0.0,
    )
    # Recovery duration in calendar days rather than quote observations.
    timeline = [l - timedelta(days=1)] + [date.fromisoformat(c[0]) for c in curve]
    unit = np.r_[1.0, daily]
    draw = 1 - unit / np.maximum.accumulate(unit)
    i = int(draw.argmax())
    peak = int(np.flatnonzero(unit[: i + 1] >= np.max(unit[: i + 1]))[-1])
    above = np.flatnonzero(unit[i:] >= unit[peak])
    end = i + int(above[0]) if len(above) else len(unit) - 1
    if any(
        t["decision_time"] is not None and t["fill_time"] <= t["decision_time"]
        for t in result["trades"]
    ):
        raise ArithmeticError("noncausal fill")
    summary["position_steps"] = summary.pop("position_oz")
    return dict(
        **summary,
        annual=result["annual"],
        cagr=(1 + summary["twr"]) ** (365.25 / ((r - l).days + 1)) - 1,
        xirr=irr(l, r, funds, summary["final"]),
        dd_recovery_calendar_days=(timeline[end] - timeline[peak]).days,
        unrecovered=not bool(len(above)),
        hourly_bid_risk=risk,
        regimes=regime_stats(curve, s, l, r),
        flow_dates=[[str(d), amt] for d, amt in funds],
        flow_count=len(funds),
        signal_orders=len(book),
        funding_recheck_usd=abs(totals + summary["costs"]["funding"]),
        held_reset_events=nfund,
        oldest_positive_posted_funding_mark_seconds=max_age,
        max_signal_fill_delay_s=max_gap,
    )


def vt(l, r, flow_dates, tariff, s):
    dates = VT.dates
    px = VT.series.prices
    flows = {date.fromisoformat(d): int(x) for d, x in flow_dates}
    cash = 10000.0
    units = 0.0
    shares = 10000.0
    fee, flat = (0.0003, 1.0) if tariff == "base" else (0.0006, 2.0)
    last = 1.0
    curve = []
    annual = {}
    prev = 1.0
    spent = 0.0
    orders = 0
    for t in range((r - l).days + 1):
        d = l + timedelta(days=t)
        i = bisect_right(dates, d) - 1
        price = px[i]
        yprice = px[bisect_left(dates, d) - 1]
        flow = flows.get(d, 0)
        before = cash + max(0.0, units * yprice * (1 - fee) - flat)
        if flow:
            shares += flow / (before / shares)
            cash += flow
        if dates[i] == d and cash > flat:
            cost = max(0.0, (cash - flat) / (1 + fee))
            units += cost / price
            spent += cost * fee + flat
            orders += 1
            cash = 0.0
        wealth = cash + max(0.0, units * price * (1 - fee) - flat)
        last = wealth / shares
        curve.append([str(d), wealth, flow, last])
        key = str(d.year)
        annual[key] = annual.get(key, 1.0) * last / prev
        prev = last
    idx = np.array([x[3] for x in curve])
    dd = recovery(idx)
    return {
        "final": wealth,
        "contributed": 10000 + sum(flows.values()),
        "cagr": last ** (365.25 / len(curve)) - 1,
        "twr": last - 1,
        "xirr": irr(l, r, list(flows.items()), wealth),
        "drawdown": dd[0],
        "executions": orders,
        "commission": spent,
        "annual": {y: v - 1 for y, v in annual.items()},
        "regimes": regime_stats(curve, s, l, r),
    }


def main():
    src = STATE / "gold/GOLD-01/verifiche/fonti-20261128"
    hashes = PROTOCOL["hashes"]["GOLD_calendars"]
    for name, h in hashes.items():
        checked(src / name, h)
    checked(file_for("GLOBAL"), PROTOCOL["hashes"]["VT_csv"])
    gcal = {e: calendar(src, e) for e in ("jp", "bvi")}
    eurfile = LOCAL / "eurusd-financing.json"
    checked(
        eurfile,
        json.loads((OUT / "finanziamento-eurusd.json").read_text())["output_sha256"],
    )
    ecal = {v["cut"]: ForexRate(v) for v in json.loads(eurfile.read_bytes())}
    rows = []
    health = {}
    bench = {}
    for asset, step in [("XAUUSD", 1.0), ("EURUSD", 1000.0)]:
        bars = inputs(asset)
        s = schedule(bars)
        sessions = s["days"]
        health[asset] = {
            "first_sample": str(sessions[0]),
            "last_sample": str(sessions[-1]),
            "sessions": len(sessions),
            "first_warm_date": str(sessions[s["first"]]),
            "exact_boundary_entries": s["equal"],
            "bars": len(bars["time"]),
            "price_hour": "15:00 to 16:00 UTC, last tick in final 5 min",
        }
        # Change the unit of account to one collateralized trading increment.
        # Underlying inventory is always reported as number of steps separately.
        for k in (
            "bid_open",
            "bid_high",
            "bid_low",
            "bid_close",
            "ask_open",
            "ask_high",
            "ask_low",
            "ask_close",
        ):
            bars[k] = bars[k] * step
        blocks = [
            ("proxy-2011", date(2011, 1, 3), None),
            ("BVI-posted", FIRST, gcal["bvi"] if asset == "XAUUSD" else ecal),
        ]
        if asset == "XAUUSD":
            blocks.append(("JP-posted", date(2022, 8, 1), gcal["jp"]))
        for label, l, rates in blocks:
            r = END
            plan = engine.prepare(bars, l, r)
            actual_first = datetime.fromtimestamp(
                plan.first_ticks[0], timezone.utc
            ).date()
            if actual_first != l:
                raise ValueError(("missing initial date", l, actual_first))
            resets = [int(t) for t, kind, _, _ in plan.events if kind == 0]
            if rates is not None and set(resets) - rates.keys():
                raise ArithmeticError("missing funding calendar")
            entry = (
                (s["parent"] > 0)
                & (np.r_[0.0, s["parent"][:-1]] == 0)
                & (np.array(s["days"]) >= l)
                & (np.array(s["days"]) <= r)
            )
            desc = {
                "native_entry_edges": int(entry.sum()),
                "refused_entry_edges": int((entry & (s["gate"] == 0)).sum()),
                "refused_signal_days": [
                    d.isoformat() for d in np.array(s["days"])[entry & (s["gate"] == 0)]
                ],
                "differing_target_observations": int(
                    np.sum(
                        (s["gate"] != s["parent"])
                        & (np.array(s["days"]) >= l)
                        & (np.array(s["days"]) <= r)
                    )
                ),
            }
            for tar in ["base", "adverse"]:
                for dep in [0, 500]:
                    roles = {
                        role: account(
                            asset, role, s, plan, bars, tar, dep, rates, step, l, r
                        )
                        for role in ("parent", "gate", "pac")
                    }
                    if (
                        not roles["parent"]["flow_dates"]
                        == roles["gate"]["flow_dates"]
                        == roles["pac"]["flow_dates"]
                    ):
                        raise ValueError("flows mismatch")
                    for role in ("parent", "gate"):
                        roles[role].pop("flow_dates")
                    flows = roles["pac"]["flow_dates"]
                    bkey = (asset, l, r, tar, dep)
                    bench[bkey] = vt(l, r, flows, tar, s)
                    rows.append(
                        dict(
                            asset=asset,
                            window=label,
                            start=str(l),
                            end=str(r),
                            monthly_usd=dep,
                            tariff=tar,
                            pricing_unit="oz" if asset == "XAUUSD" else "1000 EUR",
                            reset_count=len(resets),
                            gating=desc,
                            **roles,
                            vt=bench[bkey],
                        )
                    )
            print(asset, label, desc, flush=True)
    save_compressed(OUT / "conti.json.gz", rows)
    save(OUT / "campione.json", health)


if __name__ == "__main__":
    main()
