"""Verifica privata dell'identità tramite elenco dialoghi e ricerca pubblica."""

import asyncio
import re
import unicodedata

from telethon import functions, types, utils

from quant_monitor.common import credentials, initialize, personal, private_json

from .census import PEER, ROOT


def normalized(s):
    return " ".join(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", s).lower()))


async def main():
    initialize()
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    client = personal(credentials(), receive_updates=False)
    await client.connect()
    matches = {}

    def register(channel, mode):
        if not isinstance(channel, types.Channel):
            return
        title = normalized(channel.title)
        if "annal" in title and ("fx" in title or "trade" in title):
            matches.setdefault(channel.id, (channel, set()))[1].add(mode)

    try:
        async for d in client.iter_dialogs():
            register(d.entity, "dialog")
        for term in ("trade fx with annaly", "trade fx with", "annaly"):
            res = await client(functions.contacts.SearchRequest(term, 100))
            own = {utils.get_peer_id(v) for v in res.my_results}
            for ch in res.chats:
                register(
                    ch, "my_search" if utils.get_peer_id(ch) in own else "global_search"
                )
        result = []
        for ch, orig in matches.values():
            full = (
                await client(functions.channels.GetFullChannelRequest(ch))
            ).full_chat
            result.append(
                dict(
                    title=ch.title,
                    username=ch.username,
                    peer=utils.get_peer_id(ch),
                    description=full.about or "",
                    origin=sorted(orig),
                    protected=bool(ch.noforwards),
                    left=bool(ch.left),
                    members=full.participants_count,
                )
            )
        private_json(ROOT / "identity-current.json", result)
        if sum(r["peer"] == PEER and "dialog" in r["origin"] for r in result) != 1:
            raise ValueError("Rivedere identificazione univoca del canale")
        print("Verifiche di identità completate.")
    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
