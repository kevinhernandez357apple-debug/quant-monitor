"""Member-visible research history. Raw texts and media references stay in private storage."""

import asyncio
import hashlib
import json
import os
from datetime import datetime, timezone

from telethon import types
from quant_monitor.common import STATE, credentials, initialize, personal
from quant_monitor.history_study import member_room, visible_history
from quant_monitor.sources import ROOMS

ROOT = STATE / "tradex-02"


def now():
    return datetime.now(timezone.utc).isoformat()


def row(message, observed):
    def iso(x):
        return x.isoformat() if x else None

    media = getattr(message, "photo", None) or getattr(message, "document", None)
    reply = getattr(message, "reply_to", None)
    return dict(
        id=message.id,
        date=iso(getattr(message, "date", None)),
        edit=iso(getattr(message, "edit_date", None)),
        text=getattr(message, "message", "") or "",
        reply=getattr(reply, "reply_to_msg_id", None),
        cross_reply=bool(getattr(reply, "reply_to_peer_id", None)),
        forward=bool(getattr(message, "fwd_from", None)),
        post=isinstance(message, types.Message) and bool(message.post),
        pinned=bool(getattr(message, "pinned", False)),
        media=type(message.media).__name__ if getattr(message, "media", None) else None,
        media_id=getattr(media, "id", None),
        group=getattr(message, "grouped_id", None),
        observed=observed,
    )


async def collect():
    initialize()
    dest = ROOT / "storico"
    dest.mkdir(mode=0o700, parents=True, exist_ok=True)
    client = personal(credentials(), receive_updates=False)
    await client.connect()
    try:
        for name in ROOMS:
            path = dest / (name + ".jsonl")
            if path.exists():
                continue
            channel, tip = await member_room(client, name)
            tmp = path.with_suffix(".partial")
            count = 0
            with tmp.open("w") as stream:
                async for msg in visible_history(client, channel, tip):
                    data = row(msg, now())
                    stream.write(json.dumps(data, ensure_ascii=False) + "\n")
                    count += 1
            os.replace(tmp, path)
            print(
                name, count, hashlib.sha256(path.read_bytes()).hexdigest(), flush=True
            )
    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(collect())
