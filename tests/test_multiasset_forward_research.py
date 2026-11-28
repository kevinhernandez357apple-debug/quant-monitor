from copy import deepcopy
from datetime import date, datetime, time, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from lean.multiasset import design, forward_research as forward


class ProspectiveFloor(unittest.TestCase):
    selection = date(2027, 2, 1)

    def at(self, day):
        return datetime.combine(self.selection + timedelta(days=day), time(12), timezone.utc)

    def prepare(self, root):
        daily = root / "daily"
        daily.mkdir()
        specs = []
        for a in design.ASSETS:
            # Every synthetic market trades every day. All prices grow; the 40% parent trails its PAC.
            specs.append({"id": "fixture-" + a, "asset": a, "batch": 1, "method": "passive",
                          "params": {}, "weight_cap": 0.40})
            with (daily / f"{a}.csv").open("w") as f:
                f.write("date,close\n")
                for n in range(-360, 221):
                    d = self.selection + timedelta(days=n)
                    f.write(f"{d},{100 * 1.003 ** n:.12f}\n")
        p = deepcopy(design.PROTOCOL)
        p["holding_cost_apr"] = {"GOLD_ETC": {"base": .0036, "stress": .0036}}
        design.freeze(root / "prereg/effective-96-v2.json", specs, p)
        (root / "monitor").mkdir()
        records = [{"id": c["id"], "asset": c["asset"]} for c in specs]
        (root / "monitor/selection.json").write_text(json.dumps({"utc": self.at(0).isoformat(), "candidates": records}))
        self.assertEqual(forward.run(root, daily, now=self.at(0))["observations"], 0)
        return daily

    def test_future_only_resume_two_costs_and_quarter_cap(self):
        with TemporaryDirectory() as tmp:
            r = Path(tmp)
            daily = self.prepare(r)
            self.assertEqual(forward.run(r, daily, now=self.at(63))["preregistered"], 0)
            receipt = forward.run(r, daily, now=self.at(64))
            self.assertEqual((receipt["preregistered"], receipt["tested"]), (7, 0))
            hit = r / "forward-research/windows/0001.json"
            original = hit.read_bytes()
            self.assertEqual(forward.run(r, daily, now=self.at(65))["preregistered"], 7)
            self.assertEqual(original, hit.read_bytes())
            at126 = forward.run(r, daily, now=self.at(127))
            self.assertEqual((at126["preregistered"], at126["tested"]), (7, 0))
            self.assertEqual(json.loads((hit.parent / "0002.json").read_text())["proposals"], [])
            complete = forward.run(r, daily, now=self.at(128))
            self.assertEqual(complete["tested"], 7)
            report = json.loads((r / "forward-research/outcomes/F0001-GLOBAL.json").read_text())
            self.assertEqual(report["start"], (self.selection + timedelta(days=65)).isoformat())
            self.assertEqual(report["end"], (self.selection + timedelta(days=127)).isoformat())
            self.assertEqual(set(report["scenarios"]), {"base", "stress"})
            self.assertTrue(all(v["delta_parent"] > 0 for v in report["scenarios"].values()))
            self.assertFalse(report["passed"])  # The passive asset still wins.
            self.assertEqual(forward.run(r, daily, now=self.at(128)), complete)

    def test_catchup_skips_closed_slab_and_detects_corruption(self):
        with TemporaryDirectory() as tmp:
            r = Path(tmp)
            daily = self.prepare(r)
            state = forward.run(r, daily, now=self.at(66))
            self.assertEqual((state["missed_windows"], state["preregistered"]), ([1], 0))
            p = r / "forward-research/windows/0001.json"
            p.write_text(p.read_text().replace("missed", "reviewed"))
            with self.assertRaisesRegex(ValueError, "alterata|discordante"):
                forward.run(r, daily, now=self.at(67))
