import unittest

import numpy as np

from lean.tradex_week.claims import TICK, check


def version(at, side, target):
    return {
        "received": f"1970-01-01T00:00:{at}+00:00",
        "levels": {"side": side, "tp": [target], "flags": []},
    }


class NumberedTargetTests(unittest.TestCase):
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
