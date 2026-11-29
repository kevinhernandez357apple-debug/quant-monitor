"""Narrow parsing sensitivities for original level disclosures and immediate corrections."""

from collections import Counter
import json
import os
import re
from lean.tradex_audit.parser import fields, clean, known
from lean.tradex_audit.independent import digest
from lean.tradex03.independent_quotes import QuoteBook
from lean.tradex03.independent_account import Account
from lean.tradex03.independent_run import reader, dump, serialize
from lean.tradex03.independent_compare import check_book
from lean.tradex03.parser_correction import correct
from lean.tradex03.paths import cohort, compute
from lean.tradex03.accounts import Market, ROOMS, books
from .replay import ORIGINAL, PRIVATE, PARENT, PUB, CLOCK, summaries

RANGE = re.compile(r"(?<![\d.,])(\d{4})\s*[-–]\s*(\d{3})(?![\d.,])")
LABEL = re.compile(r"(STOP\s*LOSS\s*\(SL\)\s*:\s*[•*-]?\s*)(\d+(?:[.,]\d+)?)", re.I)


def expand(text):
    text = correct(text)
    lines = text.splitlines(keepends=True)
    if not lines:
        return text
    s = clean(lines[0])
    if (
        not ("GOLD" in s or re.search(r"XAU\s*/?\s*USD", s))
        or not re.search(r"\b(?:BUY|SELL)\b", s)
        or not re.search(r"\bNOW\b", s)
    ):
        return text

    def sub(m):
        a = int(m[1])
        v = [a // 1000 * 1000 + i + int(m[2]) for i in (-1000, 0, 1000)]
        valid = [b for b in v if abs(a - b) <= 15]
        return f"{a} - {valid[0]}" if len(valid) == 1 else m[0]

    lines[0] = RANGE.sub(sub, lines[0])
    return "".join(lines)


def adjacent(rows, baseline):
    replacement = {}
    observed = {}
    for a, b in zip(rows, rows[1:]):
        if any(
            not r["post"] or r["reply"] or r["forward"] or r["edit"] or r["cross_reply"]
            for r in (a, b)
        ):
            continue
        if a["id"] in baseline or not 0 <= known(b) - known(a) <= 120000:
            continue
        fix = re.fullmatch(r"SL CORRETTO (\d+(?:[.,]\d+)?)", clean(b["text"]).strip())
        matches = list(LABEL.finditer(a["text"]))
        if not fix or len(matches) != 1:
            continue
        value = matches[0]
        text = a["text"][: value.start(2)] + fix[1] + a["text"][value.end(2) :]
        candidate = fields(dict(a, text=correct(text)))
        if not candidate or candidate["symbol"] != "XAUUSD":
            continue
        old = float(value[2].replace(",", "."))
        invalid = (
            old >= candidate["lo"] if candidate["side"] == 1 else old <= candidate["hi"]
        )
        if invalid:
            replacement[a["id"]] = text
            observed[a["id"]] = known(b)
    return replacement, observed


def different_cohort(room, rows, replacements):
    source = iter(rows)

    def lookup(text):
        r = next(source)
        if r["text"] != text:
            raise ValueError("Archive order changed while applying ID-specific study")
        return correct(replacements.get(r["id"], text))

    v = cohort(room, transform=lookup)
    if next(source, None) is not None:
        raise ValueError("Unconsumed input in versioned comparison")
    return v


def main():
    os.umask(0o077)
    quotes = QuoteBook()
    market = Market()
    before = reader(PARENT / "paths/e4h24-managed.json.gz")
    result = dict(prereg_sha256=digest(PUB / "sintassi-protocollo.json"), cases={})
    for case in ("S3", "D3", "S4"):
        configured = {}
        changes = {}
        trace = {}
        for room in ROOMS:
            rows = sorted(
                [
                    json.loads(l)
                    for l in (ORIGINAL / "storico" / (room + ".jsonl")).open()
                ],
                key=lambda r: r["id"],
            )
            base, old = cohort(room, transform=correct)
            lookup = {s["id"]: s for s in before[room]}
            repaired, observed = (
                adjacent(rows, base)
                if case == "S4"
                else (
                    {
                        r["id"]: expand(r["text"])
                        for r in rows
                        if expand(r["text"]) != correct(r["text"])
                    },
                    {},
                )
            )
            roots, updates = different_cohort(room, rows, repaired)
            new = sorted(roots.keys() - base.keys())
            ignored = []
            if case == "D3":
                seen = {}
                for k in new:
                    s = roots[k]
                    sig = tuple(
                        s[key] for key in ("symbol", "side", "lo", "hi", "sl")
                    ) + tuple(s["targets"])
                    previous = seen.get(sig)
                    if (
                        previous is not None
                        and 0 <= s["published"] - previous <= 86400000
                    ):
                        ignored.append(k)
                        repaired[k] = ""
                    else:
                        seen[sig] = s["published"]
                roots, updates = different_cohort(room, rows, repaired)
            if case == "S4" and observed:
                if len(observed) != 1:
                    raise ValueError(
                        "Multiple repairs in a room require context attribution by episode."
                    )
                k, gate = next(iter(observed.items()))
                roots[k]["known"] = gate
                for i in roots:
                    updates[i] = [u for u in old.get(i, []) if u["at"] < gate] + [
                        u for u in updates.get(i, []) if u["at"] >= gate
                    ]
            after = {}
            for k, s in roots.items():
                if k in base and s == base[k] and updates[k] == old[k]:
                    after[k] = lookup[k]
                else:
                    after[k] = compute(
                        s,
                        updates[k],
                        market,
                        "managed",
                        CLOCK,
                        market.latest[s["symbol"]],
                    )
            configured[room] = list(after.values())
            common = after.keys() & lookup.keys()
            differing = [i for i in common if after[i] != lookup[i]]
            added = set(after) - set(lookup)
            changes[room] = dict(
                previous=len(lookup),
                after=len(after),
                new_complete=len(added),
                censored_repeats=len(ignored),
                changed_prior_paths=len(differing),
                new_path_states=dict(Counter(after[i]["status"] for i in added)),
            )
            trace[room] = dict(
                added=sorted(added),
                common_changed=differing,
                censored=ignored,
                known_after_correction=observed,
            )
        paths_sha = dump(PRIVATE / (case + "-paths.json.gz"), configured)
        source_sha = dump(PRIVATE / (case + "-sources.json.gz"), trace)
        pool = {(r, p["id"]): p for r, v in configured.items() for p in v}
        independent = {}
        for n in (*ROOMS, "shared1000", "shared5000"):
            p = (
                pool
                if n.startswith("shared")
                else {k: x for k, x in pool.items() if k[0] == n}
            )
            independent[n] = serialize(
                Account(5000 if n == "shared5000" else 1000, quotes, True).simulate(p)
            )
        independent_sha = dump(PRIVATE / (case + "-independent.json.gz"), independent)
        primary = books(market, configured, case, folder=PRIVATE)
        ac = {}
        for n, x in primary.items():
            comparison = check_book(
                reader(PRIVATE / "accounts" / (case + "-" + n + ".json.gz")),
                independent[n],
                x["tick_risk"],
            )
            if (
                not comparison["account_match"]
                or abs(
                    comparison["primary_tick_dd"]
                    - comparison["independent_fresh_tick_dd"]
                )
                > 1e-7
            ):
                raise ValueError("Accounting mismatch " + n)
            ac[n] = dict(**summaries(x), match=comparison)
        result["cases"][case] = dict(
            sources_sha256=source_sha,
            paths_sha256=paths_sha,
            independent_sha256=independent_sha,
            accounts=ac,
            changes=changes,
        )
        print(case, changes["SNIPER"], round(ac["shared5000"]["nav"], 2), flush=True)
    f = PUB / "sintassi.json"
    dump(f, result)
    f.chmod(0o644)


if __name__ == "__main__":
    main()
