"""Registro operativo privato e controllo retrospettivo della data dei target rettificati."""

from collections import Counter
import argparse
import json
from pathlib import Path

import numpy as np

from .quotes import Quotes
from .replay import ROOT, consolidate, ms, gaps, COST, sides


def private_write(path, data):
    temporary = path.with_suffix(".part")
    temporary.touch(mode=0o600)
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(path)


def run(destination):
    feed = Quotes()

    def load(name):
        return json.loads((ROOT / name).read_text())

    raw = load("signals.json")
    dup = load("duplicate-map.json")
    all_ids = {}
    for row in raw:
        key = dup.get(str(row["id"]), row["id"])
        all_ids.setdefault(key, []).append(row["id"])
    records = consolidate(raw, dup)
    private = load("replay-private.json")["base"]
    paths = {p["id"]: p for p in private["model_paths"]}
    claims = load("price-claims.json")
    fills = {p["id"]: p for p in private["fills_0"]}
    results = []
    for row in records:
        p = paths[row["id"]]
        checks = []
        for u in row["updates"]:
            for op in u["operations"]:
                if op["kind"] != "move_target":
                    continue
                t = ms(u["available"]) + COST["base"]["latency_s"] * 1000
                end = p["exits"][-1]["t"] if p["exits"] else None
                if (
                    "entry" not in p
                    or t <= p["entry"]
                    or (end is not None and end <= t)
                ):
                    checks.append("no_model_position_at_revision")
                    continue
                ticks = feed.interval(p["entry"], t)[p["entry_ordinal"] :]
                if not len(ticks) or gaps(ticks["ms"], p["entry"], t):
                    checks.append("incomplete_quotes_before_revision")
                    continue
                bid, ask = sides(ticks, COST["base"])
                signed = (bid if p["side"] == 1 else ask) - op["price"]
                hit = bool(np.any(p["side"] * signed >= 0))
                checks.append(
                    "level_already_executable_before_revision"
                    if hit
                    else "level_not_yet_reached"
                )
        results.append(
            dict(
                ticket=row,
                source_post_ids=all_ids[row["id"]],
                hypothetical_path=p,
                hypothetical_account_without_flows=fills.get(row["id"]),
                updated_target_checks=checks,
                claim_checks=[c for c in claims if c["parent_id"] == row["id"]],
            )
        )
    private_write(ROOT / "registre-operationnel.json", results)
    checks = Counter(c for r in results for c in r["updated_target_checks"])
    summary = dict(
        tickets=len(results),
        originals_captured_by_signal_time=sum(
            ms(s["observed"]) <= ms(s["available"]) for s in raw
        ),
        ticket_posts=len(raw),
        source_post_edits=sum(bool(s["edited"]) for s in raw),
        linked_claims_whose_parent_was_observed_by_declaration=sum(
            c.get("observed_before_claim", False) for c in claims
        ),
        explicit_target_revisions=dict(checks),
        standalone_update_claims=len(claims),
        reading="Test only concerns explicit revised target prices; an earlier touch is marked solely on the independently observed quote side. The initial unobserved version of an edited post is unknown.",
    )
    destination.write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("destination", type=Path)
    run(cli.parse_args().destination)
