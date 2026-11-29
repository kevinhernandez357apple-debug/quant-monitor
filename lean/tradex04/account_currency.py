"""Account-currency admission, realized cash and executable-side intraposition marks."""

from collections import Counter
from datetime import datetime, timezone
import os
import numpy as np
from lean.tradex03.accounts import ROOMS
from lean.tradex03.independent_account import (
    Account,
    Drawdown,
    Holding,
    LOTS,
    dollars,
    steps,
    schedule,
    summary,
)
from lean.tradex03.independent_quotes import QuoteBook
from lean.tradex03.independent_run import dump, reader, serialize
from lean.tradex_audit.independent import digest
from .replay import PARENT, PUB, PRIVATE


def to_eur(usd, bid, ask):
    return usd / (ask if usd >= 0 else bid)


class EurMarks(Drawdown):
    def open_interval(self, quotes, positions, cash, start, end):
        if not positions or end <= start:
            return
        symbols = {o.symbol for o in positions.values()} | {"EURUSD"}
        parts = []
        for sym in symbols:
            ts = quotes.times[sym]
            left, right = ts.searchsorted([start, end], side="right")
            parts.append(ts[left:right])
        grid = np.unique(np.concatenate(parts))
        if not len(grid):
            return
        nav = np.full(len(grid), cash)
        fresh = np.ones(len(grid), dtype=bool)
        marked = {}
        for sym in symbols:
            stamps = quotes.times[sym]
            idx = stamps.searchsorted(grid, side="right") - 1
            fresh &= (idx >= 0) & (grid - stamps[np.maximum(idx, 0)] <= 60000)
            marked[sym] = quotes.raw[sym][np.maximum(idx, 0)]
        fx = marked["EURUSD"]
        for p in positions.values():
            quote = marked[p.symbol]
            value = p.marked(quote["bid" if p.direction == 1 else "ask"])
            nav += value / np.where(value >= 0, fx["ask"], fx["bid"])
        self.skipped += int(np.count_nonzero(~fresh))
        self.add(nav[fresh])


class NativeAccount(Account):
    def __init__(self, initial, quotes, eur, *, high_leverage=False, fine=True):
        super().__init__(initial, quotes, fine, high_leverage=high_leverage)
        self.eur = eur
        if self.eur and fine:
            self.fine = EurMarks(initial)
        self.rejected = Counter()
        self.partial_requests = Counter()
        self.max_fx_age = 0

    def cross(self, t):
        if not self.eur:
            return 1.0, 1.0
        times = self.quotes.times["EURUSD"]
        i = int(times.searchsorted(t, side="right")) - 1
        if i < 0 or t - int(times[i]) > 60000:
            raise ValueError("Unobservable contemporaneous account-currency conversion")
        self.max_fx_age = max(self.max_fx_age, t - int(times[i]))
        q = self.quotes.raw["EURUSD"][i]
        return float(q["bid"]), float(q["ask"])

    def valuation(self, t):
        if not self.eur or not self.positions:
            return super().valuation(t)
        b, a = self.cross(t)
        eq, mar, risk = self.cash, 0.0, 0.0
        fresh = True
        for p in self.positions.values():
            mark = self.quotes.mark(p.symbol, p.direction, t)
            if mark is None:
                fresh = False
            else:
                p.last_mark = mark
            eq += to_eur(p.marked(p.last_mark), b, a)
            mar += (
                self.margin_rates[p.symbol]
                * dollars(p.qty * p.last_mark, p.symbol, p.last_mark)
                / b
            )
            risk += (
                max(
                    0.0,
                    -dollars(
                        p.direction * p.qty * (p.stop - p.opening),
                        p.symbol,
                        p.last_mark,
                    ),
                )
                / b
            )
        return eq, mar, risk, fresh

    def book(self, key, t, kind, qty, px, amount):
        if amount:
            amount = to_eur(amount, *self.cross(t))
        return super().book(key, t, kind, qty, px, amount)

    def apply(self, key, t, kind, v):
        if kind != "entry":
            p = self.positions.get(key)
            if p is not None and kind == "partial":
                self.partial_requests["requested"] += 1
                packet_count = steps(p.symbol, p.qty * v["fraction"])
                self.partial_requests[
                    "rounded_to_zero" if packet_count == 0 else "executed"
                ] += 1
            return super().apply(key, t, kind, v)
        sym = v["symbol"]
        lot, slip = LOTS[sym]
        side = v["side"]
        px = v["entry"] + side * slip
        eq, used, risk, fresh = self.valuation(t)
        bid, _ = self.cross(t)
        loss = dollars(abs(px - v["sl"]), sym, px) / bid
        margin = self.margin_rates[sym] * dollars(px, sym, px) / bid
        if not fresh or eq <= 0 or loss <= 0:
            reason = "stale_or_no_equity"
        else:
            limits = {
                "ticket_risk": 0.01 * eq * v.get("risk_share", 1) / loss,
                "portfolio_risk": max(0, 0.03 * eq - risk) / loss,
                "margin": max(0, eq - used) / margin,
            }
            failed = [k for k, value in limits.items() if steps(sym, value) == 0]
            if not failed:
                num = steps(sym, min(limits.values()))
                self.positions[key] = Holding(sym, side, px, v["sl"], num, px, num)
                self.decisions[key] = num * lot
                self.book(key, t, "entry", num * lot, px, 0)
                return
            self.rejected["+".join(failed)] += 1
            reason = "risk_margin_or_minimum"
        self.decisions[key] = reason
        self.exclusions[reason] += 1


