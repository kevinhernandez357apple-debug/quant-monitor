"""Continuous financed books and intraposition valuation on bid/ask quote changes."""

from collections import Counter, defaultdict
from functools import lru_cache
import gzip
import hashlib
import json
import numpy as np
from lean.tradex_audit.account import run
from lean.tradex_audit.paths import Prices
from .paths import PRIVATE, PUBLIC, save

ROOMS = ("APEX", "AURUM", "NINJA", "SNIPER", "TITAN")
FACTOR = 10**9


class Market(Prices):
    def __init__(self):
        super().__init__()
        self.latest = {
            s: max(int(q[-1]["ms"]) for q in arrays)
            for (f, s), arrays in self.sets.items()
            if f == "exness"
        }

    @lru_cache(maxsize=100000)
    def mark(self, feed, symbol, t):
        return super().mark(feed, symbol, t)

    def before(self, sym, t):
        for part in reversed(self.sets["exness", sym]):
            i = part["ms"].searchsorted(t, side="right") - 1
            if i >= 0:
                return part[i]
        return None


def intraposition(book, paths, market, margin_rates):
    events = defaultdict(list)
    stops = defaultdict(list)
    lookup = {p["id"]: p for p in paths}
    for e in book["events"]:
        events[e["at"]].append(e)
    for key, p in lookup.items():
        for e in p["events"]:
            if e["kind"] == "set_stop":
                stops[e["at"]].append((key, e["price"]))
    observed = sorted({row[0] for row in book["nav"]} | events.keys() | stops.keys())
    cash = peak = book["summary"]["initial_usd"]
    worst = 0.0
    min_margin_level = None
    max_dollar_risk = max_risk_fraction = max_gold_weight = 0.0
    max_open = max_rooms = max_gold = n_marks = stale = 0
    open_ms = cross_ms = opposite_ms = gold_ms = 0
    widened = []
    held = {}

    def measure(times, old=False):
        nonlocal \
            peak, \
            worst, \
            min_margin_level, \
            max_dollar_risk, \
            max_risk_fraction, \
            n_marks, \
            stale, \
            max_gold_weight
        ts = np.asarray(times, dtype=np.int64)
        if len(ts) == 0:
            return
        equity = np.full(len(ts), cash)
        margin = np.zeros(len(ts))
        risk = np.zeros(len(ts))
        gold = np.zeros(len(ts))
        gross = np.zeros(len(ts))
        fresh = np.ones(len(ts), dtype=bool)
        symbols = {v["symbol"] for v in held.values()}
        for symbol in symbols:
            data = market.interval("exness", symbol, int(ts[0]), int(ts[-1]) + 1)
            prev = market.before(symbol, int(ts[0]) - 1)
            if prev is not None:
                data = np.concatenate(([prev], data))
            idx = data["ms"].searchsorted(ts, side="right") - 1
            if np.any(idx < 0):
                raise ValueError("Open position has no earlier quote")
            q = data[idx]
            fresh &= ts - q["ms"] <= 60000
            for o in held.values():
                if o["symbol"] != symbol:
                    continue
                px = q["bid" if o["side"] == 1 else "ask"]
                convert = px if symbol == "USDCAD" else 1.0
                equity += o["qty"] * o["side"] * (px - o["entry"]) / convert
                nominal = o["qty"] * px / convert
                gross += nominal
                margin += nominal * margin_rates.get(symbol, 0.05)
                risk += np.maximum(
                    0.0, o["qty"] * o["side"] * (o["entry"] - o["stop"]) / convert
                )
                if symbol == "XAUUSD":
                    gold += nominal
        peaks = np.maximum.accumulate(np.maximum(peak, equity))
        worst = max(worst, float(np.max(1 - equity / peaks)))
        peak = float(peaks[-1])
        active = margin > 0
        if active.any():
            level = float(np.min(equity[active] / margin[active]))
            min_margin_level = (
                min(min_margin_level, level) if min_margin_level is not None else level
            )
            max_gold_weight = max(
                max_gold_weight, float(np.max(gold[active] / gross[active]))
            )
        max_dollar_risk = max(max_dollar_risk, float(np.max(risk)))
        max_risk_fraction = max(
            max_risk_fraction, float(np.max(np.divide(risk, np.maximum(equity, 1e-12))))
        )
        if old:
            n_marks += len(ts)
            stale += int((~fresh).sum())

    previous = observed[0] if observed else 0
    for t in observed:
        if held and t > previous:
            symbols = {o["symbol"] for o in held.values()}
            times = [
                market.interval("exness", sym, previous + 1, t + 1)["ms"]
                for sym in symbols
            ]
            # Simultaneous quotes are marked together; include t just before orders/rollover.
            grid = np.unique(np.concatenate([*times, np.array([t])]))
            measure(grid, True)
            rooms = {o["room"] for o in held.values()}
            opposite = any(
                len({o["side"] for o in held.values() if o["symbol"] == s}) > 1
                for s in symbols
            )
            elapsed = t - previous
            open_ms += elapsed
            cross_ms += elapsed * (len(rooms) > 1)
            opposite_ms += elapsed * opposite
            gold_ms += elapsed * ("XAUUSD" in symbols)
        # Widening applies only to lots actually on the account, even if closed on this tick.
        entering = {e["id"]: e for e in events[t] if e["kind"] == "entry"}
        for k, new in stops[t]:
            o = held.get(k)
            if o is None and k not in entering:
                continue
            p = lookup[k]
            side = p["side"]
            old = o["stop"] if o else p["sl"]
            if side * (new - old) < 0:
                q = o["qty"] if o else entering[k]["qty"]
                px = market.before(p["symbol"], t)["bid" if side == 1 else "ask"]
                fx = px if p["symbol"] == "USDCAD" else 1.0
                widened.append(
                    dict(key=k, at=t, distance_change_usd=q * abs(new - old) / fx)
                )
            if o:
                o["stop"] = new
        for e in events[t]:
            k = e["id"]
            p = lookup[k]
            if e["kind"] == "entry":
                held[k] = dict(
                    room=p["room"],
                    symbol=p["symbol"],
                    side=p["side"],
                    entry=e["price"],
                    qty=e["qty"],
                    stop=next((a for i, a in reversed(stops[t]) if i == k), p["sl"]),
                )
            elif e["kind"] != "carry_estimate":
                held[k]["qty"] = round(held[k]["qty"] - e["qty"], 8)
                if held[k]["qty"] == 0:
                    del held[k]
            cash += e["delta"]
        measure([t])
        max_open = max(max_open, len(held))
        max_rooms = max(max_rooms, len({o["room"] for o in held.values()}))
        max_gold = max(max_gold, sum(o["symbol"] == "XAUUSD" for o in held.values()))
        previous = t
    levels = [x["distance_change_usd"] for x in widened]
    return dict(
        max_tick_drawdown=worst,
        max_event_drawdown=book["summary"]["max_event_drawdown"],
        quote_milliseconds_while_open=n_marks,
        stale_milliseconds_evaluated=stale,
        min_equity_over_used_margin=min_margin_level,
        stp_stopout_reached=min_margin_level is not None and min_margin_level <= 0.5,
        max_stop_risk_usd=max_dollar_risk,
        max_stop_risk_share=max_risk_fraction,
        widening_events=len(levels),
        distinct_positions_widened=len({x["key"] for x in widened}),
        max_widen_distance_cost_usd=max(levels, default=0),
        total_widen_distance_cost_usd=sum(levels),
        max_overlapping_positions=max_open,
        max_distinct_rooms=max_rooms,
        max_simultaneous_gold_positions=max_gold,
        time_in_market_hours=open_ms / 3600000,
        multiple_rooms_hours=cross_ms / 3600000,
        opposite_sides_same_asset_hours=opposite_ms / 3600000,
        gold_held_hours=gold_ms / 3600000,
        peak_gold_share_of_gross=max_gold_weight,
    )


