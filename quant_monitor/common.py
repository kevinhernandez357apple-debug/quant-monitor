import asyncio
import getpass
import json
import logging
import os
from pathlib import Path
import re
import sys
import subprocess

import aiohttp
import asyncpg
from telethon import TelegramClient
from telethon.sessions import SQLiteSession

CONFIG = Path.home() / ".config/quant-monitor"
STATE = Path.home() / ".local/share/quant-monitor"
CREDENTIALS = CONFIG / "telegram.json"
LIVE_OK = CONFIG / "live-check.json"
SCHEMA = Path(__file__).with_name("schema.sql")
COMMANDS = {
    "start": "Verifica accesso personale", "status": "Stato e connessione",
    "sale": "Apri gli ultimi post delle cinque sale",
    "avvisi_on": "Ricevi i link ai nuovi post delle sale",
    "avvisi_off": "Disattiva gli avvisi delle sale",
    "channels": "Sorgenti attive", "latest": "Ultimi segnali",
    "stats": "Acquisizioni e coda", "latency": "Latenze osservate",
    "health": "Database e servizi", "pause": "Sospendi le consegne",
    "resume": "Riprendi le consegne", "help": "Guida ai comandi",
}


def initialize():
    os.umask(0o077)
    for directory in (CONFIG, STATE):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Some third-party exceptions include requests, phone numbers or token URLs.
    logging.getLogger("telethon").setLevel(logging.CRITICAL)
    logging.getLogger("asyncio").setLevel(logging.CRITICAL)


def private_json(path, data):
    import tempfile
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as out:
        json.dump(data, out)
        out.flush()
        os.fsync(out.fileno())
    os.replace(out.name, path)


def credentials():
    if CREDENTIALS.stat().st_mode & 0o077:
        raise RuntimeError("Permessi credenziali")
    return json.loads(CREDENTIALS.read_text())


def personal(data, **kwargs):
    session = SQLiteSession(str(STATE / "personal"))
    session.save_entities = False
    return TelegramClient(session, data["api_id"], data["api_hash"], device_model="Quant Monitor Debian",
                          flood_sleep_threshold=0, **kwargs)


def db_options(database="quant_monitor"):
    return dict(database=database, host=f"/run/user/{os.getuid()}/quant-monitor-pg", port=55432)


def hidden(prompt):
    if sys.stdin.isatty():
        return getpass.getpass(prompt).strip()
    # The owner types directly in this app's local dialog. No process argument
    # or journal entry contains the response.
    reply = subprocess.run(["zenity","--entry","--hide-text","--title=Quant Monitor · Autorizzazione",
                            "--text="+prompt],capture_output=True,text=True)
    if reply.returncode:
        raise RuntimeError("Autorizzazione locale interrotta")
    return reply.stdout.strip()


def bot_identity(info):
    return info.get("user", info)


class BotError(Exception):
    def __init__(self, code, wait=0):
        self.code, self.wait = code, wait
        super().__init__(f"BotAPI_{code}")


class Bot:
    def __init__(self, session, token):
        if not re.fullmatch(r"\d+:[\w-]{25,}", token, re.ASCII):
            raise ValueError("Formato token")
        self.http, self._base = session, "https://api.telegram.org/bot" + token + "/"

    async def call(self, method, *, upload=None, **args):
        # Never log response descriptions, URLs or exceptions from the HTTP library.
        if upload:
            form = aiohttp.FormData()
            for k, v in args.items():
                form.add_field(k, str(v))
            name, data = upload
            form.add_field("document", data, filename=name)
            params = {"data": form}
        else:
            params = {"json": args}
        try:
            async with self.http.post(self._base + method, **params, allow_redirects=False,
                                      timeout=aiohttp.ClientTimeout(total=75)) as response:
                if response.status >= 500:
                    raise BotError(response.status)
                body = await response.json(content_type=None)
        except aiohttp.ClientConnectorError:
            raise BotError(-1) from None  # No connection established; safe to retry.
        except (aiohttp.ClientError, TimeoutError, ValueError):
            raise BotError(0) from None
        if not body.get("ok"):
            raise BotError(body.get("error_code", 0), body.get("parameters", {}).get("retry_after", 0))
        return body["result"]


async def pool(database="quant_monitor"):
    return await asyncpg.create_pool(**db_options(database), min_size=1, max_size=6)


def run(coro):
    initialize()
    try:
        asyncio.run(coro)
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as exc:
        # Even tracebacks of network exceptions may contain the full bot token.
        print("Operazione interrotta —", type(exc).__name__,
              f"(Bot API {exc.code})" if isinstance(exc, BotError) else "", file=sys.stderr)
        sys.exit(1)
