import math
import unittest
from datetime import date, timedelta
from lean.multi04.independent_wallet import signals, account


def prices(rows):
    return {date(2020, 1, 1) + timedelta(days=i): b for i, b in enumerate(rows)}


class IndependentAccount(unittest.TestCase):
    def test_limit_uses_prior_bar_retries_and_replaces_on_reversal(self):
        bars = prices(
            [
                (10.0, 11.0, 9.0, 10.0, 2.0),
                (10.0, 12.0, 9.0, 10.0, 90000.0),
                (10.0, 11.0, 8.0, 10.0, 1.0),
                (10.0, 10.0, 9.0, 10.0, 1.0),
            ]
        )
        days = list(bars)
        r, ledger = account(
            bars,
            [1.0, 0.0, 0.0, 0.0],
            ["bull"] * 4,
            days[1],
            days[3],
            fee=0.01,
            cap=0.01,
            capture=True,
        )
        self.assertEqual([x[3] for x in ledger], ["buy", "sell"])
        self.assertAlmostEqual(ledger[0][5], 0.02)
        self.assertEqual(ledger[0][1], str(days[0]))
        self.assertTrue(ledger[1][-2])
        self.assertAlmostEqual(r["final"], 9999.996)
        self.assertEqual(r["counts"]["limited_buy"], 1)

    def test_intraday_bound_preserves_unknown_sequence_and_actual_hours(self):
        bars = prices(
            [
                (10.0, 10.0, 10.0, 10.0, 100.0),
                (10.0, 10.0, 10.0, 10.0, 100.0),
                (10.0, 20.0, 5.0, 15.0, 100.0),
            ]
        )
        d = list(bars)
        hourly = {d[-1]: [(10.0, 10.0, 5.0, 7.0, 50.0), (7.0, 20.0, 7.0, 15.0, 50.0)]}
        r, _ = account(
            bars, [1.0] * 3, ["bull"] * 3, d[1], d[-1], fee=0.0, hourly=hourly
        )
        self.assertEqual(r["dd"], 0.0)
        self.assertEqual(r["daily_ohlc_dd_upper"], 0.75)
        self.assertEqual(r["daily_ohlc_dd_lower"], 0.5)
        self.assertEqual(r["hourly_with_daily_fallback_dd_lower"], 0.5)
        self.assertTrue(
            r["hourly_with_daily_fallback_dd_upper"] <= r["daily_ohlc_dd_upper"]
        )

    def test_warmup_regime_and_future_invariance(self):
        bars = prices(
            [(float(i), float(i), float(i), float(i), 10.0) for i in range(1, 351)]
        )
        for rule in (
            "EMA16",
            "EMA16:gate",
            "EMA16:vol40",
            "EMA16:trail",
            "EMA16:strength",
            "EMA16-confirm2",
        ):
            a, r, s = signals(bars, rule)
            early, _, _ = signals(dict(list(bars.items())[:200]), rule)
            self.assertEqual(early, a[:200])
            self.assertEqual(r[:126], ["unknown"] * 126)
            self.assertEqual(r[126], "bull")
            if rule.endswith("gate"):
                self.assertFalse(
                    any(a)
                )  # Initial crossover preceded the warm-up. Never enter mid-regime.

    def test_flat_fees_orders_one_purchase_each_inflow(self):
        bars = prices([(100.0, 100.0, 100.0, 100.0, 1000.0)] * 80)
        d = list(bars)
        r, orders = account(
            bars,
            [1.0] * 80,
            ["sideways"] * 80,
            d[0],
            d[-1],
            fee=0.01,
            flat=1.0,
            deposit=500.0,
            first_weight=1.0,
            capture=True,
        )
        self.assertEqual(r["orders"], 3)
        self.assertEqual(r["contributions"], 11000.0)
        self.assertTrue(
            math.isclose(sum(x[5] * x[6] for x in orders) * 0.01 + 3, r["fees"])
        )
        self.assertAlmostEqual(r["final"], (11000.0 - 3) / 1.01 * 0.99 - 1.0)


class QQQIncome(unittest.TestCase):
    def test_dividend_pay_date_and_integer_residue_buy_another_share(self):
        from lean.multi04.independent_qqq import book

        bars = prices([(100.0, 100.0, 100.0, 100.0, 500.0)] * 6)
        days = list(bars)
        dividends = {days[1]: (days[2], 0.6), days[3]: (days[4], 0.6)}
        r, ledger = book(
            bars,
            dividends,
            [days[0] - timedelta(days=1), *days],
            [1.0] * 7,
            days[0],
            days[-1],
            "free",
            0,
            "open",
            True,
        )
        self.assertEqual([x[0] for x in ledger], [str(days[0]), str(days[4])])
        self.assertEqual(ledger[-1][4], 1.0)
        self.assertEqual(r["distributions_received"], 120.0)
        self.assertEqual(r["final"], 10120.0)


class ImpactCosts(unittest.TestCase):
    def test_both_sides_charge_impact_and_preserve_cash_and_quantity(self):
        bars = prices([(100.0, 101.0, 99.0, 100.0, 10.0)] * 4)
        days = list(bars)
        result, ledger = account(
            bars,
            [1.0, 0.0, 0.0, 0.0],
            ["bull"] * 4,
            days[1],
            days[-1],
            fee=0.01,
            cap=0.01,
            impact_bps=20.0,
            capture=True,
        )
        self.assertEqual([r[3] for r in ledger], ["buy", "sell"])
        self.assertAlmostEqual(result["fees"], 0.20)
        self.assertAlmostEqual(result["impact_cost"], 0.04)
        self.assertAlmostEqual(result["final"], 9999.76)
        self.assertEqual(ledger[-1][9], 0.0)
