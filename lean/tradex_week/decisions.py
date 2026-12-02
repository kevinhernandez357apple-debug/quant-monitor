"""Audit per-order minimum volume, risk budgets, margin and executable partials from the secondary ledger."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from lean.tradex03.independent_account import LOTS, dollars
from lean.tradex04.forward import prefix

from .check import Account, Risk, Tape
from .week import dumps


class Audit:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.attempts = []
        self.partials = []

    def apply(self, key, t, kind, values):
        if kind == "entry":
            sym = values["symbol"]
            side = values["side"]
            unit, slip = LOTS[sym]
            price = values["entry"] + side * slip
            stop = (
                values["sl"] - side * slip if isinstance(self, Risk) else values["sl"]
            )
            risk_packet = dollars(unit * abs(price - stop), sym, price)
            margin_packet = self.margin_rates[sym] * dollars(unit * price, sym, price)
            nav, used_margin, used_risk, fresh = self.valuation(t)
            ticket_budget = 0.01 * nav * values.get("risk_share", 1.0)
            portfolio_budget = max(0.0, 0.03 * nav - used_risk)
            free_margin = max(0.0, nav - used_margin)
            row = {
                "room": key[0],
                "root": key[1],
                "time_ms": t,
                "side": side,
                "price": price,
                "reference_stop": values["sl"],
                "budget_stop": stop,
                "equity": nav,
                "one_packet_qty": unit,
                "one_packet_risk": risk_packet,
                "one_packet_margin": margin_packet,
                "ticket_budget": ticket_budget,
                "portfolio_budget": portfolio_budget,
                "free_margin": free_margin,
            }
            reason = []
            if not fresh or nav <= 0 or risk_packet <= 0:
                reason.append("stale_or_no_equity")
            if risk_packet > ticket_budget + 1e-10:
                reason.append("ticket_risk")
            if risk_packet > portfolio_budget + 1e-10:
                reason.append("portfolio_risk")
            if margin_packet > free_margin + 1e-10:
                reason.append("margin")
            super().apply(key, t, kind, values)
            decision = self.decisions[key]
            if isinstance(decision, str):
                assert reason, (key, decision, row)
                row["qty"] = 0
                row["decision"] = "+".join(reason)
            else:
                assert not reason, (key, decision, row)
                row["qty"] = decision
                row["decision"] = "admitted"
            self.attempts.append(row)
        elif kind == "partial" and key in self.positions:
            before = self.positions[key].qty
            super().apply(key, t, kind, values)
            after = self.positions[key].qty if key in self.positions else 0
            self.partials.append(
                {
                    "room": key[0],
                    "root": key[1],
                    "time_ms": t,
                    "qty_before": before,
                    "fraction": values["fraction"],
                    "qty_closed": before - after,
                    "qty_after": after,
                }
            )
        else:
            super().apply(key, t, kind, values)


class BasicAudit(Audit, Account):
    pass


class SlippedAudit(Audit, Risk):
    pass


def save_csv(path, rows):
    with path.open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def run(directory):
    tapes = Tape(directory / "private/quotes/XAUUSD")
    encoded = json.loads((directory / "private/paths.json").read_text())
    backtest = json.loads((directory / "public/conti.json").read_text())
    all_orders, fractional_orders, stats = [], [], {}
    for variant, batch in encoded.items():
        stats[variant] = {}
        roots = [(k.rsplit("-", 1), v) for k, v in batch.items()]
        roots = [((room, int(ident)), v) for (room, ident), v in roots]
        roots.sort(key=lambda item: (item[1]["root"]["known"], item[0]))
        ordered = [(key, inputs["root"]) for key, inputs in roots]
        events = {key: (inputs["path"], inputs["unresolved"]) for key, inputs in roots}
        for name, book in backtest[variant].items():
            subset = [
                r for r in ordered if name.startswith("shared") or r[0][0] == name
            ]
            paths, _ = prefix(subset, events)
            cls = SlippedAudit if variant.startswith("now_risk") else BasicAudit
            ledger = cls(book["summary"]["initial"], tapes, False).simulate(
                {(p["room"], p["id"] % 10**9): p for p in paths}
            )
            assert abs(ledger.cash - book["summary"]["cash_usd"]) < 1e-8
            tag = {"version": variant, "account": name}
            all_orders.extend(tag | r for r in ledger.attempts)
            fractional_orders.extend(tag | r for r in ledger.partials)
            stats[variant][name] = {
                "at_executable_price": dict(
                    Counter(r["decision"] for r in ledger.attempts)
                ),
                "paths_without_entry": dict(
                    Counter(p["status"] for p in paths if "entered" not in p)
                ),
                "partials_eligible_requested": len(ledger.partials),
                "partials_rounded_zero": sum(
                    r["qty_closed"] == 0 for r in ledger.partials
                ),
                "partials_executed": sum(r["qty_closed"] > 0 for r in ledger.partials),
                "closed_net_winners": book["summary"]["profitable"],
                "funded_positions_closed_at_tp1": book["summary"][
                    "tp1_position_closes"
                ],
                "priced_paths_touched_tp1": book["summary"]["price_paths_tp1"],
            }
    save_csv(directory / "private/risk-details.csv", all_orders)
    save_csv(directory / "private/partial-details.csv", fractional_orders)
    dumps(directory / "public/motivi.json", stats)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    run(parser.parse_args().directory)
