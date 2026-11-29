import unittest
from datetime import date,timedelta

import numpy as np

from lean.swing05.engine import book,create_signals,time_index

class SpotTiming(unittest.TestCase):
    def bars(self,n=210):
        price=100+np.arange(n)*.12+np.sin(np.arange(n)/4)
        start=time_index(date(2019,12,1))
        return np.column_stack((start+np.arange(n)*86400,price,price+1,price-1,price,np.full(n,1e6)))

    def test_signal_timing_excludes_future_extremes(self):
        bars=self.bars()
        x=create_signals(bars)
        for k in (88,137,189):
            for name,weights in create_signals(bars[:k]).items():
                np.testing.assert_array_equal(x[name][:k],weights)
        # High of the current bar is excluded at a break of the previous range.
        flat=self.bars(130)
        flat[:,1:5]=100.
        flat[81,1:5]=[100,120,98,110]
        self.assertEqual(create_signals(flat)['BREAK40x20'][81],1.)

    def test_actual_fill_and_flatten_at_fixed_lag(self):
        b=self.bars(9)
        b[:,1:5]=100.;b[4:,1:5]=110.
        sig={'R':np.array([0,1,0,0,0,0,0,0,0],float)}
        m,_,ledger=book('ETH',b,sig,'R',date(2019,12,1),date(2019,12,9),.005,0,2)
        np.testing.assert_array_equal(ledger[:,0],b[[3,4],0])
        units=ledger[0,1]
        self.assertAlmostEqual(m['final'],10000+units*(110*.995-100*1.005))
        self.assertEqual(m['round_trips'],1)
        self.assertEqual(m['mean_days'],1)
        self.assertTrue(m['dd_intra_lower']>=m['dd']-1e-12)

    def test_pac_flow_before_fill_and_lagged_volume(self):
        b=self.bars(47);b[:,1:5]=100;b[:,5]=1000
        b[15:,5]=100
        m,_,ld=book('BTC',b,{'PAC':np.ones(len(b))},'PAC',date(2019,12,11),date(2020,1,6),0,500,2)
        self.assertEqual(m['contributed'],10500)
        self.assertEqual(m['final'],10500)
        self.assertEqual(m['twr'],0)
        self.assertEqual(m['round_trips'],0)
        i=np.searchsorted(b[:,0],ld[:,0])
        self.assertTrue(np.all(ld[:,1]<=.01*b[i-1,5]+1e-9))

if __name__=='__main__':unittest.main()
