import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from lean.annaly.quotes import DT
from lean.tradex04.forward import ForwardMarket, assess, milliseconds, resolve
from lean.tradex03.paths import HOUR

# Saturday, across the date boundary for the crypto/Forex comparison.
T = milliseconds(datetime(2026, 11, 28, tzinfo=timezone.utc))


def ticket(n, sym, t):
    return dict(
        id=n,
        symbol=sym,
        side=1,
        known=t,
        published=t,
        edited=False,
        lo=100.0,
        hi=100.0,
        sl=99.0,
        targets=[102.0],
        style="zone",
    )


def ticks(rows):
    return np.array(rows, dtype=DT)


class Forward(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "accounts").mkdir()

    def market(self, asof, data):
        def fetch(day, folder, symbol):
            start = milliseconds(
                datetime.combine(day, datetime.min.time(), timezone.utc)
            )
            q = data.get(symbol, ticks([]))
            arr = q[(q["ms"] >= start) & (q["ms"] < start + 24 * HOUR)]
            if not len(arr):
                return None
            target = folder / (day.isoformat() + ".ticks")
            arr.tofile(target)
            return target

        return ForwardMarket(self.root / "quotes", self.root / "legacy", asof, fetch)

    def test_partial_cache_refreshes_and_never_uses_future_tick(self):
        at = T + HOUR
        data = {"BTCUSD": ticks([(at, 99.9, 100.0), (at + 1000, 100.5, 100.6)])}
        s = ticket(1, "BTCUSD", at)
        self.assertIsNone(resolve(s, [], self.market(at + 5000, data), "static")[0])
        # The present day's originally cached daily archive has grown.
        data["BTCUSD"] = ticks(
            [(at, 99.9, 100.0), (at + 1000, 100.5, 100.6), (at + 8000, 102.0, 102.2)]
        )
        market = self.market(at + 7000, data)
        self.assertIsNone(resolve(s, [], market, "static")[0])
        self.assertEqual(market.coverage()[0]["later_ticks_withheld"], 1)
        complete, _ = resolve(s, [], self.market(at + 9000, data), "static")
        self.assertEqual(
            (complete["status"], complete["events"][-1]["at"]), ("tp1", at + 8000)
        )

    def test_no_entry_requires_executable_witness_after_deadline(self):
        at = T + HOUR
        stamps = np.arange(at, at + 4 * HOUR, 30000)
        data = {"XAUUSD": ticks([(i, 95.0, 95.1) for i in stamps])}
        s = ticket(1, "XAUUSD", at)
        market = self.market(at + 6 * HOUR, data)
        self.assertIsNone(resolve(s, [], market, "static")[0])
        data["XAUUSD"] = np.append(
            data["XAUUSD"], ticks([(at + 4 * HOUR + 1000, 95.0, 95.1)])
        )
        complete, _ = resolve(s, [], self.market(at + 6 * HOUR, data), "static")
        self.assertEqual(complete["status"], "no_entry")

    def test_internal_gap_and_empty_weekend_do_not_become_losses_or_no_entry(self):
        at = T + HOUR
        data = {
            "BTCUSD": ticks(
                [
                    (at, 99.9, 100.0),
                    (at + 121000, 98.0, 98.1),
                    (at + 200000, 102.0, 102.1),
                ]
            )
        }
        market = self.market(at + 36 * HOUR, data)
        result, reason = resolve(ticket(1, "BTCUSD", at), [], market, "static")
        self.assertIsNone(result)
        self.assertEqual(reason, "quote_gap_before_resolution")
        result, reason = resolve(ticket(2, "EURUSD", at), [], market, "static")
        self.assertIsNone(result)
        self.assertEqual(reason, "no_fresh_initial_quote")

    def test_other_room_advances_and_common_nav_stays_before_blocker(self):
        at = T + HOUR
        data = {
            "BTCUSD": ticks(
                [
                    (at, 99.9, 100.0),
                    (at + 3000, 100.25, 100.3),
                    (at + 5000, 102.0, 102.2),
                    (at + 9000, 99.9, 100.0),
                    (at + 10000, 102.0, 102.2),
                ]
            )
        }
        market = self.market(at + 11000, data)
        roots = {
            ("NINJA", 1): ticket(1, "BTCUSD", at),
            ("APEX", 2): ticket(2, "EURUSD", at + 4000),
            ("NINJA", 3): ticket(3, "BTCUSD", at + 9000),
        }
        result = assess(roots, {}, market, "frozen", self.root)
        for mode in ("static", "managed"):
            state = result["progress"][mode]
            self.assertEqual(state["rooms"]["NINJA"]["contiguous_priced"], 2)
            self.assertEqual(state["rooms"]["APEX"]["contiguous_priced"], 0)
            self.assertEqual(state["shared"]["contiguous_priced"], 1)
            self.assertEqual(state["shared"]["paths_open_at_barrier"], 1)
            own = result["books"][mode]["NINJA"]["summary"]
            shared = result["books"][mode]["shared1000"]["summary"]
            self.assertEqual((own["closed"], own["open_positions"]), (2, 0))
            self.assertEqual((shared["closed"], shared["open_positions"]), (0, 1))
            self.assertEqual(shared["cash_usd"], 1000.0)
            self.assertLess(shared["final_equity_usd"], 1000.0)

    def test_same_timestamp_order_is_not_resolved_by_room_name(self):
        at = T + HOUR
        roots = {
            ("APEX", 1): ticket(1, "XAUUSD", at),
            ("TITAN", 2): ticket(2, "EURUSD", at),
        }
        market = self.market(
            at + 4000, {"XAUUSD": ticks([(at, 99.9, 100.0), (at + 1000, 102.0, 102.2)])}
        )
        result = assess(roots, {}, market, "frozen", self.root)
        self.assertEqual(result["contiguous_priced"], 0)
        self.assertIn("APEX", result["books"]["managed"])
        self.assertNotIn("shared1000", result["books"]["managed"])

    def test_missing_prefix_and_conflicting_archive_do_not_price_early_order(self):
        at = T + HOUR
        data = {"XAUUSD": ticks([(at + 1000, 99.9, 100.0), (at + 2000, 102.0, 102.1)])}
        p, reason = resolve(
            ticket(1, "XAUUSD", at), [], self.market(at + 5000, data), "static"
        )
        self.assertIsNone(p)
        self.assertEqual(reason, "signal_not_bracketed_by_observed_quotes")
        # The refreshed file changes a quote already on disk. A short early range
        # on the next run must also remain unpriced until the conflict resolves.
        data["XAUUSD"] = ticks(
            [
                (at + 1000, 99.3, 100.0),
                (at + 2000, 102.0, 102.1),
                (at + 10000, 101.0, 101.1),
            ]
        )
        market = self.market(at + 6000, data)
        self.assertIsNone(
            resolve(ticket(1, "XAUUSD", at + 1000), [], market, "static")[0]
        )
        self.assertTrue(market.coverage()[0]["quarantined"])
        with_compatible = {
            "XAUUSD": ticks(
                [
                    (at + 1000, 99.9, 100.0),
                    (at + 2000, 102.0, 102.1),
                    (at + 10000, 101.0, 101.1),
                ]
            )
        }
        p, _ = resolve(
            ticket(1, "XAUUSD", at + 1000),
            [],
            self.market(at + 3000, with_compatible),
            "static",
        )
        self.assertEqual(p["status"], "tp1")

    def test_fresh_price_long_after_holding_horizon_cannot_settle(self):
        at = T + HOUR
        until = at + 24 * HOUR
        stamps = np.arange(at, until, 30000)
        rows = [(int(i), 99.9, 100.0) for i in stamps]
        rows.append((until + 4 * HOUR, 102.0, 102.1))
        p, _ = resolve(
            ticket(1, "XAUUSD", at),
            [],
            self.market(until + 5 * HOUR, {"XAUUSD": ticks(rows)}),
            "static",
        )
        self.assertIsNone(p)
