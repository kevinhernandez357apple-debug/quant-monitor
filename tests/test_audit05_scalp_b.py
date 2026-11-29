"""Limits of the quote-pressure threshold and lookback of the daily gate."""
from collections import deque
import unittest
import numpy as np
from lean.audit05.scalp import RAW
from lean.audit05.scalp_b import candidates


class ScalpBAudit(unittest.TestCase):
    def test_exact_threshold_and_previous_session_gate(self):
        start=14*3600000
        data=[(start+m*60000,99.,101.) for m in range(4)]
        prices=[100,101,102,103,104,105,106,107,106,105,104]
        data.extend((start+240000+i*100,price-1.,price+1.) for i,price in enumerate(prices))
        data.extend([(start+300001,110,112),(start+3500000,1,1.1)])
        history=deque(range(80,100),maxlen=20)
        result=candidates(0,np.array(data,dtype=RAW),history)
        self.assertEqual(result['QI5'],(start+300000,1,7))
        self.assertEqual(result['BO5T'],(start+300001,1,7))
        self.assertAlmostEqual(history[-1],1.05)
        # The direction of today's final mark never gates today's entry.
        descending=deque(range(99,79,-1),maxlen=20)
        self.assertNotIn('BO5T',candidates(0,np.array(data,dtype=RAW),descending))


if __name__=='__main__':
    unittest.main()
