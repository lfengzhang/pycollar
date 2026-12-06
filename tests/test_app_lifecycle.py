"""The archive schema is created on service startup, not when the app is imported."""
import asyncio
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
from server import main


class AppLifecycleTests(unittest.TestCase):
    def test_building_the_app_does_not_touch_the_database(self):
        with patch.object(main, 'init_db') as init_db:
            app = main.create_app()
        init_db.assert_not_called()
        self.assertIsNot(app, main.app)

    def test_startup_initializes_the_database_once(self):
        with patch.object(main, 'init_db') as init_db:
            app = main.create_app()

            async def run_startup():
                async with main.lifespan(app):
                    pass

            asyncio.run(run_startup())
        init_db.assert_called_once_with()

    def test_module_app_still_mounts_every_router(self):
        # FastAPI 0.162 wraps included routers lazily; the count guards against
        # an empty include list rather than the concrete path list.
        self.assertGreater(len(main.app.router.routes), 4)


if __name__ == '__main__':
    unittest.main()
