"""Enable a specific authorized broadcast after the personal transport test."""
import argparse
import asyncio
from datetime import datetime, timezone
import json
import re
import unicodedata
from telethon import functions, types, utils
from .common import credentials, pool, run


async def resolve(client, db, args):
    if getattr(args, "room_equity", None):
        from .history_study import study_history
        return json.dumps(await study_history(client, args.room_equity, equity=True))
    if getattr(args, "room_backtest", None):
        from .history_study import study_history
        return json.dumps(await study_history(client, args.room_backtest))
    if getattr(args, "room_market", None):
        return json.dumps(await room_counts(client, args.room_market, replies=True, market=True))
    if getattr(args, "room_replies", None):
        return json.dumps(await room_counts(client, args.room_replies, replies=True))
    if getattr(args, "room_counts", None):
        return json.dumps(await room_counts(client, args.room_counts))
    if getattr(args, "inspect_rooms", False) or getattr(args, "post_links", False):
        post_links = getattr(args, "post_links", False)
        rooms = await inspect_rooms(client, post_links)
        if post_links:
            await register_room_links(db, rooms)
        return json.dumps(rooms, ensure_ascii=False)
    bot_id = getattr(args, "bot_id", None)
    if bot_id is not None:
        data = credentials()
        if bot_id <= 0 or bot_id in (data["owner"], data["bot_id"]):
            raise ValueError("ID sorgente non valido")
        found = await client(functions.contacts.SearchRequest(q=args.source,limit=100))
        personal_ids = {utils.get_peer_id(p) for p in found.my_results}
        candidate = next((u for u in found.users if u.id == bot_id and u.bot and bot_id in personal_ids), None)
        if candidate is None:
            raise ValueError("Bot personale richiesto non trovato")
        entity = await client.get_entity(candidate)
        if not isinstance(entity, types.User) or not entity.bot or entity.deleted or entity.id != bot_id:
            raise ValueError("Identità del bot sorgente non valida")
        full = await client(functions.users.GetFullUserRequest(entity))
        if full.full_user.noforwards_my_enabled or full.full_user.noforwards_peer_enabled:
            raise ValueError("Chat con contenuti protetti")
    elif args.source.startswith("@"):
        entity = await client.get_entity(args.source)
    else:
        found = await client(functions.contacts.SearchRequest(q=args.source,limit=100))
        wanted = {utils.get_peer_id(p) for p in found.my_results}
        matches = [ch for ch in found.chats if utils.get_peer_id(ch) in wanted and
                   getattr(ch,"title",None)==args.source and getattr(ch,"broadcast",False)]
        if len(matches)!=1:
            raise ValueError("Nome canale ambiguo o assente")
        entity = await client.get_entity(matches[0])
    if bot_id is None:
        if not isinstance(entity,types.Channel) or not entity.broadcast or entity.left or entity.noforwards:
            raise ValueError("Serve un canale broadcast accessibile e condivisibile")
        await client(functions.channels.GetParticipantRequest(entity,"me"))
    title = utils.get_display_name(entity)
    if not args.rights:
        return f"Identificato {title} · {utils.get_peer_id(entity)}"
    async with db.acquire() as con, con.transaction():
        peer = utils.get_peer_id(entity)
        existing = await con.fetchrow("SELECT active FROM sources WHERE peer=$1 FOR UPDATE",peer)
        if existing and existing["active"]:
            return "Canale già attivo."
        after = getattr(args, "after_message", None)
        if after is None:
            tip = await client.get_messages(entity,limit=1)
            baseline = tip[0].id if tip else 0
        else:
            anchor = await client.get_messages(entity, ids=after)
            if not anchor or anchor.chat_id != peer or anchor.id != after:
                raise ValueError("Messaggio iniziale non trovato nella sorgente")
            baseline = anchor.id
        await con.execute("""INSERT INTO sources(peer,title,handle,access_hash,strategy,media,links,baseline)
            VALUES($1,$2,$3,$4,$5,$6,$7,$8) ON CONFLICT(peer) DO UPDATE SET active=true,
            title=excluded.title,handle=excluded.handle,access_hash=excluded.access_hash,strategy=excluded.strategy,
            media=excluded.media,links=excluded.links,baseline=excluded.baseline,activated_at=now()""",
                          peer,title,entity.username,entity.access_hash,args.strategy,args.media,args.links,baseline)
        await con.execute("""INSERT INTO checkpoints(peer,last_id) VALUES($1,$2) ON CONFLICT(peer)
            DO UPDATE SET last_id=excluded.last_id,checked_at=NULL""",peer,baseline)
        return f"Attivo dal prossimo messaggio · {title} · {peer}"


ROOMS = ("TITAN", "AURUM", "SNIPER", "APEX", "NINJA")


