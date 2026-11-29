"""Matched endpoint controls on the full cohort with one shared margin account."""

from collections import defaultdict
import json
import os
from lean.tradex03.accounts import ROOMS, Market, books, FACTOR
from lean.tradex03.independent_account import Account
from lean.tradex03.independent_compare import check_book
from lean.tradex03.independent_quotes import QuoteBook
from lean.tradex03.independent_run import reader, dump, serialize
from lean.tradex03.parser_correction import correct
from lean.tradex03.paths import cohort
from lean.tradex_audit.independent import digest
from .management import changes
from .replay import (
    ORIGINAL,
    PRIVATE,
    PUB,
    OLD_PUBLIC,
    PARENT,
    instructions_path,
    summaries,
)


def endpoint(s, leg):
    near, far = (s["hi"], s["lo"]) if s["side"] == 1 else (s["lo"], s["hi"])
    v = near if leg == 0 else far
    return dict(s, style="limit", lo=v, hi=v)


def instructions_for(updates, leg, case, new, source):
    edits = new if case == "L2C" and leg == 0 else updates
    adjusted = []
    for u in edits:
        if case == "L2C" and leg == 1 and u["id"] in source:
            continue
        fields = [
            (op, endpoint(value, leg) if op == "levels" else value)
            for op, value in u["ops"]
        ]
        adjusted.append(dict(u, ops=fields))
    return adjusted


def root_metrics(book, zone_keys):
    fills = defaultdict(list)
    for e in book["events"]:
        if e["kind"] == "entry":
            room_and_order, leg = divmod(e["id"], 10)
            fills[room_and_order].append((leg, e["price"], e["at"]))
    kept = set(fills) & zone_keys
    both = [s for s in kept if len(fills[s]) == 2]
    net = defaultdict(float)
    fully_closed = set()
    for i, c in book["closed"].items():
        key = int(i) // 10
        net[key] += c["net"]
    for key, legs in fills.items():
        if all(str(key * 10 + leg) in book["closed"] for leg, _, _ in legs):
            fully_closed.add(key)
    return dict(
        eligible_zones=len(zone_keys),
        zero_fills=len(zone_keys - kept),
        one_filled=len(kept) - len(both),
        both_filled=len(both),
        both_same_price_and_time=sum(fills[s][0][1:] == fills[s][1][1:] for s in both),
        unique_funded_roots=len(fills),
        unique_roots_fully_closed=len(fully_closed),
        positive_fully_closed_roots=sum(net[k] > 0 for k in fully_closed),
        total_net_fully_closed_roots=sum(net[k] for k in fully_closed),
    )


def main():
    os.umask(0o077)
    (PRIVATE / "accounts").mkdir(mode=0o700, exist_ok=True, parents=True)
    original = reader(PARENT / "paths/e4h24-managed.json.gz")
    design = json.loads((PUB / "protocollo.json").read_text())
    market = Market()
    quotes = QuoteBook()
    zone_keys = set()
    base = {n: summaries(x) for n, x in json.loads(OLD_PUBLIC.read_text()).items()}
    output = dict(protocol_sha256=digest(PUB / "strati-protocollo.json"), cases={})
    configured = {}
    for ir, room in enumerate(ROOMS):
        signals, old = cohort(room, transform=correct)
        f = ORIGINAL / "storico" / (room + ".jsonl")
        if digest(f) != design["private_sources"][room]:
            raise ValueError("Historical source changed")
        rows = [json.loads(l) for l in f.open()]
        new, edits, _ = changes("L1", rows, signals, old)
        byroot = defaultdict(set)
        for k, i, _ in edits:
            byroot[k].add(i)
        already = {p["id"]: p for p in original[room]}
        for k, s in signals.items():
            if room not in {"NINJA", "APEX"} or s["hi"] == s["lo"]:
                configured[room, k] = [dict(already[k], id=10 * k)]
                continue
            zone_keys.add(ir * (FACTOR // 10) + k)
            configured[room, k] = []
            for leg in range(2):
                d = endpoint(s, leg)
                ordinary = instructions_for(old[k], leg, "L2B", new[k], byroot[k])
                p = instructions_path(d, ordinary, market)
                modified = p
                if byroot[k]:
                    scoped = instructions_for(old[k], leg, "L2C", new[k], byroot[k])
                    modified = instructions_path(d, scoped, market)
                configured[room, k].append(
                    (dict(p, id=10 * k + leg), dict(modified, id=10 * k + leg))
                )
    for tag in ("L2A", "L2B", "L2C"):
        paths = {room: [] for room in ROOMS}
        for (room, _), seq in configured.items():
            if len(seq) == 1:
                paths[room].extend(seq)
                continue
            first_only = tag == "L2A"
            for full, scoped in seq[:1] if first_only else seq:
                p = scoped if tag == "L2C" else full
                paths[room].append(dict(p, risk_share=1.0 if first_only else 0.5))
        joined = {(room, p["id"]): p for room, rows in paths.items() for p in rows}
        independent = {}
        for n in base:
            choices = (
                joined
                if n.startswith("shared")
                else {k: p for k, p in joined.items() if k[0] == n}
            )
            independent[n] = serialize(
                Account(5000 if n == "shared5000" else 1000, quotes, True).simulate(
                    choices
                )
            )
        private_hash = dump(PRIVATE / (tag + "-independent.json.gz"), independent)
        path_hash = dump(PRIVATE / (tag + "-paths.json.gz"), paths)
        primary = books(market, paths, tag, folder=PRIVATE)
        accounts = {}
        for n in base:
            b = reader(PRIVATE / "accounts" / (tag + "-" + n + ".json.gz"))
            compare = check_book(b, independent[n], primary[n]["tick_risk"])
            if (
                not compare["account_match"]
                or abs(
                    compare["primary_tick_dd"] - compare["independent_fresh_tick_dd"]
                )
                > 1e-7
            ):
                raise ValueError("Disagreement in " + tag + " " + n)
            applicable = (
                zone_keys
                if n.startswith("shared")
                else {i for i in zone_keys if ROOMS[i // (FACTOR // 10)] == n}
            )
            accounts[n] = dict(
                **summaries(primary[n]), **root_metrics(b, applicable), match=compare
            )
        output["cases"][tag] = dict(
            accounts=accounts, independent_sha256=private_hash, paths_sha256=path_hash
        )
        print(tag, round(accounts["shared5000"]["nav"], 2), flush=True)
    f = PUB / "strati.json"
    dump(f, output)
    f.chmod(0o644)


if __name__ == "__main__":
    main()
