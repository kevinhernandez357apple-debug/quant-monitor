"""Regression tests for peer alignment, causality and matched exposure controls."""
import unittest
import numpy as np
from lean.ciclo06.swing_signals import build, reversion


class Swing06(unittest.TestCase):
    def test_missing_observation_reuses_position(self):
        x=np.r_[np.arange(60.)+100,1.,np.nan,105.,1000.]
        weight=reversion(x)
        self.assertTrue(np.array_equal(weight[60:63],[1.,1.,1.]))
        self.assertEqual(weight[-1],0)
        self.assertTrue(np.array_equal(reversion(x[:-1]), weight[:-1]))

    def test_matched_controls_and_causality(self):
        t=np.arange(260)
        close=np.exp(5+.15*np.sin(t/20)+t*.003)
        b=np.column_stack([t,close,close*1.005,close*.995,close,np.ones(260)])
        peer=dict(zip(t,np.exp(4+.15*np.cos(t/13))))
        w=build(b,peer)
        self.assertTrue(np.array_equal(w['BLEND'],(w['EMA16']+w['BREAK40x20'])/2))
        self.assertTrue(np.array_equal(w['BLEND50'],(w['EMA50']+w['BREAK50'])/2))
        self.assertTrue(np.array_equal(w['AGREE'],w['EMA16']*w['BREAK40x20']))
        self.assertTrue((w['BLEND50']<=w['PAC50']).all())
        earlier=build(b[:-40],peer)
        for k in w:self.assertTrue(np.array_equal(earlier[k],w[k][:-40]), k)


if __name__=='__main__':unittest.main()
