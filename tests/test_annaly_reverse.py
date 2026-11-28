import unittest
from datetime import datetime
import numpy as np

from lean.annaly.quotes import DT, Quotes
from lean.annaly import reverse as r


class ReverseResearch(unittest.TestCase):
    costs = dict(latency_s=5, spread_multiplier=1, slippage_per_oz_side=.05,
                 commission_per_oz_side=.035, funding_pa=.05)

    def tape(self, rows):
        inst = Quotes.__new__(Quotes)
        inst.arrays = {9: np.array(rows, dtype=DT)}
        return inst

    def test_h1_signal_only_uses_closed_prefix(self):
        b = []
        for i in range(550):
            v = 123 + 9*np.sin(i/15) + .03*i
            b.append(r.Bar(r.START+(i-108)*r.HOUR, v-1, v+.3, v-.4, v))
        cut = 331
        prefix, all_alerts = r.h1_rules(b[:cut]), r.h1_rules(b)
        last = b[cut-1].start+r.HOUR
        for k in prefix:
            self.assertTrue(len(all_alerts[k])>1)
            self.assertEqual(prefix[k],[a for a in all_alerts[k] if a.stamp<=last])

    def test_ny_rule_and_winter_clock(self):
        for month,day,utc_hour in [(10,19,13),(11,3,14)]:
            d = r.ms(datetime(2026,month,day,9,30,tzinfo=r.NY))
            rows = [(100,102,99,101)]*3 + [(101,105,100,104.5),(104.6,108,104,107.8)]
            candles = [r.Bar(d+5*r.MIN*i,*x) for i,x in enumerate(rows)]
            a, = r.ny_setup(candles)
            self.assertEqual(a.stamp,d+25*r.MIN)
            self.assertEqual(r.dt(a.stamp).hour,utc_hour)
            self.assertEqual(a.limit,103)
            self.assertEqual(a.stop,99)
            self.assertEqual(a.expiry,d+150*r.MIN)
            self.assertEqual(a.close,d+390*r.MIN)
            self.assertFalse(r.ny_setup(candles[1:]))

    def test_lag_ask_and_same_millisecond_exit(self):
        s=r.START
        ticks=self.tape([(s+3000,50.,51.),(s+5000,99.,100.),(s+5000,104.,105.)])
        rec=r.simulate(r.Alert(s,1,1.),ticks,self.costs)
        self.assertEqual(rec['state'],'target')
        self.assertEqual(rec['entry'],rec['exit'])
        self.assertAlmostEqual(rec['pnl'],1.93)
        self.assertAlmostEqual(rec['r'],1.93)
        self.assertFalse(rec['gap'])

    def test_fold_isolation_and_no_bridging_unobserved_gaps(self):
        s=r.SPLIT-r.MIN
        ticks=self.tape([(s+5000,100.,100.10),(r.SPLIT+20*r.MIN,109.,110.)])
        a=r.Alert(s,1,1.)
        self.assertEqual(r.simulate(a,ticks,self.costs,r.SPLIT)['state'],'open_at_fold_end')
        rec=r.simulate(a,ticks,self.costs)
        self.assertEqual(rec['state'],'target')
        self.assertTrue(rec['gap'])
        self.assertEqual(r.stats([rec])['continuous_quotes_only']['n'],0)

    def test_limit_fill_and_cancel_beyond_stop(self):
        s=r.START
        ticks=self.tape([(s+5000,100.,102.),(s+9000,98.,99.),(s+9000,94.,96.)])
        a=r.Alert(s,1,limit=99.,stop=95.,expiry=s+r.HOUR,close=s+3*r.HOUR)
        rec=r.simulate(a,ticks,self.costs)
        self.assertEqual(rec['state'],'stop')
        self.assertAlmostEqual(rec['pnl'],-5.12)
        ticks=self.tape([(s+5000,92.,93.)])
        self.assertEqual(r.simulate(a,ticks,self.costs)['state'],'entry_past_stop')

    def test_match_once_same_side_and_inclusive_boundary(self):
        t=r.START
        a=[(t,1),(t+3*r.HOUR,1),(t+2*r.HOUR,-1)]
        channel=[(t+r.HOUR,1),(t+3*r.HOUR,-1),(t+3*r.HOUR,-1)]
        m=r.matching(a,channel)
        self.assertEqual((m['coincidences'],m['extra'],m['unexplained']),(2,1,1))
        self.assertAlmostEqual(m['median_absolute_minutes'],60)


if __name__=='__main__':
    unittest.main()
