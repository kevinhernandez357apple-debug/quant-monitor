"""Timing, currency P&L and inventory/reserves assertions on synthetic public-style quotes."""
from datetime import date
import unittest
import numpy as np
from .pullback_replay import MIN,run,pull_signals


class PullbackEconomics(unittest.TestCase):
    @staticmethod
    def source():
        a=np.zeros((2880,24))
        a[:,0]=np.arange(len(a))*MIN;a[:,1]=2;a[:,3]=a[:,0]+MIN-1000
        a[:,7]=100;a[:,8]=99.99;a[:,9]=100.01
        for col,delay in [(12,1),(18,3)]:
            a[:,col]=a[:,0]+delay*1e6;a[:,col+1]=99.99;a[:,col+2]=100.01
            a[:,col+3:col+5]=10000.;a[:,col+5]=100.
        return a

    def test_roundtrip_and_fx_basis(self):
        a=self.source();p=np.ones(len(a));p[1490:]=1.02
        end=np.r_[p[1:],p[-1]]
        b=run(a,(p,end),{int(a[1440,0])},['sideways'],date(2025,1,1),1000,'base')
        self.assertEqual(len(b['orders']),2)
        t=next(iter(b['trades'].values()))
        self.assertEqual((t['exit_us']-t['entry_us'])/MIN,181)
        self.assertGreater(t['strict_usd'],0) # asset USD gain includes appreciating quote currency.
        self.assertLess(t['net_usdt'],0) # flat ETH/USDT pays spread & fees.
        self.assertEqual(b['ending']['material_open_cycle'],False)
        self.assertGreater(b['ending']['terminal_dust_usd'],0.)
        self.assertLess(b['ending']['max_bridge_err_usd'],1e-8)
        self.assertAlmostEqual(b['daily'][0]['sale_realized_usd'],t['strict_usd'])

    def test_expiration_and_too_thin_top(self):
        a=self.source();p=np.ones(len(a))
        a[1440,12]=0
        a[1500,12+4]=.01
        ts={int(a[1440,0]),int(a[1500,0])}
        b=run(a,(p,p),ts,['bull'],date(2025,1,1),100,'base')
        self.assertEqual(set(b['admission'].values()),{'book_cap_below_min','quote_missing'})
        self.assertEqual(len(b['orders']),0)
        self.assertLess(b['ending']['max_bridge_err_usd'],1e-8)

    def test_available_signal_unchanged_by_future_prices(self):
        a=self.source()
        for k in range(10):a[k*60:(k+1)*60,7]=100+k
        a[8*60:9*60,7]=103
        t=int(a[540,0])
        self.assertIn(t,pull_signals(a))
        a[540:,7]=2.0
        self.assertIn(t,pull_signals(a))


if __name__=='__main__':unittest.main()
