import unittest
import numpy as np

from lean.ciclo07.forward_crypto import DAY, paper
from lean.ciclo07.forward_crypto_tiers import mark, taker

SCHEDULE=[(0.,.008),(2500.,.006),(10000.,.0038)]


def depth(bid,ask,qty,stamp):
    return [np.array([[bid,qty,stamp],[bid-1,qty,stamp]]),
            np.array([[ask,qty,stamp],[ask+1,qty,stamp]])]


class VolumeTierBook(unittest.TestCase):
    def test_rate_fixed_before_order_notional(self):
        t=100*DAY
        book=depth(100,100.1,300,t)
        case=mark({},1,t,book,.001,SCHEDULE)
        self.assertEqual(case['prior_30d_volume'],0)
        self.assertEqual(case['pre_order_rate'],.008)
        self.assertEqual(case['mark_rate'],.006)
        self.assertGreater(case['last_order']['notional'],2500.)
        self.assertAlmostEqual(case['fees'],.008*case['last_order']['notional'])
        passive=mark({},1,t,book,.001,SCHEDULE)
        liquid=mark({},0,t,book,.001,SCHEDULE)
        self.assertEqual(liquid['turnover'],0.)
        exit=mark(case,0,t+DAY,book,.001,SCHEDULE)
        self.assertEqual(exit['pre_order_rate'],.006)
        self.assertEqual(exit['mark_rate'],.0038)
        self.assertEqual(exit['qty'],0.)
        self.assertNotEqual(exit['turnover'],passive['turnover'])
        # Own-volume expiration, no use of another asset's or PAC's volume.
        nextbuy=mark(exit,1,t+32*DAY,book,.001,SCHEDULE)
        self.assertEqual(nextbuy['prior_30d_volume'],0.)
        self.assertEqual(nextbuy['pre_order_rate'],.008)
        self.assertEqual(taker(2500,SCHEDULE),.006)

    def test_constant_rate_matches_frozen_control(self):
        old=new=None
        for i,(w,size) in enumerate([(1,1),(1,2),(1,3),(.5,458),(.5,85),(0,400),(1,500),(1,400)]):
            stamp=(100+i)*DAY
            quote=depth(102+i,102.3+i,size,stamp)
            old=paper(old,w,quote,.001)
            new=mark(new,w,stamp,quote,.001,[(0,.004)])
            for metric in ('orders','qty','cash','partial','fees','impact','model_nav'):
                self.assertAlmostEqual(old[metric],new[metric],places=7)
        self.assertGreater(new['orders'],0)

    def test_exact_30d_included_and_same_time_excluded(self):
        stamp=100*DAY
        a=mark({},0,stamp,depth(100,101,300,stamp),.001,SCHEDULE)
        prior=a|{'volume_window':[[stamp-30*DAY-1,4000],[stamp-30*DAY,2500],[stamp,10000]]}
        b=mark(prior,0,stamp,depth(100,101,1,stamp),.001,SCHEDULE)
        self.assertEqual(b['prior_30d_volume'],2500)
        self.assertEqual(b['pre_order_rate'],.006)

if __name__=='__main__':
    unittest.main()
