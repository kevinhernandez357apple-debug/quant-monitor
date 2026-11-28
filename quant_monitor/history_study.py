"""Derive aggregate trade outcomes in place from the ordinary member history view."""
import asyncio
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
import re
import unicodedata

from telethon import errors, functions, types

from .common import pool
from .sources import ROOMS


# Match explicit price levels only. Percentages, pip distances, clock times and
# numbers split by thousands separators do not identify an executable price.
NUM = r"\d{1,6}(?:[.,]\d{1,6})?"
PRICE = rf"({NUM})(?!\d|[.,:]\d|\s*(?:PIPS?\b|%))"
SEP = r"[^\w\s.,+\-]{0,2}"
FIELD = rf"[ \t]*{SEP}[ \t]*"
DIRECTION = re.compile(r"\b(BUY|LONG|SELL|SHORT)\b")
CCY = r"(?:AUD|CAD|CHF|EUR|GBP|JPY|NZD|USD|XAU)"
SYMBOL = re.compile(rf"\b({CCY})[ \t]*/?[ \t]*({CCY})\b|\b(GOLD|ORO)\b")
ENTRY = re.compile(rf"\b(?:ENTRY(?:\s+(?:PRICE|ZONE))?|INGRESSO|ENTRATA|ENTER[ \t]+AT)\b{FIELD}")
ZONE = rf"{PRICE}(?:[ \t]*(?:-|–|—|/|\bTO\b|\bA\b)[ \t]*{PRICE})?"
ENTRY_ZONE = re.compile(ZONE)
BARE_ZONE = re.compile(rf"[ \t]*{ZONE}[ \t]*")
STOP_LABEL = r"(?:SL\b|STOP[ \t]*LOSS\b(?:[ \t]*\([ \t]*SL[ \t]*\))?)"
STOP = re.compile(rf"\b{STOP_LABEL}{FIELD}{PRICE}")
TP = r"(?:TP|TAKE[ \t]*PROFIT|TARGET)"
INDEXED_TARGET = re.compile(rf"\b{TP}[ \t]*([1-9])\b{FIELD}{PRICE}")
GENERIC_TARGET = re.compile(rf"\b{TP}\b{FIELD}{PRICE}")
OUTCOME = re.compile(r"\b(?:TP\s*\d?|SL|TARGET|STOP LOSS)\s+(?:HIT|REACHED|RAGGIUNT[OA]|PRES[OA]|COLPIT[OA])\b|\b(?:CLOSED|CHIUS[OA]|RECAP)\b")
SUPPORTED = {"XAUUSD","EURUSD","GBPUSD","USDJPY","USDCHF","AUDUSD","USDCAD","NZDUSD"}


def normalize(text):
    return unicodedata.normalize("NFKC", text).upper().replace("\u2212","-").replace("\ufe0f","")


def number(text):
    return Decimal(text.replace(",", "."))


def zone(match):
    first = number(match[1])
    second = number(match[2]) if match[2] else first
    return min(first, second), max(first, second)


