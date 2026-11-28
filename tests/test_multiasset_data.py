import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from lean.multiasset import data


class MultiassetDataTests(unittest.TestCase):
    def test_etc_requires_real_activity_and_same_day_conversion(self):
        raw = b"""<table class="tickdatatable"><tr><th>Date</th><th>Last price of the day</th>
        <th>Daily traded units</th><th>Turnover</th></tr>
        <tr><td>03.01.2024</td><td>100</td><td>1,005</td><td>20,000</td></tr>
        <tr><td>04.01.2024</td><td>99</td><td>0</td><td>0</td></tr>
        <tr><td>05.01.2024</td><td>101</td><td>3</td><td>300</td></tr></table>"""
        seen = date(2024, 1, 3)
        marks, excluded = data.xetra(raw, {seen: Decimal("1.1")})
        self.assertEqual(marks, {seen: Decimal(110)})
        self.assertEqual(excluded, {"without_trades": 1, "without_same_date_ecb": 1})

    def test_revisions_cannot_reprice_prior_observations(self):
        a, b, c = [date(2020, 2, d) for d in (3, 4, 5)]
        frozen = {a: Decimal("19"), b: Decimal("20")}
        result, audit = data.append_marks(frozen, {a: Decimal("18"), b: Decimal("20"), c: Decimal("24")})
        self.assertEqual(result, {**frozen, c: Decimal("24")})
        self.assertEqual(audit["overlap_revisions_kept_frozen"], 1)
        for new in ({c: Decimal(30)}, {b: Decimal(17)}):
            with self.assertRaisesRegex(ValueError, "bridge"):
                data.append_marks(frozen, new)

    def test_publish_is_atomic_replay_is_offline(self):
        start = date(2020, 1, 1)
        cutoff = start + timedelta(days=301)
        assets = data.source_urls(cutoff)
        initial = {start + timedelta(days=i): Decimal(100 + i) for i in range(301)}
        market = {asset: initial.copy() for asset in assets}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(data, "fetch", return_value=b"fixture"), \
                mock.patch.object(data, "decode_markets", return_value=(market, {})):
            root = Path(d)
            doc = data.refresh(root, cutoff - timedelta(days=1))
            self.assertEqual(doc, data.refresh(root, cutoff - timedelta(days=1)))
            original = (root / "daily").resolve()
            self.assertEqual(data.verify(root), 1)
            with mock.patch.object(data, "fetch", side_effect=TimeoutError):
                with self.assertRaises(TimeoutError):
                    data.refresh(root, cutoff)
            self.assertEqual((root / "daily").resolve(), original)
            for marks in market.values():
                marks[cutoff] = Decimal(402)
            newer = data.refresh(root, cutoff)
            self.assertEqual(newer["previous"], doc["version"])
            self.assertEqual(data.verify(root), 2)
            self.assertTrue((original / "GLOBAL.csv").read_bytes().endswith(b",,,400\n"))
            with self.assertRaisesRegex(ValueError, "separate root"):
                data.refresh(root, cutoff - timedelta(days=1))
            with (root / "daily/ETH.csv").open("ab") as f:
                f.write(b"damaged")
            with self.assertRaisesRegex(ValueError, "replay"):
                data.verify(root)

    def test_rejects_incomplete_crypto_and_nonstandard_equity_schema(self):
        row = {"time": "2023-01-01T00:00:00.000000000Z", "asset": "btc", "PriceUSD": "1"}
        later = dict(row, time="2023-01-03T00:00:00.000000000Z")
        with self.assertRaisesRegex(ValueError, "Missing calendar"):
            data.crypto(json.dumps({"data": [row, later]}), "BTC")
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            data.equity(json.dumps({"schemaVersion": 2}), "VT")


if __name__ == "__main__":
    unittest.main()
