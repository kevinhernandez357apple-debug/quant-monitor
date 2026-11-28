from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from telethon.tl import types
from quant_monitor.history_study import parse_opening, study_history, visible_history


class OpeningTests(unittest.TestCase):
    def test_bare_entry_and_first_unnumbered_target(self):
        text = "XAUUSD! SELL NOW\n3672.5 - 3678\nTP 3670.5\nTP 3669\nSL 3683"
        reason, case = parse_opening(text)
        self.assertEqual(reason, "complete")
        self.assertEqual(case, dict(symbol="XAUUSD",side="SELL",entry_low=Decimal("3672.5"),
                                    entry_high=Decimal("3678"),stop=Decimal("3683"),target=Decimal("3670.5")))

    def test_euro_comma_reverse_entry_and_tp1_after_tp2(self):
        text = "LONG EUR/USD\nINGRESSO: 1,105 – 1,101\nTP2: 1,110\nTP 1: 1,108\nStop Loss: 1,096"
        reason, case = parse_opening(text)
        self.assertEqual(reason, "complete")
        self.assertEqual((case["entry_low"],case["entry_high"],case["target"]),
                         (Decimal("1.101"),Decimal("1.105"),Decimal("1.108")))

    def test_stop_on_its_own_line_does_not_become_an_additional_entry(self):
        text = "🔺SELL GOLD 2452-2454\n⛔ Stop loss (SL):\n\n• 2457\nTake profit 1 2448"
        reason, case = parse_opening(text)
        self.assertEqual(reason, "complete")
        self.assertEqual((case["entry_low"],case["entry_high"],case["stop"],case["target"]),
                         tuple(map(Decimal,("2452","2454","2457","2448"))))

    def test_candidate_rejections(self):
        base = "BUY XAUUSD @ 3650\nSL 3640\nTP1 3660"
        self.assertEqual(parse_opening(base)[0], "complete")
        variants = [(base+"\nSELL", "direction_ambiguous"),(base+"\nTP1 HIT","result_or_update"),
                    (base.replace("BUY","BUY LIMIT"),"pending_order"),
                    (base.replace("XAUUSD",""),"no_recognized_symbol"),
                    (base.replace("3650",""),"entry_missing_or_ambiguous"),
                    (base.replace("3640","3640 pips"),"stop_missing_or_ambiguous"),
                    (base.replace("TP1","TP3"),"target_missing_or_ambiguous"),
                    (base.replace("3660","3610"),"inconsistent_levels"),
                    (base+"\nSL 3641","stop_missing_or_ambiguous"),
                    (base+"\nTP1 3670","target_missing_or_ambiguous"),
                    (base+"\nEURUSD","ambiguous_or_unsupported_symbol")]
        for text, expected in variants:
            with self.subTest(expected=expected):
                self.assertEqual(parse_opening(text), (expected, None))


class AggregateTests(unittest.IsolatedAsyncioTestCase):
    async def test_snapshot_page_boundaries(self):
        channel = types.InputPeerChannel(5,7)
        client = AsyncMock(side_effect=[SimpleNamespace(messages=[SimpleNamespace(id=i) for i in (7,6)]),
                                        SimpleNamespace(messages=[SimpleNamespace(id=3)]),
                                        SimpleNamespace(messages=[])])
        with patch("quant_monitor.history_study.asyncio.sleep", AsyncMock()):
            result = [m.id async for m in visible_history(client, channel, 7)]
        self.assertEqual(result, [7,6,3])
        self.assertEqual([call.args[0].offset_id for call in client.await_args_list],[8,6,3])
        self.assertTrue(all(call.args[0].max_id==8 for call in client.await_args_list))

    async def test_no_message_content_in_aggregate(self):
        stamp = datetime(2026,1,1,tzinfo=timezone.utc)
        header = types.MessageReplyHeader(reply_to_msg_id=2)
        async def posts(*args):
            for i,tail,reply in [(3,"",header),(2,"",None),(1," TP1 HIT",None)]:
                yield types.Message(i,types.PeerChannel(99),date=stamp,
                                    message="BUY XAUUSD @ 3650\nSL 3640\nTP1 3660"+tail,
                                    post=True,edit_date=stamp if i==2 else None,reply_to=reply)
        market = AsyncMock(return_value={"tested":1})
        with patch("quant_monitor.history_study.member_room",AsyncMock(return_value=(SimpleNamespace(id=99),3))), \
             patch("quant_monitor.history_study.visible_history",posts), patch("quant_monitor.price_audit.evaluate",market), \
             patch("quant_monitor.tick_replay.evaluate_ticks",AsyncMock(return_value={"tested":1})):
            report = await study_history(None,"NINJA")
        self.assertEqual(report["classifications"],{"complete":1,"result_or_update":1,"reply_or_forward":1})
        self.assertEqual(report["messages"],3)
        self.assertEqual(report["edited"],1)
        self.assertEqual(report["edit_delays"],{"under_1m":1})
        self.assertEqual(market.await_args.args[1][0]["edited"], stamp)
        self.assertNotIn("@ 3650",str(report))
        self.assertNotIn("3650",str(report))
