"""Independent paired repricing of endpoint layers under primary declared account quantities."""

import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path

from .independent import date_keys, digest, dump
from .independent_events import allocation_oracle, correlated
from .independent_signs import direction, net_money, price_file
from .independent_trajectory import supplementary


def audit(o):
    w = o.private / "independent"
    ld = o.private / "ledger"
    manifest = ld / "layer-sign-changes.json"
    cases = json.loads(manifest.read_text())
    req = {(r["channel"], r["id"]): r for r in cases}
    tasks = {}
    events = {}
    accounts = {}
    details = []
    for room in sorted({c for c, i in req}):
        raw = list(
            map(
                json.loads,
                (o.private / "storico" / (room + ".jsonl")).read_text().splitlines(),
            )
        )
        universe = [t for r in raw if (t := supplementary(r, room))]
        for t in universe:
            if (room, t.msg) in req:
                tasks[room, t.msg] = t
                events[room, t.msg] = correlated(t, raw, universe)
        for split in (0, 1):
            accounts[room, split] = json.loads(
                (ld / f"{room}-layers-{split}.json").read_text()
            )["account"]["closed"]
    for sym, days in date_keys(tasks.values()).items():
        qs = price_file(o, w, "exness", sym, days)
        step = {"XAUUSD": 1.0, "BTCUSD": 0.01}.get(sym, 1000.0)
        for k, t in tasks.items():
            if t.symbol != sym:
                continue
            audit = {"primary": req[k]}
            for split in (0, 1):
                variant = "split" if split else "near"
                leg_results = []
                value = 0
                near, far = (t.high, t.low) if t.side == 1 else (t.low, t.high)
                for leg, level in enumerate([near, far] if split else [near]):
                    applied = accounts[k[0], split].get(str(10 * t.msg + leg))
                    if applied is None:
                        continue
                    order = replace(t, low=level, high=level)
                    qty = int(round(applied["qty"] / step))
                    b = allocation_oracle(
                        order,
                        qs,
                        events[k],
                        qty,
                        entry_kind="limit",
                        ties="adverse",
                        next_quote_at_horizon=True,
                    )
                    net = net_money(t, b, step, qs)
                    if net is None:
                        value = None
                    elif value is not None:
                        value += net
                    leg_results.append(
                        dict(
                            leg=leg,
                            units=qty,
                            status=b["status"],
                            entry_ms=b.get("entry_ms"),
                            fills=b.get("fills"),
                            net=net,
                        )
                    )
                audit[variant] = dict(net=value, legs=leg_results)
            old, new = audit["near"]["net"], audit["split"]["net"]
            if old is None or new is None:
                verdict = "unresolved"
            elif direction(old) == direction(req[k]["before"]) and direction(
                new
            ) == direction(req[k]["after"]):
                verdict = "confirms_both_signs"
            else:
                verdict = "different_sign"
            audit["verdict"] = verdict
            details.append(audit)
    for k in set(req) - set(tasks):
        details.append(dict(primary=req[k], verdict="unparsed"))
    path = w / "layer-audit.json"
    dump(path, details)
    assert len(details) == len(cases)
    pub = dict(
        attempted=len(cases),
        counts=dict(Counter(r["verdict"] for r in details)),
        matches_both_amounts=sum(
            r["verdict"] == "confirms_both_signs"
            and max(
                abs(r["primary"][v] - r[k]["net"])
                for v, k in [("before", "near"), ("after", "split")]
            )
            < 1e-6
            for r in details
        ),
        primary_set_sha256=digest(manifest),
        private_details_sha256=digest(path),
        sources="Original Telegram messages and reply chains, native raw Exness archive prices, no primary price, event or per-leg profit used to build the orders.",
        conditional="One-risk-budget vs two equal risk budgets is a research variant. Primary admission and actual number of tradable steps per leg are held fixed. Zero-admission legs contribute zero. This does not establish that a user actually traded either endpoint.",
    )
    dump(o.public, pub)
    print(pub["counts"])


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    for k in ["private", "gold", "fx", "histdata", "public"]:
        a.add_argument("--" + k, type=Path, required=True)
    audit(a.parse_args())
