"""A-Grade request defaults and batch contract stay usable on every platform."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
from core.constants import MAX_BATCH_TASKS
from routers import a_grade, backtest


class AGradeDefaultProviderTests(unittest.TestCase):
    def test_default_provider_follows_platform_support(self):
        with patch.object(a_grade, 'GM_SUPPORTED', True):
            self.assertEqual(a_grade.AGradeBacktestRequest(symbol='JM0').data_provider, 'gm')
        with patch.object(a_grade, 'GM_SUPPORTED', False):
            self.assertEqual(a_grade.AGradeBacktestRequest(symbol='JM0').data_provider, 'tqsdk')

    def test_explicit_provider_still_wins(self):
        request = a_grade.AGradeBacktestRequest(symbol='JM0', data_provider='tdx')
        self.assertEqual(request.data_provider, 'tdx')


class BatchLimitTests(unittest.TestCase):
    def test_batch_request_accepts_the_shared_limit(self):
        request = backtest.BacktestBatchRequest(tasks=[{}] * MAX_BATCH_TASKS)
        self.assertEqual(len(request.tasks), MAX_BATCH_TASKS)

    def test_batch_request_rejects_more_than_the_shared_limit(self):
        with self.assertRaises(ValidationError):
            backtest.BacktestBatchRequest(tasks=[{}] * (MAX_BATCH_TASKS + 1))


if __name__ == '__main__':
    unittest.main()
