"""Match both frozen Annaly exits on the identical unedited archive and actual model quantities."""

from pathlib import Path
import argparse
import hashlib
import json

from lean.annaly import replay as r
from lean.annaly.tp1_check import close_first_target
from .annaly import inputs
from .design import save, sha

PRIVATE = r.ROOT.parent / "ANNALY-PAIR-02"
RULES = ("distributed", "full_tp1_50")
TARIFFS = ("base", "adverse")


def reconcile(books):
    a, b = ({f["id"]: f for f in books[name]} for name in RULES)
    common, only_a, only_b = (
        a.keys() & b.keys(),
        a.keys() - b.keys(),
        b.keys() - a.keys(),
    )
    for key in common:
        if a[key]["entry"] != b[key]["entry"]:
            raise ArithmeticError("Matched signal entered at different times")

    def total(idx, lookup):
        return sum(lookup[k]["pnl"] for k in idx)

    def sizes(idx, lookup):
        return sum(lookup[k]["entry_oz"] for k in idx)

    common_delta = total(common, b) - total(common, a)
    classified = [
        (key, a[key]["pnl"] > 0, b[key]["pnl"] > 0)
        for key in common
        if a[key]["pnl"] * b[key]["pnl"] < 0
    ]
    delta = common_delta + total(only_b, b) - total(only_a, a)
    if abs(delta - (total(b, b) - total(a, a))) > 1e-7:
        raise ArithmeticError("unreconciled realized P&L")
    return dict(
        common=len(common),
        common_quantity_changed=sum(
            a[k]["entry_oz"] != b[k]["entry_oz"] for k in common
        ),
        common_quantity_oz={RULES[0]: sizes(common, a), RULES[1]: sizes(common, b)},
        net_pnl_common_usd={RULES[0]: total(common, a), RULES[1]: total(common, b)},
        net_pnl_common_difference_usd=common_delta,
        only={
            rule: dict(
                count=len(idx), oz=sizes(idx, lookup), net_usd=total(idx, lookup)
            )
            for rule, idx, lookup in [(RULES[0], only_a, a), (RULES[1], only_b, b)]
        },
        pnl_difference_usd=delta,
        common_winner_to_loser=sum(x and not y for _, x, y in classified),
        common_loser_to_winner=sum(y and not x for _, x, y in classified),
    ), [k for k, _, _ in classified]


def historical(out, reference):
    PRIVATE.mkdir(exist_ok=True, mode=0o700, parents=True)
    sets, feed, minutes = inputs()
    signals = sets["unedited"]
    refs = {
        p.name: json.loads(p.read_text())
        for p in (reference / "annaly.json", reference / "annaly-tp1.json")
    }
    reference_hashes = {name: sha(reference / name) for name in refs}
    canonical = {s["id"] for s in signals}
    seed = "ANNALY-PAIR-02 systematic 2026-11-28"
    sample = sorted(
        canonical, key=lambda k: hashlib.sha256(f"{seed}:{k}".encode()).digest()
    )[:3]
    results = []
    audit = {}
    for tariff in TARIFFS:
        cost = r.COST[tariff]
        paths = [r.path(s, feed, cost) for s in signals]
        books = dict(
            distributed=paths, full_tp1_50=[close_first_target(p) for p in paths]
        )
        for monthly in (0, 500):
            accounts = {}
            fills = {}
            ref_a = next(
                x
                for x in refs["annaly.json"]
                if x["cost"] == tariff
                and x["cohort"] == "unedited"
                and x["entry_hours"] == 4
                and x["hold_hours"] == 24
            )["accounts"][f"{monthly}-original"]
            ref_b = next(
                x
                for x in refs["annaly-tp1.json"]
                if x["cost"] == tariff and x["tp1"] == 50 and x["deposit"] == monthly
            )["account"]
            for rule, ref in zip(RULES, (ref_a, ref_b), strict=True):
                account, tickets = r.account(books[rule], feed, cost, monthly, minutes)
                for metric in (
                    "closed",
                    "executed",
                    "drawdown_1m",
                    "commission_usd",
                    "funding_usd",
                    "ending_usd",
                    "net_usd",
                ):
                    if abs(ref[metric] - account[metric]) > 1e-7:
                        raise ArithmeticError(f"Frozen result discrepancy {metric}")
                if (
                    account["open_positions"]
                    or abs(account["net_usd"] - sum(t["pnl"] for t in tickets)) > 1e-7
                ):
                    raise ArithmeticError("Unreconciled account")
                accounts[rule] = account
                fills[rule] = tickets
            gaps, flips = reconcile(fills)
            results.append(
                dict(
                    tariff=tariff, monthly_usd=monthly, accounts=accounts, matched=gaps
                )
            )
            audit[f"{tariff}-{monthly}"] = dict(
                flips=sorted(flips), sample=sample, fills=fills
            )
        save(PRIVATE / f"paths-{tariff}.json", books)
    save(PRIVATE / "historical-matches.json", audit)
    save(
        out,
        dict(
            study="ANNALY-PAIR-02",
            cohort="no edit visible among any duplicates",
            n=len(signals),
            original_first_last=[r.START, r.END],
            reference_sha256=reference_hashes,
            source_hashes={
                n: sha(r.ROOT / n)
                for n in ("posts.jsonl", "signals.json", "duplicate-map.json")
            },
            input_comparison="Same historical feed, model and costs as 62441da. A sign change refers to strictly opposite net money outcomes on a common canonical ticket; size may differ. One node can appear in multiple cost/flow scenarios.",
            results=results,
        ),
    )
    return [
        (
            v["tariff"],
            v["monthly_usd"],
            v["matched"]["common"],
            v["matched"]["common_loser_to_winner"],
            v["matched"]["common_winner_to_loser"],
        )
        for v in results
    ]


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("out", type=Path)
    cli.add_argument("reference", type=Path)
    args = cli.parse_args()
    print(historical(args.out, args.reference))
