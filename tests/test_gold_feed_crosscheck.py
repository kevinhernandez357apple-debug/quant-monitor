"""Verifiche del parser Exness, delle finestre e della contabilità delle richieste."""
from pathlib import Path
from types import SimpleNamespace
import shutil
import subprocess
import tempfile
import unittest

import numpy as np

from lean.gold import engine
from lean.gold import feed_crosscheck as feed


class FeedDiagnostics(unittest.TestCase):
    def test_rejections_classified_by_the_same_assignment_as_frozen_engine(self):
        h=feed.H
        plan=SimpleNamespace(start=0,end=0,hours=np.array([10,11,14,17])*h,
                             first_ticks=np.array([10*h,11*h+.2,14*h+.1,17*h+.4]))
        orders={10*h:dict(decision_time=10*h,target=1.,valid_until=11*h-.001),
                12*h:dict(decision_time=12*h,target=1.),13*h:dict(decision_time=13*h,target=.5),
                17*h:dict(decision_time=14*h,target=0.),20*h:dict(decision_time=20*h,target=1.)}
        t,assigned=feed.order_trace(plan,orders,engine)
        self.assertEqual([t['total'][k] for k in ('submitted','assigned','expired','overwritten','no_opportunity','expired_after_exact_clock_tick')],[5,2,1,1,1,1])
        self.assertEqual(assigned[2][0],13*h)
        exit_legs=feed.actual_exit_lag(plan,assigned,[dict(fill_time=17*h+.4,position=0,reason='target')])
        self.assertAlmostEqual(exit_legs['1970']['max'],.4)
        self.assertEqual(feed.actual_exit_lag(plan,assigned,[]),{})

    def test_mask_excludes_only_missing_2023_hours_and_preserves_prices(self):
        t=np.array([feed.epoch(d) for d in ['2022-12-30','2023-01-03','2023-01-04','2024-01-02']])
        ex=dict(time=t,value=np.array([1,2,3,4]))
        masked=feed.remove_missing_2023(ex,{'time':t[1:2]})
        self.assertEqual(masked['value'].tolist(),[1,2,4])

    def test_morning_quality_vs_threshold_and_weekends(self):
        m=feed.epoch('2023-01-02')
        t=np.concatenate([m+day*feed.D+np.arange(8,14)*feed.H for day in range(5)])
        b={'time':t,'first_tick_utc':t+.1,'last_tick_utc':t+feed.H-.1}
        op=np.full(len(t),100.)
        close=np.where(np.arange(len(t))<6,101.,100.)
        for side,delta in [('bid',-.1),('ask',.1)]:
            b[side+'_open']=op+delta;b[side+'_close']=close+delta
        b['first_tick_utc'][6]+=121
        b={k:np.delete(v,12) for k,v in b.items()}
        q=feed.quality_clock(b,'2023-01-02','2023-01-08',.2)['2023']
        self.assertEqual(dict(q),dict(weekday=5,signal_days=1,edge_stale=1,morning_missing=1,below_or_equal_threshold=2))

    @unittest.skipUnless(shutil.which('g++'),'g++ richiesto per il riduttore C++')
    def test_reducer_preserves_ties_and_side_extrema_and_rejects_disorder(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'reduce'
            subprocess.run(['g++','-std=c++17','-O2',str(Path(feed.__file__).with_name('exness_hourly.cpp')),'-o',str(dest)],check=True)
            header='"Exness","Symbol","Timestamp","Bid","Ask"\n'
            def row(stamp,b,a):
                return f'"exness","XAUUSD","2023-01-03 10:{stamp}Z",{b},{a}\n'
            first=row('00:00.123',100,101)
            tied=row('00:00.123',99,102)
            last=row('59:59.678',101,101.5)
            args=[str(dest),'2023-01',str(feed.epoch('2023-01-01')),'31']
            buf=subprocess.check_output(args,input=(header+first+tied+last).encode())
            h,op,end,n,*px=map(float,buf.split(b','))
            self.assertEqual(n,3);self.assertAlmostEqual(op/1000-h,.123,places=5)
            self.assertAlmostEqual(end/1000-h,3599.678,places=5)
            self.assertEqual(px,[100,101,99,101,101,102,101,101.5])
            self.assertEqual(subprocess.run(args,input=(header+last+first).encode(),capture_output=True).returncode,6)
            self.assertEqual(subprocess.run(args,input=(header+row('05:00.001',102,100)).encode(),capture_output=True).returncode,8)
