import lzma
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np

from lean.gold.clock_anchor_331 import HOUR, QUARTER, compare, verify_ticks


class ClockAnchorTests(unittest.TestCase):
    def test_uses_one_clock_sample_with_missing_middle_hour_and_known_offset(self):
        n = 18
        opens = np.arange(100., 100.+n)
        jumps = np.random.default_rng(384).normal(0., 0.1, n)
        ref = {i*HOUR: [p, p+d] for i,(p,d) in enumerate(zip(opens,jumps))}
        first = dict(ref)
        late = {t+HOUR:v for t,v in ref.items()}
        del ref[7*HOUR]
        del first[11*HOUR]
        d = compare(0,n*HOUR,{'first':first,'late':late},ref,[-1,0,1])
        self.assertEqual(d['common_hours'], n-2-3-1)
        for name,h in [('first',0), ('late',-1)]:
            best = max(d['feeds'][name], key=lambda r:r['corr_log_close_open'])
            self.assertEqual(best['h'],h)
            self.assertAlmostEqual(best['corr_log_close_open'],1)
            self.assertEqual(best['median_abs_open_usd'],0)

    def test_reads_bid_ask_and_hourly_millisecond_offset(self):
        quarter_bars = {}
        records = []
        for i in range(4):
            q = QUARTER*i
            opening, closing = 100000+i*10,100001+i*10
            for ms, p in [(1000*q,opening),(1000*q+100,closing)]:
                records.append(struct.pack('>IIIff',ms,p+3,p,10.,10.))
            quarter_bars[q] = [q,opening/1000,0,0,closing/1000,(opening+3)/1000,0,0,(closing+3)/1000]
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp)/'hour.bi5'
            f.write_bytes(lzma.compress(b''.join(records)))
            r = verify_ticks(f,0,quarter_bars)
        self.assertEqual(r['midpoints_compared'],8)
        self.assertEqual(r['side_prices_equal_at_0_001_usd'],16)
        self.assertEqual(r['max_abs_side_usd'],0)
