"""FastAPI application assembly. Domain endpoints live in ``routers/``."""
import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Ensure ``core`` and ``routers`` resolve when the app is launched from the repo root.
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.database import init_db
from core.errors import unexpected_error
from routers import a_grade, analysis, archive, backtest, market, news, notes, simulation, strategy_tools


@asynccontextmanager
async def lifespan(_app):
    """Initialize the local archive when the service starts, not on import."""
    init_db()
    yield


def create_app():
    """Build the ASGI app without touching the database."""
    app = FastAPI(lifespan=lifespan)
    app.add_exception_handler(Exception, unexpected_error)

    for module in (backtest, archive, market, news, analysis, strategy_tools, simulation, notes, a_grade):
        app.include_router(module.router)

    # 配置 CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # 允许所有来源，生产环境应限制
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
