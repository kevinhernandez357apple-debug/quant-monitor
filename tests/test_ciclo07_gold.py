from datetime import datetime,timezone
import unittest
import numpy as np
from lean.ciclo07.gold_signals import construct,library,MS15,Q


class GoldRetest(unittest.TestCase):
    def test_only_later_bars_can_confirm_and_retest(self):
        end=int(datetime(2024,1,3,9,tzinfo=timezone.utc).timestamp()*1000)
        clocks=end+(np.arange(64)-59)*MS15
        b=np.zeros((64,15));b[:,0]=clocks;b[:,4]=101;b[:,5]=99;b[:,6]=100
        b[59,4:7]=[103,99.5,102]
        b[60,4:7]=[104,102.5,103]
        b[61,4:7]=[102.8,100.9,102]
        arms=construct(b)
        self.assertEqual(arms['BO'][0,0],clocks[59]+MS15)
        self.assertEqual(arms['CONF'][0,0],clocks[60]+MS15)
        self.assertEqual(arms['RETEST'][0,0],clocks[61]+MS15)
        self.assertEqual(arms['FILTER'][0,0],clocks[61]+MS15)
        # A discontinuity invalidates an awaiting confirmation.
        b[60:,0]+=MS15
        self.assertEqual(len(construct(b)['RETEST']),0)

    def test_exit_is_priced_after_the_stop_gap(self):
        quotes=np.array([(1000,10000000,10010000),(1600,9990000,10010000),
                         (2001,9800000,9810000),(3000,9700000,9710000),
                         (3001,10100000,10110000)],dtype=Q)
        setup=np.array([[0.,1.,1.]])
        out=np.zeros((1,16));library().replay(quotes.ctypes.data,len(quotes),setup,1,0.,1000,out)
        self.assertEqual(out[0,0],1)
        self.assertEqual(out[0,8],-1)
        self.assertEqual((out[0,4],out[0,5]),(1000.,3001.))
        self.assertAlmostEqual(out[0,7],101.)

    def test_signal_expires_instead_of_using_late_tick(self):
        quotes=np.array([(31001,12000000,12010000)],dtype=Q)
        out=np.zeros((1,16))
        library().replay(quotes.ctypes.data,len(quotes),np.array([[0.,1.,1.]]),1,.05,1000,out)
        self.assertEqual(out[0,0],0.)


if __name__=='__main__':unittest.main()
