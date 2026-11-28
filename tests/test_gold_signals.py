import unittest
from datetime import datetime, timezone

from lean.gold.catalog import BLOCKED, cards, configurations, silver_files

try:
    import numpy as np
except ImportError:
    np = None
else:
    from lean.gold.signals import build_orders, half_hour_ranges, london_half_hour, lagged_ratio_orders


def make_bars(ts, levels=None):
    ts = np.asarray(ts)
    m = np.full(len(ts),100.) if levels is None else np.asarray(levels,dtype=float)
    bars = {"time":ts,"first_tick_utc":ts+.1,"last_tick_utc":ts+3599.5}
    for side,cost in (("bid",-.01),("ask",.01)):
        for col,offset in (("open",0),("high",.05),("low",-.05),("close",0)):
            bars[side+"_"+col]=m+offset+cost
    return bars


class GoldRegistry(unittest.TestCase):
    def test_backlog_and_unique_configs(self):
        table=cards(); cfg=configurations()
        self.assertEqual([r["id"] for r in table[:72]], [f"G{i:03}" for i in range(1,73)])
        self.assertEqual(len(set(c["id"] for c in cfg)),len(cfg))
        self.assertEqual({c["card"] for c in cfg[:8]}, {f"G{i:03}" for i in (2,9,17,25,38,65,68,70)})
        blocked={f"G{i:03}" for i in BLOCKED}
        if all(p.is_file() for p in silver_files()): blocked.discard("G052")
        self.assertEqual({r["id"] for r in table if r["status"]=="blocked_data"},blocked)


@unittest.skipIf(np is None,"Richiede Python di ricerca con NumPy")
class GoldSignals(unittest.TestCase):
    def test_opening_range_only_after_confirmed_bar(self):
        # 08 Londra corrisponde alle 07 UTC a giugno.
        ts0=int(datetime(2020,6,1,tzinfo=timezone.utc).timestamp())
        ts=ts0+np.arange(24)*3600
        m=np.full(24,100.);m[8:]=103.
        b=make_bars(ts,m)
        cfg=next(c for c in configurations() if c["id"]=="G025-01-LF")
        orders=build_orders(b,cfg)
        self.assertEqual(set(orders),{ts[9],ts[15]})
        self.assertEqual(orders[ts[9]]["target"],1.)
        self.assertEqual(orders[ts[9]]["decision_time"],ts[9])
        # Una diversa candela di esecuzione non altera il segnale che la precede.
        b["ask_close"][9]+=50
        self.assertEqual(build_orders(b,cfg)[ts[9]],orders[ts[9]])

    def test_gapped_opening_range_never_invented(self):
        ts0=int(datetime(2020,6,1,tzinfo=timezone.utc).timestamp())
        ts=ts0+np.r_[np.arange(7),np.arange(8,24)]*3600
        b=make_bars(ts,np.arange(len(ts))+100)
        cfg=next(c for c in configurations() if c["id"]=="G025-01-LF")
        self.assertEqual(build_orders(b,cfg),{})

    def test_half_hour_range_and_later_observable_break(self):
        start=int(datetime(2020,6,1,tzinfo=timezone.utc).timestamp())
        hours=start+np.arange(24)*3600
        qs=start+np.arange(96)*900
        levels=np.full(96,100.)
        levels[7*4+2:]=110.
        quarters=make_bars(qs,levels)
        ranges=half_hour_ranges(quarters)
        self.assertAlmostEqual(ranges[int(hours[7])],100.05)
        m=np.full(24,100.);m[7:]=110.
        result=london_half_hour(hours,m,hours+3599,ranges)
        self.assertEqual(list(result),[hours[8],hours[15]])
        self.assertEqual(result[hours[8]]["decision_time"],hours[8])
        # Rimuovere la seconda M15 impedisce la costruzione del range.
        mask=qs!=qs[7*4+1]
        self.assertEqual(half_hour_ranges({k:v[mask] for k,v in quarters.items()}),{})
        # Un’ora con nessun prezzo successivo alle 08:30 non può confermare la rottura.
        last=hours+3599
        last[7]=hours[7]+1600
        self.assertNotIn(hours[8],london_half_hour(hours,m,last,ranges))

    def test_silver_ratio_delays_uses_two_sided_quotes_and_expires(self):
        origin=int(datetime(2018,1,1,tzinfo=timezone.utc).timestamp())
        days=[origin+i*86400 for i in range(130) if datetime.fromtimestamp(origin+i*86400,timezone.utc).weekday()<5]
        ends=np.array(days)+15*3600
        hr=np.array([t for day in days for t in (day,day+15*3600)])
        # Rientro da sotto il primo quartile con z ancora negativo.
        levels=np.r_[np.linspace(98.,102.,60),np.full(5,101.7),90.,99.8,np.full(len(days)-67,99.8)]
        price=np.repeat(levels,2)
        data={int(t):1. for t in ends[:67]}
        orders=lagged_ratio_orders(hr,price,hr+3599.,data)
        active=[t for t,r in orders.items() if r["target"]==1]
        self.assertTrue(active)
        self.assertGreaterEqual(min(active)-int(ends[66]+3600),56*3600)
        self.assertLessEqual(max(active)-int(ends[66]+3600),120*3600)
        without=data.copy();del without[int(ends[66])]
        self.assertFalse(any(v["target"] for v in lagged_ratio_orders(hr,price,hr+3599.,without).values()))
        early_ticks=hr+3599.;early_ticks[np.where(hr==ends[66])[0]]=ends[66]+1800
        self.assertFalse(any(v["target"] for v in lagged_ratio_orders(hr,price,early_ticks,data).values()))

    def test_daily_h4_and_ml_prefix(self):
        ts0=int(datetime(2016,1,1,tzinfo=timezone.utc).timestamp())
        ts=ts0+np.arange(440*24)*3600
        ts=ts[((ts//86400+3)%7)<5]
        m=100*np.exp(np.cumsum(np.random.default_rng(31717).normal(0,.001,len(ts))))
        b=make_bars(ts,m)
        # Taglio durante una seduta, mentre il prezzo finale giornaliero è ancora ignoto.
        trim=len(ts)-16*24-7
        shorter={k:v[:trim] for k,v in b.items()}
        for name in ("G002-01-LF","G009-H4-LF","G017-01-LF","G038-H4-LF","G058-01-LF","G072-01-LF"):
            cfg=next(c for c in configurations() if c["id"]==name)
            a=build_orders(b,cfg)
            self.assertEqual({t:o for t,o in a.items() if t<=ts[trim-1]},build_orders(shorter,cfg),name)
            self.assertTrue(all(o["decision_time"]<=t and abs(o["target"])<=1 for t,o in a.items()))
            self.assertTrue(a)
