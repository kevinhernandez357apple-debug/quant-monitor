"""Backtest mensile a versamenti costanti su strategie long/short dell'oro spot."""
import argparse
from collections import deque
from datetime import datetime, timezone
import gzip
import json
from math import ceil, expm1, floor, fsum, isclose, log
from pathlib import Path

import numpy as np

from segnali_pac import deviation, mean
from segnali_xau import LONDON
from studio_pac import CONTRIBUTION, Market, SCENARIOS, WINDOWS, rates, simulate, timestamp, xirr
from verifica import load_rows


MODELS = ("MOM126_LS", "MA200_LS", "UNANIME_LS", "CAN55_20_LS", "Z20_LS")
COSTS = ("rolling", "rolling_caro")


def sign(v):
    return int(v > 0) - int(v < 0)


def prepare(history, start, end):
    """Prepare executable bars and next-bar targets, without future quotes."""
    closes = deque(maxlen=253)
    highs, lows = deque(maxlen=55), deque(maxlen=55)
    bars = []
    changes = {model: {} for model in MODELS}
    previous = dict.fromkeys(MODELS, 0)
    channel = reversal = 0
    age = 0
    last_day = month_seen = high = low = None
    for row in history:
        t, _, hi, lo, close = row[:5]
        if t >= end:
            break
        u = datetime.fromtimestamp(t, timezone.utc)
        if (u.month, u.day) in ((1, 1), (12, 25)):
            continue
        x = u.astimezone(LONDON)
        live = t >= start
        if live:
            bars.append(row)
        high = hi if high is None else max(high, hi)
        low = lo if low is None else min(low, lo)
        if x.weekday() >= 5 or (x.hour, x.minute) != (15, 45):
            continue
        today = x.date()
        if last_day and (today - last_day).days > 10:
            closes.clear()
            highs.clear()
            lows.clear()
            last_day = None
            channel = reversal = age = 0
        prices = list(closes)
        closes.append(close)
        now = list(closes)
        targets = {}
        if live:
            targets["MA200_LS"] = sign(close - mean(now[-200:])) if len(now) >= 200 else 0
            month = x.year, x.month
            if month != month_seen:
                targets["MOM126_LS"] = sign(close - now[-127]) if len(now) >= 127 else 0
                momentum = [sign(close - now[-1-n]) for n in (63, 126, 252)] if len(now) >= 253 else []
                targets["UNANIME_LS"] = sign(sum(momentum)) if abs(sum(momentum)) == 3 else 0
                month_seen = month
            if len(highs) == 55:
                if close > max(highs):
                    channel = 1
                elif close < min(lows):
                    channel = -1
                elif channel > 0 and close < min(list(lows)[-20:]):
                    channel = 0
                elif channel < 0 and close > max(list(highs)[-20:]):
                    channel = 0
            targets["CAN55_20_LS"] = channel
            if len(prices) >= 20:
                trailing = prices[-20:]
                center = mean(trailing)
                if reversal:
                    age += 1
                    if age >= 10 or reversal * (close - center) >= 0:
                        reversal = 0
                else:
                    width = 2 * deviation(trailing)
                    reversal = int(close < center - width) - int(close > center + width)
                    age = 0
            targets["Z20_LS"] = reversal
            for name, side in targets.items():
                if previous[name] != side:
                    changes[name][len(bars)] = side
                    previous[name] = side
        if last_day:
            highs.append(high)
            lows.append(low)
        last_day = today
        high = low = None
    return bars, changes


