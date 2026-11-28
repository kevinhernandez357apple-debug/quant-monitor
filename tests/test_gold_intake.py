import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from lean.gold import coordinator as q, intake
from lean.gold import adaptive_program
from lean.gold import order_screen
import numpy as np
from lean.gold.engine import evaluate
from tests.test_gold_engine import tiny


class IntakeTests(unittest.TestCase):
    def test_named_preview_does_not_make_its_own_calendar_a_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            folder=root/'verifiche/astra'
            folder.mkdir(parents=True)
            (folder/'baseline-ordini.json').write_text('{}')
            for alias,file in [('prior','prereg-1234567890abcdef.json'),('next','prereg-controlli-21-22.json')]:
                (folder/file).write_text(json.dumps(dict(configs=[dict(id=alias)],screen={alias:dict(calendar='same')})))
            mock_grid=({'time':np.array([],dtype=int)},None,{'prefix_cutoff_epoch':1000})
            with patch.object(order_screen,'grid',return_value=mock_grid), patch.object(order_screen,'fingerprint',return_value={'calendar':'same'}):
                result=order_screen.screen(root,[dict(id='next')],lambda bars,config:{})
            self.assertEqual(result['next']['matching_calendars'],['prior'])

    def test_followup_gates_use_completed_batch_review_and_keep_bounded_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            db=q.connect(root)
            self.addCleanup(db.close)
            def scripted_stage(tranche):
                db.execute("INSERT INTO proposals VALUES(?,?,?,?,?,'released','now')",
                           (str(tranche),str(tranche),tranche,'version','{}'))
                db.commit()
            def reviewed(tranche):
                db.execute("INSERT INTO tranche_reviews VALUES(?,'now','{}')",(tranche,))
                db.commit()
            scripted_stage(16)
            with patch.object(intake,'ensure_ready',return_value=['one']) as prepare:
                intake.plan_if_low(db,root,root/'explicit-grid')
                prepare.assert_not_called()
                reviewed(13)
                intake.plan_if_low(db,root,root/'explicit-grid')
                args=prepare.call_args.args
                self.assertEqual(args[:2],(root,root/'explicit-grid'))
                self.assertEqual({x['research_batch'] for x in args[2]},{17,18})
                self.assertEqual(len(args[2]),16)
                scripted_stage(18)
                prepare.reset_mock()
                intake.plan_if_low(db,root,root/'explicit-grid')
                prepare.assert_not_called()
                reviewed(17)
                intake.plan_if_low(db,root,root/'explicit-grid')
                self.assertEqual({x['research_batch'] for x in prepare.call_args.args[2]},{19,20})
                scripted_stage(20)
                prepare.reset_mock()
                intake.plan_if_low(db,root,root/'explicit-grid')
                prepare.assert_not_called()
                reviewed(18)
                intake.plan_if_low(db,root,root/'explicit-grid')
                self.assertEqual({x['research_batch'] for x in prepare.call_args.args[2]},{21,22})
                scripted_stage(22)
                prepare.reset_mock()
                intake.plan_if_low(db,root,root/'explicit-grid')
                prepare.assert_not_called()
                reviewed(22)
                intake.plan_if_low(db,root,root/'explicit-grid')
                self.assertEqual({x['research_batch'] for x in prepare.call_args.args[2]},{23,24})
                scripted_stage(24)
                prepare.reset_mock()
                intake.plan_if_low(db,root,root/'explicit-grid')
                prepare.assert_not_called()
                reviewed(23)
                intake.plan_if_low(db,root,root/'explicit-grid')
                self.assertEqual({x['research_batch'] for x in prepare.call_args.args[2]},{25,26})

    def test_confirmations_preserve_all_orders_and_do_not_use_future_reviews(self):
        weights=[1,0,1,1,0,0,1]
        stream={i:dict(target=weight,decision_time=i-1) for i,weight in enumerate(weights)}
        with patch.object(adaptive_program.astra_followup,'build_orders',return_value=stream):
            orders=adaptive_program.build_orders({},dict(parent_config={},confirmation_reviews=[2,2]))
        self.assertEqual([v['target'] for v in orders.values()],[0,0,0,1,1,0,0])
        self.assertEqual(list(stream),list(orders))
        self.assertEqual([v['decision_time'] for v in orders.values()],list(range(-1,6)))

    def test_refill_low_water_restart_manual_pause_and_mixed_batches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            db=q.connect(root)
            for group in range(1,5):
                for index in range(8):
                    alias=f"{group}-{index}"
                    cfg=dict(card="X",id=alias,family="ABCD"[index%4],priority=index,reason="",next_step="compare")
                    db.execute("INSERT INTO proposals VALUES(?,?,?,?,?,'prepared','now')",
                               (alias,alias,group,'release',json.dumps(cfg)))
            db.commit()
            with db:q.set_state(db,paused=1)
            self.assertEqual([],intake.replenish(db,0))
            with db:q.set_state(db,paused=0)
            self.assertEqual(16,len(intake.replenish(db,0)))
            self.assertEqual([],intake.replenish(db,0))
            self.assertEqual('1-0',q.choose(db,1)['alias'])
            with db:db.execute("UPDATE jobs SET status='rejected' WHERE alias='1-0'")
            db.close()
            db=q.connect(root)
            self.assertEqual(8,len(intake.replenish(db,0)))
            self.assertEqual(23,db.execute("SELECT count(*) FROM jobs WHERE status='pending'").fetchone()[0])
            self.assertTrue(q.choose(db,1)['alias'].startswith('1-'))
            self.assertEqual(3,db.execute("SELECT count(*) FROM intake_events").fetchone()[0])
            db.close()

    def test_band_observes_actual_weight_after_flows_and_flattening(self):
        b=tiny(("2024-01-31T10:00",100,100),("2024-02-01T10:00",100,100),("2024-02-02T10:00",100,100))
        orders={int(t):{'target':float(w)} for t,w in zip(b['time'],(.5,.5,0))}
        raw=evaluate(b,orders,"2024-01-31","2024-02-02",[],scenario="neutral")
        band=evaluate(b,orders,"2024-01-31","2024-02-02",[],scenario="neutral",rebalance_band=.05)
        self.assertEqual(raw['pac'],band['pac'])
        self.assertEqual(3,len(raw['strategy']['trades']))
        self.assertEqual(len(band['strategy']['trades']),2)
        self.assertEqual(band['strategy']['trades'][-1]['position'],0)
        with self.assertRaises(ValueError):
            evaluate(b,orders,"2024-01-31","2024-02-02",[],rebalance_band=-1)
