"""Record original deliveries and revisions only for the enrolled, shareable research channel."""

import asyncio
import json
import sqlite3
from contextlib import closing
import tempfile
from .census import PEER, ROOT, now, record
from .watch import fingerprint


def append(file, row, kind, pts):
    with closing(sqlite3.connect(file, timeout=10)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS arrivals(
         seq INTEGER PRIMARY KEY, post INTEGER NOT NULL, kind TEXT NOT NULL, pts INTEGER,
         received TEXT NOT NULL, hash TEXT NOT NULL, payload TEXT NOT NULL, UNIQUE(post,kind,pts,hash))""")
        db.execute(
            "INSERT OR IGNORE INTO arrivals(post,kind,pts,received,hash,payload) VALUES(?,?,?,?,?,?)",
            (
                row["id"],
                kind,
                pts,
                row["observed"],
                fingerprint(row),
                json.dumps(row, ensure_ascii=False),
            ),
        )


def attach(client, on_error):
    from telethon import events

    if not (ROOT / "census-prereg.json").is_file():
        return
    downloads = set()

    async def archive_medium(message, identity):
        directory = ROOT / "prospective-media"
        directory.mkdir(mode=0o700, exist_ok=True)
        dest = directory / f"{message.id}-{identity}.bin"
        if dest.exists():
            return
        try:
            with tempfile.NamedTemporaryFile(dir=directory, delete=False) as f:
                tmp = type(directory)(f.name)
                try:
                    await client.download_media(message, file=f)
                    if not f.tell():
                        raise IOError("Allegato vuoto")
                    f.flush()
                    tmp.replace(dest)
                finally:
                    tmp.unlink(missing_ok=True)
        except Exception as exc:
            await on_error("annaly-media", exc, PEER)

    async def receive(event):
        observed = now()
        try:
            chat = await event.get_chat()
            if (
                chat is None
                or getattr(chat, "left", True)
                or getattr(chat, "noforwards", False)
                or getattr(event.message, "noforwards", False)
            ):
                return
            row = record(event.message)
            row["observed"] = observed
            media = getattr(event.message, "photo", None) or getattr(
                event.message, "document", None
            )
            row["media_id"] = getattr(media, "id", None)
            kind = "edit" if isinstance(event, events.MessageEdited.Event) else "new"
            await asyncio.to_thread(
                append,
                ROOT / "push.sqlite3",
                row,
                kind,
                getattr(event.original_update, "pts", None),
            )
            if row["media_id"]:
                job = asyncio.create_task(
                    archive_medium(event.message, row["media_id"])
                )
                downloads.add(job)
                job.add_done_callback(downloads.discard)
        except Exception as exc:
            await on_error("annaly-receipt", exc, PEER)

    client.add_event_handler(receive, events.NewMessage(chats=[PEER], incoming=True))
    client.add_event_handler(receive, events.MessageEdited(chats=[PEER], incoming=True))