def books(market, paths, code, *, margin_rates=None, carry_rate=0.08, folder=PRIVATE):
    margin_rates = margin_rates or {}
    grouped = {}
    flattened = []
    for index, room in enumerate(ROOMS):
        items = [dict(p, room=room, id=index * FACTOR + p["id"]) for p in paths[room]]
        if any(p["id"] >= FACTOR for p in paths[room]):
            raise ValueError("Root ID overflow")
        flattened.extend(items)
        grouped[room] = (items, 1000)
    grouped.update({"shared1000": (flattened, 1000), "shared5000": (flattened, 5000)})
    summaries = {}
    for name, (items, initial) in grouped.items():
        b = run(
            items,
            market,
            "exness",
            initial=initial,
            margin_by_symbol=margin_rates,
            carry_rate=carry_rate,
        )
        book_hash_file = folder / "accounts" / f"{code}-{name}.json.gz"
        save(book_hash_file, b)
        closed = b["closed"]
        lookup = {p["id"]: p for p in items}
        by_room = defaultdict(Counter)
        by_cause = defaultdict(Counter)
        for k, x in closed.items():
            a = by_room[lookup[k]["room"]]
            a["closed"] += 1
            a["net_usd"] += x["net"]
            a = by_cause[x["reason"]]
            a["closed"] += 1
            a["net_usd"] += x["net"]
        summaries[name] = dict(
            summary=b["summary"],
            by_room=dict(by_room),
            by_exit=dict(by_cause),
            tick_risk=intraposition(b, items, market, margin_rates),
            ledger_sha256=hashlib.sha256(book_hash_file.read_bytes()).hexdigest(),
        )
    return summaries


def main():
    markets = Market()
    for f in sorted((PRIVATE / "paths").glob("*.json.gz")):
        code = f.name.split(".")[0]
        with gzip.open(f, "rt") as stream:
            paths = json.load(stream)
        result = books(markets, paths, code)
        save(PUBLIC / (code + ".json"), result)
        print(code, flush=True)


def contract_controls():
    market = Market()
    with gzip.open(PRIVATE / "paths/e4h24-managed.json.gz", "rt") as f:
        paths = json.load(f)
    for code, margin, rate in [
        (
            "e4h24-cap500",
            {s: 0.002 for s in ("XAUUSD", "EURUSD", "GBPUSD", "USDCAD")},
            0.08,
        ),
        ("e4h24-swap_zero", {}, 0.0),
    ]:
        save(
            PUBLIC / (code + ".json"),
            books(market, paths, code, margin_rates=margin, carry_rate=rate),
        )


if __name__ == "__main__":
    main()
    contract_controls()
