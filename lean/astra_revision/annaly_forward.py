"""Replay the two frozen Annaly policies from the same privately observed arrival journal."""

from collections import Counter
from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
import sqlite3
import numpy as np

from lean.annaly import replay as r
from lean.annaly.quotes import DT, Quotes
from lean.annaly.tp1_check import close_first_target
from .annaly_match import PRIVATE, RULES, reconcile
from .design import save, sha
from . import prospective

FROZEN_SHA = "9d449ac39b4a8df57ffc25e959d4e3311e794a09c7dbc4a3894e07ba4519808c"


def reviewed_path(result, rule, feed, cut, cap):
    p = close_first_target(result) if rule == RULES[1] else dict(result)
    if (
        rule == RULES[1]
        and p["exits"]
        and p["exits"][-1]["action"] in ("close", "stop", "expiry")
    ):
        p["state"] = "resolved"
    if "entry" in p:
        end = p["exits"][-1]["t"] if p["state"] == "resolved" else cap
        interval = feed.interval(p["available"], end + 1)
        p["gap"] = r.gaps(interval["ms"], p["available"], end)
    if cut is not None and p["state"] not in (
        "resolved",
        "never_entered",
        "invalid",
        "cancelled",
    ):
        p["state"] = "indeterminate_edit"
        p["unknown_from_ms"] = cut
    if p.get("gap"):
        end = p["exits"][-1]["t"] if p["state"] == "resolved" else cap
        times = np.r_[p["available"], feed.interval(p["available"], end + 1)["ms"], end]
        gaps = np.flatnonzero(np.diff(times) > r.GAP)
        first_uncertain = int(times[gaps[0]]) + 1 if len(gaps) else p["available"]
        p["unknown_from_ms"] = min(
            p.get("unknown_from_ms", first_uncertain), first_uncertain
        )
    return p


