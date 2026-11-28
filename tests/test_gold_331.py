from dataclasses import replace
from contextlib import closing
from datetime import timedelta
import gzip
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from lean.gold import inference, wave_after_331
from tests.test_gold_inference import book


class Research331(unittest.TestCase):
    def test_design_and_raw_content_identify_cache(self):
        policy=inference.design_default()
        variants=[policy,replace(policy,block=10),replace(policy,block=60),replace(policy,seed=99),
                  replace(policy,replicates=100),replace(policy,start=policy.start+timedelta(days=1)),
                  replace(policy,end=policy.end-timedelta(days=1)),replace(policy,scenario='neutral-500'),
                  replace(policy,method='test-alt')]
        self.assertEqual(len(variants),len({inference.signature(d.parameters()) for d in variants}))
        with tempfile.TemporaryDirectory() as tmp, closing(sqlite3.connect(':memory:')) as db:
            root=Path(tmp);job=root/'jobs'/'j';job.mkdir(parents=True)
            db.execute('CREATE TABLE jobs(id,status,artifact)')
            db.execute("INSERT INTO jobs VALUES('j','rejected','result')")
            a,b=book(); record=job/'base-500.json.gz'
            def put(active,passive):
                raw=json.dumps({'strategy':{'curve':active},'pac':{'curve':passive}}).encode()
                # Uncompressed DEFLATE keeps byte length fixed when swapping the curves.
                record.write_bytes(gzip.compress(raw,compresslevel=0,mtime=0))
                os.utime(record,ns=(123456789,123456789))
            sc={'comparison':{'years_won':[],'years_lost':[2017],'worst_excess_pp':-1,'end_delta_usd':0,'passed':False},
                'strategy':{'summary':{'drawdown':.01,'turnover':0,'costs':{}}}}
            (job/'result.json').write_text(json.dumps(dict(id='j',config='j',family='A',source_release='x',unverified_years=[],
                   scenarios={k:sc for k in ('base-500','neutral-500','adverse-500')})))
            put(a,b);self.assertTrue(inference.update(db,root))
            dest=root/'inferenza.json';one=json.loads(dest.read_text());size=record.stat().st_size
            self.assertFalse(inference.update(db,root))
            put(b,a);self.assertEqual(size,record.stat().st_size)
            self.assertTrue(inference.update(db,root))
            two=json.loads(dest.read_text());self.assertEqual(one['jobset'],two['jobset'])
            self.assertNotEqual(one['analysis_key'],two['analysis_key'])
            self.assertEqual(one['strategies'][0]['mean_log_daily'],-two['strategies'][0]['mean_log_daily'])
            self.assertTrue(inference.update(db,root,replace(policy,block=10)))
            self.assertEqual(len(list((root/'.inferenza-cache'/inference.VERSION).glob('*'))),2)
            self.assertFalse(inference.update(db,root,replace(policy,block=10)))

    def test_grids_and_timing(self):
        configs=wave_after_331.configs()
        self.assertEqual(len(configs),16)
        for lot in (27,28):
            members=[r for r in configs if r['research_batch']==lot]
            self.assertEqual(8,len(members));self.assertEqual(5,len({r['card'] for r in members}))
        cfg=next(x for x in configs if x['card']=='G133')
        orders={10000:dict(target=-1,decision_time=10000,valid_until=13599),
                20800:dict(target=0,decision_time=10000)}
        with patch.object(wave_after_331.wave_next_research,'build_orders',return_value=orders):
            changed=wave_after_331.build_orders({},cfg)
        self.assertEqual(changed,{10000:orders[10000],13600:orders[20800]})
