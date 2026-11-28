import csv
import gzip
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from lean.forex.fxdata import compile_reducer, reduce_month, regular_hour, scan


class FxPairedHours(TestCase):
    def test_real_open_close_ties_inversions_and_invalid_minutes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for dirname in ("archives", "shards"):
                (root/dirname).mkdir()
            name = "DAT_ASCII_EURUSD_T_201003"
            lines = [
                "20100301 020003000,1.03 ,1.04 ,0",
                "20100301 020002500,1.01,1.02,0",  # 0.5 s inversion allowed
                "20100301 020003000,1.03,1.04,0",
                "20100301 020003000,1.03,1.04,0",  # exact duplicate changes no OHLC
                "20100301 020003000,1.05,1.06,0",  # equal-time last quote takes precedence
                "20100301 020100000,2,1,0",  # crossed: entire minute withheld
                "20100301 020200000,8,9,0",
                "20100301 020400000,1.04,1.05,0",
                "20100301 020200500,9,10,0",  # stale replay invalidates 02:02
                "20100301 020500000,1.015,1.025,0",
            ]
            with ZipFile(root/"archives"/(name+".zip"), "w") as z:
                z.writestr(name+".csv", "\n".join(lines)+"\n")
            binary = compile_reducer(root/"shards")
            shard, meta = reduce_month(root, "EURUSD", date(2010,3,1), binary, False)
            self.assertEqual([meta[k] for k in ("ticks","inversions","late_over_1s","invalid_prices",
                             "adjacent_identical_quotes","excluded_minutes")], [10,2,1,1,1,2])
            target = root/"out.csv.gz"
            scan(target, [(shard,meta)], "EURUSD",datetime(2010,4,1,6,tzinfo=UTC))
            with gzip.open(target,"rt") as f:
                row, = list(csv.DictReader(f))
            self.assertEqual(row["time"], "2010-03-01T07:00:00.000Z")
            self.assertEqual(row["first_tick_utc"], "2010-03-01T07:00:02.500Z")
            self.assertEqual(row["last_tick_utc"], "2010-03-01T07:05:00.000Z")
            self.assertEqual([row[k] for k in ("bid_open","bid_high","bid_low","bid_close","ask_high")],
                             ["1.01","1.05","1.01","1.015","1.06"])
            self.assertEqual(row["minutes_rejected"], "2")
            self.assertEqual(row["ticks"], "7")

    def test_regular_session_sundays_switch_with_us_dst(self):
        self.assertFalse(regular_hour(datetime(2022,3,6,21,tzinfo=UTC)))
        self.assertTrue(regular_hour(datetime(2022,3,6,22,tzinfo=UTC)))
        self.assertTrue(regular_hour(datetime(2022,3,13,21,tzinfo=UTC)))
