import sqlite3
import unittest
from datetime import date, datetime, timedelta, timezone
from lean.ciclo06 import qqq_forward as f


class PairedCalendar(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executescript(f.SCHEMA)
        days=[date(2026,1,1)+timedelta(days=i) for i in range(365)]
        self.px={s:{d:100.+(i*.01 if s=='QQQ' else 0.) for i,d in enumerate(days)} for s in f.SYMBOLS}

    def observe(self,day,receipt=None):
        for s in self.px:self.px[s].setdefault(day,110. if s=='QQQ' else 100.)
        now=receipt or datetime.combine(day,datetime.min.time(),timezone.utc)+timedelta(hours=22)
        return f.consume(self.db,self.px,now,now,{})

    def test_start_once_and_hold_quarterly_between_reviews(self):
        self.observe(date(2026,12,31))
        first=self.observe(f.START)
        self.assertEqual(first['accounts']['M|base|500']['target'],1)
        self.assertEqual(first['accounts']['Q|base|500']['paid'],10000.)
        self.assertEqual(self.observe(f.START)['state'],'awaiting_next_session')
        b=first['accounts']
        day=date(2027,2,1)
        for s in self.px:self.px[s][day]=100.
        f.mark(b,day,date(2027,1,29),0,self.px)
        self.assertEqual(b['M|base|500']['qty'],0.)
        self.assertEqual(b['Q|base|500']['target'],1)
        self.assertEqual(b['Q|base|500']['paid'],10500.)
        self.assertEqual(b['Q|base|0']['orders'],1)

    def test_after_open_anchor_is_rejected(self):
        self.observe(date(2026,12,31),datetime(2027,1,4,15,tzinfo=timezone.utc))
        self.assertEqual(self.observe(f.START)['state'],'suspended_no_prior_intention')

    def test_missing_session_cannot_be_backfilled(self):
        self.observe(date(2026,12,31))
        self.assertEqual(self.observe(date(2027,1,5))['state'],'suspended_missing_session')

    def test_stale_receipt_stops(self):
        self.observe(date(2026,12,31))
        self.assertEqual(self.observe(f.START,datetime(2027,1,7,22,tzinfo=timezone.utc))['state'],'suspended_stale')
