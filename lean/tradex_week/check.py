"""Recalculate real packet admissions, partials, costs, and cash separately on all closed weekly prefixes."""

import argparse
import json
from pathlib import Path

import numpy as np

from lean.annaly.quotes import DT
from lean.tradex03.independent_account import LOTS, Account
from lean.tradex03.independent_compare import check_book
from lean.tradex03.independent_quotes import QuoteBook
from lean.tradex03.independent_run import serialize
from lean.tradex04.forward import prefix
from lean.tradex_audit.parser import ms

from .week import dumps


class Tape(QuoteBook):
    def __init__(self, quote_root, cutoff):
        self.raw, self.times = {}, {}
        for folder in sorted(quote_root.iterdir()):
            if not folder.is_dir():
                continue
            segments = [np.memmap(p, DT, "r") for p in sorted(folder.glob("20*.ticks"))]
            if not segments:
                continue
            quotes = np.concatenate(segments)
            if np.any(np.diff(quotes["ms"]) < 0):
                raise ValueError(f"Unordered tape for {folder.name}")
            quotes = quotes[: quotes["ms"].searchsorted(cutoff, side="right")]
            self.raw[folder.name] = quotes
            self.times[folder.name] = quotes["ms"]

    @classmethod
    def from_run(cls, directory):
        manifest = json.loads((directory / "public/input-manifest.json").read_text())
        return cls(directory / "private/quotes", ms(manifest["cutoff_utc"]))

    def recovery(self, p, terminal):
        if p["status"] == "open_at_barrier":
            return None
        return super().recovery(p, terminal)


class Risk(Account):
    def apply(self, key, t, kind, values):
        # Represent the slipped stop as the risk book's exit, never as the resting order's trigger.
        if kind == "entry":
            values = dict(
                values, sl=values["sl"] - values["side"] * LOTS[values["symbol"]][1]
            )
        elif kind == "set_stop" and key in self.positions:
            pos = self.positions[key]
            values = dict(
                values, price=values["price"] - pos.direction * LOTS[pos.symbol][1]
            )
        return super().apply(key, t, kind, values)


def run(d):
    tapes = Tape.from_run(d)
    raw = json.loads((d / "private/paths.json").read_text())
    ledger = json.loads((d / "private/ledger.json").read_text())
    stats = json.loads((d / "public/conti.json").read_text())
    recs = {}
    for variant, paths in raw.items():
        recs[variant] = {}
        ordered = []
        for k, r in paths.items():
            room, uid = k.split("-")
            ordered.append(((room, int(uid)), r["root"]))
        ordered.sort(key=lambda t: (t[1]["known"], t[0]))
        ev = {
            k: (paths[f"{k[0]}-{k[1]}"]["path"], paths[f"{k[0]}-{k[1]}"]["unresolved"])
            for k, _ in ordered
        }
        for name, expected in ledger[variant].items():
            subset = [
                (k, s) for k, s in ordered if name.startswith("shared") or k[0] == name
            ]
            events, _prog = prefix(subset, ev)
            case = {(p["room"], p["id"] % 10**9): p for p in events}
            assert all(
                not {"qty", "admitted", "account", "net"}.intersection(x)
                for x in case.values()
            )
            initial = 5000 if name == "shared5000" else 1000
            acct = (Risk if variant.startswith("now_risk") else Account)(
                initial, tapes, True
            ).simulate(case)
            a = expected["ledger"]
            b = serialize(acct)
            ref = stats[variant][name]["summary"]
            check = check_book(a, b, {"max_tick_drawdown": ref["tick_drawdown"]})
            recs[variant][name] = check
    complete = [r for b in recs.values() for r in b.values()]
    out = {
        "books": len(complete),
        "match": sum(c["account_match"] for c in complete),
        "max_cash_discrepancy": max(c["final_error"] for c in complete),
        "funded_fills": sum(c["fill_count"] for c in complete),
        "profiles": recs,
        "scope": "Separate integer-packet USD account at shared uncapitalized entry/exit paths and common native Exness tape; quantity, cash, risk and financing recomputed. Portfolio scenarios overlap and fills are scenario-counted.",
    }
    dumps(d / "public/independent-ledgers.json", out)
    print(out["books"], out["match"], out["max_cash_discrepancy"])
    assert out["books"] == out["match"]


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("d", type=Path)
    run(a.parse_args().d)
