"""Independent small-account examples for FX-01. All input bars here are synthetic."""
import unittest
from datetime import date, datetime, timezone

from lean.forex.engine import Bar, Quotes, decision_series, decisions, events, order_terms, simulate


def at(day, hour):
    return int(datetime.combine(day, datetime.min.time(), timezone.utc).timestamp()) + hour * 3600


def bar(t, bid, ask, *, close=None, spread=None, lag=0):
    last_bid = bid if close is None else close
    last_ask = last_bid + (ask-bid if spread is None else spread)
    sides = (bid, max(bid, last_bid), min(bid, last_bid), last_bid,
             ask, max(ask, last_ask), min(ask, last_ask), last_ask)
    return Bar(t, sides, t + lag, t + 3599)


class ForexEngineTest(unittest.TestCase):
    def test_usdjpy_profit_and_loss_uses_the_dealing_side_for_each_conversion(self):
        first, day = date(2020, 1, 6), date(2020, 1, 7)
        enter, leave = at(day, 8), at(day, 16)
        sessions = {first: (100., at(first, 21)), day: (100., at(day, 21))}
        signals = {"USDJPY": {enter: {"trend": 1}}}
        for close_bid in [151.00, 149.00]:
            with self.subTest(close_bid=close_bid):
                bars = {enter: bar(enter, 150.00, 150.02), leave: bar(leave, close_bid, close_bid+.02, lag=2)}
                quotes = {"USDJPY": Quotes(bars)}
                stream = events(quotes, signals, "trend", sessions)
                nav, stats, trace, legs, exposure, _ = simulate(quotes, stream, sessions, 0, (.15, 30, .04), collect=True)
                enter_price = 150.02 + .0015
                exit_price = close_bid - .0015
                yen = 3000 * (exit_price - enter_price)
                usd = yen / (close_bid + .02) if yen > 0 else yen / close_bid
                round_trip_fees = 2 * 3000 * 30/1e6
                self.assertEqual([row[4] for row in trace], [3000, -3000])
                self.assertAlmostEqual(trace[0][7], enter_price)
                self.assertAlmostEqual(trace[1][7], exit_price)
                self.assertAlmostEqual(nav[-1][1], 10000 + usd - round_trip_fees)
                self.assertAlmostEqual(legs["USDJPY"], usd - round_trip_fees)
                self.assertAlmostEqual(stats["commission"], round_trip_fees)
                self.assertEqual(stats["max_exit_delay_seconds"], 2)
                self.assertEqual(stats["ending_positions"], 0)

    def test_eurusd_short_commission_is_on_dollar_value_not_base_units(self):
        day = date(2020, 1, 6)
        fill, fee, notional, spread, slip = order_terms("EURUSD", -2000, bar(at(day, 8), 1.1999, 1.2001), (.5, 60, .10))
        self.assertAlmostEqual(notional, 2400)
        self.assertAlmostEqual(fee, .144)
        self.assertAlmostEqual(fill, 1.19985)
        self.assertAlmostEqual(spread, .20)
        self.assertAlmostEqual(slip, .10)

    def test_delayed_exit_triple_wednesday_roll_and_month_end_flow(self):
        first, entry, settle, newmonth = map(date.fromisoformat, ("2020-01-28","2020-01-29","2020-01-30","2020-02-03"))
        dates = [first, entry, settle, newmonth]
        sessions = {d: (100., at(d,21)) for d in dates}
        start, end = at(entry,8), at(settle,1)
        q = {"EURUSD": Quotes({start: bar(start,1,1), end: bar(end,1.01,1.01)})}
        signals = {"EURUSD": {start: {"trend":1}}}
        stream = events(q, signals, "trend", sessions)
        monthly, stats, trade, legs, _, _ = simulate(q, stream, sessions, 500, (0,0,.04), collect=True)
        lump, *_ = simulate(q, stream, sessions, 0, (0,0,.04))
        accrual = 3000 * .04 * 3/365
        self.assertAlmostEqual(stats["funding"], accrual)
        self.assertEqual(stats["rollovers"], 1)
        self.assertAlmostEqual(stats["max_exit_delay_seconds"], 9*3600)
        self.assertAlmostEqual(legs["EURUSD"], 30-accrual)
        self.assertEqual([row[2] for row in monthly], [0,0,0,500])
        self.assertAlmostEqual(monthly[-1][1], 10530-accrual)
        twr = 1.
        for (_, prev_usd, _), (_, end_usd, contribution) in zip(monthly, monthly[1:]):
            twr *= (end_usd-contribution)/prev_usd
        self.assertAlmostEqual(twr, lump[-1][1]/10000)
        unpaid_wed_close = 10000  # 21:00 UTC equity mark, rollover 22:00 UTC on standard time.
        self.assertAlmostEqual(monthly[1][1], unpaid_wed_close)

    def test_before_current_first_tick_marks_previous_close(self):
        day = date(2020, 1, 6)
        now = at(day, 8)
        q = Quotes({now-3600: bar(now-3600, 1.0, 1.01, close=1.1),
                    now: bar(now, 1.2, 1.22, close=7.1, lag=2)})
        self.assertAlmostEqual(q.sides_at(now+1)[0], 1.1)
        self.assertEqual(q.sides_at(now+2), (1.2, 1.22))
        self.assertAlmostEqual(q.sides_at(now+3600)[0], 7.1)

    def test_h4_prior_twenty_bars_only_and_prefix_invariance(self):
        day = date(2020, 1, 14)
        target = at(day, 8)
        bars = {t: bar(t, 1., 1.) for t in range(target-192*3600,target,3600)}
        last_hour = target-3600
        bars[last_hour] = bar(last_hour, 1., 1., close=1.01)
        prior = decision_series(Quotes(bars), 4)
        self.assertEqual(prior[target]["breakout"], 1)
        self.assertEqual(prior[target]["trend"], 1)
        future = dict(bars)
        for i in range(48):
            t = target+i*3600
            future[t] = bar(t, 7.5+i, 7.5+i)
        whole = decision_series(Quotes(future), 4)
        self.assertEqual(prior, {t:r for t,r in whole.items() if t<=target})
        # Removing one of the four hours ending at 08 invalidates that signal.
        del future[target-2*3600]
        self.assertNotIn(target, decision_series(Quotes(future), 4))

    def test_later_quotes_and_fills_do_not_rewrite_prior_account_or_positions(self):
        dates = [date(2020, 1, d) for d in (6, 7, 8)]
        first, holding, exit_day = dates
        all_sessions = {d: (100., at(d, 21)) for d in dates}
        opening, closing = at(holding, 8), at(exit_day, 8)
        prefix_bars = {opening: bar(opening, 1., 1.)}
        full_bars = {**prefix_bars, closing: bar(closing, 2., 2.)}
        signals = {"EURUSD": {opening: {"trend": -1}}}

        def run(bars, sessions):
            quotes = {"EURUSD": Quotes(bars)}
            stream = events(quotes, signals, "trend", sessions)
            return simulate(quotes, stream, sessions, 0, (0., 0., 0.), collect=True)

        shorter = run(prefix_bars, dict(list(all_sessions.items())[:2]))
        longer = run(full_bars, all_sessions)
        self.assertEqual(shorter[0], longer[0][:2])
        self.assertEqual(shorter[2], longer[2][:1])
        self.assertEqual(shorter[1]["ending_positions"], 1)
        self.assertEqual(longer[1]["ending_positions"], 0)
        self.assertEqual(shorter[2][0][4], -3000)
        self.assertEqual(longer[0][-1][1], 7000.)

    def test_relative_strength_ranks_foreign_currency_against_dollar(self):
        # Yen gained the most, GBP lost the most, EUR stayed flat.
        rows = {p: {10: {"relative_strength":r}} for p,r in
                (("EURUSD",0.), ("GBPUSD",-.01), ("USDJPY",-.02))}
        self.assertEqual(decisions(rows, 10, "relative_strength"), {"GBPUSD":-1,"USDJPY":-1})
        rows["EURUSD"][10]["relative_strength"] = -.01
        self.assertEqual(decisions(rows,10,"relative_strength"), {})


if __name__ == "__main__":
    unittest.main()
