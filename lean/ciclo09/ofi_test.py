"""Synthetic sign, chronology, admission and cash-conservation controls for OFI09."""
import unittest
import numpy as np
from lean.ciclo09.ofi import contribution,greedy,probe


class TestOfi(unittest.TestCase):
    def test_level_one_events(self):
        self.assertEqual(contribution(10,11,2,4,12,12,3,5),2)
        self.assertEqual(contribution(10,9,2,4,12,11,3,5),-7)
        self.assertEqual(contribution(10,10,2,4,12,13,3,5),5)
        self.assertEqual(contribution(10,10,2,4,12,12,3,3),2)

    def test_prefix_no_overlap_and_60_observations(self):
        series=np.random.default_rng(1233).normal(size=1440)
        series[65]=20
        signals=list(greedy(series))
        self.assertTrue(all(b[0]-a[0]>=6 for a,b in zip(signals,signals[1:])))
        for j in range(1,10):
            idx=signals[j][0]
            other=series.copy();other[idx+1:]=9
            self.assertEqual([v for v in greedy(other) if v[0]<=idx],signals[:j+1])
        series[65:150]=np.nan
        self.assertFalse(any(65<=i<=209 for i,_ in greedy(series)))

    def test_partial_exit_and_cost(self):
        contract=dict(rates=[.008],lot=1e-8,min_qty=.002,min_notional=.5)
        entry=(0,999,1000,100,100)
        full=probe(100,entry,(0,1001,1002,100,100),contract,'stress')
        self.assertTrue(full['entry'] and full['complete'])
        self.assertLess(full['pnl_marked'],0)
        low_bid=probe(100,entry,(0,1001,1002,.01,100),contract,'stress')
        self.assertFalse(low_bid['complete'])
        self.assertAlmostEqual(low_bid['residual_mark']+low_bid['pnl_residual_zero'],low_bid['pnl_marked'])
        self.assertLess(low_bid['pnl_residual_zero'],-99)
        no_offer=probe(100,(0,999,1000,100,.1),(0,1001,1002,100,100),contract,'stress')
        self.assertFalse(no_offer['entry'])


if __name__=='__main__':
    unittest.main()
