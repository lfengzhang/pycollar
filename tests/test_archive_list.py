"""The legacy summary list must stay bounded on large archives."""
import sys
import unittest
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
from core.database import Base, BacktestRecord
from routers import archive


class ArchiveListLimitTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite:///:memory:')
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        for index in range(3):
            self.db.add(BacktestRecord(symbol=f'S{index}', detail_data={}))
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_default_lists_every_summary(self):
        self.assertEqual([row['symbol'] for row in archive.list_backtests(self.db)], ['S2', 'S1', 'S0'])

    def test_limit_caps_rows_and_keeps_newest_first(self):
        self.assertEqual([row['symbol'] for row in archive.list_backtests(self.db, limit=2)], ['S2', 'S1'])

    def test_summaries_still_exclude_heavy_json(self):
        rows = archive.list_backtests(self.db)
        self.assertTrue(all('detail_data' not in row for row in rows))
        self.assertTrue(all('strategy_params' not in row for row in rows))


if __name__ == '__main__':
    unittest.main()
