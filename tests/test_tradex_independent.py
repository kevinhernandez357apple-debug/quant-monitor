from dataclasses import replace
import unittest
import numpy as np
from lean.tradex_audit.independent import DT, Ticket, simulate
from lean.tradex_audit.independent_events import Action, allocation_oracle, instructions


class RawEventAudit(unittest.TestCase):
    t = Ticket(
        "synthetic",
        1,
        "XAUUSD",
        1,
        100,
        100,
        98,
        102,
        "2020-01-01T00:00:00+00:00",
        None,
    )

    def run_ticket(self, rows, actions=(), **options):
        start = self.t.known_ms()
        quotes = np.array([(start + n, b, a) for n, b, a in rows], dtype=DT)
        return allocation_oracle(self.t, quotes, actions, **options)

    def action(self, n, kind, value=None, mid=1):
        return Action((mid, 0), self.t.known_ms() + n, kind, value)

    def test_stop_edit_after_entry_and_repeated_delivery(self):
        a = self.action(10, "stop", 99.5)
        v = self.run_ticket(
            [(0, 99.9, 100), (10, 99.8, 99.9), (20, 99.0, 99.2), (30, 102.1, 102.2)],
            [a, a],
            units=4,
        )
        self.assertEqual(
            (v["status"], v["step_net"], len(v["actions"])), ("sl_first", -4.0, 1)
        )
        self.assertEqual(len(v["fills"]), 1)

    def test_same_tick_original_protection_precedes_instruction(self):
        for when in (10, 11):
            self.assertEqual(
                self.run_ticket(
                    [(0, 99.9, 100), (10, 97, 97.1)], [self.action(when, "stop", 96)]
                )["unit_gross"],
                -3,
            )
        self.assertEqual(
            self.run_ticket(
                [(0, 99.9, 100), (5, 99.5, 99.7), (10, 97, 97.1), (20, 102, 102.1)],
                [self.action(5, "stop", 96)],
            )["unit_gross"],
            2,
        )

    def test_partial_tp_then_stop_on_residual_and_discrete_size(self):
        q = [(0, 99.9, 100), (8, 102.1, 102.2), (20, 98, 98.2)]
        v = self.run_ticket(q, units=3, fraction_at_tp1=0.5)
        self.assertEqual(
            [(x[1], x[2]) for x in v["fills"]], [("tp1_first", 1), ("sl_first", 2)]
        )
        self.assertEqual(v["step_net"], -2)
        self.assertEqual(
            len(self.run_ticket(q, units=1, fraction_at_tp1=0.5)["fills"]), 1
        )

    def test_partial_then_be_net_includes_costs(self):
        q = [(0, 99.9, 100), (10, 100.1, 100.2), (15, 100, 100.2)]
        v = self.run_ticket(
            q,
            [self.action(10, "partial", 0.5), self.action(10, "be", mid=2)],
            units=2,
            fee_per_unit_side=0.1,
        )
        self.assertAlmostEqual(v["step_net"], -0.3)
        self.assertEqual([x[1] for x in v["fills"]], ["partial", "sl_first"])

    def test_post_close_instruction_is_inert_and_ambiguous_buckets(self):
        q = [(0, 99.9, 100), (10, 102.1, 102.2), (11, 97.1, 97.5)]
        v = self.run_ticket(q, [self.action(11, "stop", 97)])
        self.assertFalse(v["actions"])
        q[-1] = (10, 97.1, 97.5)
        self.assertEqual(self.run_ticket(q)["status"], "ambiguous_event_timestamp")
        raw = np.array([(self.t.known_ms() + i, b, a) for i, b, a in q], dtype=DT)
        self.assertEqual(simulate(self.t, raw)["status"], "ambiguous_event_timestamp")

    def test_separate_entries_have_separate_unit_costs(self):
        first = replace(self.t, low=100, high=100)
        second = replace(self.t, msg=2, low=99, high=99)
        b = first.known_ms()
        rows = np.array(
            [(b, 99.8, 100), (b + 10, 98.8, 99), (b + 20, 102, 102.2)], dtype=DT
        )
        a = allocation_oracle(first, rows, [self.action(10, "partial", 0.5)], units=2)
        c = allocation_oracle(second, rows, [], units=1)
        self.assertNotEqual(a["entry_ms"], c["entry_ms"])
        self.assertAlmostEqual(a["step_net"] + c["step_net"], 3.8)

    def test_result_statement_and_instructions_are_distinct(self):
        self.assertEqual(instructions("TP1 hit +50 pips"), [])
        self.assertEqual(
            instructions("Close partials, set BE"), [("partial", 0.5), ("be", None)]
        )
        self.assertEqual(instructions("Ready to close scalping profit"), [])
        self.assertEqual(instructions("Move SL to 120.05"), [("stop", 120.05)])

    def test_horizon_valuation_and_next_executable_tick(self):
        # A quote within the gap cap guards the whole four-hour path.
        end = 4 * 3600000
        q = [(i, 99.9, 100.0) for i in range(0, end, 30000)]
        q.append((end + 1000, 100.6, 100.7))
        old = self.run_ticket(q)
        new = self.run_ticket(q, next_quote_at_horizon=True)
        self.assertAlmostEqual(old["unit_gross"], -0.1)
        self.assertAlmostEqual(new["unit_gross"], 0.6)
        self.assertEqual(new["fills"][-1][0], self.t.known_ms() + end + 1000)

    def test_optional_close_requires_explicit_full_quantity(self):
        q = [(0, 99.9, 100), (10, 100.5, 100.6), (20, 98, 98.2)]
        a = self.action(10, "choice", 0.5)
        self.assertAlmostEqual(
            self.run_ticket(q, [a], units=2, variant="option_full")["step_net"], 1.0
        )
        self.assertAlmostEqual(self.run_ticket(q, [a], units=2)["step_net"], -1.5)
        self.assertEqual(
            instructions("Close partial or bring SL below"), [("partial", 0.5)]
        )
        self.assertEqual(
            instructions("Close overall or partial profit"), [("choice", 0.5)]
        )
        self.assertEqual(
            instructions("Look to close overall profit or breakeven @73 zone"), []
        )

    def test_mutually_exclusive_changes_and_retrospective_result(self):
        self.assertEqual(
            instructions("Close partial or go risk free"), [("partial", 0.5)]
        )
        self.assertEqual(instructions("SL above entries or go risk free"), [])
        self.assertEqual(
            instructions("Close partial or overall. Set BE"),
            [("choice", 0.5), ("be", None)],
        )
        self.assertEqual(instructions("Back to entry and taken out. Then TP1"), [])
        self.assertEqual(
            instructions("Close partials / SL entry"), [("partial", 0.5), ("be", None)]
        )

    def test_cancel_overtakes_pending_entry(self):
        q = [(0, 101.8, 102), (20, 99.9, 100), (40, 101.9, 102)]
        self.assertEqual(
            self.run_ticket(q, [self.action(5, "cancel")], entry_kind="limit")[
                "status"
            ],
            "cancelled",
        )

    def test_quote_gap_and_late_instructions(self):
        q = [(0, 99.9, 100), (60_001, 97, 97.1)]
        v = self.run_ticket(q, [self.action(65_000, "close")])
        self.assertEqual(v["status"], "gap_after_entry")


if __name__ == "__main__":
    unittest.main()
