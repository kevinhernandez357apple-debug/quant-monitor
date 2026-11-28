"""Codifica ticket, piani condizionati, aggiornamenti e dichiarazioni senza accedere ai prezzi."""

import json
import os
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path.home() / ".local/share/quant-monitor/annaly/TELEGRAM-ANNALY-01"
NUM = r"(?<![\d.])\d{4}(?:\.\d+)?(?![\d.])"
SIDE = r"\b(BUY|SELL|SEL)\b"
TARGET = re.compile(r"take\s*profit\s*1\s*:", re.I)
STOP = re.compile(r"\b(?:stop\s*loss|SL)\s*[:=]?\s*(" + NUM + r")", re.I)
PIPS = re.compile(r"(?<![\d.])([+-]?\s*\d[\d,]*(?:\.\d+)?)\s*pips?", re.I)
PRICES = re.compile(NUM)


def norm(t):
    return (
        unicodedata.normalize("NFKC", t)
        .replace("–", "-")
        .replace("—", "-")
        .replace("−", "-")
    )


def private(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False))
    os.replace(tmp, path)


def base(r):
    return {
        k: r.get(k)
        for k in (
            "id",
            "published",
            "edited",
            "observed",
            "link",
            "reply",
            "media",
            "grouped",
            "forwarded",
        )
    } | {"available": max(r["published"], r["edited"] or r["published"])}


def zone(t):
    m = re.search(SIDE, t, re.I)
    if not m:
        return None
    prices = PRICES.findall(t[m.end() :])
    if not prices:
        return None
    a, b = sorted(float(v) for v in (prices + [prices[0]])[:2])
    return ("buy" if m[1].lower() == "buy" else "sell", a, b)


def build_ticket(r, t):
    hit = TARGET.search(t)
    stop = STOP.search(t)
    if not (hit and stop):
        return
    lines = t[: stop.start()].splitlines()
    options = [
        (line, zone(line))
        for line in lines
        if zone(line) and not re.search("close all", line, re.I)
    ]
    if len(options) != 1:
        return
    line, (side, lo, hi) = options[0]
    sl = float(stop[1])
    values = [
        PIPS.search(v)
        for v in t.splitlines()
        if re.search(r"take\s*profit\s*[123]\s*:", v, re.I)
    ]
    return base(r) | dict(
        asset="XAUUSD",
        instrument_basis="named"
        if re.search("gold|xau", t, re.I)
        else "channel_gold_template",
        side=side,
        low=lo,
        high=hi,
        stop=sl,
        targets_unit="pips",
        target_ranges=[[50, 100], [200, 200], [500, None]],
        target_source="current ticket text",
        target_template_valid=bool(
            len(values) == 3
            and re.search(r"50\s*[~\-]\s*100\s*pip", t, re.I)
            and re.search(r"200\s*pip", t, re.I)
            and re.search(r"500\s*pip", t, re.I)
        ),
        valid_stop=(sl < lo if side == "buy" else sl > hi),
        order_type="limit" if "limit" in line.lower() else "zone",
        expiry=None,
        pip_oz_assumed=0.1,
        category="published_ticket",
        updates=[],
    )


def primary_plans(r, t):
    if not re.search(r"ANNALY\s+TREND\s+FORECAST", t, re.I):
        return []
    out = []
    scope = re.split(r"TRADING\s+STRATEGY", t, maxsplit=1, flags=re.I)[-1]
    for m in re.finditer(
        r"(?:^|\n)\s*([^\n]*?\b(?:buy|sell|bullish|bearish)\b[^\n]*(?:\n(?!\s*\n|.*?\bSL\b)[^\n]+){0,3})\s*\n\s*SL\s*:\s*("
        + NUM
        + r")",
        scope,
        re.I,
    ):
        text = m[1]
        head = text.splitlines()[0]
        v = zone(head)
        if v:
            side, lo, hi = v
        else:
            ns = PRICES.findall(head)
            lo, hi = sorted(map(float, (ns + [ns[0]])[:2])) if ns else (None, None)
            side = (
                "buy"
                if re.search(r"\bbullish\b", head, re.I)
                else "sell"
                if re.search(r"\bbearish\b", head, re.I)
                else None
            )
        cond = (
            "breakout_confirmation"
            if re.search("break|confirm|reclaim", text, re.I)
            else "reaction_or_discretionary"
        )
        out.append(
            base(r)
            | dict(
                branch=len(out) + 1,
                side=side,
                low=lo,
                high=hi,
                stop=float(m[2]),
                condition=cond,
                precondition_text=text,
                expiry=None,
                target=None,
            )
        )
    return out


