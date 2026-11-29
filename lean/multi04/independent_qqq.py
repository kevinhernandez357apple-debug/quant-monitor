"""QQQ market-prints check: prior-day signals, shares, cash dividends and receivables."""

from bisect import bisect_left
from collections import defaultdict
from datetime import datetime, timezone
import json
from math import floor
from .independent_inputs import OUT, STORE, STOP, check, normalized, sha
from .independent_run import COMMON, PRIVATE, write
from .independent_wallet import DAY, Draw, date, signals


def instruments():
    blobs = STORE / "multi03/source-blobs"
    names = ["etf-QQQ-yahoo", "qqq-invesco-distributions"]
    decoded = {}
    for key in names:
        p = blobs / (key + ".raw")
        rec = json.loads(p.with_suffix(".json").read_bytes())
        check(p, rec["sha256"])
        decoded[key] = json.loads(p.read_bytes())
    y = decoded[names[0]]["chart"]["result"][0]
    if y["meta"]["symbol"] != "QQQ":
        raise ValueError("wrong market")

    def day(stamp):
        return datetime.fromtimestamp(stamp, timezone.utc).date()

    split_days = [day(r["date"]) for r in y["events"]["splits"].values()]
    if any(COMMON <= d <= STOP for d in split_days):
        raise ValueError("check split first")
    bars = {}
    qu = y["indicators"]["quote"][0]
    for i, t in enumerate(y["timestamp"]):
        d = day(t)
        if d <= STOP and all(
            qu[k][i] is not None for k in ("open", "high", "low", "close")
        ):
            bars[d] = tuple(
                qu[k][i] for k in ("open", "high", "low", "close", "volume")
            )
    source = decoded[names[1]]
    if source["cusip"] != "46090E103":
        raise ValueError("wrong CUSIP")
    events = {}
    for r in source["distributions"]:
        ex, pay, amount = (
            date.fromisoformat(r["exDate"]),
            date.fromisoformat(r["payDate"]),
            float(r["distributionAmountPerUnit"]),
        )
        if pay < ex or (ex in events and pay != events[ex][0]):
            raise ValueError(ex)
        events[ex] = (pay, amount + events.get(ex, (pay, 0.0))[1])
    yahoo = {
        day(r["date"]): r["amount"]
        for r in y["events"]["dividends"].values()
        if COMMON <= day(r["date"]) <= STOP
    }
    if set(yahoo) - set(events):
        raise ValueError("Yahoo ex-date absent in issuer schedule")
    issuer_only = {
        str(d): {"pay": str(pay), "per_share": amount}
        for d, (pay, amount) in events.items()
        if COMMON <= d <= STOP and d not in yahoo
    }
    return (
        bars,
        events,
        dict(
            matched_distribution_dates=len(yahoo),
            issuer_only_included=issuer_only,
            maximum_difference_per_share=max(
                abs(x - events[d][1]) for d, x in yahoo.items()
            ),
            dates_after_last_split=True,
            inputs={key: sha(blobs / (key + ".raw")) for key in names},
        ),
    )


def book(
    bars,
    events,
    goal_dates,
    goals,
    start,
    end,
    tariff,
    contribution,
    fill_at,
    whole,
    dividend_mode="pay_drip",
):
    cash, units, receivable = 10000.0, 0.0, 0.0
    payables = defaultdict(float)
    intralo, intrahi = Draw(), Draw()
    last_goal = None
    waiting = True
    unpaid_income = 0.0
    fractional_budget = 0.0
    fee, flat = (
        (0.0003, 1.0)
        if tariff == "base"
        else ((0.0006, 2.0) if tariff == "stress" else (0.0, 0.0))
    )
    nav_prev = 10000.0
    tw = 1.0
    draw = Draw()
    fees = income = paid = 0.0
    orders = []
    nflows = 0
    marks = []
    prior_days = sorted(bars)
    last_close = bars[prior_days[bisect_left(prior_days, start) - 1]][3]
    d = start
    while d <= end:
        inflow = contribution if d > start and d.day == 1 else 0.0
        if inflow:
            cash += inflow
            nflows += 1
            waiting = True
        if d in events and dividend_mode != "none":
            pay, per_share = events[d]
            if dividend_mode == "ex_drip":
                pay = d
            entitlement = units * per_share
            receivable += entitlement
            payables[pay] += entitlement
            income += entitlement
        paid_today = payables.pop(d, 0.0)
        cash += paid_today
        unpaid_income += paid_today
        receivable -= paid_today
        paid += paid_today
        denom = nav_prev + inflow

        def intraday(bar):
            scale = tw / denom

            def mark(px):
                return scale * (
                    cash + receivable + max(0.0, units * px * (1 - fee) - flat)
                )

            o, h, l, c, _ = bar
            for bound, upper in ((intralo, False), (intrahi, True)):
                bound.mark(mark(o))
                bound.interval(mark(l), mark(h), upper)
                bound.mark(mark(c))

        if d in bars:
            bar = bars[d]
            if fill_at == "close":
                intraday(bar)
            pos = bisect_left(goal_dates, d) - 1
            if pos < 0 and (
                goals[0] not in (0.75, 1.0) or any(v != goals[0] for v in goals)
            ):
                raise ArithmeticError("no prior signal date")
            w = goals[max(0, pos)]
            price = bar[0 if fill_at == "open" else 3]
            rebalance = waiting or w != last_goal
            if rebalance or unpaid_income:
                fractional_budget += (
                    unpaid_income * w if dividend_mode != "cash" else 0.0
                )
                if rebalance:
                    delta = w * (cash + units * price - flat) - units * price
                    sign = 1 if delta > 0 else -1
                    wanted = abs(delta / (price * (1 + sign * w * fee)))
                else:
                    sign = 1
                    wanted = (
                        max(0.0, min(cash, fractional_budget) - flat)
                        / (price * (1 + fee))
                        if dividend_mode != "cash"
                        else 0.0
                    )
                qty = min(
                    wanted,
                    max(0.0, cash - flat) / (price * (1 + fee)) if sign > 0 else units,
                )
                if whole:
                    qty = floor(qty + 1e-12)
                if qty * price > flat:
                    charge = flat + qty * price * fee
                    cash -= sign * qty * price + charge
                    units += sign * qty
                    if cash < -1e-7 or units < -1e-8:
                        raise ArithmeticError("short/borrow")
                    cash = max(0.0, cash)
                    units = max(0.0, units)
                    fees += charge
                    orders.append(
                        [
                            str(d),
                            str(goal_dates[pos]) if pos >= 0 else None,
                            w,
                            sign,
                            qty,
                            price,
                            charge,
                            cash,
                            units,
                            receivable,
                        ]
                    )
                if rebalance:
                    fractional_budget = max(
                        0.0, min(cash, w * (cash + units * price) - units * price)
                    )
                elif qty * price > flat:
                    fractional_budget = max(
                        0.0, fractional_budget - qty * price - charge
                    )
                waiting = False
                last_goal = w
                unpaid_income = 0.0
            if fill_at == "open":
                intraday(bar)
            last_close = bar[3]
        nav = cash + receivable + max(0.0, units * last_close * (1 - fee) - flat)
        tw *= nav / denom
        draw.mark(tw)
        intralo.mark(tw)
        intrahi.mark(tw)
        nav_prev = nav
        marks.append(tw)
        d += DAY
    return dict(
        start=str(start),
        end=str(end),
        cagr=tw ** (365.25 / len(marks)) - 1,
        twr=tw - 1,
        dd=draw.max_dd,
        intraday_dd_lower=intralo.max_dd,
        intraday_dd_upper=intrahi.max_dd,
        final=nav,
        fees=fees,
        orders=len(orders),
        distributions_earned=income,
        distributions_received=paid,
        outstanding_income=receivable,
        contributed=10000.0 + nflows * contribution,
        cash_final=cash,
        shares_final=units,
    ), orders


