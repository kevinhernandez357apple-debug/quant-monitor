"""Aggregate coverage, event reasons and matched-account changes without publishing posts."""

from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import json
import re
import sqlite3
import subprocess

from lean.tradex_audit.parser import collect
from .accounts import FACTOR, ROOMS
from .paths import ORIGINAL, PRIVATE, PUBLIC, save


def compressed(file):
    with gzip.open(file, "rt") as f:
        return json.load(f)


def differences(accounts=None):
    if accounts is None:
        accounts = PRIVATE / "accounts"
    labels = [*ROOMS, "shared1000", "shared5000"]
    output = {}
    for mode in ("static", "managed"):
        for clock in ("e4h4", "e4h24", "e4h_open", "e1h24", "e24h24"):
            for label in labels:
                a, b = [
                    compressed(accounts / f"{c}-{mode}-{label}.json.gz")
                    for c in ("legacy4", clock)
                ]
                old, new = a["closed"], b["closed"]
                common = set(old) & set(new)
                different = {}
                for k in common:
                    delta = new[k]["net"] - old[k]["net"]
                    if abs(delta) > 1e-8:
                        different[k] = delta
                since = {
                    k: sum(x["net"] for x in rows.values() if x["reason"] == "time")
                    for k, rows in (("old", old), ("new", new))
                }
                added = sum(new[k]["net"] for k in new.keys() - old.keys())
                removed = -sum(old[k]["net"] for k in old.keys() - new.keys())
                closed_delta = sum(different.values()) + added + removed
                equity = (
                    b["summary"]["final_equity_usd"] - a["summary"]["final_equity_usd"]
                )
                output[f"{clock}-{mode}-{label}"] = dict(
                    common_closed=len(common),
                    common_different_net=len(different),
                    old_only_closed=len(old.keys() - new.keys()),
                    new_only_closed=len(new.keys() - old.keys()),
                    common_changed_sign=sum(
                        old[k]["net"] * new[k]["net"] < 0 for k in common
                    ),
                    old_time_exits=sum(x["reason"] == "time" for x in old.values()),
                    new_time_exits=sum(x["reason"] == "time" for x in new.values()),
                    net_on_time_exit_tickets=since,
                    net_change_common=sum(different.values()),
                    effect_new_only=added,
                    effect_old_only=removed,
                    other_open_carry_and_mark=equity - closed_delta,
                    change_in_ending_equity=equity,
                )
    return output


def census():
    regular = re.compile(
        r"(?i)\b(?:4|four|quattro|24|ventiquattro|twenty.four)\s*[- ]?\s*(?:h\b|hrs?\b|hours?\b|ore\b)|expir\w*|scad\w*|valid (?:for|until)|good.til|overnight|over night|fine (?:giornata|sessione)|end of (?:day|session)|close (?:in|within|before) \d+"
    )
    broader = re.compile(
        r"(?i)\b(?:minutes?|minuti|hours?|ore|today only|oggi solo|valid\w*|swing|scalp\w*|tonight|weekend|week.end|overnight|end of day|entro|until|before (?:the )?(?:close|end|weekend)|hold overnight|duration|expire\w*|entro stasera|timeout)\b"
    )
    out = {}
    audited = {}
    timeline = compressed(PRIVATE / "chronology.json.gz")
    paths = compressed(PRIVATE / "paths/e4h24-managed.json.gz")
    for index, n in enumerate(ROOMS):
        src = ORIGINAL / "storico" / (n + ".jsonl")
        rows = list(map(json.loads, src.read_text().splitlines()))
        prior = json.loads((ORIGINAL / "ledger" / (n + "-timeline.json")).read_text())
        data = {v["id"]: v for v in prior}
        by_root = {v["signal"]["id"]: v for v in timeline[n]}
        account = compressed(PRIVATE / "accounts" / ("e4h24-managed-" + n + ".json.gz"))
        events = {}
        for e in account["events"]:
            events.setdefault(e["id"] % FACTOR, []).append(e)
        audit = []
        for trade in paths[n]:
            i = trade["id"]
            hist = data[i]
            economic = by_root[i]
            audit.append(
                dict(
                    id=i,
                    room=n,
                    first_published=hist["published"],
                    final_known=hist["final_known"],
                    first_complete_asof=economic["signal"]["known"],
                    original_unknown=hist["unseen_versions_unknown"],
                    original_snapshot_reference=hist["first_seen_archive"],
                    evidence=src.name,
                    updates=economic["updates"],
                    claims=hist["claims"],
                    path=trade,
                    executions=events.get(i, []),
                )
            )
        audited[n] = audit
        _, _, updates, _, _ = collect(n)
        out[n] = dict(
            unattributed_action_posts=sum(
                bool(u["ops"]) and u["root"] is None for u in updates
            ),
            linked_action_after_four_hours=sum(
                bool(u["ops"]) and u["at"] > x["signal"]["known"] + 14400000
                for x in timeline[n]
                for u in x["updates"]
            ),
            actions_executed_after_four_hours=sum(
                "source" in e and e["at"] > x["known"] + 14400000
                for x in paths[n]
                for e in x["events"]
            ),
            messages=len(rows),
            native_posts=sum(x["post"] for x in rows),
            photo_count=sum(x["media"] == "MessageMediaPhoto" for x in rows),
            pinned=sum(x["pinned"] for x in rows),
            narrow_time_mentions=sum(bool(regular.search(x["text"])) for x in rows),
            broad_review_hits=sum(bool(broader.search(x["text"])) for x in rows),
            numeric_roots=len(audit),
            unknown_original=sum(x["original_unknown"] for x in audit),
            all_updates=sum(len(x["updates"]) for x in audit),
            follower_fills=sum(bool(x["executions"]) for x in audit),
            tp1_paths=sum(x["tp1_touched"] for x in paths[n]),
            positive_closed=account["summary"]["profitable"],
            sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
        )
    f = PRIVATE / "timeline-and-model-fills.json.gz"
    save(f, audited)
    return dict(
        channels=out,
        private_audit_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
        term_scope="A narrow and broad IT/EN time/horizon sweep plus prior full media and pin review. References to chart timeframes, quoted prior executions, optional overnight holding or late outcome comments are not timers. No explicit universal four-hour exit in the visible posts.",
        actual_receipt="Historical as-of timestamps use last known version plus modeled 1s. New receiver uses observed local receipt. The linked private timeline includes each root, linked updates, claims, applicable path, funded transactions and hypothetical exits. No follower executions supplied.",
    )


