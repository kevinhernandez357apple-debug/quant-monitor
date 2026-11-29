"""Second EUR ledger using the separate C++ decoded quote files and pre-sizing events."""

from collections import Counter, defaultdict
from itertools import groupby
import math
import os
import numpy as np
from lean.tradex03.accounts import Market, ROOMS
from lean.tradex03.independent_account import schedule
from lean.tradex03.independent_quotes import QuoteBook
from lean.tradex03.independent_run import reader, dump
from lean.tradex_audit.account import STEP, SLIP
from lean.tradex_audit.independent import digest
from .replay import PARENT, PUB, PRIVATE


def conversion(amount, fx):
    return amount / float(fx["ask"] if amount > 0 else fx["bid"])


class Verifier:
    def __init__(self, start, rate, market):
        self.cash = self.peak = start
        self.used_rate = rate
        self.market = market
        self.held = {}
        self.decisions = {}
        self.profit = defaultdict(float)
        self.finished = {}
        self.exclusions = Counter()
        self.fills = []
        self.nav = []
        self.dd = 0.0
        self.skipped = 0

    def exposure(self, t):
        book = self.cash
        deposit = loss = 0.0
        fresh = True
        if self.held:
            fx = self.market.mark("exness", "EURUSD", t)
            if fx is None:
                raise ValueError("Missing EUR cross")
        for pos in self.held.values():
            raw = self.market.mark("exness", pos["symbol"], t)
            fresh &= raw is not None
            side = pos["side"]
            if raw is not None:
                pos["last"] = float(raw["bid" if side == 1 else "ask"])
            usd_per_quote = 1 / pos["last"] if pos["symbol"] == "USDCAD" else 1.0
            value = side * pos["qty"] * (pos["last"] - pos["entry"]) * usd_per_quote
            book += conversion(value, fx)
            deposit += (
                self.used_rate * pos["qty"] * pos["last"] * usd_per_quote / fx["bid"]
            )
            loss += (
                max(0.0, side * pos["qty"] * (pos["entry"] - pos["stop"]))
                * usd_per_quote
                / fx["bid"]
            )
        return book, deposit, loss, fresh

    def order(self, key, t, kind, p):
        if kind == "asof_mark":
            return
        fx = self.market.mark("exness", "EURUSD", t)
        if fx is None:
            raise ValueError("Missing executable FX at order")
        if kind == "entry":
            nav, margin, open_risk, fresh = self.exposure(t)
            sym = p["symbol"]
            lot = STEP[sym]
            entry = p["entry"] + p["side"] * SLIP[sym]
            usd_per_quote = 1 / entry if sym == "USDCAD" else 1.0
            loss_per_lot = abs(entry - p["sl"]) * lot * usd_per_quote / fx["bid"]
            collateral_per_lot = (
                lot * entry * usd_per_quote * self.used_rate / fx["bid"]
            )
            if not fresh or nav <= 0 or loss_per_lot <= 0:
                rejection = "stale_or_no_equity"
            else:
                budget = max(0.0, min(0.01 * nav, 0.03 * nav - open_risk))
                limit = min(
                    budget / loss_per_lot, max(0.0, nav - margin) / collateral_per_lot
                )
                nr = math.floor(limit + 1e-12 / lot)
                if nr > 0:
                    qty = nr * lot
                    self.held[key] = dict(
                        symbol=sym,
                        side=p["side"],
                        entry=entry,
                        stop=p["sl"],
                        qty=qty,
                        last=entry,
                    )
                    self.decisions[key] = qty
                    self.fills.append((key, t, "entry", qty, entry, 0.0))
                    return
                rejection = "risk_margin_or_minimum"
            self.decisions[key] = rejection
            self.exclusions[rejection] += 1
            return
        o = self.held.get(key)
        if o is None:
            return
        if kind == "set_stop":
            o["stop"] = p["price"]
            return
        if kind == "funding":
            raw = self.market.mark("exness", o["symbol"], t)
            px = (
                o["last"]
                if raw is None
                else float(raw["bid" if o["side"] == 1 else "ask"])
            )
            volume = o["qty"]
            amount = -volume * px * 0.08 * p / 365
            kind = "carry_estimate"
        else:
            if p["fraction"] < 1:
                lot = STEP[o["symbol"]]
                volume = math.floor((o["qty"] * p["fraction"] + 1e-12) / lot) * lot
            else:
                volume = o["qty"]
            if volume <= 0:
                self.exclusions["partial_below_min"] += 1
                return
            px = p["price"] - (
                0.0 if kind.startswith("tp") else o["side"] * SLIP[o["symbol"]]
            )
            amount = volume * o["side"] * (px - o["entry"])
            o["qty"] = round(o["qty"] - volume, 8)
        if o["symbol"] == "USDCAD":
            amount /= px
        net = conversion(amount, fx)
        self.cash += net
        self.profit[key] += net
        self.fills.append((key, t, kind, volume, px, net))
        if o["qty"] == 0:
            self.finished[key] = self.profit[key]
            del self.held[key]

    def value_between_events(self, start, end):
        if not self.held or start == end:
            return
        ordered = {p["symbol"] for p in self.held.values()} | {"EURUSD"}
        streams = {}
        for sym in ordered:
            actual = self.market.interval("exness", sym, start + 1, end + 1)
            before = self.market.before(sym, start)
            streams[sym] = (actual, before)
        grid = np.unique(np.concatenate([q["ms"] for q, _ in streams.values()]))
        if not len(grid):
            return
        indexed = {}
        fresh = np.ones(len(grid), dtype=bool)
        for sym, (q, last) in streams.items():
            buf = np.concatenate(([last], q)) if last is not None else q
            idx = np.searchsorted(buf["ms"], grid, side="right") - 1
            if np.any(idx < 0):
                raise ValueError("Missing prior mark")
            series = buf[idx]
            fresh &= grid - series["ms"] <= 60000
            indexed[sym] = series
        level = np.full(len(grid), self.cash)
        for o in self.held.values():
            px = indexed[o["symbol"]]["bid" if o["side"] == 1 else "ask"]
            usd = o["side"] * (px - o["entry"]) * o["qty"]
            if o["symbol"] == "USDCAD":
                usd = usd / px
            level += np.where(
                usd > 0, usd / indexed["EURUSD"]["ask"], usd / indexed["EURUSD"]["bid"]
            )
        self.skipped += int(np.sum(~fresh))
        self.mark_curve(level[fresh])

    def mark_curve(self, levels):
        if len(levels):
            peaks = np.maximum.accumulate(np.maximum(self.peak, levels))
            self.dd = max(self.dd, float(np.max((peaks - levels) / peaks)))
            self.peak = float(peaks[-1])

    def replay(self, pooled, quotes):
        events, unfilled = schedule(pooled, quotes)
        encoded = lambda k: k[0] + "-" + str(k[1])
        self.decisions.update({encoded(k): v for k, v in unfilled.items()})
        self.exclusions.update(unfilled.values())
        last = None
        for t, entries in groupby(events, key=lambda e: e[0]):
            if last is not None:
                self.value_between_events(last, t)
            for _, _, key, _, kind, data in entries:
                self.order(encoded(key), t, kind, data)
            state = self.exposure(t)
            self.nav.append([t, self.cash, *state[:3], not state[3]])
            if state[3]:
                self.mark_curve(np.array([state[0]]))
            last = t
        return self


