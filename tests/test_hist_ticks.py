from datetime import UTC, date, datetime
from io import BytesIO
from unittest import TestCase

from quant_monitor.hist_ticks import aggregate


class TickBars(TestCase):
    def test_paired_quotes_and_source_order(self):
        payload = (b"20261001 000000010,100.0,100.3,0\n"
                   b"20261001 000001000,99.9,100.2,0\n"
                   b"20261001 000001000,100.1,100.5,0\n"
                   b"20261001 000100000,99.0,98.7,0\n"
                   b"20261001 000200000,99.0,99.2,0\n")
        rows, _, ticks, excluded = aggregate(BytesIO(payload),"XAUUSD",date(2026,10,1),datetime(2026,11,1,12,tzinfo=UTC))
        self.assertEqual((len(rows),ticks,excluded),(2,5,1))
        row=rows[0]
        self.assertEqual(row[1],datetime(2026,10,1,5,tzinfo=UTC))
        self.assertEqual(tuple(map(str,row[2:])),("100.0","100.1","99.9","100.1","100.3","100.5","100.2","100.5"))

    def test_excludes_repeated_minute_blocks_and_partial_tail(self):
        payload=b"".join(s+b",1,2,0\n" for s in
            (b"20261001 000000000",b"20261001 000100000",b"20261001 000000001",b"20261001 000200000"))
        rows, _, _, excluded=aggregate(BytesIO(payload),"EURUSD",date(2026,10,1),datetime(2026,10,3,tzinfo=UTC))
        self.assertEqual([r[1].minute for r in rows],[1])
        self.assertEqual(excluded,2)

    def test_one_second_late_tick_across_minute_boundary(self):
        payload=(b"20261001 001059000,2,5,0\n"
                 b"20261001 001100000,2,3,0\n"
                 b"20261001 001059000,1,4,0\n"
                 b"20261001 001101000,3,4,0\n")
        rows,_,_,excluded=aggregate(BytesIO(payload),"EURUSD",date(2026,10,1),datetime(2026,11,3,tzinfo=UTC))
        self.assertEqual(excluded,0)
        self.assertEqual(tuple(map(int,rows[0][2:])),(2,2,1,1,5,5,4,4))
        self.assertEqual(tuple(map(int,rows[1][2:])),(2,3,2,3,3,4,3,4))
