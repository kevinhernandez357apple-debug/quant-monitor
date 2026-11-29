"""Regression checks for independent causal reconstruction, executable side and cash flows."""
import unittest
import numpy as np
from lean.audit05.scalp import RAW, events, account
from lean.audit05.swing import signal, portfolio, stamp


class Audit05(unittest.TestCase):
    def test_previous_high_breaks_and_prefix_is_stable(self):
        t=stamp('2020-01-01')
        rows=[(t+d*86400,100.,102.,98.,100.,1.) for d in range(40)]
        rows+= [(t+40*86400,100.,105.,98.,103.,1.), (t+41*86400,103.,104.,90.,97.,1.)]
        state=signal(rows)['BREAK40x20']
        self.assertEqual(state[-3:], [0.,1.,0.])
        self.assertEqual(state[:-1],signal(rows[:-1])['BREAK40x20'])

    def test_no_investment_when_wallet_holds_cash(self):
        t=stamp('2020-01-29')
        rows=[(t+i*86400,100.,100.,100.,100.,.1) for i in range(8)]
        book,orders=portfolio(rows,[0.]*8,'2020-01-29','2020-02-05','BTC',.005,500)
        self.assertEqual(orders,[])
        self.assertEqual((book['nav'],book['twr'],book['daily_drawdown']),(10500.,0.,0.))

    def test_stop_uses_delayed_bid_for_long_even_if_price_recovers(self):
        op=14*3600000
        quotes=[(op+i*60000,100+i*.1,100.2+i*.1) for i in range(5)]
        quotes+=[(op+300000,101.,101.2),(op+300500,102.,102.2),
                 (op+301000,101.1,101.3),(op+301001,100.,100.2),
                 (op+302001,101.4,101.6),(op+2200000,102.,102.2)]
        raw=np.array(quotes,dtype=RAW)
        status,records=events(raw,.05,1000)
        self.assertEqual(status,'signalled')
        signaled,entered,exited,direction,entry,exit_price,why,_=records['BO5']
        self.assertEqual((signaled,entered,exited,direction,why),(op+300000,op+301000,op+302001,1,'stop'))
        self.assertAlmostEqual(entry,101.35)
        self.assertAlmostEqual(exit_price,101.35)
        self.assertEqual(events(raw[1:],.05,1000)[0],'missing_minute')

    def test_intraday_funding_unitization(self):
        book,orders=account([],{},'BO5','XAUUSD','base',500)
        self.assertEqual((book['twr'],book['final'],orders),(0,21500,[]))


if __name__=='__main__':
    unittest.main()
