import unittest
from lean.ciclo07.metrics import summarize
from lean.ciclo07.integrate import flow_irr
from lean.ciclo07.followup import fill_cost, evaluate


class MoneyDiagnostics(unittest.TestCase):
    def test_external_flow_on_closed_day(self):
        d=summarize(['2024-01-05','2024-01-06','2024-01-08'],[100,150,145],[0,50,0],100,[True,False,True],[])
        self.assertEqual((d['positive'],d['negative'],d['zero']),(0,1,1))
        self.assertEqual(d['net_usd'],-5.)
        self.assertEqual(d['mean_day_usd'],-2.5)
        self.assertEqual(d['worst_week_usd'],-5.)

    def test_money_weighted_return_with_deposits_and_no_profit(self):
        self.assertAlmostEqual(flow_irr(dict(start='2024-01-01',end='2024-12-31',monthly=500,
             initial=1000,flow_dates=['2024-02-01','2024-03-01'],final=2000)),0)

    def test_book_crossing_both_sides(self):
        self.assertAlmostEqual(fill_cost([[100,20]],[[98,20]],1010,.01,0),-39.8)
        self.assertIsNone(fill_cost([[100,20]],[[98,1]],1010,.01,0))
        self.assertIsNone(fill_cost([[100,1]],[[98,20]],1010,.01,0))

    def test_missing_snapshot_prevents_forward_pair(self):
        self.assertEqual(evaluate({},0,667),(0,[]))
