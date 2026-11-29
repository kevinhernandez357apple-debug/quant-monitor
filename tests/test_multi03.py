import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import numpy as np
from lean.multi03.core import Market, calendar, recovery, signals
from lean.multi03.queue import weekly


class Multi03Test(unittest.TestCase):
    def test_momentum_compares_last_quote_by_anniversary(self):
        days=[date(2019,2,27),date(2019,2,28),date(2019,3,1),
              date(2020,2,28),date(2020,2,29),date(2020,3,1)]
        raw,warm=signals(days,np.array([8,10,20,11,9,19]),'MOM12')
        self.assertEqual(warm,4)
        np.testing.assert_array_equal(raw,[0,0,0,1,0,0])

    def test_confirmed_breakout_has_next_quote_fill(self):
        days=[date(2020,1,1)+timedelta(days=i) for i in range(400)]
        prices=[100.]*100+[110.,120.,90.]+[90.]*297
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'prices.csv'
            path.write_text('date,open,high,low,close\n'+''.join(f'{d},{p},{p},{p},{p}\n' for d,p in zip(days,prices)))
            m=Market('BTC',path)
            self.assertEqual(m.starts['BRK100'],days[101])
            self.assertEqual(m.starts['EMA16'],days[64])
            np.testing.assert_array_equal(m.weights['BRK100'][100:104],[0,1,1,0])
            cash=m.account('PAC',days[0],days[-1],deposit=500)
            self.assertEqual(cash['deposited'],16500)
            with self.assertRaises(ValueError):m.account('BRK100',days[100],days[105])

    def test_calendar_apporti_e_drawdown_aperto(self):
        flows,_,_=calendar(date(2025,1,31),date(2025,3,2))
        self.assertEqual(np.flatnonzero(flows).tolist(),[1,29])
        dd,days,unrecovered,_=recovery(np.array([1.3,1.,1.1]))
        self.assertAlmostEqual(dd,1-1/1.3)
        self.assertEqual((days,unrecovered),(2,True))

    def test_weekly_does_not_anticipate_a_missing_friday(self):
        dates=[date(2020,1,2),date(2020,1,3),date(2020,1,9),date(2020,1,13),date(2020,1,17)]
        np.testing.assert_array_equal(weekly(dates,[0,1,0,0,0],4),[0,1,1,1,0])
