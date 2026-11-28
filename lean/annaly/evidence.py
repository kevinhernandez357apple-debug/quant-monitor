"""Audit a registro chiuso. Solo le statistiche aggregate possono uscire dal deposito privato."""

import argparse
import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from .ledger import PRICES, ROOT, STOP, base, norm, private, zone


def classify_other(text, ticket_parent):
    t = norm(text)
    s = t.lower()
    if "alternative scenario" in s:
        return "piano_condizionato_fuori_formato"
    if "vip" in s or "minigame" in s or "mini game" in s:
        return "reclutamento_o_gioco"
    if re.search(r"\bupdate\b", s):
        return (
            "modifica_collegata"
            if ticket_parent
            else "variazione_con_originale_incerto"
        )
    if re.search(
        r"(\+\s*\d|\d+\s*pips?|\bhit\b|\brunning\b|recap|signal 1|set be|\bclose)", s
    ):
        return "affermazione_o_gestione"
    if re.search(r"\b\d{3}x|\d{4}\s*-\s*\d{3}(?!\d)", s):
        return "livello_ambiguo_o_incompleto"
    if ticket_parent:
        return "attivazione_o_istruzione_collegata"
    if "alternative scenario" in s:
        return "piano_condizionato_fuori_formato"
    line = next((ln for ln in t.splitlines() if zone(ln)), None)
    if line and re.search(r"stop\s*loss|stooloss|\bsl\b", s):
        return "richiamo_con_zona_e_stop_senza_tp"
    return "richiamo_senza_tutti_i_livelli"


def daily(row):
    t = norm(row["text"])
    head = re.search(r"gold profit recap\s*[-(]?\s*(\d{1,2}/\d{1,2}/\d{4})", t, re.I)
    if not head:
        return None
    reported = re.search(
        r"\btotal(?:\s+profit)?\s*:\s*([+-]?\s*[\d,.]+)\s*pips", t, re.I
    )
    claimed = re.search(
        r"(\d+)\s*signals?\s*[:|]\s*(\d+)\s*win\s*\|\s*(\d+)\s*los", t, re.I
    )
    pct = re.search(r"winrate\s*:\s*~?\s*(\d+(?:\.\d+)?)\s*%", t, re.I)
    entries = []
    for line in t.splitlines():
        m = re.search(
            r"\b(buy|sell)\s+gold\s+([^:]+):\s*([+-]\s*\d[\d,]*(?:\.\d+)?)\s*pips?",
            line,
            re.I,
        )
        if m:
            entries.append(
                dict(
                    side=m[1].lower(),
                    levels=PRICES.findall(m[2]),
                    pips=float(m[3].replace(",", "").replace(" ", "")),
                )
            )
    keys = {
        "scope_vip": bool(re.search(r"\bVIP\b", t, re.I)),
        "nominal_day": datetime.strptime(head[1], "%d/%m/%Y").date().isoformat(),
        "reported_pips": float(reported[1].replace(",", "").replace(" ", ""))
        if reported
        else None,
        "advertised_rate": float(pct[1]) if pct else None,
        "rate_decimals": len(pct[1].partition(".")[2]) if pct else None,
        "counts": list(map(int, claimed.groups())) if claimed else None,
        "line_items": entries,
        "includes_ongoing": "ongoing" in t.lower(),
    }
    return base(row) | keys


def freq(rows):
    return dict(Counter(rows))


def visual_evidence(path, posts):
    receipt = path / "review/attestation.json"
    if not receipt.exists():
        return {"status": "attestazione visiva privata assente; rifare il controllo"}
    human = json.loads(receipt.read_text())
    boards = json.loads((path / "review/all/sheets.json").read_text())
    inspected = [row for row in boards if row["sheet"] in human["contact_sheets"]]
    photos = {
        int(key)
        for row in inspected
        if row["sheet"].startswith("foto")
        for key in row["items"]
    }
    blanks = [
        r for r in posts.values() if r["media"] == "MessageMediaPhoto" and not r["text"]
    ]
    if len(human["blank_sheets"]) == 10:
        photos.update(r["id"] for r in blanks)
    frames = [
        key
        for row in inspected
        if row["sheet"].startswith("video")
        for key in row["items"]
    ]
    clip_count = len({f.split("/")[0] for f in frames})
    stickers = len(human["rendered_stickers"])
    downloads = sum(
        r["media"] in ("MessageMediaDocument", "MessageMediaPhoto")
        for r in posts.values()
    )
    weekly = human["weekly_recap"]
    return {
        "status": "attestazione privata presente",
        "photos_visually_screened_as_thumbnails": len(photos),
        "videos_visually_sampled": clip_count,
        "sampled_video_frames": len(frames),
        "stickers_visually_sampled": stickers,
        "downloaded_files_outside_visual_triage": downloads
        - len(photos)
        - clip_count
        - stickers,
        "video_audio_transcribed": 0,
        "videos_reviewed_frame_by_frame": 0,
        "keyword_candidates": len(human["visual_candidate_ids"]),
        "candidate_classes": freq(human["visual_candidate_ids"].values()),
        "ticket_graphics_verified_numerically": len(
            human["graphics_prices_verified_against_standard_ticket"]
        ),
        "image_only_macro_posts": len(human["visual_macro_posts"]),
        "image_only_macro_scenarios": sum(
            len(r["branches"])
            for r in json.loads((path / "visual-plans.json").read_text())
        ),
        "interpretative_conditions": len(
            json.loads((path / "visual-conditions.json").read_text())
        ),
        "aggregate_weekly_recap_visually_summed": {
            "rows": len(weekly["line_pips"]),
            "summed_pips": sum(weekly["line_pips"]),
            "reported_pips": weekly["reported_pips"],
        },
        "original_private_broker_executions_verified": 0,
    }


