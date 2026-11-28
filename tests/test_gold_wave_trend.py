"""Regole, finestre e causalità delle dodici configurazioni G083–G088."""
import unittest
from datetime import datetime, timezone
from pathlib import Path

try:
    import numpy as np
except ImportError as exc:
    raise unittest.SkipTest("Occorre NumPy") from exc

from lean.gold.wave_trend import _fit_five_day, _targets, build_orders, configs


def param(card, alternative=0):
    return [c["params"] for c in configs() if c["card"] == card][alternative]


class GoldTrendWave(unittest.TestCase):
    def test_registry_pairs_and_economic_controls(self):
        variants = configs()
        self.assertEqual(len({c["id"] for c in variants}),12)
        self.assertEqual(len({c["card"] for c in variants}),6)
        ids = {c["id"] for c in variants}
        for c in variants:
            self.assertIn(c["paired_with"],ids)
            for key in ("hypothesis","difference","entry","exit","sizing","costs","data","criterion","controls"):
                self.assertTrue(c[key])

    def test_graduated_targets_and_hysteresis(self):
        log_returns = np.resize([.009,-.008],120)
        close = 100*np.exp(np.r_[0,log_returns.cumsum()])
        early,late=(_targets("G083",close,close,close,param("G083",i)) for i in (0,1))
        self.assertTrue(0<early[-1]<1)
        self.assertAlmostEqual(early[-1]/2,late[-1])
        np.testing.assert_array_equal(early[:60],np.full(60,np.nan))

        close=np.r_[np.full(100, 100.),105.,99.8,98.]
        high=np.maximum(close,100)+.5
        low=np.minimum(close,100)-.5
        first,second=(_targets("G084",high,low,close,param("G084",i)) for i in (0,1))
        np.testing.assert_array_equal(first[-3:],[1,0,0])
        np.testing.assert_array_equal(second[-3:],[1,1,0])

    def test_compression_frozen_before_breakout(self):
        close=np.r_[np.full(20,100.),111.,112.,88.]
        hi=np.r_[np.full(15,110.),np.full(5,102.),125.,113.,110.]
        lo=np.r_[np.full(15,90.),np.full(5,98.),80.,109.,85.]
        # L'enorme range nella seduta di rottura non entra nel filtro appena applicato.
        result=_targets("G085",hi,lo,close,param("G085"))
        np.testing.assert_array_equal(result[-3:],[1,1,1])
        lo[20]=100
        np.testing.assert_array_equal(_targets("G085",hi,lo,close,param("G085"))[-3:],[1,1,0])

    def test_model_training_disjoint_with_five_day_embargo(self):
        p=param("G088",1)
        rng=np.random.default_rng(9183)
        price=np.exp(np.cumsum(rng.normal(0,.01,350)))
        x=rng.normal(0,1,size=(350,3))
        i=229
        estimate=_fit_five_day(price,x,i,p)
        altered=price.copy()
        altered[i-4:]*=3
        # I prezzi dell'embargo e quelli successivi non entrano in alcuna etichetta.
        self.assertEqual(estimate,_fit_five_day(altered,x,i,p))
        origins=i-10-5*np.arange(31,-1,-1)
        labels=np.log(price[origins+5]/price[origins])
        self.assertAlmostEqual(labels.mean(),_fit_five_day(price,x,i,param("G088",0)))
        design=x[origins]
        center=design.mean(axis=0); sigma=design.std(axis=0)
        design=(design-center)/sigma
        coeff=np.linalg.solve(design.T@design+8*np.eye(3),design.T@(labels-labels.mean()))
        self.assertAlmostEqual(estimate,labels.mean()+(x[i]-center)/sigma@coeff)

    def test_real_prefix_all_signals(self):
        path=Path.home()/".local/share/quant-monitor/gold/data/XAUUSD.npz"
        if not path.is_file():
            self.skipTest("Snapshot locale GOLD non disponibile")
        cut=int(datetime(2012,1,1,tzinfo=timezone.utc).timestamp())
        end=int(datetime(2013,1,1,tzinfo=timezone.utc).timestamp())
        begin=int(datetime(2009,6,1,tzinfo=timezone.utc).timestamp())
        with np.load(path) as archive:
            selected=(archive["time"]>=begin)&(archive["time"]+3600<=end)
            bars={k:archive[k][selected] for k in archive.files}
        prior={k:v[bars["time"]+3600<=cut] for k,v in bars.items()}
        for config in configs():
            with self.subTest(config=config["id"]):
                full=build_orders(bars,config)
                short=build_orders(prior,config)
                self.assertTrue(short)
                self.assertEqual(short,{t:s for t,s in full.items() if t<cut})
                self.assertTrue(all(0<=s["target"]<=1 and s["decision_time"]<=t for t,s in full.items()))


if __name__ == "__main__":
    unittest.main()
