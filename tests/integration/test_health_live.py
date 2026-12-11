"""Integration tests for the FastAPI liveness endpoint."""

from __future__ import annotations

from fastapi.testclient import TestClient

from linkedin_scheduler.config import Settings
from linkedin_scheduler.main import create_app


def test_health_live_returns_ok_without_db() -> None:
    app = create_app(Settings(app_env="test", _env_file=None))
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/health/live",
            headers={"Accept": "application/json"},
        )

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
