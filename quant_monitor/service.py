import asyncio
from datetime import datetime, timezone
import time
import aiohttp
from telethon import events, errors, functions, types, utils
from .common import Bot, BotError, COMMANDS, LIVE_OK, bot_identity, credentials, personal, pool, run
from .policy import Item, allowed_message, bot_content, media_of
from .store import ingest, recover_source

UTC = timezone.utc


def input_peer(source):
    if source["peer"] > 0:
        return types.InputPeerUser(source["peer"], source["access_hash"])
    return types.InputPeerChannel(-source["peer"] - 10**12, source["access_hash"])


def private_command(update, owner):
    msg = update.get("message", {})
    chat, sender = msg.get("chat", {}), msg.get("from", {})
    if chat.get("type") == "private" and chat.get("id") == owner and sender.get("id") == owner:
        return msg.get("text", "").split("@")[0].strip().lstrip("/") if msg.get("text","").startswith("/") else ""


class Monitor:
    def __init__(self, db, client, bot, owner, bot_id):
        self.db, self.client, self.bot = db, client, bot
        self.owner, self.bot_id = owner, bot_id
        self.sources = {}
        self.link_rooms = set()
        self.wake = {kind: asyncio.Event() for kind in ("text","media","room")}
        self.flood_until = 0.
        self.last_rpc = None
        self.last_poll = None

    async def error(self, component, exc, peer=None):
        name = type(exc).__name__
        if isinstance(exc, errors.FloodWaitError):
            self.flood_until = max(self.flood_until, time.monotonic()+exc.seconds+1)
        print(component, name, flush=True)
        await self.db.execute("INSERT INTO errors(component,category,peer) VALUES($1,$2,$3)", component, name, peer)

    async def current_entity(self, source):
        if time.monotonic() < self.flood_until:
            raise Deferred()
        peer = input_peer(source)
        if isinstance(peer, types.InputPeerUser):
            if peer.user_id in {self.owner, self.bot_id}:
                return None
            full = await self.client(functions.users.GetFullUserRequest(peer))
            self.last_rpc = datetime.now(UTC)
            if full.full_user.noforwards_my_enabled or full.full_user.noforwards_peer_enabled:
                return None
            return next((u for u in full.users if isinstance(u, types.User) and u.id == peer.user_id
                         and u.bot and not u.deleted), None)
        entity = await self.client.get_entity(peer)
        self.last_rpc = datetime.now(UTC)
        if not entity.broadcast or entity.left or entity.noforwards or entity.id != input_peer(source).channel_id:
            return None
        return entity

    async def process(self, source, m, origin, received=None, entity=None):
        received = received or datetime.now(UTC)
        if not allowed_message(m, source, self.owner, self.bot_id):
            return
        entity = entity or await self.current_entity(source)
        if not entity:
            return
        # Source link is emitted only if the public username still belongs to this channel.
        is_bot_chat = source["peer"] > 0
        title = utils.get_display_name(entity) if is_bot_chat else entity.title
        source = dict(source, handle=entity.username, title=title)
        body, exact = bot_content(m) if is_bot_chat else (m.raw_text or "", True)
        media = media_of(m, source["media"] and exact)
        if not media and not body:
            if not is_bot_chat:
                return
            body, exact = "[Messaggio senza testo. Apri la chat TradeX per visualizzarlo.]", False
        item = Item(source["peer"], m.id, m.date, m.edit_date or m.date, received, body,
                    bool(m.edit_date), media, exact)
        if await ingest(self.db, source, item, origin):
            for wake in self.wake.values():
                wake.set()

    async def live(self, event):
        source = self.sources.get(event.chat_id)
        if source:
            try:
                await self.process(source, event.message, "live", datetime.now(UTC))
            except Deferred:
                pass
            except Exception as exc:
                await self.error("evento", exc, event.chat_id)

    async def refresh(self):
        rows = await self.db.fetch("SELECT * FROM sources WHERE active")
        self.sources = {row["peer"]:row for row in rows}
        self.link_rooms = {r["peer"] for r in await self.db.fetch("SELECT peer FROM link_rooms")}

    async def room_event(self, event):
        peer = event.chat_id
        if peer not in self.link_rooms:
            return
        post = event.message
        if not post.post or post.out or not isinstance(post, types.Message) or post.id < 1:
            return
        try:
            async with self.db.acquire() as con, con.transaction():
                since = await con.fetchval("SELECT room_links_since FROM settings FOR SHARE")
                floor = await con.fetchval("UPDATE link_rooms SET latest=greatest(latest,$2) WHERE peer=$1 RETURNING alert_floor",peer,post.id)
                if since is None or floor is None or post.id <= floor or post.date < since:
                    return
                await con.execute("""INSERT INTO room_alerts(peer,msg,published) VALUES($1,$2,$3)
                    ON CONFLICT(peer,msg) DO NOTHING""",peer,post.id,post.date)
            self.wake["room"].set()
        except Exception as exc:
            await self.error("evento_sale",exc,peer)

    async def registrations(self):
        import json
        from types import SimpleNamespace
        from .sources import resolve
        while True:
            pending = await self.db.fetch("SELECT * FROM source_requests WHERE result IS NULL ORDER BY id LIMIT 5")
            for row in pending:
                try:
                    result = await resolve(self.client,self.db,SimpleNamespace(**json.loads(row["options"])))
                except errors.FloodWaitError as exc:
                    await self.error("sorgenti",exc)
                    await asyncio.sleep(exc.seconds+1)
                    break
                except Exception as exc:
                    await self.error("sorgenti",exc)
                    result = "Registrazione interrotta · "+type(exc).__name__
                await self.db.execute("UPDATE source_requests SET result=$2 WHERE id=$1",row["id"],result)
                await self.refresh()
            await asyncio.sleep(3)

    async def recover(self):
        while True:
            await self.refresh()
            for source in list(self.sources.values()):
                try:
                    entity = await self.current_entity(source)
                    if entity:
                        async def process(s, m, origin):
                            await self.process(s, m, origin, entity=entity)
                        await recover_source(self.client, self.db, source, input_peer(source), process)
                except Deferred:
                    break
                except Exception as exc:
                    await self.error("recupero", exc, source["peer"])
            self.last_poll = datetime.now(UTC)
            await asyncio.sleep(30)

    async def message_for_delivery(self, row):
        source = self.sources.get(row["peer"])
        if not source or not await self.db.fetchval("SELECT active FROM sources WHERE peer=$1", row["peer"]):
            return None
        if not await self.current_entity(source):
            return None
        m = await self.client.get_messages(input_peer(source), ids=row["msg"])
        if not m or not allowed_message(m, source, self.owner, self.bot_id):
            return None
        return m

    async def deliver_one(self, kind="text"):
        # Exactly one process holds the service advisory lock. Persist uncertain sends
        # before any network write and never replay them automatically after a crash.
        if kind == "room":
            row = await self.db.fetchrow("""SELECT n.*,r.name FROM room_alerts n
                JOIN link_rooms r USING(peer) CROSS JOIN settings s
                WHERE n.status='pending' AND n.due<=now() AND NOT s.paused
                AND n.published>=s.room_links_since AND coalesce(s.bot_after,now())<=now()
                ORDER BY n.id LIMIT 1""")
            if row is None:
                return False
            return await self.send_queued(row, room=True)
        row = await self.db.fetchrow("""SELECT n.*,r.peer,r.msg,a.telegram_id AS media_id,a.name
           FROM notifications n JOIN revisions r ON r.id=n.revision LEFT JOIN attachments a ON a.revision=r.id
           WHERE n.kind=$1 AND n.status='pending' AND n.due<=now() AND NOT (SELECT paused FROM settings)
           AND coalesce((SELECT bot_after FROM settings),now())<=now()
           AND NOT EXISTS (SELECT 1 FROM notifications prev WHERE prev.revision=n.revision
             AND prev.part<n.part AND prev.status NOT IN ('sent','skipped'))
           ORDER BY n.id LIMIT 1""", kind)
        if not row:
            return False
        upload = None
        try:
            m = await self.message_for_delivery(row)
            if m and row["kind"] == "media":
                media = media_of(m, self.sources[row["peer"]]["media"])
                if not media or media.telegram_id != row["media_id"]:
                    m = None
                else:
                    data = await self.db.fetchval("SELECT payload FROM attachments WHERE revision=$1", row["revision"])
                    if data is None:
                        data = await self.client.download_media(m, file=bytes)
                        if data:
                            await self.db.execute("UPDATE attachments SET payload=$2,size_bytes=$3 WHERE revision=$1",
                                                  row["revision"],data,len(data))
                    if data:
                        upload = (media.name, data)
                    else:
                        m = None
            if not m:
                await self.db.execute("UPDATE notifications SET status='skipped',error='source_or_content_unavailable' WHERE id=$1", row["id"])
                return True
        except Deferred:
            await asyncio.sleep(1)
            return False
        except Exception as exc:
            await self.error("verifica_consegna", exc, row["peer"])
            await self.db.execute("""UPDATE notifications SET due=now()+make_interval(secs=>$2), attempts=attempts+1,
                error=$3 WHERE id=$1""", row["id"], float(min(300, 2**min(row["attempts"]+1,8))),type(exc).__name__)
            return True
        return await self.send_queued(row, upload=upload)

    async def send_queued(self, row, upload=None, room=False):
        table = "room_alerts" if room else "notifications"
        enabled = "AND published >= (SELECT room_links_since FROM settings)" if room else ""
        claimed = await self.db.fetchval(f"""UPDATE {table} SET status='sending',attempts=attempts+1
            WHERE id=$1 AND status='pending' AND NOT (SELECT paused FROM settings) {enabled} RETURNING id""", row["id"])
        if not claimed:
            return False
        try:
            if room:
                url = room_post_url(row["peer"], row["msg"])
                result = await self.bot.call("sendMessage", chat_id=self.owner, text=row["name"],
                    protect_content=True, link_preview_options={"is_disabled":True},
                    reply_markup={"inline_keyboard":[[{"text":"Apri il post","url":url}]]})
            elif upload:
                result = await self.bot.call("sendDocument", chat_id=self.owner, protect_content="true",upload=upload)
            else:
                result = await self.bot.call("sendMessage", chat_id=self.owner,text=row["body"],protect_content=True,
                                             link_preview_options={"is_disabled":True})
        except BotError as exc:
            if exc.code == -1:
                state = "pending"
                backoff = float(min(300,2**min(8,row["attempts"]+1)))
                await self.db.execute(f"UPDATE {table} SET due=now()+make_interval(secs=>$2) WHERE id=$1",
                                      row["id"],backoff)
            elif exc.code == 429:
                await self.db.execute("""UPDATE settings SET bot_after=now()+make_interval(secs=>$1)""",float(max(1,exc.wait)))
                state = "pending"
            else:
                state = "uncertain" if exc.code == 0 or exc.code >= 500 else "failed"
            await self.db.execute(f"UPDATE {table} SET status=$2,error=$3 WHERE id=$1",row["id"],state,str(exc))
            await self.db.execute("INSERT INTO errors(component,category,notification) VALUES($1,$2,$3)",
                                  "consegna_sale" if room else "consegna",str(exc),row["id"])
            return True
        await self.db.execute(f"""UPDATE {table} SET status='sent',telegram_id=$2,delivered=clock_timestamp(),error=NULL
            WHERE id=$1""", row["id"], result["message_id"])
        return True

    async def delivery(self, kind="text"):
        while True:
            self.wake[kind].clear()
            if not await self.deliver_one(kind):
                try:
                    await asyncio.wait_for(self.wake[kind].wait(), timeout=1.)
                except TimeoutError:
                    pass

    async def answer(self, command):
        db = self.db
        if command == "sale":
            rooms = await db.fetch("SELECT name,peer,latest FROM link_rooms ORDER BY name")
            state = await db.fetchval("SELECT room_links_since IS NOT NULL FROM settings")
            links = [f"{r['name']} · {room_post_url(r['peer'],r['latest'])}" for r in rooms]
            switch = "Avvisi attivi · /avvisi_off per fermarli." if state else "Avvisi spenti · /avvisi_on per i nuovi post."
            return "\n".join([*links, "", switch]) if rooms else "Nessuna sala verificata."
        if command == "avvisi_on":
            if not self.link_rooms:
                return "Nessuna sala verificata."
            async with db.acquire() as con, con.transaction():
                changed = await con.fetchval("""UPDATE settings SET room_links_since=date_trunc('second',clock_timestamp())
                    WHERE room_links_since IS NULL RETURNING true""")
                if changed:
                    await con.execute("UPDATE link_rooms SET alert_floor=latest")
            return "Avvisi sale attivi. Ogni nuovo post ha un pulsante per aprire l’originale. /avvisi_off per fermarli."
        if command == "avvisi_off":
            async with db.acquire() as con, con.transaction():
                await con.execute("UPDATE settings SET room_links_since=NULL")
                await con.execute("UPDATE room_alerts SET status='skipped' WHERE status='pending'")
            return "Avvisi sale spenti. /sale mostra gli ultimi collegamenti."
        if command in ("pause","resume"):
            await db.execute("UPDATE settings SET paused=$1", command=="pause")
            for wake in self.wake.values():
                wake.set()
            return "Notifiche sospese. Acquisizione attiva." if command=="pause" else "Consegna della coda riattivata."
        if command == "start":
            return "Quant Monitor attivo per il tuo account. /help mostra i comandi."
        if command == "channels":
            return "\n".join(f"{r['title']} · {r['peer']}" for r in self.sources.values()) or "Nessuna sorgente attiva."
        if command == "latest":
            rows = await db.fetch("""SELECT s.title,r.body FROM
                (SELECT DISTINCT ON (peer,msg) * FROM revisions ORDER BY peer,msg,id DESC) r
                JOIN sources s ON s.peer=r.peer AND s.active JOIN signals g ON g.revision=r.id
                ORDER BY r.received DESC,r.id DESC LIMIT 5""")
            return "\n\n".join(f"{r['title']} · {r['body'][:430]}" for r in rows) or "Nessun segnale acquisito."
        if command == "stats":
            n = await db.fetchval("SELECT count(*) FROM messages")
            r = await db.fetchval("SELECT count(*) FROM revisions WHERE is_edit")
            counts = await db.fetch("SELECT status,count(*) n FROM notifications GROUP BY status ORDER BY status")
            return f"Messaggi {n} · revisioni modificate {r}\n" + "\n".join(f"{x['status']} {x['n']}" for x in counts)
        if command == "latency":
            rows = await db.fetch("""SELECT origin,count(*) AS n,count(total_s) AS sent,
                percentile_cont(.5) WITHIN GROUP(ORDER BY acquisition_s) acq,
                percentile_cont(.95) WITHIN GROUP(ORDER BY total_s) total FROM latency GROUP BY origin""")
            return "\n".join(f"{r['origin']} · n={r['n']} · acquisizione p50 {r['acq']:.3f} s · "
                            + (f"totale p95 {r['total']:.3f} s ({r['sent']} consegne)" if r["sent"] else "in attesa di consegna")
                            for r in rows) or "Nessun campione disponibile."
        if command in ("status","health"):
            paused = await db.fetchval("SELECT paused FROM settings")
            failed = await db.fetchval("SELECT count(*) FROM notifications WHERE status IN ('failed','uncertain','sending')")
            room_state = await db.fetchrow("""SELECT room_links_since IS NOT NULL AS enabled,
                (SELECT count(*) FROM room_alerts WHERE status IN ('failed','uncertain','sending')) AS failed FROM settings""")
            if command == "health":
                try:
                    await asyncio.wait_for(self.client(functions.updates.GetStateRequest()),5)
                    self.last_rpc = datetime.now(UTC)
                except Exception as exc:
                    await self.error("health",exc)
                    return "PostgreSQL OK · MTProto non risponde alla verifica."
            return (f"PostgreSQL OK · MTProto {'connesso' if self.client.is_connected() else 'disconnesso'}"
                    f"\nNotifiche {'in pausa' if paused else 'attive'} · sorgenti {len(self.sources)}"
                    f"\nAvvisi sale {'attivi' if room_state['enabled'] else 'spenti'}"
                    f"\nControlli consegna aperti {failed+room_state['failed']} · ultimo ciclo {self.last_poll or 'in attesa'}"
                    f"\nUltima risposta MTProto {self.last_rpc or 'in attesa'}")
        return "\n".join(f"/{key} — {value}" for key,value in COMMANDS.items())

    async def commands(self):
        offset = await self.db.fetchval("SELECT bot_offset FROM settings")
        while True:
            try:
                updates = await self.bot.call("getUpdates",offset=offset,timeout=25,allowed_updates=["message"])
                for update in updates:
                    cmd = private_command(update,self.owner)
                    if cmd:
                        answer = await self.answer(cmd)
                        await self.bot.call("sendMessage",chat_id=self.owner,text=answer[:3900],protect_content=True,
                                            link_preview_options={"is_disabled":True})
                        await self.db.execute("UPDATE settings SET last_owner_command=$1,command_delivered=clock_timestamp()",cmd)
                    offset = update["update_id"]+1
                    await self.db.execute("UPDATE settings SET bot_offset=$1",offset)
            except BotError as exc:
                await self.error("comandi",exc)
                await asyncio.sleep(max(3,exc.wait))


