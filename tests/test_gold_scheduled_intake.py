"""La prova usa uno scheduler, un rollout e un registro GOLD sintetici e isolati."""
from contextlib import closing
from datetime import datetime, timedelta, timezone
import gzip
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch

from lean.gold import coordinator, intake, scheduled_intake as si
from lean.gold.wave_after_331 import configs


class SyntheticScheduledIntake(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.home = Path(self.workspace.name) / 'simulated-codex'
        self.root = Path(self.workspace.name) / 'simulated-research'
        self.thread, self.turn = 'test-thread', 'test-turn'
        self.idea = 'Fixture sintetica su un filtro di rischio'
        self.base = datetime.now(timezone.utc) - timedelta(seconds=45)
        self.rollout = self.home/'sessions/turn.jsonl'
        self.rollout.parent.mkdir(parents=True)
        (self.home/'sqlite').mkdir()
        with closing(sqlite3.connect(self.home/'sqlite/codex.db')) as db, db:
            db.execute('CREATE TABLE automations(id, kind,target_thread_id,last_run_at)')
            db.execute('INSERT INTO automations VALUES(?,?,?,?)', (si.AUTOMATION,'heartbeat',self.thread,int(self.base.timestamp()*1000)))
        with closing(sqlite3.connect(self.home/'state_5.sqlite')) as db, db:
            db.execute('CREATE TABLE threads(id,rollout_path)')
            db.execute('INSERT INTO threads VALUES(?,?)', (self.thread,str(self.rollout)))
        with closing(coordinator.connect(self.root)):
            pass
        self.cfg = dict(configs()[0], id='SYNTHETIC-ORDER',research_batch=90)
        self.plan = Path(self.workspace.name)/'plan.json'
        self.plan.write_text(json.dumps(dict(idea=self.idea,configs=[self.cfg])))
        self.started('automation_heartbeat_scheduled')
        self.emit(2,'response_item', self.delivery())
        self.formulation=f"GOLD_FORMULATED {self.cfg['id']} | {self.cfg['paired_control']} | {self.cfg['hypothesis']}"
        self.emit(3,'response_item',dict(type='custom_tool_call',name='exec',input=f'# {self.idea}\n# {self.formulation}'))
        self.emit(4,'response_item',dict(type='custom_tool_call',name='exec',input='python3 -m lean.gold.scheduled_intake submit --idea '+self.idea))
        self.grid = self.root/'unused-fixture.npz'

    def iso(self, n):
        return (self.base+timedelta(milliseconds=n)).isoformat()

    def emit(self, n, typ, payload):
        with self.rollout.open('a') as f:
            print(json.dumps(dict(timestamp=self.iso(n),type=typ,payload=payload)),file=f)

    def started(self, trigger):
        self.emit(1,'event_msg',dict(type='task_started',turn_id=self.turn,root_turn_id=self.turn,turn_attribution=
                  dict(turn_id=self.turn,root_turn_id=self.turn,turn_trigger=trigger,parent_turn_id=None)))

    def delivery(self):
        return dict(type='function_call_output',name='automation_update',namespace='codex_app',
                    internal_chat_message_metadata_passthrough=dict(turn_id=self.turn),
                    output=f'<heartbeat>\n<automation_id>{si.AUTOMATION}</automation_id>\n<current_time_iso>{self.iso(1)}</current_time_iso>\n<instructions>Fixture</instructions>\n</heartbeat>')

    def prepare_fixture(self, root, grid, extra, selection):
        identity = dict(configs=extra,submitted=extra,selection=selection,replacements={},code={},inputs={})
        key = coordinator.hash_obj(identity)
        coordinator.atomic(root/'verifiche/astra'/f'prereg-{key[:16]}.json',
                           dict(identity,utc=intake.now(),digest=key))
        for cfg in extra:
            version = coordinator.hash_obj([{}, {}, 'fixture'])[:20]
            job = coordinator.hash_obj([cfg,version])[:24]
            freeze = dict(version=version,source_sha256={},numpy='fixture')
            coordinator.atomic(root/'specs'/(job+'.json'),dict(id=job,config=cfg,freeze=freeze))
            coordinator.atomic(root/'versions'/version/'freeze.json',freeze)
            with closing(coordinator.connect(root)) as db, db:
                db.execute('INSERT OR IGNORE INTO versions VALUES(?,?,?)',(version,coordinator.canonical(freeze),intake.now()))
                db.execute("INSERT INTO proposals VALUES(?,?,?,?,?,'prepared',?)",
                           (cfg['id'],job,cfg['research_batch'],version,coordinator.canonical(cfg),intake.now()))

    def submit(self):
        return si.submit(self.root,self.grid,self.plan,self.idea,self.home,self.thread)

    def test_complete_receipt_replay_finalization_and_tamper(self):
        with patch.object(intake,'ensure_ready',side_effect=self.prepare_fixture) as admit:
            first=self.submit()
            again=self.submit()
            self.assertEqual(admit.call_count,1)
            self.assertEqual(first['receipt'],again['receipt'])
            self.assertEqual(first['jobs'][0]['state'],'prepared')
            self.plan.write_bytes(self.plan.read_bytes()+b' ')
            with self.assertRaisesRegex(ValueError,'già consumato'):
                self.submit()
        receipt = si.origin_directory(self.root)/first['receipt']
        job = first['jobs'][0]['job']
        artifact = self.root/'jobs'/job/'result.json'
        with closing(coordinator.connect(self.root)) as db:
            self.assertEqual(intake.replenish(db,time.time()),[self.cfg['id']])
            with db:
                db.execute("UPDATE jobs SET status='rejected',artifact=? WHERE id=?",(str(artifact),job))
                db.execute("INSERT INTO runs(job,attempt,started,ended,status) VALUES(?,1,?,?,'rejected')",(job,intake.now(),intake.now()))
        coordinator.atomic(artifact,dict(id=job,config=self.cfg['id'],source_release=first['jobs'][0]['release'],decision='rejected',
                                         scenarios={s:{} for s in si.SCENARIOS}))
        for tag in si.SCENARIOS:
            (artifact.parent/(tag+'.json.gz')).write_bytes(gzip.compress(b'{}'))
        report=si.receipt_status(self.root,receipt)
        self.assertEqual(report['state'],'outcomes_verified')
        self.assertEqual(report['proposal_sha256'],si.sha((receipt/'proposal.json').read_bytes()))
        self.assertEqual(len(report['jobs'][0]['ledgers_sha256']),6)
        si.finalize(receipt,report)
        evidence = receipt/'catena-verificata.json'
        immutable = evidence.read_bytes()
        si.finalize(receipt,si.receipt_status(self.root,receipt))
        self.assertEqual(evidence.read_bytes(),immutable)
        (artifact.parent/'base-500.json.gz').write_bytes(gzip.compress(b'{"changed":true}'))
        with self.assertRaisesRegex(ValueError,'modificati'):
            si.finalize(receipt,si.receipt_status(self.root,receipt))

    def test_new_interactive_turn_cannot_reuse_delivery(self):
        self.started('user_input')
        with patch.object(intake,'ensure_ready') as admit:
            with self.assertRaisesRegex(ValueError,'consegna heartbeat'):
                self.submit()
            admit.assert_not_called()
        self.assertFalse(si.origin_directory(self.root).exists())

    def test_unattested_hypothesis_cannot_be_appended_to_a_genuine_plan(self):
        self.cfg['hypothesis']='Aggiunta successivamente'
        self.plan.write_text(json.dumps(dict(idea=self.idea,configs=[self.cfg])))
        with self.assertRaisesRegex(ValueError,'formulazione precedente'):
            self.submit()

    def test_next_trigger_cannot_claim_a_previous_receipt_after_failed_admission(self):
        with patch.object(intake,'ensure_ready',side_effect=ValueError('fixture')) as admit:
            with self.assertRaisesRegex(ValueError,'fixture'):
                self.submit()
            self.turn='separate-scheduled-turn'
            self.base+=timedelta(seconds=3)
            with closing(sqlite3.connect(self.home/'sqlite/codex.db')) as db, db:
                db.execute('UPDATE automations SET last_run_at=?',(int(self.base.timestamp()*1000),))
            self.started('automation_heartbeat_scheduled')
            self.emit(2,'response_item',self.delivery())
            self.emit(3,'response_item',dict(type='custom_tool_call',name='exec',input=f'# {self.idea}\n# {self.formulation}'))
            self.emit(4,'response_item',dict(type='custom_tool_call',name='exec',input='python3 -m lean.gold.scheduled_intake submit --idea '+self.idea))
            with self.assertRaisesRegex(ValueError,'ricevuta precedente'):
                self.submit()
            self.assertEqual(admit.call_count,1)

    def test_tool_result_or_unrelated_turn_cannot_substitute_for_official_delivery(self):
        for variant in [dict(call_id='ordinary-tool-call'), dict(namespace='other'),
                        dict(internal_chat_message_metadata_passthrough=dict(turn_id='different'))]:
            with self.subTest(variant=variant):
                self.rollout.write_text('')
                self.started('automation_heartbeat_scheduled')
                self.emit(2,'response_item',dict(self.delivery(),**variant))
                with self.assertRaisesRegex(ValueError,'consegna heartbeat'):
                    si.authenticated(self.home,self.thread)

    def test_old_plan_mismatched_scheduler_and_closed_turn_are_rejected(self):
        old = self.base.timestamp()-600
        os.utime(self.plan,(old,old))
        with self.assertRaisesRegex(ValueError,'precedente'):
            self.submit()
        with self.assertRaisesRegex(ValueError,'destinazione'):
            si.authenticated(self.home,'unrelated-thread')
        with self.assertRaisesRegex(ValueError,'letteralmente'):
            si.authenticated(self.home,self.thread,'altra idea')
        with closing(sqlite3.connect(self.home/'sqlite/codex.db')) as db, db:
            db.execute('UPDATE automations SET last_run_at=last_run_at-100000')
        with self.assertRaisesRegex(ValueError,'trigger'):
            si.authenticated(self.home,self.thread)
        self.emit(4,'event_msg',dict(type='task_complete',turn_id=self.turn))
        with self.assertRaisesRegex(ValueError,'consegna heartbeat'):
            si.authenticated(self.home,self.thread)


if __name__ == '__main__':
    unittest.main()