def paired(root=r.ROOT, now=None):
    policy = PRIVATE / "protocol.json"
    if sha(policy) != FROZEN_SHA:
        raise RuntimeError("The dated prospective protocol differs from its release.")
    start = json.loads(policy.read_text())["frozen_utc"]
    journal = prospective.read_versions(root)
    tickets, cuts, _, _ = prospective.asof(journal)
    selected = {k: v for k, v in tickets.items() if r.ms(v["available"]) >= r.ms(start)}
    after = [e for e in journal if r.ms(e[0]) >= r.ms(start)]
    now = now or datetime.now(timezone.utc)
    out = dict(
        as_of_utc=now.isoformat(),
        frozen_utc=start,
        freeze_sha256=FROZEN_SHA,
        postfreeze_observed_journal_rows=len(after),
        postfreeze_observed_posts=len({x[2]["id"] for x in after}),
        since_census_tickets=len(tickets),
        strictly_postfreeze_tickets=len(selected),
        measured_delay_seconds={},
        paths={},
        models={},
    )
    poll = root / "new-observations.sqlite3"
    if poll.is_file():
        with closing(sqlite3.connect(poll.as_uri() + "?mode=ro", uri=True)) as db:
            last, n, changes = db.execute(
                "SELECT MAX(utc),COUNT(*),COALESCE(SUM(changed),0) FROM runs WHERE utc>=?",
                (start,),
            ).fetchone()
        out["polling_after_freeze"] = dict(
            completed=n, last_utc=last, changed_message_versions=changes
        )
    for kind in ("push", "poll"):
        observed = [
            (r.ms(at) - r.ms(v["edited"] or v["published"])) / 1000
            for at, src, v in after
            if src == kind
        ]
        out["measured_delay_seconds"][kind] = dict(
            n=len(observed), median=float(np.median(observed)) if observed else None
        )
    empty = {
        k: dict(
            status="awaiting_first_ticket",
            equity_usd_at_start=10000,
            executed=0,
            closed=0,
            net_evidence_usd=None,
        )
        for k in RULES
    }
    if not selected:
        out["models"] = empty
        return out
    cache = root / "prospective-quotes"
    cache.mkdir(exist_ok=True, mode=0o700)
    earliest = min(r.ms(s["available"]) for s in selected.values())
    last = min(
        now.date(),
        datetime.fromtimestamp(
            max(r.ms(s["available"]) for s in selected.values()) / 1000, timezone.utc
        ).date()
        + timedelta(days=7),
    )
    first = datetime.fromtimestamp(earliest / 1000, timezone.utc).date()
    feed = Quotes.__new__(Quotes)
    feed.arrays = {}
    missing = []
    for i in range((last - first).days + 1):
        d = first + timedelta(days=i)
        if d >= now.date():
            break
        f = prospective.collection(d, cache)
        if not f or not f.stat().st_size:
            missing.append(d.isoformat())
        else:
            feed.arrays[d] = np.memmap(f, DT, "r")
    out["daily_feeds"] = len(feed.arrays)
    out["unavailable_dates"] = missing
    if not feed.arrays or max(int(q[-1]["ms"]) for q in feed.arrays.values()) < r.ms(
        start
    ):
        out["models"] = {
            k: dict(status="awaiting_quotes", tickets_pending=len(selected))
            for k in RULES
        }
        return out
    cap = max(int(q[-1]["ms"]) for q in feed.arrays.values())
    cost = dict(r.COST["base"], latency_s=0)
    books = {k: [] for k in RULES}
    pending = 0
    for key, s in sorted(
        selected.items(), key=lambda x: (r.ms(x[1]["available"]), x[0])
    ):
        known = r.ms(s["available"])
        if known > cap:
            pending += 1
            continue
        cut = cuts.get(key)
        last_tick = min(cap, cut - 1) if cut is not None else cap
        if last_tick < known:
            for name in RULES:
                books[name].append(
                    dict(
                        id=key,
                        available=known,
                        state="indeterminate_edit",
                        gap=True,
                        exits=[],
                    )
                )
            continue
        path = r.path(s, feed, cost, market_end=last_tick)
        for name in RULES:
            books[name].append(
                reviewed_path(
                    path, name, feed, cut if cut and cut <= cap else None, last_tick
                )
            )
    out["pending_later_than_quotes"] = pending
    latest_fills = {}
    # If a critical gap/edit could have changed capital or subsequent sizing, show only
    # the portfolio up to the first affected ticket. Keep all ticket path diagnostics.
    first_mark = max(r.ms(start), min(int(q[0]["ms"]) for q in feed.arrays.values()))
    for name, paths in books.items():
        out["paths"][name] = dict(Counter(p["state"] for p in paths))
        end = cap
        critical = [
            p.get("unknown_from_ms", p["available"])
            for p in paths
            if p.get("gap") or p["state"] in ("indeterminate_edit", "unmodelled_update")
        ]
        if critical:
            end = min(cap, min(critical) - 1)
        if end < first_mark:
            out["models"][name] = dict(
                status="incomplete_initial_coverage", net_evidence_usd=None
            )
            continue
        eligible = [
            {**p, "exits": [e for e in p["exits"] if e["t"] <= end]}
            for p in paths
            if p.get("entry", end + 1) <= end
        ]
        mins = r.timelines(feed, first_mark, end)
        account, fills = r.account(
            eligible, feed, cost, 0, mins, start=first_mark, end=end
        )
        latest_fills[name] = fills
        out["models"][name] = dict(
            status="censored_prefix" if critical else "through_latest_quote",
            valued_to_ms=end,
            unknown_from_ms=min(critical) if critical else None,
            account=account,
        )
    if all(k in latest_fills for k in RULES):
        out["matched_realized_prefixes"] = (
            reconcile(latest_fills)[0]
            if out["models"][RULES[0]]["valued_to_ms"]
            == out["models"][RULES[1]]["valued_to_ms"]
            else None
        )
    save(
        PRIVATE / "prospective-paths-and-fills.json",
        dict(paths=books, realized=latest_fills),
    )
    return out


if __name__ == "__main__":
    save(PRIVATE / "prospective-status.json", paired())
