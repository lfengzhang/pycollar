"""Archive upgrades must survive legacy rows with unreadable payloads."""
import json
import sys
import unittest
from pathlib import Path

from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
from core.migrations import upgrade_database, schema_version


VALID_PAYLOAD = {
    'symbol': 'JM0', 'data_provider': 'tqsdk', 'data_source': 'main',
    'start_date': '2026-01-01', 'current_time': '2026-01-05 09:00:00',
    'initial_cash': 100000, 'balance': 101000, 'multiplier': 60,
    'position': None, 'orders': [{'action': '平多', 'pnl': 1000}],
}


def seed_archive(engine):
    with engine.begin() as connection:
        connection.execute(text('CREATE TABLE backtest_records (id INTEGER PRIMARY KEY, symbol TEXT)'))
        connection.execute(text(
            'CREATE TABLE simulation_records (id TEXT PRIMARY KEY, created_at DATETIME, '
            'updated_at DATETIME, revision INTEGER, payload JSON NOT NULL)'))
        connection.execute(text("INSERT INTO simulation_records VALUES ('good', NULL, NULL, 1, :payload)"),
                           {'payload': json.dumps(VALID_PAYLOAD)})
        connection.execute(text("INSERT INTO simulation_records VALUES ('corrupt', NULL, NULL, 1, :payload)"),
                           {'payload': '{not json'})
        connection.execute(text("INSERT INTO simulation_records VALUES ('incomplete', NULL, NULL, 1, :payload)"),
                           {'payload': '{}'})


class SimulationBackfillTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite:///:memory:')

    def tearDown(self):
        self.engine.dispose()

    def test_unreadable_payloads_are_skipped_without_blocking_the_upgrade(self):
        seed_archive(self.engine)
        with self.assertLogs('core.migrations', level='WARNING') as captured:
            self.assertEqual(upgrade_database(self.engine), 2)
        self.assertEqual(len(captured.records), 2)
        with self.engine.connect() as connection:
            rows = dict(connection.execute(text('SELECT id, summary FROM simulation_records')).all())
        self.assertIsNotNone(rows['good'])
        self.assertIn('JM0', rows['good'])
        self.assertIsNone(rows['corrupt'])
        self.assertIsNone(rows['incomplete'])

    def test_upgrade_stays_idempotent_after_a_skipped_row(self):
        seed_archive(self.engine)
        with self.assertLogs('core.migrations', level='WARNING'):
            upgrade_database(self.engine)
        self.assertEqual(upgrade_database(self.engine), 2)
        with self.engine.connect() as connection:
            self.assertEqual(schema_version(connection), 2)
            self.assertEqual(connection.execute(text('SELECT COUNT(*) FROM schema_migrations')).scalar_one(), 2)


if __name__ == '__main__':
    unittest.main()
