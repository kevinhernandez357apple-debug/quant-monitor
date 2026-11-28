import unittest
from datetime import datetime,timezone
from pathlib import Path

try:
    import numpy as np
except ImportError as exc:
    raise unittest.SkipTest("Occorre NumPy") from exc

from lean.gold import wave_controls, wave_alloc, after_wave
from lean.gold.signals import H


class GoldAblations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path=Path.home()/".local/share/quant-monitor/gold/data/XAUUSD.npz"
        if not path.is_file(): raise unittest.SkipTest("Occorre archivio H1 locale")
        begin=int(datetime(2015,1,1,tzinfo=timezone.utc).timestamp())
        end=int(datetime(2019,1,1,tzinfo=timezone.utc).timestamp())
        with np.load(path) as snapshot:
            take=(snapshot["time"]>=begin)&(snapshot["time"]+H<=end)
            cls.bars={k:snapshot[k][take] for k in snapshot.files}
        cls.configs={c["id"]:c for c in wave_controls.controls_configs()}

    def test_constant_exposure_same_size_opportunities(self):
        c=self.configs["G096-CTRL-FULL-LF"]
        control=wave_controls.build_orders(self.bars,c)
        parent=after_wave.build_orders(self.bars,dict(card="G096",params=c["params"]["parent_params"]))
        self.assertTrue(any(v["target"]<1 for v in parent.values()))
        self.assertEqual(control,{t:dict(r,target=1.) for t,r in parent.items()})

    def test_inclusion_after_single_filter_removed(self):
        originals={x["id"]:x for x in wave_alloc.configs()}
        for alias,cfg in self.configs.items():
            if cfg["card"]=="G096": continue
            with self.subTest(control=alias):
                control=wave_controls.build_orders(self.bars,cfg)
                parent=wave_alloc.build_orders(self.bars,originals[cfg["parent_config"]])
                p={t for t,r in parent.items() if r["target"]==1.}
                q={t for t,r in control.items() if r["target"]==1.}
                self.assertTrue(p)
                self.assertTrue(p < q)
                for t in p: self.assertEqual(parent[t],control[t])

    def test_london_session_and_history_freshness(self):
        alias="G094-CTRL-WEEKDAY14-LF"
        ctrl=wave_controls.build_orders(self.bars,self.configs[alias])
        for t,r in ctrl.items():
            if r["target"]:
                dt=datetime.fromtimestamp(t,wave_alloc.LONDON)
                self.assertEqual(dt.hour,14)
                self.assertLess(dt.weekday(),5)
                self.assertLess(r["valid_until"],t+H)
        data={k:v.copy() for k,v in self.bars.items()}
        data["last_tick_utc"]=data["time"]+H-121
        for alias in ("G089-CTRL-FIRST-LF","G090-CTRL-NOSPREAD-LF"):
            self.assertFalse(wave_controls.build_orders(data,self.configs[alias]))

    def test_prefix_for_each_control(self):
        cutoff=int(datetime(2017,1,1,tzinfo=timezone.utc).timestamp())
        old={k:v[self.bars["time"]+H<=cutoff] for k,v in self.bars.items()}
        for cfg in self.configs.values():
            self.assertEqual(cfg["research_role"],"ablation")
            with self.subTest(control=cfg["id"]):
                full=wave_controls.build_orders(self.bars,cfg)
                part=wave_controls.build_orders(old,cfg)
                self.assertEqual({t:v for t,v in full.items() if t<cutoff},part)
