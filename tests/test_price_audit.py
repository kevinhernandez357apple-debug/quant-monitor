import unittest
from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

from quant_monitor.price_audit import coverage, simulate, start_minute, WINDOW


class PriceAudit(unittest.TestCase):
    def setUp(self):
        self.signal={"side":"SELL","entry_low":D(100),"entry_high":D(101),"stop":D(102),
                     "target":D(98),"published":datetime(2026,11,1,0,0,24,tzinfo=UTC),"edited":None}
        self.start=start_minute(self.signal)

    def series(self,*bars):
        return {self.start+timedelta(minutes=i):tuple(map(D,b)) for i,b in enumerate(bars)}

    def test_short_prefers_ask_for_target_and_models_stop_gap(self):
        data=self.series([100,101,100,101,101,101,100,101], [99,99,97,99,100,101,99,100],
                         [103,104,103,104,104,105,104,105])
        self.assertEqual(simulate(self.signal,data,3),("sl_first",(D(-2),D(-2))))
        self.assertEqual(simulate(self.signal,data,2),("gap_after_entry",None))

    def test_short_and_long_exit_on_correct_side(self):
        data=self.series([100,101,100,101,101,101,100,101], [99,99,97,99,100,101,98,100])
        self.assertEqual(simulate(self.signal,data,2),("tp1_first",(D(1),D(1))))
        self.signal.update(side="BUY",entry_low=D(100),entry_high=D(101),stop=D(98),target=D(102))
        self.assertEqual(simulate(self.signal,data,2),("sl_first",(D(-1),D(-1))))

    def test_uncertain_fill_and_intraminute_order(self):
        bar=[99,102,99,102,101,103,100,103]
        self.assertEqual(simulate(self.signal,self.series(bar),1)[0],"entry_unconfirmed")
        first=[100,101,100,101,101,101,100,101]
        both=[99,103,97,103,100,104,98,104]
        self.assertEqual(simulate(self.signal,self.series(first,both),2)[0],"ambiguous_exit_order")
        first[-2]=98
        self.assertEqual(simulate(self.signal,self.series(first),1)[0],"ambiguous_entry_bar")

    def test_contiguous_prefix_and_time_exit(self):
        bar=[100,101,100,101,101,101,100,101]
        bars=self.series(*([bar]*WINDOW))
        self.assertEqual(coverage(bars,self.start),WINDOW)
        self.assertEqual(simulate(self.signal,bars,WINDOW),("time_exit",(D("-0.5"),D("-0.5"))))
        del bars[self.start+timedelta(minutes=3)]
        self.assertEqual(coverage(bars,self.start),3)
        self.signal["edited"]=self.start+timedelta(minutes=12,seconds=5)
        self.assertEqual(start_minute(self.signal),self.start+timedelta(minutes=13))

    def test_zone_fill_interval_and_unreached(self):
        data=self.series([99,101,99,100,100,101,99,100],[98,99,97,98,99,99,97,98])
        self.assertEqual(simulate(self.signal,data,2),("tp1_first",(D(1),D(3))))
        data=self.series(*([[90,91,90,90,91,92,91,91]]*WINDOW))
        self.assertEqual(simulate(self.signal,data,WINDOW),("no_entry",None))
