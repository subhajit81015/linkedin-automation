"""Integration tests for PostgreSQL Alembic migrations, constraints, and readiness."""

from __future__ import annotations

import hashlib
import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from linkedin_scheduler.config import Settings, get_settings
from linkedin_scheduler.db.models import (
    AppUser,
    DeadLetterPost,
    LinkedInIntegration,
    Post,
    PublishAttempt,
)
from linkedin_scheduler.db.session import create_db_engine, create_session_factory
from linkedin_scheduler.main import create_app


def _test_db_url() -> str | None:
    return os.getenv("TEST_DATABASE_URL") or os.getenv("DATABASE_URL") or get_settings().database_url


@pytest.fixture(scope="module")
def pg_url() -> str:
    url = _test_db_url()
    if not url:
        pytest.skip("Set TEST_DATABASE_URL or DATABASE_URL to run PostgreSQL integration tests.")
    engine = create_db_engine(url)
    try:
        with engine.connect():
            pass
    except Exception as exc:  # pragma: no cover - environment dependent
        pytest.skip(f"PostgreSQL unavailable for integration tests: {exc}")
    finally:
        engine.dispose()
    return url


@pytest.fixture()
def migrated_session_factory(pg_url: str):
    cfg = Config("alembic.ini")
    cfg.attributes["database_url"] = pg_url
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")

    engine = create_db_engine(pg_url)
    factory = create_session_factory(engine)
    yield factory, engine
    engine.dispose()


def test_alembic_creates_expected_tables_and_readiness_ok(migrated_session_factory, pg_url: str) -> None:
    _, engine = migrated_session_factory
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert {
        "app_users",
        "linkedin_integrations",
        "posts",
        "publish_attempts",
        "dead_letter_posts",
        "alembic_version",
    }.issubset(tables)

    app = create_app(Settings(app_env="test", database_url=pg_url, _env_file=None))
    with TestClient(app) as client:
        resp = client.get("/api/v1/health/ready", headers={"Accept": "application/json"})
    assert resp.status_code == 200
    assert resp.json() == {"status": "ready", "database": "ok"}


def test_post_constraints_enforced_by_postgres(migrated_session_factory) -> None:
    factory, _ = migrated_session_factory
    now = datetime.now(timezone.utc)

    with factory() as session:
        user = AppUser()
        session.add(user)
        session.flush()

        integration = LinkedInIntegration(
            user_id=user.id,
            linkedin_member_urn="urn:li:person:test123",
            access_token_ciphertext="enc-token",
            access_token_expires_at=now + timedelta(days=30),
            granted_scopes=["w_member_social"],
            status="connected",
        )
        session.add(integration)
        session.commit()
        user_id = user.id
        integration_id = integration.id

    # Duplicate (user_id, idempotency_key) must fail
    with factory() as session:
        p1 = Post(
            user_id=user_id,
            integration_id=integration_id,
            content="First post",
            content_hash=hashlib.sha256(b"First post").hexdigest(),
            status="scheduled",
            scheduled_at=now + timedelta(minutes=5),
            idempotency_key="idem-1",
        )
        p2 = Post(
            user_id=user_id,
            integration_id=integration_id,
            content="Duplicate key post",
            content_hash=hashlib.sha256(b"Duplicate key post").hexdigest(),
            status="scheduled",
            scheduled_at=now + timedelta(minutes=5),
            idempotency_key="idem-1",
        )
        session.add_all([p1, p2])
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

    # Blank content must fail CHECK constraint
    with factory() as session:
        blank = Post(
            user_id=user_id,
            integration_id=integration_id,
            content="   ",
            content_hash=hashlib.sha256(b"   ").hexdigest(),
            status="scheduled",
            scheduled_at=now + timedelta(minutes=5),
            idempotency_key="idem-blank",
        )
        session.add(blank)
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

    # Invalid status and negative attempt_count must fail CHECK constraints
    with factory() as session:
        bad_status = Post(
            user_id=user_id,
            integration_id=integration_id,
            content="Valid",
            content_hash=hashlib.sha256(b"Valid").hexdigest(),
            status="not_a_status",
            scheduled_at=now + timedelta(minutes=5),
            idempotency_key="idem-bad-status",
        )
        session.add(bad_status)
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

    with factory() as session:
        neg_attempts = Post(
            user_id=user_id,
            integration_id=integration_id,
            content="Valid",
            content_hash=hashlib.sha256(b"Valid").hexdigest(),
            status="scheduled",
            scheduled_at=now + timedelta(minutes=5),
            attempt_count=-1,
            idempotency_key="idem-neg",
        )
        session.add(neg_attempts)
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()


def test_attempts_and_dead_letter_unique_constraints(migrated_session_factory) -> None:
    factory, _ = migrated_session_factory
    now = datetime.now(timezone.utc)

    with factory() as session:
        user = AppUser()
        session.add(user)
        session.flush()

        post = Post(
            user_id=user.id,
            content="Audit test",
            content_hash=hashlib.sha256(b"Audit test").hexdigest(),
            status="failed",
            scheduled_at=now + timedelta(minutes=2),
            idempotency_key=f"idem-{uuid.uuid4()}",
        )
        session.add(post)
        session.commit()
        post_id = post.id

    with factory() as session:
        a1 = PublishAttempt(
            post_id=post_id,
            attempt_number=1,
            started_at=now,
            finished_at=now,
            outcome="retryable_error",
            http_status=503,
        )
        a2 = PublishAttempt(
            post_id=post_id,
            attempt_number=1,
            started_at=now,
            finished_at=now,
            outcome="retryable_error",
            http_status=503,
        )
        session.add_all([a1, a2])
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

    with factory() as session:
        dl1 = DeadLetterPost(post_id=post_id, reason="exhausted")
        dl2 = DeadLetterPost(post_id=post_id, reason="duplicate")
        session.add_all([dl1, dl2])
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