async def register_room_links(db, rooms):
    """Only accept private post links confirmed by Telegram for an unambiguous room."""
    for name in ROOMS:
        matches = [r for r in rooms.get(name, []) if r.get("link") and r["broadcast"]]
        if len(matches) != 1:
            continue
        room = matches[0]
        channel_id = -room["peer"] - 10**12
        match = re.fullmatch(rf"https://t\.me/c/{channel_id}/([1-9]\d*)", room["link"])
        if channel_id > 0 and match:
            await db.execute("""INSERT INTO link_rooms(peer,name,latest) VALUES($1,$2,$3)
                ON CONFLICT(peer) DO UPDATE SET latest=greatest(link_rooms.latest,excluded.latest)""",
                             room["peer"], name, int(match[1]))


async def room_counts(client, name, replies=False, market=False):
    """Read native search counts for a member's room. Store aggregate results only."""
    if name not in ROOMS:
        raise ValueError("Sala sconosciuta")
    async for dialog in client.iter_dialogs():
        ch = dialog.entity
        if not isinstance(ch, types.Channel) or ch.left or not ch.broadcast:
            continue
        if unicodedata.normalize("NFKC", ch.title).upper() != f"{name} X TRADEX":
            continue
        await client(functions.channels.GetParticipantRequest(ch, "me"))
        tip = dialog.dialog.top_message
        if replies:
            return await count_reply_links(client, ch, name, tip, market=market)
        earliest = next((m.date for m in (await client.get_messages(ch, limit=1, reverse=True))
                         if m.date), None)
        result = dict(room=name, observed=datetime.now(timezone.utc).isoformat(),
                      first=earliest.isoformat() if earliest else None,
                      latest=dialog.date.isoformat() if dialog.date else None, counts={}, inexact=[])
        for query in ("", "BUY", "SELL", "LONG", "SHORT", "ENTRY", "SL", "TP1",
                      "BUY SL", "SELL SL", "TP1 HIT", "SL HIT"):
            if query:
                page = await client(functions.messages.SearchRequest(
                    ch, query, types.InputMessagesFilterEmpty(), None, None, 0, 0, 1, tip+1, 0, 0))
            else:
                page = await client(functions.messages.GetHistoryRequest(ch, 0, None, 0, 1, tip+1, 0, 0))
            key = query or "history"
            result["counts"][key] = getattr(page, "count", len(page.messages))
            if getattr(page, "inexact", False):
                result["inexact"].append(key)
            await asyncio.sleep(1)
        return result
    raise ValueError("Sala non trovata tra le iscrizioni")


async def search_references(client, ch, query, tip, timestamps=None):
    """The native search matches posts. Retain only IDs and direct reply relationships in memory."""
    from telethon.errors import FloodWaitError
    refs = {}
    offset = 0
    while True:
        try:
            page = await client(functions.messages.SearchRequest(
                ch, query, types.InputMessagesFilterEmpty(), None, None, offset, 0, 100, tip+1, 0, 0))
        except FloodWaitError as exc:
            await asyncio.sleep(exc.seconds + 1)
            continue
        ids = []
        for post in page.messages:
            ids.append(post.id)
            if not isinstance(post, types.Message) or not post.post or post.peer_id != types.PeerChannel(ch.id):
                continue
            reply = post.reply_to
            parent = getattr(reply, "reply_to_msg_id", None)
            if reply and getattr(reply, "reply_to_peer_id", None) not in (None, post.peer_id):
                parent = -1  # A reply in a different peer cannot identify a local opening.
            refs[post.id] = parent
            if timestamps is not None:
                timestamps[post.id] = (post.date, post.edit_date)
        await asyncio.sleep(1)
        if not ids:
            return refs
        tail = min(ids)
        if offset and tail >= offset:
            raise ValueError("La ricerca Telegram non procede")
        offset = tail
        if len(ids) < 100 and not getattr(page, "inexact", False) and len(refs) >= getattr(page, "count", len(refs)):
            return refs


