"""Result fields each backtest engine promises to API consumers.

The Backtrader engine reports account metrics under ``metrics``. The
event-driven engines (A-Grade and Keep Simple v2.0) report R-based results under
``summary``. Charts, archives and the React pages read these keys directly, so
a missing key must fail loudly during tests instead of silently rendering
blanks.
"""

STANDARD_RESULT_KEYS = frozenset({
    'status', 'strategy_info', 'execution_info', 'data_info', 'position_state',
    'equity_curve', 'kline_data', 'trades', 'metrics', 'logs',
})

STANDARD_METRIC_KEYS = frozenset({
    'calculation_version', 'initial_cash', 'final_value', 'net_profit', 'return_rate',
    'sharpe_ratio', 'max_drawdown', 'total_trades', 'win_rate',
    'won_trades', 'lost_trades', 'flat_trades',
    'accounting_model', 'contract_multiplier', 'slippage_rate',
    'one_hand_net_profit', 'one_hand_profit_pct', 'one_hand_return_basis',
})

SPECIAL_RESULT_KEYS = frozenset({
    'symbol', 'params', 'data_info', 'summary', 'trades', 'equity_curve',
})

SPECIAL_SUMMARY_KEYS = frozenset({'wins', 'losses', 'win_rate_pct'})


class ResultContractError(ValueError):
    """Raised when an engine result no longer satisfies the frontend contract."""


def _require(report, keys, label):
    missing = sorted(set(keys) - set(report))
    if missing:
        raise ResultContractError(f'{label} 缺少字段: {", ".join(missing)}')


def validate_standard_result(report):
    """Validate a Backtrader engine result and return it unchanged."""
    _require(report, STANDARD_RESULT_KEYS, '回测结果')
    _require(report['metrics'], STANDARD_METRIC_KEYS, '回测指标')
    return report


def validate_special_result(report):
    """Validate an A-Grade / Keep Simple result and return it unchanged."""
    _require(report, SPECIAL_RESULT_KEYS, '事件驱动回测结果')
    _require(report['summary'], SPECIAL_SUMMARY_KEYS, '事件驱动回测摘要')
    return report
