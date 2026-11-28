from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from quant_monitor.lean_hourly import build_hourly


class HourlyQuotes(TestCase):
    def test_bid_ask_ohlc_sparse_hours_and_safe_rebuild(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            day = root / "cfd/oanda/minute/xauusd/20260827_quote.zip"
            day.parent.mkdir(parents=True)

            def write_minutes(rows):
                with ZipFile(day, "w") as archive:
                    archive.writestr("20260827_xauusd_minute_quote.csv", rows)

            rows = ("60000,10,14,8,11,2,13,17,12,15,3\n"
                    "3540000,11,12,7,9,3,15,16,11,12,4\n"
                    "7200000,9,11,8,10,1,12,14,11,13,2\n")
            write_minutes(rows)
            result, hours, minutes = build_hourly(root)
            self.assertEqual((hours, minutes), (2, 3))
            with ZipFile(result) as archive:
                self.assertEqual(archive.read("xauusd.csv").decode(), (
                    "20260827 00:00,10,14,7,9,3,13,17,11,12,4\n"
                    "20260827 02:00,9,11,8,10,1,12,14,11,13,2\n"))
            original = result.read_bytes()
            build_hourly(root)
            self.assertEqual(result.read_bytes(), original)
            write_minutes(rows + rows.splitlines()[0] + "\n")
            with self.assertRaises(ValueError):
                build_hourly(root)
            self.assertEqual(result.read_bytes(), original)
