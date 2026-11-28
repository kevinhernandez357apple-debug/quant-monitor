"""Registro prespecificato e controlli sulle decisioni delle otto domande Astra."""
from collections import Counter
from datetime import datetime
from pathlib import Path
import unittest
from zoneinfo import ZoneInfo

try:
    import numpy as np
except ImportError as exc:
    raise unittest.SkipTest("Occorre NumPy") from exc

from lean.gold import astra_wave as wave
from lean.gold import wave_trend

D, H = wave.D, wave.H


def hour_grid(hours, prices):
    hours=np.asarray(hours)
    prices=np.asarray(prices,dtype=float)
    bars={"time":hours,"first_tick_utc":hours+.5,"last_tick_utc":hours+H-1}
    for side,spread in (("bid",-.005),("ask",.005)):
        for field in ("open","close","high","low"):
            bars[side+"_"+field]=prices+spread
    return bars


def cfgs(group, rows=None):
    return [x for x in (wave.configs() if rows is None else rows) if x["research_group"]==group]


class AstraResearchWave(unittest.TestCase):
    def test_preregistered_scope_and_paired_controls(self):
        primary=wave.configs()
        controls=wave.paired_controls()
        reserve=wave.reserve_configs()
        self.assertEqual(len({x["id"] for x in primary+controls+reserve}),58)
        self.assertEqual(Counter(x["research_batch"] for x in primary),dict.fromkeys(range(1,6),8))
        self.assertEqual(Counter(x["research_group"] for x in primary),dict(A=8,B=8,C=4,D=4,E=4,F=4,G=4,H=4))
        for batch in range(1,6):
            groups=Counter(x["research_group"] for x in primary if x["research_batch"]==batch)
            self.assertLessEqual(max(groups.values()),2)
        for x in primary:
            for field in ("entry","exit","calendar","sizing","data","controls","criterion","paired_control","hypothesis","difference"):
                self.assertTrue(x[field])
        for reference in controls:
            p=next(c for c in primary if c["id"]==reference["paired_control"])
            self.assertEqual(reference["calendar"],p["calendar"])
            self.assertEqual(reference["id"],p["paired_control"])
            self.assertEqual(reference["params"]|{"statistic":None},p["params"]|{"statistic":None})
        original=dict(cfgs("A")[0]["params"],observations=32)
        for c in cfgs("A"):
            self.assertEqual(sum(v!=original[k] for k,v in c["params"].items()),1)

    def test_g088_labels_phase_and_exact_original_orders(self):
        rng=np.random.default_rng(977)
        days=np.arange(19000,19500)
        days=days[(days+3)%7<5]
        closes=np.exp(np.cumsum(rng.normal(0,.01,len(days))))*1600
        hours=(days*D)[:,None]+np.arange(24)*H
        bars=hour_grid(hours.ravel(),np.repeat(closes,24))
        base=dict(cfgs("A")[0]["params"],observations=32)
        self.assertEqual(wave.build_orders(bars,dict(card="G099",params=base)),
                         wave_trend.build_orders(bars,dict(card="G088",params=base)))
        for c in cfgs("A"):
            p=c["params"]
            weights=wave._targets("G099",closes,p)
            n=p["observations"]
            idx=np.arange(25+5*n+p["phase"],len(closes),5)
            np.testing.assert_array_equal(np.where(np.isfinite(weights))[0],idx)
            expected=np.log(closes[idx-5]/closes[idx-5-5*n])>p["threshold"]*n
            np.testing.assert_array_equal(weights[idx],expected)

    def test_volatility_overlay_and_all_original_dates(self):
        days=np.arange(19000,19500)
        days=days[(days+3)%7<5]
        returns=np.r_[np.zeros(150),np.resize([.045,-.03],len(days)-150)]
        price=1800*np.exp(returns.cumsum())
        bars=hour_grid((days[:,None]*D+np.arange(24)*H).ravel(),np.repeat(price,24))
        for c in cfgs("B"):
            p=c["params"]
            parent=p["parent"]
            parent_p=wave.next_batch.REGISTRY[parent][5] if parent=="G077" else {}
            prior=wave._parent_orders(bars,parent,parent_p)
            weighted=wave.build_orders(bars,c)
            self.assertEqual(prior.keys(),weighted.keys())
            for t,v in weighted.items():
                j=np.searchsorted(days+1,v["decision_time"]//D,side="right")-1
                r=np.diff(np.log(price[j-p["vol_window"]:j+1]))
                factor=min(1,p["vol_target"]/(r.std()*np.sqrt(252))) if r.std()>0 else 1.
                self.assertAlmostEqual(v["target"],prior[t]["target"]*factor)
                self.assertEqual(dict(v,target=prior[t]["target"]),prior[t])
        for c in cfgs("H"):
            self.assertEqual(wave.build_orders(bars,c),wave._parent_orders(bars,"G070",dict(core=c["params"]["core"])))
            self.assertEqual(c["rebalance_band"],c["params"]["band"])

    def test_median_vs_mean_and_holiday_calendar(self):
        close=np.exp(np.r_[0,np.tile([.01,.01,-.04],21)].cumsum())
        p=dict(window=63,statistic="median")
        self.assertEqual(wave._targets("G101",close,p)[-1],1)
        self.assertEqual(wave._targets("G101",close,dict(p,statistic="mean"))[-1],0)
        monday=int(datetime.fromisoformat("2024-04-01T00:00:00+00:00").timestamp())
        md=monday//D
        # Il lunedì festivo manca; la prima apertura del martedì usa il venerdì.
        days=np.array([md-4,md-3,md+1,md+2])
        hours=np.array([monday+D,monday+D+H,monday+2*D,monday+3*D])
        targets=np.array([0.,1.,0.,0.])
        for frequency in ("weekly","monthly"):
            o=wave._period_orders(hours,days,targets,frequency)
            self.assertEqual(list(o),[monday+D])
            self.assertEqual(o[monday+D]["decision_time"],monday)
            self.assertEqual(o[monday+D]["target"],1.)

    def test_quantile_mad_recovery_timeout_and_duration(self):
        q=wave._targets("G102",np.array([90.,100.,110.,120.,110.,90.]),dict(window=3,quantile=.9))
        np.testing.assert_array_equal(q[3:],[1,1,0])
        p=dict(window=3,z=2,holding=5,statistic="mad")
        close=np.array([99.,100.,101.,40.,41.,40.5])
        np.testing.assert_array_equal(wave._targets("G103",close,p)[3:],[1,1,1])
        self.assertEqual(wave._targets("G103",np.r_[close,100.],p)[-1],0)
        self.assertEqual(wave._targets("G103",np.array([100.,100.,100.,10.]),p)[-1],0)
        slow=np.array([99.,100.,101.,40.,39.,38.,37.,36.,35.])
        self.assertEqual(wave._targets("G103",slow,p)[-1],0)
        d=wave._targets("G105",np.array([100.,110.,108.,107.,106.,104.,108.,109.,110.]),
                        dict(window=3,duration=2))
        # Il massimo a 110 resta congelato anche quando esce dalla finestra mobile.
        np.testing.assert_array_equal(d,[1,1,1,1,.5,.5,.5,.5,1])

    def test_london_dst_strict_quotes_and_observed_holding(self):
        for day in ("2024-01-10","2024-07-10"):
            london=ZoneInfo("Europe/London")
            start=int(datetime.fromisoformat(day+"T08:00").replace(tzinfo=london).timestamp())
            # L’H1 delle 15 manca e non si conta per l’uscita.
            offsets=np.array([0,1,2,3,4,5,6,8,9,10,11])
            hours=start+offsets*H
            b=hour_grid(hours,np.array([102.,101.,101.,100.,99.,99.,100.,101.,101.,101.,102.]))
            for side,spread in (("bid",-.005),("ask",.005)):
                for name,x in (("close",100.),("high",100.3),("low",96.)):
                    b[side+"_"+name][5]=x+spread
            p=dict(wick=3,holding=2)
            o=wave._rejection(b,p)
            self.assertEqual({k:v["target"] for k,v in o.items()},{start+6*H:1.,start+9*H:0.})
            self.assertEqual(o[start+9*H]["decision_time"],start+9*H)
            b["first_tick_utc"][6]=hours[6]  # simultaneo alla decisione delle 14
            later=wave._rejection(b,p)
            self.assertEqual(list(later),[start+8*H,start+10*H])
            b["last_tick_utc"][2]=hours[2]+H-121
            self.assertEqual(wave._rejection(b,p),{})

    def test_prefixes_on_local_grid(self):
        path=Path.home()/".local/share/quant-monitor/gold/data/XAUUSD.npz"
        if not path.exists():
            self.skipTest("Griglia GOLD locale assente")
        with np.load(path,allow_pickle=False) as archive:
            mask=(archive["time"]>=1243814400)&(archive["time"]<1293840000)
            bars={k:archive[k][mask] for k in archive.files}
        cutoff=1288177200  # prefisso intraday
        part={k:v[bars["time"]+H<=cutoff] for k,v in bars.items()}
        for config in wave.configs()+wave.paired_controls():
            with self.subTest(alias=config["id"]):
                full=wave.build_orders(bars,config)
                self.assertEqual({t:o for t,o in full.items() if t<cutoff},wave.build_orders(part,config))


if __name__=="__main__":
    unittest.main()
