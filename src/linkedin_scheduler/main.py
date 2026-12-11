"""FastAPI application factory with database lifecycle."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from linkedin_scheduler.api.v1.router import api_v1_router
from linkedin_scheduler.config import Settings, get_settings
from linkedin_scheduler.db.session import create_db_engine, create_session_factory


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        engine = create_db_engine(cfg.database_url)
        application.state.engine = engine
        application.state.session_factory = create_session_factory(engine)
        try:
            yield
        finally:
            engine.dispose()

    application = FastAPI(
        title=cfg.app_name,
        version="0.1.0",
        docs_url=f"{cfg.api_v1_prefix}/docs",
        openapi_url=f"{cfg.api_v1_prefix}/openapi.json",
        lifespan=lifespan,
    )
    application.state.settings = cfg
    application.include_router(api_v1_router, prefix=cfg.api_v1_prefix)
    return application


app = create_app()
