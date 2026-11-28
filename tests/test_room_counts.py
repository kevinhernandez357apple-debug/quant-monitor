import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

from quant_monitor.sources import count_reply_links
from quant_monitor.room_study import comparison_inputs


class ChannelSearch(unittest.IsolatedAsyncioTestCase):
    def test_start_after_publication_and_ambiguous_or_edited_excluded(self):
        ts = datetime(2026, 11, 11, 8, 59, 50, tzinfo=timezone.utc)
        timestamps = {10:(ts,None), 11:(ts,ts+timedelta(days=2)), 12:(ts,None),
                      13:(ts,ts+timedelta(seconds=4))}
        rows, edits, unknown = comparison_inputs(
            {10, 11, 12, 13}, {10, 11}, timestamps,
            {10:{"XAUUSD"}, 11:{"USDJPY"}, 12:{"GBPUSD","EURUSD"}, 13:{"NZDUSD"}})
        next_open = ts.replace(hour=9, minute=0, second=0)
        self.assertEqual(edits, dict(edited_total=2, edited_before_start=1, edited_after_start=1, edited_after_24h=1))
        self.assertEqual(unknown, 1)
        self.assertCountEqual(rows, [("XAUUSD",next_open,1), ("NZDUSD",next_open,-1)])

    async def test_ambiguous_directions_replies_and_overlapping_outcomes(self):
        searches = {
            "BUY SL": {10: None, 11: None, 13: 10, 14: None, 15: None},
            "SELL SL": {11: None, 12: None, 16: None},
            "TP1 HIT": {17: 10, 18: 10, 19: 12, 14: None},
            "TP1 preso": {17: 10},
            "SL HIT": {20: 12, 21: 15, 8: 16},
            # Includes an opening, duplicates for an opening, an ineligible
            # parent, a cross-channel reply and an impossible earlier reply.
            "TP1": {10: None, 17: 10, 18: 10, 22: 15, 23: 14, 24: -1, 8: 16},
            "TP2": {18: 10, 25: 16},
            "TP3": {26: 10},
        }

        async def results(client, channel, query, tip):
            return searches.get(query, {})

        with patch("quant_monitor.sources.search_references", results):
            summary = await count_reply_links(None, SimpleNamespace(id=1), "TITAN", 26)
        self.assertEqual(summary["directional_posts"], 7)
        self.assertEqual(summary["candidates"], 4)
        self.assertEqual(summary["buy_candidates"], 2)
        self.assertEqual(summary["sell_candidates"], 2)
        self.assertEqual(summary["target_linked"], 2)
        self.assertEqual(summary["stop_linked"], 2)
        self.assertEqual(summary["both_linked"], 1)
        self.assertEqual(summary["no_link_found"], 1)
        self.assertEqual(summary["tp_mentions"], {
            "TP1": {"replies": 3, "candidates": 2},
            "TP2": {"replies": 2, "candidates": 2},
            "TP3": {"replies": 1, "candidates": 1},
        })
        self.assertEqual(summary["any_tp_mention_candidates"], 3)
        self.assertEqual(summary["tp1_additional_candidates"], 1)
