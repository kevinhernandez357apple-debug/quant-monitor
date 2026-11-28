from datetime import date, datetime, timezone
from functools import partial
import unittest

try:
    import numpy as np
except ImportError as exc:
    raise unittest.SkipTest("La campagna usa NumPy del Python di sistema") from exc

from lean.gold import engine
from lean.gold.astra_funding import CalendarAccount, Rollover, covered_dates, longest_fresh, ny_cutoff, run_account


def bars(*hours):
    fields = {k:[] for k in ('time','first_tick_utc','last_tick_utc','bid_open','ask_open','bid_close','ask_close')}
    for hour in hours:
        tick = int(datetime.fromisoformat(hour).replace(tzinfo=timezone.utc).timestamp())
        values = [tick,tick+.1,tick+3599.,99.95,100.05,99.95,100.05]
        for key,val in zip(fields,values,strict=True):
            fields[key].append(val)
    return {k:np.array(v) for k,v in fields.items()}


def sample():
    b = bars('2024-01-31T18:00','2024-01-31T22:00','2024-02-01T00:00','2024-02-01T23:00')
    plan = engine.prepare(b,'2024-01-31','2024-02-01')
    rates = {}
    for t,kind,_,_ in plan.events:
        if kind == 0:
            rates[t] = Rollover(t,3,'bvi',-20.,10.,'synthetic')
    return b,plan,rates


class FundingReplay(unittest.TestCase):
    def test_units_signed_days_and_explicit_zero(self):
        rate = Rollover(0,3,'bvi',-10.,5.,'test')
        self.assertEqual(rate.cashflow(4,1000), -4)
        self.assertEqual(rate.cashflow(-8,1000), 4)
        jp = Rollover(0,3,'jp',-12.,6.,'test')
        self.assertAlmostEqual(jp.cashflow(-4,1000), 2)
        zero = Rollover(0,0,'jp',-12.,6.,'test')
        self.assertEqual(zero.cashflow(9,1000), 0.)

    def test_calendar_dst_missing_and_fresh_selection(self):
        fri=date(2024,3,8)
        mon=date(2024,3,11)
        self.assertEqual(datetime.fromtimestamp(ny_cutoff(fri),timezone.utc).hour,22)
        self.assertEqual(datetime.fromtimestamp(ny_cutoff(mon),timezone.utc).hour,21)
        with self.assertRaisesRegex(ValueError,'mancante'):
            covered_dates({},fri,mon)
        self.assertEqual(longest_fresh(fri,mon,{fri:640.,mon:10.}), (date(2024,3,9),mon))

    def test_posted_changes_both_books_after_deposit(self):
        b,plan,rates = sample()
        signals = {int(t):{'target':1.} for t in b['time']}
        for pac in (True,False):
            with self.subTest(pac=pac):
                sums, details = run_account(plan, signals, 500, rates, 1., pac)
                self.assertGreater(sums['changed_fill_events'], 0)
                self.assertEqual(details['constant']['flows'][0][:2], details['posted']['flows'][0][:2])
                self.assertNotEqual(details['constant']['flows'][0][2], details['posted']['flows'][0][2])
                self.assertNotEqual(sums['fixed']['final'], sums['posted']['final'])
                self.assertAlmostEqual(sums['checks']['posted']['final_cash_residual_usd'],0.,places=8)

    def test_large_debit_triggers_margin_before_next_fill(self):
        b,plan,rates = sample()
        for r in list(rates.values()):
            rates[r.cutoff] = Rollover(r.cutoff,1,'bvi',-1000.,0.,'test')
        for pac in (True,False):
            acc=engine._account(plan,{int(b['time'][0]):{'target':1.}},0,engine.SCENARIOS['base'],pac,
                                account_factory=partial(CalendarAccount,rates=rates,step_oz=1.))
            self.assertGreaterEqual(acc['summary']['margin_closeouts'],1)
            self.assertEqual(acc['trades'][1]['reason'],'margin')
            self.assertEqual(acc['trades'][1]['position'],0)