class Deferred(Exception):
    pass


def room_post_url(peer, msg):
    return f"https://t.me/c/{-peer - 10**12}/{msg}"


async def serve():
    import json
    data = credentials()
    if json.loads(LIVE_OK.read_text())["identities"] != [data["owner"],data["bot_id"]]:
        raise RuntimeError("Collaudo richiesto")
    db = await pool()
    async with db, db.acquire() as lock, aiohttp.ClientSession() as http:
        if not await lock.fetchval("SELECT pg_try_advisory_lock(81511873)"):
            raise RuntimeError("Istanza già attiva")
        bot = Bot(http,data["token"])
        if bot_identity(await bot.call("getMe"))["id"] != data["bot_id"]:
            raise RuntimeError("Bot inatteso")
        await db.execute("UPDATE notifications SET status='uncertain',error='interrupted' WHERE status='sending'")
        await db.execute("UPDATE room_alerts SET status='uncertain',error='interrupted' WHERE status='sending'")
        client = personal(data,catch_up=True,sequential_updates=True)
        monitor = Monitor(db,client,bot,data["owner"],data["bot_id"])
        await monitor.refresh()
        from lean.annaly.arrival import attach
        attach(client,monitor.error)
        from lean.tradex_audit.arrival import attach as attach_room_research
        recover_research = await attach_room_research(client,monitor)
        client.add_event_handler(monitor.live,events.NewMessage(incoming=True))
        client.add_event_handler(monitor.live,events.MessageEdited(incoming=True))
        client.add_event_handler(monitor.room_event,events.NewMessage(incoming=True))
        try:
            await client.connect()
            me = await client.get_me()
            if not me or me.id != monitor.owner:
                raise RuntimeError("Sessione personale non valida")
            async with asyncio.TaskGroup() as group:
                if recover_research:
                    group.create_task(recover_research())
                for fn in (monitor.delivery,monitor.commands,monitor.recover,monitor.registrations):
                    group.create_task(fn())
                group.create_task(monitor.delivery("media"))
                group.create_task(monitor.delivery("room"))
                await client.disconnected
                raise ConnectionError("MTProto disconnesso")
        finally:
            await client.disconnect()


if __name__ == "__main__":
    run(serve())
