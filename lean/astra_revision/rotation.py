"""Replay an asynchronous two-venue portfolio and reconcile the USD cash ledger."""

from calendar import monthrange
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import math
import statistics
import numpy as np
from .design import DATA, ROOT, sha, save
from lean.multi02.run import Run, read
from lean.multi02.portfolio import (
    DAY,
    END,
    Market,
    metrics,
    public_account,
    holding_apr,
)
from lean.multiasset.engine import Series

ASSETS = ("GLOBAL", "GOLD_ETC")


def book(
    market,
    signal_market,
    name,
    start,
    tariff,
    deposit,
    *,
    dividends=None,
    whole=False,
    fixed=0.5,
    gold_fx_half=None,
):
    days = market.days(start, END)
    prices = [market.mark(a, start - DAY) for a in ASSETS]
    series = [market.grid(a, start, END) for a in ASSETS]
    fees = [market.p["fees"][tariff][a][0] / 10000 for a in ASSETS]
    flat = [market.p["fees"][tariff][a][1] for a in ASSETS]
    hold = [holding_apr(market.p, a, tariff) / 365.25 for a in ASSETS]
    cash = 10000.0
    fx_half = 0.0
    fx_paid = 0.0
    amounts = [0.0, 0.0]
    earning = [0.0, 0.0]
    charges = carry = distributions = exposure = unpaid = 0.0
    norders = 0
    sales = {}
    buys = {}
    needs = None
    settled = None
    navs = []
    flows = []
    months = {}
    weights = []
    switches = 0
    old = None
    income_reserve = [0.0, 0.0]
    for i, d in enumerate(days):
        flow = deposit if d > start and d.day == 1 else 0.0
        cash += flow
        flows.append(flow)
        for j in range(2):
            fee_units = amounts[j] * hold[j]
            carry += fee_units * prices[j]
            if whole:
                unpaid += fee_units * prices[j]
            else:
                amounts[j] -= fee_units
            div = amounts[j] * (dividends or {}).get((j, d), 0.0)
            cash += div
            distributions += div
            income_reserve[j] += div
        if d.day == 1:
            assert not buys and not sales and needs is None
            if name in ("VT", "gold", "flows50"):
                frac = {"VT": (1, 0), "gold": (0, 1), "flows50": (0.5, 0.5)}[name]
                allocation = 10000 if d == start else flow
                for j in range(2):
                    income_reserve[j] += allocation * frac[j]
                    if income_reserve[j] > flat[j]:
                        buys[j] = income_reserve[j]
                        income_reserve[j] = 0
            else:
                target = (
                    signal_market.target(ASSETS, "rotation", d)
                    if name == "rotation"
                    else (fixed, 1 - fixed)
                )
                switches += int(old is not None and target != old)
                old = target
                eq = cash + sum(q * p for q, p in zip(amounts, prices)) - unpaid
                delta = [w * eq - q * p for w, q, p in zip(target, amounts, prices)]
                sales = {
                    j: min(amounts[j], -v / prices[j])
                    for j, v in enumerate(delta)
                    if v < -max(flat[j], 1e-6)
                }
                needs = {
                    j: v * (1 + fees[j]) + flat[j]
                    for j, v in enumerate(delta)
                    if v > max(flat[j], 1e-6)
                }
                settled = None
        if needs is not None and not sales and (settled is None or d > settled):
            scale = (
                min(1, max(0, cash - unpaid) / sum(needs.values())) if needs else 0.0
            )
            buys = {j: v * scale for j, v in needs.items() if v * scale > flat[j]}
            needs = None
        for j, (px, live) in enumerate(series):
            earning[j] += amounts[j] * (px[i] - prices[j])
            prices[j] = px[i]
            if not live[i]:
                continue
            if gold_fx_half and j == 1:
                fx_half = gold_fx_half[d]
            conversion = fx_half if j == 1 else 0.0
            if j in sales:
                q = min(amounts[j], sales.pop(j))
                q = math.floor(q) if whole else q
                gross = q * prices[j]
                if gross > flat[j]:
                    fee = gross * (fees[j] + conversion) + flat[j]
                    fx_paid += gross * conversion
                    amounts[j] -= q
                    cash += gross - fee
                    charges += fee
                    norders += 1
                settled = d
            if j in buys:
                budget = buys.pop(j)
                available = max(0, min(budget, cash - unpaid))
                q = max(
                    0, (available - flat[j]) / ((1 + fees[j] + conversion) * prices[j])
                )
                q = math.floor(q) if whole else q
                gross = q * prices[j]
                spent = 0.0
                if q:
                    fee = gross * (fees[j] + conversion) + flat[j]
                    fx_paid += gross * conversion
                    spent = gross + fee
                    cash -= spent
                    amounts[j] += q
                    charges += fee
                    norders += 1
                if whole and name in ("VT", "gold", "flows50"):
                    income_reserve[j] += max(0, budget - spent)
        if whole and unpaid and cash > 0:
            pay = min(unpaid, cash)
            cash -= pay
            unpaid -= pay
        assert cash >= -1e-5 and min(amounts) >= -1e-8
        marked = [q * p for q, p in zip(amounts, prices)]
        gross = cash + sum(marked) - unpaid
        nav = (
            cash
            - unpaid
            + sum(
                max(0, m * (1 - f - (fx_half if j == 1 else 0)) - c)
                for j, (m, f, c) in enumerate(zip(marked, fees, flat))
            )
        )
        navs.append(nav)
        weight = [m / gross for m in marked]
        weights.append(weight)
        exposure += sum(weight)
        if d.day == monthrange(d.year, d.month)[1]:
            months[str(d)] = dict(
                weights=weight,
                cash_weight=(cash - unpaid) / gross,
                nav=nav,
                units=amounts.copy(),
                deposit_to_date=sum(flows),
                asset_pnl=earning.copy(),
                fees=charges,
                carry=carry,
                dividends=distributions,
                liquidation_reserve=gross - nav,
            )
    acc = public_account(
        metrics(days, navs, flows, norders, charges, carry, exposure),
        start,
        END,
        deposit,
    )
    net = sum(earning) + distributions - charges - carry - (gross - nav)
    error = nav - 10000 - sum(flows) - net
    assert abs(error) < 1e-6, error
    return dict(
        account=acc,
        monthly=months,
        attribution=dict(
            price_vt=earning[0],
            price_gold=earning[1],
            dividends=distributions,
            orders_fees=charges,
            fx_spread_included_in_fees=fx_paid,
            custody=carry,
            closing_reserve=gross - nav,
            added_capital=sum(flows),
            net_pnl=net,
            error=error,
            mean_vt_weight=statistics.mean(w[0] for w in weights),
            allocation_switches=switches,
        ),
    )


