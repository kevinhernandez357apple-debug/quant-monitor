"""Audit every outcome-selected sign reversal against independently reconstructed messages and ticks."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone, time
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from zoneinfo import ZoneInfo
import numpy as np
from .independent import NUM, date_keys, digest, dump, read_market
from .independent_events import allocation_oracle, correlated
from .independent_trajectory import supplementary


def target2(text):
    s = unicodedata.normalize("NFKC", text.upper()).replace("~~", "")
    if re.search(r"\bBTC\s*/?\s*USD\b", s):
        s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)
    m = re.search(r"\b(?:TP|TARGET|TAKE PROFIT)\s*2\b[^\w\d]*(" + NUM + ")", s)
    if m:
        return float(m[1].replace(",", "."))
    values = re.findall(
        r"(?:^|\n)[^\w\n]*(?:TP|TAKE PROFIT|TARGET)\b[^\w\n]*(" + NUM + ")", s
    )
    return float(values[1].replace(",", ".")) if len(values) >= 2 else None


def order_style(text, entrymode):
    if entrymode == "zone":
        return "zone"
    s = unicodedata.normalize("NFKC", text.upper())
    if re.search(r"\b(?:BUY|SELL)\s+LIMIT\b", s):
        return "limit"
    if re.search(r"\b(?:BUY|SELL)\s+STOP\b", s):
        return "stop"
    if re.search(r"\bNOW\b", s):
        return "market"
    return "zone"


def net_money(t, b, step, quotes):
    if b.get("step_net") is None:
        return None
    slip = {"XAUUSD": 0.05, "BTCUSD": 2}.get(t.symbol, 0.00002)
    paid = b["entry"] + t.side * slip
    net = 0
    for when, kind, units, price in b["fills"]:
        exit = price if kind in ("tp1_first", "tp2") else price - t.side * slip
        pnl = t.side * (exit - paid) * units * step
        net += pnl / exit if t.symbol == "USDCAD" else pnl
    ny = ZoneInfo("America/New_York")
    start = (
        datetime.fromtimestamp(b["entry_ms"] / 1000, timezone.utc).astimezone(ny).date()
    )
    end = (
        datetime.fromtimestamp(b["fills"][-1][0] / 1000, timezone.utc)
        .astimezone(ny)
        .date()
    )
    for day_i in range((end - start).days + 1):
        day = start + timedelta(days=day_i)
        stamp = int(datetime.combine(day, time(17), tzinfo=ny).timestamp() * 1000)
        if (
            stamp <= b["entry_ms"]
            or stamp > b["fills"][-1][0]
            or (t.symbol != "BTCUSD" and day.weekday() > 4)
        ):
            continue
        qty = b["units"] - sum(f[2] for f in b["fills"] if f[0] < stamp)
        i = int(np.searchsorted(quotes["ms"], stamp, side="left")) - 1
        if i < 0:
            return None
        mark = (quotes["bid"][i] + quotes["ask"][i]) / 2
        nominal = qty * step * mark if t.symbol != "USDCAD" else qty * step
        net -= (
            nominal
            * 0.08
            / 365
            * (3 if t.symbol != "BTCUSD" and day.weekday() == 2 else 1)
        )
    return float(net)


def direction(x):
    return None if x is None else int(x > 1e-9) - int(x < -1e-9)


def price_file(o, w, feed, symbol, dd):
    # Each private cache object is keyed by the requested calendar and raw ZIP digest.
    src = o.histdata if feed == "histdata" else o.gold if symbol == "XAUUSD" else o.fx
    sources = sorted(
        src.glob(
            ("DAT_ASCII_" + symbol + "_T_*.zip")
            if feed == "histdata"
            else ("Exness_" + symbol + "_*.zip")
        )
    )
    fnames = {p.name: digest(p) for p in sources}
    dates = sorted(dd)
    key = hashlib.sha256(
        json.dumps([feed, symbol, dates, fnames], sort_keys=True).encode()
    ).hexdigest()
    target = w / "quote-cache" / (key + ".npy")
    target.parent.mkdir(exist_ok=True)
    if not target.exists():
        q, _ = read_market(symbol, dd, src, feed)
        with target.with_suffix(".tmp").open("wb") as out:
            np.save(out, q)
        target.with_suffix(".tmp").replace(target)
    return np.load(target, mmap_mode="r")


def audit(o):
    hist = o.private / "storico"
    w = o.private / "independent"
    ld = o.private / "ledger"
    f = ld / "sign-changes.json"
    changes = json.loads(f.read_text())
    static_records = json.loads((ld / "primary-static.json").read_text())
    sample = json.loads((w / "results.json").read_text())
    sample_comparison = []
    primary_index = {(x["channel"], x["feed"], x["id"]): x for x in static_records}

    def norm(s):
        if s in ("tp1", "tp1_first"):
            return "tp1"
        if s in ("stop", "sl_first", "sl"):
            return "stop"
        if s in ("time", "time_exit"):
            return "time"
        if s in (
            "no_quotes",
            "no_start_prices",
            "no_start",
            "no_pricing",
            "no_coverage",
        ):
            return "missing_quotes"
        if s in ("expired_no_entry", "no_entry", "entry_window_expired"):
            return "no_entry"
        return s

    for x in sample:
        if not x["sample"]:
            continue
        key = (x["channel"], x["feed"], x["msg"])
        a = primary_index.get(key)
        scope = "legacy"
        if not a and x["feed"] == "exness":
            ext = json.loads(
                (ld / f"{x['channel']}-exness_all_zone-static.json").read_text()
            )
            a = next((v for v in ext["paths"] if v["id"] == x["msg"]), None)
            scope = "expanded"
        if not a:
            continue
        sample_comparison.append(
            dict(
                channel=key[0],
                feed=key[1],
                id=key[2],
                scope=scope,
                independent=x["status"],
                primary=a["status"],
                same_family=norm(x["status"]) == norm(a["status"]),
            )
        )
    # Coordinates only are used to choose/scope rows, and primary quantities are
    # used only in the conditional lot-size check, never to generate raw orders/fills.
    requests = set((x["channel"], x["id"]) for group in changes.values() for x in group)
    raw = {}
    inventory = {}
    tickets = {}
    updates = {}
    for fp in sorted(hist.glob("*.jsonl")):
        rows = list(map(json.loads, fp.read_text().splitlines()))
        raw[fp.stem] = {r["id"]: r for r in rows}
        universe = [t for r in rows if (t := supplementary(r, fp.stem))]
        inventory[fp.stem] = universe
        for t in universe:
            if (t.channel, t.msg) in requests:
                tickets[t.channel, t.msg] = t
                updates[t.channel, t.msg] = correlated(t, rows, universe)

    @lru_cache(None)
    def ledger(channel, feed, scope, entrymode, mode):
        return json.loads(
            (ld / f"{channel}-{feed}_{scope}_{entrymode}-{mode}.json").read_text()
        )

    result = defaultdict(list)

    missing = {k for k in requests if k not in tickets}
    for feed in sorted({v["feed"] for g in changes.values() for v in g}):
        selected = {
            (v["channel"], v["id"])
            for g in changes.values()
            for v in g
            if v["feed"] == feed
        }
        by = date_keys(t for k, t in tickets.items() if k in selected)
        for sym, dd in by.items():
            qs = price_file(o, w, feed, sym, dd)
            for typ, rs in changes.items():
                for row in rs:
                    room, mid = row["channel"], row["id"]
                    t = tickets.get((room, mid))
                    if row["feed"] != feed or not t or t.symbol != sym:
                        continue
                    direct = raw[room][mid]["text"]
                    style = order_style(direct, row["entrymode"])
                    tp2 = target2(direct)
                    # Some texts use a numeric stop or hedge goal before numbered targets.
                    if tp2 is not None and t.side * (tp2 - t.target) <= 0:
                        tp2 = None
                    qty_step = {"XAUUSD": 1.0, "BTCUSD": 0.01}.get(sym, 1000.0)
                    found = []
                    for md in ("static", row["mode"]):
                        src = ledger(room, feed, row["scope"], row["entrymode"], md)
                        pos = (
                            src["account"]["closed"].get(str(mid))
                            if typ == "accounts"
                            else None
                        )
                        if typ == "accounts" and pos is None:
                            found.append({"v": None, "status": "missing_qty"})
                            continue
                        qty = int(round(pos["qty"] / qty_step)) if pos else 1
                        actions = [] if md == "static" else updates[room, mid]
                        b = allocation_oracle(
                            t,
                            qs,
                            actions,
                            qty,
                            entry_kind=style,
                            variant=md,
                            fractional_book=typ == "paths",
                            ties="adverse",
                            next_quote_at_horizon=True,
                            fraction_at_tp1=0.5
                            if md == "ladder" and tp2 is not None
                            else 1.0,
                            target2=tp2 if md == "ladder" else None,
                        )
                        v = (
                            b.get("unit_gross")
                            if typ == "paths"
                            else net_money(t, b, qty_step, qs)
                        )
                        found.append(
                            dict(
                                v=v,
                                status=b["status"],
                                entry_ms=b.get("entry_ms"),
                                fills=b.get("fills", []),
                                actions=b.get("actions", []),
                                qty=qty,
                            )
                        )
                    a, b = found
                    if a["v"] is None or b["v"] is None:
                        verdict = "unresolved"
                    elif direction(a["v"]) == direction(row["before"]) and direction(
                        b["v"]
                    ) == direction(row["after"]):
                        verdict = "confirms_both_signs"
                    else:
                        verdict = "different_sign"
                    result[typ].append(
                        dict(primary=row, static=a, alternative=b, verdict=verdict)
                    )
    for typ, rs in changes.items():
        for row in rs:
            if (row["channel"], row["id"]) in missing:
                result[typ].append(dict(primary=row, verdict="unparsed"))
        assert len(result[typ]) == len(rs)
    details = w / "reversal-audit.json"
    dump(
        details,
        dict(
            per_group=result, preregistered_common_sample_comparison=sample_comparison
        ),
    )
    summary = {}
    for typ, rr in result.items():
        c = Counter(r["verdict"] for r in rr)
        c["total"] = len(rr)
        c["same_to_rounding"] = sum(
            r["verdict"] == "confirms_both_signs"
            and max(
                abs(r["static"]["v"] - r["primary"]["before"]),
                abs(r["alternative"]["v"] - r["primary"]["after"]),
            )
            <= 1e-6
            for r in rr
        )
        deviations = [
            r
            for r in rr
            if r["verdict"] == "confirms_both_signs"
            and max(
                abs(r["static"]["v"] - r["primary"]["before"]),
                abs(r["alternative"]["v"] - r["primary"]["after"]),
            )
            > 1e-6
        ]
        c["different_amounts_unique_roots"] = len(
            {(r["primary"]["channel"], r["primary"]["id"]) for r in deviations}
        )
        if typ == "accounts":
            c["max_different_amount_usd"] = max(
                (
                    max(
                        abs(r["static"]["v"] - r["primary"]["before"]),
                        abs(r["alternative"]["v"] - r["primary"]["after"]),
                    )
                    for r in deviations
                ),
                default=0.0,
            )
        summary[typ] = dict(c)
    dump(
        o.public,
        dict(
            unique_channel_ticket_ids=len(requests),
            coverage=summary,
            sample_comparison={
                feed: dict(
                    Counter(
                        (
                            "identical_classification"
                            if r["same_family"]
                            else "label_or_reason_differs"
                        )
                        for r in sample_comparison
                        if r["feed"] == feed
                    )
                )
                for feed in ("histdata", "exness")
            },
            design_sha256=digest(w / "management-protocol.json"),
            primary_reversal_set_sha256=digest(f),
            private_details_sha256=digest(details),
            independent_parser_sources=[
                "private Telegram snapshots",
                "dated ZIP CSV bids/asks independently parsed",
            ],
            conditional_quantities="Account verification conditions on each primary account’s admitted minimum-lot count. Ingresses, management updates, prices and net results are rebuilt from messages and raw quotes. It does not independently validate the initial portfolio admission decision or available margin.",
            limits="Historical edits lack their original text. Explicit qualitative choices and unique-prior attribution can vary. Summaries distinguish all unique tickets from repeated feed, scope, portfolio and variant combinations.",
        ),
    )
    print(summary)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    for k in ["private", "gold", "fx", "histdata", "public"]:
        a.add_argument("--" + k, type=Path, required=True)
    audit(a.parse_args())
