import sqlite3
import unittest
from lean.annaly.ledger import base, build_ticket, claims, parse_event
from lean.annaly.evidence import daily
from lean.annaly.watch import save


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.row = {
            "id": 1,
            "text": "",
            "published": "2026-10-12T14:00:00+00:00",
            "edited": "2026-10-12T14:20:00+00:00",
            "observed": "2026-11-28T16:00:00+00:00",
        }

    def test_signal_age(self):
        self.assertEqual(base(self.row)["available"], self.row["edited"])
        self.row["edited"] = None
        self.assertEqual(base(self.row)["available"], self.row["published"])

    def test_malformed_stops_are_preserved(self):
        t = "BUY GOLD 1001 - 1002\nStop Loss 1005\nTake Profit 1 : 50-100 pips\nTake Profit 2 : 200 pips\nTake Profit 3 : 500 pips"
        r = build_ticket(self.row, t)
        self.assertFalse(r["valid_stop"])
        self.assertTrue(r["target_template_valid"])

    def test_conditional_update_only(self):
        self.assertEqual(
            parse_event(self.row, "Close at 1234")[0]["kind"], "close_at_price"
        )
        self.assertEqual(parse_event(self.row, "All TP SET 1234")[0]["scope"], "all")
        self.assertEqual(
            claims("170 pips. Close half and wait for 200 pips")["pips_mentions"],
            [170.0],
        )

    def test_ledger_immutable_observations(self):
        db = sqlite3.connect(":memory:")
        db.execute(
            "CREATE TABLE versions(seq INTEGER PRIMARY KEY,post_id INTEGER,observed TEXT,hash TEXT,payload TEXT)"
        )
        self.assertTrue(save(db, self.row))
        self.assertFalse(save(db, {**self.row, "observed": "tomorrow"}))
        self.assertTrue(save(db, {**self.row, "text": "new stop"}))
        self.assertEqual(db.execute("select count(*) from versions").fetchone()[0], 2)

    def test_daily_signed_pips_and_scope(self):
        d = daily(
            {
                **self.row,
                "text": "GOLD PROFIT RECAP (12/10/2026)\nTOTAL PROFIT: +15 pips\n"
                "BUY GOLD 1000 - 1001: +20 pips\nSELL GOLD 1002 - 1003: -5 pips\n2 signals: 1 Win | 1 Lose | Winrate: 50%\nVIP",
            }
        )
        self.assertEqual(sum(x["pips"] for x in d["line_items"]), 15)
        self.assertTrue(d["scope_vip"])
        self.assertEqual(d["counts"], [2, 1, 1])


if __name__ == "__main__":
    unittest.main()
