"""Versioned, additive SQLite migrations for existing local archives."""
import json
import logging
from sqlalchemy import inspect, text

logger = logging.getLogger(__name__)

LATEST_VERSION = 2


def schema_version(connection):
    if 'schema_migrations' not in inspect(connection).get_table_names():
        return 0
    return connection.execute(text('SELECT COALESCE(MAX(version), 0) FROM schema_migrations')).scalar_one()


def upgrade_database(engine):
    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        version = schema_version(connection)
        if version > LATEST_VERSION:
            raise RuntimeError('数据库版本高于当前程序，请升级程序后再启动')
        if version == LATEST_VERSION:
            return version
        names = {column['name'] for column in inspect(connection).get_columns('backtest_records')}
        # Fixed SQL statements only; identifiers never come from a request.
        if 'strategy_name' not in names:
            connection.execute(text("ALTER TABLE backtest_records ADD COLUMN strategy_name VARCHAR DEFAULT 'TrendFollowingStrategy'"))
        if 'detail_data' not in names:
            connection.execute(text('ALTER TABLE backtest_records ADD COLUMN detail_data JSON'))
        connection.execute(text('CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY)'))
        connection.execute(text('INSERT OR IGNORE INTO schema_migrations (version) VALUES (1)'))
        if inspect(connection).has_table('simulation_records'):
            from .simulation_history import snapshot_summary
            columns = inspect(connection).get_columns('simulation_records')
            if not any(column['name'] == 'summary' for column in columns):
                connection.exec_driver_sql('ALTER TABLE simulation_records ADD COLUMN summary JSON')
            # One unreadable payload must not block startup. Remember the ids so
            # the retry loop always terminates instead of selecting them again.
            skipped = set()
            while True:
                rows = connection.exec_driver_sql(
                    'SELECT id, payload FROM simulation_records WHERE summary IS NULL LIMIT 100').all()
                pending = [(key, payload) for key, payload in rows if key not in skipped]
                if not pending:
                    break
                summaries = []
                for key, payload in pending:
                    try:
                        summaries.append((json.dumps(snapshot_summary(json.loads(payload))), key))
                    except Exception:
                        skipped.add(key)
                        logger.warning('Simulation summary backfill skipped record %s', key, exc_info=True)
                if not summaries:
                    continue
                connection.exec_driver_sql('UPDATE simulation_records SET summary=? WHERE id=?', summaries)
        connection.execute(text('INSERT OR IGNORE INTO schema_migrations (version) VALUES (2)'))
        return LATEST_VERSION
