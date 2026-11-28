from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from lean.research import ROOMS, archive_rows, walk


class Research(unittest.TestCase):
    def test_archive_uses_last_observable_version_and_ignores_outcome(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for room in ROOMS:
                signals = []
                if room == "NINJA":
                    signals.append(dict(id=12, t="2026-11-01T11:00:00+01:00",
                                        ed="2026-11-01T15:20:00+01:00",
                                        sym="XAUUSD", side="BUY", lo=1800, hi=1804,
                                        sl=1790, tp1=1810, replyflags=["TP1"], future="winner"))
                (folder / f"{room}.json").write_text(json.dumps({
                    "name": room, "cutoff": "2026-12-01T00:00:00Z", "signals": signals}))
            rows, _ = archive_rows(folder)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["known_at"], "2026-11-01T14:20:00+00:00")
            self.assertTrue(rows[0]["edited"])
            self.assertNotIn("replyflags", rows[0])
            self.assertNotIn("future", rows[0])

    def test_walk_forward_uses_training_only_and_embargo(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            quotes = base / "data/cfd/oanda/minute/xauusd"
            quotes.mkdir(parents=True)
            for day in [2, 3, 4, 5, 6, 9, 10, 11, 12, 13]:
                (quotes / f"202611{day:02}_quote.zip").touch()
            args = SimpleNamespace(
                start=date(2026, 11, 6), end=date(2026, 11, 13), data=base/"data",
                output=base/"runs", embargo=1, train_days=3, test_days=4,
                min_trades=2, candidates="1/2,1/3")
            def trial(data, destination, first, last, params):
                score = 3.0 if params[1] == 2 else 1.0
                # The higher score has insufficient supporting trades.
                n = 1 if params[1] == 2 else 2
                return dict(fast=params[0], slow=params[1], start=str(first),
                            end=str(last), metrics={"sharpe": score, "trades": n})
            with patch("lean.research.evaluate", side_effect=trial) as run:
                walk(args)
            self.assertEqual(run.call_count, 3)
            self.assertEqual([call.args[2:4] for call in run.call_args_list],
                             [(date(2026, 11, 6), date(2026, 11, 8))] * 2 +
                             [(date(2026, 11, 10), date(2026, 11, 13))])
            book = json.loads((args.output/"walk-forward.json").read_text())
            self.assertEqual(book["status"], "completed")
            self.assertEqual(book["folds"][0]["test"]["slow"], 3)
