"""Confronto delle strategie XAU/USD con un piano di accumulo a versamenti identici."""
import argparse
from datetime import datetime, timezone
import gzip
import json
import math
from pathlib import Path

import numpy as np

from segnali_pac import FAMILIES, RULES, stream_targets
from segnali_xau import LONDON
from verifica import load_rows


CONTRIBUTION = 500.0
SCENARIOS = {
    "spot": (0.05, 0.0),
    "spot_caro": (0.25, 0.0),
    "rolling": (0.05, 0.03),
    "rolling_caro": (0.25, 0.06),
}
WINDOWS = {
    "A": ("2005-01-01", "2011-01-01"),
    "B": ("2011-01-01", "2017-01-01"),
    "C": ("2017-01-01", "2022-01-01"),
    "D": ("2022-01-01", "2026-11-14"),
    "E": ("2017-01-01", "2026-11-14"),
    "T": ("2005-01-01", "2026-11-14"),
}


def timestamp(day):
    return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp())


def rates(unit, labels):
    last_by_year = {k[:4]: v for k, v in zip(labels, unit)}
    previous = 1.0
    annual = {}
    for year, last in last_by_year.items():
        annual[year] = 100 * (last / previous - 1)
        previous = last
    return annual


def xirr(flow_times, end_time, final):
    """TIR dei flussi datati, composto su 365,2425 giorni."""
    durations = (end_time - flow_times) / (365.2425 * 86400)
    def balance(exponent):
        return (CONTRIBUTION * np.exp(exponent * durations)).sum()
    low, high = -1.0, 1.0
    while balance(low) > final:
        low *= 2
    while balance(high) < final:
        high *= 2
    for _ in range(70):
        mid = (low + high) / 2
        if balance(mid) < final:
            low = mid
        else:
            high = mid
    return 100 * math.expm1((low + high) / 2)


class Market:
    def __init__(self, bars, start, end, models, signal_source=stream_targets):
        columns = []
        self.signals = {k: {} for k in models}
        self.flows = []
        self.month_end = {}
        previous_month = None
        for i, (row, updates) in enumerate(signal_source(bars, start, end)):
            t, bo, _, _, bc, ao, _, _, _ = row
            columns.append((t, bo, bc, ao))
            dt = datetime.fromtimestamp(t, timezone.utc)
            local = dt.astimezone(LONDON)
            code = dt.strftime("%Y-%m")
            self.month_end[code] = i
            month = local.year, local.month
            if month != previous_month and local.weekday() < 5 and (local.hour, local.minute) == (15, 45):
                self.flows.append(i + 1)
                previous_month = month
            for key, target in updates.items():
                if key in self.signals:
                    self.signals[key][i + 1] = float(target)
        if not columns:
            raise ValueError("Nessuna quotazione nella finestra")
        self.t, self.bid_open, self.bid_close, self.ask_open = np.array(columns, dtype=float).T
        self.t = self.t.astype(np.int64)
        if np.any(self.ask_open < self.bid_open) or np.any(np.diff(self.t) <= 0):
            raise ValueError("Serie bid/ask non valida")
        self.flows = [i for i in self.flows if i < len(self.t)]
        self.flow_set = set(self.flows)
        days = self.t // 86400
        self.days_elapsed = np.diff(days, prepend=days[0])
        self.rollovers = set(np.flatnonzero(self.days_elapsed))
        self.month_index = list(self.month_end.values())


