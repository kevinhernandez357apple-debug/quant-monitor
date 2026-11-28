import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import AsyncMock

from telethon import types
from quant_monitor.check import fixture_source, scratch
from quant_monitor.common import BotError
from quant_monitor.policy import Item, PRIVATE, allowed_message, chunks
from quant_monitor.service import Monitor, private_command
from quant_monitor.store import ingest, recover_source


class Rules(unittest.TestCase):
    def test_private_numeric_owner(self):
        def command(chat, sender, kind):
            return private_command({"message":{"chat":{"type":kind,"id":chat},"from":{"id":sender},"text":"/start"}},72)
        self.assertEqual(command(72,72,"private"),"start")
        for args in [(71,71,"private"),(72,71,"private"),(72,72,"group")]:
            self.assertIsNone(command(*args))

    def test_sensitive_and_loops(self):
        for text in ("123456","Codice di verifica 67890","apri https://example.com/abc",
                     "t.me/+abc","accesso: sito.it/reset","Password nuova","login code 12345"):
            self.assertTrue(PRIVATE.search(text),text)
        self.assertFalse(PRIVATE.search("BUY XAUUSD\nEntry: 2650"))
        m = Obj(chat_id=-2,id=4,out=False,sender_id=88,entities=[],raw_text="BUY")
        s = dict(peer=-2,baseline=3)
        self.assertTrue(allowed_message(m,s,7,8))
        for field,value in (("chat_id",5),("id",3),("out",True),("sender_id",8),("noforwards",True),
                            ("entities",[types.MessageEntityTextUrl(0,3,"tg://login")])):
            changed = Obj(**{**vars(m),field:value})
            self.assertFalse(allowed_message(changed,s,7,8),field)

    def test_utf16(self):
        text = "🟢"*3000+"fine"
        parts = list(chunks(text))
        self.assertEqual("".join(parts),text)
        self.assertTrue(all(len(p.encode("utf-16-le"))<=7800 for p in parts))


