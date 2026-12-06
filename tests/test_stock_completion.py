"""Stock bars must not include the session that is still running."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
from core import data_loader


def price_frame(dates):
    frame = pd.DataFrame({
        'Open': [100.0] * len(dates),
        'High': [101.0] * len(dates),
        'Low': [99.0] * len(dates),
        'Close': [100.5] * len(dates),
        'Volume': [1000.0] * len(dates),
        'OpenInterest': [0.0] * len(dates),
    }, index=pd.DatetimeIndex(dates))
    return frame


class CompletedBarsTests(unittest.TestCase):
    def test_daily_bar_is_visible_only_after_stock_close(self):
        frame = price_frame(['2026-12-03', '2026-12-04', '2026-12-05'])
        before = data_loader.completed_bars(frame, 'daily', 'akshare', 'stock',
                                            now=pd.Timestamp('2026-12-05 09:58'))
        after = data_loader.completed_bars(frame, 'daily', 'akshare', 'stock',
                                           now=pd.Timestamp('2026-12-05 15:00'))
        self.assertEqual(len(before), 2)
        self.assertEqual(len(after), 3)

    def test_minute_bars_stamped_at_end_drop_future_labels(self):
        frame = price_frame(['2026-12-05 10:00', '2026-12-05 10:05', '2026-12-05 10:10'])
        kept = data_loader.completed_bars(frame, '5', 'akshare', 'stock',
                                          now=pd.Timestamp('2026-12-05 10:07'))
        self.assertEqual(list(kept.index), [
            pd.Timestamp('2026-12-05 10:00'), pd.Timestamp('2026-12-05 10:05')])

    def test_monthly_bar_is_kept_only_at_month_end_close(self):
        frame = price_frame(['2026-11-30', '2026-12-31'])
        before = data_loader.completed_bars(frame, 'monthly', 'akshare', 'stock',
                                            now=pd.Timestamp('2026-12-31 14:59'))
        after = data_loader.completed_bars(frame, 'monthly', 'akshare', 'stock',
                                           now=pd.Timestamp('2026-12-31 15:00'))
        self.assertEqual(len(before), 1)
        self.assertEqual(len(after), 2)

    def test_empty_frame_is_returned_unchanged(self):
        self.assertTrue(data_loader.completed_bars(price_frame([]), 'daily', 'akshare', 'stock').empty)
        self.assertIsNone(data_loader.completed_bars(None, 'daily', 'akshare', 'stock'))


class StockFetchTests(unittest.TestCase):
    @staticmethod
    def raw_daily_frame():
        return pd.DataFrame({
            '日期': ['2026-12-03', '2026-12-04', '2026-12-05'],
            '开盘': [1.0, 1.0, 1.0], '最高': [1.0, 1.0, 1.0], '最低': [1.0, 1.0, 1.0],
            '收盘': [1.0, 1.0, 1.0], '成交量': [1.0, 1.0, 1.0],
        })

    def fetch(self, now):
        with patch.object(data_loader.ak, 'stock_zh_a_hist', return_value=self.raw_daily_frame()), \
                patch.object(data_loader, 'beijing_now', return_value=now):
            return data_loader.fetch_stock_data('sh600000', 'daily')

    def test_running_daily_bar_is_removed_from_the_backtest_frame(self):
        result = self.fetch(pd.Timestamp('2026-12-05 10:00'))
        self.assertEqual(len(result), 2)
        self.assertNotIn(pd.Timestamp('2026-12-05'), result.index)

    def test_finished_session_is_complete_after_close(self):
        result = self.fetch(pd.Timestamp('2026-12-05 15:00'))
        self.assertEqual(len(result), 3)
        self.assertIn(pd.Timestamp('2026-12-05'), result.index)

    def test_nothing_finished_reports_a_clear_error(self):
        with patch.object(data_loader.ak, 'stock_zh_a_hist', return_value=self.raw_daily_frame()), \
                patch.object(data_loader, 'beijing_now', return_value=pd.Timestamp('2026-12-03 09:30')):
            with self.assertRaisesRegex(ValueError, '尚未完成'):
                data_loader.fetch_stock_data('sh600000', 'daily')


if __name__ == '__main__':
    unittest.main()


class StockFailureTests(unittest.TestCase):
    def test_upstream_failure_surfaces_a_clear_error(self):
        with patch.object(data_loader.ak, 'stock_zh_a_hist', side_effect=RuntimeError('boom')), \
                patch.object(data_loader.ak, 'stock_zh_a_daily', side_effect=RuntimeError('boom')), \
                self.assertLogs('core.data_loader', level='ERROR'):
            with self.assertRaisesRegex(ValueError, '获取股票数据失败'):
                data_loader.fetch_stock_data('sh600000', 'daily')
