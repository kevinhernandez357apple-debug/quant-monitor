"""Independent reconstruction from the unedited message/reply archive and a second CSV decode.

This verifier recognises the messages in one fixed census. The input hashes restrict
reuse of its finite instruction vocabulary to the audited historical material.
"""

from collections import defaultdict
from datetime import datetime, timezone
from math import floor
from pathlib import Path
import argparse
import json
import re
import unicodedata
import numpy as np
from .annaly_match import PRIVATE, RULES
from .design import save, sha
from lean.annaly.qa_replay import DTYPE, CUT, START, DAY, HOUR

ROOT = PRIVATE.parent / "TELEGRAM-ANNALY-01"


def epoch(v):
    return round(datetime.fromisoformat(v).timestamp() * 1000)


def cleaned(v):
    return (
        unicodedata.normalize("NFKC", v)
        .upper()
        .translate(str.maketrans({"–": "-", "—": "-", "−": "-"}))
    )


def opening(row):
    t = cleaned(row["text"])
    stop = re.search(r"\b(?:SL|STOP\s*LOSS)\s*[:=]?\s*(\d{4}(?:\.\d+)?)", t)
    if not stop or not re.search(r"TAKE\s*PROFIT\s*1\s*:", t):
        return
    zone = []
    for line in t[: stop.start()].splitlines():
        m = re.search(r"\b(BUY|SELL|SEL)\b(.*)", line)
        if m and not re.search("CLOSE ALL", line):
            prices = re.findall(r"(?<![\d.])\d{4}(?:\.\d+)?(?![\d.])", m[2])
            if prices:
                zone.append((m[1], prices[:2]))
    if len(zone) != 1:
        return
    side, z = zone[0]
    valid = all(
        re.search(rx, t)
        for rx in [r"50\s*[-~]\s*100\s*PIPS?", r"200\s*PIPS?", r"500\s*PIPS?"]
    )
    return dict(
        id=row["id"],
        side=1 if side == "BUY" else -1,
        low=float(min(map(float, z))),
        high=float(max(map(float, z))),
        stop=float(stop[1]),
        valid_template=valid,
        known=epoch(row["published"]),
        edited=bool(row["edited"]),
        updates=[],
    )


def instruction(text):
    t = cleaned(text)
    if not t or len(t) > 720 or re.search(r"FORECAST|PROFIT\s+RECAP|\bVIP\b", t[:130]):
        return
    if re.search(r"\bUPDATE\s*(?:ENTRY|:)", t):
        prices = re.findall(r"(?:BUY|SELL)\s+(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)", t)
        if prices:
            return ("newzone", tuple(sorted(map(float, prices[-1]))))
    if "CANCEL" in t or "INVALIDAT" in t:
        return ("cancel", None)
    if re.search(r"\b(?:SET\s+BE|MOVE YOUR SL TO BE)\b", t):
        return ("be", None)
    m = re.search(r"CLOSE AT\s+(\d{4}(?:\.\d+)?)", t)
    if m:
        return ("at", float(m[1]))
    if re.search(r"CLOSE\s+(?:THE\s+)?(?:HALF|1/2)|CLOSE\s+50\s*%", t):
        return ("half", 0.5)
    if re.search(
        r"\bCLOSE\s+(?:ALL\b|(?:THE |YOUR )?TRADE\b|NOW\b|[+-]?\s*\d+\s*PIPS?\b)", t
    ):
        return ("close", None)
    if re.search(
        r"\b(?:CLOSE(?:\s+(?:A\s+)?PART|\s+BAD ENTRY|\s+ENTRY\s+\d)|SECURE|BE)\b", t
    ):
        return ("unsized", None)