def build(path=ROOT):
    posts = {r["id"]: r for r in map(json.loads, (path / "posts.jsonl").open())}
    tickets = {r["id"]: r for r in json.loads((path / "signals.json").read_text())}
    # Require identical text and original media bytes, posted within two seconds.
    # Different chart images or a late second entry cannot be silently merged.
    last_by_key = {}
    duplicates = {}
    for row in tickets.values():
        post = posts[row["id"]]
        photo = path / "media" / f"{row['id']}.jpg"
        if not photo.is_file():
            continue
        key = (post["text"], hashlib.sha256(photo.read_bytes()).digest())
        dt = datetime.fromisoformat(post["published"])
        prior = last_by_key.get(key)
        if prior and 0 <= (dt - prior[1]).total_seconds() <= 2:
            duplicates[row["id"]] = prior[0]
        else:
            last_by_key[key] = (row["id"], dt)
    private(path / "duplicate-map.json", duplicates)
    events = json.loads((path / "events.json").read_text())
    plans = json.loads((path / "plans.json").read_text())
    indexes = json.loads((path / "post-types.json").read_text())
    registered = json.loads((path / "census-prereg.json").read_text())
    coverage = json.loads((path / "coverage.json").read_text())
    extra = []
    summaries = []
    for ix in indexes:
        r = posts[ix["id"]]
        t = norm(r["text"])
        d = daily(r)
        if d:
            summaries.append(d)
        if ix["category"] == "other_directional_text" or (
            ix["category"] in ("other_text", "reply")
            and (
                re.search(
                    r"(?:buy|sell)(?: gold)? now|(?:buy|sell) (?:gold|xauusd)",
                    t[:70],
                    re.I,
                )
                or "alternative scenario" in t.lower()
            )
        ):
            parent = r["reply"]
            seen = set()
            while (
                parent
                and parent not in seen
                and parent in posts
                and parent not in tickets
            ):
                seen.add(parent)
                parent = posts[parent]["reply"]
            ticket_parent = parent if parent in tickets else None
            line = next((ln for ln in t.splitlines() if zone(ln)), None)
            z = zone(line) if line else None
            st = STOP.search(t) or re.search(r"stooloss\s+(\d{4}(?:\.\d+)?)", t, re.I)
            cat = classify_other(t, ticket_parent)
            if cat == "richiamo_con_zona_e_stop_senza_tp":
                # Identical explicit re-announcement can be reported under an unrelated ticket as well as a daily plan.
                if any(
                    posts[e["id"]]["text"] == r["text"]
                    and e["published"][:10] == r["published"][:10]
                    for e in extra
                ):
                    cat = "richiamo_duplicato_entro_il_giorno"
            extra.append(
                base(r)
                | dict(
                    classification=cat,
                    ticket_ancestor=ticket_parent,
                    side=z[0] if z else None,
                    zone=list(z[1:]) if z else None,
                    stop=float(st[1]) if st else None,
                    target=None,
                )
            )
    private(path / "supplemental.json", extra)
    benchmark = defaultdict(list)
    for d in summaries:
        numbers = [e["pips"] for e in d["line_items"]]
        for row in d["line_items"]:
            vals = sorted(map(float, row["levels"]))
            row["compatible_public_ids"] = [
                t["id"]
                for t in tickets.values()
                if vals
                and t["id"] not in duplicates
                and t["side"] == row["side"]
                and t["published"][:10] == d["nominal_day"]
                and t["available"] <= d["published"]
                and t["low"] == vals[0]
                and t["high"] == vals[-1]
            ]
        c = d["counts"]
        checks = {}
        if c and c[0]:
            checks["count_equation"] = c[0] == sum(c[1:])
            if d["advertised_rate"] is not None:
                # tolerance of half of one tenth pct, plus floating point epsilon
                checks["percentage"] = (
                    abs(100 * c[1] / c[0] - d["advertised_rate"])
                    <= 0.5 * 10 ** (-d["rate_decimals"]) + 1e-8
                )
                checks["rate_within_one_percentage_point"] = (
                    abs(100 * c[1] / c[0] - d["advertised_rate"]) <= 1.00001
                )
        if numbers and c and len(numbers) == c[0]:
            checks["sum_pips"] = abs(sum(numbers) - d["reported_pips"]) < 0.0001
            checks["winning_lines"] = (
                sum(v > 0 for v in numbers) == c[1]
                and sum(v < 0 for v in numbers) == c[2]
            )
        d["checks"] = checks
        d["line_sum"] = sum(numbers) if numbers else None
        d["public_tickets_by_utc_date"] = sum(
            s["published"][:10] == d["nominal_day"] for s in tickets.values()
        )
        benchmark[d["nominal_day"]].append(d)
    private(path / "recap-audit.json", summaries)
    unique = {
        tuple(
            (
                r["nominal_day"],
                r["reported_pips"],
                tuple(r["counts"] or []),
                r["advertised_rate"],
                tuple(
                    (v["side"], tuple(v["levels"]), v["pips"]) for v in r["line_items"]
                ),
            )
        ): r
        for r in summaries
    }
    verdict = {
        k: freq(
            "supportata" if r["checks"][k] else "contraddetta"
            for r in unique.values()
            if k in r["checks"]
        )
        for k in [
            "count_equation",
            "percentage",
            "rate_within_one_percentage_point",
            "sum_pips",
            "winning_lines",
        ]
    }
    ocr = [json.loads(f.read_text()) for f in (path / "ocr").glob("*.json")]
    linked = [x for x in events if x["signal_id"]]
    prior = [
        (s, u)
        for s in tickets.values()
        for u in s["updates"]
        if u["available"] < s["available"]
    ]
    cat = freq(r["category"] for r in indexes)
    return {
        "period": {
            k: registered[k]
            for k in (
                "utc",
                "first_utc",
                "last_utc",
                "channel_title",
                "username",
                "peer",
            )
        },
        "coverage": {
            "official_items": registered["native_total"],
            "readable_history_rows": len(posts),
            "telegram_placeholders": len(coverage["directly_recovered"]),
            "remaining_id_gaps": coverage["id_gap_count"]
            - len(coverage["directly_recovered"]),
            "polls": len(coverage["polls"]),
            "with_edits": sum(bool(r["edited"]) for r in posts.values()),
            "replies": sum(bool(r["reply"]) for r in posts.values()),
            "has_discussion_comments": sum(
                bool(r["comment_count"]) for r in posts.values()
            ),
            "media": freq(r["mime"] or r["media"] or "none" for r in posts.values()),
            "media_read": freq(x["type"] for x in ocr),
        },
        "classes": cat,
        "supplemental_classes": freq(e["classification"] for e in extra),
        "conditional_branches": len(plans),
        "signals": {
            "identical_text_and_media_within_two_seconds": len(duplicates),
            "distinct_tickets": len(tickets) - len(duplicates),
            "tickets": len(tickets),
            "valid_stop": sum(s["valid_stop"] for s in tickets.values()),
            "target_template_confirmed": sum(
                s["target_template_valid"] for s in tickets.values()
            ),
            "actionable_from_edit": sum(bool(s["edited"]) for s in tickets.values()),
            "with_updates_before_last_edit": len({s["id"] for s, u in prior}),
            "updates_before_last_edit": len(prior),
            "side": freq(s["side"] for s in tickets.values()),
            "with_any_linked_event": sum(bool(s["updates"]) for s in tickets.values()),
            "linked_events": len(linked),
            "linked_claims": sum(bool(e["claim"]) for e in linked),
            "unattributed_claims_or_operations": len(events) - len(linked),
            "operation_mentions": freq(
                x["kind"] for e in linked for x in e["operations"]
            ),
        },
        "recaps": {
            "post_daily": len(summaries),
            "distinct_daily_claims": len(unique),
            "distinct_dates": len(benchmark),
            "vip_labeled": sum(r["scope_vip"] for r in unique.values()),
            "conflicting_date_count": sum(
                len({r["reported_pips"] for r in rs}) > 1 for rs in benchmark.values()
            ),
            "checks_after_deduplication": verdict,
            "rows_with_all_itemized_legs": sum(
                "sum_pips" in r["checks"] for r in unique.values()
            ),
            "itemized_rows_total": sum(len(r["line_items"]) for r in unique.values()),
            "itemized_rows_exact_side_zone_UTC_candidate_counts": freq(
                len(v["compatible_public_ids"])
                for r in unique.values()
                for v in r["line_items"]
            ),
            "distinct_compatible_public_instructions": len(
                {
                    i
                    for r in unique.values()
                    for v in r["line_items"]
                    for i in v["compatible_public_ids"]
                }
            ),
            "advertised_n_exceeds_visible_standard_tickets_utc": sum(
                bool(r["counts"]) and r["counts"][0] > r["public_tickets_by_utc_date"]
                for r in unique.values()
            ),
            "executable_broker_evidence": "non verificabile",
        },
        "visual_review": visual_evidence(path, posts),
    }


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--aggregate", type=Path)
    a = parser.parse_args()
    doc = build(a.root)
    target = a.aggregate or a.root / "census-aggregate.json"
    private(target, doc)
    print(json.dumps(doc, ensure_ascii=False, indent=2))
