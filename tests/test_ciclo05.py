"""Causality and annual comparisons independent of private accounts."""
from datetime import date,timedelta
import unittest
from lean.ciclo05.qqq_verify import schedule
from lean.ciclo05.report import score


class ResearchCycleTest(unittest.TestCase):
    def test_budget_uses_prior_completed_bar_and_monthly_review(self):
        dates=[date(2019,1,1)+timedelta(days=i) for i in range(500)]
        asset={d:100. for d in dates}
        peer=asset.copy()
        first=date(2020,1,1)
        asset[first]=10000.
        asset[date(2020,1,31)]=101.
        _,labels,weights=schedule(asset,peer,dates)
        by_day=dict(zip(dates[1:],weights['REL']))
        self.assertEqual(labels[dates.index(first)-1],first-timedelta(days=1))
        self.assertEqual(by_day[first],0.)
        self.assertEqual(by_day[date(2020,1,2)],0.)
        self.assertEqual(by_day[date(2020,2,1)],1.)
        self.assertTrue(all(x in (0,1) for x in weights['REL']))

    def test_transfer_preserves_the_frozen_entry(self):
        import numpy as np
        from lean.swing05.engine import create_signals
        from lean.ciclo05.etf_pullback import weights
        random=np.random.default_rng(129)
        close=np.exp(np.cumsum(random.normal(.001,.02,600)))
        bars=np.column_stack((np.arange(len(close))*86400,close,close*1.01,close*.99,close,np.ones(len(close))))
        original=create_signals(bars)
        np.testing.assert_array_equal(weights(close,original['EMA16']),original['PULL1'])
        changed=close.copy()
        changed[400:]*=1.5
        np.testing.assert_array_equal(weights(changed,original['EMA16'])[:400],original['PULL1'][:400])

    def test_total_loss_excludes_undefined_subsequent_years(self):
        row=dict(period=('2020-01-01','2022-09-30'),annual={'2020':0.,'2021':.12,'2022':.01})
        result=score(row,{'2020':-1.,'2021':None,'2022':None},{},{})
        self.assertEqual((result['wins'],result['annual_comparable'],result['annual_expected']),(1,1,2))
        self.assertFalse(result['every_year'])


if __name__=='__main__':unittest.main()
