import argparse
from collections import Counter, defaultdict
import hashlib, json
from pathlib import Path
import re
from .parser import collect, ms, clean
from .paths import Prices, path, HORIZON
from .account import run
from .history import ROOT
from quant_monitor.history_study import parse_opening
from quant_monitor.sources import ROOMS


def dump(p, o):
    p.write_text(json.dumps(o, ensure_ascii=False, allow_nan=False, indent=2) + "\n")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def unit(p):
    if "entry" not in p or p["status"] not in ("tp1", "tp2", "sl", "manual", "time"):
        return None
    left = 1.0
    v = 0.0
    for e in p["events"]:
        if e["kind"] == "set_stop":
            continue
        qty = left * e["fraction"]
        left -= qty
        v += qty * (e["price"] - p["entry"]) * p["side"]
    return v


def aggregate_paths(paths):
    return dict(
        states=dict(Counter(x["status"] for x in paths)),
        entered=sum("entered" in x for x in paths),
        tp1_observed=sum(x["tp1_touched"] for x in paths),
        resolved=sum(unit(x) is not None for x in paths),
    )


def main(out, archive):
    out.mkdir(exist_ok=True, parents=True)
    prices = Prices()
    pri = ROOT / "ledger"
    pri.mkdir(mode=0o700, exist_ok=True)
    compare_private = []
    per_channel = {}
    reversions = []
    account_reversals = []
    evidence = {}
    for room in ROOMS:
        rows, signals, updates, claims, exclusions = collect(room)
        legacy_paths = sorted(
            (ROOT.parent / "reports").glob("backtest-" + room.lower() + "-*.json")
        )
        old = json.loads(legacy_paths[-1].read_text())
        old_end = ms(old["latest"])
        reference = json.loads((archive / (room + ".json")).read_text())
        ids_legacy = {
            k
            for k, s in signals.items()
            if s["strict"]
            and s["published"] <= old_end
            and s["known"] < ms(old["observed"]) + 1000
        }
        ids_diag = {s["id"] for s in reference["signals"]}
        union_old = {
            r["id"]
            for r in rows
            if r["post"]
            and not r["reply"]
            and not r["forward"]
            and ms(r["date"]) <= old_end
            and parse_opening(r["text"])[1]
        }
        byroot = defaultdict(list)
        for u in updates:
            if u["root"] is not None:
                byroot[u["root"]].append(u)
        parse_diff = Counter()
        ids_detail = []
        for k in sorted(ids_diag | union_old):
            source = next((s for s in reference["signals"] if s["id"] == k), None)
            tag = (
                "both"
                if k in ids_diag and k in union_old
                else (
                    "abbreviated_new_parser"
                    if source and source["extended"]
                    else "later_observation_or_filter"
                )
                if k in ids_diag
                else "strict_only_removed"
            )
            parse_diff[tag] += 1
            ids_detail.append(dict(id=k, classif=tag, reference=source is not None))
        counts = Counter()
        for x in rows:
            if not x["text"]:
                continue
            tx = clean(x["text"])
            for label, pat in {
                "layer_language": r"\bLAYER",
                "trailing_language": r"\bTRAIL",
                "reentry_language": r"\bR[I]?ENTR|RE-?ENTR",
                "prealert_incomplete": r"\b(?:BUY|SELL) NOW\b",
                "pending_mentions": r"\b(?:LIMIT|PENDENT)\w*",
                "report_language": r"\b(?:RECAP|SUMMARY|WINS?\s*[-:])",
            }.items():
                if re.search(pat, tx) and (
                    label != "prealert_incomplete" or x["id"] not in signals
                ):
                    counts[label] += 1
        evidence[room] = dict(
            messages=len(rows),
            first=rows[0]["date"],
            last=rows[-1]["date"],
            snapshot_sha256=sha(ROOT / "storico" / (room + ".jsonl")),
            native_replies=sum(x["reply"] is not None for x in rows),
            pinned=sum(x["pinned"] for x in rows),
            photos=sum(x["media"] == "MessageMediaPhoto" for x in rows),
            last_version_edited=sum(s["edited"] for s in signals.values()),
            signal_candidates=len(signals),
            strict_at_old_extraction_published_count=old["candidates"],
            current_strict_under_old_date=len(ids_legacy),
            old_evidence_sha=sha(legacy_paths[-1]),
            old_extraction_utc=old["observed"],
            old_latest_message=old["latest"],
            second_extraction=reference["cutoff"],
            second_extraction_sha=sha(archive / (room + ".json")),
            second_parser_sha=sha(archive / "lettura.py"),
            old_parser_current_sha=sha(Path("quant_monitor/history_study.py")),
            ids_comparison=dict(parse_diff),
            second_extraction_candidates=len(ids_diag),
            second_parser_counts=reference["counts"],
            exclusions=dict(exclusions),
            operations_by_link=dict(
                Counter(op + "_" + u["link"] for u in updates for op, v in u["ops"])
            ),
            signal_styles=dict(Counter(s["style"] for s in signals.values())),
            symbols=dict(Counter(s["symbol"] for s in signals.values())),
            other_language=dict(counts),
            claimed_TP1_messages=sum(x["tp"] == 1 for x in claims),
            claimed_TP1_distinct_linked_tickets=len(
                {x["root"] for x in claims if x["tp"] == 1 and x["root"] is not None}
            ),
            signed_pip_posts=sum(bool(x["pips"]) for x in claims),
        )
        channel = {}
        private_timeline = []
        for r in rows:
            k = r["id"]
            if k not in signals:
                continue
            s = signals[k]
            private_timeline.append(
                dict(
                    id=k,
                    published=s["published"],
                    final_known=s["known"],
                    earliest_complete_proven=s["known"],
                    unseen_versions_unknown=s["edited"],
                    first_seen_archive=r["observed"],
                    root=s,
                    updates=byroot[k],
                    claims=[x for x in claims if x["root"] == k],
                )
            )
        dump(pri / (room + "-timeline.json"), private_timeline)
        dump(pri / (room + "-selection.json"), ids_detail)
        for feed, scope, entrymode in [
            ("histdata", "legacy", "zone"),
            ("exness", "legacy", "zone"),
            ("exness", "all", "zone"),
            ("exness", "all", "instruction"),
        ]:
            group = feed + "_" + scope + "_" + entrymode
            cases = [
                s for s in signals.values() if scope == "all" or s["id"] in ids_legacy
            ]
            outcomes = {}
            books = {}
            for mode in ("static", "managed", "ladder", "option_full"):
                paths = []
                for s in cases:
                    quotes = prices.interval(
                        feed, s["symbol"], s["known"], s["known"] + HORIZON + 60001
                    )
                    event = path(s, quotes, byroot[s["id"]], mode, entrymode)
                    paths.append(event)
                    if scope == "legacy" and mode == "static":
                        compare_private.append(dict(channel=room, feed=feed, **event))
                outcomes[mode] = paths
                a = run(paths, prices, feed, True)
                books[mode] = a
                channel[group + "_" + mode] = dict(
                    paths=aggregate_paths(paths),
                    account=a["summary"],
                    edited=dict(
                        Counter(
                            ("edited_" if p["edited"] else "unedited_") + p["status"]
                            for p in paths
                        )
                    ),
                )
                if scope == "legacy" and entrymode == "zone":
                    channel[group + "_" + mode]["spread_only_account"] = run(
                        paths, prices, feed, False
                    )["summary"]
                dump(
                    pri / (room + "-" + group + "-" + mode + ".json"),
                    dict(paths=paths, account=a),
                )
            for other in ("managed", "ladder", "option_full"):
                changed = []
                for base, test in zip(outcomes["static"], outcomes[other], strict=True):
                    u, v = unit(base), unit(test)
                    if u is not None and v is not None and u * v < 0:
                        changed.append(base["id"])
                        reversions.append(
                            dict(
                                channel=room,
                                feed=feed,
                                scope=scope,
                                entrymode=entrymode,
                                mode=other,
                                id=base["id"],
                                before=u,
                                after=v,
                            )
                        )
                base, new = books["static"]["closed"], books[other]["closed"]
                both = base.keys() & new.keys()
                actual = [k for k in sorted(both) if base[k]["net"] * new[k]["net"] < 0]
                for k in actual:
                    account_reversals.append(
                        dict(
                            channel=room,
                            feed=feed,
                            scope=scope,
                            entrymode=entrymode,
                            mode=other,
                            id=k,
                            before=base[k]["net"],
                            after=new[k]["net"],
                        )
                    )
                channel[group + "_" + other]["paired"] = dict(
                    path_sign_changes=len(changed),
                    common_closed=len(both),
                    net_sign_changes=len(actual),
                    additional=len(new.keys() - base.keys()),
                    foregone=len(base.keys() - new.keys()),
                    different_size=sum(base[k]["qty"] != new[k]["qty"] for k in both),
                )
        per_channel[room] = channel
        print(
            room,
            evidence[room]["ids_comparison"],
            channel["exness_all_zone_managed"]["account"]["final_equity_usd"],
            flush=True,
        )
    dump(pri / "primary-static.json", compare_private)
    dump(pri / "sign-changes.json", dict(paths=reversions, accounts=account_reversals))
    dump(out / "evidenze.json", evidence)
    dump(out / "confronti.json", per_channel)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archive", type=Path)
    p.add_argument("--out", type=Path, default=Path("risultati/TRADEX-02"))
    a = p.parse_args()
    main(a.out, a.archive)