async def count_reply_links(client, ch, name, tip, market=False):
    groups = {
        "buy": ("BUY SL", "BUY STOP LOSS", "LONG SL", "LONG STOP LOSS"),
        "sell": ("SELL SL", "SELL STOP LOSS", "SHORT SL", "SHORT STOP LOSS"),
        "target": ("TP1 HIT", "TP1 raggiunto", "TP1 preso", "TP1 colpito"),
        "stop": ("SL HIT", "SL preso", "stop preso", "stop colpito", "STOP LOSS HIT"),
    }
    hits = {}
    timestamps = {}
    for label, queries in groups.items():
        refs = {}
        for query in queries:
            if market and label in ("buy", "sell"):
                refs.update(await search_references(client, ch, query, tip, timestamps))
            else:
                refs.update(await search_references(client, ch, query, tip))
        hits[label] = refs
    buys, sells = hits["buy"], hits["sell"]
    directional = buys | sells
    ambiguous = buys.keys() & sells.keys()
    updates = hits["target"].keys() | hits["stop"].keys()
    candidates = {i for i, parent in directional.items() if parent is None and i not in ambiguous and i not in updates}
    outcomes = {}
    for label in ("target", "stop"):
        outcomes[label] = {parent for i,parent in hits[label].items() if parent in candidates and i > parent}
    summary = dict(room=name, observed=datetime.now(timezone.utc).isoformat(),
                directional_posts=len(directional), candidates=len(candidates),
                buy_candidates=len(candidates & buys.keys()), sell_candidates=len(candidates & sells.keys()),
                target_posts=len(hits["target"]), stop_posts=len(hits["stop"]),
                target_linked=len(outcomes["target"]), stop_linked=len(outcomes["stop"]),
                both_linked=len(outcomes["target"] & outcomes["stop"]),
                no_link_found=len(candidates - outcomes["target"] - outcomes["stop"]))

    # A bare target label is common in both openings and updates. Only examine
    # its direct replies after identifying the openings independently.
    mentions = {}
    linked_candidates = set()
    for label in ("TP1", "TP2", "TP3"):
        refs = await search_references(client, ch, label, tip)
        parents = [parent for post, parent in refs.items() if parent in candidates and post > parent]
        unique_parents = set(parents)
        mentions[label] = {"replies": len(parents), "candidates": len(unique_parents)}
        linked_candidates.update(unique_parents)
        if label == "TP1":
            summary["tp1_additional_candidates"] = len(unique_parents - outcomes["target"])
    summary["tp_mentions"] = mentions
    summary["any_tp_mention_candidates"] = len(linked_candidates)
    if market:
        from .room_study import market_comparison
        instruments = {}
        if name == "TITAN":
            from .market import FX
            for symbol in FX:
                ids = set()
                for spelling in (symbol, symbol[:3] + "/" + symbol[3:]):
                    ids.update(await search_references(client, ch, spelling, tip))
                for msg in candidates & ids:
                    instruments.setdefault(msg, set()).add(symbol)
        else:
            instruments = {msg: {"XAUUSD"} for msg in candidates}
        summary["market"] = await market_comparison(name, candidates, buys, timestamps, instruments)
    return summary


async def inspect_rooms(client, post_links=False):
    """Private channels can be absent from contacts.search. Match channel titles in the dialog index."""
    rooms = {name: [] for name in ROOMS}
    async for dialog in client.iter_dialogs():
        ch = dialog.entity
        if not isinstance(ch, types.Channel) or ch.left:
            continue
        title = unicodedata.normalize("NFKC", ch.title).upper()
        for name in ROOMS:
            if not re.search(rf"\b{name}\b", title):
                continue
            await client(functions.channels.GetParticipantRequest(ch, "me"))
            room = dict(title=ch.title, peer=utils.get_peer_id(ch), broadcast=bool(ch.broadcast),
                        protected=bool(ch.noforwards))
            if post_links and ch.broadcast and title == f"{name} X TRADEX" and dialog.dialog.top_message:
                msg_id = dialog.dialog.top_message
                exported = await client(functions.channels.ExportMessageLinkRequest(ch, msg_id))
                expected = f"https://t.me/c/{ch.id}/{msg_id}"
                if exported.link == expected:
                    room["link"] = expected
            rooms[name].append(room)
    return rooms


async def register(args):
    import asyncio
    db = await pool()
    async with db:
        rid = await db.fetchval("INSERT INTO source_requests(options) VALUES($1) RETURNING id",
                                json.dumps(vars(args)))
        for _ in range(45):
            result = await db.fetchval("SELECT result FROM source_requests WHERE id=$1",rid)
            if result:
                print(result)
                return
            await asyncio.sleep(1)
        print(f"Richiesta {rid} registrata. In attesa del servizio.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", help="@username pubblico o titolo esatto del proprio canale privato")
    parser.add_argument("--inspect-rooms", action="store_true", help="Verifica iscrizione e protezione delle cinque sale TradeX")
    parser.add_argument("--post-links", action="store_true", help="Controlla il link Telegram all'ultimo post delle sale private")
    parser.add_argument("--room-counts", choices=ROOMS, help="Misura i risultati di ricerca nella cronologia della sala")
    parser.add_argument("--room-replies", choices=ROOMS, help="Conta le risposte collegate ai candidati di ingresso")
    parser.add_argument("--room-market", choices=ROOMS, help="Confronta la direzione dei candidati con i prezzi bid a 15 minuti")
    parser.add_argument("--room-backtest", choices=ROOMS, help="Simula ingresso, primo target e stop sulla cronologia visibile")
    parser.add_argument("--room-equity", choices=ROOMS, help="Ricostruisce le variazioni di saldo alla chiusura dei trade simulati sui tick")
    parser.add_argument("--bot-id",type=int,help="ID numerico del bot privato cercato per nome")
    parser.add_argument("--after-message",type=int,help="Inizia dopo questo messaggio della sorgente")
    parser.add_argument("--rights",action="store_true",help="Ho i diritti di archiviazione e invio al mio bot")
    parser.add_argument("--media",action="store_true",help="L'autorizzazione include gli allegati")
    parser.add_argument("--links",action="store_true",help="L'autorizzazione include i link pubblici ai post")
    parser.add_argument("--strategy",choices=["TITAN","SNIPER","KAIROS"])
    args = parser.parse_args()
    if not args.source and not any((args.inspect_rooms, args.post_links, args.room_counts,
                                    args.room_replies, args.room_market, args.room_backtest, args.room_equity)):
        parser.error("Specificare la sorgente o --inspect-rooms")
    run(register(args))
