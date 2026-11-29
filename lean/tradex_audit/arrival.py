"""Private event journal. The historical snapshot never serves as a live receipt."""

import asyncio
from contextlib import closing
import hashlib
import json
import sqlite3
from telethon import events
from .history import ROOT, now, row
from quant_monitor.sources import ROOMS


def record(file, room, data, kind, pts=None):
    payload = json.dumps(data, ensure_ascii=False)
    material = [
        data.get(k)
        for k in ("text", "edit", "media", "media_id", "reply", "forward", "pinned")
    ]
    digest = hashlib.sha256(
        json.dumps(material, ensure_ascii=False).encode()
    ).hexdigest()
    with closing(sqlite3.connect(file, timeout=20)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS revisions(seq INTEGER PRIMARY KEY,room TEXT,msg INTEGER,kind TEXT,pts INTEGER,received TEXT,hash TEXT,payload TEXT)"
        )
        db.execute("CREATE INDEX IF NOT EXISTS by_message ON revisions(room,msg,seq)")
        db.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS by_delivery ON revisions(room,msg,pts,hash) WHERE pts IS NOT NULL"
        )
        db.execute("BEGIN IMMEDIATE")
        prev = db.execute(
            "SELECT hash,received FROM revisions WHERE room=? AND msg=? ORDER BY seq DESC LIMIT 1",
            (room, data["id"]),
        ).fetchone()
        if prev and prev[0] == digest and (kind == "recovery" or pts is None):
            return False
        cursor = db.execute(
            "INSERT OR IGNORE INTO revisions(room,msg,kind,pts,received,hash,payload) VALUES(?,?,?,?,?,?,?)",
            (room, data["id"], kind, pts, data["observed"], digest, payload),
        )
        return cursor.rowcount == 1


def record_poll(file, started, status, observations):
    """A successful empty poll is distinguishable from an unobserved interval."""
    with closing(sqlite3.connect(file, timeout=20)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS coverage
                      (seq INTEGER PRIMARY KEY, started TEXT NOT NULL, ended TEXT NOT NULL,
                       status TEXT NOT NULL, rooms_json TEXT NOT NULL)""")
        db.execute(
            "INSERT INTO coverage(started,ended,status,rooms_json) VALUES(?,?,?,?)",
            (started, now(), status, json.dumps(observations, sort_keys=True)),
        )


async def attach(client, monitor):
    lookup = {
        x["peer"]: x["name"]
        for x in await monitor.db.fetch("SELECT peer,name FROM link_rooms")
        if x["name"] in ROOMS
    }
    if not lookup:
        return None
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    file = ROOT / "arrivi.sqlite3"

    async def push(event):
        received = now()
        if event.chat_id not in lookup:
            return
        try:
            data = row(event.message, received)
            if data["post"]:
                kind = (
                    "edit" if isinstance(event, events.MessageEdited.Event) else "new"
                )
                await asyncio.to_thread(
                    record,
                    file,
                    lookup[event.chat_id],
                    data,
                    kind,
                    getattr(event.original_update, "pts", None),
                )
        except Exception as exc:
            await monitor.error("trade_research_push", exc, event.chat_id)

    for event in (events.NewMessage, events.MessageEdited):
        client.add_event_handler(push, event(chats=list(lookup), incoming=True))

    async def recover():
        from telethon import errors

        await asyncio.to_thread(record_poll, file, now(), "receiver_started", {})
        while True:
            began = now()
            visits = {}
            try:
                async for dialog in client.iter_dialogs():
                    if dialog.id not in lookup:
                        continue
                    room = lookup[dialog.id]
                    count = 0
                    async for message in client.iter_messages(dialog.entity, limit=100):
                        data = row(message, now())
                        if data["post"]:
                            count += 1
                            await asyncio.to_thread(
                                record, file, lookup[dialog.id], data, "recovery"
                            )
                    visits[room] = count
                status = "complete" if len(visits) == len(lookup) else "incomplete"
                await asyncio.to_thread(record_poll, file, began, status, visits)
            except errors.FloodWaitError as exc:
                await asyncio.to_thread(record_poll, file, began, "flood_wait", visits)
                await asyncio.sleep(exc.seconds + 1)
            except Exception as exc:
                await asyncio.to_thread(record_poll, file, began, "error", visits)
                await monitor.error("trade_research_recovery", exc)
            await asyncio.sleep(300)

    return recover
