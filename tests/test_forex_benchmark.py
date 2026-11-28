import csv
import io
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from lean.forex.benchmark import WEEKDAYS, export_series, freeze, sessions


class ForexBenchmarkTest(unittest.TestCase):
    def setUp(self):
        self.calendar = {
            "exchangeTimeZone": "America/New_York",
            "holidays": ["11/26/2026"],
            "earlyCloses": {"11/27/2026": "13:00:00"},
        }
        for day in WEEKDAYS[:5]:
            self.calendar[day] = [
                {"state": "market", "start": "09:30:00", "end": "16:00:00"},
                {"state": "postmarket", "start": "16:00:00", "end": "20:00:00"},
            ]
        for day in WEEKDAYS[5:]:
            self.calendar[day] = []

    def sample(self):
        return {
            "ticker": "VT", "schemaVersion": 1, "source": {"tri": "ETFIQ"},
            "cite": {"etfiq_fields": ["tri"]}, "checks": {}, "gaps": [],
            "dates": ["2026-11-25", "2026-11-27"], "count": 2,
            "first": "2026-11-25", "last": "2026-11-27", "asOf": "2026-11-27",
            "base": {"on": "2026-11-25", "tri": 100}, "tri": [100., 102.],
            "close": [50., 51.],
        }

    def test_daylight_saving_and_shortened_session(self):
        hours = sessions(self.calendar, date(2026, 10, 30), date(2026, 11, 27))
        self.assertEqual(hours[date(2026, 10, 30)].hour, 20)
        self.assertEqual(hours[date(2026, 11, 2)].hour, 21)
        self.assertNotIn(date(2026, 11, 26), hours)
        self.assertEqual(hours[date(2026, 11, 27)].hour, 18)

    def test_export_uses_total_return_only(self):
        payload = self.sample()
        payload["close"] = [50., 49.]  # These raw prices are not the total return index.
        raw, checks = export_series(payload, self.calendar, date(2026, 11, 27))
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        self.assertEqual(rows[1]["adjusted_close"], "102.0")
        self.assertEqual(rows[1]["close_utc"], "2026-11-27T18:00:00+00:00")
        self.assertEqual(checks["missing_sessions_inside_coverage"], 0)
        self.assertEqual(checks["early_closes"], 1)

    def test_rejects_missing_session_and_future_snapshot(self):
        payload = self.sample()
        with self.assertRaisesRegex(ValueError, "as-of"):
            export_series(payload, self.calendar, date(2026, 11, 25))
        self.calendar["holidays"] = []
        with self.assertRaisesRegex(ValueError, "missing"):
            export_series(payload, self.calendar, date(2026, 11, 27))

    def test_dividend_crosscheck_matches_cash_on_ex_date(self):
        payload = self.sample()
        payload.update(dates=["2016-06-13", "2016-06-14"], first="2016-06-13",
                       last="2016-06-14", asOf="2016-06-14",
                       base={"on": "2016-06-13", "tri": 100}, close=[48.0, 47.534],
                       tri=[100.0, 100.0])
        export_series(payload, self.calendar, date(2016, 6, 14))
        payload["tri"][1] = 99.0
        with self.assertRaisesRegex(ValueError, "distribution"):
            export_series(payload, self.calendar, date(2016, 6, 14))

    def test_snapshot_conflict_preserves_original(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "nested/vt.csv"
            freeze(path, b"snapshot A")
            freeze(path, b"snapshot A")
            with self.assertRaisesRegex(ValueError, "different snapshot"):
                freeze(path, b"snapshot B")
            self.assertEqual(path.read_bytes(), b"snapshot A")


if __name__ == "__main__":
    unittest.main()
