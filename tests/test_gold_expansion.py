from datetime import datetime,timezone
import unittest
try:
    import numpy as np
except ImportError as exc:
    raise unittest.SkipTest("NumPy richiesto per i test GOLD") from exc
from lean.gold.next_batch import REGISTRY, _daily_signals, build_extra, extra_cards,extra_configs

H=3600
D=86400

def epoch(value):
    return int(datetime.fromisoformat(value).replace(tzinfo=timezone.utc).timestamp())

def bars(ts,opens=None,closes=None):
    ts=np.array(ts)
    opens=np.full(len(ts),100.) if opens is None else np.asarray(opens,dtype=float)
    closes=opens.copy() if closes is None else np.asarray(closes,dtype=float)
    body=dict(time=ts,first_tick_utc=ts+.5,last_tick_utc=ts+3599)
    for side,delta in (("bid",-.01),("ask",.01)):
        for key,z in (("open",opens),("close",closes),("high",np.maximum(opens,closes)),("low",np.minimum(opens,closes))):
            body[side+"_"+key]=z+delta
    return body

def rule(tag):
    return next(c for c in extra_configs() if c["card"]==tag)

class GoldExpansion(unittest.TestCase):
    def test_registry_has_six_distinct_comparisons(self):
        cards=extra_cards();configs=extra_configs()
        self.assertEqual(len(set(r["family"] for r in cards)),6)
        self.assertEqual(len({c["card"] for c in configs}),6)
        for c in configs:self.assertIn("G0",c["rule"])

    def test_skipped_week_and_second_close(self):
        prices=np.ones(127)*100
        prices[-6]=130
        prices[-1]=80
        s=_daily_signals("G077",REGISTRY["G077"][5],range(127),prices,prices,prices)
        self.assertEqual(s[-1],1)
        self.assertLess(prices[-1],prices[0])
        price=np.array([100.]*55+[102.,101.,105.,106.,99.])
        s=_daily_signals("G078",REGISTRY["G078"][5],range(len(price)),price,price,price)
        self.assertEqual(s[-5:].tolist(),[0.,0.,0.,1.,0.])

    def test_cash_buffer_state_only_at_weekly_dates(self):
        first=epoch("2019-01-01")
        ts=np.arange(first,first+125*D,H)
        rng=np.random.default_rng(917)
        daily=100*np.exp(np.cumsum(rng.normal(0,.0004,125)))
        daily[48:80]*=np.exp(.05*np.arange(32)%0.18)
        o=daily[(ts-first)//D]
        out=build_extra(bars(ts,o,o),rule("G081"))
        observed={row["target"] for row in out.values()}
        self.assertIn(1.,observed)
        self.assertIn(.25,observed)
        weeks=[datetime.fromtimestamp(t,timezone.utc).isocalendar()[:2] for t in out]
        self.assertEqual(len(weeks),len(set(weeks)))

    def test_gap_reentry_not_weekend_or_future_close(self):
        # Wednesday in January. Maintenance 16–18 New York, no 17 hour.
        t=epoch("2022-01-05T21:00")
        b=bars([t,t+2*H,t+3*H,t+4*H,t+5*H],[100,99,99.7,100,100],[100,99.6,100.2,100,100])
        o=build_extra(b,rule("G079"))
        self.assertEqual(list(o),[t+3*H,t+4*H])
        self.assertEqual(o[t+4*H]["decision_time"],t+4*H)
        prefix={k:v[:3] for k,v in b.items()}
        self.assertEqual(build_extra(prefix,rule("G079")),{t+3*H:o[t+3*H]})
        b["first_tick_utc"][1]+=700
        self.assertEqual(build_extra(b,rule("G079")),{})

    def test_intervening_dst_calendar_agreement_and_monday_exit(self):
        t=epoch("2022-03-15")
        ts=np.arange(t,t+D,H)
        close=np.ones(24)*100
        # UK remains on GMT and the US has already moved to summer time.
        close[9]=101;close[14]=101
        out=build_extra(bars(ts,closes=close),rule("G080"))
        self.assertEqual(list(out),[t+15*H,t+18*H])
        close[14]=99
        self.assertEqual(build_extra(bars(ts,closes=close),rule("G080")),{})
        friday=epoch("2022-03-11T20:00")
        # Friday 15 EST precedes Monday 09 EDT (Monday 13 UTC).
        monday=epoch("2022-03-14T13:00")
        out=build_extra(bars([friday,monday]),rule("G082"))
        self.assertEqual(list(out),[friday,monday])
        self.assertLess(out[monday]["decision_time"],monday)

    def test_prefix_for_all_six_on_synthetic_input(self):
        base=epoch("2017-01-01")
        ts=np.arange(base,base+370*D,H)
        rng=np.random.default_rng(94)
        o=100*np.exp(np.cumsum(rng.normal(0,.002,len(ts))))
        c=o*np.exp(rng.normal(0,.001,len(ts)))
        data=bars(ts,o,c)
        split_idx=24*270+4
        sub={k:v[:split_idx] for k,v in data.items()}
        for config in extra_configs():
            out=build_extra(data,config)
            short=build_extra(sub,config)
            self.assertEqual(short,{t:r for t,r in out.items() if t<ts[split_idx]},config["card"])
