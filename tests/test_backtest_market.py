"""Market preparation guards: warmup, windowing and no-lookahead inputs."""
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
from core.backtest_market import InsufficientMarketHistory, prepare_market, warmup_start


def price_frame(periods=300, end='2026-05-29'):
    index = pd.bdate_range(end=end, periods=periods)
    return pd.DataFrame({'Open': 1.0, 'High': 1.0, 'Low': 1.0, 'Close': 1.0,
                         'Volume': 1.0, 'OpenInterest': 0.0}, index=index)


class PrepareMarketTests(unittest.TestCase):
    def prepare(self, fetch, **overrides):
        args = dict(symbol='JM0', period='daily', market_type='futures', data_provider='tqsdk',
                    data_source='main', start_date='2026-05-29', end_date='2026-05-29',
                    start=pd.Timestamp('2026-05-29'), end=pd.Timestamp('2026-05-29'),
                    contract_info=None, params={}, required_bars=145)
        args.update(overrides)
        return prepare_market(fetch, **args)

    def test_warmup_start_and_required_bars_are_forwarded_to_the_loader(self):
        calls = []

        def fetch(**kwargs):
            calls.append(kwargs)
            return price_frame()

        prepared = self.prepare(fetch)
        self.assertEqual(calls[0]['start_date'],
                         warmup_start(pd.Timestamp('2026-05-29'), 'daily', {}, 145))
        self.assertEqual(calls[0]['required_start_date'], '2026-05-29')
        self.assertEqual(prepared.bars.index[-1], pd.Timestamp('2026-05-29'))
        self.assertIsNone(prepared.warning)

    def test_required_bars_shortfall_is_an_insufficient_history_error(self):
        with self.assertRaises(InsufficientMarketHistory):
            self.prepare(lambda **kwargs: price_frame(100), required_bars=200)

    def test_end_date_window_is_inclusive(self):
        prepared = self.prepare(lambda **kwargs: price_frame(), start=None, start_date=None,
                                end=pd.Timestamp('2026-05-15'), end_date='2026-05-15',
                                required_bars=None)
        self.assertEqual(prepared.bars.index[-1], pd.Timestamp('2026-05-15'))

    def test_duplicate_or_missing_timestamps_are_rejected(self):
        frame = price_frame(50)
        duplicated = pd.concat([frame, frame.iloc[[-1]]])
        with self.assertRaisesRegex(ValueError, '时间缺失或重复'):
            self.prepare(lambda **kwargs: duplicated, required_bars=None)

    def test_as_of_and_history_start_must_still_exist(self):
        for overrides in ({'as_of': '2026-05-30'}, {'history_start': '2026-05-30'}):
            with self.assertRaises(ValueError):
                self.prepare(lambda **kwargs: price_frame(50), required_bars=None, **overrides)

    def test_empty_frames_report_missing_market_data(self):
        with self.assertRaisesRegex(ValueError, '未找到该品种的数据'):
            self.prepare(lambda **kwargs: price_frame(0), required_bars=None)


if __name__ == '__main__':
    unittest.main()
