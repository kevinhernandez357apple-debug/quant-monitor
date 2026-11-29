import json
import unittest
from datetime import date,timedelta

import numpy as np

from lean.multi04.longcash import changes,targets
from lean.tradex_audit.versions import assemble


class Research04(unittest.TestCase):
    def test_gate_requires_fresh_entry_and_uses_only_past(self):
        prices=np.ones(160)*100
        parent=np.zeros(160)
        parent[120:132]=1
        parent[140:]=1
        w,_=targets(parent,prices,'gate',True)
        self.assertEqual(w[126],0.)
        self.assertEqual(w[140],1.)
        prices[145:]=1.
        for name in ('gate','trail','strength','vol40'):
            full,_=targets(parent,prices,name,True)
            prefix,_=targets(parent[:147],prices[:147],name,True)
            np.testing.assert_array_equal(full[:147],prefix)

    def test_trail_latched_until_new_parent_entry(self):
        prices=np.ones(150)*100;prices[122]=80
        parent=np.zeros(150);parent[115:130]=1;parent[131:]=1
        w,_=targets(parent,prices,'trail',True)
        self.assertEqual(w[121],1.);self.assertTrue(np.all(w[122:130]==0))
        self.assertEqual(w[131],1.)

    def test_release_native_stop_and_unchanged_prior_roots(self):
        def event(i,when,body,reply=None,kind='new',edit=None):
            data=dict(id=i,date=when,edit=edit,text=body,media_id=None,post=True,reply=reply,cross_reply=False,forward=False)
            return dict(seq=i,room='NINJA',kind=kind,received=edit or when,payload=json.dumps(data))
        root='XAUUSD BUY NOW 3100 - 3102 TP1 3110 SL 3090'
        after='2026-11-29T01:06:00+00:00'
        later='2026-11-29T01:09:00+00:00'
        for when,expected in [('2026-11-28T20:00:00+00:00',0),(after,1)]:
            original=event(1,when,root)
            reply=event(2,later,'Adjust my SL to 3095',reply=1)
            nested=event(3,later,'Adjust my SL to 3098',reply=2)
            duplicate=dict(reply,seq=4)
            _,ops,_=assemble([original,reply,nested,duplicate],0,apply_stop_v4=True)
            changes=ops.get(('NINJA',1),[])
            self.assertEqual(len(changes),2*expected)
            if expected:self.assertEqual(changes[0]['ops'],[('stop',3095.)])
        _,legacy,_=assemble([event(1,after,root),event(2,later,'Adjust my SL to 3095',reply=1)],0)
        self.assertFalse(legacy.get(('NINJA',1)))
        _,ops,_=assemble([event(1,after,root),event(2,later,'Adjust my SL to 95',reply=1)],0,apply_stop_v4=True)
        self.assertFalse(ops.get(('NINJA',1)))
