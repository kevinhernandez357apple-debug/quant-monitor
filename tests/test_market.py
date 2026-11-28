import lzma
import unittest
from datetime import UTC, datetime, timedelta
from quant_monitor.market import RECORD, decode
from quant_monitor.histdata import bid_rows


class MarketData(unittest.TestCase):
    def test_histdata_conflicts_and_fixed_est(self):
        day = datetime(2026, 10, 1, tzinfo=UTC)
        payload = (b"20261001 100000;5;7;4;6;0\n20261001 100100;6;8;6;8;0\n"
                   b"20261001 100000;5;8;4;6;0\n20261001 100100;6;8;6;8;0\n")
        rows, conflicts = bid_rows("XAUUSD", day.date(), payload)
        self.assertEqual((len(rows), conflicts), (1,1))
        self.assertEqual(rows[0][1], day.replace(hour=15, minute=1))

    def test_side_file_ohlc_and_closed_intervals(self):
        day = datetime(2026, 11, 20, tzinfo=UTC)
        raw = b"".join(RECORD.pack(*r) for r in [
            (0, 101, 102, 100, 103, 2), (60, 102, 102, 102, 102, 0),
            (120, 102, 101, 100, 104, 1)])
        self.assertEqual(decode(lzma.compress(raw), day.date(), day+timedelta(seconds=125)),
                         [(day, 101, 103, 100, 102, 2)])

    def test_malformed_price_or_record_is_rejected(self):
        day = datetime(2026, 11, 20, tzinfo=UTC)
        for raw in (b"x", RECORD.pack(0, 100, 99, 100, 101, 1)):
            with self.assertRaises(ValueError):
                decode(lzma.compress(raw), day.date(), day+timedelta(days=1))
