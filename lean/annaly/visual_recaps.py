"""Confronto fra tabelle VIP lette da immagini, didascalie, ticket pubblici e tick osservati."""

import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import numpy as np

from .ledger import ROOT, private
from .quotes import DT, MARKET


class QuoteBounds:
    def __init__(self, market):
        self.files = {
            p.stem: np.memmap(p, DT, "r") for p in sorted(market.glob("*.ticks"))
        }
        self.cache = {}

    def interval(self, date, slack_hours):
        key = (date, slack_hours)
        if key in self.cache:
            return self.cache[key]
        day = datetime.fromisoformat(date).replace(tzinfo=timezone.utc)
        start = int((day - timedelta(hours=slack_hours)).timestamp() * 1000)
        stop = int((day + timedelta(hours=24 + slack_hours)).timestamp() * 1000)
        bounds = []
        for mm in self.files.values():
            ix = mm["ms"].searchsorted([start, stop])
            if ix[0] < ix[1]:
                w = mm[ix[0] : ix[1]]
                bounds.append((w["bid"].min(), w["ask"].max(), len(w)))
        bound = (
            (
                float(min(b[0] for b in bounds)),
                float(max(b[1] for b in bounds)),
                sum(b[2] for b in bounds),
            )
            if bounds
            else None
        )
        self.cache[key] = bound
        return bound


