import os
import unittest

from server.core import gm_provider


class GmPlatformTests(unittest.TestCase):
    def test_status_exposes_platform_support(self):
        status = gm_provider.provider_status()
        self.assertEqual(status['supported'], os.name == 'nt')
        if not status['supported']:
            self.assertFalse(status['installed'])

    @unittest.skipIf(os.name == 'nt', 'Windows 允许尝试连接掘金')
    def test_non_windows_requests_explain_the_limit(self):
        calls = (
            lambda: gm_provider.fetch_gm_data('JM0'),
            lambda: gm_provider.fetch_gm_quote('JM0'),
            lambda: gm_provider.fetch_gm_contracts('JM0'),
            lambda: gm_provider.run_worker({'action': 'quote'}),
        )
        for call in calls:
            with self.assertRaises(ValueError) as raised:
                call()
            self.assertIn('Windows', str(raised.exception))


if __name__ == '__main__':
    unittest.main()