def simulate(market, model, scenario, delay=0):
    fee, carry = SCENARIOS[scenario]
    if model == "PAC":
        changes = {}
        weight = 1.0
    else:
        # I segnali che ripetono uno stesso target non impongono un ribilanciamento.
        changes = {}
        last = 0.0
        for i, target in market.signals[model].items():
            if not 0 <= target <= 1:
                raise ValueError(f"Target fuori intervallo: {model} {target}")
            if target != last:
                if i + delay < len(market.t):
                    changes[i + delay] = target
                last = target
        weight = 0.0
    events = market.flow_set | changes.keys()
    if carry:
        events = events | market.rollovers
    # Gli intervalli fra eventi hanno liquidità, once e quote del fondo costanti.
    indices = [0]
    states = [(0., 0., 0.)]
    cash = shares = total_carry = total_fee = turnover = 0.0
    milli_ounces = buys = sells = 0
    ledger = []
    for i in sorted(events):
        q = milli_ounces / 1000.
        funding = 0.
        if carry and q and market.days_elapsed[i]:
            funding = q * market.bid_close[i - 1] * carry * market.days_elapsed[i] / 365.
            cash -= funding
            total_carry += funding
        deposit = i in market.flow_set
        bid = market.bid_open[i] - fee
        ask = market.ask_open[i] + fee
        if deposit:
            nav = cash + q * bid
            unit_open = nav / shares if shares else 1.
            if unit_open <= 0:
                raise ValueError("Valore quota esaurito")
            shares += CONTRIBUTION / unit_open
            cash += CONTRIBUTION
        if i in changes:
            weight = changes[i]
        delta = 0
        if deposit or i in changes:
            affordable = math.floor(max(0., cash) / ask * 1000.)
            if weight == 1.:
                delta = affordable
            elif weight == 0.:
                delta = -milli_ounces
            else:
                nav = cash + q * bid
                target = math.floor(weight * nav / bid * 1000.)
                delta = min(affordable, target - milli_ounces)
        if cash < 0.:
            delta = min(delta, -math.ceil(-cash / bid * 1000.))
        if delta:
            execution = market.ask_open[i] if delta > 0 else market.bid_open[i]
            cash -= delta / 1000. * (ask if delta > 0 else bid)
            milli_ounces += delta
            total_fee += abs(delta) / 1000. * fee
            turnover += abs(delta) / 1000. * execution
            buys += int(delta > 0)
            sells += int(delta < 0)
        if cash < -1.e-6 or milli_ounces < 0:
            raise ArithmeticError("Liquidità o posizione negativa")
        if deposit or delta:
            ledger.append([int(market.t[i]), int(deposit), delta, float(market.ask_open[i] if delta > 0 else market.bid_open[i]) if delta else None])
        if deposit or delta or funding:
            if i == indices[-1]:
                states[-1] = (cash, milli_ounces / 1000., shares)
            else:
                indices.append(i)
                states.append((cash, milli_ounces / 1000., shares))
    spans = np.diff([*indices, len(market.t)])
    cash_series, ounces_series, shares_series = np.repeat(np.array(states), spans, axis=0).T
    equity = cash_series + ounces_series * (market.bid_close - fee)
    unit = np.divide(equity, shares_series, out=np.ones_like(equity), where=shares_series > 0)
    peak = np.maximum.accumulate(np.maximum(unit, 1.))
    flow_times = market.t[market.flows]
    finish = market.t[-1] + 900
    years = (finish - flow_times[0]) / (365.2425 * 86400.)
    nav_months = equity[market.month_index]
    unit_months = unit[market.month_index]
    total_fee += ounces_series[-1] * fee
    return dict(final=equity[-1], contributed=CONTRIBUTION * len(flow_times), contributions=len(flow_times),
                twr=100 * math.expm1(math.log(unit[-1]) / years), xirr=xirr(flow_times, finish, equity[-1]),
                dd=100 * (1 - (unit / peak).min()), buys=buys, sells=sells,
                carry=total_carry, fees=total_fee, turnover=turnover,
                exposure_pct=100 * (ounces_series[market.flows[0]:] > 0).mean(),
                annual=rates(unit_months,market.month_end),
                monthly_unit=dict(zip(market.month_end, unit_months)),
                monthly_nav=dict(zip(market.month_end, nav_months))), ledger


def run(options):
    start, end = (timestamp(d) for d in WINDOWS[options.window])
    bars = []
    for f in options.prices:
        bars.extend(r for r in load_rows(f) if r[0] < end)
    if any(a[0] >= b[0] for a, b in zip(bars, bars[1:])):
        raise ValueError("Archivi sovrapposti o non ordinati")
    models = options.models or list(RULES)
    unknown = set(models) - set(RULES)
    if unknown:
        raise ValueError(f"Regole sconosciute: {unknown}")
    market = Market(bars, start, end, models)
    result = dict(window=options.window, start=WINDOWS[options.window][0], end_exclusive=WINDOWS[options.window][1],
                  first=int(market.t[0]), end=int(market.t[-1]+900), n=len(market.t),
                  flow_times=market.t[market.flows].tolist(), families=FAMILIES, models={})
    ledger = {}
    for model in ["PAC", *models]:
        result["models"][model] = {}
        for scenario in options.scenarios:
            record, orders = simulate(market, model, scenario, options.delay if model != "PAC" else 0)
            result["models"][model][scenario] = record
            ledger[f"{model}_{scenario}"] = orders
    out = options.output
    out.parent.mkdir(exist_ok=True, parents=True)
    out.with_name(out.stem+'-ordini.json.gz').write_bytes(gzip.compress(json.dumps(ledger, separators=(',',':')).encode(),mtime=0))
    out.write_text(json.dumps(result, separators=(',',':'), allow_nan=False))


def choose(results):
    tables = [json.loads(p.read_bytes())["models"] for p in results]
    if len(tables) != 2:
        raise ValueError("La selezione richiede i due periodi di sviluppo")
    ranking = {}
    for rule in RULES:
        diffs = [t[rule]['spot']['twr'] - t['PAC']['spot']['twr'] for t in tables]
        worst_drawdown = max(t[rule]['spot']['dd'] for t in tables)
        ranking[rule] = [min(diffs), sum(diffs)/2, -worst_drawdown]
    order = sorted(ranking, key=lambda k: (*[-v for v in ranking[k]], k))
    return {"scelta": order[0], "score_per_regola": {k: ranking[k] for k in order}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="action", required=True)
    sim = cmd.add_parser("test")
    sim.add_argument("window", choices=WINDOWS)
    sim.add_argument("output", type=Path)
    sim.add_argument("prices", nargs="+", type=Path)
    sim.add_argument("--models", nargs="+")
    sim.add_argument("--scenarios", nargs="+", choices=SCENARIOS, default=list(SCENARIOS))
    sim.add_argument("--delay", type=int, choices=[0,1], default=0)
    sel = cmd.add_parser("scelta")
    sel.add_argument("output", type=Path)
    sel.add_argument("results", nargs=2, type=Path)
    args = parser.parse_args()
    if args.action == "scelta":
        args.output.write_text(json.dumps(choose(args.results),indent=2)+'\n')
    else:
        run(args)


if __name__ == "__main__":
    main()
