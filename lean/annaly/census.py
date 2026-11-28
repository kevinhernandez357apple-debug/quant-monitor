"""Censimento privato Annaly. Consulta il canale con i normali diritti dell'iscritto."""

import argparse
import asyncio
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from telethon import functions, types, utils

from quant_monitor.common import STATE, credentials, initialize, personal, private_json

ROOT = STATE / "annaly/TELEGRAM-ANNALY-01"
HANDLE = "annalymaster"
PEER = -1003900835877


def now():
    return datetime.now(timezone.utc).isoformat()


def stamp(t):
    return t.isoformat() if t else None


async def active(c):
    e = await c.get_entity(HANDLE)
    if (
        not isinstance(e, types.Channel)
        or e.left
        or utils.get_peer_id(e) != PEER
        or e.noforwards
    ):
        raise ValueError("Identità, iscrizione o disponibilità del canale cambiata")
    await c(functions.channels.GetParticipantRequest(e, "me"))
    return e


def record(m):
    header = m.reply_to
    kind = type(m.media).__name__ if getattr(m, "media", None) else None
    document = getattr(m, "document", None)
    return dict(
        id=m.id,
        link=f"https://t.me/{HANDLE}/{m.id}",
        published=stamp(m.date),
        edited=stamp(m.edit_date),
        observed=now(),
        text=m.raw_text or "",
        reply=getattr(header, "reply_to_msg_id", None),
        reply_peer=str(getattr(header, "reply_to_peer_id", None)),
        quote=getattr(header, "quote_text", None),
        grouped=getattr(m, "grouped_id", None),
        media=kind,
        mime=getattr(document, "mime_type", None),
        bytes=getattr(document, "size", None),
        forwarded=bool(getattr(m, "fwd_from", None)),
        comment_count=getattr(getattr(m, "replies", None), "replies", 0),
        service=isinstance(m, types.MessageService),
        action=type(getattr(m, "action", None)).__name__
        if isinstance(m, types.MessageService)
        else None,
    )


async def collect(c, root):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    e = await active(c)
    pf = root / "census-prereg.json"
    if not pf.exists():
        first = await c.get_messages(e, limit=1, reverse=True)
        last = await c.get_messages(e, limit=1)
        if not first or not last:
            raise ValueError("Cronologia vuota")
        doc = dict(
            utc=now(),
            period="Ogni post accessibile dal primo al massimo ID osservato inclusi",
            first_id=first[0].id,
            first_utc=stamp(first[0].date),
            last_id=last[0].id,
            last_utc=stamp(last[0].date),
            native_total=last.total,
            peer=PEER,
            username=HANDLE,
            channel_title=e.title,
        )
        private_json(pf, doc)
    rule = json.loads(pf.read_text())
    print(rule, flush=True)
    dest = root / "posts.jsonl"
    if dest.exists():
        return
    temp = dest.with_suffix(".partial")
    after = rule["first_id"] - 1
    if temp.exists():
        with temp.open("r+b") as f:
            while True:
                pos = f.tell()
                line = f.readline()
                if not line:
                    break
                if not line.endswith(b"\n"):
                    f.truncate(pos)
                    break
                after = json.loads(line)["id"]
    with temp.open("a", encoding="utf-8") as f:
        async for m in c.iter_messages(
            e, min_id=after, max_id=rule["last_id"] + 1, reverse=True, wait_time=1.0
        ):
            rec = record(m)
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
    os.replace(temp, dest)
    print(sum(1 for _ in dest.open()), "post censiti", flush=True)


async def main():
    initialize()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=ROOT)
    args = p.parse_args()
    c = personal(credentials(), receive_updates=False)
    await c.connect()
    try:
        if not await c.is_user_authorized():
            raise ValueError("Sessione non disponibile")
        await collect(c, args.root)
    finally:
        await c.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
