"""Health check endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

from linkedin_scheduler.db.session import check_db_readiness

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
def health_live() -> dict[str, str]:
    """Process liveness probe; does not require database connectivity."""
    return {"status": "ok"}


@router.get("/ready")
def health_ready(request: Request) -> JSONResponse:
    """Database readiness probe; returns 503 when PostgreSQL is unavailable."""
    session_factory = getattr(request.app.state, "session_factory", None)
    if session_factory is not None and check_db_readiness(session_factory):
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "ready", "database": "ok"},
        )
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"status": "not_ready", "database": "unavailable"},
    )