def verify_realizations(account, pooled):
    cash = account.start
    opening = {}
    max_diff = 0.0
    stamps = account.quotes.times["EURUSD"]
    raw = account.quotes.raw["EURUSD"]
    for k, t, kind, q, px, reported in account.fills:
        s = pooled[k]["symbol"]
        if kind == "entry":
            opening[k] = px
            assert reported == 0
            continue
        if kind == "carry_estimate":
            day = datetime.fromtimestamp(t / 1000, timezone.utc)
            c = (
                -q
                * px
                * (3 if day.weekday() == 2 and s != "BTCUSD" else 1)
                * 0.08
                / 365
            )
        else:
            c = pooled[k]["side"] * q * (px - opening[k])
        if s == "USDCAD":
            c /= px
        if account.eur:
            i = int(stamps.searchsorted(t, side="right")) - 1
            c /= float(raw[i]["ask" if c >= 0 else "bid"])
        max_diff = max(max_diff, abs(c - reported))
        cash += c
    if abs(cash - account.cash) > 1e-7 or max_diff > 1e-7:
        raise ValueError("Cash reconstruction failed")
    return max_diff


def main():
    os.umask(0o077)
    orig = reader(PARENT / "paths/e4h24-managed.json.gz")
    qs = QuoteBook()
    flat = {(r, p["id"]): p for r, items in orig.items() for p in items}
    pool = {k: p for k, p in flat.items() if p["symbol"] != "BTCUSD"}
    times = qs.times["EURUSD"]
    age_by_symbol = {}
    for sym in sorted({p["symbol"] for p in flat.values()}):
        wait = []
        for p in flat.values():
            if p["symbol"] != sym or "entered" not in p:
                continue
            t = p["entered"]
            i = times.searchsorted(t, side="right") - 1
            wait.append(t - int(times[i]) if i >= 0 else float("inf"))
        age_by_symbol[sym] = dict(
            potential_fills=len(wait),
            over_60s=sum(x > 60000 for x in wait),
            max_ms=max(wait),
        )
    events, _ = schedule(pool, qs)
    ages = [
        t - int(times[int(times.searchsorted(t, side="right")) - 1]) for t, *_ in events
    ]
    if max(ages) > 60000:
        raise ValueError("Insufficient FX quotes for the FX/metals cohort")
    result = dict(
        prereg_sha256=digest(PUB / "euro-protocollo.json"),
        roots_all=len(flat),
        roots_subset=len(pool),
        age_at_candidate_entry=age_by_symbol,
        max_ms_at_any_scheduled_event=max(ages),
        cases={},
    )
    for eur in (False, True):
        for high in (False, True):
            label = ("EUR" if eur else "USD") + ("-cap500" if high else "-base")
            result["cases"][label] = {}
            for name in (*ROOMS, "shared1000", "shared5000"):
                p = (
                    pool
                    if name.startswith("shared")
                    else {k: v for k, v in pool.items() if k[0] == name}
                )
                start = 5000 if name == "shared5000" else 1000
                account = NativeAccount(start, qs, eur, high_leverage=high).simulate(p)
                reference = None
                if not eur:
                    other = Account(start, qs, True, high_leverage=high).simulate(p)
                    if (
                        account.decisions != other.decisions
                        or account.fills != other.fills
                        or account.nav != other.nav
                        or account.fine.max_dd != other.fine.max_dd
                    ):
                        raise ValueError("USD control failed")
                    reference = (
                        "all admissions, fills, marked NAV and tick drawdown agree"
                    )
                result["cases"][label][name] = dict(
                    **summary(account),
                    account_currency=label[:3],
                    usd_control=reference,
                    excluded_lot_reasons=account.rejected,
                    partial_requests=account.partial_requests,
                    max_fx_age_ms=account.max_fx_age,
                    max_native_cash_flow_error=verify_realizations(account, p),
                    private_ledger_sha256=dump(
                        PRIVATE / (label + "-" + name + ".json.gz"), serialize(account)
                    ),
                )
            print(
                label,
                round(result["cases"][label]["shared5000"]["final"], 2),
                flush=True,
            )
    f = PUB / "conto-eur.json"
    dump(f, result)
    f.chmod(0o644)


if __name__ == "__main__":
    main()
