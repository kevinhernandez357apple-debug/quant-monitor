"""Regole, calendari e causalità dei lotti successivi G111–G114."""
from collections import Counter
from datetime import date
import unittest
from unittest.mock import patch

import numpy as np

from lean.gold import wave_after_astra as wave


def fixture():
    days = np.arange((date(2013, 1, 1) - wave.EPOCH).days,
                     (date(2016, 5, 1) - wave.EPOCH).days)
    days = days[(days + 3) % 7 < 5]
    hours = (days[:, None] * wave.D + np.arange(15) * wave.H).ravel()
    rng = np.random.default_rng(477)
    returns = rng.normal(0.0002, .003, len(hours))
    close = 1000 * np.exp(returns.cumsum())
    opening = np.r_[1000., close[:-1]]
    bars = dict(time=hours, ticks=rng.integers(2, 200, len(hours)),
                first_tick_utc=hours + 1., last_tick_utc=hours + wave.H - 1.)
    for side, spread in (("bid", -.01), ("ask", .01)):
        for name, level in (("open", opening), ("close", close),
                            ("high", np.maximum(opening, close)), ("low", np.minimum(opening, close))):
            bars[f"{side}_{name}"] = level + spread
    return bars


class PostAstraDesign(unittest.TestCase):
    def test_grid_and_parents(self):
        rows = wave.configs()
        self.assertEqual(len({r["id"] for r in rows}), 16)
        self.assertEqual(Counter(r["research_kind"] for r in rows), dict(new_hypothesis=4, variant=12))
        for r in rows:
            self.assertIn(r["paired_control"], r["controls"])
            self.assertEqual(r["card"], r["research_group"])
            for field in ("criterion", "calendar", "entry", "exit", "sizing", "hypothesis", "difference"):
                self.assertTrue(r[field])
        for lot in (17, 18):
            group = [r for r in rows if r["research_batch"] == lot]
            self.assertEqual(Counter(r["family"] for r in group), dict.fromkeys("HFBE", 2))

    def test_core_factorial_design_and_full_parent_order_stream(self):
        rows = wave.allocation_configs()
        parents = {r["id"]: r for r in wave.configs() if r["research_batch"] == 17}
        self.assertEqual(len({r["id"] for r in rows}), 16)
        self.assertEqual(set(parents), {r["paired_control"] for r in rows})
        bars = fixture()
        original = {name: wave.build_orders(bars, cfg) for name, cfg in parents.items()}
        for lot in (19, 20):
            selected = [r for r in rows if r["research_batch"] == lot]
            self.assertEqual(Counter(r["family"] for r in selected), dict.fromkeys("HFBE", 2))
            self.assertEqual({r["research_kind"] for r in selected}, {"variant"})
        for row in rows:
            with self.subTest(cfg=row["id"]):
                parent_id = row["paired_control"]
                core = row["params"]["core"]
                self.assertEqual(row["controls"], [parent_id])
                self.assertEqual(row["params"]["parent"], parent_id)
                self.assertEqual(row["calendar"], parents[parent_id]["calendar"])
                self.assertEqual(row["costs"], parents[parent_id]["costs"])
                self.assertTrue(row["risk"])
                actual = wave.build_orders(bars, row)
                self.assertEqual(actual.keys(), original[parent_id].keys())
                for t, parent in original[parent_id].items():
                    self.assertEqual(actual[t], dict(parent, target=core + (1 - core) * parent["target"]))

    def test_core_keeps_intermediate_weights_and_respects_registry(self):
        orders = {100: dict(target=0., decision_time=99),
                  200: dict(target=.5, decision_time=199, valid_until=210., style="target"),
                  300: dict(target=1., decision_time=299, valid_until=310.)}
        for core in (.125, .25):
            params = dict(parent="G114-01-LF", core=core)
            with patch.object(wave, "build_orders", return_value=orders):
                actual = wave._core_orders({}, "G118", params)
            self.assertEqual([o["target"] for o in actual.values()], [core, (1 + core) / 2, 1.])
            self.assertNotIn("valid_until", actual[100])
            self.assertEqual(actual[200]["valid_until"], 210.)
        for bad in (dict(parent="G114-03-LF", core=.125), dict(parent="G111-01-LF", core=.25),
                    dict(parent="G114-01-LF", core=1.)):
            with self.assertRaises(ValueError):
                wave._core_orders({}, "G118", bad)

    def test_every_order_available_at_prefix(self):
        bars = fixture()
        cut = (date(2015, 8, 17) - wave.EPOCH).days * wave.D + 8 * wave.H
        prefix = {key: series[bars["time"] <= cut] for key, series in bars.items()}
        for row in wave.configs() + wave.allocation_configs():
            with self.subTest(cfg=row["id"]):
                whole = wave.build_orders(bars, row)
                short = wave.build_orders(prefix, row)
                self.assertTrue(short)
                self.assertEqual(short, {t: order for t, order in whole.items() if t <= cut})
                self.assertTrue(all(order["decision_time"] <= t for t, order in whole.items()))

    def test_knn_distance_and_embargo(self):
        p = dict(neighbors=5, threshold=.001)
        const = np.full(281, 1500.)
        self.assertEqual(wave._neighbors(const, p)[265], 0.)
        growth = 1500 * np.exp(.001 * np.arange(281))
        prediction = wave._neighbors(growth, p)
        np.testing.assert_array_equal(np.flatnonzero(np.isfinite(prediction)), [265, 270, 275, 280])
        np.testing.assert_array_equal(prediction[np.isfinite(prediction)], 1.)
        # Le etichette terminano entro il giorno 260. Il crollo al 265 altera solo lo stato
        # della domanda; tutti i vicini di allenamento conservano gli stessi esiti positivi.
        growth[265:] *= .5
        self.assertEqual(wave._neighbors(growth, p)[265], 1.)

    def test_calendar_trains_on_same_half_and_prior_close_only(self):
        bars = fixture()
        hours, _, days, *_, _ = wave.daily_view(bars)
        halves = np.array([wave._half(d) for d in days])
        mapped = {part: 1000. if part % 2 == 0 else 900. for part in np.unique(halves)}
        closes = np.array([mapped[h] for h in halves])
        orders = wave._season(hours, days, closes, dict(months=12, fraction=.6))
        first = min(halves)
        for order in orders.values():
            half = wave._half(order["decision_time"] // wave.D)
            if half <= first + 24:
                continue
            self.assertEqual(order["target"], float(half % 2 == 0))
            self.assertEqual(order["valid_until"], wave._boundary(half + 1) - .001)

    def test_short_weekday_is_skipped_but_stale_eligible_day_invalidates_window(self):
        bars = fixture()
        dates = np.unique(bars["time"] // wave.D)[:14]
        # Il secondo feriale contiene solo undici H1. L'ottavo resta nel calendario
        # con quindici H1, ma solo undici hanno un ultimo tick abbastanza recente.
        short = (bars["time"] // wave.D == dates[1]) & (bars["time"] % wave.D >= 11 * wave.H)
        keep = (bars["time"] // wave.D <= dates[-1]) & ~short
        bars = {k: v[keep] for k, v in bars.items()}
        stale = (bars["time"] // wave.D == dates[7]) & (bars["time"] % wave.D < 4 * wave.H)
        bars["last_tick_utc"][stale] -= 150
        cfg = next(r for r in wave.configs() if r["id"] == "G114-01-LF")
        orders = wave.build_orders(bars, cfg)
        days_decided = {int(o["decision_time"] // wave.D) - 1 for o in orders.values()}
        self.assertEqual(days_decided, set(dates[[5, 6, 12]]))

    def test_quote_weights_and_realized_jump(self):
        h = np.arange(14) * wave.H
        bars = dict(first_tick_utc=h + 1., last_tick_utc=h + wave.H - 1.,
                    ticks=np.r_[100, np.ones(13)])
        changes = np.r_[-.05, .001, np.zeros(12)]
        mid = [np.repeat(100., len(h)), None, None, 100. * np.exp(changes)]
        f, rv, jumps = wave._activity(bars, h, mid, [0])
        self.assertAlmostEqual(f[0], 7. / 113.)
        self.assertAlmostEqual(rv[0], .05**2 + .001**2)
        self.assertAlmostEqual(jumps[0], rv[0] - np.pi / 2 * 14 / 13 * .05 * .001)
        bars["last_tick_utc"][:3] -= 121
        results = wave._activity(bars, h, mid, [0])
        self.assertTrue(all(np.isnan(x[0]) for x in results))


if __name__ == "__main__":
    unittest.main()
