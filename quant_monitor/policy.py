from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import re

from telethon.tl import types


@dataclass(frozen=True)
class Media:
    telegram_id: int
    kind: str
    name: str
    size: int | None
    mime: str


@dataclass(frozen=True)
class Item:
    peer: int
    msg: int
    published: datetime
    event_at: datetime
    received: datetime
    body: str
    edited: bool
    media: Media | None
    original_available: bool = True

    def fingerprint(self):
        key = [self.body, self.media.telegram_id if self.media else None]
        return hashlib.sha256(json.dumps(key).encode()).hexdigest()


PRIVATE = re.compile(
    r"password|passcode|passphrase|credenzial|codice\s+(?:monouso|di\s+(?:accesso|verifica|sicurezza))|"
    r"one.time|login\s*code|\b(?:otp|2fa|api[ _-]?(?:hash|key)|token|secret|mnemonic|seed phrase)\b|"
    r"\b\d{6,12}:[\w-]{25,}|^\s*\d{4,8}\s*$|"
    r"(?:https?://|www\.|tg://|t\.me/|telegram\.me/|[\w.+-]+@[\w.-]+\.[a-z]{2,}|"
    r"\b[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}(?:/|\?|\b))", re.I)
ENTITY_BLOCK = (types.MessageEntityTextUrl, types.MessageEntityUrl, types.MessageEntityEmail,
                types.MessageEntityPhone)


def allowed_message(message, source, owner, bot_id):
    if (message.chat_id != source["peer"] or message.id <= source["baseline"] or message.out
            or message.sender_id in {owner, bot_id} or getattr(message, "noforwards", False)
            or getattr(message, "ttl_period", None) or getattr(getattr(message, "media", None), "ttl_seconds", None)
            or getattr(message, "action", None)):
        return False
    if source["peer"] > 0:
        # Only a registered bot can be a private source. Copy text, never its keyboard.
        return message.sender_id == source["peer"]
    return (not getattr(message, "reply_markup", None) and not getattr(message, "fwd_from", None)
            and not PRIVATE.search(message.raw_text or "")
            and not any(isinstance(e, ENTITY_BLOCK) for e in message.entities or []))


PRIVATE_LINK = re.compile(
    r"(?:[a-z][a-z0-9+.-]*://|www\.|(?:[\w-]+\.)+[a-z]{2,}/)[^\s<>]+", re.I)
PRIVATE_NOTICE = "[Messaggio ricevuto. Dati riservati consultabili nella chat TradeX.]"


def bot_content(message):
    """Return plain text and whether the unmodified original can be kept."""
    raw = message.raw_text or ""
    text = PRIVATE_LINK.sub("[link omesso]", raw)
    contacts = (types.MessageEntityEmail, types.MessageEntityPhone)
    if PRIVATE.search(text) or any(isinstance(e, contacts) for e in message.entities or []):
        return PRIVATE_NOTICE, False
    return text, text == raw


def media_of(message, enabled):
    if not enabled or getattr(message.media, "ttl_seconds", None):
        return None
    doc = message.document
    if doc:
        name = message.file.name or f"allegato-{message.id}"
        # Check the stem separately so a plain extension is not treated as a URL.
        if "/" in name or "\\" in name or PRIVATE.search(name.rsplit(".", 1)[0]) or doc.size > 49_000_000:
            return None
        return Media(doc.id, "document", name[:180], doc.size, doc.mime_type)
    if message.photo:
        return Media(message.photo.id, "photo", f"foto-{message.id}.jpg", None, "image/jpeg")
    return None


def extract(body, default):
    match = re.search(r"\b(TITAN|SNIPER|KAIROS)\b", body, re.I)
    strategy = match[1].upper() if match else default
    fields = {}
    direction = re.search(r"\b(BUY|SELL)\b", body, re.I)
    if direction:
        fields["direction"] = direction[1].upper()
    asset = re.search(r"(?im)^\s*(?:asset|strumento|symbol)\s*[:=]\s*([a-z0-9./_-]+)", body)
    if asset:
        fields["asset"] = asset[1].upper()
    for key, label in (("entry", "entry(?: price)?"), ("sl", "stop loss|sl"), ("tp", "take profit|tp")):
        for found in re.finditer(rf"(?im)^\s*(?:{label})\s*(\d{{0,2}})\s*[:=]\s*(\d+(?:[.,]\d+)?)\s*$", body):
            fields[key + found[1]] = found[2]
    return strategy, fields


def chunks(text, limit=3900):
    # MTProto entities and Telegram length limits may use UTF-16 code units.
    part, used = [], 0
    for char in text:
        size = 2 if ord(char) > 0xFFFF else 1
        if used + size > limit:
            yield "".join(part)
            part, used = [], 0
        part.append(char)
        used += size
    if part:
        yield "".join(part)


def notification(source, item):
    return f"{source['title']}\n\n{item.body}" if item.body else source["title"]