def join_label_values(text):
    """Allow a field label to be immediately followed by its numeric value on a new line."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    standalone = re.compile(rf"[^\w]*(?:{STOP_LABEL}|{TP}\s*[1-9]?|"
                            r"ENTRY(?:\s+(?:PRICE|ZONE))?|INGRESSO|ENTRATA)[^\w]*")
    joined = []
    for line in lines:
        clean = "".join(" " if unicodedata.category(c) in ("So", "Cf") or c in "•·" else c for c in line).strip()
        if joined and standalone.fullmatch(joined[-1]) and BARE_ZONE.fullmatch(clean):
            joined[-1] += " " + clean
        else:
            joined.append(clean)
    return "\n".join(joined)


def entry_zones(text):
    explicit = []
    for match in ENTRY.finditer(text):
        levels = ENTRY_ZONE.match(text, pos=match.end())
        if levels:
            explicit.append(zone(levels))
    if explicit:
        return set(explicit)
    direction_zones = set()
    bare_zones = set()
    for line in text.splitlines():
        # Remove decorative bullets and emoji without dropping a minus or a digit.
        line = "".join(" " if unicodedata.category(char) in ("So", "Cf") or char in "•·" else char
                       for char in line)
        bare = BARE_ZONE.fullmatch(line)
        if bare:
            bare_zones.add(zone(bare))
        elif DIRECTION.search(line):
            # Typical compact opening: symbol and direction followed by a price or zone.
            # Do not interpret an entry as the number in a later TP or SL field.
            head = re.split(r"\b(?:SL|TP\d*|STOP\s*LOSS|TAKE\s*PROFIT|TARGET)\b", line, maxsplit=1)[0]
            head = DIRECTION.sub("", SYMBOL.sub("", head))
            head = re.sub(r"\b(?:NOW|MARKET|AT)\b", "", head).strip(" \t@:$!#=|")
            compact = BARE_ZONE.fullmatch(head)
            if compact:
                direction_zones.add(zone(compact))
    return direction_zones or bare_zones


def parse_opening(text):
    """Return a reason and ephemeral market inputs; never return post wording."""
    text = join_label_values(normalize(text))
    sides = {"BUY" if item in ("BUY","LONG") else "SELL" for item in DIRECTION.findall(text)}
    if len(sides) != 1:
        return ("direction_ambiguous" if sides else "no_direction"), None
    if OUTCOME.search(text):
        return "result_or_update", None
    if re.search(r"\b(?:BUY|SELL)\s+(?:LIMIT|STOP)\b|\bPENDING\b", text):
        return "pending_order", None
    symbols = {left+right if left else "XAUUSD" for left,right,_ in SYMBOL.findall(text)}
    if not symbols:
        return "no_recognized_symbol", None
    if len(symbols) != 1 or not symbols <= SUPPORTED:
        return "ambiguous_or_unsupported_symbol", None
    symbol = symbols.pop()
    entries = entry_zones(text)
    if len(entries) != 1:
        return "entry_missing_or_ambiguous", None
    low, high = entries.pop()
    stops = {number(match[1]) for match in STOP.finditer(text)}
    if len(stops) != 1:
        return "stop_missing_or_ambiguous", None
    stop = stops.pop()
    labelled = list(INDEXED_TARGET.finditer(text))
    if labelled:
        targets = {number(match[2]) for match in labelled if match[1] == "1"}
        if len(targets) != 1:
            return "target_missing_or_ambiguous", None
        target = targets.pop()
    else:
        first = GENERIC_TARGET.search(text)
        if first is None:
            return "target_missing_or_ambiguous", None
        target = number(first[1])
    side = sides.pop()
    valid = (stop < low <= high < target) if side == "BUY" else (target < low <= high < stop)
    lower, upper = (100,100000) if symbol == "XAUUSD" else (10,1000) if symbol.endswith("JPY") else (0,20)
    if not valid or not all(lower < x < upper for x in (low,high,stop,target)):
        return "inconsistent_levels", None
    return "complete", dict(symbol=symbol,side=side,entry_low=low,entry_high=high,stop=stop,target=target)


async def member_room(client, name):
    if name not in ROOMS:
        raise ValueError("Sala sconosciuta")
    db = await pool()
    async with db:
        peer = await db.fetchval("SELECT peer FROM link_rooms WHERE name=$1", name)
    async for dialog in client.iter_dialogs():
        if dialog.id != peer:
            continue
        ch = dialog.entity
        if isinstance(ch, types.Channel) and ch.broadcast and not ch.left and normalize(ch.title) == f"{name} X TRADEX":
            await client(functions.channels.GetParticipantRequest(ch, "me"))
            return ch, dialog.dialog.top_message
    raise ValueError("Sala verificata non disponibile")


async def visible_history(client, channel, tip):
    """Page newest to oldest up to a fixed ceiling and retry the same page on flood wait."""
    offset = tip + 1
    while tip:
        try:
            page = await client(functions.messages.GetHistoryRequest(
                channel, offset, None, 0, 100, tip+1, 0, 0))
        except errors.FloodWaitError as exc:
            await asyncio.sleep(exc.seconds + 1)
            continue
        if not page.messages:
            break
        last = offset
        for message in page.messages:
            if not (0 < message.id < last):
                raise RuntimeError("Ordine cronologia inatteso")
            last = message.id
            yield message
        offset = last
        await asyncio.sleep(1)


async def study_history(client, name, *, equity=False):
    from .price_audit import evaluate
    from .tick_replay import evaluate_ticks
    channel, tip = await member_room(client, name)
    counts = Counter()
    cases = []
    by_symbol = Counter()
    edit_delays = Counter()
    total = edited = 0
    first = latest = None
    async for post in visible_history(client, channel, tip):
        total += 1
        stamp = getattr(post, "date", None)
        if stamp:
            first = min(first,stamp) if first else stamp
            latest = max(latest,stamp) if latest else stamp
        if not isinstance(post, types.Message) or not post.post or post.peer_id != types.PeerChannel(channel.id):
            counts["service_or_other"] += 1
        elif post.reply_to or post.fwd_from:
            counts["reply_or_forward"] += 1
        elif not post.message:
            counts["no_text"] += 1
        else:
            reason, case = parse_opening(post.message)
            counts[reason] += 1
            if case:
                case.update(published=post.date, edited=post.edit_date)
                edited += int(post.edit_date is not None)
                if post.edit_date is not None:
                    delay = (post.edit_date - post.date).total_seconds()
                    label = ("under_1m" if delay < 60 else "1m_to_under_15m" if delay < 900
                             else "15m_to_under_24h" if delay < 86400 else "24h_or_later")
                    edit_delays[label] += 1
                cases.append(case)
                by_symbol[case["symbol"]] += 1
    if equity:
        return dict(room=name, ticks=await evaluate_ticks(name, cases, include_trades=True))
    return dict(room=name, observed=datetime.now(timezone.utc).isoformat(), messages=total,
                first=first.isoformat() if first else None, latest=latest.isoformat() if latest else None,
                classifications=dict(counts), candidates=len(cases), edited=edited,
                edit_delays=dict(edit_delays), by_symbol=dict(by_symbol),
                market=await evaluate(name,cases), ticks=await evaluate_ticks(name,cases))