def parse_event(r, t):
    a = t.lower()
    ops = []
    if re.search(r"\bcancel|invalidat|delete (?:order|signal)", a):
        ops.append(dict(kind="cancel"))
    if re.search(
        r"\b(?:set|move|moving|bring)\s+(?:(?:all|your|to|sl|stop(?:\s*loss)?|the)\s+)*(?:be\b|breakeven|break[ -]even)|\bsl\s+(?:to\s+)?(?:be\b|entry\b)",
        a,
    ):
        ops.append(dict(kind="breakeven"))
    close_level = re.search(r"\bclose\s+at\s+(" + NUM + r")", a)
    close_entry = re.search(r"\bclose\s+at\s+(?:the\s+)?entry\b", a)
    named_leg = re.search(r"\bclose\s+entry\s+(" + NUM + r")", a)
    if close_level:
        ops.append(dict(kind="close_at_price", price=float(close_level[1])))
    if close_entry:
        ops.append(dict(kind="close_at_breakeven"))
    if named_leg:
        ops.append(dict(kind="close_specific_entry", entry_price=float(named_leg[1])))
    if (
        not close_level
        and not close_entry
        and not named_leg
        and re.search(r"\b(?:close|closing|exit|secure)\b", a)
        and not re.search(r"(h1|candle|candle[ -]stick)\s+close", a)
    ):
        if re.search(r"\bhalf\b|50\s*%", a):
            ops.append(dict(kind="partial", fraction=0.5))
        elif re.search(r"2\s*/\s*3", a):
            ops.append(dict(kind="partial", fraction=2 / 3))
        elif re.search(r"1\s*/\s*3", a):
            ops.append(dict(kind="partial", fraction=1 / 3))
        elif re.search(
            r"\b(?:part|more|bad entry|some|partial|small|rest of|secure)\b", a
        ):
            ops.append(dict(kind="partial_unspecified", fraction=None))
        elif re.search(
            r"\b(?:close\s*(?:all|signal|now|order|position|sell|buy|gold|(?:the|your)\s+(?:trade|positions?)|[+\-]?\s*\d+\s*pip)|close$|exit\s+now)",
            a,
            re.M,
        ):
            ops.append(dict(kind="close"))
    m = re.search(
        r"(?:set|move|update)\s*(?:all\s*)?(?:the\s*)?(?:sl|stoploss|stop loss)\s*(?:to|at|:)?\s*("
        + NUM
        + r")",
        a,
    )
    m = m or re.search(
        r"(?:sl|stop loss)\s+(?:all signal\s+)?set\s+(?:at\s*)?(" + NUM + r")", a
    )
    if m:
        ops.append(dict(kind="move_stop", price=float(m[1])))
    if not any(o["kind"] == "breakeven" for o in ops) and re.search(
        r"(?:^|[,\n]\s*)\s*(?:be|breakeven)(?:\s+\d+\s*pips?)?\s*(?:$|[^\w\s])", a
    ):
        ops.append(dict(kind="breakeven_shorthand"))
    hold = re.search(r"hold .*?(?:to|at) tp\s*(" + NUM + r")", a)
    if hold:
        ops.append(dict(kind="hold_remainder_to_target", price=float(hold[1])))
    m = re.search(
        r"(?:all\s+tp\s+set|set\s+(?:all\s+)?tp(?:\s+to)?)\s*(" + NUM + r")", a
    )
    if m:
        ops.append(
            dict(
                kind="move_target",
                price=float(m[1]),
                scope="all" if "all" in m[0] else "unspecified",
            )
        )
    if re.search(r"update\s*(?:entry|:)", a):
        z = [zone(s) for s in t.splitlines() if zone(s)]
        if z:
            side, lo, hi = z[-1]
            sl = STOP.search(t)
            ops.append(
                dict(
                    kind="move_entry",
                    side=side,
                    low=lo,
                    high=hi,
                    stop=float(sl[1]) if sl else None,
                )
            )
    for op in ops:
        op["optional"] = bool(re.search(r"\byou (?:can|may)|\bif (?:you|anyone)", a))
    return ops


