"""Regressioni con quotazioni e ticket interamente sintetici."""
from datetime import datetime, timezone
import tempfile
import unittest
from pathlib import Path

import numpy as np

from lean.annaly import quotes, replay


def iso(ms):
    return datetime.fromtimestamp(ms/1_000,timezone.utc).isoformat()


class Tape:
    def __init__(self, ticks):
        self.tape = np.asarray(ticks,dtype=quotes.DT)
        self.arrays = {0:self.tape}

    def interval(self, start, end):
        q = self.tape
        return q[(q['ms']>=start)&(q['ms']<end)]

    def before(self, time):
        return self.tape[self.tape['ms']<=time][-1]


class AnnalyReplayTests(unittest.TestCase):
    t = replay.ms('2026-10-05T10:00:00+00:00')
    cost = dict(latency_s=5,spread_multiplier=1,slippage_per_oz_side=.05,
                commission_per_oz_side=.035,funding_pa=.05)

    def signal(self, side='buy', updates=None):
        return dict(id=1, side=side, available=iso(self.t),low=100.,high=101.,
                    stop=99. if side=='buy' else 102.,valid_stop=True,
                    target_template_valid=True,updates=[] if updates is None else updates)

    def update(self,offset,kind,**kw):
        return dict(id=2, available=iso(self.t+offset), published=iso(self.t+offset),
                    edited=None,operations=[dict(kind=kind,**kw)])

    def tape(self,ticks):
        return Tape([(self.t+ts,b,a) for ts,b,a in ticks])

    def test_train_of_two_targets_then_stop_stays_one_position(self):
        tape = self.tape([(0,100.,100.1),(4_999,99.9,100.),(5_000,100.,100.2),
                          (6_000,121.,121.2),(7_000,98.,98.2)])
        trade = replay.path(self.signal(),tape,self.cost)
        self.assertEqual(trade['entry'],self.t+5_000)
        self.assertAlmostEqual(trade['entry_px'],100.25)
        self.assertEqual([(x['t']-self.t,x['action'],x.get('leg')) for x in trade['exits']],
                         [(6_000,'target',0),(6_000,'target',1),(7_000,'stop',None)])
        self.assertAlmostEqual(trade['exits'][-1]['px'],97.95)

    def test_short_uses_bid_for_entry_and_ask_for_stop(self):
        tape = self.tape([(5_000,99.99,100.7),(6_000,100.8,101.1),(7_000,100.9,102.0)])
        trade = replay.path(self.signal('sell'),tape,self.cost)
        self.assertEqual(trade['entry'],self.t+6_000)
        self.assertAlmostEqual(trade['entry_px'],100.75)
        self.assertEqual(trade['exits'][0]['action'],'stop')
        self.assertAlmostEqual(trade['exits'][0]['px'],102.05)

    def test_pending_cancel_precedes_tick_at_identical_effective_time(self):
        sig = self.signal(updates=[self.update(1_000,'cancel')])
        tape = self.tape([(5_000,103.,104.),(6_000,100.,100.2)])
        trade = replay.path(sig,tape,self.cost)
        self.assertEqual(trade['state'],'cancelled')
        self.assertNotIn('entry',trade)

    def test_pending_zone_amendment_then_breakeven(self):
        sig = self.signal(updates=[
            self.update(1_000,'move_entry',low=102.,high=103.,stop=101.,side='buy'),
            self.update(3_000,'breakeven')
        ])
        tape = self.tape([(5_000,103.,104.),(6_000,102.1,102.3),(7_000,102.4,102.5),(8_000,102.1,102.4)])
        trade = replay.path(sig,tape,self.cost)
        self.assertEqual(trade['entry'],self.t+6_000)
        self.assertAlmostEqual(trade['initial_stop'],101.)
        self.assertEqual(trade['exits'][-1]['t'],self.t+8_000)
        self.assertEqual(trade['exits'][-1]['action'],'stop')

    def test_close_effective_first_future_quote(self):
        sig = self.signal(updates=[self.update(2_000,'close')])
        tape = self.tape([(5_000,100.,100.2),(6_999,101.,101.2),(7_800,99.8,100.)])
        trade = replay.path(sig,tape,self.cost)
        self.assertEqual(trade['exits'][-1]['t'],self.t+7_800)
        self.assertEqual(trade['exits'][-1]['action'],'close')
        self.assertAlmostEqual(trade['exits'][-1]['px'],99.75)

    def test_expiry_exits_at_first_observed_tick(self):
        cutoff = 5_000+replay.DAY
        tape = self.tape([(5_000,100.,100.2),(cutoff+100,98.5,99.)])
        trade = replay.path(self.signal(),tape,self.cost)
        self.assertEqual(trade['exits'][-1]['action'],'expiry')
        self.assertEqual(trade['exits'][-1]['t'],self.t+cutoff+100)
        self.assertTrue(trade['gap'])

    def test_first_tick_at_same_millisecond_does_not_precede_own_fill(self):
        tape = self.tape([(5_000,90.,91.),(5_000,100.,100.2),(6_000,106.,106.2)])
        p = replay.path(self.signal(),tape,self.cost)
        self.assertEqual(p['entry_ordinal'],1)
        self.assertEqual(p['exits'][0]['action'],'target')
        self.assertEqual(p['exits'][0]['t'],self.t+6_000)

    def test_claim_excludes_later_quote_at_stop_millisecond(self):
        sig=self.signal()
        tape=self.tape([(5_000,100.,100.2),(6_000,98.,98.5),(6_000,115.,115.2)])
        p=replay.path(sig,tape,self.cost)
        u=self.update(6_000,'other');u['claim']={'kind':'pips','pips':100}
        self.assertNotEqual(replay.classify_claim(sig,p,u,tape,self.cost),'supported')
        self.assertEqual(p['exits'][0]['ordinal'],0)

    def test_claim_stops_when_all_legs_are_closed_by_targets(self):
        sig=self.signal(updates=[self.update(2_000,'move_target',price=102.,scope='all')])
        tape=self.tape([(5_000,100.,100.2),(7_000,102.1,102.3),(8_000,111.,111.5)])
        p=replay.path(sig,tape,self.cost)
        claim=self.update(8_000,'other');claim['claim']={'kind':'pips','pips':100}
        self.assertNotEqual(replay.classify_claim(sig,p,claim,tape,self.cost),'supported')

    def test_numeric_stop_amendment(self):
        sig=self.signal(updates=[self.update(2_000,'move_stop',price=101.5)])
        tape=self.tape([(5_000,100.,100.2),(6_000,103.,103.1),(7_000,101.2,101.3)])
        p=replay.path(sig,tape,self.cost)
        self.assertEqual(p['exits'][0]['action'],'stop')
        self.assertAlmostEqual(p['exits'][0]['px'],101.15)

    def test_optional_management_affects_only_later_claims(self):
        sig=self.signal(updates=[self.update(2_000,'partial',fraction=.5,optional=True)])
        tape=self.tape([(5_000,100.,100.2),(6_000,106.,106.2),(7_000,108.,108.5)])
        p=replay.path(sig,tape,self.cost)
        self.assertTrue(p['uncertain_management'])
        for t, expected in ((6_000,'supported'),(7_000,'unverifiable')):
            claim=self.update(t,'other');claim['claim']={'kind':'pips','pips':50}
            self.assertEqual(replay.classify_claim(sig,p,claim,tape,self.cost),expected)

    def test_intermediate_update_does_not_break_gap(self):
        sig=self.signal(updates=[self.update(600_000,'move_entry',low=100.,high=101.,stop=99.,side='buy')])
        tape=self.tape([(5_000,103.,103.2),(1_201_000,100.,100.2)])
        self.assertTrue(replay.path(sig,tape,self.cost)['entry_gap'])

    def test_conditional_close_waits_for_threshold(self):
        sig=self.signal(updates=[self.update(2_000,'close_at_price',price=102.)])
        tape=self.tape([(5_000,100.,100.2),(6_000,101.,101.2),(7_000,101.1,101.3),(8_000,102.1,102.3)])
        p=replay.path(sig,tape,self.cost)
        self.assertTrue(p['uncertain_management'])
        self.assertEqual([(o['t']-self.t,o['action']) for o in p['exits']],[(8_000,'close')])

    def test_update_all_targets_closes_all_legs(self):
        sig=self.signal(updates=[self.update(2_000,'move_target',price=102.,scope='all')])
        tape=self.tape([(5_000,100.,100.2),(6_000,101.,101.2),(7_000,101.1,101.3),(8_000,102.1,102.3)])
        p=replay.path(sig,tape,self.cost)
        self.assertEqual(p['state'],'resolved')
        self.assertEqual([(o['action'],o.get('leg')) for o in p['exits']],[('target',0),('target',1),('target',2)])

    def test_gap_before_entry_prevents_supported_claim(self):
        sig=self.signal()
        tape=self.tape([(5_000,103.,103.2),(1_000_000,100.,100.2),(1_001_000,111.,111.2)])
        p=replay.path(sig,tape,self.cost)
        self.assertTrue(p['entry_gap'])
        claim=self.update(1_001_000,'other');claim['claim']={'kind':'pips','pips':100}
        self.assertEqual(replay.classify_claim(sig,p,claim,tape,self.cost),'unverifiable')

    def test_silent_tape_never_proves_absence_of_fill(self):
        tape = self.tape([(5_000,120.,120.2)])
        trade = replay.path(self.signal(),tape,self.cost)
        self.assertTrue(trade['gap'])
        self.assertEqual(trade['state'],'unresolved_entry')

    def test_continuous_observation_proves_expiry_without_entry(self):
        tape = self.tape([(5_000+k*60_000,120.,120.2) for k in range(241)])
        trade = replay.path(self.signal(),tape,self.cost)
        self.assertFalse(trade['gap'])
        self.assertEqual(trade['state'],'never_entered')

    def test_claim_only_uses_actionable_exit_side_after_fill(self):
        sig = self.signal()
        tape = self.tape([(5_000,100.,100.2),(6_000,104.,111.),(7_000,111.,111.2)])
        trade = replay.path(sig,tape,self.cost)
        claim = self.update(6_000,'other');claim['claim']={'kind':'pips','pips':100}
        self.assertEqual(replay.classify_claim(sig,trade,claim,tape,self.cost),'contradicted')
        claim['available']=iso(self.t+7_000);claim['published']=claim['available']
        self.assertEqual(replay.classify_claim(sig,trade,claim,tape,self.cost),'supported')
        claim['edited']=iso(self.t+8_000)
        self.assertEqual(replay.classify_claim(sig,trade,claim,tape,self.cost),'unverifiable')

    def test_claim_missing_quotes_is_unverifiable(self):
        sig = self.signal()
        tape = self.tape([(5_000,100.,100.2),(1_000_000,111.,111.2)])
        p = replay.path(sig,tape,self.cost)
        u = self.update(1_000_000,'other');u['claim']={'kind':'pips','pips':100}
        self.assertEqual(replay.classify_claim(sig,p,u,tape,self.cost),'unverifiable')

    def test_closing_sizes_never_overfill(self):
        available=[1,2,4]
        first = replay.fractions(dict(action='partial',fraction=2/3),available)
        self.assertEqual(sum(first),4)
        remainder=[x-y for x,y in zip(available,first)]
        second = replay.fractions(dict(action='target',leg=0),remainder)
        self.assertEqual(sum(second),0)
        final = replay.fractions(dict(action='stop'),remainder)
        self.assertEqual(sum(first)+sum(final),sum(available))
        self.assertTrue(all(n>=0 for n in final))

    def test_cash_and_fees_account_for_round_trip_float_and_risk_limit(self):
        entry = self.t
        tape = self.tape([(0,100.,100.),(1_000,102.,102.)])
        cost=dict(self.cost,commission_per_oz_side=.10,slippage_per_oz_side=0,funding_pa=0)
        def ticket(i):
            return dict(id=i,entry=entry,side=1,entry_px=100.,distance=10.,
                        gap=False,uncertain_management=False,
                        exits=[dict(t=entry+1_000,action='close',px=102.)])
        tape = Tape([(replay.START,100.,100.), *[tuple(row) for row in tape.tape],
                     (replay.END,102.,102.)])
        summary, done = replay.account([ticket(i) for i in range(1,7)],tape,cost,0,[])
        self.assertGreater(summary['risk_skips'],0)
        # 5 oz at first allocation; later equity net of fees permits smaller next allocations.
        self.assertAlmostEqual(done[0]['pnl'],5*(2-2*.10))
        self.assertAlmostEqual(summary['ending_usd']-10_000,sum(r['pnl'] for r in done))
        self.assertAlmostEqual(summary['net_usd'],sum(r['pnl'] for r in done))
        self.assertEqual(summary['open_positions'],0)

    def test_quote_boundaries_cross_month_and_keep_duplicate_sequence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for month, rows in ((8,[(5,10.,11.)]),(9,[(6,11.,12.),(6,12.,13.)]),
                                (10,[(7,13.,14.)]),(11,[(8,14.,15.)])):
                np.array(rows,dtype=quotes.DT).tofile(root/f'2026-{month:02d}.ticks')
            feed=quotes.Quotes(root)
            self.assertEqual(feed.interval(5,7)['bid'].tolist(),[10.,11.,12.])
            self.assertEqual(feed.before(6)['bid'],12.)
            self.assertIsNone(feed.before(4))


if __name__=='__main__':
    unittest.main()
