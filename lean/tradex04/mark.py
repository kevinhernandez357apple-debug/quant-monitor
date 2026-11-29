"""Replay against the sealed extended archive through the latest observable BTC quote."""

from collections import Counter
from datetime import datetime
import json
import os
import numpy as np
from lean.tradex_audit.independent import digest, read_market
from lean.tradex03.accounts import ROOMS, Market, books
from lean.tradex03.independent_account import Account
from lean.tradex03.independent_compare import check_book
from lean.tradex03.independent_quotes import QuoteBook
from lean.tradex03.independent_run import reader, dump, serialize
from lean.tradex03.parser_correction import correct
from lean.tradex03.paths import cohort, compute
from .replay import PRIVATE, PUB, PARENT, CLOCK, summaries
from .evidence import stamp


def main():
    os.umask(0o077)
    spec = json.loads((PUB / "cutoff.json").read_text())
    if not spec["prefix_identical"] or not spec["ticks_after_original_end"]:
        raise ValueError("No verified follow-on data in this snapshot")
    when = int(datetime.fromisoformat(spec["as_of_utc"]).timestamp() * 1000)
    blocks = []
    for date, r in spec["raw_archive"].items():
        if r["status"] != 200:
            continue
        base = PRIVATE / "extended-btc/archive" / r["file_sha256"]
        if digest(base / r["url"].split("/")[-1]) != r["file_sha256"]:
            raise ValueError("Acquired BTC archive changed")
        quotes, _ = read_market("BTCUSD", {date}, base, "exness")
        blocks.append(quotes)
    obs = np.concatenate(blocks)
    market = Market()
    reader2 = QuoteBook()
    previous = reader2.raw["BTCUSD"]
    additions = obs[(obs["ms"] > market.latest["BTCUSD"]) & (obs["ms"] <= when)]
    if len(additions) != spec["ticks_after_original_end"]:
        raise ValueError("Unexpected new coverage")
    market.sets["exness", "BTCUSD"].append(additions)
    market.latest["BTCUSD"] = int(additions["ms"][-1])
    reader2.raw["BTCUSD"] = np.concatenate([previous, additions])
    reader2.times["BTCUSD"] = reader2.raw["BTCUSD"]["ms"]
    parent = reader(PARENT / "paths/e4h24-managed.json.gz")
    changed = {}
    for room in ROOMS:
        sig, upd = cohort(room, transform=correct)
        for k, s in sig.items():
            if s["symbol"] == "BTCUSD":
                changed[room, k] = compute(
                    s, upd[k], market, "managed", CLOCK, market.latest["BTCUSD"]
                )
    original_mark = int(previous["ms"][-1])
    duration = np.diff(np.r_[original_mark, additions["ms"]])
    result = dict(
        snapshot_sha256=digest(PUB / "cutoff.json"),
        observation_end=stamp(market.latest["BTCUSD"]),
        largest_interquote_gap_ms=int(duration.max()),
        gaps_over_60s=int(np.sum(duration > 60000)),
        cases={},
    )
    for label in ("parent", "S1"):
        source = parent if label == "parent" else reader(PRIVATE / "S1-paths.json.gz")
        profiles = {
            r: [changed.get((r, p["id"]), p) for p in ss] for r, ss in source.items()
        }
        changes = Counter()
        private = []
        for r in ROOMS:
            for old, new in zip(source[r], profiles[r], strict=True):
                if old != new:
                    changes[old["status"] + " -> " + new["status"]] += 1
                    private.append((r, old, new))
        tag = "cutoff-" + label
        joined = {(r, p["id"]): p for r, ss in profiles.items() for p in ss}
        mine = {}
        for n in (*ROOMS, "shared1000", "shared5000"):
            pool = (
                joined
                if n.startswith("shared")
                else {k: p for k, p in joined.items() if k[0] == n}
            )
            mine[n] = serialize(
                Account(5000 if n == "shared5000" else 1000, reader2, True).simulate(
                    pool
                )
            )
        private_sha = dump(PRIVATE / (tag + "-independent.json.gz"), mine)
        pri = books(market, profiles, tag, folder=PRIVATE)
        accounts = {}
        for n, x in pri.items():
            book = reader(PRIVATE / "accounts" / (tag + "-" + n + ".json.gz"))
            match = check_book(book, mine[n], x["tick_risk"])
            if (
                not match["account_match"]
                or abs(match["primary_tick_dd"] - match["independent_fresh_tick_dd"])
                > 1e-7
            ):
                raise ValueError("Independent accounts disagree for " + n)
            accounts[n] = dict(**summaries(x), match=match)
        result["cases"][label] = dict(
            path_changes=changes,
            trace_sha256=dump(PRIVATE / (tag + "-changes.json.gz"), private),
            private_sha256=private_sha,
            accounts=accounts,
        )
        print(
            label,
            changes,
            round(accounts["shared5000"]["nav"], 2),
            accounts["shared5000"]["open"],
            flush=True,
        )
    dest = PUB / "aggiornamento-quotazioni.json"
    dump(dest, result)
    dest.chmod(0o644)


if __name__ == "__main__":
    main()
