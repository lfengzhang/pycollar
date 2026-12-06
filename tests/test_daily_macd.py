"""Daily MACD must only use daily bars whose close was already observable."""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
from core.daily_macd import align_daily_macd, seeded_ema


def daily_frame(periods=60, end='2026-01-30'):
    index = pd.bdate_range(end=end, periods=periods)
    return pd.DataFrame({'Close': np.linspace(100, 120, periods)}, index=index)


def hourly_frame():
    index = pd.DatetimeIndex(['2026-01-29 09:00', '2026-01-30 15:00'])
    bars = pd.DataFrame({'Close': [110.0, 111.0]}, index=index)
    bars.attrs['data_info'] = {'provider': 'tqsdk'}
    return bars


class SeededEmaTests(unittest.TestCase):
    def test_seed_starts_at_the_period_th_observation(self):
        series = pd.Series([np.nan, np.nan, 1.0, 2.0, 3.0, 4.0])
        result = seeded_ema(series, 3)
        self.assertEqual(result.first_valid_index(), 4)
        self.assertEqual(result.loc[4], 2.0)

    def test_too_short_series_stays_empty(self):
        self.assertTrue(seeded_ema(pd.Series([1.0, 2.0]), 3).isna().all())


class AlignmentTests(unittest.TestCase):
    def test_morning_bar_uses_previous_close_and_afternoon_bar_uses_today(self):
        result = align_daily_macd(hourly_frame(), daily_frame(), '60', 'futures', data_provider='tqsdk')
        self.assertEqual(list(result['daily_macd_date']), ['2026-01-28', '2026-01-30'])
        self.assertTrue(result['daily_dea'].notna().all())

    def test_no_bar_uses_a_close_that_was_not_available_yet(self):
        result = align_daily_macd(hourly_frame(), daily_frame(), '60', 'futures', data_provider='tqsdk')
        for label, closed_on in zip(result.index, result['daily_macd_date']):
            available = pd.Timestamp(closed_on) + pd.Timedelta(hours=15, minutes=15)
            self.assertLessEqual(available, label + pd.Timedelta(hours=1))

    def test_insufficient_daily_history_is_rejected(self):
        with self.assertRaisesRegex(ValueError, '预热不足'):
            align_daily_macd(hourly_frame(), daily_frame(periods=20), '60', 'futures', data_provider='tqsdk')

    def test_duplicate_daily_dates_are_rejected(self):
        daily = daily_frame()
        daily = pd.concat([daily.iloc[:-1], daily.iloc[[-1]], daily.iloc[[-1]]])
        with self.assertRaisesRegex(ValueError, '重复'):
            align_daily_macd(hourly_frame(), daily, '60', 'futures', data_provider='tqsdk')

    def test_missing_close_or_bad_prices_are_rejected(self):
        with self.assertRaisesRegex(ValueError, '日线行情'):
            align_daily_macd(hourly_frame(), pd.DataFrame({'Open': [1.0]}, index=daily_frame().index[:1]), '60')
        bad = daily_frame()
        bad.loc[bad.index[-1], 'Close'] = 0
        with self.assertRaisesRegex(ValueError, '无效收盘价'):
            align_daily_macd(hourly_frame(), bad, '60', 'futures', data_provider='tqsdk')

    def test_history_start_must_exist_in_the_daily_window(self):
        with self.assertRaisesRegex(ValueError, '历史起点'):
            align_daily_macd(hourly_frame(), daily_frame(), '60', 'futures',
                             history_start='2026-01-24', data_provider='tqsdk')


if __name__ == '__main__':
    unittest.main()