def run_account(rows, changes, market, scenario):
    fee, annual_cost = SCENARIOS[scenario]
    cash = units = financing = total_fees = turnover = 0.
    qty = target = 0
    qscale = 1000
    prev_t = rows[0][0]
    prev_bid = prev_ask = 0.
    unit_curve = np.ones(len(rows))
    nav_curve = np.zeros(len(rows))
    peak = 1.
    min_ratio = 1.
    trades = []
    flows = []
    financing_ledger = []
    blocked = pending_cover = False
    calls = buys = sells = long_bars = short_bars = 0

    def fill(delta, why):
        nonlocal cash, qty, total_fees, buys, sells, turnover
        if not delta:
            return
        execution = ask if delta > 0 else bid
        price = execution + fee if delta > 0 else execution - fee
        cash -= delta / qscale * price
        qty += delta
        total_fees += abs(delta) / qscale * fee
        turnover += abs(delta) / qscale * execution
        trades.append((t, int(delta), execution, why))
        buys += int(delta > 0)
        sells += int(delta < 0)

    for i, row in enumerate(rows):
        t, bid, _, _, bc, ask, ah, _, ac = row
        days = t // 86400 - prev_t // 86400
        if qty and days:
            reference = prev_bid if qty > 0 else prev_ask
            charge = abs(qty) / qscale * reference * annual_cost * days / 365.
            cash -= charge
            financing += charge
            financing_ledger.append((t, charge))
        sale, cover_price = bid - fee, ask + fee
        open_mark = sale if qty >= 0 else cover_price
        open_nav = cash + qty / qscale * open_mark
        if qty < 0 and -qty / qscale * cover_price > 1.25 * open_nav:
            pending_cover = True
        deposit = i in market.flow_set
        if deposit:
            unit_open = open_nav / units if units else 1.
            if unit_open <= 0:
                raise ArithmeticError(f'Insolvenza al versamento {t}')
            units += CONTRIBUTION / unit_open
            cash += CONTRIBUTION
            flows.append((t, CONTRIBUTION))
        if i in changes:
            target = changes[i]
            if target >= 0:
                blocked = False
        if pending_cover:
            if qty < 0:
                fill(-qty, "margine")
                calls += 1
                blocked = target < 0
            pending_cover = False
        if deposit or i in changes:
            side = 0 if target < 0 and blocked else target
            if qty * side < 0 or not side:
                fill(-qty, "uscita")
            if side == 1:
                fill(floor(max(0., cash) / cover_price * qscale), "long")
            elif side == -1:
                nav = cash + qty / qscale * cover_price
                gross = -qty / qscale * cover_price
                if gross <= nav:
                    extra = floor((nav - gross) / (2 * cover_price - sale) * qscale)
                    fill(-extra, "short")
                else:
                    smaller_short = -floor(nav / cover_price * qscale)
                    fill(smaller_short - qty, "ribilanciamento")
                gross = -qty / qscale * cover_price
                if gross > cash - gross + 1e-6:
                    raise ArithmeticError("Esposizione short oltre il budget al ribilanciamento")
        if cash < 0 and qty > 0:
            fill(-min(qty, ceil(-cash / sale * qscale)), "finanziamento")
        if cash < -1e-6:
            raise ArithmeticError("Liquidità negativa")
        if qty < 0:
            worst_liability = -qty / qscale * (ah + fee)
            pending_cover = worst_liability > 1.25 * (cash - worst_liability)
        if qty > 0:
            long_bars += 1
        elif qty < 0:
            short_bars += 1
        nav = cash + qty / qscale * (bc - fee if qty > 0 else ac + fee)
        if units:
            unit = nav / units
            if unit <= 0:
                raise ArithmeticError(f'Insolvenza alla chiusura {t}')
            peak = max(peak, unit)
            min_ratio = min(min_ratio, unit / peak)
            unit_curve[i] = unit
        nav_curve[i] = nav
        prev_t, prev_bid, prev_ask = t, bc, ac
    effective_flows = [v[0] for v in flows]
    if effective_flows != market.t[market.flows].tolist():
        raise AssertionError("Flussi in date diverse dal PAC")
    final_qty = sum(delta for _, delta, _, _ in trades)
    mark = prev_bid - fee if qty >= 0 else prev_ask + fee
    rebuilt = (fsum(v for _, v in flows) - fsum(v for _, v in financing_ledger)
               - fsum(q/qscale * (p + sign(q)*fee) for _, q, p, _ in trades)
               + final_qty / qscale * mark)
    if final_qty != qty or not isclose(rebuilt, nav_curve[-1], abs_tol=1e-6):
        raise ArithmeticError("Il registro non riconcilia il patrimonio")
    years = (market.t[-1] + 900 - effective_flows[0]) / (365.2425 * 86400)
    active = len(rows) - market.flows[0]
    month = market.month_index
    return dict(final=nav_curve[-1], contributed=fsum(v for _,v in flows), contributions=len(flows),
                twr=100*expm1(log(unit_curve[-1]) / years), xirr=xirr(market.t[market.flows],market.t[-1]+900,nav_curve[-1]),
                dd=100*(1-min_ratio), annual=rates(unit_curve[month],market.month_end),
                monthly_unit=dict(zip(market.month_end,unit_curve[month])), monthly_nav=dict(zip(market.month_end,nav_curve[month])),
                buys=buys, sells=sells, carry=financing, fees=total_fees+abs(qty)/qscale*fee, turnover=turnover,
                long_pct=100*long_bars/active,short_pct=100*short_bars/active, margin_calls=calls,
                reconstructed_final=rebuilt, final_milliounces=qty), dict(flows=flows,trades=trades,financing=financing_ledger)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cmd = cli.add_subparsers(dest="action", required=True)
    test = cmd.add_parser("test")
    test.add_argument("window", choices=("A","B","C","D","E"))
    test.add_argument("output", type=Path)
    test.add_argument("inputs", type=Path, nargs="+")
    choose = cmd.add_parser("scelta")
    choose.add_argument("output", type=Path)
    choose.add_argument("training", type=Path, nargs=2)
    args = cli.parse_args()
    if args.action == "scelta":
        results = [json.loads(path.read_bytes()) for path in args.training]
        if {r["window"] for r in results} != {"A","B"}:
            raise ValueError("Per la selezione servono A e B")
        scores = {}
        for name in MODELS:
            delta = [r["models"][name]["rolling"]["twr"] - r["models"]["PAC"]["rolling"]["twr"] for r in results]
            worst_dd = max(r["models"][name]["rolling"]["dd"] for r in results)
            scores[name] = (min(delta), mean(delta), -worst_dd)
        order = sorted(MODELS,key=lambda name:(*[-v for v in scores[name]],name))
        args.output.write_text(json.dumps(dict(scelta=order[0],score={n:scores[n] for n in order}), indent=2)+'\n')
        return
    if args.window in ("C","D","E") and not args.output.with_name("scelta.json").is_file():
        raise ValueError("Fissare la scelta prima di simulare le finestre di verifica")
    start,end=map(timestamp,WINDOWS[args.window])
    history = [row for source in args.inputs for row in load_rows(source) if row[0]<end]
    market=Market(history,start,end,[])
    rows,changes=prepare(history,start,end)
    if len(rows)!=len(market.t) or any(row[0]!=t for row,t in zip(rows,market.t)):
        raise ArithmeticError("Calendarizzazione diversa dal riferimento PAC")
    results={"window":args.window,"first":int(market.t[0]),"end":int(market.t[-1]+900),
             "flow_times":market.t[market.flows].tolist(),"models":{}}
    ledger={}
    for name in ("PAC",*MODELS):
        results["models"][name]={}
        for cost in COSTS:
            stats, records = simulate(market,name,cost) if name=="PAC" else run_account(rows,changes[name],market,cost)
            results["models"][name][cost]=stats
            ledger[f'{name}_{cost}']=records
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.with_name(args.output.stem+'-ordini.json.gz').write_bytes(gzip.compress(json.dumps(ledger,separators=(',',':')).encode(),mtime=0))
    args.output.write_text(json.dumps(results,allow_nan=False,separators=(',',':'))+'\n')


if __name__ == "__main__":
    main()
