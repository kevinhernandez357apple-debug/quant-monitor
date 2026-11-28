import unittest
from decimal import Decimal

import numpy as np

from lean.gold.clock_transitions import convert, corrected_hour, epoch, metrics
from lean.gold.clock_history import minute_bars


class ClockTransitionsTest(unittest.TestCase):
    def test_noncoincident_us_uk_calendar(self):
        # Mezzogiorno cade fuori dalle ore ambigue anche nel fine settimana.
        spring = epoch('2024-03-15T12:00:00')
        autumn = epoch('2023-11-02T12:00:00')
        for t in (spring, autumn):
            self.assertEqual(corrected_hour(t,'EU'),t)
            self.assertEqual(corrected_hour(t,'US'),t-3600)
        summer=epoch('2024-07-11T12:00:00')
        self.assertEqual(corrected_hour(summer,'EU'),summer-3600)

    def test_reject_unidentifiable_hours(self):
        # 01:00 sul file locale si ripete nella giornata di novembre a New York.
        for t in ('2024-11-03T06:00:00','2024-03-10T07:00:00'):
            with self.assertRaises(ValueError):
                corrected_hour(epoch(t),'US')

    def test_bar_sides_and_subseconds_unchanged(self):
        t=np.array([epoch('2024-07-01T15:00:00')])
        b=dict(time=t,first_tick_utc=t+0.125,last_tick_utc=t+3599.75,ask_open=np.array([2400.]))
        new=convert(b,'EU')
        self.assertEqual(new['first_tick_utc'][0]-new['time'][0],0.125)
        self.assertEqual(new['last_tick_utc'][0]-new['time'][0],3599.75)
        np.testing.assert_array_equal(new['ask_open'],b['ask_open'])
        self.assertEqual(b['time'][0]-new['time'][0],3600)

    def test_metrics_common_and_tied_samples(self):
        aa=[(2.,3.),(2.5,2.4),(4.,6.),(8.,7.)]
        bb=list(reversed(aa))
        self.assertIsNone(metrics(aa[:2],[])['lag'])
        self.assertIsNone(metrics(aa,[aa,aa,bb])['lag'])
        self.assertEqual(metrics(aa,[aa,bb,bb])['lag'],-1)

    def test_minute_bid_and_ask_extrema_and_rejected_ticks(self):
        prices=[(100,Decimal('4.1'),Decimal('4.4')), (250,Decimal('4.2'),Decimal('4.3')),
                (61001,Decimal('4.1'),Decimal('4.2')), (61001,Decimal('4.6'),Decimal('4.0'))]
        self.assertEqual(minute_bars(prices), {0:tuple(Decimal(s) for s in
            ('4.1','4.2','4.1','4.2','4.4','4.4','4.3','4.3'))})
