"""Bars are only observable at their real completion time (AGENTS constraint 4)."""
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
from core.bar_clock import BAR_END, bar_ends, beijing_index, daily_available_at, labels_bar_end, trading_days


def frame(index, **extra):
    data = {'Close': [1.0] * len(index), **extra}
    return pd.DataFrame(data, index=pd.DatetimeIndex(index))


class DailyBoundaryTests(unittest.TestCase):
    def test_futures_close_at_1515_and_stocks_at_1500(self):
        days = pd.DatetimeIndex(['2026-12-04 09:31'])
        self.assertEqual(daily_available_at(days, 'futures')[0], pd.Timestamp('2026-12-04 15:15'))
        self.assertEqual(daily_available_at(days, 'stock')[0], pd.Timestamp('2026-12-04 15:00'))

    def test_daily_bars_are_labelled_by_their_close_not_midnight(self):
        ends = bar_ends(frame(['2026-12-04']), 'daily', 'tqsdk')
        self.assertEqual(ends[0], pd.Timestamp('2026-12-04 15:15'))

    def test_minute_bars_add_the_period_unless_provider_stamps_the_end(self):
        bars = frame(['2026-12-04 10:00', '2026-12-04 11:00'])
        self.assertEqual(list(bar_ends(bars, '60', 'tqsdk')),
                         [pd.Timestamp('2026-12-04 11:00'), pd.Timestamp('2026-12-04 12:00')])
        # AkShare minute labels already point at the bar end.
        self.assertEqual(list(bar_ends(bars, '60', 'akshare')),
                         [pd.Timestamp('2026-12-04 10:00'), pd.Timestamp('2026-12-04 11:00')])
        self.assertTrue(labels_bar_end('5', 'akshare'))
        self.assertFalse(labels_bar_end('5', 'tqsdk'))
        self.assertFalse(labels_bar_end('daily', 'akshare'))

    def test_recorded_end_wins_and_invalid_ends_are_rejected(self):
        bars = frame(['2026-12-04 10:00'], **{BAR_END: pd.DatetimeIndex(['2026-12-04 10:59:59'])})
        self.assertEqual(bar_ends(bars, '60', 'tqsdk')[0], pd.Timestamp('2026-12-04 10:59:59'))
        broken = frame(['2026-12-04 10:00'], **{BAR_END: pd.DatetimeIndex(['2026-12-04 09:59:59'])})
        with self.assertRaises(ValueError):
            bar_ends(broken, '60', 'tqsdk')

    def test_timezone_conversion_is_beijing(self):
        converted = beijing_index(pd.DatetimeIndex(['2026-12-04T02:00:00Z']))
        self.assertEqual(converted[0], pd.Timestamp('2026-12-04 10:00'))


class TradingDayTests(unittest.TestCase):
    def test_night_session_belongs_to_the_next_observed_session(self):
        labels = pd.DatetimeIndex(['2026-12-04 21:30', '2026-12-05 01:30', '2026-12-07 09:00'])
        calendar = pd.DatetimeIndex(['2026-12-04', '2026-12-07'])
        days = trading_days(labels, calendar, 'futures')
        self.assertEqual(list(days), [pd.Timestamp('2026-12-07')] * 3)

    def test_stock_labels_keep_their_calendar_day(self):
        labels = pd.DatetimeIndex(['2026-12-04 21:30'])
        self.assertEqual(trading_days(labels, market_type='stock')[0], pd.Timestamp('2026-12-04'))


if __name__ == '__main__':
    unittest.main()
