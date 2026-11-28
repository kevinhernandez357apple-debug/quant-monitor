"""Apply a separately written management ledger to original text and raw UTC quote archives."""

import argparse
import json
from collections import Counter, defaultdict
from dataclasses import asdict, replace
from pathlib import Path
import re

from .independent import date_keys, digest, dump, parse, read_market
from .independent_events import allocation_oracle, correlated


def supplementary(row, channel):
    """Same frozen sample, with a supplementary decoder for preselected external ticket IDs."""
    raw = row["text"] or ""
    # A parenthesized risk distance annotates a stop without claiming that a TP was reached.
    text = re.sub(r"\(\s*\d+(?:[.,]\d+)?\s*PIPS?\s*\)", "", raw, flags=re.I)
    text = re.sub(r"\b(SL)(?=\d)", r"\1 ", text, flags=re.I)
    # Printed two-digit suffix in four-digit gold ranges, e.g. 5123–25.
    text = re.sub(
        r"\b(\d{4})\s*[-–]\s*(\d{2})(?![\d.,])",
        lambda m: m[1] + "-" + m[1][:2] + m[2],
        text,
    )
    is_btc = bool(re.search(r"\bBTC\s*/?\s*USD\b", text, flags=re.I))
    if is_btc:
        text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
        # Only symbol tokenization is shared; the returned original symbol is restored.
        text = re.sub(r"\bBTC\s*/?\s*USD\b", "XAUUSD", text, flags=re.I)
    t = parse({**row, "text": text}, channel)
    if t and is_btc:
        return replace(t, symbol="BTCUSD")
    return t


def classify(z):
    if z is None:
        return None
    return "profit" if z > 1e-9 else "loss" if z < -1e-9 else "flat"


def run(args):
    w = args.private / "independent"
    initial = json.loads((w / "sample.json").read_text())["sample"]
    # Input rows for independent audit declare only the channel, message identifier, and
    # number of minimum trade steps, optionally with per-step USD conversion and fee.
    additional = json.loads(args.extra.read_text()) if args.extra else []
    selected = []
    for row in initial:
        selected.append(
            dict(
                channel=row["channel"],
                msg=row["msg"],
                units=2,
                reason="preregistered_two_steps",
            )
        )
    selected.extend(additional)
    keys = {(x["channel"], x["msg"]) for x in selected}
    all_t = {}
    usable = {}
    raw = {}
    for f in sorted((args.private / "storico").glob("*.jsonl")):
        rr = [json.loads(line) for line in f.read_text().splitlines()]
        raw[f.stem] = rr
        all_t[f.stem] = [t for r in rr if (t := supplementary(r, f.stem))]
        usable.update(
            {(f.stem, t.msg): t for t in all_t[f.stem] if (f.stem, t.msg) in keys}
        )
    days = date_keys(usable.values())
    results = []
    sources = {}
    for sym, dd in days.items():
        source = args.gold if sym == "XAUUSD" else args.fx
        quotes, prov = read_market(sym, dd, source, "exness")
        sources.update(prov)
        for request in selected:
            key = request["channel"], request["msg"]
            t = usable.get(key)
            if t is None or t.symbol != sym:
                continue
            updates = correlated(t, raw[t.channel], all_t[t.channel])
            qty = request["units"]
            fee = request.get("step_fee_per_side", 0)
            gross_step_value = request.get("value_per_step", 1.0)
            if not qty or qty < 1:
                raise ValueError(
                    "In audit serve il numero di passi negoziabili positivi"
                )
            # Work in quote-currency price units per trade step. When cash conversion is
            # supplied, the caller must document its currency and timestamp.
            fees = fee / gross_step_value
            static = allocation_oracle(t, quotes, [], qty, fees)
            managed = allocation_oracle(t, quotes, updates, qty, fees)

            def outcome(v):
                return (
                    classify(v.get("step_net"))
                    if v.get("step_net") is not None
                    else None
                )

            results.append(
                dict(
                    request=request,
                    static=static,
                    managed=managed,
                    raw_updates=[asdict(a) for a in updates],
                    model_static_sign=outcome(static),
                    model_managed_sign=outcome(managed),
                )
            )
    missing = [x for x in selected if (x["channel"], x["msg"]) not in usable]
    dump(w / "trajectory.json", dict(results=results, missing=missing))
    by = defaultdict(Counter)
    for row in results:
        cohort = row["request"]["reason"]
        by[cohort]["reconstructed"] += 1
        if row["raw_updates"]:
            by[cohort]["with_known_updated_instructions"] += 1
        s = row["model_static_sign"]
        m = row["model_managed_sign"]
        if s and m:
            by[cohort]["resolved_both"] += 1
            if {s, m} == {"profit", "loss"}:
                by[cohort]["profit_loss_flip"] += 1
        else:
            by[cohort]["unresolved"] += 1
        if row["managed"].get("actions"):
            by[cohort]["executed_update"] += 1
    report = dict(
        prereg_sha=digest(w / "management-protocol.json"),
        private_detail_sha=digest(w / "trajectory.json"),
        cohort={k: dict(v) for k, v in by.items()},
        unparsed=len(missing),
        source_sha256=sources,
        primary_comparison="Awaiting primary results"
        if not args.extra
        else "Additional rows are outcome-selected and kept separate.",
        research_assumption="Preregistered sample uses two minimum trade steps per position and zero fees to isolate the price path. Account returns and personal executions are outside this diagnostic.",
        limitations="For inferred unlinked messages, competing signals can leave attribution unresolved. Distinct prices at an unordered stop or entry require separate bounds; discretionary splits and optional overall closures cannot be uniquely attributed.",
    )
    dump(args.public, report)
    print(report["cohort"], report["unparsed"])


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    for opt in ["private", "gold", "fx", "public"]:
        a.add_argument("--" + opt, type=Path, required=True)
    a.add_argument("--extra", type=Path)
    run(a.parse_args())
