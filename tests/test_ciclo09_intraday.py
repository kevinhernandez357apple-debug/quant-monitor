from decimal import Decimal
import unittest
from lean.ciclo09.report import path,sign_p
from lean.ciclo09.shadow import Account,pull


class ChronologicalActive(unittest.TestCase):
    @staticmethod
    def book(slot,bid,ask,qty='100'):
        return slot*60+2, {'bids':[[str(bid),qty,0]],'asks':[[str(ask),qty,0]]}

    def test_minute_grid_rejects_missing_hour_and_future_price(self):
        mids={i*60:Decimal(x) for i,x in enumerate((100,101,103,105,105,106,107,106))}
        self.assertTrue(pull(mids,420))
        mids[480]=500
        self.assertTrue(pull(mids,420))
        del mids[180]
        self.assertIsNone(pull(mids,420))

    def test_realized_requires_sale_and_one_signal_gets_one_buy(self):
        terms={'lot_decimals':8,'ordermin':'0.002','costmin':'0.5'}
        acct=Account(100,'base','PULL60',terms,[[0,.008]])
        acct.target(0,1440,True)
        acct.apply(0,0,self.book(0,99,100))
        self.assertEqual(acct.cash,100)
        acct.apply(1,0,self.book(1,99,100))
        self.assertGreater(acct.quantity,0)
        self.assertEqual(acct.closed_pnl,0)
        acct.target(60,1440,True)
        acct.apply(61,0,self.book(61,149,150))
        self.assertEqual(len(acct.fills),1)
        self.assertGreater(acct.nav(),100)
        self.assertEqual(acct.realized,0)
        acct.apply(180,0,self.book(180,110,111))
        self.assertEqual(acct.cycles,0)
        acct.apply(181,0,self.book(181,110,111))
        self.assertEqual(acct.cycles,1)
        self.assertGreater(acct.closed_pnl,0)
        self.assertAlmostEqual(float(acct.cash)-100,float(acct.closed_pnl),places=5)

    def test_missed_order_is_not_filled_later(self):
        acct=Account(100,'stress','PULL60',{'lot_decimals':8,'ordermin':'.002','costmin':'.5'},[[0,.008]])
        acct.target(60,1440,True)
        acct.apply(62,0,None)
        acct.apply(63,0,self.book(63,99,100))
        self.assertEqual(acct.missed,1)
        self.assertFalse(acct.fills)

    def test_isolated_dates_cannot_have_calendar_streak_or_week(self):
        self.assertIsNone(path([-1,-1,2],False)['longest_calendar_loss_run'])
        self.assertIsNone(path([-1,-1,2],False)['complete_7d'])
        self.assertEqual(path([-1,-1,0,2],True)['longest_calendar_loss_run'],2)
        self.assertAlmostEqual(sign_p([1,2,3]),1/8)
