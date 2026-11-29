import unittest
from datetime import date,timedelta
import numpy as np
from lean.scalp05.paths import DT,EPOCH,DAY,setup,path
from lean.scalp05.account import active

class ScalpExecution(unittest.TestCase):
    def setUp(self):
        self.d=date(2020,6,1)
        self.start=(self.d-EPOCH).days*DAY+14*3600000

    def quotes(self,data):
        return np.array([(self.start+int(sec*1000),x,x+.02) for sec,x in data],dtype=DT)

    def test_lag_stop_and_failed_entry(self):
        tape=self.quotes([(0,100),(60,101),(120,100),(180,101),(240,100),(300,102),(300.5,110),(301,103),(302,99),(303,98)])
        s,_=setup(self.d,tape)
        hit,why=path(tape,s,'BO5',.05,1000)
        self.assertIsNone(why)
        self.assertEqual(hit['entry'],self.start+301000)
        self.assertEqual(hit['reason'],'stop')
        self.assertAlmostEqual(hit['entry_price'],103.07)
        self.assertAlmostEqual(hit['exit_price'],97.95)
        self.assertEqual(path(tape[:7],s,'BO5',.05,1000)[1],'entry_expired')
        same,why=path(tape,s,'MR5',.05,1000)
        self.assertEqual(same['reason'],'target')
        book,_,ledger=active('XAUUSD',[dict(same,day=str(self.d))],self.d,self.d+timedelta(days=2),'base',0)
        self.assertGreater(ledger[0]['net'],0)
        self.assertAlmostEqual(ledger[0]['net'],ledger[0]['qty']*(same['entry_price']-same['exit_price']-.10))
        self.assertAlmostEqual(book['final'],10000+ledger[0]['net'])

    def test_prerange_and_window_boundary(self):
        t=self.quotes([(0,100),(60,101),(180,101),(240,100),(300,103)])
        self.assertEqual(setup(self.d,t)[1],'incomplete_range')
        t=self.quotes([(0,100),(60,100),(120,101),(180,100),(240,100),(1500,103)])
        self.assertEqual(setup(self.d,t)[1],'no_cross')

    def test_half_fills_round_down_and_future_ticks_do_not_change_entry(self):
        t=self.quotes([(0,100),(60,101),(120,101),(180,100),(240,100),(301,102),(302,102),(303,103),(304,106),(305,109)])
        s,_=setup(self.d,t);a,_=path(t,s,'BO5',0,1000)
        t['b'][-1]=1;b,_=path(t,s,'BO5',0,1000)
        self.assertEqual(a['entry_price'],b['entry_price'])
        b['day']=str(self.d); _,_,ledger=active('XAUUSD',[b],self.d,self.d,'base',0,True)
        self.assertEqual(ledger[0]['qty'],ledger[0]['requested_qty']//2)
