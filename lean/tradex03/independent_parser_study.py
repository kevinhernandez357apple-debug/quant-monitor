"""Versioned all-clock rerun for the two source-supported parser corrections."""

import json
import shutil
from lean.tradex_audit.independent import digest
from . import accounts
from . import paths
from .independent_account import Account, summary
from .independent_compare import reconciliation
from .independent_quotes import WORK, QuoteBook
from .independent_run import audit, dump, reader
from .parser_correction import correct, censor_report, interpret_ambiguous_range

CORRECTED = WORK.parent / "corrected"
PUB = paths.PUBLIC
ADDED = "parser-corretto"


def uncapitalized(study, public, transform, all_cases):
    design = json.loads((PUB / "protocollo.json").read_text())
    market = accounts.Market()
    before = {n: paths.cohort(n) for n in accounts.ROOMS}
    after = {n: paths.cohort(n, transform=transform) for n in accounts.ROOMS}
    changes = {}
    for room in accounts.ROOMS:
        a, ua = before[room]
        b, ub = after[room]
        both = a.keys() & b.keys()
        changes[room] = dict(
            before=len(a),
            after=len(b),
            added=sorted(b.keys() - a.keys()),
            dropped=sorted(a.keys() - b.keys()),
            modified=sorted(
                k
                for k in both
                if any(
                    a[k][c] != b[k][c]
                    for c in ("lo", "hi", "sl", "side", "known", "symbol", "targets")
                )
            ),
            updated_links=sorted(k for k in both if ua[k] != ub[k]),
        )
    dump(study / "changes.json", changes)
    rules = design["clocks"] if all_cases else {"e4h24": design["clocks"]["e4h24"]}
    for clock, rule in rules.items():
        modes = list(design["modes"]) if all_cases else ["managed"]
        if all_cases and clock == "e4h24":
            modes.append("no_widen")
        for mode in modes:
            results = {}
            for room, (tickets, updates) in after.items():
                results[room] = [
                    paths.compute(
                        t,
                        updates[i],
                        market,
                        "managed" if mode == "no_widen" else mode,
                        rule,
                        market.latest[t["symbol"]],
                        allow_widen=mode != "no_widen",
                    )
                    for i, t in tickets.items()
                ]
            paths.save(study / "paths" / (clock + "-" + mode + ".json.gz"), results)
    return changes


def run_corrected():
    public = PUB / ADDED
    for d in (
        public,
        CORRECTED / "paths",
        CORRECTED / "accounts",
        CORRECTED / "independent",
    ):
        d.mkdir(exist_ok=True, parents=True)
    changes = uncapitalized(CORRECTED, public, correct, True)
    # No funded primary output enters this stage.
    iwork = CORRECTED / "independent"
    shutil.copyfile(WORK / "source-index.json", iwork / "source-index.json")
    audit(iwork, CORRECTED / "paths", quote_dir=WORK)
    audit(iwork, CORRECTED / "paths", True, quote_dir=WORK)
    m = accounts.Market()
    for fname in sorted((CORRECTED / "paths").glob("*.json.gz")):
        tag = fname.name.split(".")[0]
        data = reader(fname)
        paths.save(
            public / (tag + ".json"), accounts.books(m, data, tag, folder=CORRECTED)
        )
    data = reader(CORRECTED / "paths/e4h24-managed.json.gz")
    for tag, margin, carry in (
        (
            "e4h24-cap500",
            {s: 0.002 for s in ("XAUUSD", "EURUSD", "GBPUSD", "USDCAD")},
            0.08,
        ),
        ("e4h24-swap_zero", {}, 0.0),
    ):
        paths.save(
            public / (tag + ".json"),
            accounts.books(
                m, data, tag, margin_rates=margin, carry_rate=carry, folder=CORRECTED
            ),
        )
    recap = reconciliation(iwork, public, public / "indipendente-confronto.json")
    diffs = {}
    for tag in recap["profiles"]:
        first = json.loads((PUB / (tag + ".json")).read_text())
        second = json.loads((public / (tag + ".json")).read_text())
        diffs[tag] = {}
        for n in first:
            a = first[n]["summary"]
            b = second[n]["summary"]
            before = reader(WORK.parent / "accounts" / (tag + "-" + n + ".json.gz"))[
                "closed"
            ]
            after = reader(CORRECTED / "accounts" / (tag + "-" + n + ".json.gz"))[
                "closed"
            ]
            direct = set()
            for index, room in enumerate(accounts.ROOMS):
                c = changes[room]
                for i in c["added"] + c["dropped"] + c["modified"] + c["updated_links"]:
                    direct.add(str(index * 10**9 + i))
            changed = set(before) | set(after)

            def net(obj, key):
                return obj[key]["net"] if key in obj else 0.0

            effect = sum(net(after, i) - net(before, i) for i in changed & direct)
            diffs[tag][n] = dict(
                before=a["final_equity_usd"],
                after=b["final_equity_usd"],
                delta=b["final_equity_usd"] - a["final_equity_usd"],
                direct_closed_net=effect,
                other_closed_net=sum(
                    net(after, i) - net(before, i) for i in changed - direct
                ),
                open_value_change=b["unrealized_usd"] - a["unrealized_usd"],
                before_closed=a["closed"],
                after_closed=b["closed"],
                changed_common_net=sum(
                    abs(net(after, i) - net(before, i)) > 1e-7
                    for i in set(before) & set(after)
                ),
            )
    ambiguous = {}
    for label, fn in (
        ("censor_result_first", censor_report),
        ("dot_between_decimal_prices", interpret_ambiguous_range),
    ):
        folder = CORRECTED / label
        (folder / "paths").mkdir(parents=True, exist_ok=True)
        changes_alt = uncapitalized(folder, None, fn, False)
        r = reader(folder / "paths/e4h24-managed.json.gz")
        # Single-factor scenarios beyond the confirmed repair. Classify as interpretation.
        qs = QuoteBook(WORK)
        allpaths = {(room, p["id"]): p for room, paths_ in r.items() for p in paths_}
        study = {}
        for n, amt in [
            *((room, 1000) for room in r),
            ("shared1000", 1000),
            ("shared5000", 5000),
        ]:
            pool = (
                allpaths
                if n.startswith("shared")
                else {k: p for k, p in allpaths.items() if k[0] == n}
            )
            study[n] = summary(Account(amt, qs, True).simulate(pool))
        ambiguous[label] = dict(
            counts_by_room={k: y["after"] for k, y in changes_alt.items()},
            results=study,
        )
    dump(
        public / "effetti.json",
        dict(
            changes={
                n: {k: (len(v) if isinstance(v, list) else v) for k, v in c.items()}
                for n, c in changes.items()
            },
            changes_private_sha256=digest(CORRECTED / "changes.json"),
            effects=diffs,
            interpretations=ambiguous,
        ),
    )


if __name__ == "__main__":
    run_corrected()
