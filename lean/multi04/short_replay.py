"""Causal one-instrument USD-M replay; both derivative paths differ only off signal."""

import csv
import json
import math
from bisect import bisect_right
from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache

import numpy as np

from lean.multi03.core import Market, annual_irr, file_for, recovery
from lean.multi03.core import save as public_save
from lean.multi03.leader_feeds import child

from .short_data import (
    DAY,
    END,
    HOUR,
    OUT,
    ROOT,
    START,
    dates,
    digest,
    dump,
    timestamp,
)

CONFIGS = [
    ("ETH", "EMA16"),
    ("ETH", "EMA16-confirm2"),
    ("BTC", "EMA16"),
    ("BTC", "MOM12"),
]
COSTS = {"base": (0.0005, 0.00025, 0.0002), "stress": (0.001, 0.001, 0.001)}
EPOCH = date(1970, 1, 1)


def source_bars(asset):
    meta = json.loads((OUT / "sources.json").read_text())["products"][asset + "USDT"]
    path = ROOT / (asset + "USDT.csv")
    if digest(path.read_bytes()) != meta["sha256"]:
        raise ValueError("mismatched price data")
    by_day = defaultdict(list)
    with path.open() as f:
        for r in csv.DictReader(f):
            t = int(r["hour"])
            d = EPOCH + timedelta(days=t // DAY)
            by_day[d].append(
                (
                    t,
                    float(r["open"]),
                    *[
                        float(r[x])
                        for x in ("mark_open", "mark_high", "mark_low", "mark_close")
                    ],
                    float(r["rate"]) if r["rate"] else None,
                    float(r["settlement_mark"]) if r["settlement_mark"] else None,
                )
            )
    return by_day, meta


def periods(books):
    result = {}
    diagnostics = {}
    for label, minimum, require_mark in (
        ("extended", START, False),
        ("published_settlement_marks", date(2024, 1, 1), True),
    ):
        blocks = []
        gap_days = []
        run = None
        for d in dates(minimum, END):
            adequate = True
            for book, _ in books.values():
                bars = book[d]
                if [b[0] for b in bars] != list(
                    range(timestamp(d), timestamp(d) + DAY, HOUR)
                ):
                    adequate = False
                    break
                if any(
                    (b[6] is None) != (h % 8 != 0)
                    or (require_mark and h % 8 == 0 and b[7] is None)
                    for h, b in enumerate(bars)
                ):
                    adequate = False
                    break
            if adequate and run is None:
                run = d
            if not adequate:
                gap_days.append(str(d))
                if run is not None:
                    blocks.append((run, d - timedelta(days=1)))
                    run = None
        if run is not None:
            blocks.append((run, END))
        if not blocks:
            raise ValueError((label, "no common continuous dates"))
        result[label] = max(blocks, key=lambda b: ((b[1] - b[0]).days, b[1]))
        diagnostics[label] = {
            "common_complete_segments": [[str(x), str(y)] for x, y in blocks],
            "excluded_days": gap_days,
            "selected": list(map(str, result[label])),
            "selection": "Longest contiguous fully covered common window. Later end breaks ties.",
        }
    return result, diagnostics


def margin_function(terms, tariff):
    tiers = terms["tiers"]["riskBrackets"]
    cutoffs = [float(x["bracketNotionalCap"]) for x in tiers]
    clear = float(terms["contract"]["liquidationFee"])

    def minimum(notional):
        i = min(bisect_right(cutoffs, notional), len(tiers) - 1)
        tier = tiers[i]
        if notional > cutoffs[-1]:
            raise ValueError("beyond listed tiers")
        due = notional * float(tier["bracketMaintenanceMarginRate"]) - float(
            tier["cumFastMaintenanceAmount"]
        )
        return (
            max(due, notional * 0.1) if tariff == "stress" else due
        ) + clear * notional

    return minimum


@lru_cache(maxsize=1)
def at_execution_quotes():
    data = json.loads((OUT / "spread-verifica.json").read_text())
    return {
        (s["receipt"]["symbol"], date.fromisoformat(s["receipt"]["day"])): s[
            "first_at_or_after"
        ]
        for s in data["observations"]
    }


def run(m, rule, by_day, terms, fx, lower, upper, tariff, deposit, inactive, daily_trace=None):
    fee, impact, convert = COSTS[tariff]
    filters = {v["filterType"]: v for v in terms["contract"]["filters"]}
    lot = filters["MARKET_LOT_SIZE"]
    step = float(lot["stepSize"])
    mint = float(filters["MIN_NOTIONAL"]["notional"])
    minqty = float(lot["minQty"])
    maxqty = float(lot["maxQty"])
    price_tick = float(filters["PRICE_FILTER"]["tickSize"])
    margin = margin_function(terms, tariff)
    q = intercept = 0.0
    shares = 10000.0
    prior_state = None
    prev_index = 1.0
    book_matches = []
    reference = at_execution_quotes()
    pmax = 1.0
    intramin = 0.0
    intra_upper = 0.0
    least_margin = math.inf
    max_leverage = 0.0
    halted = False
    liq = None
    turnover = trading_fees = slip_usd = funding_usd = conv_usd = 0.0
    fund_error = 0.0
    exact_count = approx_count = 0
    skip = trades = 0
    daily = []
    years = {}
    regimes = {}
    gross = short_days = long_days = 0.0
    funded = realized = commissions = paid_funding = entry = largest_gap = 0.0

    def unit(mark, xrate):
        reserve = abs(q) * mark * (fee + impact)
        return (intercept + q * mark - reserve) * xrate * (1 - convert) / shares

    for d in dates(lower, upper):
        day_fx = fx[str(d)]
        prev_fx = fx[str(d - timedelta(days=1))]
        k = bisect_right(m.dates, d - timedelta(days=1)) - 1
        if k < 126 or d < m.starts[rule]:
            raise ValueError((d, "warmup"))
        regime_return = m.series.prices[k] / m.series.prices[k - 126] - 1
        regime = (
            "bull"
            if regime_return > 0.1
            else ("bear" if regime_return < -0.1 else "sideways")
        )
        target = 1.0 if m.raw[rule][k] else inactive
        day_amount = 0
        for h, b in enumerate(by_day[d]):
            _, trade, mo, mh, ml, mc, rate, settled = b
            if rate is not None and q:
                source_mark = mo if settled is None else settled
                payment = -q * source_mark * rate
                paid_funding += payment
                intercept += payment
                funding_usd += payment * prev_fx
                if settled is None:
                    approx_count += 1
                    fund_error += (
                        abs(q * rate) * max(abs(mh - mo), abs(ml - mo)) * prev_fx
                    )
                else:
                    exact_count += 1
            if q and intercept + q * mo <= margin(abs(q) * mo):
                raise ArithmeticError(
                    (d, h, "position insolvent before transfer/rebalance")
                )
            if h == 1:
                day_amount = 10000 if d == lower else (deposit if d.day == 1 else 0.0)
                if day_amount:
                    if d != lower:
                        nav_usd = (
                            (intercept + q * mo - abs(q) * mo * (fee + impact))
                            * prev_fx
                            * (1 - convert)
                        )
                        if nav_usd <= 0:
                            raise ArithmeticError("insolvent flow")
                        shares += day_amount / (nav_usd / shares)
                    funded += day_amount / (prev_fx * (1 + convert))
                    intercept += day_amount / (prev_fx * (1 + convert))
                    conv_usd += day_amount * convert / (1 + convert)
                if not halted and (prior_state != target or day_amount):
                    nav = intercept + q * mo
                    # Include one-side assumed friction on incremental notional when sizing.
                    # Solve the implicit target using trade vs mark, then round toward zero.
                    sign = 1 if target * nav / trade > q else -1
                    raw = (
                        target
                        * (nav - q * (mo - trade) + sign * q * trade * (fee + impact))
                        / (trade * (1 + sign * target * (fee + impact)))
                    )
                    newq = math.copysign(
                        math.floor(abs(raw) / step + 1e-11) * step, raw
                    )
                    dq = round(newq - q, 10)
                    if abs(dq) > maxqty:
                        raise ArithmeticError("single-market order size cap")
                    if (
                        dq
                        and abs(dq) + 1e-12 >= minqty
                        and (abs(dq) * trade >= mint or newq == 0)
                    ):
                        fill = trade * (1 + math.copysign(impact, dq))
                        fill = (
                            math.ceil(fill / price_tick - 1e-10)
                            if dq > 0
                            else math.floor(fill / price_tick + 1e-10)
                        ) * price_tick
                        charge = abs(dq) * fill * fee
                        economic_nav = intercept + q * mo - dq * (fill - mo) - charge
                        tier = next(
                            r
                            for r in terms["tiers"]["riskBrackets"]
                            if abs(newq) * mo <= r["bracketNotionalCap"]
                        )
                        if economic_nav < abs(newq) * mo / tier["maxOpenPosLeverage"]:
                            raise ArithmeticError("insufficient initial margin")
                        # Independent entry-price ledger: close oldest net side
                        # at its weighted cost basis, then open any reversed side.
                        if q * dq < 0:
                            realized += math.copysign(min(abs(q), abs(dq)), q) * (
                                fill - entry
                            )
                        if newq == 0:
                            entry = 0.0
                        elif q == 0 or q * newq < 0:
                            entry = fill
                        elif q * dq > 0:
                            entry = (abs(q) * entry + abs(dq) * fill) / abs(newq)
                        quote = reference.get((terms["contract"]["symbol"], d))
                        if quote:
                            side = "ask" if dq > 0 else "bid"
                            ratio = (
                                1 + quote["buy_slip_vs_first_print_bp"] / 10000
                                if dq > 0
                                else 1 - quote["sell_slip_vs_first_print_bp"] / 10000
                            )
                            book_matches.append(
                                {
                                    "day": str(d),
                                    "side": side,
                                    "order_usdt": abs(dq) * trade,
                                    "fraction_of_first_displayed_size": abs(dq)
                                    * trade
                                    * ratio
                                    / quote["top_" + side + "_capacity_usdt"],
                                    "observed_delay_ms": quote["offset_ms"],
                                }
                            )
                        commissions += charge
                        intercept -= dq * fill + charge
                        q = newq
                        turnover += abs(dq) * fill * prev_fx
                        trading_fees += charge * prev_fx
                        slip_usd += abs(dq) * abs(trade - fill) * prev_fx
                        trades += 1
                    elif dq:
                        skip += 1
                    prior_state = target
            if d == lower and h == 0:
                continue
            # Check all attainable prices in the hour, using adverse mark first
            # for a causal lower bound and high-before-low for an upper DD bound.
            adverse = ml if q >= 0 else mh
            favourable = mh if q >= 0 else ml
            if q:
                worst_eq = intercept + q * adverse
                req = margin(abs(q) * adverse)
                safety = (worst_eq - req) / worst_eq if worst_eq > 0 else -1.0
                least_margin = min(least_margin, safety)
                if worst_eq <= req:
                    liq = {"date": str(d), "hour": h, "adverse_mark": adverse}
                    halted = True
                    intercept = max(
                        0.0,
                        worst_eq
                        - abs(q) * adverse * float(terms["contract"]["liquidationFee"]),
                    )
                    q = 0.0
                if worst_eq > 0:
                    max_leverage = max(max_leverage, abs(q) * adverse / worst_eq)
            if not halted:
                realized_book = (
                    funded + realized + paid_funding - commissions + q * (mc - entry)
                )
                gap = abs(realized_book - (intercept + q * mc))
                if gap > 1e-7 * max(1.0, abs(realized_book)):
                    raise AssertionError(("entry-cost ledger", d, h, gap))
                largest_gap = max(largest_gap, gap)

            lowidx = unit(adverse, prev_fx)
            hiidx = unit(favourable, prev_fx)
            intramin = max(intramin, 1 - lowidx / pmax)
            pmax = max(pmax, hiidx)
            intra_upper = max(intra_upper, 1 - lowidx / pmax)
            if h == 23:
                index = unit(mc, day_fx)
                intramin = max(intramin, 1 - index / pmax)
                pmax = max(pmax, index)
                intra_upper = max(intra_upper, intramin)
        equity = index * shares
        daily.append(index)
        mark = by_day[d][-1][5]
        nav = intercept + q * mark
        gross += abs(q) * mark / nav if nav > 0 else 0.0
        short_days += int(q < 0)
        long_days += int(q > 0)
        r = index / prev_index
        for out, key in ((years, str(d.year)), (regimes, regime)):
            o = out.setdefault(key, {"days": 0, "gross_product": 1.0, "short_days": 0})
            o["days"] += 1
            o["gross_product"] *= r
            o["short_days"] += int(q < 0)
        prev_index = index
    for rec in [*years.values(), *regimes.values()]:
        rec["net_twr"] = rec.pop("gross_product") - 1
    if daily_trace is not None:
        daily_trace.extend(daily)
    n = len(daily)
    counts = sum(x.day == 1 and x > lower for x in dates(lower, upper))
    dd, recover, open_dd, longest = recovery(np.asarray(daily))
    returns = np.diff(np.log(np.r_[1.0, daily]))
    ann_vol = float(np.std(returns, ddof=1)) * math.sqrt(365.25)
    ann_log = float(np.mean(returns)) * 365.25
    return {
        "annualized_log_return_volatility": ann_vol,
        "log_sharpe_rf_zero": ann_log / ann_vol if ann_vol > 0 else None,
        "traded_size_at_matching_books": book_matches,
        "final": equity,
        "deposited": 10000 + deposit * counts,
        "twr": index - 1,
        "cagr": index ** (365.25 / n) - 1,
        "xirr": annual_irr(lower, upper, deposit, equity),
        "dd_daily": dd,
        "dd_recovery_days": recover,
        "unrecovered": open_dd,
        "longest_underwater_days": longest,
        "hourly_mark_dd_lower": intramin,
        "hourly_mark_dd_upper": intra_upper,
        "fees_usd": trading_fees,
        "execution_impact_usd": slip_usd,
        "final_reserves_usd": (
            abs(q) * mark * (fee + impact) * day_fx
            + (intercept + q * mark - abs(q) * mark * (fee + impact)) * day_fx * convert
        ),
        "conversion_costs_paid_usd": conv_usd,
        "funding_net_usd": funding_usd,
        "turnover_usd": turnover,
        "settlements_with_event_mark": exact_count,
        "settlements_with_hour_open": approx_count,
        "fixed_quantity_direct_funding_uncertainty_usd": fund_error,
        "short_fraction": short_days / n,
        "long_fraction": long_days / n,
        "mean_gross_exposure": gross / n,
        "orders": trades,
        "skipped_subminimum": skip,
        "min_margin_surplus_over_equity": least_margin
        if math.isfinite(least_margin)
        else None,
        "max_intrahour_leverage": max_leverage,
        "max_hourly_entry_cost_ledger_gap_usdt": largest_gap,
        "liquidation": liq,
        "annual": years,
        "decision_regimes": regimes,
    }


def main():
    books = {a: source_bars(a) for a in ["BTC", "ETH"]}
    bounds, gaps = periods(books)
    dump(OUT / "coverage.json", gaps)
    sources = json.loads((OUT / "sources.json").read_text())
    if digest((ROOT / "conversion.json").read_bytes()) != sources["conversion_sha"]:
        raise ValueError("FX changed")
    fx = json.loads((ROOT / "conversion.json").read_bytes())
    models = {a: Market(a, file_for(a)) for a in ["GLOBAL", "BTC", "ETH"]}
    child(models["ETH"], "EMA16-confirm2")
    result = []
    benches = {}
    for label, (l, h) in bounds.items():
        for a, rule in CONFIGS:
            book, meta = books[a]
            m = models[a]
            for tariff in COSTS:
                for dep in (0, 500):
                    row = {
                        "window": label,
                        "asset": a,
                        "rule": rule,
                        "from_date": str(l),
                        "to_date": str(h),
                        "tariff": tariff,
                        "monthly_usd": dep,
                    }
                    for key, weight in [
                        ("derivatives_parent", 0.0),
                        ("short_child", -0.5),
                    ]:
                        row[key] = run(
                            m, rule, book, meta, fx, l, h, tariff, dep, weight
                        )
                    for name, market, signal in [
                        ("spot_parent", m, rule),
                        ("spot_pac", m, "PAC"),
                        ("vt_pac", models["GLOBAL"], "PAC"),
                    ]:
                        cache = (market.asset, signal, l, h, tariff, dep)
                        if cache not in benches:
                            benches[cache] = market.account(signal, l, h, tariff, dep)
                        row[name] = benches[cache]
                    result.append(row)
        print(label, bounds[label], flush=True)
    public_save(OUT / "conti.json.gz", result)
    print("Rows", len(result), flush=True)


if __name__ == "__main__":
    main()
