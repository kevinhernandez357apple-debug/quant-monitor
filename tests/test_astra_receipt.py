import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from lean.astra_revision.prospective import asof
from lean.annaly.arrival import append


class TestArrival(unittest.TestCase):
    def test_observed_clock_and_revision(self):
        template = "BUY GOLD 3600 - 3601\nTake Profit 1: 50-100 pips\nTake Profit 2: 200 pips\nTake Profit 3: 500 pips\nSL: 3599"
        base = {
            "id": 1,
            "published": "2026-12-01T01:00:00+00:00",
            "edited": None,
            "text": template,
        }
        first = "2026-12-01T01:00:17+00:00"
        change = "2026-12-01T01:01:02+00:00"
        revised = dict(
            base,
            text=template.replace("3599", "3598"),
            edited="2026-12-01T01:01:00+00:00",
        )
        events = [
            (first, "push", base),
            (first, "poll", base),
            (change, "push", revised),
        ]
        tickets, cuts, counts, lags = asof(events)
        self.assertEqual(tickets[1]["available"], first)
        self.assertEqual(tickets[1]["stop"], 3599)
        self.assertIn(1, cuts)
        self.assertEqual(lags, [17, 2])
        self.assertEqual(counts, {"push": 2})
        self.assertEqual(len(asof([(change, "poll", revised)])[0]), 0)

    def test_caught_up_redeliveries_and_reverted_revision(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "arrivals"
            for pts, value in [(1, "A"), (1, "A"), (2, "B"), (3, "A")]:
                append(
                    f,
                    dict(id=123, text=value, observed="2026-11-28T00:00:00+00:00"),
                    "edit",
                    pts,
                )
            db = sqlite3.connect(f)
            try:
                self.assertEqual(
                    [
                        json.loads(v[0])["text"]
                        for v in db.execute("SELECT payload FROM arrivals ORDER BY seq")
                    ],
                    ["A", "B", "A"],
                )
            finally:
                db.close()
