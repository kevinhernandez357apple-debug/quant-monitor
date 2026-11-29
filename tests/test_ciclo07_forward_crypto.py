import sqlite3
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import numpy as np

from lean.ciclo07 import forward_crypto as f


class DailyForwardTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript(f.SCHEMA)
        self.slot = 20000*f.DAY
        self.h = [[t, 90., 110., 85., 100., 99., 10., 1]
                  for t in range(self.slot-430*f.DAY, self.slot+1, f.DAY)]
        self.seed = np.array([[v[0], *v[1:5], v[6]] for v in self.h[:-10]])
        self.spec = {'rules': {'BTC':'MOM12'}, 'frozen_at':datetime.fromtimestamp(self.slot+5000,timezone.utc).isoformat()}

    def capture(self, hours):
        now = datetime.fromtimestamp(self.slot+hours*3600,timezone.utc)
        book = {'bids':[[99.,20.,now.timestamp()-2]],'asks':[[101.,20.,now.timestamp()-1]]}
        def mock_fetch(kind,symbol,params):
            payload = {'OHLC':self.h, 'Depth':book}[kind]
            r = {'received':now.isoformat(),'requested':now.isoformat()}
            return {'XXBTZUSD':payload}, r
        with patch.object(f,'fetch',side_effect=mock_fetch),patch.object(f,'seed',return_value=self.seed),patch.object(f,'utc',return_value=now):
            return f.capture(self.db,'BTC',self.spec)

    def test_closed_only_immutable_and_idempotent(self):
        mark = self.capture(12)
        self.assertEqual(mark['state'],'bootstrap_no_performance')
        self.assertEqual(mark['books'],{})
        self.h[-1][4] = 99999.
        duplicate=self.capture(13)
        self.assertEqual(duplicate['target'],mark['target'])
        self.assertEqual(duplicate['state'],'already_sampled')
        self.assertEqual(self.db.execute('select count(*) from seen').fetchone()[0],1)
        self.h[-1][4] = 105.
        self.slot += f.DAY
        self.h.append([self.slot,90,110,85,100,99,10,1])
        next_mark=self.capture(.8)
        self.assertEqual(next_mark['state'],'first_post_freeze_quoted_wallets')
        self.assertEqual(next_mark['target'],1.)
        self.assertEqual(next_mark['books']['MOM12'],next_mark['books']['PAC'])
        self.assertGreater(next_mark['books']['MOM12']['qty'],0)
        self.assertLess(next_mark['books']['MOM12']['model_nav'],10000.)
        self.slot += f.DAY
        self.h.append([self.slot,90,110,85,100,99,10,1])
        self.assertEqual(self.capture(6)['state'],'late_quote_no_paper_action')

    def test_missed_close_and_stale_book(self):
        del self.h[-12]
        with self.assertRaisesRegex(ValueError,'incomplete D1'):
            self.capture(12)
        now=datetime.now(timezone.utc)
        with self.assertRaisesRegex(ValueError,'stale'):
            f.orderbook({'bids':[[99,1,now.timestamp()-150]],'asks':[[101,1,now.timestamp()]]},now)

    def test_minimum_partial_and_sell(self):
        levels=[np.array([[100.,2.,1]]),np.array([[101.,2.,1]])]
        a=f.paper({},1.,levels,.01)
        self.assertEqual(a['qty'],.5)
        self.assertTrue(a['partial'])
        b=f.paper(a,1.,levels,.01)
        self.assertEqual(b['qty'],1.)
        c=f.paper(b,0.,levels,.01)
        self.assertEqual(c['qty'],.5)
        d=f.paper(c,0.,levels,.01)
        self.assertEqual(d['qty'],0.)
        self.assertFalse(d['partial'])
        self.assertLess(d['cash'],10000.)

if __name__=='__main__':
    unittest.main()
