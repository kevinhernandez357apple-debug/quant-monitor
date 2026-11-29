import unittest
from types import SimpleNamespace
import numpy as np
from lean.tradex04.management import actions, changes, root_id
from lean.tradex04.account_currency import NativeAccount, to_eur
from lean.tradex04.layers import endpoint, root_metrics


def msg(i, text="", reply=None, minute=1, **extra):
    return (
        dict(
            id=i,
            text=text,
            post=True,
            forward=False,
            cross_reply=False,
            reply=reply,
            date=f"2024-01-01T00:{minute:02}:00+00:00",
            edit=None,
        )
        | extra
    )


class Management(unittest.TestCase):
    def test_absolute_stops_and_conditionals(self):
        self.assertEqual(actions("Adjust SL to 2011.25"), ("stop", 2011.25))
        self.assertEqual(actions("SL corretto 3957,50"), ("stop", 3957.5))
        self.assertIsNone(actions("If possible adjust SL to 2011.25"))
        self.assertIsNone(actions("Adjust SL to 2011.25\nSL 2010"))

    def test_link_traversal(self):
        self.assertEqual(
            root_id(msg(4, reply=3), {2: msg(2), 3: msg(3, reply=2)}, {2: 1}), 2
        )
        self.assertIsNone(
            root_id(msg(4, reply=3), {3: msg(3, reply=2, forward=True)}, {2: 1})
        )
        self.assertIsNone(root_id(msg(4, reply=3), {3: msg(3, reply=4)}, {2: 1}))

    def test_context_freshness_and_shorthand(self):
        from lean.tradex_audit.parser import ms

        start = ms(msg(1, minute=0)["date"])
        s = {1: dict(published=start, known=start + 1000, symbol="XAUUSD")}
        previous = {1: []}
        r = msg(2, "SL corretto 3501")
        out, ev, _ = changes("S2", [msg(1), r], s, previous)
        self.assertEqual(out[1][0]["ops"], [("stop", 3501.0)])
        self.assertEqual(ev[0][-1], "context")
        self.assertEqual(changes("S1", [msg(1), r], s, previous)[1], [])
        self.assertEqual(
            changes("S1", [msg(1), msg(2, "SL corretto 58", reply=1)], s, previous)[1],
            [],
        )
        s[1]["known"] += 999999
        self.assertEqual(changes("S2", [msg(1), r], s, previous)[1], [])

    def test_first_layer_and_compound_partials(self):
        self.assertEqual(
            actions("Close first entries and take partials"), ("first", None)
        )
        self.assertIsNone(actions("I will close first entries"))
        self.assertIsNone(actions("Close first entries if possible"))
        self.assertEqual(endpoint(dict(side=-1, hi=80.0, lo=75.0), 0)["lo"], 75.0)
        self.assertEqual(endpoint(dict(side=1, hi=80.0, lo=75.0), 1)["lo"], 75.0)
        b = dict(
            events=[dict(id=i, kind="entry", at=1, price=1.0) for i in (20, 21, 30)],
            closed={"20": dict(net=-10), "21": dict(net=9), "30": dict(net=2)},
        )
        counts = root_metrics(b, {2, 3, 4})
        self.assertEqual(
            (counts["both_filled"], counts["one_filled"], counts["zero_fills"]),
            (1, 1, 1),
        )
        self.assertEqual(counts["positive_fully_closed_roots"], 1)


class Euro(unittest.TestCase):
    def test_conversion_uses_executable_side(self):
        self.assertAlmostEqual(to_eur(120.0, 1.0, 1.2), 100.0)
        self.assertEqual(to_eur(-120.0, 1.0, 1.2), -120.0)

    def test_quoted_exchange_changes_entry_size(self):
        raw = np.array(
            [(1000, 1.4, 1.41)], dtype=[("ms", "i8"), ("bid", "f8"), ("ask", "f8")]
        )
        quotes = SimpleNamespace(raw={"EURUSD": raw}, times={"EURUSD": raw["ms"]})
        ticket = dict(symbol="XAUUSD", side=1, entry=100.0, sl=94.0)
        regular = NativeAccount(1000, quotes, False, fine=False)
        eur = NativeAccount(1000, quotes, True, fine=False)
        regular.apply(("x", 1), 1000, "entry", ticket)
        eur.apply(("x", 1), 1000, "entry", ticket)
        self.assertEqual(regular.decisions[("x", 1)], 1.0)
        self.assertEqual(eur.decisions[("x", 1)], 2.0)
        with self.assertRaises(ValueError):
            eur.cross(61001)


class OmittedOpenings(unittest.TestCase):
    def test_abbreviated_gold_band_on_entry_line(self):
        from lean.tradex04.omissions import expand

        s = "XAUUSD BUY NOW 4115-114\nTP 4120\nSL 4102"
        self.assertIn("4115 - 4114", expand(s))
        ambiguous = "XAUUSD SELL NOW 3618-325\nTP 3616\nSL 3628"
        self.assertEqual(expand(ambiguous), ambiguous)
        wrong_line = "XAUUSD BUY NOW\nTP 4115-114"
        self.assertEqual(expand(wrong_line), wrong_line)

    def test_no_earlier_sizing_from_later_stop(self):
        from lean.tradex04.omissions import adjacent
        from lean.tradex_audit.parser import known

        opening = msg(1, "XAUUSD BUY NOW 4125\nTP1: 4130\nStop Loss (SL):\n• 4132")
        reply = msg(2, "SL corretto 4115", minute=2)
        text, times = adjacent([opening, reply], {})
        self.assertIn("4115", text[1])
        self.assertEqual(times[1], known(reply))
        self.assertGreater(times[1], known(opening))
        self.assertEqual(adjacent([opening, msg(3), reply], {})[0], {})
        self.assertEqual(adjacent([opening, reply], {1: {}})[0], {})
        unknown = dict(opening, edit=opening["date"])
        self.assertEqual(adjacent([unknown, reply], {})[0], {})
