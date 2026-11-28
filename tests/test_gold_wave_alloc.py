from datetime import datetime, timedelta, timezone
import unittest

try:
    import numpy as np
except ImportError as exc:
    raise unittest.SkipTest("Richiede NumPy") from exc

from lean.gold.wave_alloc import RULES, NY, HOUR, DAY, cards, configs, build_orders
from lean.gold.signals import build_orders as baseline


def ts(value):
    return int(datetime.fromisoformat(value).replace(tzinfo=timezone.utc).timestamp())


def sample(hours, close=None):
    hours=np.asarray(hours)
    levels=np.full(len(hours),100.) if close is None else np.asarray(close,dtype=float)
    result={"time":hours,"first_tick_utc":hours+.2,"last_tick_utc":hours+HOUR-1}
    for side,adjustment in (("bid",-0.01),("ask",0.01)):
        for key in ("open","close","high","low"):
            result[side+"_"+key]=levels.copy()+adjustment
    return result


def cfg(card, index=0):
    return [c for c in configs() if c["card"]==card][index]


class GoldWaveAlloc(unittest.TestCase):
    def test_transfer_local_dst_break_and_reclaim(self):
        # US summer time, UK winter time. London closes 09/10/11 UTC.
        begin=ts("2022-03-17")
        h=np.arange(begin,begin+DAY,HOUR)
        levels=np.full(24,100.)
        levels[[8,9,10]]=[99,101,100]
        for n,closes in enumerate(([102,103],[98,100])):
            levels[[13,14]]=closes
            b=sample(h,levels)
            out=build_orders(b,cfg("G089",n))
            self.assertEqual(list(out),[h[15],h[18]])
            self.assertEqual(out[h[15]]["decision_time"],h[15])
            self.assertEqual(out[h[18]]["target"],0.)
            b["last_tick_utc"][9]=h[9]+HOUR-121
            self.assertFalse(build_orders(b,cfg("G089",n)))

    def test_opening_spread_uses_only_twenty_prior_dates(self):
        dates=[]
        d=datetime(2022,3,1,9,tzinfo=NY)
        while len(dates)<21:
            if d.weekday()<5:
                dates.append(int(d.timestamp()))
            d+=timedelta(days=1)
        last=dates[-1]
        hours=dates+[last+HOUR,last+3*HOUR]
        bars=sample(hours)
        # Prior spreads 2bp; open 3bp, closing 1bp; pool contains only previous days.
        for side,sign in (("bid",-1),("ask",1)):
            bars[side+"_open"][20]=100+sign*.015
            bars[side+"_close"][20]=99+sign*.00495
        self.assertEqual(list(build_orders(bars,cfg("G090",0))),[last+HOUR,last+3*HOUR])
        self.assertFalse(build_orders(bars,cfg("G090",1)))
        bars["first_tick_utc"][0]+=121
        self.assertFalse(build_orders(bars,cfg("G090",0)))

    def test_month_calendar_and_delayed_exit(self):
        origin=ts("2024-03-28")  # Mar 28,29 are the two nominal final weekdays.
        # Theoretical flat Friday 16 GMT has no quote until Monday (BST).
        seq=[origin- DAY +14*HOUR,origin+14*HOUR,origin+16*HOUR,origin+DAY+14*HOUR,origin+4*DAY+8*HOUR]
        rows=build_orders(sample(seq),cfg("G094"))
        self.assertEqual(list(rows),seq[1:])
        self.assertEqual(rows[seq[-1]]["target"],0)
        self.assertLess(rows[seq[-1]]["decision_time"],seq[-1])
        self.assertLess(rows[seq[1]]["valid_until"],seq[1]+HOUR)

    def test_tail_staged_reentry_and_weights(self):
        # Five 3% losses grouped on five consecutive weekdays leave the rolling window together.
        first=ts("2018-01-01")
        days=np.arange(220)
        eligible=[i for i in days if datetime.fromtimestamp(first+i*DAY,timezone.utc).weekday()<5]
        levels=np.ones(220)*100.
        for i in eligible[16:21]:
            levels[i:]*=.97
        h=np.arange(first,first+220*DAY,HOUR)
        b=sample(h,levels[(h-first)//DAY])
        quick=build_orders(b,cfg("G091",0))
        slow=build_orders(b,cfg("G091",1))
        self.assertEqual(quick.keys(),slow.keys())
        self.assertAlmostEqual(next(iter(quick.values()))["target"],1/3)
        self.assertTrue(any(slow[t]["target"]+1e-6<quick[t]["target"] for t in quick))
        for before, after in zip(list(slow)[:-1], list(slow)[1:]):
            prev=slow[before]["target"]
            full=quick[after]["target"]
            expected=full if full<=prev else (prev+full)/2
            self.assertAlmostEqual(slow[after]["target"],expected)

    def test_component_decomposition_and_distinct_rules(self):
        first=ts("2016-01-01")
        hours=np.arange(first,first+220*DAY,HOUR)
        rng=np.random.default_rng(774)
        prices=100*np.exp(np.cumsum(rng.normal(0,.003,len(hours))))
        b=sample(hours,prices)
        x=baseline(b,dict(card="G009",params={"n":20,"exit":10},direction="LF",timeframe="D1"))
        y=baseline(b,dict(card="G018",params={},direction="LF",timeframe="D1"))
        self.assertTrue(any(r["target"] for r in y.values()))
        for c in configs():
            if c["card"] not in ("G092","G093"):
                continue
            orders=build_orders(b,c)
            a,z=0.,0.
            for t,r in orders.items():
                if t in x:
                    a=x[t]["target"]
                if t in y:
                    z=y[t]["target"]
                p=c["params"]
                expected=p["core"]+(1-p["core"])*z if "core" in p else (1-p["reversion_weight"])*a+p["reversion_weight"]*z
                self.assertEqual(r["target"],expected)
        self.assertEqual(len(RULES),6)
        self.assertEqual(len(cards()),6)
        self.assertEqual(len({r["id"] for r in configs()}),12)

    def test_real_prefixes_on_development(self):
        from pathlib import Path
        f=Path.home()/".local/share/quant-monitor/gold/data/XAUUSD.npz"
        if not f.is_file():
            self.skipTest("Archivio locale H1 non disponibile")
        with np.load(f) as raw:
            active=(raw["time"]>=ts("2009-06-01")) & (raw["time"]<ts("2014-01-01"))
            b={k:raw[k][active] for k in raw.files}
        for cutoff in (ts("2012-12-31T15:00"),ts("2013-07-01")):
            prefix={k:v[b["time"]<cutoff] for k,v in b.items()}
            for c in configs():
                full=build_orders(b,c)
                short=build_orders(prefix,c)
                self.assertEqual(short,{t:r for t,r in full.items() if t<cutoff},c["id"])
