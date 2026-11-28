import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile


class LeanQuoteImport(TestCase):
    def test_two_source_months_share_one_utc_file_and_incomplete_tail_is_dropped(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for month, fields in (
                ("202610", ["20261031 235900000,100,101,0"]),
                ("202611", ["20261101 000000000,102,103,0", "20261101 000100000,104,105,0"]),
            ):
                name = f"DAT_ASCII_XAUUSD_T_{month}"
                with ZipFile(root / (name + ".zip"), "w") as z:
                    z.writestr(name + ".csv", "\n".join(fields) + "\n")
            data = root / "data"
            result = subprocess.run([sys.executable, "-m", "quant_monitor.lean_quotes",
                                     "--start-month", "2026-10", "--end-month", "2026-11",
                                     "--as-of", "2026-11-27T00:00:00+00:00", "--data", str(data),
                                     "--archive-dir", str(root), "--workers", "1"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            quotes = data / "cfd/oanda/minute/xauusd"
            with ZipFile(quotes / "20261101_quote.zip") as z:
                rows = z.read("20261101_xauusd_minute_quote.csv").decode().splitlines()
            self.assertEqual(rows, ["17940000,100,100,100,100,0,101,101,101,101,0",
                                    "18000000,102,102,102,102,0,103,103,103,103,0"])
            manifest = json.loads((quotes / "quant-monitor-manifest.json").read_text())
            self.assertEqual([x["excluded"] for x in manifest["sources"]], [0, 1])
            self.assertEqual(manifest["as_of_utc"], "2026-11-27T00:00:00+00:00")
