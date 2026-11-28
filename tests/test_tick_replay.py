import hashlib
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal as D
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from quant_monitor.tick_replay import build_reader, make_index, replay


class TickReplay(unittest.TestCase):
    def setUp(self):
        self.date=datetime(2026,11,2,12,0,4,tzinfo=UTC)
        self.minute=int(self.date.timestamp())//60
        self.signal={"published":self.date, "edited":None,"side":"SELL","entry_low":100,
                     "entry_high":101,"stop":102,"target":98}

    def prices(self,rows):
        return [(sec,round(bid*10**6),round(ask*10**6)) for sec,bid,ask in rows]

    def test_confirm_exact_entry_after_known_second_and_exit_side(self):
        self.signal["edited"]=self.date+timedelta(seconds=4)
        ticks=self.prices([(8000,100,100.5),(8500,97.5,98),(9000,101,101.5),
                           (12000,97.9,98.1),(13000,97.5,97.9)])
        self.assertEqual(replay(self.signal,{self.minute:ticks}.get),("tp1_first",(D(3),D(3))))

    def test_multiple_entry_quotes_bound_return_on_later_exit(self):
        entries = [(8000,100,100.2),(8000,101,101.2)]
        ticks = self.prices(entries + [(8100,97,98)])
        self.assertEqual(replay(self.signal,{self.minute:ticks}.get),("tp1_first",(D(1),D(3))))
        ticks = self.prices(entries + [(8100,102,103),(8100,103,104)])
        self.assertEqual(replay(self.signal,{self.minute:ticks}.get),("sl_first",(D(-3),D("-1.5"))))

    def test_balance_changes_only_on_resolved_exit(self):
        self.signal["symbol"] = "XAUUSD"
        trades = []
        ticks = self.prices([(8000,100,100.2),(8000,101,101.2),(8100,97,98)])
        replay(self.signal, {self.minute:ticks}.get, trades=trades)
        replay(self.signal, {}.get, trades=trades)
        self.assertEqual(trades, [
            dict(symbol="XAUUSD", entered_ms=self.minute*60000+8000, closed_ms=self.minute*60000+8100,
                 reason="tp1_first", edited=False, r_low="1", r_high="3")])

    def test_ties_and_whitelisted_minutes(self):
        ticks=self.prices([(8000,100,100.2),(8000,101,101.2),(8000,97,98)])
        self.assertEqual(replay(self.signal,{self.minute:ticks}.get)[0],"ambiguous_event_timestamp")
        ticks=self.prices([(5000,100,100.2),(8000,97,98),(8000,102,103)])
        self.assertEqual(replay(self.signal,{self.minute:ticks}.get)[0],"ambiguous_event_timestamp")
        ticks=self.prices([(5000,100,100.2)])
        self.assertEqual(replay(self.signal,{self.minute:ticks}.get)[0],"gap_after_entry")

    def test_stop_gap_and_time_exit(self):
        ticks=self.prices([(5000,100,100.2),(9000,102,104)])
        self.assertEqual(replay(self.signal,{self.minute:ticks}.get),("sl_first",(D(-2),D(-2))))
        self.signal.update(side="BUY",entry_low=100,entry_high=101,stop=98,target=102)
        data={self.minute:self.prices([(5000,99,100),(56000,100,101)]),
              self.minute+1:self.prices([(4000,101,101.5),(5200,102,103)])}
        self.assertEqual(replay(self.signal,data.get,1),("time_exit",(D("1"),D("1"))))
        # Without a quote at or after the scheduled exit, the prior mark is not a fill.
        no_fill={**data,self.minute+1:self.prices([(4000,101,101.5)])}
        self.assertEqual(replay(self.signal,no_fill.get,1)[0],"stale_at_horizon")
        data[self.minute+1]=self.prices([(59000,102,103)])
        data[self.minute]=self.prices([(5000,99,100)])
        self.assertEqual(replay(self.signal,data.get,2)[0],"gap_after_entry")

    def test_archive_integrity_delayed_rows_and_same_timestamp_pairs(self):
        csv=(b"20261102 070059000,100.000000,100.500000,0\n"
             b"20261102 070100000,101.000000,101.500000,0\n"
             b"20261102 070058000,99.000000,99.500000,0\n"
             b"20261102 070059000,100.000000,100.800000,0\n")
        with TemporaryDirectory() as folder:
            root=Path(folder)
            archive=root/"market.zip"
            target=root/"index.sqlite"
            with ZipFile(archive,"w") as z:
                z.writestr("DAT_ASCII_XAUUSD_T_202611.csv",csv)
            with self.assertRaises(ValueError):
                make_index(archive,"XAUUSD",date(2026,11,1),"a"*64,target)
            self.assertFalse(target.exists())
            make_index(archive,"XAUUSD",date(2026,11,1),hashlib.sha256(csv).hexdigest(),target)
            with closing(sqlite3.connect(target)) as con:
                read=build_reader({self.minute},[(self.minute,self.minute+1,con)])
                self.assertEqual(read(self.minute),self.prices([(58000,99,99.5),
                                 (59000,100,100.5),(59000,100,100.8)]))
                self.assertIsNone(read(self.minute+1))