def secondary(p):
    root = ROOT / "astra-secondary"
    prices = {}
    adjusted = {}
    divs = {}
    hashes = {}
    for s in ("VT", "4GLD.DE", "EURUSD=X"):
        file = root / (s + ".json")
        hashes[s] = sha(file)
        js = read(file)["chart"]["result"][0]
        zone = ZoneInfo(js["meta"]["exchangeTimezoneName"])
        day = lambda n: datetime.fromtimestamp(n, timezone.utc).astimezone(zone).date()
        raw = js["indicators"]["quote"][0]["close"]
        adj = js["indicators"]["adjclose"][0]["adjclose"]
        prices[s] = {day(t): x for t, x in zip(js["timestamp"], raw) if x}
        adjusted[s] = {day(t): x for t, x in zip(js["timestamp"], adj) if x}
        if s == "VT":
            divs = {
                (0, day(v["date"])): v["amount"]
                for v in js.get("events", {}).get("dividends", {}).values()
            }
        if js.get("events", {}).get("splits"):
            raise ValueError("Split requires share ledger")
    fx = prices["EURUSD=X"]
    fxdays = sorted(fx)
    from bisect import bisect_right

    gold = {}
    fx_lag = {}
    for d, v in prices["4GLD.DE"].items():
        i = bisect_right(fxdays, d) - 1
        if i < 0:
            continue
        lag = (d - fxdays[i]).days
        if lag > 5:
            raise ValueError("missing FX")
        gold[d] = v * fx[fxdays[i]]
        fx_lag[d] = lag

    def series(m):
        days = sorted(m)
        return Series(days, np.array([m[d] for d in days]))

    from lean.multiasset.engine import load_series

    ecb = load_series(DATA / "EURUSD.csv", END)
    ecb = dict(zip(ecb.dates, ecb.prices))
    fx_sample = sorted(
        d for d in ecb.keys() & fx.keys() if date(2022, 1, 1) <= d <= END
    )
    fx_error = [10000 * abs(fx[d] / ecb[d] - 1) for d in fx_sample]
    fx_check = dict(
        n=len(fx_sample),
        median_abs_level_gap_bps=statistics.median(fx_error),
        p95_abs_level_gap_bps=float(np.percentile(fx_error, 95)),
        start=str(fx_sample[0]),
        end=str(fx_sample[-1]),
    )
    s = {"GLOBAL": series(prices["VT"]), "GOLD_ETC": series(gold)}
    sig = dict(s, GLOBAL=series(adjusted["VT"]))
    return (
        Market(p, s),
        Market(p, sig),
        divs,
        dict(
            sha256=hashes,
            fx_against_ecb=fx_check,
            vt_dividends=len(divs),
            fx_stale_days=sum(x > 0 for x in fx_lag.values()),
            max_fx_age=max(fx_lag.values()),
        ),
    )


