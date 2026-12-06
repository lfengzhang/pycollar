"""Warmup span must always cover a strategy's declared bar requirement."""
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
from core.backtest_market import warmup_start

START = '2026-06-01'
START_TS = pd.Timestamp(START)


def days_before(days):
    return (pd.Timestamp(START) - pd.Timedelta(days=days)).strftime('%Y-%m-%d')


class WarmupStartTests(unittest.TestCase):
    def test_default_spans_match_the_period_floor(self):
        self.assertEqual(warmup_start(START_TS, 'daily', {}), days_before(432))
        self.assertEqual(warmup_start(START_TS, '60', {}), days_before(150))
        self.assertEqual(warmup_start(START_TS, 'weekly', {}), days_before(150 * 7))

    def test_slow_period_still_expands_history(self):
        self.assertEqual(warmup_start(START_TS, 'daily', {'slow_period': 300}), days_before(900))

    def test_required_bars_can_extend_the_window(self):
        self.assertEqual(warmup_start(START_TS, 'daily', {}, required_bars=5000), days_before(10000))
        self.assertEqual(warmup_start(START_TS, 'weekly', {}, required_bars=500), days_before(3500))
        # 10k 60-minute bars: ~225 trading minutes/day, ~7 calendar days per 5 sessions.
        self.assertEqual(warmup_start(START_TS, '60', {}, required_bars=10000), days_before(3741))

    def test_required_bars_never_shrinks_the_existing_window(self):
        for period in ('daily', '60', 'weekly'):
            baseline = warmup_start(START_TS, period, {})
            with_small = warmup_start(START_TS, period, {}, required_bars=1)
            self.assertEqual(baseline, with_small)

    def test_missing_start_date_stays_empty(self):
        self.assertIsNone(warmup_start(None, 'daily', {}, required_bars=100))


if __name__ == '__main__':
    unittest.main()
