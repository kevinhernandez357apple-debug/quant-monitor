"""Interattivo solo per la nuova autorizzazione Telegram, senza leggere sessioni Desktop."""
import asyncio
import fcntl
import json
import re
import secrets
import subprocess
from contextlib import asynccontextmanager
from .check import telegram_probe
import aiohttp
from telethon import functions, types, utils
from telethon.errors import SessionPasswordNeededError
from .common import (Bot, COMMANDS, CREDENTIALS, CONFIG, LIVE_OK, STATE, bot_identity, credentials,
                     hidden, personal, pool, private_json, run)


@asynccontextmanager
async def onboarding_client(data):
    client = personal(data)
    await client.connect()
    try:
        if not await client.is_user_authorized():
            number = hidden("Numero Telegram con prefisso internazionale (nascosto): ")
            challenge = await client.send_code_request(number)
            code = hidden("Codice della nuova sessione Telegram (nascosto): ")
            try:
                await client.sign_in(number,code,phone_code_hash=challenge.phone_code_hash)
            except SessionPasswordNeededError:
                await client.sign_in(password=hidden("Password Telegram a due fattori (nascosta): "))
        yield client
    finally:
        await client.disconnect()


async def create_bot(client, data):
    father = await client.get_entity("BotFather")
    if not father.bot or not father.verified or father.username.lower() != "botfather":
        raise RuntimeError("Identità BotFather")
    if "candidate" not in data:
        data["candidate"] = "QuantMonitor_" + secrets.token_hex(5) + "_bot"
        private_json(CREDENTIALS,data)
    token_pattern = re.compile(r"\b(\d{5,18}:[A-Za-z0-9_-]{25,})")
    async with client.conversation(father,timeout=45) as conv:
        async def step(value):
            sent = await conv.send_message(value)
            return (await conv.get_response(sent)).raw_text or ""
        await step("/cancel")
        if data.get("submitted"):
            # Only request a token for the previous locally generated candidate.
            await step("/token")
            reply = await step("@"+data["candidate"])
            token = token_pattern.search(reply)
            if token:
                return token[1]
            await step("/cancel")
        question = await step("/newbot")
        if not re.search(r"name|nome",question,re.I):
            raise RuntimeError("BotFather richiede intervento sulla creazione")
        question = await step("Quant Monitor")
        if not re.search(r"username|nome utente",question,re.I):
            raise RuntimeError("Risposta BotFather inattesa")
        data["submitted"] = True
        private_json(CREDENTIALS,data)
        for _ in range(3):
            reply = await step(data["candidate"])
            token = token_pattern.search(reply)
            if token:
                return token[1]
            if not re.search(r"taken|occupato|already",reply,re.I):
                break
            data["candidate"] = "QuantMonitor_" + secrets.token_hex(5) + "_bot"
            private_json(CREDENTIALS,data)
    raise RuntimeError("Creazione non confermata da BotFather")


async def discover(client):
    # Telegram returns peer metadata for a specific search, without any chat history.
    result = await client(functions.contacts.SearchRequest(q="TradeX",limit=50))
    known = {utils.get_peer_id(p) for p in result.my_results}
    matches = []
    for entity in [*result.users, *result.chats]:
        title = utils.get_display_name(entity)
        user = getattr(entity,"username",None)
        peer = utils.get_peer_id(entity)
        if peer not in known or "tradex" not in (title+" "+(user or "")).replace(" ","").lower():
            continue
        if getattr(entity,"bot",False):
            kind = "bot privato"
        elif isinstance(entity,types.Channel) and entity.broadcast:
            kind = "canale broadcast"
        else:
            continue
        matches.append(dict(title=title,username=user,id=peer,kind=kind))
    private_json(CONFIG/"sorgenti-identificate.json",matches)
    for row in matches:
        print(row["title"],row["kind"],row["id"],"@"+row["username"] if row["username"] else "")
    if not matches:
        print("Nessuna corrispondenza TradeX tra i risultati personali.")


async def setup():
    from .common import initialize
    initialize()
    lock = (STATE/"setup.lock").open("a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if CREDENTIALS.exists():
        data = credentials()
    else:
        print("Autorizza l’applicazione personale da https://my.telegram.org/apps in Firefox.")
        print("Usa API development tools. Se richiesto, nome Quant Monitor, short name QuantMonitor, piattaforma Desktop.")
        api_id = int(hidden("api_id personale (nascosto): "))
        api_hash = hidden("api_hash personale (nascosto): ")
        if api_id <= 0 or not re.fullmatch(r"[a-fA-F0-9]{32}",api_hash):
            raise ValueError("Parametri API")
        data = dict(api_id=api_id,api_hash=api_hash)
        private_json(CREDENTIALS,data)
    if subprocess.run(["systemctl","--user","is-active","--quiet","quant-monitor.service"]).returncode == 0:
        print("Il servizio è già attivo. Per ripetere il collaudo arrestalo prima.")
        return
    async with onboarding_client(data) as client, aiohttp.ClientSession() as http:
        me = await client.get_me()
        if me.bot or data.get("owner",me.id) != me.id:
            raise RuntimeError("Account personale inatteso")
        data["owner"] = me.id
        private_json(CREDENTIALS,data)
        if not data.get("token"):
            print("Creazione di Quant Monitor tramite il bot ufficiale verificato…")
            data["token"] = await create_bot(client,data)
            private_json(CREDENTIALS,data)
        bot = Bot(http,data["token"])
        info = bot_identity(await bot.call("getMe"))
        if info["username"].lower() != data["candidate"].lower():
            raise RuntimeError("Identità del bot personale")
        data["bot_id"] = info["id"]
        private_json(CREDENTIALS,data)
        ownbot = await client.get_entity("@"+info["username"])
        if not ownbot.bot or ownbot.id != data["bot_id"]:
            raise RuntimeError("Peer del bot personale")
        await client.send_message(ownbot,"/start")
        await bot.call("setMyName",name="Quant Monitor")
        await bot.call("setMyDescription",description="Monitor personale dei messaggi TradeX autorizzati e dello stato di acquisizione.")
        await bot.call("setMyCommands",commands=[{"command":k,"description":v} for k,v in COMMANDS.items()],
                       scope={"type":"chat","chat_id":me.id})
        await discover(client)
        report = await telegram_probe(client,bot,data)
        await client.send_message(ownbot,"/status")
        private_json(LIVE_OK,report)
    subprocess.run(["systemctl","--user","start","quant-monitor.service"],check=True)
    db = await pool()
    async with db:
        for _ in range(45):
            if await db.fetchval("""SELECT coalesce(last_owner_command='status' AND
                  command_delivered >= $1::text::timestamptz,false) FROM settings""",report["checked"]):
                report["status_command_verified"] = True
                private_json(LIVE_OK,report)
                break
            await asyncio.sleep(1)
        else:
            raise RuntimeError("Risposta del servizio al comando status non confermata")
    print("Collaudo Telegram superato. Bot @"+data["candidate"]+". Servizio avviato.")


if __name__=="__main__":
    run(setup())
