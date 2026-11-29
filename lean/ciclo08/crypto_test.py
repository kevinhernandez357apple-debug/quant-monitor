"""Focused regressions for timing, density and independent spot inventory arithmetic."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import numpy as np
from .crypto_engine import MIN,US,decisions
from .crypto_followup import shock


class BookTests(unittest.TestCase):
    def test_same_timestamp_and_exclusion_after_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'parse';code=Path(__file__).with_name('crypto_decode.cpp')
            subprocess.run(['c++','-std=c++17','-O2',str(code),'-o',str(path)],check=True)
            def line(t,u,snap,b,a):
                d=dict(topic='orderbook.200.ETHUSDT',ts=t,type='snapshot' if snap else 'delta',
                       data={'s':'ETHUSDT','b':b,'a':a,'u':u,'seq':u},cts=t)
                return json.dumps(d,separators=(',',':'))
            entries=[line(60001,11,True,[['100','5']],[['101','6']]),
                     line(61000,12,False,[['100.5','2']],[]),
                     line(61000,13,False,[['100.5','3']],[]),
                     line(63000,15,False,[],[]),
                     line(74000,18,True,[['99','5']],[['102','1']])]
            run=subprocess.run([str(path),'Bybit','ETHUSDT'],input=('\n'.join(entries)+'\n').encode(),capture_output=True,check=True)
            x=np.frombuffer(run.stdout,'f8').reshape(-1,24)[0];qa=json.loads(run.stderr)
            self.assertEqual(x[12:17].tolist(),[61000000.,100.5,101.,3.,6.])
            self.assertEqual(x[18],0) # reset came beyond the 3+10 second eligibility limit.
            self.assertEqual(qa['update_gaps'],1)
            self.assertEqual(qa['quarantined_deltas'],1)

    def test_signal_uses_only_prior_closed_bar(self):
        rows=3*60
        a=np.zeros((rows,24));a[:,0]=np.arange(rows)*MIN;a[:,1]=5;a[:,3]=a[:,0]+59*US
        a[:,4:10]=100.;a[:,10]=12.;a[:,11]=2.
        a[5,7]=101.
        enter,_=decisions(a,'IMB1')
        self.assertTrue(enter[6])
        a[6:,4:10]=.001
        self.assertEqual(enter[6],decisions(a,'IMB1')[0][6])
        a[5,3]=a[5,0]+40*US
        self.assertFalse(decisions(a,'IMB1')[0][6])

    def test_shock_filter_is_an_entry_only_child(self):
        g=np.zeros((180,24))
        g[59,7]=100;g[119,7]=99
        candidates=np.zeros(180,bool);candidates[120]=True
        self.assertTrue(shock(g,candidates)[120])
        g[119,7]=99.01
        self.assertFalse(shock(g,candidates)[120])

if __name__=='__main__':
    unittest.main()
