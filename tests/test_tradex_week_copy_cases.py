import unittest

import numpy as np

from lean.tradex_week.claims import TICK
from lean.tradex_week.copy_cases import replay


class CopyCasesTest(unittest.TestCase):
    def test_partial_closes_profitable_layer_while_first_is_underwater(self):
        def version(second, lo=None, hi=None, sl=None, tp=()):
            return {
                "received": f"1970-01-01T00:00:{second:02d}+00:00",
                "levels": {"side": "buy", "lo": lo, "hi": hi, "sl": sl, "tp": list(tp)},
            }

        idea = {
            "versions": [
                version(1),
                version(2, 94, 100, 92, [105, 110]),
                version(9, 94, 100, 92, [105, 110, 125]),
            ],
            "updates": [
                {
                    "received": "1970-01-01T00:00:04+00:00",
                    "text": "Close partials set BE",
                }
            ],
        }
        tape = np.array(
            [
                (1000, 99.8, 100),
                (2000, 99.8, 100),
                (3000, 96.8, 97),
                (4000, 98.5, 98.7),
                (5000, 105, 105.2),
                (6000, 110, 110.2),
            ],
            dtype=TICK,
        )
        spec = {
            "commission_separate": 0,
            "market_slip_usd_per_ounce": 0,
            "fixed_ounces_per_leg": 1,
            "cash_assumed": 1000,
            "margin_fraction": 0.05,
            "max_quote_gap_seconds": 30,
        }
        result = replay(idea, tape, 0, spec, 12000)
        self.assertEqual(result["status"], "flat")
        self.assertEqual(
            [(e["leg"], e["price"]) for e in result["events"] if "pnl" in e],
            [("middle", 98.5), ("first", 110)],
        )
        self.assertEqual(result["realized"], 11.5)
        self.assertEqual(result["floating_at_quote"], 0)


if __name__ == "__main__":
    unittest.main()
