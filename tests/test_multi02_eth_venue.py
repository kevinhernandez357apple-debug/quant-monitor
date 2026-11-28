import unittest
from datetime import date
from decimal import Decimal as D

import numpy as np

from lean.multi02.eth_venue import DAY, Wallet, cfg, xirr
from lean.multiasset.engine import Series, targets


PAIR = {"tick_size":"0.01","lot_decimals":8,"ordermin":"0.002","costmin":"0.5"}


class VenueCheck(unittest.TestCase):
    def test_dust_cash_tick_and_price_direction(self):
        book=Wallet(PAIR)
        now=date(2023,1,1); px=D("1234.567")
        ask,_=book.terms(now,px,"base",True); bid,_=book.terms(now,px,"base",False)
        self.assertEqual(ask,D("1235.19"))
        self.assertEqual(bid,D("1233.94"))
        book.fill(now,px,1,"base")
        self.assertTrue(D(0)<=book.cash<ask*D("0.00000002"))
        self.assertEqual(book.qty,book.qty.quantize(D("0.00000001")))
        value=book.liquidation(now+DAY,px,"base")
        book.fill(now+DAY,px,0,"base")
        self.assertEqual(book.cash,value)
        self.assertEqual(book.qty,0)
        book.cash=D(1)
        book.fill(now+2*DAY,px,1,"base")
        self.assertEqual(book.qty,0)
        self.assertEqual(book.minimum_rejects,1)

    def test_tier_has_no_anticipation_and_expires(self):
        w=Wallet(PAIR)
        d=date(2023,1,1)
        px=D(1000)
        self.assertEqual(w.terms(d,px,"rolling",True)[1],D(".008"))
        w.fill(d,px,1,"rolling")
        self.assertEqual(w.terms(d+DAY,px,"rolling",False)[1],D(".006"))
        self.assertEqual(w.terms(d+30*DAY,px,"rolling",False)[1],D(".008"))

    def test_xirr_calendar_dates(self):
        self.assertAlmostEqual(xirr(date(2019,1,1),date(2019,12,31),10000,0,11000),.1)
        self.assertAlmostEqual(xirr(date(2019,1,1),date(2019,12,31),10000,500,15500),0)

    def test_scalar_independent_ema_and_confirmation(self):
        d=date(2020,1,1)
        prices=[D('1300.13') + D((i*17) % 73)+D((i//40)%2)*100 for i in range(360)]
        s=Series([d+i*DAY for i in range(len(prices))],np.array(list(map(float,prices))))
        single=[]
        fast=slow=prices[0]
        for i,p in enumerate(prices):
            fast=(2*p+15*fast)/17
            slow=(2*p+63*slow)/65
            single.append(int(i>=63 and fast>slow))
        confirm=[]
        for i in range(len(single)):
            prev=confirm[-1] if confirm else 0
            recent=single[max(0,i-2):i+1]
            confirm.append(single[i] if len(recent)==3 and len(set(recent))==1 else prev)
        self.assertEqual(single,targets(s,cfg(1)).tolist())
        self.assertEqual(confirm,targets(s,cfg(3)).tolist())
