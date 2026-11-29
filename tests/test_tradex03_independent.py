import unittest
from datetime import datetime
import numpy as np
from lean.tradex03.independent_account import Account, Drawdown, Holding, NY, dollars
from lean.tradex03.independent_quotes import QuoteBook
from lean.tradex_audit.independent import DT


def market(symbol, rows):
    quotes = QuoteBook.__new__(QuoteBook)
    quotes.raw = {symbol: np.array(rows, dtype=DT)}
    quotes.times = {symbol: quotes.raw[symbol]["ms"]}
    return quotes


def path(sym, ts, entry, stop, events):
    return dict(
        symbol=sym,
        side=1,
        entered=ts,
        known=ts,
        entry=entry,
        sl=stop,
        events=events,
        status="tp1",
    )


class IndependentCashTest(unittest.TestCase):
    def test_shared_budget_conflicts_ties_and_fill_rounding(self):
        q = market("XAUUSD", [(1000, 100.0, 100.1), (2000, 101.0, 101.1)])
        stop = 96.0
        e = dict(kind="partial", fraction=0.5, at=1000, price=100.0)
        terminal = dict(kind="tp1", fraction=1, at=2000, price=101.0)
        p = path("XAUUSD", 1000, 100.0, stop, [e, terminal])
        paths = {(letter, 1): p for letter in "EDCBA"}
        book = Account(1000, q, False).simulate(paths)
        self.assertEqual(
            [book.decisions[k, 1] for k in "ABCDE"],
            [2.0, 2.0, 2.0, 1.0, "risk_margin_or_minimum"],
        )
        self.assertEqual(book.exclusions["partial_below_min"], 1)
        self.assertAlmostEqual(book.cash, 1000 + 3 * 0.85 + 0.95)

    def test_cad_settlement_and_margin_exclusion(self):
        self.assertAlmostEqual(dollars(-30, "USDCAD", 1.5), -20)
        q = market("XAUUSD", [(1000, 21000.0, 21001.0)])
        p = path("XAUUSD", 1000, 21001, 20999.5, [])
        b = Account(1000, q, False).simulate({("a", 1): p})
        self.assertEqual(b.decisions[("a", 1)], "risk_margin_or_minimum")

    def test_financing_before_exit_and_drawdown_during_hold(self):
        t = int(datetime(2026, 11, 25, 17, tzinfo=NY).timestamp() * 1000)
        q = market(
            "XAUUSD",
            [
                (t - 10000, 100.0, 100.1),
                (t - 5000, 101.0, 101.1),
                (t - 1000, 98.0, 98.1),
                (t, 102.0, 102.1),
            ],
        )
        p = path(
            "XAUUSD",
            t - 10000,
            100.0,
            95.0,
            [dict(kind="tp1", fraction=1.0, price=102.0, at=t)],
        )
        b = Account(1000, q, True).simulate({("a", 1): p})
        self.assertEqual([x[2] for x in b.fills], ["entry", "carry_estimate", "tp1"])
        self.assertAlmostEqual(b.fills[1][-1], -102 * 0.08 * 3 / 365)
        self.assertGreater(b.fine.max_dd, 0.0029)

    def test_stale_cross_marks_do_not_impute_ticks_to_drawdown(self):
        q = market("XAUUSD", [(1, 100.0, 101.0), (100000, 90.0, 91.0)])
        q.raw["BTCUSD"] = np.array([(1, 900.0, 901.0)], dtype=DT)
        q.times["BTCUSD"] = q.raw["BTCUSD"]["ms"]
        holds = {
            "gold": Holding("XAUUSD", 1, 100, 95, 1, 100, 1),
            "btc": Holding("BTCUSD", 1, 900, 850, 20, 900, 20),
        }
        dd = Drawdown(1000)
        dd.open_interval(q, holds, 1000.0, 1, 100000)
        self.assertEqual((dd.skipped, dd.observations), (1, 0))

    def test_open_at_data_cutoff_is_marked_without_liquidation(self):
        q = market("XAUUSD", [(1000, 100.0, 100.1), (2000, 101.0, 101.1)])
        p = path("XAUUSD", 1000, 100.0, 95.0, [])
        p.update(
            status="gap_open",
            account_exit=None,
            uncertain_at=62000,
            observation_end=2000,
        )
        b = Account(1000, q, True).simulate({("a", 1): p})
        self.assertEqual(len(b.closed), 0)
        self.assertEqual(b.nav[-1][0], 2000)
        self.assertAlmostEqual(b.nav[-1][2], 1000.95)


class LocationSyntaxTest(unittest.TestCase):
    def test_split_route_and_adjacent_stop(self):
        from lean.tradex03.parser_correction import correct

        self.assertEqual(
            correct("SELL 100.5 - \n102.5\nSL103.5"), "SELL 100.5 - 102.5\nSL 103.5"
        )

    def test_no_join_with_label_or_two_uncertain_decimals(self):
        from lean.tradex03.parser_correction import correct

        for x in ("105 -\nTP 102", "104.5. 106.5", "TP99", "NEWSLETTERSL04"):
            self.assertEqual(correct(x), x)

    def test_historical_root_keeps_pre_revision_decoding(self):
        from lean.tradex03.parser_correction import prospective_text

        text = "SL999"
        self.assertEqual(
            prospective_text({"date": "2026-11-28T12:00:00+00:00", "text": text}), text
        )
        self.assertEqual(
            prospective_text({"date": "2026-11-29T12:00:00+00:00", "text": text}),
            "SL 999",
        )