def main():
    os.umask(0o077)
    before = reader(PARENT / "paths/e4h24-managed.json.gz")
    candidates = {
        (r, p["id"]): p
        for r, values in before.items()
        for p in values
        if p["symbol"] != "BTCUSD"
    }
    prices = Market()
    ticks = QuoteBook()
    stats = {}
    for label, margin in (("EUR-base", 0.05), ("EUR-cap500", 0.002)):
        stats[label] = {}
        for name in (*ROOMS, "shared1000", "shared5000"):
            pool = (
                candidates
                if name.startswith("shared")
                else {k: p for k, p in candidates.items() if k[0] == name}
            )
            ledger = Verifier(
                5000.0 if name == "shared5000" else 1000.0, margin, prices
            ).replay(pool, ticks)
            private_sha = dump(
                PRIVATE / (label + "-control-" + name + ".json.gz"),
                dict(
                    decisions=ledger.decisions,
                    fills=ledger.fills,
                    nav=ledger.nav,
                    closed=ledger.finished,
                ),
            )
            # Only after independent sizing, valuation and fills read the ledger being tested.
            other = reader(PRIVATE / (label + "-" + name + ".json.gz"))
            diff = other["summary"]
            if (
                ledger.decisions != other["decisions"]
                or ledger.exclusions != Counter(diff["exclusions"])
                or set(ledger.finished) != set(other["closed"])
            ):
                raise ValueError("Different admissions or closures " + name)
            if len(ledger.fills) != len(other["fills"]) or any(
                list(a[:3]) != b[:3]
                for a, b in zip(ledger.fills, other["fills"], strict=True)
            ):
                raise ValueError("Fills not aligned")
            fill_errors = [
                max(abs(x - y) for x, y in zip(a[3:], b[3:], strict=True))
                for a, b in zip(ledger.fills, other["fills"], strict=True)
            ]
            e = (
                np.asarray(ledger.nav) - np.asarray(other["nav"])
                if ledger.nav
                else np.zeros((1, 6))
            )
            money_err = max(
                abs(ledger.cash - diff["cash"]),
                max(fill_errors, default=0),
                float(np.max(abs(e))),
                max(
                    (abs(v - other["closed"][k]) for k, v in ledger.finished.items()),
                    default=0,
                ),
            )
            if (
                money_err > 1e-7
                or abs(ledger.dd - diff["tick_dd"]) > 1e-9
                or ledger.skipped != diff["stale_marks_skipped"]
            ):
                raise ValueError(
                    "EUR mark/cash discrepancy "
                    + name
                    + str(
                        (
                            money_err,
                            ledger.dd,
                            diff["tick_dd"],
                            ledger.skipped,
                            diff["stale_marks_skipped"],
                        )
                    )
                )
            stats[label][name] = dict(
                match=True,
                decisions=len(ledger.decisions),
                fills=len(ledger.fills),
                navs=len(ledger.nav),
                max_abs_money_or_intermediate_mark_error=money_err,
                dd_absolute_error=abs(ledger.dd - diff["tick_dd"]),
                trace_sha256=private_sha,
            )
    f = PUB / "euro-verifica.json"
    dump(
        f,
        dict(
            design_sha256=digest(PUB / "euro-protocollo.json"),
            scope="Independent native-currency sizing, realized cash, packets, DD, exclusion reasons and NAV from pre-sizing event paths. The clock and program of candidate actions are shared. Paired Exness ticks decoded separately.",
            cases=stats,
        ),
    )
    f.chmod(0o644)


if __name__ == "__main__":
    main()
