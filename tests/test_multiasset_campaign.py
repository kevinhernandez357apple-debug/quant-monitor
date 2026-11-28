import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from lean.multiasset import campaign as c


class CampaignTest(unittest.TestCase):
    def setUp(self):
        self.policy = c.read(c.POLICY)

    def test_parent_selection_uses_only_development(self):
        train = dict(delta_own=5,delta_global=-3,strategy=dict(fees=250,orders=90,max_dd=0.4))
        row = {"scenarios":{t:{"train":train,"holdout":object(),"full":object()} for t in ("base","stress")}}
        values = c.training(row)
        parent={"id":"P","batch":1,"asset":"BTC","method":"sma","params":{"slow":200,"fast":1}}
        specs,reasons=c.review(1,{"P":parent},{},{"P":values},self.policy)
        self.assertEqual([x["batch"] for x in specs],[9,9])
        self.assertEqual(specs[0]["confirm_days"],3)
        self.assertEqual(specs[1]["weight_cap"],.75)
        self.assertNotIn("confirm_days",parent)
        self.assertEqual(reasons[0]["evidence"],values)

    def test_continuation_requires_both_tariffs_and_new_mechanism(self):
        base = dict(dd=.4,fees=200,delta_own=400)
        old = dict(base=base,stress=base)
        better=dict(base=dict(base,dd=.34,fees=160),stress=dict(base,dd=.38,fees=190))
        self.assertFalse(c.passed("risk",better,old))
        self.assertFalse(c.passed("turnover",better,old))
        better["stress"] = dict(base,dd=.33,fees=160)
        self.assertTrue(c.passed("risk",better,old))
        self.assertTrue(c.passed("turnover",better,old))

    def test_market_revisions_keep_original_closes_for_forward(self):
        with tempfile.TemporaryDirectory() as tmp,mock.patch.object(c.design,"ASSETS",("A",)):
            root=Path(tmp)
            for name,rows in (("data-snapshot","2020-01-01,4\n"),("today","2020-01-01,9\n2020-01-02,10\n")):
                folder=root/name
                folder.mkdir()
                (folder/"A.csv").write_text("date,close\n"+rows)
            version=c.live_vintage(root,root/"today")
            self.assertEqual((version/"A.csv").read_text(),"date,close\n2020-01-01,4\n2020-01-02,10\n")
            self.assertEqual(c.live_vintage(root,root/"today"),version)
            self.assertEqual(len(list((root/"monitor/vintages").glob("*.json"))),1)
