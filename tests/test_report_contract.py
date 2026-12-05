import unittest

from server.core.report_contract import (
    SPECIAL_RESULT_KEYS, STANDARD_METRIC_KEYS, STANDARD_RESULT_KEYS,
    ResultContractError, validate_special_result, validate_standard_result,
)


class ReportContractTests(unittest.TestCase):
    def test_standard_result_requires_top_level_and_metric_keys(self):
        report = {key: {} for key in STANDARD_RESULT_KEYS}
        report['metrics'] = {key: 0 for key in STANDARD_METRIC_KEYS}
        self.assertIs(validate_standard_result(report), report)

    def test_missing_standard_field_names_the_field(self):
        report = {key: {} for key in STANDARD_RESULT_KEYS if key != 'equity_curve'}
        report['metrics'] = {key: 0 for key in STANDARD_METRIC_KEYS}
        with self.assertRaises(ResultContractError) as raised:
            validate_standard_result(report)
        self.assertIn('equity_curve', str(raised.exception))

        report['equity_curve'] = []
        report['metrics'] = {key: 0 for key in STANDARD_METRIC_KEYS if key != 'max_drawdown'}
        with self.assertRaises(ResultContractError) as raised:
            validate_standard_result(report)
        self.assertIn('max_drawdown', str(raised.exception))

    def test_special_result_requires_summary_and_core_fields(self):
        report = {key: {} for key in SPECIAL_RESULT_KEYS}
        report['summary'] = {'wins': 1, 'losses': 2, 'win_rate_pct': 33.3}
        self.assertIs(validate_special_result(report), report)

        report['summary'] = {'wins': 1}
        with self.assertRaises(ResultContractError) as raised:
            validate_special_result(report)
        self.assertIn('win_rate_pct', str(raised.exception))


if __name__ == '__main__':
    unittest.main()
