import json
from .policy import chunks, extract, notification


async def ingest(db, source, item, origin):
    if item.msg <= source["baseline"] or item.peer != source["peer"]:
        return False
    async with db.acquire() as con, con.transaction():
        # Serialize live, replay and poll writes for this message, including first insert.
        await con.execute("SELECT pg_advisory_xact_lock(hashtextextended($1,0))", f"{item.peer}/{item.msg}")
        if not await con.fetchval("SELECT active FROM sources WHERE peer=$1", item.peer):
            return False
        old = await con.fetchrow("""SELECT r.*, a.telegram_id AS media FROM revisions r
            LEFT JOIN attachments a ON a.revision=r.id WHERE peer=$1 AND msg=$2 ORDER BY id DESC LIMIT 1""",
                                 item.peer, item.msg)
        fp = item.fingerprint()
        if old and not item.edited and item.original_available:
            await con.execute("UPDATE messages SET original=$3 WHERE peer=$1 AND msg=$2 AND original IS NULL",
                              item.peer,item.msg,item.body)
        if old and (item.event_at < old["event_at"] or old["fingerprint"] == fp):
            return False
        await con.execute("""INSERT INTO messages VALUES ($1,$2,$3,$4,$5)
            ON CONFLICT(peer,msg) DO UPDATE SET original=coalesce(messages.original,excluded.original)""",
                          item.peer, item.msg, item.published, item.received, item.body if not item.edited and item.original_available else None)
        rid = await con.fetchval("""INSERT INTO revisions
            (peer,msg,event_at,received,body,fingerprint,is_edit,origin) VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
            ON CONFLICT DO NOTHING RETURNING id""", item.peer, item.msg, item.event_at, item.received,
                                 item.body, fp, item.edited, origin)
        if not rid:
            return False
        strategy, fields = extract(item.body, source["strategy"])
        if strategy or fields:
            await con.execute("INSERT INTO signals VALUES ($1,$2,$3)", rid, strategy, json.dumps(fields))
        media = item.media
        if media:
            await con.execute("INSERT INTO attachments(revision,telegram_id,kind,name,size_bytes,mime) VALUES ($1,$2,$3,$4,$5,$6)", rid,
                              media.telegram_id, media.kind, media.name, media.size, media.mime)
        text = notification(source, item)
        parts = [(rid, i, "text", body) for i, body in enumerate(chunks(text))]
        if media and (not old or old["media"] != media.telegram_id):
            parts.append((rid, len(parts), "media", ""))
        await con.executemany("INSERT INTO notifications(revision,part,kind,body) VALUES ($1,$2,$3,$4)", parts)
        return True


async def recover_source(client, db, source, peer, process):
    last = await db.fetchval("SELECT last_id FROM checkpoints WHERE peer=$1", source["peer"])
    async for m in client.iter_messages(peer, min_id=last, reverse=True, wait_time=1):
        await process(source, m, "recovery")
        # Live delivery never moves this contiguous scan position.
        await db.execute("UPDATE checkpoints SET last_id=greatest(last_id,$2) WHERE peer=$1", source["peer"], m.id)
    # Telegram history exposes only the latest version. Reconcile recently tracked IDs too.
    ids = await db.fetch("SELECT msg FROM messages WHERE peer=$1 ORDER BY msg DESC LIMIT 64", source["peer"])
    if ids:
        for m in await client.get_messages(peer, ids=[row["msg"] for row in ids]):
            if m:
                await process(source, m, "reconcile")
    await db.execute("UPDATE checkpoints SET checked_at=now() WHERE peer=$1", source["peer"])
