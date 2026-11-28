"""Calendario, lacune e controlli causali G095–G098."""
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    import numpy as np
except ImportError as exc:
    raise unittest.SkipTest("Occorre NumPy") from exc

from lean.gold.after_wave import H, _daily, _london, _weekend, build_orders, configs

D=24*H
UTC=timezone.utc
NY=ZoneInfo("America/New_York")
LDN=ZoneInfo("Europe/London")


def grid(hours,op,close):
    hours=np.asarray(hours,dtype=int)
    op=np.broadcast_to(op,len(hours)).astype(float)
    close=np.broadcast_to(close,len(hours)).astype(float)
    bars={"time":hours,"first_tick_utc":hours+.5,"last_tick_utc":hours+H-1}
    for side,offset in (("bid",-.001),("ask",.001)):
        for col,values in (("open",op),("close",close),("high",np.maximum(op,close)),("low",np.minimum(op,close))):
            bars[side+"_"+col]=values+offset
    return bars


def rule(name):
    return next(c for c in configs() if c["card"]==name)


class AfterGoldWave(unittest.TestCase):
    def test_overnight_direction_and_time_expiry(self):
        start=datetime(2020,5,4,tzinfo=UTC)
        hours=np.arange(int(start.timestamp()),int((start+timedelta(days=13)).timestamp()),H)
        day=np.array([datetime.fromtimestamp(t,LDN).date().toordinal() for t in hours])
        price=100.+day-day[0]
        bars=grid(hours,price,price)
        orders=_london(bars,{"pairs":2,"max_days":45})
        long=[t for t,o in orders.items() if o["target"]]
        self.assertTrue(long)
        for t in long:
            local=datetime.fromtimestamp(t,LDN)
            self.assertEqual(local.hour,16); self.assertLess(local.weekday(),4)
            self.assertLess(orders[t]["valid_until"],t+H)
            self.assertEqual(orders[int((local+timedelta(days=1)).replace(hour=8).timestamp())]["target"],0)

    def test_weekend_gap_weekend_only_and_no_future_sunday(self):
        start=datetime(2020,5,4,0,tzinfo=NY)
        hours=np.arange(int(start.timestamp()),int((start+timedelta(days=26)).timestamp()),H)
        dt=[datetime.fromtimestamp(t,NY) for t in hours]
        op=np.full(len(dt),100.);close=np.full(len(dt),100.1)
        sun=np.array([d.weekday()==6 and d.hour==18 for d in dt])
        op[sun]=110.
        bars=grid(hours,op,close)
        p={"weeks":2,"max_days":140,"min_hours":15}
        rows=_weekend(bars,p)
        fridays=[int(t) for t,d in zip(hours,dt) if d.weekday()==4 and d.hour==15]
        self.assertEqual(rows[fridays[1]]["target"],1)
        self.assertGreater(rows[fridays[2]]["target"],0)
        self.assertLess(rows[fridays[2]]["target"],.03)
        sunday=int((datetime.fromtimestamp(fridays[2],NY)+timedelta(days=2)).replace(hour=18).timestamp())
        self.assertEqual(rows[sunday]["target"],1)
        # Eliminando una delle vere aperture della domenica il campione perde una coppia.
        missing=hours!=int(hours[sun][0])
        skipped=_weekend({k:v[missing] for k,v in bars.items()},p)
        self.assertEqual(skipped[fridays[2]]["target"],1)

    def test_intraday_close_votes_and_moderate_bodies(self):
        d=datetime(2024,1,1,tzinfo=UTC)
        days=[]
        while len(days)<27:
            if d.weekday()<5: days.append(int(d.timestamp()))
            d+=timedelta(days=1)
        hours=np.concatenate([x+np.arange(24)*H for x in days])
        day20=days[20]
        op=np.full(len(hours),100.); close=op.copy()
        close[(hours>=day20+21*H)&(hours<day20+D)]=105.
        b=grid(hours,op,close)
        p=rule("G097")["params"]
        self.assertEqual(_daily(b,"G097",p)[days[21]]["target"],0)
        close[hours==day20+20*H]=104.
        self.assertEqual(_daily(grid(hours,op,close),"G097",p)[days[21]]["target"],1)
        # Volatilità di fondo ampia rispetto ai tre corpi consecutivi successivi.
        for n in range(20):
            close[hours==days[n]+10*H]=103.
        for d in days[20:23]:
            close[(hours>=d)&(hours<d+D)]=99.
        close[hours==days[23]+23*H]=100.2
        result=_daily(grid(hours,op,close),"G098",rule("G098")["params"])
        self.assertEqual(result[days[23]]["target"],1)
        self.assertEqual(result[days[24]]["target"],0)

    def test_real_causality(self):
        path=Path.home()/".local/share/quant-monitor/gold/data/XAUUSD.npz"
        if not path.is_file(): self.skipTest("Occorre archivio H1 locale")
        start=int(datetime(2009,6,1,tzinfo=UTC).timestamp())
        cut=int(datetime(2012,7,1,tzinfo=UTC).timestamp())
        end=int(datetime(2013,12,31,tzinfo=UTC).timestamp())
        with np.load(path) as f:
            keep=(f["time"]>=start)&(f["time"]+H<=end)
            data={k:f[k][keep] for k in f.files}
        before={k:v[data["time"]+H<=cut] for k,v in data.items()}
        for cfg in configs():
            with self.subTest(cfg=cfg["id"]):
                full=build_orders(data,cfg); prefix=build_orders(before,cfg)
                self.assertEqual(prefix,{t:r for t,r in full.items() if t<cut})
                self.assertTrue(any(r["target"]>0 for r in prefix.values()))
                self.assertTrue(all(r["decision_time"]<=t and 0<=r["target"]<=1 for t,r in full.items()))
