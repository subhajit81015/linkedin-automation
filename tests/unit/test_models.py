"""Unit tests for SQLAlchemy models, constraints metadata, and DB readiness 503."""

from __future__ import annotations

from fastapi.testclient import TestClient

from linkedin_scheduler.config import Settings
from linkedin_scheduler.db.base import Base
from linkedin_scheduler.db.models import (
    ATTEMPT_OUTCOMES,
    INTEGRATION_STATUSES,
    POST_STATUSES,
    AppUser,
    DeadLetterPost,
    LinkedInIntegration,
    Post,
    PublishAttempt,
)
from linkedin_scheduler.main import create_app


def test_expected_tables_registered_in_metadata() -> None:
    expected = {
        "app_users",
        "linkedin_integrations",
        "posts",
        "publish_attempts",
        "dead_letter_posts",
    }
    assert expected.issubset(set(Base.metadata.tables.keys()))


def test_posts_constraints_and_indexes_present() -> None:
    table = Post.__table__
    constraint_names = {c.name for c in table.constraints if c.name}
    index_names = {idx.name for idx in table.indexes if idx.name}

    assert "uq_posts_user_idempotency_key" in constraint_names
    assert "ix_posts_due_work" in index_names
    assert "ix_posts_user_created" in index_names

    check_sql = " ".join(
        str(c.sqltext) for c in table.constraints if hasattr(c, "sqltext")
    )
    assert "attempt_count >= 0" in check_sql
    assert "max_attempts >= 1" in check_sql
    for status_name in POST_STATUSES:
        assert status_name in check_sql


def test_integration_and_attempt_enums_defined() -> None:
    assert "connected" in INTEGRATION_STATUSES
    assert "retryable_error" in ATTEMPT_OUTCOMES
    assert AppUser.__tablename__ == "app_users"
    assert LinkedInIntegration.__tablename__ == "linkedin_integrations"
    assert PublishAttempt.__tablename__ == "publish_attempts"
    assert DeadLetterPost.__tablename__ == "dead_letter_posts"


def test_health_ready_returns_503_when_db_unreachable() -> None:
    # Point to an unused local port with short connect timeout so readiness fails fast.
    cfg = Settings(
        app_env="test",
        database_url="postgresql+psycopg://postgres:postgres@127.0.0.1:59999/unavailable?connect_timeout=1",
        _env_file=None,
    )
    app = create_app(cfg)
    with TestClient(app) as client:
        response = client.get(
            "/api/v1/health/ready",
            headers={"Accept": "application/json"},
        )

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "database": "unavailable"}
