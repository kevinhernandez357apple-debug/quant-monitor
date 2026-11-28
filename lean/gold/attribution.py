"""Attribuzione annuale in USD su release GOLD congelate, finanziamento simulato 0/3/5%."""
import argparse
from bisect import bisect_left
from collections import defaultdict
import csv
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import tempfile

import numpy as np

from .funding_check import checked_package, check_equal, digest, metrics, ROOT


DEFAULT = ("G074-01-LF", "G077-01-LF", "G002-01-LF", "G088-01-LF", "G096-01-LF")
RATES = (0, 3, 5)


def year_of(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).year


def annual_prices(plan):
    a = plan.bars
    year_bounds = {}
    for i, end in enumerate(a["last_tick_utc"]):
        y = year_of(end)
        if y not in year_bounds:
            year_bounds[y] = [(a["bid_open"][i] + a["ask_open"][i]) / 2, 0.]
        year_bounds[y][1] = (a["bid_close"][i] + a["ask_close"][i]) / 2
    previous = None
    for y, (first, last) in sorted(year_bounds.items()):
        year_bounds[y] = (first if previous is None else previous, last)
        previous = last
    return year_bounds


def funding_basis(plan, trades):
    """Ricostruisce le quantità strettamente precedenti al rollover anche col tasso zero."""
    times = [trade["fill_time"] for trade in trades]
    out = defaultdict(lambda: [0., 0.])
    for instant, kind, days, midpoint in plan.events:
        if kind != 0:
            continue
        i = bisect_left(times, instant) - 1
        pos = trades[i]["position"] if i >= 0 else 0
        out[year_of(instant)][int(pos < 0)] += abs(pos) * midpoint * days / 365.
    return out


def near(left, right):
    if not math.isclose(left, right, abs_tol=2e-6, rel_tol=1e-10):
        raise ValueError(f"Attribuzione non riconciliata: {left} / {right}")


def per_account(account, price, basis, long_rate, short_rate):
    trades_by_year = defaultdict(list)
    for tr in account["trades"]:
        trades_by_year[year_of(tr["fill_time"])].append(tr)
    held = 0.
    rows = {}
    for y, (start, end) in sorted(price.items()):
        a = account["annual"][str(y)]
        costs = a["costs"]
        trades = trades_by_year[y]
        carried = held * (end - start)
        trading = sum(tr["qty"] * (end - (tr["bid"] + tr["ask"]) / 2) for tr in trades)
        held_end = held + sum(tr["qty"] for tr in trades)
        row = dict(start_nav=a["start_nav"], end_nav=a["end_nav"], flows=a["flows"],
                   net_profit=a["profit"], twr=a["twr"], drawdown=a["drawdown"],
                   exposure=a["exposure"], net_exposure=a["net_exposure"],
                   executions=a["executions"], turnover=a["turnover"],
                   oz_start=held, oz_end=held_end, market_pnl=a["gross_market_pnl"],
                   starting_inventory_pnl=carried, trades_at_midpoint_pnl=trading,
                   **costs, liquidation_reserve_change=a["liquidation_reserve_change"])
        near(a["gross_market_pnl"], carried + trading)
        near(costs["funding"], basis[y][0]*long_rate + basis[y][1]*short_rate)
        near(a["profit"], carried + trading - sum(costs.values()) - row["liquidation_reserve_change"])
        near(a["end_nav"], a["start_nav"] + a["flows"] + a["profit"])
        near(a["executions"], len(trades))
        held = held_end
        rows[y] = row
    return rows


