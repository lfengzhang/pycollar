"""The browser strategy registry and the importable classes must not drift."""
import re
import sys
import unittest
from pathlib import Path

import backtrader as bt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'server'))
from core import strategy
from core.optimizer import OPTIMIZABLE_STRATEGIES

# Frontend option sources: labels are Chinese, only the values end in Strategy.
FRONTEND_FILES = (
    ROOT / 'web/src/constants/index.js',
    ROOT / 'web/src/utils/ma144ExitStrategies.js',
    ROOT / 'web/src/utils/tomorrowStrategy.js',
)
STRATEGY_VALUE = re.compile(r"'([A-Za-z][A-Za-z0-9_]*Strategy)'")


def backend_strategy_names():
    return {
        name for name, value in vars(strategy).items()
        if isinstance(value, type) and issubclass(value, bt.Strategy)
        and name not in ('BaseStrategy', '_FusionBaseStrategy') and not name.startswith('_')
    }


def frontend_strategy_names():
    names = set()
    for path in FRONTEND_FILES:
        names.update(STRATEGY_VALUE.findall(path.read_text(encoding='utf-8')))
    return names


class StrategyRegistryTests(unittest.TestCase):
    def test_backend_and_frontend_register_the_same_strategies(self):
        backend = backend_strategy_names()
        frontend = frontend_strategy_names()
        self.assertEqual(sorted(frontend - backend), [], '前端注册了后端不存在的策略')
        self.assertEqual(sorted(backend - frontend), [], '后端策略没有前端注册入口')

    def test_tail_imports_are_always_available(self):
        # These used to be guarded by ``except ImportError: pass``; a broken
        # import must fail loudly instead of hiding strategies at runtime.
        for name in ('MA5MA55CrossoverStrategy', 'MA20MA60CrossoverStrategy',
                     'FusionS1Strategy', 'FusionS1BEStrategy', 'FusionS1WinStrategy', 'FusionS2Strategy'):
            self.assertTrue(hasattr(strategy, name), name)

    def test_optimizable_names_exist(self):
        self.assertLessEqual(OPTIMIZABLE_STRATEGIES, backend_strategy_names())


if __name__ == '__main__':
    unittest.main()
