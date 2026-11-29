"""Boundary checks for paper observations and paired economic diagnostics."""
import json
from contextlib import closing
import sqlite3
import unittest
import zlib

import numpy as np
from lean.ciclo08 import forward, integrate


def book(bid='100', ask='101', bid_qty='10', ask_qty='1', stamp=3600):
    return {'bids': [[bid, bid_qty, stamp]], 'asks': [[ask, ask_qty, stamp]]}


TERMS={'ordermin': '0.001', 'costmin': '0.5', 'lot_decimals': 8}


class ActiveStudy(unittest.TestCase):
    def test_cross_and_stale_snapshot(self):
        for quotes,t in [(book('101','101'),3600),(book(),3700)]:
            with self.assertRaises(ValueError):
                forward.verified({'x':quotes},t)

    def test_book_account_pays_both_spreads_and_fees(self):
        filled=forward.replay(book(ask_qty='100'),book(bid='103',ask='104',bid_qty='100'),100,TERMS)
        self.assertEqual(filled['status'],'priced')
        self.assertAlmostEqual(filled['gross']-filled['spread']-filled['depth_impact']-filled['fees'],filled['net'])
        self.assertAlmostEqual(filled['net'],filled['qty']*(2-0.008*204),places=7)
        self.assertEqual(forward.replay(book(),book(bid_qty='0.01'),100,TERMS)['status'],'exit_depth_or_minimum')

    def test_a_missing_minute_makes_outcome_unpriced(self):
        with closing(sqlite3.connect(':memory:')) as db, db:
            db.executescript(forward.SCHEMA)
            payload=zlib.compress(json.dumps(book()).encode())
            for slot in (10,11,12,14,15,16):
                db.execute('insert into sampling values(?,?,?,?,?,?,?,?)',('ETH',slot,0.,0.,1,None,'a',payload))
            forward.advance(db,'ETH',10,TERMS)
            forward.advance(db,'ETH',16,TERMS,allow_signal=False)
            resolved,out=db.execute('select resolved,outcome from event').fetchone()
            self.assertEqual((resolved,json.loads(out)['status']),(1,'unpriced_missing_slot'))
            self.assertEqual(db.execute('select count(*) from event').fetchone()[0],1)

    def test_bootstrap_blocks_use_initial_cash_and_matching_dates(self):
        dates=['2025-01-15','2025-01-16','2025-02-22']
        b,n,c,e=integrate.chunk(dates,[97,102,101],[98,99,105],100.)
        self.assertAlmostEqual(sum(c),.01)
        self.assertAlmostEqual(sum(e),-.04)
        self.assertEqual(sum(n),3)
        self.assertEqual(len(b),len(set(b)))
        with self.assertRaises(ValueError):
            integrate.groups(tuple(reversed(dates)))

    def test_holm_is_monotone_and_includes_missing_tests(self):
        adj=integrate.holm({'a':.08,'b':.03,'c':1,'d':.001})
        np.testing.assert_allclose([adj[k] for k in ('d','b','a','c')],[.004,.09,.16,1.])