def main():
    bars, events, metadata = instruments()
    rows = []
    sources = {
        name: normalized("NASDAQ100", None if name == "PRIMARY" else name)[0]
        for name in ("PRIMARY", "YAHOO_TR", "INVESCO_NAV")
    }
    labels = ["PAC", "PAC75", "PACvol12", "MOM12", "MOM12:gate"]
    signals_by = {
        (name, label): signals(data, label, False)
        for name, data in sources.items()
        for label in labels
    }
    matched = max(COMMON, *(s[2] for s in signals_by.values()))
    cutoff = min(STOP, max(bars), *(max(data) for data in sources.values()))
    for (name, label), (weights, _, warm) in signals_by.items():
        for start in sorted({max(COMMON, warm), matched}):
            for tariff in ("base", "stress"):
                for dep in (0, 500):
                    for fill_at in ("open", "close"):
                        for integer in (False, True):
                            row, orders = book(
                                bars,
                                events,
                                list(sources[name]),
                                weights,
                                start,
                                cutoff,
                                tariff,
                                dep,
                                fill_at,
                                integer,
                            )
                            key = "_".join(
                                map(
                                    str,
                                    [
                                        name,
                                        label.replace(":", "-"),
                                        start,
                                        tariff,
                                        dep,
                                        fill_at,
                                        integer,
                                    ],
                                )
                            )
                            fp = write(
                                PRIVATE / "QQQ-executions" / (key + ".json.gz"),
                                orders,
                                True,
                            )
                            rows.append(
                                dict(
                                    asset="NASDAQ100",
                                    signal=name,
                                    rule=label,
                                    fill=fill_at,
                                    integer=integer,
                                    tariff=tariff,
                                    deposit=dep,
                                    book=row,
                                    fill_receipt=fp,
                                )
                            )
    write(OUT / "QQQ-eseguiti.json.gz", rows, True)
    write(
        OUT / "QQQ-eseguiti-fonti.json",
        dict(
            metadata,
            common_all=str(matched),
            accounts=len(rows),
            private_execution_columns=[
                "day",
                "previous_signal_day",
                "target",
                "side",
                "qty",
                "fill_price",
                "fee",
                "cash",
                "remaining_units",
                "dividend_receivable",
            ],
        ),
    )
    effects = []
    for label in ["PAC", "PAC75", "MOM12", "MOM12:gate"]:
        weights, _, warm = signals_by["PRIMARY", label]
        for dividend_mode in ["none", "cash", "pay_drip", "ex_drip"]:
            for integer in (False, True):
                for fill_at in ["open", "close"]:
                    for tariff in ["free", "base"]:
                        row, _ = book(
                            bars,
                            events,
                            list(sources["PRIMARY"]),
                            weights,
                            max(COMMON, warm),
                            cutoff,
                            tariff,
                            0,
                            fill_at,
                            integer,
                            dividend_mode,
                        )
                        effects.append(
                            dict(
                                rule=label,
                                fill=fill_at,
                                integer=integer,
                                dividends=dividend_mode,
                                tariff=tariff,
                                book=row,
                            )
                        )
    write(OUT / "QQQ-attribuzione.json.gz", effects, True)
    print("QQQ prints", len(rows), len(effects), flush=True)


if __name__ == "__main__":
    main()
