"""Aggregate provenance, eligibility, prospective receipts and open positions."""

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
from statistics import median

from lean.tradex03.evidence import monitor
from lean.tradex03.independent_quotes import QuoteBook
from lean.tradex03.independent_run import reader, dump
from lean.tradex03.parser_correction import correct
from lean.tradex03.paths import cohort
from lean.tradex_audit.independent import digest
from lean.tradex_audit.parser import clean, known, ms
from .account_currency import NativeAccount
from .replay import ORIGINAL, PARENT, PRIVATE, PUB, ROOMS


def stamp(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat()


def context(room, rows, sc):
    byid = {r["id"]: r for r in rows}
    roots, updates = cohort(room, transform=correct)
    ordered = sorted(roots.values(), key=lambda s: s["id"])
    counters = Counter()
    wait = []
    private = []
    for row in rows:
        if not row["post"] or row["forward"] or row["cross_reply"] or row["reply"]:
            continue
        t = " ".join(clean(row["text"]).split())
        if row["id"] in roots or not t:
            continue
        m = re.search(r"\b(BUY|SELL)\s+NOW\b", t)
        if m and not re.search(r"\b(?:SL|STOP ?LOSS)\b", t):
            if row["edit"]:
                counters["bare_now_only_edited_version"] += 1
                continue
            sym = next(
                (
                    s
                    for s in ("XAUUSD", "BTCUSD", "EURUSD", "USDCAD", "GBPUSD")
                    if s in re.sub(r"[/ ]", "", t)
                ),
                None,
            )
            if not sym and re.search(r"\bGOLD\b", t):
                sym = "XAUUSD"
            counters["bare_now_unedited"] += 1
            if sym is None:
                counters["without_symbol"] += 1
                continue
            next_plan = next((s for s in ordered if s["id"] > row["id"]), None)
            direction = 1 if m[1] == "BUY" else -1
            if (
                next_plan is None
                or next_plan["symbol"] != sym
                or next_plan["side"] != direction
            ):
                continue
            dt = next_plan["known"] - known(row)
            if 0 <= dt <= 4 * 3600000:
                counters["followed_by_compatible_next_plan_4h"] += 1
                wait.append(dt / 1000)
                private.append((row["id"], next_plan["id"], dt))
        if re.match(r"^(RIENTR\w*|RE[ -]?ENT(?:RY|ER)\b)", t):
            counters["opening_words_reentry"] += 1
            nextroot = next((s for s in ordered if s["id"] > row["id"]), None)
            if (
                nextroot
                and 0 <= ms(byid[nextroot["id"]]["date"]) - ms(row["date"]) <= 60000
            ):
                counters["reentry_followed_by_full_plan_within_60s_publication"] += 1
                private.append((row["id"], nextroot["id"], "reentry"))
    uncertain = {k for k, s in roots.items() if s["edited"]}
    unlinked = set()
    for k, us in updates.items():
        for u in us:
            if u.get("link") == "context" and u["ops"]:
                unlinked.add(u["id"])
    return dict(
        roots=len(roots),
        earliest_available=stamp(min(s["known"] for s in roots.values())),
        last_available=stamp(max(s["known"] for s in roots.values())),
        edited_earliest_version=len(uncertain),
        partial_and_reentry_census=counters,
        warning_to_levels_s=dict(
            n=len(wait),
            minimum=min(wait) if wait else None,
            median=median(wait) if wait else None,
            maximum=max(wait) if wait else None,
        ),
        inferred_action_posts_in_parent=len(unlinked),
        path_coverage=dict(Counter(p["status"] for p in sc)),
    ), private


def prospective():
    trade = monitor()
    root = ORIGINAL.parent / "annaly"
    pair = json.loads((root / "ANNALY-PAIR-02/prospective-status.json").read_text())
    dfile = root / "TELEGRAM-ANNALY-01/new-observations.sqlite3"
    with sqlite3.connect(dfile.as_uri() + "?mode=ro", uri=True) as db:
        polls = db.execute(
            "select utc,inspected,changed from runs where utc>=? order by utc",
            (pair["frozen_utc"],),
        ).fetchall()
        diffs = [
            (
                datetime.fromisoformat(y[0]) - datetime.fromisoformat(x[0])
            ).total_seconds()
            for x, y in zip(polls, polls[1:])
        ]
        actual = db.execute(
            "select count(*), count(distinct post_id) from versions where observed>=?",
            (pair["frozen_utc"],),
        ).fetchone()
    annaly = dict(
        models=pair["models"],
        freeze_sha256=pair["freeze_sha256"],
        as_of_last_replay=pair["as_of_utc"],
        freeze_utc=pair["frozen_utc"],
        last_completed_poll=polls[-1] if polls else None,
        post_freeze_polls=len(polls),
        max_poll_interval_s=max(diffs, default=None),
        intervals_over_600s=sum(x > 600 for x in diffs),
        post_freeze_versions_in_journal=actual[0],
        distinct_posts_postfreeze=actual[1],
        quote_delay_evidence=pair["measured_delay_seconds"],
    )
    return dict(
        observed_utc=datetime.now(timezone.utc).isoformat(), tradex=trade, annaly=annaly
    )


def main():
    qs = QuoteBook()
    frozen = reader(PARENT / "paths/e4h24-managed.json.gz")
    pool = {(r, p["id"]): p for r, ss in frozen.items() for p in ss}
    result = {}
    aggregate = {}
    details = {}
    s1 = reader(PRIVATE / "S1-sources.json.gz")
    for room in ROOMS:
        rows = [
            json.loads(l) for l in (ORIGINAL / "storico" / (room + ".jsonl")).open()
        ]
        aggregate[room], details[room] = context(room, rows, frozen[room])
    skeys = {(r, u) for r, ss in s1.items() for u in ss["changes"]}
    primary = json.loads((PUB / "scenari.json").read_text())
    for n in (*ROOMS, "shared1000", "shared5000"):
        p = (
            pool
            if n.startswith("shared")
            else {k: v for k, v in pool.items() if k[0] == n}
        )
        a = NativeAccount(
            5000 if n == "shared5000" else 1000, qs, False, fine=False
        ).simulate(p)
        if abs(a.nav[-1][2] - primary["parent"][n]["nav"]) > 1e-7:
            raise ValueError("Cannot reproduce account eligibility")
        direct = [
            (room + "-" + str(i))
            for room, i in skeys
            if n.startswith("shared") or room == n
        ]
        pbase = reader(PARENT / "independent/e4h24-managed.json.gz")[n]
        pnext = reader(PRIVATE / "S1-independent.json.gz")[n]
        combined = set(pbase["closed"]) | set(pnext["closed"])
        delta = {
            k: pnext["closed"].get(k, 0) - pbase["closed"].get(k, 0) for k in combined
        }
        open_holdings = []
        for k, h in a.positions.items():
            end = a.nav[-1][0]
            mark = qs.mark(h.symbol, h.direction, end)
            open_holdings.append(
                dict(
                    room=k[0],
                    symbol=h.symbol,
                    at=stamp(end),
                    side="buy" if h.direction == 1 else "sell",
                    open_quantity=h.qty,
                    unrealized_usd=h.marked(mark) if mark is not None else None,
                    mark_valid=mark is not None,
                    source="last observed executable side",
                )
            )
        result[n] = dict(
            excluded_risk_margin_minimum_combined=sum(a.rejected.values()),
            reasons_by_joint_constraint=a.rejected,
            funded_partial_requests=a.partial_requests,
            accounted_open_holdings=open_holdings,
            S1_delta_own_closed=sum(delta.get(k, 0) for k in direct),
            S1_delta_other_closed=sum(
                value for k, value in delta.items() if k not in direct
            ),
            S1_changed_nets=sum(abs(v) > 1e-7 for v in delta.values()),
        )
    path_hash = dump(PRIVATE / "warning-reentry-links.json.gz", details)
    dump(
        PUB / "assunzioni.json",
        dict(channels=aggregate, accounts=result, private_census_sha256=path_hash),
    )
    dump(PUB / "raccolta.json", prospective())
    guide = Path.home() / "Scrivania/guida-bullwaves.pdf"
    dump(
        PUB / "contratto.json",
        dict(
            checked_utc=datetime.now(timezone.utc).isoformat(),
            supplied_onboarding=dict(
                sha256=digest(guide),
                pdf_page=2,
                suggested=dict(
                    account_type="STP", leverage="1:500", base_currency="EUR"
                ),
            ),
            public_terms=[
                dict(
                    url="https://bullwaves.com/",
                    claims=[
                        "STP advertised minimum 0.01 lot, max leverage 1:500, stop-out at 50%; ECN stop-out differs"
                    ],
                ),
                dict(
                    url="https://bullwaves.com/helpcenter/what-is-a-standard-stp-account",
                    claims=["STP publishes zero separate commission"],
                ),
                dict(
                    url="https://bullwaves.com/markets/metals",
                    claims=["Gold as OTC CFD on MT5; advertised leverage up to 1:500"],
                ),
            ],
            absent=[
                "actual subscriber and follower MT5 account denomination, assigned leverage, broker fills",
                "symbol-side historical swap, conversion fee/spread and breakpoint margin schedules",
                "per-account units per lot and minimum step by MT5 symbol, hedged margin and stop-out fills",
            ],
            statement=dict(
                status="no_authorized_statement_in_material_supplied",
                matched_fills=None,
                needed="agreed full period, starting and ending balance and open holdings, external flows, timestamped fills with symbol, volumes, prices, fees, swaps and which signals were followed",
            ),
            onboarding_is_not_execution_evidence=True,
        ),
    )


if __name__ == "__main__":
    main()
