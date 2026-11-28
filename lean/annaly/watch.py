"""Rileva nuove versioni con la sessione autorizzata. Database privato append-only."""

import asyncio
import hashlib
import json
import sqlite3
import tempfile
import time
from datetime import datetime, timedelta, timezone

from telethon import errors

from quant_monitor.common import credentials, initialize, personal

from .census import ROOT, active, record


def fingerprint(row):
    fields = (
        "edited",
        "text",
        "reply",
        "quote",
        "grouped",
        "media",
        "bytes",
        "media_id",
    )
    fields = {k: row.get(k) for k in fields}
    return hashlib.sha256(
        json.dumps(fields, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


def save(db, row):
    prior = db.execute(
        "SELECT hash FROM versions WHERE post_id=? ORDER BY seq DESC LIMIT 1",
        (row["id"],),
    ).fetchone()
    key = fingerprint(row)
    if prior and prior[0] == key:
        return False
    db.execute(
        "INSERT INTO versions(post_id, observed, hash, payload) VALUES (?, ?, ?, ?)",
        (row["id"], row["observed"], key, json.dumps(row, ensure_ascii=False)),
    )
    return True


async def observe():
    initialize()
    lock = json.loads((ROOT / "census-prereg.json").read_text())
    db = sqlite3.connect(ROOT / "new-observations.sqlite3", timeout=20)
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS versions(seq INTEGER PRIMARY KEY, post_id INTEGER NOT NULL, observed TEXT NOT NULL,
      hash TEXT NOT NULL,payload TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS version_post ON versions(post_id,seq);
    CREATE TABLE IF NOT EXISTS runs(utc TEXT NOT NULL, inspected INTEGER NOT NULL, changed INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS limits(wait_until REAL NOT NULL);
    """)
    cooldown = db.execute("SELECT MAX(wait_until) FROM limits").fetchone()[0] or 0
    if time.time() < cooldown:
        db.close()
        return
    c = personal(credentials(), receive_updates=False)
    await c.connect()
    try:
        channel = await active(c)
        if not db.execute("SELECT 1 FROM versions LIMIT 1").fetchone():
            with db:
                for row in map(json.loads, (ROOT / "posts.jsonl").open()):
                    save(db, row)
        floor = max(
            lock["last_id"],
            db.execute("SELECT MAX(post_id) FROM versions").fetchone()[0],
        )
        # Recover all newly added posts after downtime; also revisit 72h of history for edits.
        when = datetime.now(timezone.utc)
        since = when - timedelta(hours=72)
        n = added = 0
        with db:
            async for m in c.iter_messages(channel, wait_time=1):
                if m.id <= floor and m.date < since:
                    break
                n += 1
                row = record(m)
                attachment = getattr(m, "photo", None) or getattr(m, "document", None)
                # Historical archive did not include media identity. Store future changes from first watch.
                if m.id > lock["last_id"]:
                    row["media_id"] = getattr(attachment, "id", None)
                if save(db, row):
                    if m.id > lock["last_id"] and attachment:
                        folder = ROOT / "prospective-media"
                        folder.mkdir(mode=0o700, exist_ok=True)
                        target = folder / f"{m.id}-{attachment.id}.bin"
                        if not target.exists():
                            with tempfile.NamedTemporaryFile(
                                dir=folder, delete=False
                            ) as out:
                                tmp = type(folder)(out.name)
                                try:
                                    await c.download_media(m, file=out)
                                    out.flush()
                                    if not out.tell():
                                        raise IOError("Allegato prospettico vuoto")
                                    tmp.replace(target)
                                finally:
                                    tmp.unlink(missing_ok=True)
                    added += 1
            db.execute("INSERT INTO runs VALUES(?,?,?)", (when.isoformat(), n, added))
        print(f"Controllo completato. Messaggi letti {n}, nuove versioni {added}.")
    except errors.FloodWaitError as exc:
        with db:
            db.execute("INSERT INTO limits VALUES(?)", (time.time() + exc.seconds + 1,))
        print("Attesa Telegram registrata.")
    finally:
        await c.disconnect()
        db.close()


if __name__ == "__main__":
    asyncio.run(observe())
