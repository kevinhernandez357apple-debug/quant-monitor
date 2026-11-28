"""Verifiche sintetiche dei lotti 23–26 e trasporto dei target simmetrici."""
from collections import Counter
from types import SimpleNamespace
import unittest

import numpy as np

from lean.gold import wave_next_research as wave
from lean.gold.engine import _assign_orders


def panel():
    d = np.arange(19000, 20251)
    d = d[(d+3) % 7 < 5]
    h = (d[:, None]*wave.D + np.arange(18)*wave.H).ravel()
    rng = np.random.default_rng(123126)
    c = 1000 * np.exp(rng.normal(0., .002, len(h)).cumsum())
    o = np.r_[1000, c[:-1]]
    b = dict(time=h, first_tick_utc=h+.5, last_tick_utc=h+wave.H-1.)
    for side, spread in (("bid", -.001), ("ask", .001)):
        for name, v in (("open", o), ("close", c), ("high", np.maximum(o,c)), ("low", np.minimum(o,c))):
            b[side+"_"+name] = v+spread
    return b


class Mechanisms(unittest.TestCase):
    def test_mixed_batches_and_control_identity(self):
        primary = wave.configs()
        caps = wave.short_cap_configs()
        all_rows = primary+caps
        self.assertEqual(len({r["id"] for r in all_rows}), 32)
        for lot in range(23,27):
            rows = [r for r in all_rows if r["research_batch"] == lot]
            self.assertEqual(Counter(r["family"] for r in rows), dict.fromkeys("CDFE", 2))
        self.assertEqual(Counter(r["research_kind"] for r in primary), dict(new_hypothesis=4,variant=12))
        self.assertEqual(Counter(r["direction"] for r in primary), dict(LF=8, LS=8))
        for cfg in all_rows:
            self.assertIn(cfg["paired_control"], cfg["controls"])
            self.assertTrue(cfg["criterion"] and cfg["calendar"] and "2,5%" in cfg["sizing"])
            self.assertIn(cfg["direction"], ("LF", "LS"))
        for cfg in caps:
            self.assertEqual(cfg["research_kind"], "variant")
            self.assertEqual(cfg["direction"], "LS")
            self.assertTrue(cfg["paired_control"].endswith("LS"))

    def test_shock_retracement_and_timeout(self):
        a = np.full(72, 100.)
        a[64:] = [90, 92, 93, 94, 95, 96, 96, 96]
        s = wave._shock(a,.90)
        np.testing.assert_array_equal(s[65:69], [1.,1.,1.,0.])
        a[64:] = [110, 108, 99, 98, 98, 98, 98, 98]
        np.testing.assert_array_equal(wave._shock(a,.97)[65:67], [-1.,0.])
        a[65] = 111
        self.assertEqual(wave._shock(a,.97)[65], 0.)

    def test_clock_negative_and_fixed_exit_without_future_data(self):
        day = 19004  # Wednesday
        while (day+3)%7>=5:
            day += 1
        t = day*wave.D + np.arange(8,14)*wave.H
        b = dict(first_tick_utc=t+1.,last_tick_utc=t+wave.H-1.)
        mid = [np.ones(6)*100,None,None,np.linspace(99.,98.,6)]
        orders = wave._clock(b,t,mid,.4)
        start = day*wave.D + 14*wave.H
        self.assertEqual(orders[start]["target"], -1.)
        self.assertEqual(orders[start]["valid_until"],start+wave.H-.001)
        self.assertEqual(orders[start+3*wave.H],dict(target=0.,style="target",decision_time=start))
        b["last_tick_utc"][2] -= 121.
        self.assertEqual(wave._clock(b,t,mid,.2), {})

    def test_weekday_embargo_against_reference_loop(self):
        rng=np.random.default_rng(17419)
        days=np.arange(19000,19800)
        days=days[(days+3)%7<5]
        days=np.delete(days,[28,33,299])
        r=np.r_[0.,rng.normal(0,.01,len(days)-1)]
        close=1000*np.exp(r.cumsum())
        target=wave._weekday(days,close,40)
        i=450
        wd=wave._next_weekday(days[i])
        candidates=[j for j in range(2,i-4) if (days[j]-wd)%7==0
                    and days[j]==wave._next_weekday(days[j-1]) and days[j-1]==wave._next_weekday(days[j-2])][-40:]
        same=[r[j] for j in candidates if np.sign(r[j-1])==np.sign(r[i])]
        opp=[r[j] for j in candidates if np.sign(r[j-1])==-np.sign(r[i])]
        self.assertGreaterEqual(min(len(same),len(opp)),6)
        diff=np.median(same)-np.median(opp)
        self.assertEqual(target[i],np.sign(diff) if abs(diff)>.00025 else 0.)
        self.assertLessEqual(max(candidates),i-5)

    def test_residual_tails_against_sequential_ols(self):
        rng=np.random.default_rng(126)
        prices=np.exp(rng.normal(0,.01,290).cumsum())*1900
        r=np.diff(np.log(prices))
        residual=[]
        for j in range(41,len(r)):
            past=r[j-41:j]
            x=np.column_stack([np.ones(40),past[:-1]])
            intercept,beta=np.linalg.lstsq(x,past[1:],rcond=None)[0]
            residual.append(r[j]-intercept-beta*past[-1])
        a=wave._residual_tail(prices,40)
        self.assertTrue(np.isnan(a[:81]).all())
        for i in range(81,len(prices)):
            sorted_r=np.sort(residual[i-81:i-41])
            up=np.maximum(sorted_r[-4:],0).mean()
            down=np.maximum(-sorted_r[:4],0).mean()
            score=(up-down)/(up+down)
            self.assertEqual(a[i],np.sign(score) if abs(score)>.10 else 0.)
        np.testing.assert_array_equal(wave._residual_tail(np.ones(200),80)[121:],0.)

    def test_caps_keep_fractional_targets_and_seed(self):
        orders = {100:dict(target=1.,style="target",decision_time=99),
                  200:dict(target=-.9,decision_time=199,valid_until=210),
                  300:dict(target=-.15,decision_time=299), 400:dict(target=0.,decision_time=399)}
        plan = SimpleNamespace(start=0,end=1,hours=[100,200,300,400],first_ticks=[100.5,200.5,300.5,400.5])
        for cap in wave.SHORT_CAPS:
            updated = wave.cap_orders(orders,cap)
            assigned,discarded = _assign_orders(plan,updated)
            self.assertEqual(discarded,0)
            self.assertEqual([o[1] for o in assigned.values()],[1.,-cap,-.15,0.])
            self.assertEqual(updated[200]["valid_until"],210)
        raw,_ = _assign_orders(plan,{200:dict(orders[200],target=-1.)})
        self.assertEqual(raw[1][1], -1.)
        self.assertEqual(orders[200]["target"],-.9)
        self.assertEqual(wave.configs(),wave.configs())
        self.assertEqual(wave.short_cap_configs(),wave.short_cap_configs())

    def test_all_prefixes_and_parent_target_transformation(self):
        bars=panel()
        rows=wave.configs()+wave.short_cap_configs()
        sampled=[19702*wave.D+14*wave.H, 20003*wave.D+12*wave.H]
        whole={r["id"]:wave.build_orders(bars,r) for r in rows}
        for r in rows:
            baseline=whole[r["id"]]
            self.assertTrue(baseline)
            for cutoff in sampled:
                short={k:v[bars["time"]+wave.H<=cutoff] for k,v in bars.items()}
                truncated=wave.build_orders(short,r)
                expected={t:o for t,o in baseline.items() if t<cutoff}
                self.assertEqual({t:o for t,o in truncated.items() if t<cutoff},expected,r["id"])
            if r["direction"]=="LF":
                self.assertTrue(all(o["target"]>=0 for o in baseline.values()))
            elif "short_cap" in r["params"]:
                original=whole[r["paired_control"]]
                self.assertEqual(baseline,wave.cap_orders(original,r["params"]["short_cap"]))
            else:
                self.assertTrue(any(o["target"]==-1 for o in baseline.values()),r["id"])
                lf=whole[r["paired_control"]]
                self.assertEqual(set(baseline),set(lf))
                self.assertTrue(all(lf[t]==dict(o,target=max(0,o["target"])) for t,o in baseline.items()))


if __name__ == "__main__":
    unittest.main()