def main(out):
    core = out.parent / "MULTI-02/core"
    runner = Run(read(core / "prereg.json")["protocol"], DATA)
    m = runner.market
    orig = read(core / "batches/03.json.gz")
    assert (
        sha(core / "batches/03.json.gz")
        == "33d0049ee5c2020e9888208280415869d81ed046be7ef078e02ae7ff1a768f1d"
    )
    rot = next(q for q in orig["rows"] if q["spec"]["id"] == "equity_gold-rotation")
    gold_reference = next(
        q for q in orig["rows"] if q["spec"]["id"] == "GOLD_ETC-reversion-02"
    )
    alt, sig, divs, meta = secondary(m.p)
    comparison = {}
    for a in ASSETS:
        x, y = m.series[a], sig.series[a]
        xx = dict(zip(x.dates, x.prices))
        yy = dict(zip(y.dates, y.prices))
        dates = sorted(d for d in xx.keys() & yy.keys() if date(2022, 1, 1) <= d <= END)
        r1 = np.diff(np.log([xx[d] for d in dates]))
        r2 = np.diff(np.log([yy[d] for d in dates]))
        comparison[a] = dict(
            days=len(dates),
            start=str(dates[0]),
            end=str(dates[-1]),
            daily_return_corr=np.corrcoef(r1, r2)[0, 1],
            median_abs_return_gap_bps=np.median(np.abs(r1 - r2)) * 1e4,
            missing_secondary_dates=sum(
                date(2022, 1, 1) <= d <= END and d not in yy for d in xx
            ),
        )
    outputs = {}
    for yr, tag in ((2023, "common"), (2022, "long_matched")):
        start = date(yr, 1, 1)
        for feed, price, signals in [
            ("frozen", m, m),
            ("venue_fixed_signal", alt, m),
            ("venue_own_signal", alt, sig),
        ]:
            for t in ("base", "stress"):
                for dep in (0, 500):
                    key = f"{yr}/{feed}/{t}-{dep}"
                    b = {}
                    for n in (
                        "rotation",
                        "VT",
                        "gold",
                        "flows50",
                        "rebalance50",
                        "matched_weight",
                    ):
                        w = (
                            b["rotation"]["attribution"]["mean_vt_weight"]
                            if n == "matched_weight"
                            else 0.5
                        )
                        b[n] = book(
                            price,
                            signals,
                            n,
                            start,
                            t,
                            dep,
                            dividends=divs if price == alt else None,
                            whole=price == alt,
                            fixed=w,
                        )
                    if feed == "frozen":
                        reference = rot["windows"][tag]["cases"][f"{t}-{dep}"]
                        refs = {
                            n: ref["end_nav"]
                            for n, ref in [
                                ("rotation", reference["strategy"]),
                                ("flows50", reference["own"]),
                                ("VT", reference["global_pac"]),
                                (
                                    "gold",
                                    m.passive(
                                        ("GOLD_ETC",), (1.0,), start, END, t, dep
                                    ),
                                ),
                            ]
                        }
                        if tag == "common":
                            assert (
                                abs(
                                    refs["gold"]
                                    - gold_reference["windows"]["common"]["cases"][
                                        f"{t}-{dep}"
                                    ]["own"]["end_nav"]
                                )
                                < 1e-6
                            )
                        for n, v in refs.items():
                            assert abs(b[n]["account"]["end_nav"] - v) < 1e-5, (
                                key,
                                n,
                                b[n]["account"]["end_nav"],
                                v,
                            )
                    outputs[key] = b
    save(
        out / "rotation.json",
        dict(source=meta, source_overlap=comparison, cases=outputs),
    )


if __name__ == "__main__":
    import sys

    main(Path(sys.argv[1]))
