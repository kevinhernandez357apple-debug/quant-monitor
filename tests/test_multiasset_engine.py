from copy import deepcopy
from datetime import date, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from lean.multiasset import design, engine


def fixture(size=1400):
    dates = [date(2017, 1, 1) + timedelta(days=i) for i in range(size)]
    x = np.arange(size, dtype=float)
    return engine.Series(dates, 100 + .02 * x + 3 * np.sin(x / 7))


class MultiassetChecks(unittest.TestCase):
    def test_initial_96_and_all_prefixes(self):
        configs = design.initial()
        self.assertEqual(96, len({c["id"] for c in configs}))
        self.assertEqual([12] * 8, [sum(c["batch"] == i for c in configs) for i in range(1, 9)])
        s = fixture(430)
        for c in configs:
            w = engine.targets(s, c)
            self.assertTrue(np.all((0 <= w) & (w <= 1)))
            for n in (252, 329):
                np.testing.assert_array_equal(engine.targets(engine.Series(s.dates[:n], s.prices[:n]), c), w[:n])

    def test_next_close_fills_and_costs(self):
        s = fixture(400)
        s.prices.fill(100)
        i = 360
        s.prices[i:i + 3] = [100, 200, 300]
        weights = np.zeros(400)
        weights[i:i + 3] = 1
        result = engine.simulate(s, weights, s.dates[i], s.dates[i + 2], (0, 0), 10000, 0)
        self.assertAlmostEqual(result["end_nav"], 15000)
        self.assertEqual(result["orders"], 1)
        np.testing.assert_almost_equal(result["twr"], .5)
        fixed = engine.simulate(s, weights, s.dates[i], s.dates[i + 2], (0, 2), 10000, 0)
        self.assertAlmostEqual(fixed["end_nav"], 9998 * 1.5 - 2)
        self.assertAlmostEqual(fixed["fees"], 2)
        self.assertAlmostEqual(fixed["closing_reserve"], 2)

    def test_zero_return_external_flows_and_fx_drag(self):
        s = fixture(750)
        s.prices.fill(100)
        begin, end = date(2018, 1, 1), date(2018, 12, 31)
        passive = np.ones(750)
        neutral = engine.simulate(s, passive, begin, end, (0, 0), 10000, 500)
        self.assertAlmostEqual(neutral["end_nav"], 15500)
        self.assertEqual(neutral["max_dd"], 0)
        self.assertEqual(neutral["orders"], 12)
        self.assertEqual(neutral["years"]["2018"], 0)
        drag = engine.simulate(s, passive, begin, end, (0, 0), 10000, 500, holding_apr=.02)
        self.assertGreater(drag["carry"], 200)
        self.assertAlmostEqual(drag["end_nav"] + drag["carry"], 15500)

    def test_vintages_and_confirmation(self):
        configs = design.initial()
        with TemporaryDirectory() as d:
            path = Path(d) / "plan.json"
            a = design.freeze(path, configs)
            self.assertEqual(a, design.freeze(path, configs))
            with self.assertRaises(ValueError):
                design.freeze(path, configs[1:])
            path.write_text(path.read_text().replace("10000", "90000"))
            with self.assertRaises(ValueError):
                design.read_design(path)
        s = fixture(640)
        cfg = {**configs[0], "weight_cap": .5}
        self.assertLessEqual(max(engine.targets(s, cfg)), .5)
        raw = engine.targets(s, cfg)
        filtered = engine.targets(s, {**cfg, "confirm_days": 3})
        first = np.flatnonzero(raw)[0]
        self.assertEqual(list(filtered[first:first + 3]), [0, 0, .5])

    def test_round_trip_immutable_batch_with_realistic_io(self):
        s = fixture()
        cfg = {"asset": "GLOBAL", "method": "passive", "params": {}, "batch": 1, "id": "synthetic"}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "GLOBAL.csv").write_text("date,close\n" + "".join(f"{d},{p}\n" for d, p in zip(s.dates,s.prices)))
            protocol = deepcopy(design.PROTOCOL)
            protocol["windows"] = {w: ["2018-01-01", "2018-12-31"] for w in ("train", "holdout", "full")}
            protocol["asset_windows"] = {"GLOBAL": {w: ["2019-01-01", "2019-12-31"] for w in protocol["windows"]}}
            path = root / "prereg/design.json"
            design.freeze(path, [cfg], protocol)
            obj = engine.execute(path, 1, root, root)
            full = obj["configs"][0]["scenarios"]["base"]["full"]
            self.assertEqual(full["complete_years"], ["2019"])
            self.assertEqual(full["strategy"], full["own"])
            self.assertEqual(full["strategy"], full["global"])
            self.assertEqual(full["strategy"]["carry"], 0)
            self.assertEqual(0, full["delta_global"])
            self.assertFalse(full["beats_both"])
            self.assertEqual(obj["sha256"], engine.execute(path, 1, root, root)["sha256"])
            p = root / "batches/001.json"
            altered = json.loads(p.read_text())
            altered["configs"].clear()
            p.write_text(json.dumps(altered))
            with self.assertRaises(ValueError):
                engine.execute(path, 1, root, root)
