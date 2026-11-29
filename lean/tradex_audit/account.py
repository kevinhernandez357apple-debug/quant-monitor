"""Continuous USD research account. Positions reconcile to separate cash, marks and exits."""

from collections import Counter, defaultdict
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
import math

STEP = {
    "XAUUSD": 1.0,
    "BTCUSD": 0.01,
    "EURUSD": 1000.0,
    "GBPUSD": 1000.0,
    "USDCAD": 1000.0,
}
SLIP = {
    "XAUUSD": 0.05,
    "BTCUSD": 2.0,
    "EURUSD": 0.00002,
    "GBPUSD": 0.00002,
    "USDCAD": 0.00002,
}


def usd(amount, symbol, price):
    return amount / price if symbol == "USDCAD" else amount


def size(n, q):
    return math.floor((n + 1e-12) / q) * q


def notion(pos, price):
    return usd(abs(pos["qty"]) * price, pos["symbol"], price)


def run(
    paths,
    prices,
    feed,
    friction=True,
    initial=1000.0,
    *,
    margin_by_symbol=None,
    carry_rate=0.08,
):
    margin_rates = margin_by_symbol or {}
    cash = initial
    pos = {}
    finalized = {}
    exclusions = Counter()
    ledger = []
    daily = {}
    marks = []
    times = defaultdict(lambda: defaultdict(list))
    missing_market = Counter()
    for p in paths:
        if "entered" not in p:
            exclusions[p["status"]] += 1
            continue
        start = p["entered"]
        key = p["id"]
        times[start]["enter"].append((key, p))
        for n, e in enumerate(p["events"]):
            times[e["at"]]["orders"].append((key, n, e))
        terminal = p["events"][-1]["at"] if p["events"] else start
        if "account_exit" in p:
            # New horizon studies hand over only the causal fallback quote, never a size.
            fallback = p["account_exit"]
            if fallback is None:
                missing_market["open_at_cutoff"] += 1
                terminal = max(terminal, p["observation_end"])
                times[terminal]["final_mark"]
            else:
                terminal = fallback["at"]
                times[terminal]["orders"].append(
                    (
                        key,
                        1000,
                        dict(
                            at=terminal,
                            kind="uncertainty_exit",
                            price=fallback["price"],
                            fraction=1.0,
                        ),
                    )
                )
        elif p["status"] not in ("tp1", "tp2", "sl", "manual", "time"):
            # Missing quote periods destroy the actual broker sequence. The model exits
            # at the first observed quote after uncertainty, never drops the entered trade.
            q = prices.interval(feed, p["symbol"], start, p["known"] + 14400000)
            import numpy as np

            nd = np.flatnonzero(np.diff(q["ms"]) > 60000)
            if p["status"] == "gap_open":
                halt = (
                    int(q["ms"][nd[0]]) + 60000
                    if len(nd)
                    else (int(q["ms"][-1]) + 60000)
                )
            else:
                halt = int(p.get("uncertain_at", max(start, terminal)))
            fresh = prices.interval(feed, p["symbol"], halt, halt + 7 * 86400000)
            if len(fresh):
                x = fresh[0]
                terminal = int(x["ms"])
                times[terminal]["orders"].append(
                    (
                        key,
                        1000,
                        dict(
                            at=terminal,
                            kind="uncertainty_exit",
                            price=float(x["bid" if p["side"] == 1 else "ask"]),
                            fraction=1.0,
                        ),
                    )
                )
            else:
                missing_market["open_at_cutoff"] += 1
                terminal = max(terminal, p["known"] + 14400000)
        # Financing modeled only for positions still open at the local rollover timestamp.
        ny = ZoneInfo("America/New_York")
        day = datetime.fromtimestamp(start / 1000, ny).date()
        last = datetime.fromtimestamp(terminal / 1000, ny).date()
        while day <= last:
            cutoff = int(datetime.combine(day, time(17), ny).timestamp() * 1000)
            if start < cutoff <= terminal and (
                p["symbol"] == "BTCUSD" or day.weekday() < 5
            ):
                times[cutoff]["carry"].append(
                    (key, 3 if day.weekday() == 2 and p["symbol"] != "BTCUSD" else 1)
                )
            day += timedelta(days=1)

    def valuations(t):
        pnl = margin = risk = 0.0
        stale = False
        for key, o in pos.items():
            quote = prices.mark(feed, o["symbol"], t)
            if quote is None:
                stale = True
                px = o["mark"]
            else:
                px = float(quote["bid" if o["d"] == 1 else "ask"])
                o["mark"] = px
            pnl += usd(o["qty"] * o["d"] * (px - o["entry"]), o["symbol"], px)
            margin += notion(o, px) * margin_rates.get(o["symbol"], 0.05)
            risk += max(
                0.0, usd(o["qty"] * o["d"] * (o["entry"] - o["stop"]), o["symbol"], px)
            )
        return cash + pnl, margin, risk, stale

    peak = initial
    dd = max_margin = max_risk = 0.0
    for t, batch in sorted(times.items()):

        def process(orders):
            nonlocal cash
            for key, n, e in sorted(orders, key=lambda x: (x[0], x[1])):
                if key not in pos:
                    continue
                o = pos[key]
                kind = e["kind"]
                if kind == "set_stop":
                    o["stop"] = e["price"]
                    continue
                fraction = e["fraction"]
                q = (
                    o["qty"]
                    if fraction == 1
                    else size(o["qty"] * fraction, STEP[o["symbol"]])
                )
                if q <= 0:
                    exclusions["partial_below_min"] += 1
                    continue
                slip = (
                    SLIP[o["symbol"]] if friction and not kind.startswith("tp") else 0.0
                )
                px = e["price"] - o["d"] * slip
                realized = usd(q * o["d"] * (px - o["entry"]), o["symbol"], px)
                cash += realized
                o["net"] += realized
                o["qty"] = round(o["qty"] - q, 8)
                ledger.append(
                    dict(id=key, at=t, kind=kind, qty=q, price=px, delta=realized)
                )
                if o["qty"] <= 0:
                    finalized[key] = dict(
                        net=o["net"],
                        qty=o["original"],
                        entered=o["entered"],
                        ended=t,
                        reason=kind,
                    )
                    del pos[key]

        # Finance the position held immediately prior to cutoff; exits of old lots precede new risk.
        for key, days in batch["carry"]:
            if key in pos and friction:
                o = pos[key]
                quote = prices.mark(feed, o["symbol"], t)
                px = (
                    float(quote["bid" if o["d"] == 1 else "ask"])
                    if quote is not None
                    else o["mark"]
                )
                cost = notion(o, px) * carry_rate * days / 365
                cash -= cost
                o["net"] -= cost
                ledger.append(
                    dict(
                        id=key,
                        at=t,
                        kind="carry_estimate",
                        qty=o["qty"],
                        price=px,
                        delta=-cost,
                    )
                )
        fresh_ids = {k for k, _ in batch["enter"]}
        process([v for v in batch["orders"] if v[0] not in fresh_ids])
        for key, p in sorted(batch["enter"]):
            equity, margin, risk, stale = valuations(t)
            symbol = p["symbol"]
            d = p["side"]
            px = p["entry"] + d * (SLIP[symbol] if friction else 0.0)
            price_risk = usd(abs(px - p["sl"]), symbol, px)
            nom = usd(px, symbol, px)
            if stale or equity <= 0 or price_risk <= 0:
                exclusions["stale_or_no_equity"] += 1
                continue
            allowance = max(
                0.0, min(0.01 * equity * p.get("risk_share", 1.0), 0.03 * equity - risk)
            )
            quantity = size(
                min(
                    allowance / price_risk,
                    max(0.0, equity - margin) / (margin_rates.get(symbol, 0.05) * nom),
                ),
                STEP[symbol],
            )
            if quantity <= 0:
                exclusions["risk_margin_or_minimum"] += 1
                continue
            pos[key] = dict(
                qty=quantity,
                original=quantity,
                net=0.0,
                symbol=symbol,
                d=d,
                entry=px,
                stop=p["sl"],
                entered=t,
                mark=px,
            )
            ledger.append(
                dict(id=key, at=t, kind="entry", qty=quantity, price=px, delta=0.0)
            )
        process([v for v in batch["orders"] if v[0] in fresh_ids])
        equity, margin, risk, stale = valuations(t)
        peak = max(peak, equity)
        dd = max(dd, 1 - equity / peak)
        max_risk = max(max_risk, risk / max(equity, 1e-12))
        max_margin = max(max_margin, margin / max(equity, 1e-12))
        marks.append((t, cash, equity, margin, risk, stale))
        daily[str(datetime.fromtimestamp(t / 1000, timezone.utc).date())] = equity
    net = [v["net"] for v in finalized.values()]
    wins = [x for x in net if x > 0]
    loss = [x for x in net if x < 0]
    assert abs(sum(e["delta"] for e in ledger) + initial - cash) < 1e-7
    equity = marks[-1][2] if marks else cash
    return dict(
        summary=dict(
            initial_usd=initial,
            final_equity_usd=equity,
            cash_usd=cash,
            unrealized_usd=equity - cash,
            open_positions=len(pos),
            closed=len(net),
            profitable=len(wins),
            losses=len(loss),
            mean_win=sum(wins) / len(wins) if wins else None,
            mean_loss=sum(loss) / len(loss) if loss else None,
            win_loss_size_ratio=(sum(wins) / len(wins)) / (-sum(loss) / len(loss))
            if loss and wins
            else None,
            profit_factor=sum(wins) / -sum(loss) if loss else None,
            worst_loss=min(loss, default=None),
            cumulative_loss=sum(loss),
            top3_loss=sum(sorted(loss)[:3]),
            fees_slippage_convention=f"spread plus assumed market-order slippage and {carry_rate:.0%} annual rollover; no separate commission"
            if friction
            else "bid/ask only",
            max_event_drawdown=dd,
            max_event_risk=max_risk,
            max_event_margin=max_margin,
            executed_entries=len(finalized) + len(pos),
            fills=sum(e["kind"] != "carry_estimate" for e in ledger),
            gap_exit=sum(v["reason"] == "uncertainty_exit" for v in finalized.values()),
            exclusions=dict(exclusions),
            carry_usd=sum(-e["delta"] for e in ledger if e["kind"] == "carry_estimate"),
        ),
        closed=finalized,
        events=ledger,
        nav=marks,
    )
