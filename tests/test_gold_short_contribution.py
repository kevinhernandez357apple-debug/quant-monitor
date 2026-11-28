import unittest

import numpy as np

from lean.gold import engine
from lean.gold.short_contribution import Timeline, account, continuous_size, paired
from tests.test_gold_engine import tiny


class ShortContributionTests(unittest.TestCase):
    def test_fractional_limit_and_integer_truncation_are_separate(self):
        weight = np.array([-1., -.25, .75, 1., 0.])
        old = np.array([0., 0., -1., 1., -2.])
        nav = np.array([100., 100., 100., 100., 100.])
        raw, feasible = continuous_size(weight, nav, 10., .5, old)
        np.testing.assert_allclose(raw, [-10., -2.5, 7.5, 10., 0.])
        np.testing.assert_allclose(feasible, [-100/11, -2.5, 7.5, 101/11, 0.])
        np.testing.assert_equal(np.trunc(feasible), [-9, -2, 7, 9, 0])

    def test_reversal_and_rollover_signed_costs_and_time_across_year(self):
        bars = tiny(("2023-12-29T20:00", 100, 100), ("2023-12-29T22:00", 100, 105),
                    ("2024-01-02T10:00", 110, 112), ("2024-01-02T22:00", 113, 115))
        start, end = "2023-12-29", "2024-01-02"
        plan = engine.prepare(bars, start, end)
        timeline = Timeline(plan)
        reports = []
        for downside in (0., -.50):
            orders = {int(bars["time"][0]): dict(target=downside), int(bars["time"][2]): dict(target=.80)}
            # Le due richieste hanno il medesimo calendario, inclusa l'inversione.
            raw = engine.evaluate(bars, orders, start, end, [], monthly=500, scenario="adverse", plan=plan)["strategy"]
            assigned, _ = engine._assign_orders(plan, orders)
            report, error = account(timeline, assigned, raw, raw, engine.SCENARIOS["adverse"], 10000)
            self.assertLess(error, 1e-8)
            reports.append(report)
        flat, short = reports
        result = paired(short["total"], flat["total"])
        self.assertLess(abs(result["residual_usd"]), 1e-8)
        self.assertGreater(short["total"]["peak_short_observed"], .5)
        self.assertGreater(short["total"]["share_short_seconds_above_target_cap"], 0.)
        self.assertGreater(short["2023"]["funding_short"], 0.)
        self.assertGreater(short["2024"]["funding_long"], 0.)
        self.assertLess(result["by_side_usd"]["short"]["net"], 0.)
        total = sum(paired(short[y], flat[y])["delta_profit"] for y in ("2023", "2024"))
        self.assertAlmostEqual(result["delta_nav"], total)
        old = short["2023"]["oz_end"]
        turnover_qty = abs(old) * 2  # Entrata più chiusura della gamba corta all'inversione.
        self.assertAlmostEqual(short["total"]["trading_cost_short"]["commission"], .10 * turnover_qty)

    def test_position_rounding_without_fills_is_measured_at_each_review(self):
        bars = tiny(("2024-01-02T08:00", 1000, 1000), ("2024-01-02T09:00", 1010, 1020),
                    ("2024-01-02T10:00", 1030, 1031))
        start, end = "2024-01-02", "2024-01-02"
        plan = engine.prepare(bars, start, end)
        orders = {int(t): dict(target=-.01) for t in bars["time"][:2]}
        raw = engine.evaluate(bars, orders, start, end, [], scenario="neutral", plan=plan)["strategy"]
        self.assertEqual(raw["trades"], [])
        assigned, _ = engine._assign_orders(plan, orders)
        report, _ = account(Timeline(plan), assigned, raw, raw, engine.SCENARIOS["neutral"], 10000)
        row = report["total"]
        self.assertIsNone(row["short_entry_mean"])
        self.assertEqual(row["gross_short"], 0.)
        self.assertGreater(row["integer_rounding_short"], 0.)
        self.assertAlmostEqual(row["uncapped_target_short"] + row["integer_rounding_short"], 0.)


if __name__ == "__main__":
    unittest.main()
