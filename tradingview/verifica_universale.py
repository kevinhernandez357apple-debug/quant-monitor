"""Backtest giornaliero di tre regole predefinite su portafogli indipendenti in USD."""
import argparse
import calendar
from collections import defaultdict
from datetime import date, timedelta
import gzip
import json
from pathlib import Path

ASSETS = ("SPY", "IEF", "GLD", "DBC")
MODELS = ("A", "B", "C")


def load(path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


def simulate(rows, start, end, model, initial, stress=False, spot=False):
    spread_cost = .002 if stress else .0005
    borrow = .03 if stress else .005

    def fee(price):
        if spot:
            return .15 if stress else .05
        return price * spread_cost

    history, equity, orders = {}, initial, []
    peak_leverage = 0.0
    cash, qty = initial, 0.0
    pending = previous_date = None
    closes, highs, lows = [], [], []
    previous_close = entry = 0.0
    refused = margin_signals = 0
    for row in rows:
        day = date.fromisoformat(row[0])
        if day >= end:
            break
        op, hi, lo, close = row[1:5]
        ask_op, ask_hi, _, ask_close = row[5:9] if spot else (op, hi, lo, close)
        # Rolling channels use only the preceding sessions. The SMA includes today's close.
        eligible = day >= start and len(closes) >= 199
        if eligible:
            moving_average = (sum(closes[-199:]) + close) / 200
            if qty < 0 and previous_date is not None:
                cash -= abs(qty) * previous_close * borrow * (day - previous_date).days / 365
            if model == "BH" and not history:
                pending = .85 * initial / ask_op
            if pending is not None:
                if qty:
                    exit_price = op if qty > 0 else ask_op
                    cash += qty * (exit_price - entry) - abs(qty) * fee(exit_price)
                    qty = 0.0
                if pending:
                    fill = ask_op if pending > 0 else op
                    if abs(pending) * (fill + fee(fill)) <= cash:
                        qty, entry = pending, fill
                        cash -= abs(qty) * fee(fill)
                        orders.append((row[0], qty, fill))
                    else:
                        refused += 1
                pending = None
            mark = close if qty >= 0 else ask_close
            equity = cash + qty * (mark - entry) - abs(qty) * fee(mark)
            if equity <= 0:
                raise ValueError("Patrimonio esaurito")
            exposure = abs(qty) * mark / equity
            peak_leverage = max(peak_leverage, exposure)
            history[day] = equity
            if model != "BH":
                side = 1 if qty > 0 else -1 if qty < 0 else 0
                target = side
                if qty < 0 and exposure >= 1:
                    target = 0
                    margin_signals += 1
                elif model == "A":
                    if close > moving_average:
                        target = 1
                    elif close < moving_average:
                        target = 0
                else:
                    ent = 55 if model == "B" else 5
                    ext = 20 if model == "B" else 5
                    if model == "B":
                        bull, bear = close > max(highs[-ent:]), close < min(lows[-ent:])
                        exit_long, exit_short = close < min(lows[-ext:]), close > max(highs[-ext:])
                    else:
                        bull = close > moving_average and close < min(lows[-ent:])
                        bear = close < moving_average and close > max(highs[-ent:])
                        exit_long = close > max(highs[-ext:]) or close < moving_average
                        exit_short = close < min(lows[-ext:]) or close > moving_average
                    if bull:
                        target = 1
                    elif bear:
                        target = -1
                    elif (side == 1 and exit_long) or (side == -1 and exit_short):
                        target = 0
                if target != side:
                    pending = target * .85 * equity / close
        previous_date = day
        previous_close = ask_close
        closes.append(close)
        highs.append(hi)
        lows.append(lo)
    return history, {"entries":len(orders), "refused":refused, "margin_exits":margin_signals,
                     "max_exposure_at_close_pct":100 * peak_leverage}


def summarize(history, start, end, initial):
    dates = sorted(history)
    if not dates:
        raise ValueError("Nessuna quotazione nella finestra")
    peak, dd = initial, 0.0
    years, quarters, months = {}, defaultdict(list), {}
    year_base = quarter_base = initial
    day0 = start - timedelta(days=1)
    months[12 * day0.year + day0.month] = initial
    for i, day in enumerate(dates):
        nav = history[day]
        peak = max(nav, peak)
        dd = max(dd, 1 - nav / peak)
        next_day = dates[i+1] if i+1 < len(dates) else end
        if next_day.month == day.month and next_day.year == day.year:
            continue
        month_end = date(day.year, day.month, calendar.monthrange(day.year, day.month)[1])
        if month_end >= end:
            continue
        months[12 * day.year + day.month] = nav
        if day.month in (3, 6, 9, 12):
            quarters[day.month // 3].append((day.year, 100 * (nav / quarter_base - 1)))
            quarter_base = nav
        if day.month == 12:
            years[str(day.year)] = 100 * (nav / year_base - 1)
            year_base = nav
    final = history[dates[-1]]
    rolling = [100 * (v / months[m-12] - 1) for m,v in months.items() if m-12 in months]
    elapsed = (end - start).days / 365.2425
    return {
        "start":start.isoformat(), "last_session":dates[-1].isoformat(), "end_nav":final,
        "cagr_pct":100 * ((final / initial) ** (1 / elapsed) - 1), "dd_pct":dd * 100,
        "annual_pct":years, "partial_pct":100*(final/year_base-1) if str(dates[-1].year) not in years else None,
        "quarter_pct":dict(quarters), "rolling_12m_count":len(rolling),
        "min_rolling_12m_pct":min(rolling) if rolling else None,
        "rolling_12m_at_least_15":sum(v >= 15 for v in rolling)
    }


def portfolio(data, start, end, model, stress):
    sleeves, details = {}, {}
    initial = 10_000 / len(ASSETS)
    for symbol in ASSETS:
        nav, fills = simulate(data[symbol], start, end, model, initial, stress)
        sleeves[symbol] = nav
        details[symbol] = {**summarize(nav, start, end, initial), **fills}
    capital = {s:initial for s in ASSETS}
    path = {}
    for day in sorted(set().union(*sleeves.values())):
        for symbol in ASSETS:
            capital[symbol] = sleeves[symbol].get(day, capital[symbol])
        path[day] = sum(capital.values())
    return {"portfolio":summarize(path, start, end, 10_000), "assets":details},path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("choose","test"))
    p.add_argument("prices",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--model",choices=MODELS)
    p.add_argument("--spot",type=Path)
    args = p.parse_args()
    data = load(args.prices)
    if args.stage == "choose":
        start, end = date(2008,1,1), date(2015,1,1)
        # Truncate physically before fitting, including indicator initialization.
        data = {s:[r for r in bars if r[0] < end.isoformat()] for s,bars in data.items()}
        out = {m:portfolio(data,start,end,m,False)[0] for m in MODELS}
        def score(model):
            stats = out[model]["portfolio"]
            returns = stats["annual_pct"].values()
            return (sum(v >= 15 for v in returns), min(returns), stats["cagr_pct"])
        out["chosen"] = max(MODELS,key=score)
    else:
        if args.model is None:
            p.error("Serve una regola congelata prima della verifica")
        start = date(2015,1,1)
        last = min(data[s][-1][0] for s in ASSETS)
        end = date.fromisoformat(last) + timedelta(days=1)
        out = {"chosen":args.model}
        for label,model,stress in (("base",args.model,False),("stress",args.model,True),("buyhold","BH",False)):
            out[label],nav = portfolio(data,start,end,model,stress)
            if label=="base":
                out["daily_nav"]={d.isoformat():v for d,v in nav.items()}
        if args.spot:
            spot = load(args.spot)
            stop = date.fromisoformat(spot[-1][0]) + timedelta(days=1)
            nav,fills = simulate(spot,start,stop,args.model,10_000,spot=True)
            out["spot"]={**summarize(nav,start,stop,10_000),**fills}
    args.output.write_text(json.dumps(out,indent=2)+"\n")
    print(out["chosen"])


if __name__=="__main__":
    main()
