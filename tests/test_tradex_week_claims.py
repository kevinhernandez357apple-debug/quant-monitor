import unittest

import numpy as np

from lean.tradex_week.claims import TICK, aggregate, check, outcomes


def version(at, side, target):
    return {
        "received": f"1970-01-01T00:00:{at}+00:00",
        "levels": {"side": side, "tp": [target], "flags": []},
    }


class NumberedTargetTests(unittest.TestCase):
    def test_selects_gbpusd_and_never_uses_gold_for_fx(self):
        v = {**version("00.000", "buy", 1.30330), "txt": "GBP/USD BUY"}
        u = {"id": 8, "received": "1970-01-01T00:00:00.002+00:00", "text": "TP1"}
        ideas = [{"room": "TITAN", "versions": [v], "updates": [u, {**u, "text": "TP1 hit"}]}]
        gold = np.array([(1, 3600, 3601)], dtype=TICK)
        pounds = np.array([(1, 1.30320, 1.30340)], dtype=TICK)
        self.assertEqual(aggregate(ideas, {"XAUUSD": gold, "GBPUSD": pounds})["TITAN"],
                         {"not_seen_by_receipt": 1})
        self.assertEqual(aggregate(ideas, gold)["TITAN"], {"no_quotes": 1})
        self.assertEqual(aggregate(ideas, {"EURUSD": pounds})["TITAN"], {"no_quotes": 1})

    def test_symbol_changes_only_at_receipt_and_resets_the_target_window(self):
        first = {**version("00.000", "buy", 1.4), "txt": "EURUSD BUY"}
        second = {**version("00.002", "buy", 1.4), "txt": "GBPUSD BUY"}
        eur = np.array([(1, 1.3, 1.32), (2, 1.3, 1.32)], dtype=TICK)
        gbp = np.array([(1, 1.5, 1.51), (2, 1.3, 1.31)], dtype=TICK)
        updates = [{"id": i, "received": f"1970-01-01T00:00:00.00{i}+00:00", "text": "TP1"}
                   for i in [1, 2]]
        ideas = [{"room": "TITAN", "versions": [first, second], "updates": updates}]
        self.assertEqual([status for _, status in outcomes(ideas, {"EURUSD": eur, "GBPUSD": gbp})],
                         ["not_seen_by_receipt", "not_seen_by_receipt"])

    def test_duplicate_association_across_ideas_is_rejected(self):
        row = {**version("00.000", "sell", 100), "txt": "SELL GOLD NOW"}
        idea = {"room": "APEX", "versions": [row], "updates": [
            {"id": 7, "received": "1970-01-01T00:00:00.002+00:00", "text": "TP1"}]}
        tape = np.array([(1, 98, 99)], dtype=TICK)
        with self.assertRaisesRegex(ValueError, "associated more than once"):
            aggregate([idea, idea], {"XAUUSD": tape})

    def test_long_requires_bid_and_cannot_use_next_millisecond(self):
        tape = np.array([(1, 99.0, 100.0), (2, 100.0, 101.0)], dtype=TICK)
        self.assertEqual(
            check(
                [version("00.000100", "buy", 100)],
                "1970-01-01T00:00:00.001900+00:00",
                1,
                tape,
            ),
            "not_seen_by_receipt",
        )

    def test_short_checks_ask_after_target_revision(self):
        tape = np.array([(1, 95.0, 96.0), (2, 97.0, 98.0)], dtype=TICK)
        versions = [version("00.000", "sell", 100.0), version("00.002", "sell", 96.0)]
        end = "1970-01-01T00:00:00.002000+00:00"
        self.assertEqual(check(versions, end, 1, tape), "not_seen_by_receipt")
        self.assertEqual(check(versions[:1], end, 1, tape), "touched")

    def test_gap_is_reported_when_no_cross_was_observed(self):
        tape = np.array([(2, 100.0, 101.0)], dtype=TICK)
        self.assertEqual(
            check(
                [version("00.000", "buy", 105.0)], "1970-01-01T00:01:00+00:00", 1, tape
            ),
            "gap",
        )
