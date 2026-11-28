from datetime import date,timedelta
import unittest
import numpy as np
from lean.multiasset.engine import Series
from lean.multi02 import design
from lean.multi02.portfolio import Market, single_signal, xirr, year_starts
from lean.multi02.run import compare


class PooledAccounting(unittest.TestCase):
    def market(self):
        d=date(2018,1,1); dates=[d+timedelta(days=i) for i in range(900)]
        s=Series(dates,np.ones(900)*100)
        p={"fees":{"base":{"A":[0,0],"B":[0,0]}},"holding_cost_apr":{},"fx_long_daily_drag_apr":{"base":0}}
        return Market(p,{"A":s,"B":Series(dates,list(s.prices))})

    def test_passive_has_one_pool_and_unequal_weight(self):
        m=self.market()
        i=m.series["A"].dates.index(date(2020,1,2))
        m.series["A"].prices[i:]=200
        a=m.basket(("A","B"),"passive",1,(.7,.3),date(2020,1,1),date(2020,2,1),"base",500)
        self.assertAlmostEqual(a["end_nav"],17500)
        self.assertAlmostEqual(a["twr"],.7)
        self.assertEqual(a["orders"],4)

    def test_sale_proceeds_only_available_next_calendar_day(self):
        m=self.market()
        # Jan B; Feb rotate to A. A doubles on Feb 2 before its fill: no benefit.
        m.target=lambda assets,method,d: (0.,1.) if d.month==1 else (1.,0.)
        i=m.series["A"].dates.index(date(2020,2,2));m.series["A"].prices[i:]=200
        a=m.basket(("A","B"),"rotation",1,(),date(2020,1,1),date(2020,2,5),"base",0)
        self.assertAlmostEqual(a["end_nav"],10000)
        self.assertEqual(a["orders"],3)

    def test_weekly_vol_and_ranks_ignore_current_price(self):
        m=self.market()
        d=date(2020,1,1)
        first=m.target(("A","B"),"rotation",d)
        cutoff=m.series["A"].dates.index(d)
        m.series["A"].prices[cutoff:]=10000
        self.assertEqual(Market(m.p,m.series).target(("A","B"),"rotation",d),first)

    def test_xirr_no_flows_and_equal_monthly_cash(self):
        self.assertAlmostEqual(xirr(date(2021,1,1),date(2021,12,31),0,11000),.1,12)
        self.assertAlmostEqual(xirr(date(2021,1,1),date(2021,12,31),500,15500),0,12)

    def test_mixed_design_and_risk_sizing_preserves_direction(self):
        specs=design.configs()
        for b in range(1,5):
            picked=[s for s in specs if s["batch"]==b]
            self.assertEqual(len(picked),12)
            self.assertEqual(sum(s["kind"]=="basket" for s in picked),4)
        n=700;x=np.exp(.001*np.arange(n)+.03*np.sin(np.arange(n)/3));s=Series([],x)
        c=next(c for c in specs if c["id"]=="ETH-ema-c3-fixed")
        w=single_signal(s,c);v=single_signal(s,dict(c,risk="vol"))
        self.assertTrue((v<=w).all())
        self.assertTrue(np.allclose(single_signal(s,dict(c,risk="cap")),w*.65))


if __name__=="__main__":unittest.main()