class Integration(unittest.IsolatedAsyncioTestCase):
    async def test_private_room_links_preview_enable_replay_pause_disable(self):
        peer = -1000000000123
        await self.db.execute("INSERT INTO link_rooms(peer,name,latest) VALUES($1,'SALA',10)",peer)
        await self.worker.refresh()
        self.assertIn("https://t.me/c/123/10", await self.worker.answer("sale"))
        def event(i):
            message = types.Message(id=i,peer_id=types.PeerChannel(123),date=datetime.now(timezone.utc),
                                    message="Contenuto estraneo alla notifica",post=True,noforwards=True)
            return Obj(chat_id=peer,message=message)
        await self.worker.room_event(event(11))
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM room_alerts"),0)
        await self.worker.answer("avvisi_on")
        await self.worker.room_event(event(11))
        await self.worker.room_event(event(12))
        await self.worker.room_event(event(12))
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM room_alerts"),1)
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM messages"),0)
        await self.worker.answer("pause")
        self.assertFalse(await self.worker.deliver_one("room"))
        await self.worker.answer("resume")
        self.assertTrue(await self.worker.deliver_one("room"))
        payload=self.bot.call.await_args.kwargs
        self.assertEqual(payload["chat_id"],self.worker.owner)
        self.assertEqual(payload["text"],"SALA")
        self.assertEqual(payload["reply_markup"]["inline_keyboard"][0][0]["url"],"https://t.me/c/123/12")
        await self.worker.room_event(event(13))
        await self.worker.answer("avvisi_off")
        await self.worker.room_event(event(14))
        self.assertFalse(await self.worker.deliver_one("room"))
        self.assertIn("https://t.me/c/123/14", await self.worker.answer("sale"))
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM room_alerts WHERE status='sent'"),1)

    async def asyncSetUp(self):
        self.scratch = scratch()
        self.db = await self.scratch.__aenter__()
        self.addAsyncCleanup(self.scratch.__aexit__,None,None,None)
        self.source = await fixture_source(self.db,-1000000000077)
        self.time = datetime.now(timezone.utc)
        self.bot = AsyncMock()
        self.bot.call.return_value = {"message_id":99}
        self.worker = Monitor(self.db,AsyncMock(),self.bot,77,88)
        self.worker.message_for_delivery = AsyncMock(return_value=True)

    def item(self, msg=11, body="SNIPER\nAsset: XAUUSD\nEntry: 2650", seconds=0):
        stamp = self.time+timedelta(seconds=seconds)
        return Item(self.source["peer"],msg,self.time,stamp,stamp,body,seconds>0,None)

    async def test_atomic_race_diff_restart_pause(self):
        first = self.item()
        result = await asyncio.gather(*(ingest(self.db,self.source,first,"live") for _ in range(6)))
        self.assertEqual(sum(result),1)
        edit = self.item(body="SNIPER\nEntry: 2651",seconds=1)
        self.assertTrue(await ingest(self.db,self.source,edit,"live"))
        self.assertFalse(await ingest(self.db,self.source,first,"reconcile"))
        self.assertEqual(await self.db.fetchval("SELECT original FROM messages"),first.body)
        delta=await self.db.fetchval("SELECT body FROM notifications ORDER BY id DESC LIMIT 1")
        self.assertEqual(delta,self.source["title"]+"\n\n"+edit.body)
        await self.worker.answer("pause")
        self.assertFalse(await self.worker.deliver_one())
        await self.worker.answer("resume")
        await self.worker.deliver_one()
        replacement=Monitor(self.db,AsyncMock(),self.bot,77,88)
        replacement.message_for_delivery=AsyncMock(return_value=True)
        await replacement.deliver_one()
        self.assertFalse(await replacement.deliver_one())
        self.assertEqual(self.bot.call.await_count,2)
        self.assertEqual(await self.db.fetchval("SELECT count(total_s) FROM latency"),2)

    async def test_gap_replay(self):
        checkpoint = self.source["peer"]
        await self.db.execute("UPDATE checkpoints SET last_id=10")
        await ingest(self.db,self.source,self.item(13),"live")
        items = [Obj(id=i) for i in (11,12,13)]
        class Remote:
            async def iter_messages(this,peer,min_id,**kwargs):
                for m in items:
                    if m.id>min_id: yield m
            async def get_messages(this,peer,ids):
                return [m for m in items if m.id in ids]
        fail = True
        async def process(s,m,origin):
            if fail and m.id==12:
                raise ConnectionError()
            await ingest(self.db,s,self.item(m.id),origin)
        with self.assertRaises(ConnectionError):
            await recover_source(Remote(),self.db,self.source,checkpoint,process)
        self.assertEqual(await self.db.fetchval("SELECT last_id FROM checkpoints"),11)
        fail=False
        await recover_source(Remote(),self.db,self.source,checkpoint,process)
        self.assertEqual(await self.db.fetchval("SELECT last_id FROM checkpoints"),13)
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM notifications"),3)

    async def test_429_ambiguous_and_protected(self):
        await ingest(self.db,self.source,self.item(),"live")
        self.bot.call.side_effect=BotError(429,3)
        await self.worker.deliver_one()
        self.assertTrue(await self.db.fetchval("SELECT bot_after>now() FROM settings"))
        self.assertFalse(await self.worker.deliver_one())
        await self.db.execute("UPDATE settings SET bot_after=NULL")
        self.bot.call.side_effect=BotError(0)
        await self.worker.deliver_one()
        self.assertEqual(await self.db.fetchval("SELECT status FROM notifications"),"uncertain")
        self.assertFalse(await self.worker.deliver_one())
        await ingest(self.db,self.source,self.item(12),"live")
        self.worker.message_for_delivery.return_value=None
        await self.worker.deliver_one()
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM notifications WHERE status='skipped'"),1)

    async def test_full_handler_and_media_queue(self):
        from telethon.tl import types
        from unittest.mock import Mock
        source = dict(self.source,media=True)
        self.worker.sources[source["peer"]]=source
        self.worker.current_entity=AsyncMock(return_value=Obj(username="canale",title="Canale"))
        m=Obj(id=20,chat_id=source["peer"],sender_id=123,out=False,entities=[],raw_text="TITAN BUY",
              media=Obj(),document=None,photo=Obj(id=150),date=self.time,edit_date=None)
        event=Obj(chat_id=m.chat_id,message=m)
        await self.worker.live(event)
        await self.worker.live(event)
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM notifications"),2)
        self.assertEqual(await self.db.fetchval("SELECT telegram_id FROM attachments"),150)
        self.worker.message_for_delivery.return_value=m
        self.worker.client.download_media.return_value=b"synthetic"
        self.assertFalse(await self.worker.deliver_one("media"))
        self.assertTrue(await self.worker.deliver_one("text"))
        self.assertTrue(await self.worker.deliver_one("media"))
        self.assertEqual(self.bot.call.await_args_list[-1].args,("sendDocument",))
        self.assertEqual(self.bot.call.await_args_list[-1].kwargs["chat_id"],77)

    async def test_backup_restore_data(self):
        import os
        import subprocess
        import tempfile
        from pathlib import Path
        from quant_monitor.common import db_options
        await ingest(self.db,self.source,self.item(),"live")
        await self.worker.deliver_one()
        name = await self.db.fetchval("SELECT current_database()")
        pg = Path.home()/".local/opt/quant-monitor-pg/usr/lib/postgresql/17/bin/pg_dump"
        with tempfile.TemporaryDirectory() as directory:
            target = str(Path(directory)/"fixture.dump")
            env = dict(os.environ,PGHOST=db_options()["host"],PGPORT=str(db_options()["port"]))
            subprocess.run([pg,"-Fc","-f",target,name],env=env,check=True)
            script = Path(__file__).resolve().parents[1]/"ops/db-maintenance"
            restored=subprocess.run([script,"verify",target],check=True,text=True,capture_output=True)
            for expected in ("strategie=3","messaggi=1","revisioni=1","notifiche=1","latenze=1"):
                self.assertIn(expected,restored.stdout)

    async def test_private_bot_reply_with_keyboard(self):
        from quant_monitor.service import input_peer
        peer = 124
        source = await fixture_source(self.db,peer,"TradeX")
        entity = types.User(id=peer,first_name="TradeX",bot=True)
        self.worker.client.return_value=Obj(users=[entity],full_user=Obj(noforwards_my_enabled=False,
                                                                         noforwards_peer_enabled=False))
        self.worker.sources[peer]=source
        m=Obj(id=101,chat_id=peer,sender_id=peer,out=False,entities=[],raw_text="Hai già un account TradeX. Puoi accedere da qui:",
              media=None,photo=None,document=None,date=self.time,edit_date=None,reply_markup=Obj())
        self.assertIsInstance(input_peer(source),types.InputPeerUser)
        await self.worker.live(Obj(chat_id=peer,message=m))
        await self.worker.live(Obj(chat_id=peer,message=m))
        self.assertEqual(await self.db.fetchval("SELECT original FROM messages"),m.raw_text)
        outgoing=Obj(**{**vars(m),"id":102,"out":True,"raw_text":"/start","sender_id":77})
        await self.worker.live(Obj(chat_id=peer,message=outgoing))
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM notifications"),1)
        m.id=103
        m.raw_text="Apri https://example.org/access?t=private-example"
        await self.worker.live(Obj(chat_id=peer,message=m))
        row=await self.db.fetchrow("SELECT original,body FROM messages JOIN revisions USING(peer,msg) WHERE msg=103")
        self.assertIsNone(row["original"])
        self.assertEqual(row["body"],"Apri [link omesso]")
        m.id=104
        m.raw_text="OTP 123456"
        await self.worker.live(Obj(chat_id=peer,message=m))
        self.assertIsNone(await self.db.fetchval("SELECT original FROM messages WHERE msg=104"))
        self.assertNotIn("123456",await self.db.fetchval("SELECT body FROM revisions WHERE msg=104"))
        self.worker.client.return_value.full_user.noforwards_peer_enabled=True
        m.id=105
        await self.worker.live(Obj(chat_id=peer,message=m))
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM messages"),3)
