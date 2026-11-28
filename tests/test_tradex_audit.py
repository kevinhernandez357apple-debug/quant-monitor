import unittest
import numpy as np
from lean.annaly.quotes import DT
from lean.tradex_audit.parser import instructions
from lean.tradex_audit.paths import path
from lean.tradex_audit.versions import assemble
import json


class FollowerTest(unittest.TestCase):
    def test_alternative_stop_does_not_authorize_full_liquidation(self):
        self.assertEqual(
            instructions("Close partial or bring SL below"), [("partial", 0.5)]
        )
        self.assertEqual(
            instructions("Close partial or go risk free"), [("partial", 0.5)]
        )
        self.assertEqual(instructions("Close partial or overall"), [("option", 0.5)])

    def test_modal_verb_and_layer_reference_are_not_breakeven(self):
        self.assertEqual(instructions("Final SL here will be 3977"), [("stop", 3977.0)])
        self.assertEqual(instructions("Final SL here 4041.5"), [("stop", 4041.5)])
        self.assertEqual(instructions("SL below top entry for risk free trade"), [])
        self.assertEqual(instructions("Back to entry and taken out. Then TP1"), [])
        self.assertEqual(
            instructions("+15 pips. Close overall profit or make your trade risk free"),
            [("full_or_risk", None)],
        )
        self.assertEqual(
            instructions("Close overall or close partial / set BE"),
            [("option_be", 0.5)],
        )

    def test_scope_of_best_entry(self):
        self.assertCountEqual(
            instructions("From best entries. Close partials / Set BE"),
            [("partial", 0.5), ("be", None)],
        )
        self.assertNotIn(("be", None), instructions("Set BE on top entries"))

    def test_edit_changes_one_open_position(self):
        s = dict(
            id=20,
            side=1,
            symbol="XAUUSD",
            sl=95.0,
            lo=100.0,
            hi=101.0,
            targets=[104.0],
            known=0,
            edited=False,
            style="zone",
        )
        q = np.array(
            [(1000, 100.0, 100.2), (2200, 101.0, 101.2), (3100, 99.7, 99.9)], dtype=DT
        )
        events = [
            dict(
                id=21,
                at=2100,
                ops=[("levels", {**s, "sl": 100.0, "lo": 98.0, "hi": 99.0})],
            )
        ]
        r = path(s, q, events, "managed")
        self.assertEqual(
            (r["entered"], r["status"], r["events"][-1]["price"]), (1000, "sl", 99.7)
        )

    def test_pending_change_then_enter(self):
        s = dict(
            id=20,
            side=1,
            symbol="XAUUSD",
            sl=95.0,
            lo=100.0,
            hi=101.0,
            targets=[104.0],
            known=0,
            edited=False,
            style="zone",
        )
        q = np.array(
            [(1000, 101.5, 102.0), (2200, 99.8, 100.0), (3100, 96.0, 96.1)], dtype=DT
        )
        r = path(s, q, [dict(id=21, at=1500, ops=[("stop", 97.0)])], "managed")
        self.assertEqual(
            (r["sl"], r["entered"], r["events"][-1]["price"]), (97.0, 2200, 96.0)
        )

    def test_version_journal_skips_unseen_original_and_delays_first_complete(self):
        def rev(i, kind, text, date, edit=None):
            stamp = "2026-11-28T22:00:" + date + "+00:00"
            data = dict(
                id=i,
                date="2026-11-28T22:00:00+00:00",
                edit=stamp if edit else None,
                text=text,
                media_id=None,
                post=True,
                reply=None,
                cross_reply=False,
                forward=False,
            )
            return dict(
                room="NINJA",
                seq=int(date),
                kind=kind,
                received=stamp,
                payload=json.dumps(data),
            )

        complete = "XAUUSD BUY NOW\n3650 - 3652\nTP 3654\nSL 3640"
        a, b, c = assemble(
            [
                rev(1, "new", "XAUUSD BUY NOW", "01"),
                rev(1, "edit", complete, "05", True),
                rev(2, "recovery", complete, "06", True),
                rev(1, "edit", complete.replace("3640", "3649"), "08", True),
                rev(
                    1,
                    "edit",
                    complete.replace("3640", "3649") + "\nClose partial",
                    "09",
                    True,
                ),
                rev(
                    1,
                    "edit",
                    complete.replace("3640", "3649") + "\nClose partial!",
                    "10",
                    True,
                ),
            ],
            0,
        )
        self.assertEqual(len(a), 1)
        self.assertEqual(len(b["NINJA", 1]), 2)
        self.assertEqual(b["NINJA", 1][-1]["ops"], [("partial", 0.5)])
        self.assertEqual(c["edit_operation_partial"], 1)
        self.assertEqual(c["format_or_metadata"], 1)
        self.assertEqual(c["first_version_missing"], 1)