def run(root, market):
    receipts = {}
    for name in (
        "visual-recaps-A1.json",
        "visual-recaps-A2.json",
        "visual-recaps-B.json",
    ):
        path = root / name
        if not path.exists():
            continue
        new = json.loads(path.read_text())
        if set(new) & set(receipts):
            raise ValueError("Riepilogo trascritto due volte in lotti diversi")
        receipts.update(new)
    summaries = json.loads((root / "recap-audit.json").read_text())
    tickets = json.loads((root / "signals.json").read_text())
    dup = {int(i) for i in json.loads((root / "duplicate-map.json").read_text())}
    unique = {}
    for r in summaries:
        unique.setdefault((r["nominal_day"], r["reported_pips"]), r)
    feed = QuoteBounds(market)
    rows = []
    allchecks = Counter()
    st = Counter()
    scope = Counter()
    for r in unique.values():
        img = receipts.get(str(r["id"]))
        if not img:
            continue
        if (
            hashlib.sha256((root / "media" / f"{r['id']}.jpg").read_bytes()).hexdigest()
            != img["image_sha256"]
        ):
            raise ValueError("Immagine diversa da quella revisionata")
        vals = img["pips"]
        n = img["n"]
        wins = img["wins"]
        losses = img["losses"]
        total = img["reported_pips"]
        date = img["date_on_image"]
        rate = img["rate"]
        check = {}
        if None not in vals and total is not None:
            check["signed_sum_equals_image_total"] = sum(vals) == total
        signs = [
            (1 if v > 0 else -1 if v < 0 else 0)
            if v is not None
            else img.get("known_signs", {}).get(str(j))
            for j, v in enumerate(vals)
        ]
        if None in vals and total is not None:
            lower = sum(v for v in vals if v is not None)
            if lower > total and all(
                signs[j] == 1 for j, v in enumerate(vals) if v is None
            ):
                check["signed_sum_equals_image_total"] = False
        if n is not None:
            check["visible_row_count_equals_image_n"] = len(vals) == n
        if None not in signs and wins is not None and losses is not None:
            check["row_signs_equal_image_winloss"] = (
                signs.count(1) == wins and signs.count(-1) == losses
            )
        if n and rate is not None and wins is not None:
            check["image_winrate_within_1pp"] = abs(100 * wins / n - rate) <= 1.000001
        if total is not None:
            check["image_total_equals_caption_total"] = total == r["reported_pips"]
        if date:
            check["image_date_equals_caption_date"] = date == r["nominal_day"]
        if r["line_items"]:
            cv = [e["pips"] for e in r["line_items"]]
            if len(vals) != len(cv) or any(
                a is not None and a != b for a, b in zip(vals, cv)
            ):
                check["same_signed_pips_sequence_as_itemized_caption"] = False
            elif None not in vals:
                check["same_signed_pips_sequence_as_itemized_caption"] = True
        for k, v in check.items():
            allchecks[(k, "supportata" if v else "contraddetta")] += 1
        lines = []
        for j, amount in enumerate(vals):
            levels = img.get("entries", [])
            entry = levels[j] if j < len(levels) else None
            if isinstance(entry, dict):
                entry = [entry.get("side"), entry.get("low"), entry.get("high")]
            target = {"pips": amount, "ordinal": j + 1, "level": entry}
            lines.append(target)
            if not entry or len(entry) != 3 or None in entry or not date:
                scope["levels_or_day_unknown"] += 1
                continue
            side, x, y = entry
            x, y = sorted((float(x), float(y)))
            side = {"s": "sell", "b": "buy"}.get(side.lower(), side.lower())
            candidates = [
                t["id"]
                for t in tickets
                if t["id"] not in dup
                and t["side"] == side
                and t["low"] == x
                and t["high"] == y
                and t["published"][:10] == date
                and t["available"] <= r["available"]
            ]
            target["ticket_candidates"] = candidates
            target["levels_role"] = img.get("levels_role", "entry")
            if target["levels_role"] == "entry_exit_ambiguous":
                scope["also_printed_under_entry_exit_ambiguous"] += 1
            for window in [0, 14]:
                limits = feed.interval(date, window)
                if limits is None:
                    st[(window, "no_market_data")] += 1
                    continue
                minbid, maxask, _ = limits
                gap = max(minbid - y, x - maxask, 0)
                target[f"bounds_{window}h"] = list(limits)
                target[f"outside_usd_{window}h"] = round(gap, 4)
                st[(window, "outside" if gap > 0 else "intersects")] += 1
                if gap >= 50:
                    st[(window, "outside_by_50_or_more")] += 1
            scope[
                "without_exact_public_ticket"
                if not candidates
                else "with_exact_public_ticket"
            ] += 1
        # Per-row private references allow rechecking the exceptional images.
        rows.append(
            {
                "post_id": r["id"],
                "image_date": date,
                "caption_date": r["nominal_day"],
                "printed_total": total,
                "signed_sum": sum(vals) if None not in vals else None,
                "checks": check,
                "notes": img.get("notes") or "",
                "lines": lines,
                "caption_has_itemized_list": bool(r["line_items"]),
            }
        )
    private(root / "visual-recaps-audit-private.json", rows)
    controls = sorted({a for a, b in allchecks})
    result = {
        "scope": "Una osservazione per data e totale nativi distinti, in ordine di post, prima copia conservata. Righe e segni delle immagini letti visivamente.",
        "caption_unique": len(unique),
        "images_reviewed": len(rows),
        "itemized_image_rows": sum(len(r["lines"]) for r in rows),
        "exact_pip_rows": sum(z["pips"] is not None for r in rows for z in r["lines"]),
        "checks": {
            k: {v: allchecks[k, v] for v in ["supportata", "contraddetta"]}
            for k in controls
        },
        "quote_check": {
            "unit": "intersezione tra zona stampata e intervallo min bid / max ask di tutti i tick disponibili. Overlap non prova esecuzione né ordine di stop e target.",
            "all_UTC_day": {k: v for (win, k), v in st.items() if win == 0},
            "same_day_any_zone_UTC_plus_minus_14h": {
                k: v for (win, k), v in st.items() if win == 14
            },
        },
        "exact_side_zone_public_ticket_by_image_date": dict(scope),
    }
    private(root / "visual-recaps-aggregate.json", result)
    return result


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--market", type=Path, default=MARKET)
    p.add_argument("--aggregate", type=Path)
    a = p.parse_args()
    out = run(a.root, a.market)
    if a.aggregate:
        if out["images_reviewed"] != out["caption_unique"]:
            raise ValueError("Attendere tutte le tabelle")
        private(a.aggregate, out)
    print(json.dumps(out, ensure_ascii=False, indent=2))
