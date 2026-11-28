import unittest
from datetime import datetime, timezone

try:
    import numpy as np
except ImportError as error:
    raise unittest.SkipTest("NumPy richiesto") from error

from lean.gold.astra_controls import identity_errors, independent_schedule, transitions
from lean.gold.engine import prepare, evaluate


class AstraControls(unittest.TestCase):
    def test_product_of_adjacent_return_ratios_and_embargo(self):
        close = 100*np.exp(np.cumsum(np.sin(np.arange(301)/11)/100))
        checks = identity_errors(close)
        self.assertEqual(checks["reviews"], 24)
        self.assertLess(checks["max_absolute_error"], 1e-14)
        self.assertEqual(checks["threshold_disagreements"], 0)
        # Changing C[i] cannot affect a decision which stops at i-5.
        old = identity_errors(close[:186])
        close[185] *= 10
        self.assertEqual(old, identity_errors(close[:186]))

    def test_equal_target_transitions_can_trade_the_next_months_deposit(self):
        times = np.asarray([int(datetime.fromisoformat(t).replace(tzinfo=timezone.utc).timestamp())
                            for t in ("2024-01-31T09:00","2024-02-01T09:00","2024-02-02T09:00")])
        a = np.array([100.,100.,110.])
        bars = dict(time=times, first_tick_utc=times+.2, last_tick_utc=times+3599.8,
                    bid_open=a-.1, ask_open=a+.1, bid_close=a-.1, ask_close=a+.1)
        start, end = "2024-01-31", "2024-02-02"
        plan = prepare(bars, start, end)
        sparse = {times[0]:dict(target=1.)}
        daily = {**sparse, times[1]:dict(target=1.)}
        def path(o):
            return transitions(independent_schedule(plan, o)[0])
        self.assertEqual(path(sparse), path(daily))
        def run(o):
            return evaluate(bars,o,start,end,[],monthly=500,scenario="base",plan=plan)["strategy"]
        old, new = run(sparse), run(daily)
        self.assertEqual(old["flows"][0][:2], new["flows"][0][:2])
        self.assertNotEqual(old["summary"]["position_oz"], new["summary"]["position_oz"])
        self.assertNotEqual(old["summary"]["final"], new["summary"]["final"])
        self.assertGreater(len(new["trades"]), len(old["trades"]))
