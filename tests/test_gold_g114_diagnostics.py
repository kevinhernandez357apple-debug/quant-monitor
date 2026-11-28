import unittest

from lean.gold import engine, g114_diagnostics as diagnostic
from lean.gold.attribution import annual_prices
from tests.test_gold_engine import tiny


class G114DiagnosticTests(unittest.TestCase):
    def test_always_long_and_risk_preserve_calendar_repetition_and_expiry(self):
        rows={0:dict(target=.5,decision_time=-2,valid_until=1),
              3600:dict(target=.5,decision_time=3599,valid_until=3620),
              7200:dict(target=1.,decision_time=7195,valid_until=7230)}
        for arm,targets in [('always_long',[1.,1.,1.]),('risk_50',[.25,.25,.5]),('risk_75',[.375,.375,.75])]:
            adjusted=diagnostic.transform(rows,arm)
            self.assertEqual([r['target'] for r in adjusted.values()],targets)
            self.assertEqual([r['decision_time'] for r in adjusted.values()],[-2,3599,7195])
            self.assertEqual([r['valid_until'] for r in adjusted.values()],[1,3620,7230])
        self.assertEqual(rows[0]['target'],.5)

    def test_scaled_cash_granularity_same_open_flow_and_funding_bridge(self):
        data=tiny(('2024-01-30T10:00',1600,1600),('2024-01-31T10:00',1600,1600),
                  ('2024-02-01T10:00',1600,1800),('2024-02-02T10:00',1800,1800))
        plan=engine.prepare(data,'2024-01-30','2024-02-02')
        prices=annual_prices(plan);costs=engine.SCENARIOS['base']
        def replay(multiplier,monthly,c):
            return diagnostic.account(engine,plan,{},monthly,c,multiplier,True,prices,None)[0]
        one=replay(1,500,costs)
        ten=replay(10,500,costs)
        for scale,act in ((1,one),(10,ten)):
            self.assertEqual(act['summary']['contributed'],10500*scale)
            self.assertEqual(act['same_open_flow']['deposits'],1)
            self.assertLess(abs(act['cash_reconciliation_usd']),1e-7)
            self.assertLess(abs(act['nav_reconciliation_usd']),1e-7)
        self.assertEqual(one['same_open_flow']['incremental_bought_oz'],0)
        self.assertGreater(ten['same_open_flow']['incremental_bought_oz'],0)
        self.assertNotEqual(diagnostic.normalized_granularity(ten['summary'],one['summary'])['final'],0)
        neutral=replay(1,500,engine.SCENARIOS['neutral'])
        delta=diagnostic.rate_bridge(one,neutral,.05)['total']
        self.assertAlmostEqual(delta['profit_difference'],delta['total_sizing_feedback']+delta['funding_direct_on_zero_rate_position'])
        self.assertLess(delta['funding_direct_on_zero_rate_position'],0)

    def test_exposure_over_100_can_follow_financing_without_new_buy(self):
        account=diagnostic.tracker(engine.Account,10000)(engine.SCENARIOS['base'])
        account.last_clock=None
        account.elapsed=account.gross_seconds=account.signed_seconds=0.
        account.start_year(2024)
        account.mark(1000.,1000.)
        account.qty=10
        account.cash=2.
        account.accrue(0.)
        account.accrue(10.)
        account.finance(10.,5,1000.)
        account.accrue(30.)
        self.assertEqual(account.held['over_seconds'],20.)
        self.assertEqual(account.held['seconds'],30.)
        self.assertGreater(account.held['peak_observed_weight'],1.)