def monitor():
    dbfile = ORIGINAL / "arrivi.sqlite3"
    with sqlite3.connect(dbfile.as_uri() + "?mode=ro", uri=True) as db:
        retained = dict(db.execute("select kind,count(*) from revisions group by kind"))
        cycles = db.execute(
            "select started,ended,status,rooms_json from coverage order by seq"
        ).fetchall()
        live = db.execute(
            "select count(*) from revisions where kind in ('new','edit')"
        ).fetchone()[0]
        spans = db.execute(
            "select count(*) from (select room,msg from revisions group by room,msg having count(distinct hash)>1)"
        ).fetchone()[0]

    def unit(name):
        raw = subprocess.check_output(
            [
                "systemctl",
                "--user",
                "show",
                name,
                "-p",
                "ActiveState",
                "-p",
                "Result",
                "-p",
                "ExecMainStartTimestamp",
                "-p",
                "ExecMainExitTimestamp",
                "-p",
                "NRestarts",
                "-p",
                "NextElapseUSecRealtime",
            ],
            text=True,
        )
        return dict(x.split("=", 1) for x in raw.splitlines())

    good = [x for x in cycles if x[2] == "complete"]
    gaps = [
        (datetime.fromisoformat(b[0]) - datetime.fromisoformat(a[1])).total_seconds()
        for a, b in zip(good, good[1:])
    ]
    official = json.loads((ORIGINAL / "prospective-summary.json").read_text())
    return dict(
        observed_utc=datetime.now(timezone.utc).isoformat(),
        capture_counts=retained,
        live_deliveries=live,
        messages_with_multiple_hashes=spans,
        coverage_instrumented_from=cycles[0][0],
        finished_cycles=dict(Counter(x[2] for x in cycles)),
        latest_completed=good[-1][1] if good else None,
        verified_posts_in_last_pass=json.loads(good[-1][3]) if good else {},
        longest_gap_between_successes_s=max(gaps, default=None),
        gaps_over_10min=sum(x > 600 for x in gaps),
        receiver=unit("quant-monitor.service"),
        replay=unit("quant-monitor-tradex-replay.service"),
        timer=unit("quant-monitor-tradex-replay.timer"),
        follower_replay=official,
        bounds="A successful recovery poll checks at most the latest 100 messages per room. Empty polls cannot establish the absence of intervening edits. Before coverage instrumentation the journal recorded distinct recoveries and pushes only.",
    )


def main():
    save(PUBLIC / "expiry-attribution.json", differences())
    corrected = PRIVATE / "corrected" / "accounts"
    if corrected.is_dir():
        save(PUBLIC / "parser-corretto" / "expiry-attribution.json", differences(corrected))
    save(PUBLIC / "scope.json", census())
    save(PUBLIC / "receiver.json", monitor())


if __name__ == "__main__":
    main()
