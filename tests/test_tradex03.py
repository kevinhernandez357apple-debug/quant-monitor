import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import numpy as np
from lean.annaly.quotes import DT
from lean.tradex03.paths import compute, HOUR
from lean.tradex_audit.arrival import record_poll
from lean.tradex_audit.paths import Prices


class Fixture(Prices):
    def __init__(self):
        # A 30-second quote series. Admission occurs at minute 59, so two
        # independent timers can be tested without triggering the 60-second gap policy.
        ts = np.arange(0, 3 * HOUR + 30000, 30000, dtype=np.int64)
        bid = np.where(ts < 59 * 60000, 102.0, 100.0)
        bid[ts >= 100 * 60000] = 103.0
        self.sets = {
            ("exness", "XAUUSD"): [np.array(list(zip(ts, bid, bid + 0.1)), dtype=DT)]
        }


class TradeXClocks(unittest.TestCase):
    def setUp(self):
        self.market = Fixture()
        self.signal = dict(
            id=1,
            known=0,
            symbol="XAUUSD",
            side=1,
            lo=100.0,
            hi=101.0,
            sl=98.0,
            targets=[103.0],
            edited=False,
            style="zone",
        )

    def test_pending_clock_separate_from_holding(self):
        def check(clock):
            return compute(self.signal, [], self.market, "managed", clock, 3 * HOUR)

        legacy = check([1, "from_levels", 1])
        separated = check([1, "from_fill", 1])
        until = check([1, "until_exit_or_data_gap", None])
        self.assertEqual(legacy["status"], "time")
        self.assertEqual(legacy["events"][-1]["at"], HOUR)
        self.assertEqual(separated["status"], "tp1")
        self.assertEqual(until["events"], separated["events"])
        self.assertEqual(separated["entered"], legacy["entered"])

    def test_entry_deadline_not_extended_when_position_horizon_grows(self):
        s = dict(self.signal, lo=103.0, hi=103.2, targets=[105.0])
        p = compute(s, [], self.market, "managed", [1, "from_fill", 24], 3 * HOUR)
        self.assertNotIn("entered", p)

    def test_widening_applies_only_if_permitted(self):
        self.market.sets["exness", "XAUUSD"][0]["bid"][150:152] = 97.0
        update = [dict(id=11, at=65 * 60000, ops=[("stop", 96.0)])]
        for allowed, expected in ((True, "tp1"), (False, "sl")):
            p = compute(
                self.signal,
                update,
                self.market,
                "managed",
                [1, "from_fill", 1],
                3 * HOUR,
                allow_widen=allowed,
            )
            self.assertEqual(p["status"], expected)

    def test_recovery_cycle_distinguishes_empty_poll_from_disconnect(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / "arrivals"
            record_poll(file, "2026-11-29T00:00:00+00:00", "complete", {"sample": 0})
            record_poll(file, "2026-11-29T00:05:00+00:00", "error", {})
            with closing(sqlite3.connect(file)) as db:
                self.assertEqual(
                    db.execute("SELECT status FROM coverage ORDER BY seq").fetchall(),
                    [("complete",), ("error",)],
                )
