"""FastAPI application factory."""

from __future__ import annotations

from fastapi import FastAPI

from linkedin_scheduler.api.v1.router import api_v1_router
from linkedin_scheduler.config import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()

    application = FastAPI(
        title=cfg.app_name,
        version="0.1.0",
        docs_url=f"{cfg.api_v1_prefix}/docs",
        openapi_url=f"{cfg.api_v1_prefix}/openapi.json",
    )
    application.state.settings = cfg
    application.include_router(api_v1_router, prefix=cfg.api_v1_prefix)
    return application


app = create_app()
