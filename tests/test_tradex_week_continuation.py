"""Market gaps are censored by default. Only diagnosed alternatives can resume the book."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from lean.annaly.quotes import DT
from lean.tradex_week.check import Tape
from lean.tradex_week.continuation import gap_exit, reading_events


class WeeklyContinuation(unittest.TestCase):
    def test_multiasset_tape_clips_every_symbol_to_same_millisecond(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("EURUSD", "GBPUSD", "XAUUSD"):
                folder = root / name
                folder.mkdir()
                np.array(
                    [(1, 1.0, 2.0), (7, 2.0, 3.0), (9, 3.0, 4.0)], dtype=DT
                ).tofile(folder / "2026-12-03.ticks")
            tape = Tape(root, 7)
            self.assertEqual(set(tape.times), {"EURUSD", "GBPUSD", "XAUUSD"})
            for times in tape.times.values():
                self.assertEqual(times.tolist(), [1, 7])

    def test_gap_exit_obeys_side_and_preserves_known_order_history(self):
        # Entries must be known before a gap is considered. Test the time and both bid/ask sides.
        q = np.array(
            [
                (1000, 100.0, 100.1),
                (60000, 100.2, 100.3),
                (140000, 100.4, 100.5),
                (141000, 103.0, 103.1),
            ],
            dtype=DT,
        )
        market = SimpleNamespace(asof=1000 + 28 * 3600000, interval=lambda *_: q)
        for side, quoted in [(1, 100.4), (-1, 100.5)]:
            s = {
                "known": 1000,
                "id": 1,
                "side": side,
                "lo": 99.0,
                "hi": 101.0,
                "style": "now",
                "edited": False,
                "symbol": "XAUUSD",
                "sl": 98.0 if side == 1 else 102.0,
                "targets": [102.0 if side == 1 else 98.0],
            }
            p = gap_exit(s, [], market, "instruction", "exit")
            self.assertEqual(p["entered"], 1000)
            self.assertEqual(p["uncertain_at"], 120000)
            self.assertEqual(p["account_exit"], {"at": 140000, "price": quoted})
            with_observed = gap_exit(s, [], market, "instruction", "observed")
            self.assertEqual(with_observed["status"], "tp1" if side == 1 else "sl")

    def test_bare_numeric_stop_is_future_gated_and_does_not_infer_a_short_form(self):
        roots = {("NINJA", 1): {"known": 1000, "symbol": "XAUUSD", "sl": 3647.0}}
        links = [{"room": "NINJA", "id": j, "radice": 1} for j in (2, 3, 4)]
        rows = []
        for seq, text in enumerate(["SL to 3643", "SL to 3649", "SL to 52"]):
            msg = dict(
                id=seq + 2,
                reply=1,
                post=True,
                forward=False,
                cross_reply=False,
                text=text,
            )
            rows.append(
                dict(
                    room="NINJA",
                    seq=seq,
                    received=f"1970-01-01T00:00:0{seq}+00:00",
                    payload=json.dumps(msg),
                )
            )
        updates, _ = reading_events(roots, rows, links, "full")
        self.assertEqual(
            [(a["at"], a["ops"]) for a in updates["NINJA", 1]],
            [(1000, [("stop", 3643.0)]), (2000, [("stop", 3649.0)])],
        )
        updates, _ = reading_events(roots, rows, links, "complete")
        self.assertEqual(updates["NINJA", 1][-1]["ops"], [("stop", 3652.0)])

    def test_two_digit_stop_and_size_use_only_linked_native_receipts(self):
        roots = {
            ("NINJA", 8): {"known": 0, "symbol": "XAUUSD", "sl": 3753.0},
            ("SNIPER", 31): {"known": 5000},
        }
        links = [
            dict(room="NINJA", id=10, radice=8),
            dict(room="SNIPER", id=29, radice=31),
        ]
        rows = []
        for seq, (room, ident, msg, reply) in enumerate(
            [
                ("NINJA", 10, "move SL to 51", 9),
                ("NINJA", 10, "move SL to 49", 9),
                ("SNIPER", 29, "metà size", None),
                ("SNIPER", 30, "metà size", None),
            ]
        ):
            body = dict(
                id=ident,
                reply=reply,
                post=True,
                forward=False,
                cross_reply=False,
                text=msg,
            )
            rows.append(
                dict(
                    room=room,
                    seq=seq,
                    received=f"1970-01-01T00:00:0{seq}+00:00",
                    payload=json.dumps(body),
                )
            )
        stops, size = reading_events(roots, rows, links)
        self.assertEqual(
            [(v["at"], v["ops"]) for v in stops[("NINJA", 8)]],
            [(1000, [("stop", 3751.0)]), (2000, [("stop", 3749.0)])],
        )
        self.assertEqual(size, {("SNIPER", 31): 3000})


if __name__ == "__main__":
    unittest.main()
