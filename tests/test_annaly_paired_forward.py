import json
from datetime import datetime, timezone
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from lean.astra_revision import annaly_forward as f
from lean.annaly.quotes import DT


class PairedForward(unittest.TestCase):
    def simulate(self, changed):
        now = datetime(2027, 1, 7, 2, tzinfo=timezone.utc)
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        source = (
            Path(__file__).resolve().parents[1]
            / "risultati/TRADEX-02/annaly-protocollo.json"
        )
        if not source.exists():
            source = (
                Path.home()
                / ".local/share/quant-monitor/annaly/ANNALY-PAIR-02/protocol.json"
            )
        shutil.copyfile(source, folder / "protocol.json")
        ticket = {
            "id": 1,
            "published": "2027-01-06T12:00:00+00:00",
            "observed": "2027-01-06T12:00:17+00:00",
            "edited": None,
            "text": "BUY GOLD 3599 - 3601\nSL: 3590\nTake Profit 1: 50-100 pips\nTake Profit 2: 200 pips\nTake Profit 3: 500 pips",
        }
        journal = [(ticket["observed"], "push", ticket)]
        if changed:
            when = "2027-01-06T12:00:27+00:00"
            journal.append(
                (
                    when,
                    "push",
                    dict(
                        ticket,
                        text=ticket["text"].replace("3590", "3588"),
                        edited="2027-01-06T12:00:26+00:00",
                        observed=when,
                    ),
                )
            )
        base = f.r.ms(ticket["published"])
        q = np.array(
            [
                (base + 1000, 3599.8, 3600.0),
                (base + 4000, 3608.0, 3608.2),
                (base + 19000, 3599.8, 3600.0),
                (base + 24000, 3605.1, 3605.3),
                (base + 30000, 3589.0, 3589.2),
            ],
            dtype=DT,
        )
        file = folder / "feed"
        q.tofile(file)
        with (
            patch.object(f, "PRIVATE", folder),
            patch.object(f.prospective, "read_versions", return_value=journal),
            patch.object(f.prospective, "collection", return_value=file),
        ):
            status = f.paired(folder, now=now)
        priv = json.loads((folder / "prospective-paths-and-fills.json").read_text())
        return status, priv

    def test_observed_fill_matched_rules_after_2026(self):
        status, private = self.simulate(False)
        self.assertEqual(status["measured_delay_seconds"]["push"]["median"], 17)
        a, b = (status["models"][n]["account"] for n in f.RULES)
        self.assertEqual([a["closed"], b["closed"]], [1, 1])
        self.assertLess(a["net_usd"], 0)
        self.assertGreater(b["net_usd"], 0)
        for row in private["realized"].values():
            self.assertEqual(row[0]["entry"], f.r.ms("2027-01-06T12:00:19+00:00"))
        self.assertEqual(
            status["matched_realized_prefixes"]["common_loser_to_winner"], 1
        )

    def test_unknown_revision_after_tp1_affects_only_unfinished_arm(self):
        status, _ = self.simulate(True)
        self.assertEqual(status["paths"]["distributed"], {"indeterminate_edit": 1})
        self.assertEqual(status["models"]["full_tp1_50"]["account"]["closed"], 1)
        self.assertEqual(status["models"]["distributed"]["status"], "censored_prefix")
        self.assertEqual(
            status["models"]["full_tp1_50"]["status"], "through_latest_quote"
        )
        self.assertIsNone(status["matched_realized_prefixes"])


if __name__ == "__main__":
    unittest.main()