def tickets():
    expected = {
        "posts.jsonl": "32889a3f557f555e05a4ae0ace12517b010aeb28a1684a0aae83ec87f886d8a3",
        "duplicate-map.json": "363cae83e2e171ffb14b4878c4c6ef33b177db31e4f54a5b1bd5229386135319",
    }
    if any(sha(ROOT / name) != value for name, value in expected.items()):
        raise ValueError("Verifier vocabulary audited only for the frozen census")
    with (ROOT / "posts.jsonl").open() as stream:
        posts = {q["id"]: q for q in map(json.loads, stream)}
    dup = {
        int(k): v
        for k, v in json.loads((ROOT / "duplicate-map.json").read_text()).items()
    }
    groups = defaultdict(list)
    for msg in posts.values():
        sig = opening(msg)
        if sig:
            groups[dup.get(msg["id"], msg["id"])].append(sig)
    valid = {}
    for canonical, items in groups.items():
        if any(q["edited"] for q in items):
            continue
        t = min(items, key=lambda i: (i["known"], i["id"])).copy()
        t["id"] = canonical
        valid[canonical] = t
    for msg in posts.values():
        if msg["edited"] or not msg["reply"]:
            continue
        if msg["id"] in groups or msg["id"] in dup:
            continue
        orig = msg["reply"]
        visited = set()
        while orig and orig not in visited and orig in posts:
            canonical = dup.get(orig, orig)
            if canonical in groups:
                break
            visited.add(orig)
            orig = posts[orig]["reply"]
        if not orig or dup.get(orig, orig) not in valid:
            continue
        op = instruction(msg["text"])
        if op:
            valid[dup.get(orig, orig)]["updates"].append(
                (epoch(msg["published"]), msg["id"], op)
            )
    return valid


class Market:
    def __init__(self):
        self.parts = [
            np.memmap(p, DTYPE, "r") for p in sorted(PRIVATE.glob("raw-2026-*.ticks"))
        ]
        assert len(self.parts) == 3

    def slice(self, start, end):
        pieces = []
        for a in self.parts:
            i, j = a["ms"].searchsorted((start, end), side="left")
            if i < j:
                pieces.append(a[i:j])
        if len(pieces) == 1:
            return pieces[0]
        return np.concatenate(pieces) if pieces else np.array([], dtype=DTYPE)

    def mark(self, t, widen):
        for a in reversed(self.parts):
            i = int(a["ms"].searchsorted(t, side="right")) - 1
            if i >= 0:
                q = a[i]
                mid = (q["ask"] + q["bid"]) / 2
                half = (q["ask"] - q["bid"]) * widen / 2
                return float(mid - half), float(mid + half)
        raise ValueError("No as-of quote")


def trade(s, market, tariff):
    lag, widen, slip, _, _ = tariff
    start = s["known"] + lag
    p = dict(id=s["id"], side=s["side"], exits=[])
    d = s["side"]
    lo, hi, stop = s["low"], s["high"], s["stop"]
    if not s["valid_template"] or (lo <= stop if d == 1 else hi >= stop):
        return p
    q = market.slice(start, min(start + 4 * HOUR + 5 * DAY, CUT + 1))
    # Columns are read once; iterate the archive sequence for tick ties.
    mid = (q["bid"] + q["ask"]) / 2
    half = (q["ask"] - q["bid"]) * widen / 2
    side_in = mid + d * half
    side_out = mid - d * half
    clock = q["ms"]
    limit = start + 4 * HOUR
    live = [True, True, True]
    tps = [None, None, None]
    cut = None
    idx = 0
    previous = None
    updates = sorted(s["updates"])

    def emit(t, x, kind, **kwargs):
        p["exits"].append(dict(t=int(t), px=float(x) - d * slip, action=kind, **kwargs))

    for t, at_in, at_out in zip(clock, side_in, side_out, strict=True):
        t = int(t)
        while idx < len(updates) and updates[idx][0] + lag <= min(t, limit):
            at, _, (k, arg) = updates[idx]
            if "entry" in p and at + lag >= limit:
                break
            idx += 1
            if "entry" not in p:
                if k in ("cancel", "close"):
                    return p
                if k == "newzone":
                    lo, hi = arg
            elif k == "be":
                stop = p["entry_px"]
            elif k == "close":
                emit(t, at_out, "close")
                return p
            elif k == "half":
                emit(t, at_out, "partial", fraction=arg)
            elif k == "at":
                cut = (
                    arg,
                    1 if arg >= (previous if previous is not None else at_out) else -1,
                )
        if "entry" not in p:
            if t > limit:
                break
            if not lo <= at_in <= hi:
                previous = at_out
                continue
            ep = float(at_in) + d * slip
            if d * (ep - stop) <= 0:
                return p
            p.update(entry=t, entry_px=ep, distance=abs(stop - ep))
            tps = [ep + d * 5, ep + d * 20, None]
            limit = t + DAY
        if t >= limit:
            emit(t, at_out, "expiry")
            break
        if d * (at_out - stop) <= 0:
            emit(t, at_out, "stop")
            break
        if cut and (at_out - cut[0]) * cut[1] >= 0:
            emit(t, at_out, "close")
            break
        for j, x in enumerate(tps):
            if live[j] and x is not None and d * (at_out - x) >= 0:
                emit(t, at_out, "target", leg=j)
                live[j] = False
        previous = at_out
    return p