def analyze(root, alias):
    with sqlite3.connect(f"file:{root / 'queue.sqlite3'}?mode=ro", uri=True) as db:
        ids = db.execute("SELECT id FROM jobs WHERE alias=? AND artifact IS NOT NULL", (alias,)).fetchall()
    if len(ids) != 1:
        raise ValueError("Fornire una configurazione conclusa con alias univoco: " + alias)
    job = ids[0][0]
    spec_path = root / "specs" / f"{job}.json"
    result_path = root / "jobs" / job / "result.json"
    spec = json.loads(spec_path.read_text())
    archived = json.loads(result_path.read_text())
    freeze = spec["freeze"]
    release = root / "versions" / freeze["version"]
    if (spec["id"], spec["config"]["id"], freeze["version"]) != (archived["id"], archived["config"], archived["source_release"]):
        raise ValueError("Identità archivio o configurazione divergente")
    if json.loads((release / "freeze.json").read_text()) != freeze:
        raise ValueError("Congelamento e specifica diversi")
    for filename, expected in freeze["inputs"].items():
        if digest(Path(filename)) != expected:
            raise ValueError("File modificato: " + filename)
    runner, engine = checked_package(release, freeze)
    with np.load(freeze["grid"], allow_pickle=False) as archive:
        use = archive["time"] >= freeze["warmup_epoch"]
        bars = {k: archive[k][use] for k in archive.files}
    orders = runner.build_orders(bars, spec["config"])
    order_bytes = runner.json_bytes(sorted((int(k), v) for k, v in orders.items()))
    if hashlib.sha256(order_bytes).hexdigest() != archived["signal_digest"]:
        raise ValueError("I segnali rigenerati divergono dal job congelato")
    plan = engine.prepare(bars, freeze["start"], freeze["end"])
    prices = annual_prices(plan)
    rows = []
    zero_basis = {}
    zero_accounts = {}
    for pct in RATES:
        long_rate = pct / 100
        short_rate = engine.SCENARIOS["base"].short_rate if pct else 0.
        name = f"attribuzione-{pct}"
        engine.SCENARIOS[name] = replace(engine.SCENARIOS["base"], long_rate=long_rate, short_rate=short_rate)
        try:
            result = engine.evaluate(bars, orders, freeze["start"], freeze["end"], freeze["full_years"],
                                     monthly=500, scenario=name, plan=plan)
        finally:
            del engine.SCENARIOS[name]
        if pct in (0, 5):
            tag = "neutral-500" if pct == 0 else "base-500"
            check_equal(metrics(result), metrics(archived["scenarios"][tag]))
        accounts = {}
        for role in ("strategy", "pac"):
            act = result[role]
            basis = funding_basis(plan, act["trades"])
            yearly = per_account(act, prices, basis, long_rate, short_rate)
            if pct == 0:
                zero_basis[role] = basis
                zero_accounts[role] = yearly
            for year, a in yearly.items():
                reference = zero_accounts[role][year]
                fixed = zero_basis[role][year][0]*long_rate + zero_basis[role][year][1]*short_rate
                a["direct_funding_fixed_zero_oz"] = -fixed
                a["sizing_market_change"] = a["market_pnl"] - reference["market_pnl"]
                a["sizing_trading_cost_change"] = sum(reference[k]-a[k] for k in
                    ("commission", "slippage", "spread", "spread_stress", "liquidation_reserve_change"))
                a["sizing_funding_change"] = fixed-a["funding"]
                a["sizing_total"] = sum(a[k] for k in
                    ("sizing_market_change", "sizing_trading_cost_change", "sizing_funding_change"))
                a["change_vs_zero_funding"] = a["net_profit"] - reference["net_profit"]
                near(a["change_vs_zero_funding"], a["direct_funding_fixed_zero_oz"] + a["sizing_total"])
            accounts[role] = yearly
        for y, (start, end) in sorted(prices.items()):
            s, p = (accounts[k][y] for k in ("strategy", "pac"))
            near(s["flows"], p["flows"])
            row = dict(config=alias, job=job, year=y, full_year=y in freeze["full_years"],
                       long_rate_pct=pct, short_rate_pct=100*short_rate,
                       gold_mid_start=start, gold_mid_end=end, gold_return_pct=(end/start-1)*100.)
            for role, annual in (("strategy", s), ("pac", p)):
                rows.append(dict(row, role=role, **annual))
            rows.append(dict(row, role="strategy_minus_pac", **{k: s[k] - p[k] for k in s}))
    return dict(alias=alias, job=job, release=freeze["version"], dates=[freeze["start"], freeze["end"]],
                spec_sha256=digest(spec_path), result_sha256=digest(result_path),
                signal_sha256=archived["signal_digest"], source_sha256=freeze["inputs"][freeze["grid"]]), rows


def write_atomic(path, operation):
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8", newline="") as tmp:
        try:
            operation(tmp)
            tmp.flush()
            os.fsync(tmp.fileno())
        except BaseException:
            Path(tmp.name).unlink(missing_ok=True)
            raise
    os.replace(tmp.name, path)


def main(root, aliases, directory):
    entries, rows = [], []
    for name in aliases:
        meta, annual = analyze(root, name)
        entries.append(meta)
        rows.extend(annual)
    directory.mkdir(exist_ok=True, parents=True)
    path = directory / "attribuzione-annuale.csv"
    def csv_output(f):
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write_atomic(path, csv_output)
    info = dict(method="Confronto post-selezione 0/3/5% long annuale. Short 0/2/2%. Identici attriti in USD e flussi. La riga differenziale sottrae ciascuna misura del PAC alla stessa misura della strategia; TWR, DD ed esposizione sono frazioni. La somma delle differenze di profitto annuale dà la differenza di saldo finale. L'anno iniziale/finale è parziale. Misure monetarie in USD salvo once, conteggi e prezzi USD/oncia. Costi positivi = addebiti; contributi direct_funding_fixed_zero_oz e sizing_total sono firmati. La riserva di liquidazione è distinta dagli addebiti realizzati.",
                rows=len(rows), sensitivity_runs=len(aliases)*len(RATES), promotion=False, configurations=entries,
                source_code_sha256=digest(Path(__file__)),
                csv_sha256=digest(path), rates_are_historical=False)
    write_atomic(directory / "attribuzione-manifest.json",
                 lambda f: json.dump(info, f, ensure_ascii=False, indent=2))
    print(path, len(rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("alias", nargs="*", default=list(DEFAULT))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    main(args.root, args.alias, args.output or args.root / "verifiche")
