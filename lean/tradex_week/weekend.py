"""Read-only reconciliation of two group exports, a receipt journal and a public tick archive."""
import argparse
import csv
import hashlib
import io
import json
import re
import sqlite3
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

ROME = ZoneInfo("Europe/Rome")
ROOMS = ("TITAN", "AURUM", "SNIPER", "APEX", "NINJA")
STAMP = re.compile(r"^\[(\d{1,2}/\d{1,2}/\d{2}), (\d{1,2}:\d{2}:\d{2})\s*([AP]M)\]\s*(.*)")
MONDAY = datetime(2026, 11, 30, tzinfo=ROME)
FRIDAY_CUT = datetime(2026, 12, 4, 20, 7, tzinfo=ROME)
TG_CUT = datetime(2026, 12, 5, 15, 34, tzinfo=timezone.utc)
# The target was published to minute/second precision. Include the whole publication second
# at the end and begin after the announcement second has elapsed.
GOLD_START = "2026-12-04 14:41:46.000Z"
GOLD_END = "2026-12-04 21:57:42.999Z"


def exports(path, end):
    rows = []
    with zipfile.ZipFile(path) as archive:
        lines = archive.read("chat.txt").decode("utf-8-sig").splitlines()
    for line in lines:
        line = line.replace("\u200e", "").replace("\u200f", "")
        match = STAMP.match(line)
        if match:
            clock = datetime.strptime(" ".join(match.groups()[:3]), "%m/%d/%y %I:%M:%S %p")
            rows.append([clock.replace(tzinfo=ROME), match[4]])
        elif rows:
            rows[-1][1] += "\n" + line
    return [(t, body.rstrip()) for t, body in rows if MONDAY <= t <= end]


def compare_exports(previous, current, end):
    old = exports(previous, FRIDAY_CUT)
    new = exports(current, end)
    overlap = [row for row in new if row[0] <= FRIDAY_CUT]
    after = [row for row in new if row[0] > FRIDAY_CUT]
    return {
        "previous": len(old), "overlap": len(overlap),
        "previous_only_complete_rows": sum((Counter(old) - Counter(overlap)).values()),
        "current_only_complete_rows_in_overlap": sum((Counter(overlap) - Counter(old)).values()),
        "total": len(new), "events_added": len(after),
        "last_in_export_local": max(t for t, _ in new).isoformat(),
        "days_in_rome": dict(sorted(Counter(t.date().isoformat() for t, _ in new).items())),
        "new_photo_markers": sum("<image omitted>" in body for _, body in after),
        "new_audio_markers": sum("<audio omitted>" in body for _, body in after),
    }


def journal(path, frozen):
    start = MONDAY.astimezone(timezone.utc).isoformat()
    end = TG_CUT.isoformat()
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.execute("pragma query_only=ON")
        db.execute("begin")
        polls = db.execute("select ended,status,rooms_json from coverage where ended between ? and ? order by ended", (start, end)).fetchall()
        found = defaultdict(list)
        before = {r["seq"]: r for versions in frozen for r in versions}
        altered_payloads = 0
        for seq, room, msg, digest, text in db.execute(
            "select seq,room,msg,hash,payload from revisions where received between ? and ? order by seq",
            (start, end),
        ):
            payload = json.loads(text)
            if seq in before and any(before[seq].get(k) != v for k, v in payload.items()):
                altered_payloads += 1
            if room in ROOMS and datetime.fromisoformat(payload["date"]) >= MONDAY:
                found[room].append((seq, msg, digest))
    old = {r["seq"]: (r["id"], r["hash"]) for versions in frozen for r in versions}
    seen = {seq: (msg, digest) for events in found.values() for seq, msg, digest in events}
    return {
        "cutoff_utc": end, "polls_by_status": dict(Counter(status for _, status, _ in polls)),
        "last_all_five_utc": max(t for t, s, rooms in polls if s == "complete" and set(ROOMS) <= json.loads(rooms).keys()),
        "incomplete_with_empty_rooms": sum(s != "complete" and not json.loads(r) for _, s, r in polls),
        "historical_records_missing_or_changed": sum(seen.get(k) != v for k, v in old.items()),
        "historical_payload_discrepancies": altered_payloads,
        "additional_revision_records": len(seen.keys() - old.keys()),
        "rooms": {k: {"posts": len({m for _, m, _ in found[k]}), "receipts": len(found[k])} for k in ROOMS},
    }


def target(archive):
    high = None
    high_time = last = first = None
    count = touches = 0
    max_gap = 0.0
    with zipfile.ZipFile(archive) as z, z.open("Exness_XAUUSD_2026_12_04.csv") as f:
        for tick in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")):
            t = tick["Timestamp"]
            if not GOLD_START <= t <= GOLD_END:
                continue
            bid, ask = Decimal(tick["Bid"]), Decimal(tick["Ask"])
            if tick["Symbol"] != "XAUUSD" or not 0 < bid <= ask or (last and t < last):
                raise ValueError("Invalid bid/ask series")
            if last:
                gap = (datetime.fromisoformat(t) - datetime.fromisoformat(last)).total_seconds()
                max_gap = max(max_gap, gap)
            first, last = first or t, t
            if high is None or bid > high:
                high, high_time = bid, t
            count += 1
            touches += int(bid >= Decimal("3800"))
    if not count:
        raise ValueError("No quotes in observation window")
    return {"start_utc": GOLD_START, "end_utc": GOLD_END, "ticks": count, "max_bid": str(high),
            "first_max_utc": high_time, "ticks_bid_at_or_above_3800": touches, "first_utc": first,
            "last_utc": last, "largest_intertick_gap_s": max_gap, "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("previous_export", "current_export", "journal", "frozen_revisions", "gold_zip"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps({
        "group": compare_exports(args.previous_export, args.current_export, TG_CUT),
        "telegram": journal(args.journal, json.loads(args.frozen_revisions.read_text())),
        "gold": target(args.gold_zip),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
