from collections import deque
import unittest
import numpy as np
from lean.ciclo07.intraday_quote import signals
from lean.ciclo07.intraday_crypto import runner


class IntradayAudit(unittest.TestCase):
    def test_breakout_and_fade_are_decided_on_disjoint_completed_windows(self):
        op={i:100. for i in range(15)}
        hi={i:101. for i in range(15)}
        lo={i:99. for i in range(15)}
        cl=dict(op);cl[9]=102.;cl[14]=106.
        past=deque([.01]*20,maxlen=20)
        computed=signals(None,None,op,hi,lo,cl,(99.,100.),past)
        self.assertEqual(computed,{'ORB5':1,'FADE15':-1,'MOM60':1})
        del cl[2]
        self.assertEqual(signals(None,None,op,hi,lo,cl,None,past),{})

    def test_spot_clip_uses_prior_and_current_volume(self):
        # USD account, a thin preceding minute admits exactly .002 BTC.
        # There is no further eligible entry quote before the five-minute expiry.
        times=[-60,0,849*60,850*60,874*60,875*60,1439*60]
        bars=np.array([[t,p,p,p,p,v] for t,p,v in zip(
            times,[40000.,40000.,40000.,40000.,41000.,41000.,41000.],
            [2.,5.,2.,100.,100.,2.,8.])],dtype='f8')
        f=runner();daily=np.empty((1,6));stat=np.zeros(15);pnl=np.zeros(3)
        rc=f(bars,len(bars),np.array([1],dtype='i4'),np.zeros(1),0,1,850,875,0,0,
             .001,.004,.001,10000.,100000,daily,stat,pnl)
        self.assertEqual(rc,0)
        self.assertEqual((stat[3],stat[4]),(2,1))
        self.assertAlmostEqual(stat[0],.002*(41000+40000))
        self.assertAlmostEqual(stat[1],.004*stat[0])
        self.assertAlmostEqual(stat[2],.001*stat[0])
        self.assertAlmostEqual(pnl[0],2.-.005*162)
        self.assertAlmostEqual(daily[-1,0],10000.+pnl[0])
        self.assertEqual(daily[-1,3],0.)
