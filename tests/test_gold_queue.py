import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from lean.gold import coordinator as q


class DurableQueue(unittest.TestCase):
    def test_registration_recovery_rejection_and_blocked_next(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            cards=[dict(card=f"G00{i}",family=family,title=f"ipotesi {i}") for i,family in enumerate("ABCD",1)]
            cfg=[dict(card,id=card["card"]+"-test",priority=i,status="blocked_data" if i==1 else "pending",
                      reason="mancano quotazioni" if i==1 else "",next_step="simulare") for i,card in enumerate(cards)]
            with patch.object(q,"freeze_inputs",side_effect=lambda _: {"inputs":{},"grid":"synthetic"}), \
                 patch.object(q.catalog,"cards",return_value=cards), patch.object(q.catalog,"configurations",return_value=cfg):
                version=q.register(root,root/"fixture")
                self.assertEqual(version,q.register(root,root/"fixture"))
            with closing(q.connect(root)) as db:
                self.assertEqual(4,db.execute("SELECT count(*) FROM jobs").fetchone()[0])
                batch=q.batch_id(db)
                first=q.choose(db,batch)
                self.assertEqual(first["card"],"G001")
                with db:
                    db.execute("UPDATE jobs SET status='running',attempts=1,batch=? WHERE id=?",(batch,first["id"]))
                    db.execute("INSERT INTO runs(job,attempt,batch,status) VALUES(?,1,?,'running')",(first["id"],batch))
                q.recover(db,root)
                again=db.execute("SELECT * FROM jobs WHERE id=?",(first["id"],)).fetchone()
                self.assertEqual(again["status"],"pending")
                self.assertEqual("interrupted",db.execute("SELECT status FROM runs").fetchone()[0])
                # Simula crash dopo atomic rename ma prima dell'aggiornamento sqlite.
                path=root/"jobs"/again["id"]
                path.mkdir(parents=True)
                (path/"base-500.json.gz").touch()
                q.atomic(path/"result.json",dict(id=again["id"],source_release=version,decision="rejected",
                        reason="un anno perdente",scenarios={"base-500":{}}))
                with db:db.execute("UPDATE jobs SET status='running' WHERE id=?",(again["id"],))
                q.recover(db,root)
                self.assertEqual("rejected",db.execute("SELECT status FROM jobs WHERE id=?",(again["id"],)).fetchone()[0])
                self.assertEqual("G003",q.choose(db,batch)["card"])
                self.assertEqual(1,db.execute("SELECT count(*) FROM jobs WHERE status='blocked_data'").fetchone()[0])

    def test_single_coordinator_lock(self):
        with tempfile.TemporaryDirectory() as t:
            with q.lock(Path(t),"scheduler"):
                with self.assertRaises(BlockingIOError):
                    with q.lock(Path(t),"scheduler"):
                        self.fail("lock duplicato")
