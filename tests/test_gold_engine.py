import copy
from datetime import date, datetime, timezone
import unittest

try:
    import numpy as np
except ImportError as exc:
    raise unittest.SkipTest("Le prove GOLD usano NumPy del Python di sistema Debian") from exc

from lean.gold.engine import audit_account, comparison, evaluate, prepare


def epoch(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp()


def tiny(*rows):
    parts={k:[] for k in ("time","first_tick_utc","last_tick_utc","bid_open",
                           "ask_open","bid_close","ask_close")}
    for s,op,close in rows:
        t=epoch(s)
        vals=(int(t),t+.25,t+3599.75,op-.1,op+.1,close-.1,close+.1)
        for k,v in zip(parts,vals,strict=True):
            parts[k].append(v)
    return {k:np.asarray(v) for k,v in parts.items()}


class GoldAccounting(unittest.TestCase):
    def test_finance_every_reset_both_books_closed_or_residual(self):
        b=tiny(("2024-01-03T21:00",1000,1000),("2024-01-03T22:00",1000,1010),
               ("2024-01-04T00:00",1010,1010))
        a,z="2024-01-03","2024-01-04"
        p=prepare(b,a,z)
        orders={b["time"][0]:{"target":-1.},b["time"][-1]:{"target":0.}}
        r=evaluate(b,orders,a,z,[],plan=p)
        active,pac=r["strategy"],r["pac"]
        debit_long=9*1000*.05*3/365
        debit_short=9*1000*.02*3/365
        self.assertAlmostEqual(pac["summary"]["final"],10000+9*10-2*9*(.1+.05+.05)-debit_long)
        self.assertAlmostEqual(active["summary"]["final"],10000-9*10-2*9*(.1+.05+.05)-debit_short)
        self.assertEqual(pac["summary"]["position_oz"],9)
        self.assertEqual(active["summary"]["position_oz"],0)
        self.assertEqual(pac["audit"]["checked_resets"],1)
        self.assertEqual(active["audit"]["checked_resets"],1)
        corrupted=copy.deepcopy(active)
        corrupted["funding"][0][-1]+=1
        with self.assertRaisesRegex(ArithmeticError,"Finanziamento"):
            audit_account(corrupted,p,"base")

    def test_unitized_monthly_flow_after_gap_at_open(self):
        b=tiny(("2024-01-31T10:00",999,999),("2024-02-01T10:00",1200,1200))
        r=evaluate(b,{},"2024-01-31","2024-02-01",[],scenario="neutral")
        a,p=r["strategy"],r["pac"]
        self.assertEqual(a["summary"]["final"],10500)
        self.assertEqual(a["summary"]["twr"],0)
        self.assertEqual(a["flows"][0][:2],p["flows"][0][:2])
        q=p["trades"][0]["qty"]
        before=10000+q*(1200-999)-q*2*.2
        self.assertAlmostEqual(p["flows"][0][2],before)
        self.assertAlmostEqual(p["summary"]["twr"],before/10000-1)
        yearly=p["annual"]["2024"]
        self.assertEqual(yearly["flows"],500)
        self.assertAlmostEqual(yearly["profit"],p["summary"]["final"]-10500)
        self.assertFalse(r["comparison"]["passed"])
        self.assertFalse(r["comparison"]["annual"][0]["complete"])

    def test_winning_total_losing_year_rejected_and_missing_year_rejected(self):
        base=dict(final=16000.,invalid_nav=False,drawdown=.12,peak_entry_exposure=.9,
                  margin_closeouts=0,costs={"funding":0.})
        a=dict(summary=base,annual={"2020":{"twr":.50},"2021":{"twr":-.01}})
        p=dict(summary={**base,"final":13000.},annual={"2020":{"twr":.02},"2021":{"twr":.10}})
        r=comparison(a,p,[2020,2021],{2020,2021})
        self.assertFalse(r["passed"])
        self.assertEqual(r["years_lost"],[2021])
        self.assertAlmostEqual(r["worst_excess_pp"],-11.)
        a["annual"]["2021"]["twr"]=.21
        self.assertTrue(comparison(a,p,[2020,2021],{2020,2021})["passed"])
        r=comparison(a,p,[2020,2021,2022],{2020,2021})
        self.assertFalse(r["passed"])
        self.assertEqual(r["years_missing"],[2022])
        self.assertFalse(comparison(a,p,[],set())["passed"])

    def test_stop_confirms_on_close_and_uses_next_actual_gap(self):
        b=tiny(("2024-01-02T08:00",1000,1000),("2024-01-02T09:00",999,985),
               ("2024-01-02T12:00",970,950))
        orders={b["time"][0]:{"target":1.,"stop_distance":10}}
        r=evaluate(b,orders,"2024-01-02","2024-01-02",[],scenario="neutral")["strategy"]
        entry,stop=r["trades"]
        self.assertEqual(entry["qty"],4)
        self.assertEqual(stop["reason"],"stop_close_H1")
        self.assertEqual(stop["decision_time"],epoch("2024-01-02T10:00"))
        self.assertEqual(stop["fill"],969.9)
        self.assertLess(stop["decision_time"],stop["fill_time"])
        self.assertLess(r["summary"]["profit"],-50)
        self.assertGreater(r["summary"]["exposure"],0)
        self.assertEqual(r["summary"]["average_close_exposure"],0)

    def test_simultaneous_quote_cannot_fill_and_new_cash_never_sells(self):
        b=tiny(("2024-01-02T08:00",1000,1000),("2024-01-02T09:00",1200,1200),
               ("2024-01-02T10:00",1300,1300))
        b["first_tick_utc"][0]=b["time"][0]
        orders={b["time"][0]:{"target":1.,"style":"new_cash"},
                b["time"][-1]:{"target":0.,"style":"new_cash"}}
        r=evaluate(b,orders,"2024-01-02","2024-01-02",[],scenario="neutral")["strategy"]
        self.assertEqual(len(r["trades"]),1)
        self.assertEqual(r["trades"][0]["fill_time"],b["first_tick_utc"][1])
        self.assertEqual(r["trades"][0]["fill"],1200.1)
        self.assertEqual(r["trades"][0]["qty"],8)
        self.assertEqual(r["summary"]["position_oz"],8)
        self.assertLessEqual(r["summary"]["peak_entry_exposure"],1)

    def test_year_continuity_funding_and_reversal(self):
        b=tiny(("2023-12-29T20:00",1000,1001),("2023-12-29T22:00",1002,999),
               ("2024-01-02T10:00",980,985),("2024-01-02T22:00",990,986))
        orders={b["time"][0]:{"target":.70},b["time"][2]:{"target":-.6}}
        a=evaluate(b,orders,"2023-12-29","2024-01-02",[],scenario="adverse")["strategy"]
        x,z=a["annual"]["2023"],a["annual"]["2024"]
        self.assertAlmostEqual(x["end_nav"],z["start_nav"])
        self.assertAlmostEqual((1+x["twr"])*(1+z["twr"])-1,a["summary"]["twr"])
        self.assertAlmostEqual(x["profit"]+z["profit"],a["summary"]["profit"])
        self.assertEqual(a["trades"][-1]["position"],a["summary"]["position_oz"])
        self.assertGreater(sum(v[-1] for v in a["funding"]),0)
        self.assertAlmostEqual(a["audit"]["reconciled_nav"],a["summary"]["final"])
        self.assertAlmostEqual(a["summary"]["attribution_error"],0)
