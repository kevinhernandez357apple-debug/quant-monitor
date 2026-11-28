import gzip
import json
from datetime import date, timedelta
from pathlib import Path
import sqlite3
import tempfile
import unittest

try:
    import numpy as np
except ImportError as exc:
    raise unittest.SkipTest("NumPy richiesto dal test GOLD") from exc

from lean.gold.inference import BLOCK,bootstrap,draws,frontier,update,weekday_excess


def book():
    a,p=[],[]
    first=date(2016,12,30)
    for i in range(74):
        day=(first+timedelta(days=i)).isoformat()
        a.append([day,10000,0,1.02 if i>=2 else 1.])
        p.append([day,10000,0,1.])
    return a,p


class GoldInference(unittest.TestCase):
    def test_weekend_is_attributed_to_next_weekday(self):
        a,p=book()
        ds,y=weekday_excess(a,p)
        self.assertEqual(date.fromordinal(int(ds[0])),date(2017,1,2))
        self.assertAlmostEqual(y[0],np.log(1.02))
        self.assertAlmostEqual(y.sum(),np.log(1.02))

    def test_block_remainder_reconstruction_and_replicate_dependence(self):
        x=np.exp(np.linspace(-1,1,51))
        d=draws(len(x))
        expected=[]
        for seq in d:
            idx=(seq[:,None]+np.arange(BLOCK)[None,:]).ravel()[:len(x)]%len(x)
            expected.append(float(x[idx].mean()))
        np.testing.assert_allclose(bootstrap(x,d),expected)
        np.testing.assert_allclose(bootstrap(-x,d),-bootstrap(x,d))

    def test_one_two_configurations_immutable_idempotent(self):
        a,p=book()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            db=sqlite3.connect(":memory:")
            self.addCleanup(db.close)
            db.execute("CREATE TABLE jobs(id TEXT,status TEXT,artifact TEXT)")
            db.execute("INSERT INTO jobs VALUES(?,?,?)",("superseded","paused",None))
            (root/"jobs").mkdir()
            for name,family,d in [("one","A",1),("two","B",-1)]:
                job=root/"jobs"/name
                job.mkdir()
                compare={"years_won":[2017],"years_lost":[],"worst_excess_pp":.3,
                         "end_delta_usd":d,"passed":d>0}
                run={"comparison":compare,"strategy":{"summary":{"drawdown":.1,"turnover":100.,"costs":{"funding":1.}}}}
                record={"id":name,"config":name,"family":family,"source_release":"seed",
                        "unverified_years":[],"scenarios":{k:run for k in ("base-500","adverse-500","neutral-500")}}
                (job/"result.json").write_text(json.dumps(record))
                with gzip.open(job/"base-500.json.gz","wt") as f:
                    curves=(a,p) if d>0 else (p,a)
                    json.dump({"strategy":{"curve":curves[0]},"pac":{"curve":curves[1]}},f)
                db.execute("INSERT INTO jobs VALUES(?,?,?)",(name,"rejected",str(job)))
                self.assertTrue(update(db,root))
                content=json.loads((root/"inferenza.json").read_text())
                self.assertEqual(content["analysed"],1 if name=="one" else 2)
                self.assertFalse(update(db,root))
            self.assertEqual(content["nondominated_ids"],["one"])
            self.assertEqual(content["groups"][0]["n"],2)
