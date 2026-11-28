"""Lotti 21–22. Si verificano scadenze, ritardi e flussi su dati sintetici."""
from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import patch

from lean.gold import engine, wave_execution_delay as wave
from lean.gold.astra_controls import independent_schedule
from tests.test_gold_engine import tiny
from tests.test_gold_wave_after_astra import fixture


class ExecutionDelay(unittest.TestCase):
    def test_two_mixed_batches_and_eight_prespecified_parents(self):
        rows = wave.configs()
        self.assertEqual(len({r["id"] for r in rows}), 16)
        self.assertEqual(len({r["paired_control"] for r in rows}), 8)
        expected = {r["id"]: r for r in wave.wave_after_astra.configs() if r["research_batch"] == 17}
        for batch, delay in ((21, 1), (22, 2)):
            group = [r for r in rows if r["research_batch"] == batch]
            self.assertEqual({r["paired_control"] for r in group}, set(expected))
            self.assertEqual(Counter(r["family"] for r in group), dict.fromkeys("HFBE", 2))
            for row in group:
                parent = expected[row["paired_control"]]
                self.assertEqual(row["research_kind"], "execution_control")
                self.assertEqual(row["params"], {"parent": parent["id"], "delay_hours": delay})
                self.assertEqual(row["costs"], parent["costs"])
                self.assertEqual(row["sizing"], parent["sizing"])

    def test_shift_once_from_requested_hour_and_keep_decision_and_expiry(self):
        t = 100 * wave.H
        incoming = {t: {"target": 1., "decision_time": t - 5 * wave.H, "valid_until": t + wave.H},
                    t + wave.H: {"target": 0.}}
        original = deepcopy(incoming)
        cfg = wave.configs()[0]
        with patch.object(wave.wave_after_astra, "build_orders", return_value=incoming) as parent:
            actual = wave.build_orders({}, cfg)
        self.assertEqual(parent.call_count, 1)
        self.assertEqual(parent.call_args.args[1]["id"], cfg["paired_control"])
        self.assertEqual(actual, {t + wave.H: original[t],
                                  t + 2 * wave.H: {"target": 0., "decision_time": t + wave.H}})
        self.assertEqual(incoming, original)
        for params in (dict(parent=cfg["paired_control"], delay_hours=3),
                       dict(parent="G115-01-LF", delay_hours=1),
                       dict(parent=cfg["paired_control"], delay_hours=True)):
            with self.subTest(params=params), self.assertRaises(ValueError):
                wave.build_orders({}, dict(cfg, params=params))

    def test_missing_open_expiry_collision_and_original_pac(self):
        bars = tiny(("2024-01-31T20:00", 100, 100), ("2024-01-31T21:00", 101, 101),
                    ("2024-02-01T00:00", 103, 103), ("2024-02-01T01:00", 105, 105),
                    ("2024-02-01T03:00", 107, 107))
        a, z = "2024-01-31", "2024-02-01"
        plan = engine.prepare(bars, a, z)
        t0, t1, t2, t3, _ = map(int, bars["time"])
        parent = {t0: {"target": 1., "decision_time": t0 - 2 * wave.H, "valid_until": t2 - 1},
                  t1: {"target": .5, "decision_time": t1 - 1, "valid_until": t2 + 1},
                  t3: {"target": 0., "decision_time": t3 - 1}}
        for hours in (1, 2):
            delayed = wave.delayed_requests(parent, hours)
            # Stessa trasformazione usata dal controllo indipendente G088/G104.
            reference = {t + hours * wave.H: order for t, order in parent.items()}
            self.assertEqual(delayed, reference)
            assigned, rejected = engine._assign_orders(plan, delayed)
            self.assertEqual((assigned, rejected), independent_schedule(plan, reference))
            self.assertEqual(rejected, int(hours == 2))
            self.assertEqual(assigned[2][1], .5)
            self.assertEqual(assigned[4][1], 0.)
            for monthly in (0, 500):
                for scenario in ("base", "adverse", "neutral"):
                    options = dict(monthly=monthly, scenario=scenario, plan=plan)
                    before = engine.evaluate(bars, parent, a, z, [], **options)
                    after = engine.evaluate(bars, delayed, a, z, [], **options)
                    self.assertEqual(before["pac"], after["pac"])
                    self.assertEqual([flow[:2] for flow in before["strategy"]["flows"]],
                                     [flow[:2] for flow in after["strategy"]["flows"]])
        # Se entrambe le richieste posticipate sono valide, l'ultima sostituisce la prima.
        parent[t0]["valid_until"] = t2 + 1
        assigned, rejected = engine._assign_orders(plan, wave.delayed_requests(parent, 2))
        self.assertEqual((rejected, assigned[2][1]), (1, .5))

    def test_all_variants_use_unshifted_parent_and_are_prefix_invariant(self):
        bars = fixture()
        cutoff = bars["time"][len(bars["time"]) * 4 // 5]
        end = bars["time"] + wave.H <= cutoff
        prefix = {k: v[end] for k, v in bars.items()}
        parents = {r["id"]: r for r in wave.wave_after_astra.configs() if r["research_batch"] == 17}
        orders = {p: wave.wave_after_astra.build_orders(bars, cfg) for p, cfg in parents.items()}
        for cfg in wave.configs():
            with self.subTest(config=cfg["id"]):
                delay = cfg["params"]["delay_hours"] * wave.H
                original = orders[cfg["paired_control"]]
                self.assertTrue(original)
                whole = wave.build_orders(bars, cfg)
                self.assertEqual(whole, {t + delay: order for t, order in original.items()})
                short = wave.build_orders(prefix, cfg)
                self.assertEqual({t: s for t, s in short.items() if t < cutoff},
                                 {t: s for t, s in whole.items() if t < cutoff})


if __name__ == "__main__":
    unittest.main()