def claims(t):
    lower = t.lower()
    if re.search(
        r"\b(stop\s*loss|sl)\s*(?:hit|touched)|\bhit\s+(?:sl|stop\s*loss)\b", lower
    ):
        return dict(kind="stop_hit", pips=None, targets=[])
    if re.fullmatch(r"\s*signal\s+sl\s*", lower):
        return dict(kind="possible_stop_unconfirmed", pips=None, targets=[])
    tg = sorted({int(m) for m in re.findall(r"\btp\s*([123])\b", lower)})
    # A future objective mentioned alongside current gains is not a second realised claim.
    pips = [
        m[1]
        for m in PIPS.finditer(t)
        if not re.search(
            r"(?:wait(?:ing)? for|target(?:ing)?|aim(?:ing)? (?:at|for))\s*$",
            t[max(0, m.start() - 22) : m.start()],
            re.I,
        )
    ]
    if pips:
        nums = [float(v.replace(",", "").replace(" ", "")) for v in pips]
        return dict(kind="pips", pips=nums[0], pips_mentions=nums, targets=tg)
    if tg:
        return dict(kind="target", pips=None, targets=tg)
    return None


def build(root=ROOT):
    posts = [json.loads(l) for l in (root / "posts.jsonl").open()]
    byid = {r["id"]: r for r in posts}
    tickets = {}
    plans = []
    indexes = []
    all_events = []
    daily_totals = []
    for r in posts:
        t = norm(r["text"])
        ticket = build_ticket(r, t)
        if ticket:
            tickets[r["id"]] = ticket
        branches = primary_plans(r, t)
        plans.extend(branches)
        recap = bool(
            re.search(
                r"profit recap|weekly recap|^.{0,8}week(?:ly)?(?:[’\']s)?\s+(?:results?|summary)",
                t[:180],
                re.I,
            )
        )
        if recap:
            day_claims = re.findall(
                r"(\d+)\s*signals?\s*[:|]\s*(\d+)\s*win\s*\|\s*(\d+)\s*los", t, re.I
            )
            total = re.search(
                r"\btotal(?:\s+profit)?\s*:\s*([+\-]?\s*[\d,.]+)\s*pips", t, re.I
            )
            daily_totals.append(
                base(r)
                | dict(
                    claimed_pips=float(total[1].replace(",", "").replace(" ", ""))
                    if total
                    else None,
                    claimed_counts=[list(map(int, v)) for v in day_claims],
                    scope="mentions_vip" if "vip" in t.lower() else "not_stated",
                )
            )
        if ticket:
            category = "ticket"
        elif branches:
            category = "conditional_forecast"
        elif recap:
            category = "recap"
        elif not t:
            category = "media_or_service_only"
        elif "annaly trend forecast" in t.lower():
            category = "forecast_unparsed"
        elif any(zone(v) for v in t.splitlines()) and re.search(
            "pip|hit|active|plan|zone|buy|sell", t, re.I
        ):
            category = "other_directional_text"
        elif r["reply"]:
            category = "reply"
        else:
            category = "other_text"
        indexes.append(
            base(r)
            | dict(
                category=category,
                branches=len(branches),
                possible_levels=PRICES.findall(t)
                if category in ["forecast_unparsed", "other_directional_text"]
                else [],
            )
        )
    for r in posts:
        if r["id"] in tickets:
            continue
        t = norm(r["text"])
        if not t:
            continue
        if len(t) > 720 or re.search(r"forecast|profit\s+recap|\bvip\b", t[:130], re.I):
            continue
        cl = claims(t)
        op = parse_event(r, t)
        if not cl and not op:
            continue
        orig = r["reply"]
        visited = set()
        while orig and orig not in tickets and orig in byid and orig not in visited:
            visited.add(orig)
            orig = byid[orig]["reply"]
        signal_id = orig if orig in tickets else None
        event = base(r) | dict(
            signal_id=signal_id,
            operations=op,
            claim=cl,
            classification="linked_reply" if signal_id else "unattributed",
        )
        if signal_id:
            tickets[signal_id]["updates"].append(event)
        all_events.append(event)
    private(root / "signals.json", list(tickets.values()))
    private(root / "plans.json", plans)
    private(root / "events.json", all_events)
    private(root / "post-types.json", indexes)
    private(root / "recaps.json", daily_totals)
    print(
        "tickets",
        len(tickets),
        "piani",
        len(plans),
        "eventi",
        len(all_events),
        "collegati",
        sum(e["signal_id"] is not None for e in all_events),
        "classi",
        Counter(x["category"] for x in indexes),
    )


if __name__ == "__main__":
    os.umask(0o077)
    build()
