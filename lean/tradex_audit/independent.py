"""Independent raw-message / raw-quote comparison, with private ticket-level evidence."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from zipfile import ZipFile

import numpy as np

DT = np.dtype([("ms", "<i8"), ("bid", "<f8"), ("ask", "<f8")])
NUM = r"(?<![\d.,])\d+(?:[.,]\d+)?(?![\d.,])"
PAIR = re.compile(
    r"\b((?:EUR|GBP|USD|JPY|CHF|CAD|AUD|NZD|XAU)[ /]?(?:EUR|GBP|USD|JPY|CHF|CAD|AUD|NZD))\b|\b(?:GOLD|ORO)\b"
)
SIDES = re.compile(r"\b(BUY|SELL|LONG|SHORT)\b")
STOP = re.compile(r"\b(?:STOP\s*LOSS(?:\s*\(SL\))?|SL)\b[\s\W_]*?(" + NUM + r")")
T1 = re.compile(r"\b(?:TP|TARGET|TAKE\s+PROFIT)\s*1\b[\s\W_]*?(" + NUM + r")")
UNTAGGED = re.compile(r"\b(?:TP|TARGET|TAKE\s+PROFIT)\b[^\d\n]*(" + NUM + r")")
ENTRY = re.compile(r"\b(?:ENTRY|ENTRY ZONE|ENTRATA|INGRESSO|BUY|SELL|LONG|SHORT)\b")
PRICES = re.compile(NUM)
SAMPLE_KEY = "TRADEX02-INDEPENDENT-V1-62441da"


@dataclass(frozen=True)
class Ticket:
    channel: str
    msg: int
    symbol: str
    side: int
    low: float
    high: float
    stop: float
    target: float
    published: str
    edited: str | None

    def known_ms(self):
        return (
            int(datetime.fromisoformat(self.edited or self.published).timestamp())
            * 1000
            + 1000
        )


def num(s):
    return float(s.replace(",", "."))


def parse(row, channel):
    if not row["post"] or row.get("reply") or row.get("cross_reply") or row["forward"]:
        return None
    s = (
        unicodedata.normalize("NFKC", row["text"] or "")
        .upper()
        .replace("~~", "")
        .replace("**", "")
    )
    sides = {1 if q in ("BUY", "LONG") else -1 for q in SIDES.findall(s)}
    symbols = {
        (m.group(1) or "XAUUSD").replace(" ", "").replace("/", "")
        for m in PAIR.finditer(s)
    }
    if len(symbols) != 1 or len(sides) != 1:
        return None
    # A result quoted in a recap is not an original order.
    if re.search(r"\b(?:RECAP|REACHED|CLOSED|RAGGIUNTO|PIPS?)\b", s):
        return None
    st = STOP.search(s)
    tp = T1.search(s) or UNTAGGED.search(s)
    if not st or not tp:
        return None
    zone = None
    lines = s.splitlines()
    for i, line in enumerate(lines):
        if not ENTRY.search(line):
            continue
        vals = PRICES.findall(line)
        if not vals:
            nxt = next((v.strip() for v in lines[i + 1 :] if v.strip()), "")
            if not re.search(r"[A-Z]", nxt):
                vals = PRICES.findall(nxt)
        if 1 <= len(vals) <= 2:
            zone = sorted(map(num, vals))
            break
    if not zone:
        return None
    side = sides.pop()
    sl = num(st.group(1))
    target = num(tp.group(1))
    lo, hi = zone[0], zone[-1]
    if not (
        (side == 1 and sl < lo <= hi < target)
        or (side == -1 and target < lo <= hi < sl)
    ):
        return None
    return Ticket(
        channel,
        row["id"],
        symbols.pop(),
        side,
        lo,
        hi,
        sl,
        target,
        row["date"],
        row["edit"],
    )


def rank(t):
    s = f"{SAMPLE_KEY}|{t.channel}|{t.msg}"
    return hashlib.sha256(s.encode()).hexdigest()


def select(tickets):
    choices = {}
    for edited in (True, False):
        cohort = sorted((t for t in tickets if bool(t.edited) == edited), key=rank)[:3]
        choices.update({t.msg: t for t in cohort})
    if tickets:
        last = max(tickets, key=lambda t: (t.published, t.msg))
        choices[last.msg] = last
    return list(choices.values())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".partial")
    tmp.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    tmp.replace(path)


def date_keys(tickets):
    days = defaultdict(set)
    for t in tickets:
        start = datetime.fromtimestamp(t.known_ms() / 1000, tz=timezone.utc)
        for i in range(3):
            days[t.symbol].add((start + timedelta(days=i)).date().isoformat())
    return days


def read_market(symbol, dates, arch, feed):
    """Read only raw CSV data; preserve tied timestamps and stable file order."""
    found = []
    inputs = {}
    arrays = []
    relevant = {d.replace("-", "") for d in dates}
    if not relevant:
        return np.empty(0, dtype=DT), inputs
    if feed == "histdata":
        # UTC midnight can fall on the previous EST calendar date.
        local_dates = relevant | {
            (datetime.fromisoformat(d) - timedelta(days=1)).strftime("%Y%m%d")
            for d in dates
        }
        for month in sorted({v[:6] for v in local_dates}):
            found.extend(sorted(arch.glob(f"DAT_ASCII_{symbol}_T_{month}*.zip")))
    else:
        months = set()
        for day in sorted(dates):
            fmt = day.replace("-", "_")
            file = arch / f"Exness_{symbol}_{fmt}.zip"
            if file.exists():
                found.append(file)
            else:
                months.add(day[:7].replace("-", "_"))
        found.extend(
            arch / f"Exness_{symbol}_{month}.zip"
            for month in sorted(months)
            if (arch / f"Exness_{symbol}_{month}.zip").is_file()
        )
    by_date = {}
    day_start = {}
    for p in found:
        inputs[p.name] = digest(p)
        is_month = feed == "exness" and len(p.stem.split("_")) == 4
        with ZipFile(p) as z:
            item = next(v for v in z.infolist() if v.filename.endswith(".csv"))
            with z.open(item) as f:
                if feed == "exness":
                    next(f)
                rows = defaultdict(list)
                if feed == "histdata":
                    use = {d.encode() for d in local_dates}
                    for line in f:
                        k = line[:8]
                        if k not in use:
                            continue
                        if k not in day_start:
                            d = datetime.strptime(k.decode(), "%Y%m%d").replace(
                                tzinfo=timezone(timedelta(hours=-5))
                            )
                            day_start[k] = int(d.timestamp()) * 1000
                        tm, b, a, _ = line.split(b",", 3)
                        stamp = (
                            day_start[k]
                            + int(tm[9:11]) * 3600000
                            + int(tm[11:13]) * 60000
                            + int(tm[13:15]) * 1000
                            + int(tm[15:18])
                        )
                        rows[k].append((stamp, float(b), float(a)))
                else:
                    allowed = {d.encode() for d in dates}
                    if is_month:
                        allowed = {
                            d
                            for d in allowed
                            if not (
                                arch
                                / (
                                    f"Exness_{symbol}_"
                                    + d.decode().replace("-", "_")
                                    + ".zip"
                                )
                            ).exists()
                        }
                    for line in f:
                        _, instrument, stamp, b, a = line.split(b",")
                        if instrument.strip(b'"').decode() != symbol:
                            raise ValueError("Simbolo CSV diverso")
                        stamp = stamp.strip(b'"')
                        k = stamp[:10]
                        if k not in allowed:
                            continue
                        if k not in day_start:
                            day_start[k] = (
                                int(
                                    datetime.fromisoformat(k.decode())
                                    .replace(tzinfo=timezone.utc)
                                    .timestamp()
                                )
                                * 1000
                            )
                        ms = (
                            day_start[k]
                            + int(stamp[11:13]) * 3600000
                            + int(stamp[14:16]) * 60000
                            + int(stamp[17:19]) * 1000
                            + int(stamp[20:23])
                        )
                        rows[k].append((ms, float(b), float(a)))
                for day, vals in rows.items():
                    if day in by_date:
                        raise ValueError("Giorno duplicato da più archivi")
                    arr = np.array(vals, dtype=DT)
                    good = (
                        np.isfinite(arr["bid"])
                        & np.isfinite(arr["ask"])
                        & (arr["bid"] > 0)
                        & (arr["ask"] >= arr["bid"])
                    )
                    if not np.all(good):
                        raise ValueError("Quotazione non valida")
                    by_date[day] = arr[np.argsort(arr["ms"], kind="stable")]
    arrays = [by_date[d] for d in sorted(by_date)]
    return (np.concatenate(arrays) if arrays else np.empty(0, dtype=DT)), inputs


def simulate(t, quotes, *, entry_style="zone"):
    start = t.known_ms()
    deadline = start + 4 * 3600 * 1000
    times = quotes["ms"]
    a, b = np.searchsorted(times, [start, deadline], side="left")
    obs = quotes[a:b]

    def unresolved(reason, **extra):
        return dict(status=reason, **extra)

    if not len(obs):
        return unresolved("no_quotes")
    times = obs["ms"]
    entry = obs["ask" if t.side == 1 else "bid"]
    exit_px = obs["bid" if t.side == 1 else "ask"]
    if entry_style == "zone":
        eligible = (entry >= t.low) & (entry <= t.high)
    elif entry_style == "single_limit" and t.low == t.high:
        eligible = t.side * (entry - t.low) <= 0
    else:
        raise ValueError("Zona o limite puntuale richiesto")
    hits = np.flatnonzero(eligible)
    gaps = np.flatnonzero(np.diff(np.r_[start, times]) > 60000)
    gap = int(gaps[0]) if len(gaps) else len(times)
    if not len(hits) or hits[0] >= gap:
        if gap < len(times) or deadline - int(times[-1]) > 60000:
            return unresolved("gap_before_entry")
        return unresolved("no_entry")
    i = int(hits[0])
    et = int(times[i])
    j = int(np.searchsorted(times, et, side="right"))
    q = entry[i:j][eligible[i:j]]
    lo, hi = (
        (t.low, t.high)
        if entry_style == "single_limit"
        else (float(q.min()), float(q.max()))
    )
    tp = t.side * (exit_px - t.target) >= 0
    sl = t.side * (exit_px - t.stop) <= 0
    left = np.searchsorted(times, et)
    if np.any(tp[left:j] | sl[left:j]):
        return unresolved("ambiguous_event_timestamp", entry_ms=et)
    terminal = np.flatnonzero(tp[j:gap] | sl[j:gap])
    if len(terminal):
        k = j + int(terminal[0])
        stamp = int(times[k])
        e = np.searchsorted(times, stamp, side="right")
        first = np.searchsorted(times, stamp)
        if np.any(tp[first:e]) and np.any(sl[first:e]):
            return unresolved("ambiguous_event_timestamp", entry_ms=et)
        if tp[k]:
            status = "tp1_first"
            prices = [t.target]
        else:
            status = "sl_first"
            prices = exit_px[first:e][sl[first:e]]
        closed = stamp
    elif gap < len(times) or deadline - int(times[-1]) > 60000:
        return unresolved("gap_after_entry", entry_ms=et)
    else:
        status = "time_exit"
        closed = int(times[-1])
        prices = exit_px[np.searchsorted(times, closed) :]
    unit = [
        (float(out) - ep) * t.side
        for out in (min(prices), max(prices))
        for ep in (lo, hi)
    ]
    risk = [
        (float(out) - ep) * t.side / abs(ep - t.stop)
        for out in (min(prices), max(prices))
        for ep in (lo, hi)
    ]
    return dict(
        status=status,
        entry_ms=et,
        exit_ms=closed,
        entry_range=[lo, hi],
        exit_range=[float(min(prices)), float(max(prices))],
        pnl_per_unit=[min(unit), max(unit)],
        r=[min(risk), max(risk)],
    )


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--private", type=Path, required=True)
    arg.add_argument("--public", type=Path, required=True)
    arg.add_argument("--histdata", type=Path, required=True)
    arg.add_argument("--exness", type=Path, required=True)
    arg.add_argument("--additional", type=Path)
    arg.add_argument("--exness-fx", type=Path)
    args = arg.parse_args()
    w = args.private / "independent"
    protocol = w / "protocol.json"
    pr = json.loads(protocol.read_text())
    all_tickets = []
    selected = []
    dataset = {}
    unparsed_add = []
    extras = {} if not args.additional else json.loads(args.additional.read_text())
    for room in pr["channels"]:
        f = args.private / "storico" / (room + ".jsonl")
        raw = [json.loads(v) for v in f.read_text().splitlines()]
        parsed = [ticket for v in raw if (ticket := parse(v, room))]
        sample = select(parsed)
        selected.extend(sample)
        requested = set(extras.get(room, []))
        unparsed_add.extend([[room, i] for i in requested - {t.msg for t in parsed}])
        ids = {t.msg for t in sample}
        all_tickets.extend(sample + [t for t in parsed if t.msg in requested - ids])
        dataset[room] = dict(
            messages=len(raw),
            snapshot_sha256=digest(f),
            parsed=len(parsed),
            sample=len(sample),
        )
    control = {
        "protocol_sha256": digest(protocol),
        "private_snapshot": dataset,
        "sample": [asdict(t) for t in selected],
    }
    freeze = w / "sample.json"
    if freeze.exists() and json.loads(freeze.read_text()) != control:
        raise ValueError("Campione congelato diverso")
    if not freeze.exists():
        dump(freeze, control)
    days = date_keys(all_tickets)
    out = []
    provenance = {}
    pending = []
    limit_keys = set()
    for room in pr["channels"]:
        rr = map(
            json.loads,
            (args.private / "storico" / (room + ".jsonl")).read_text().splitlines(),
        )
        limit_keys.update(
            (room, r["id"])
            for r in rr
            if re.search(r"\b(?:BUY|SELL)\s+LIMIT\b", (r.get("text") or "").upper())
        )
    for feed, arch in [("histdata", args.histdata), ("exness", args.exness)]:
        provenance[feed] = {}
        for sym, dates in days.items():
            src = (
                args.exness_fx
                if feed == "exness" and sym != "XAUUSD" and args.exness_fx
                else arch
            )
            q, sources = read_market(sym, dates, src, feed)
            if (
                sources
                and not len(q)
                and feed == "exness"
                and any(d.replace("-", "_") in k for d in dates for k in sources)
            ):
                raise RuntimeError("Lettura nulla di archivi giornalieri disponibili")
            provenance[feed].update(sources)
            for t in all_tickets:
                if t.symbol == sym:
                    out.append(
                        dict(
                            channel=t.channel,
                            msg=t.msg,
                            sample=t in selected,
                            edited=bool(t.edited),
                            feed=feed,
                            **simulate(t, q),
                        )
                    )
                    if (t.channel, t.msg) in limit_keys and t.low == t.high:
                        pending.append(
                            dict(
                                channel=t.channel,
                                msg=t.msg,
                                feed=feed,
                                synthetic_zone=simulate(t, q)["status"],
                                native_limit=simulate(t, q, entry_style="single_limit"),
                            )
                        )
    dump(w / "results.json", out)
    dump(w / "explicit-limits.json", pending)
    frequencies = {}
    for channel in pr["channels"]:
        frequencies[channel] = {}
        for feed in provenance:
            s = [
                v["status"]
                for v in out
                if v["sample"] and v["channel"] == channel and v["feed"] == feed
            ]
            frequencies[channel][feed] = dict(Counter(s))
    pub = dict(
        protocol=pr,
        protocol_sha256=digest(protocol),
        private_sample_sha256=digest(freeze),
        inputs=dataset,
        private_result_sha256=digest(w / "results.json"),
        raw_market_archive_sha256=provenance,
        selection=frequencies,
        explicit_point_limits={
            feed: dict(
                Counter(
                    r["native_limit"]["status"] for r in pending if r["feed"] == feed
                )
            )
            for feed in provenance
        },
        limits_price_assumption="Explicit one-price limit order is separately modelled when first marketable, with a conservative fill at the specified limit and four-hour total horizon; exact-zone replay includes it only as a conditional diagnostic.",
        additional_requested=sum(len(v) for v in extras.values()),
        additional_unparsed=len(unparsed_add),
        limits=[
            "Explicit numeric levels, unambiguous symbol on the original post, and a long or short direction required.",
            "Extra tickets are audited separately. Sign of tradable per-unit gross return excludes account sizing and fees.",
            "An edited snapshot can support only the conditional post-edit replay. Grouped millisecond conflicts and gaps over 60 seconds remain indeterminate.",
            "Both feeds use bid/ask ticks and full liquidation at TP1. HistData uses the archives available to the legacy replay. Exness coverage is restricted to the dated ZIPs available for each requested instrument.",
        ],
    )
    dump(args.public, pub)
    print(
        {r: (ds["messages"], ds["parsed"], ds["sample"]) for r, ds in dataset.items()}
    )


if __name__ == "__main__":
    main()
