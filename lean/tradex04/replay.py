"""Recompute the five frozen studies and compare both independently funded books."""

from collections import Counter
import json
import os
from pathlib import Path

from lean.tradex_audit.independent import digest
from lean.tradex_audit.paths import path, GAP
from lean.tradex03.accounts import Market, books, ROOMS
from lean.tradex03.independent_account import Account
from lean.tradex03.independent_compare import check_book
from lean.tradex03.independent_quotes import QuoteBook
from lean.tradex03.independent_run import reader, dump, serialize
from lean.tradex03.parser_correction import correct
from lean.tradex03.paths import ORIGINAL, cohort, compute, with_fallback, HOUR

from .management import changes

ROOT = Path(__file__).resolve().parents[2]
PUB = ROOT / "risultati/TRADEX-04"
PRIVATE = ORIGINAL.parent / "tradex-04"
PARENT = ORIGINAL.parent / "tradex-03/corrected"
OLD_PUBLIC = ROOT / "risultati/TRADEX-03/parser-corretto/e4h24-managed.json"
CASES = ("S1", "S2", "L1", "R1", "E1")
CLOCK = (4, "from_fill", 24)


def instructions_path(s, ops, market):
    start = s["known"]
    end = start + 4 * HOUR

    def replay(end):
        q = market.interval("exness", s["symbol"], start, end + GAP + 1)
        return path(
            s, q, ops, "managed", entry_model="instruction", horizon_ms=end - start
        )

    p = replay(end)
    if "entered" in p:
        end = p["entered"] + 24 * HOUR
        if p["status"] in {"time", "gap_open"}:
            p = replay(end)
    return with_fallback(p, market, end, market.latest[s["symbol"]])


def summaries(d):
    x = d["summary"]
    return dict(
        nav=x["final_equity_usd"],
        cash=x["cash_usd"],
        open_pl=x["unrealized_usd"],
        open=x["open_positions"],
        admitted=x["executed_entries"],
        closed=x["closed"],
        winners=x["profitable"],
        dd=d["tick_risk"]["max_tick_drawdown"],
        excluded=x["exclusions"],
        profit_factor=x["profit_factor"],
        carry=x["carry_usd"],
    )


def main():
    os.umask(0o077)
    PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    (PRIVATE / "accounts").mkdir(mode=0o700, exist_ok=True)
    design = json.loads((PUB / "protocollo.json").read_text())
    if digest(OLD_PUBLIC) != design["parent_sha256"]:
        raise ValueError("Parent results changed")
    parent_file = PARENT / "paths/e4h24-managed.json.gz"
    original = reader(parent_file)
    old_books = json.loads(OLD_PUBLIC.read_text())
    raw = {}
    for room in ROOMS:
        f = ORIGINAL / "storico" / (room + ".jsonl")
        if digest(f) != design["private_sources"][room]:
            raise ValueError("Source dataset changed for " + room)
        raw[room] = [json.loads(line) for line in f.open()]
    market = Market()
    quotes = QuoteBook()
    result = dict(
        protocol_sha256=digest(PUB / "protocollo.json"),
        parent_paths_sha256=digest(parent_file),
        parent={n: summaries(d) for n, d in old_books.items()},
        cases={},
    )
    for case in CASES:
        signals = {}
        details = {}
        source_evidence = {}
        for room in ROOMS:
            roots, ops = cohort(room, transform=correct)
            base = {p["id"]: p for p in original[room]}
            if roots.keys() != base.keys():
                raise ValueError("Unmatched parent population")
            if case == "E1":
                stage, ev, counts = ops, [], Counter()
                eligible = {
                    k
                    for k, s in roots.items()
                    if s["style"] in {"now", "limit", "stop"}
                }
                counts["eligible_by_style"] = dict(
                    Counter(roots[k]["style"] for k in eligible)
                )
            else:
                stage, ev, counts = changes(case, raw[room], roots, ops)
                eligible = {k for k, _, _ in ev}
            amended = dict(base)
            for k in sorted(eligible):
                s = roots[k]
                amended[k] = (
                    instructions_path(s, stage[k], market)
                    if case == "E1"
                    else compute(
                        s,
                        stage[k],
                        market,
                        "managed",
                        CLOCK,
                        market.latest[s["symbol"]],
                    )
                )
            signals[room] = list(amended.values())
            changed = [k for k in eligible if amended[k] != base[k]]
            sourced = {u for _, u, _ in ev}
            executed = {
                e["source"]
                for k in changed
                for e in amended[k]["events"]
                if e.get("source") in sourced
            }
            details[room] = dict(
                counts=counts,
                candidate_roots=len(eligible),
                paths_changed=len(changed),
                changed_entry=sum(
                    (base[k].get("entered"), base[k].get("entry"))
                    != (amended[k].get("entered"), amended[k].get("entry"))
                    for k in changed
                ),
                altered_messages_seen_in_new_path_events=len(executed),
                status_changes=dict(
                    Counter(
                        base[k]["status"] + " -> " + amended[k]["status"]
                        for k in changed
                    )
                ),
            )
            source_evidence[room] = dict(messages=ev, changes=sorted(changed))
        source_hash = dump(PRIVATE / (case + "-sources.json.gz"), source_evidence)
        path_hash = dump(PRIVATE / (case + "-paths.json.gz"), signals)
        pooled = {
            (room, p["id"]): p for room, series in signals.items() for p in series
        }
        mine = {}
        for n in old_books:
            choices = (
                pooled
                if n.startswith("shared")
                else {k: v for k, v in pooled.items() if k[0] == n}
            )
            mine[n] = serialize(
                Account(5000 if n == "shared5000" else 1000, quotes, True).simulate(
                    choices
                )
            )
        independent_hash = dump(PRIVATE / (case + "-independent.json.gz"), mine)
        primary = books(market, signals, case, folder=PRIVATE)
        accounts = {}
        for n, record in primary.items():
            b = reader(PRIVATE / "accounts" / (case + "-" + n + ".json.gz"))
            comparison = check_book(b, mine[n], record["tick_risk"])
            if (
                not comparison["account_match"]
                or abs(
                    comparison["primary_tick_dd"]
                    - comparison["independent_fresh_tick_dd"]
                )
                > 1e-7
            ):
                raise ValueError("Independent books disagree: " + case + " " + n)
            accounts[n] = dict(
                **summaries(record),
                match=comparison,
                delta_parent=record["summary"]["final_equity_usd"]
                - old_books[n]["summary"]["final_equity_usd"],
            )
        result["cases"][case] = dict(
            accounts=accounts,
            details=details,
            source_evidence_sha256=source_hash,
            independent_sha256=independent_hash,
            paths_sha256=path_hash,
        )
        print(case, round(accounts["shared5000"]["nav"], 2), flush=True)
    outfile = PUB / "scenari.json"
    dump(outfile, result)
    outfile.chmod(0o644)


if __name__ == "__main__":
    main()