def full(path):
    p = dict(path, exits=[])
    for x in path["exits"]:
        if x["action"] == "target" and x["leg"] == 0:
            p["exits"].append(dict(x, action="close"))
            break
        p["exits"].append(x)
    return p


def portfolio(paths, m, tariff, dep, fixed_oz=None):
    _, widen, slip, fee, funding = tariff
    todo = defaultdict(list)
    for p in paths:
        if "entry" not in p:
            continue
        todo[p["entry"]].append((1, p["id"], 0, p, None))
        for i, x in enumerate(p["exits"]):
            todo[x["t"]].append((0 if p["entry"] < x["t"] else 2, p["id"], i, p, x))
    cash = 10000.0
    held = {}
    done = {}
    for t in sorted(set(todo) | set(range((START // DAY + 1) * DAY, CUT + 1, DAY))):
        bid, ask = m.mark(t, widen)
        if t % DAY == 0:
            for pos in held.values():
                carry = sum(pos["legs"]) * (ask + bid) / 2 * funding / 365.25
                pos["pnl"] -= carry
                cash -= carry
            if datetime.fromtimestamp(t / 1000, timezone.utc).day == 1:
                cash += dep
        for where, k, i, p, x in sorted(todo.get(t, []), key=lambda v: v[:3]):
            if where == 1:
                nav = cash
                gross = risk = 0.0
                for v in held.values():
                    n = sum(v["legs"])
                    s = v["p"]["side"]
                    mark = (bid - slip) if s == 1 else (ask + slip)
                    nav += n * (s * (mark - v["p"]["entry_px"]) - fee)
                    gross += n * mark
                    risk += n * v["p"]["distance"]
                qty = floor(
                    max(
                        0,
                        min(
                            0.005 * nav / p["distance"],
                            (0.02 * nav - risk) / p["distance"],
                            (3 * nav - gross) / p["entry_px"],
                        ),
                    )
                )
                if fixed_oz is not None:
                    qty = fixed_oz.get(k, 0)
                if qty:
                    q = qty // 3
                    held[k] = dict(
                        p=p, qty=qty, legs=[q, q, qty - 2 * q], pnl=-qty * fee
                    )
                    cash -= qty * fee
            elif k in held:
                v = held[k]
                legs = v["legs"]
                n0 = sum(legs)
                if x["action"] == "target":
                    legs[x["leg"]] = 0
                elif x["action"] == "partial":
                    vleft = floor(n0 * x["fraction"] + 1e-12)
                    for j in range(3):
                        rem = min(vleft, legs[j])
                        legs[j] -= rem
                        vleft -= rem
                else:
                    legs[:] = [0] * 3
                n = n0 - sum(legs)
                amount = n * (p["side"] * (x["px"] - p["entry_px"]) - fee)
                cash += amount
                v["pnl"] += amount
                if not sum(legs):
                    done[k] = dict(
                        entry=p["entry"], closed=t, entry_oz=v["qty"], pnl=v["pnl"]
                    )
                    del held[k]
    if held:
        raise ArithmeticError("Incomplete historical account")
    return cash, done


TARIFFS = {
    "base": (5000, 1.0, 0.05, 0.035, 0.05),
    "adverse": (60000, 1.5, 0.20, 0.07, 0.08),
}


def audit(out):
    source = tickets()
    m = Market()
    main = json.loads((PRIVATE / "historical-matches.json").read_text())
    data = []
    attribution = []
    main_ids = {
        q["id"]
        for q in json.loads((PRIVATE / "paths-base.json").read_text())["distributed"]
    }
    if set(source) != main_ids:
        raise ArithmeticError(
            f"Different independent cohort {len(source)} / {len(main_ids)}"
        )
    union = {k for v in main.values() for k in v["sample"] + v["flips"]}
    for tariff, params in TARIFFS.items():
        base = [trade(q, m, params) for q in source.values()]
        early = [full(p) for p in base]
        for dep in (0, 500):
            ref = main[f"{tariff}-{dep}"]
            books = {}
            for rule, paths in [(RULES[0], base), (RULES[1], early)]:
                cash, book = portfolio(paths, m, params, dep)
                books[rule] = book
                expected = {x["id"]: x for x in ref["fills"][rule]}
                unmatched = len(book.keys() ^ expected.keys())
                d = [
                    (k, book[k]["pnl"] - v["pnl"])
                    for k, v in expected.items()
                    if k in book
                ]
                timing = sum(
                    (book[k]["entry"], book[k]["closed"]) != (v["entry"], v["closed"])
                    for k, v in expected.items()
                    if k in book
                )
                sizes = sum(
                    book[k]["entry_oz"] != v["entry_oz"]
                    for k, v in expected.items()
                    if k in book
                )
                diffs = sum(abs(v) > 1e-7 for k, v in d)
                data.append(
                    dict(
                        tariff=tariff,
                        deposit=dep,
                        rule=rule,
                        ending_usd=cash,
                        closed=len(book),
                        unmatched=unmatched,
                        fill_time_discrepancies=timing,
                        entry_size_discrepancies=sizes,
                        net_cash_discrepancies=diffs,
                        max_absolute_cash_difference_usd=max(abs(v) for _, v in d),
                        opposite_sign_pairs=len(ref["flips"]),
                        selected_closed=len(set(book) & union),
                    )
                )
                if unmatched or timing or sizes or diffs:
                    save(
                        PRIVATE / f"discrepancy-{tariff}-{dep}-{rule}.json",
                        dict(original=expected, independent=book),
                    )
            old, new = (books[name] for name in RULES)
            common = old.keys() & new.keys()
            _, same_size = portfolio(
                early, m, params, dep, {k: old[k]["entry_oz"] for k in common}
            )
            if same_size.keys() != common:
                raise ArithmeticError("Missing fixed-quantity counterfactual")
            exit_effect = sum(same_size[k]["pnl"] - old[k]["pnl"] for k in common)
            size_effect = sum(new[k]["pnl"] - same_size[k]["pnl"] for k in common)
            other = sum(new[k]["pnl"] for k in new.keys() - old.keys()) - sum(
                old[k]["pnl"] for k in old.keys() - new.keys()
            )
            delta = sum(v["pnl"] for v in new.values()) - sum(
                v["pnl"] for v in old.values()
            )
            if abs(delta - exit_effect - size_effect - other) > 1e-7:
                raise ArithmeticError("Missing component in P&L attribution")
            attribution.append(
                dict(
                    tariff=tariff,
                    monthly_usd=dep,
                    exit_change_on_common_at_original_size_usd=exit_effect,
                    resizing_on_common_under_new_exit_usd=size_effect,
                    different_ticket_set_usd=other,
                    net_change_usd=delta,
                )
            )
    src = json.loads((PRIVATE / "market-audit.json").read_text())
    save(
        out,
        dict(
            study="ANNALY-PAIR-02",
            scope="All 124 clean tickets, parsed from original frozen messages with independent rule recognition and independent quote, portfolio, sizing and execution reconstruction. Unsized/discretionary wording interpreted as specified in historical study.",
            market=src,
            distinct_tickets=len(source),
            selected_and_sign_changing_union=len(union),
            strictly_opposite_union=len({k for v in main.values() for k in v["flips"]}),
            deterministic_selected=len(
                set(k for v in main.values() for k in v["sample"])
            ),
            checks=data,
            attribution=attribution,
            attribution_order="Start with the distributed policy, change only exits at the original ounces on matched trades, resize these trades as the TP1 strategy did, then add the net P&L of trades unique to either model. Includes each account's costs.",
        ),
    )
    if any(
        x["unmatched"]
        or x["fill_time_discrepancies"]
        or x["entry_size_discrepancies"]
        or x["net_cash_discrepancies"]
        for x in data
    ):
        raise ArithmeticError("Discrepancy in an independently reconstructed history")
    print(
        [(x["tariff"], x["rule"], x["closed"], round(x["ending_usd"], 2)) for x in data]
    )


if __name__ == "__main__":
    c = argparse.ArgumentParser()
    c.add_argument("out", type=Path)
    audit(c.parse_args().out)
