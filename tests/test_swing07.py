"""Causality and sizing regressions on tiny simulated spot markets."""
import unittest
from datetime import date,timedelta
import numpy as np
from lean.ciclo07.swing_books import crypto,DAY,EPOCH
from lean.ciclo07.swing_data import bars_from_minute
from lean.ciclo07.swing_rules import signals


class SpotSwing07(unittest.TestCase):
    def test_contiguous_native_capacity_and_external_flow(self):
        lo=date(2020,1,1);t=(lo-EPOCH).days*DAY
        seq=[]
        # First print of each day follows a gap; only the second print is H1-consistent.
        for i in range(-135,3):
            price=100.+max(i,0)
            seq.extend([[t+i*DAY,price,price,price,price,8.],
                        [t+i*DAY+60,price,price,price,price,4.]])
        m=np.asarray(seq);bars,starts=bars_from_minute(m,DAY);ptr=np.r_[starts,len(m)].astype('int64')
        goals=np.ones(len(bars));hi=lo+timedelta(days=2);flows=np.array([0.,500.,0.])
        b,day,closed,log=crypto('ETH',m,bars,ptr,goals,lo,hi,1000,flows,.01,'base',True)
        self.assertEqual(b['orders'],3)
        np.testing.assert_allclose(log[:,1],.04)
        self.assertTrue(((log[:,0]-t)%DAY==120).all())
        np.testing.assert_allclose(day[:,0],1000+np.cumsum(flows)+day[:,4]+day[:,5])
        self.assertEqual(len(closed),0)

    def test_initial_capital_is_actually_passed(self):
        lo=date(2020,1,1);t=(lo-EPOCH).days*DAY
        seq=[]
        for k in range(-129,1):
            for offset in (0,60):
                seq.append([t+k*DAY+offset,200.,200.,200.,200.,1e6])
        m=np.asarray(seq);b,ix=bars_from_minute(m,DAY);ix=np.r_[ix,len(m)].astype('int64')
        for amount in (1000,25000):
            _,mark,_,log=crypto('ETH',m,b,ix,np.ones(len(b)),lo,lo,amount,np.zeros(1),.01,'base',True)
            self.assertAlmostEqual(log[0,1],amount/201.,places=6)
            self.assertAlmostEqual(mark[0,0],amount+mark[0,4]+mark[0,5],places=6)

    def test_signal_prefix_invariance(self):
        t=np.arange(650);close=np.exp(4+t*.001+.2*np.sin(t/13.))
        bars=np.column_stack([1609459200+t*DAY,close,close*1.01,close*.99,close,np.ones(len(t))])
        whole=signals(bars,'D1','BTC');past=signals(bars[:470],'D1','BTC')
        for k in whole:np.testing.assert_array_equal(past[k],whole[k][:470],err_msg=k)
        self.assertTrue((whole['EMAVOL']<=whole['EMA16']).all())


if __name__=='__main__':unittest.main()
