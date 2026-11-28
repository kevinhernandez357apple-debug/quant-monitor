"""Simulazione di strategie su XAU/USD M15 con quotazioni bid/ask e rollover."""
import argparse
import gzip
import json
import math
from datetime import datetime, timezone, date, time
from pathlib import Path

from segnali_xau import MODELS, signals
from verifica import load_rows


CAPITAL = 10_000.


class Account:
    def __init__(self, fee, financing):
        self.fee, self.financing = fee, financing
        self.cash = self.nav = self.peak = self.year_open = CAPITAL
        self.dd = self.carry = 0.
        self.qty = self.previous_t = self.rejected = self.margin_exits = 0
        self.stop = self.pending = None
        self.annual = {}
        self.months = {}
        self.ledger = []
        self.invested_bars = 0

    def mark(self, nav):
        self.nav = nav
        self.peak = max(self.peak, nav)
        self.dd = max(self.dd, 100 * (1 - nav / self.peak))

    def close(self, t, price, why):
        self.cash += self.qty * (price - self.entry) - abs(self.qty) * self.fee
        self.ledger.append([self.tin, t, self.qty, self.entry, price, self.carry, why])
        self.qty = 0
        self.stop = None
        self.mark(self.cash)

    def bar(self, row, signal, year, month):
        t, bo, _, bl, bc, ao, ah, _, ac = row
        if year not in self.annual:
            self.year_open = self.nav
        if self.qty:
            days = t // 86400 - self.previous_t // 86400
            charge = abs(self.qty) * self.previous_price * self.financing * days / 365
            self.carry += charge
            self.cash -= charge
        if self.pending is not None:
            qty, distance, why = self.pending
            self.pending = None
            if self.qty:
                self.close(t, bo if self.qty > 0 else ao, why)
            if qty:
                price = ao if qty > 0 else bo
                if abs(qty) * (price + self.fee) > self.cash:
                    self.rejected += 1
                else:
                    self.entry, self.tin, self.qty = price, t, qty
                    self.cash -= abs(qty) * self.fee
                    self.carry = 0.
                    self.stop = None if distance is None else price - math.copysign(distance, qty)
        if self.qty:
            self.invested_bars += 1
        if self.stop is not None:
            if self.qty > 0 and bl <= self.stop:
                self.close(t, min(bo, self.stop), "stop")
            elif self.qty < 0 and ah >= self.stop:
                self.close(t, max(ao, self.stop), "stop")
        self.previous_price = ac if self.qty < 0 else bc
        self.previous_t = t
        nav = self.cash
        if self.qty:
            nav += self.qty * (self.previous_price - self.entry) - abs(self.qty) * self.fee
        self.mark(nav)
        self.annual[year] = 100 * (self.nav / self.year_open - 1)
        self.months[month] = self.nav
        if self.qty < 0 and abs(self.qty) * ac >= self.nav:
            self.pending = (0, None, "margine")
            self.margin_exits += 1
        elif signal is not None:
            side, distance = signal
            current = (self.qty > 0) - (self.qty < 0)
            if side != current:
                units = math.floor(.85 * self.nav / bc) if side else 0
                if distance is not None:
                    units = min(units, math.floor(.0075 * self.nav / distance))
                self.pending = (side * max(units, 0), distance, "segnale")

    def finish(self, last, start, n):
        if self.qty:
            self.close(last[0] + 900, last[4] if self.qty > 0 else last[8], "fine")
        pnls = [q * (ex - en) - 2 * abs(q) * self.fee - carry
                for _, _, q, en, ex, carry, _ in self.ledger]
        assert math.isclose(CAPITAL + math.fsum(pnls), self.nav, abs_tol=1e-5)
        gain = math.fsum(x for x in pnls if x > 0)
        loss = -math.fsum(x for x in pnls if x < 0)
        years = (last[0] + 900 - start) / (365.2425 * 86400)
        return dict(final=self.nav, trades=len(pnls), dd=self.dd, annual=self.annual, monthly_nav=self.months,
                    cagr=(100 * ((self.nav / CAPITAL) ** (1 / years) - 1)) if years >= 1 else None,
                    pf=gain / loss if loss else None, wins=sum(v > 1.e-8 for v in pnls),
                    invested_bar_pct=100 * self.invested_bars / n, rejects=self.rejected,
                    financing_usd=math.fsum(r[5] for r in self.ledger), margins=self.margin_exits)


def utc(d):
    return int(datetime.combine(d, time(), tzinfo=timezone.utc).timestamp())


def run_accounts(output, start_date, end_date, stream, accounts):
    num = 0
    for row, targets in stream:
        if num == 0:
            first = row[0]
        num += 1
        dt = datetime.fromtimestamp(row[0], timezone.utc)
        year, month = dt.year, f"{dt.year}-{dt.month:02d}"
        for key, pair in accounts.items():
            for account in pair.values():
                account.bar(row, targets[key], year, month)
        last = row
    if not num:
        raise ValueError("Finestra priva di prezzi.")
    label = output.stem
    outdir = output.parent / "operazioni"
    outdir.mkdir(exist_ok=True, parents=True)
    result = dict(start=str(start_date), first=first, end_requested=str(end_date), end=last[0]+900,
                  n=num, models={})
    for key, pair in accounts.items():
        result["models"][key] = {}
        for name, account in pair.items():
            result["models"][key][name] = account.finish(last, utc(start_date), num)
            raw = json.dumps(account.ledger, separators=(",", ":")).encode()
            (outdir / f"{label}-{key}-{name}.json.gz").write_bytes(gzip.compress(raw, mtime=0))
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("prices", type=Path, nargs="+")
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True, help="Data esclusa in UTC")
    parser.add_argument("--models", nargs="+", choices=MODELS, default=MODELS)
    args = parser.parse_args()
    start, end = utc(args.start), utc(args.end)
    bars = [r for f in args.prices for r in load_rows(f) if r[0] < end]
    if any(a[0] >= b[0] for a,b in zip(bars,bars[1:])):
        parser.error("Le barre devono essere ordinate senza duplicati.")
    if not any(start <= r[0] < end for r in bars):
        parser.error("Finestra priva di prezzi.")
    accounts = {key: {"base": Account(.05, .03), "stress": Account(.15, .06)} for key in args.models}
    run_accounts(args.output, args.start, args.end, signals(bars, start, end), accounts)


if __name__ == "__main__":
    main()
