from datetime import datetime
import re, json
from zoneinfo import ZoneInfo
from pathlib import Path
from .parser import collect, clean
from .history import ROOT


def number(p, t):
    m = re.search(p, t)
    return int(m[1]) if m else None


def check():
    root = Path("risultati/TRADEX-02")
    rows, s, _, _, _ = collect("NINJA")
    src = json.loads((ROOT / "ledger/NINJA-asof-managed.json").read_text())
    paths = {p["id"]: p for p in src["paths"]}
    closed = src["account"]["closed"]
    records = []
    for x in rows:
        t = clean(x["text"])
        if "SUMMARY" not in t and "SIGNALS SENT" not in t:
            continue
        pattern = r"(\d{1,2}/\d{1,2}/\d{2,4})\s*[-–]\s*(\d{1,2}/\d{1,2}/\d{2,4})"
        m = re.search(pattern, t)
        if not m or "GOLD" not in t:
            continue

        def d(v):
            return datetime.strptime(
                v, "%d/%m/%y" if len(v.split("/")[-1]) == 2 else "%d/%m/%Y"
            ).date()

        start, end = map(d, m.groups())
        ch = {}
        for tz in ("UTC", "Europe/Rome"):
            z = ZoneInfo(tz)
            keys = [
                i
                for i, p in s.items()
                if p["symbol"] == "XAUUSD"
                and start
                <= datetime.fromtimestamp(p["published"] / 1000, z).date()
                <= end
            ]
            settled = [closed[str(k)] for k in keys if str(k) in closed]
            ch[tz] = dict(
                complete_numeric_roots=len(keys),
                entered_on_feed=sum("entered" in paths[i] for i in keys),
                tp1_observed=sum(paths[i]["tp1_touched"] for i in keys),
                capital_admitted_and_closed=len(settled),
                positive_net=sum(p["net"] > 0 for p in settled),
                realized_usd=sum(p["net"] for p in settled),
            )
        records.append(
            dict(
                first=str(start),
                last=str(end),
                reported_count=number(r"(\d+)\s+SIGNALS SENT", t),
                reported_wins=number(r"(\d+)\s+WINS?", t),
                reported_losses=number(r"(\d+)\s+LOSS", t),
                reported_pips=number(r"\+\s*([\d]+)\s*(?:PIPS|🏆)", t),
                matched=ch,
            )
        )
    (root / "riepiloghi.json").write_text(
        json.dumps(
            dict(
                ninja_explicit_dated_gold_weeks=records,
                aurum=dict(
                    october_reported_winning_pips=1295,
                    october_reported_losing_pips=220,
                    october_reported_win_percent=85.5,
                    november_to_date_reported_winning_pips=1180,
                    november_to_date_reported_losing_pips=0,
                    oldest_visible="2026-11-19",
                    coverage="No October posts available. Win-count denominator and exits unavailable.",
                ),
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    check()
