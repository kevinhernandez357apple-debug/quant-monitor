"""Confronti direzionali e trailing su quotazioni osservabili."""
import unittest
from datetime import datetime, timezone
from pathlib import Path

try:
    import numpy as np
except ImportError:
    np = None
else:
    from lean.gold import engine
    from lean.gold.catalog import configurations
    from lean.gold.signals import build_orders
    from lean.gold.variants import add_close_trail, short_leg


@unittest.skipIf(np is None, "Richiede NumPy")
class GoldVariantTests(unittest.TestCase):

    def test_registry_preserves_parents(self):
        cfg = {c["id"]: c for c in configurations()}
        for alias, parent, direction in (
            ("G002-20x100-SO", "G002-04-LS", "SO"),
            ("G025-60M-SO", "G025-03-LS", "SO"),
            ("G017-20Z2-TR-LF", "G017-01-LF", "LF"),
        ):
            self.assertEqual(cfg[alias]["direction"], direction)
            self.assertEqual(cfg[alias]["parent_config"], parent)
            self.assertEqual(cfg[alias]["params"], cfg[parent]["params"])
            self.assertNotIn("variant", cfg[parent])

    def test_short_projection_and_session_expiry(self):
        # 15 Londra / 14 UTC. Un buco fino alle 16 locali fa scadere l'ingresso.
        t = int(datetime(2024,6,3,14,tzinfo=timezone.utc).timestamp())
        base = {t: dict(target=-1., style="target", decision_time=t)}
        cfg = short_leg(base,london_session=True)
        self.assertGreater(cfg[t]["valid_until"], t + 3599)
        self.assertLess(cfg[t]["valid_until"], t + 3600)
        self.assertNotIn("valid_until", base[t])
        pair = {t:dict(target=1.), t+3600:dict(target=-1.), t+7200:dict(target=0.)}
        self.assertEqual([o["target"] for o in short_leg(pair).values()], [0., -1., 0.])
        self.assertEqual(pair[t]["target"], 1.)

    def test_trailing_uses_bid_close_and_fills_after_gap(self):
        day = "2024-01-02"
        t = int(datetime(2024,1,2,8,tzinfo=timezone.utc).timestamp())
        hours = t + np.array([0,1,2,3,6,7])*3600
        # Si vede 110 come prima chiusura utile per fissare un massimo; la wick a 150
        # non alza il trailing. La chiusura a 104 rompe 110 - 5; il successivo
        # tick è simultaneo alla conferma e il seguente bid H1 eseguibile vale 97.
        first = hours.astype(float) + .125
        first[3] = hours[3]
        op = np.array([100., 102., 111., 102., 97., 102.])
        cl = np.array([100., 110., 104., 102., 101., 102.])
        bars = dict(time=hours,first_tick_utc=first,last_tick_utc=hours+3599.9,
                    bid_open=op,ask_open=op+.2,bid_close=cl,ask_close=cl+.2,
                    bid_high=np.array([150.,111.,111.,105.,102.,103.]))
        orig = {t:dict(target=1.,style="target",decision_time=t,stop_distance=5.)}
        orders = add_close_trail(bars,orig)
        self.assertEqual(orders[t],orig[t])
        self.assertEqual(list(orders), [t,hours[4]])
        self.assertEqual(orders[hours[4]]["decision_time"], hours[3])
        self.assertEqual(orders[hours[4]]["target"], 0.)
        before = {k:v[:4] for k,v in bars.items()}
        self.assertEqual(add_close_trail(before,orig),orig)
        args = dict(start_day=day,end_day=day,full_years=[],monthly=0,scenario="neutral")
        fixed = engine.evaluate(bars,orig,**args)["strategy"]["trades"]
        trail = engine.evaluate(bars,orders,**args)["strategy"]["trades"]
        self.assertEqual(fixed,trail[:1])
        self.assertGreater(fixed[0]["qty"],0)
        # Risk comprises initial stop distance plus two half-spreads, fees and slippage.
        self.assertLessEqual(fixed[0]["qty"]*(5+2*(.1+.05+.05)),.005*engine.INITIAL)
        self.assertEqual(trail[1]["fill"], 97.)
        self.assertEqual(trail[1]["position"], 0)
        self.assertGreater(trail[1]["fill_time"],trail[1]["decision_time"])

    def test_close_trail_keeps_normal_exits_and_new_entries(self):
        hours = np.arange(7)*3600
        bars = dict(time=hours,first_tick_utc=hours+.1,
                    bid_close=np.array([100.,105.,99.,110.,109.,110.,110.]))
        orig = {
            0:dict(target=1.,style="target",decision_time=0,stop_distance=2.),
            10800:dict(target=0.,style="target",decision_time=10800),
            14400:dict(target=1.,style="target",decision_time=14400,stop_distance=2.),
        }
        self.assertEqual(add_close_trail(bars,orig),orig)

    def test_prefix_of_frozen_real_gold_history(self):
        source = Path("~/.local/share/quant-monitor/gold/data/XAUUSD.npz").expanduser()
        if not source.is_file():
            self.skipTest("Snapshot HistData GOLD-01 assente")
        start = datetime(2009,6,1,tzinfo=timezone.utc).timestamp()
        split = datetime(2013,1,1,tzinfo=timezone.utc).timestamp()
        end = datetime(2014,1,1,tzinfo=timezone.utc).timestamp()
        with np.load(source) as raw:
            a,b,c = np.searchsorted(raw["time"],[start,split,end])
            full = {k:raw[k][a:c] for k in raw.files}
        early = {k:v[:b-a] for k,v in full.items()}
        aliases = {"G002-20x100-SO", "G025-60M-SO", "G017-20Z2-TR-LF"}
        configs = {c["id"]:c for c in configurations()}
        for alias in sorted(aliases):
            with self.subTest(alias=alias):
                cfg = configs[alias]
                full_orders = build_orders(full,cfg)
                prefix = {t:o for t,o in full_orders.items() if t < split}
                self.assertEqual(build_orders(early,cfg),prefix)
                if cfg["direction"] == "SO":
                    self.assertEqual({o["target"] for o in prefix.values()},{0.,-1.})
                else:
                    fixed = build_orders(early,configs[cfg["parent_config"]])
                    self.assertTrue(set(prefix)-set(fixed))
                    self.assertTrue(all(prefix[t]==v for t,v in fixed.items()))


if __name__ == "__main__":
    unittest.main()
