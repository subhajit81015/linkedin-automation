"""ORM models for users, LinkedIn integrations, posts, attempts, and dead-letter tracking."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from linkedin_scheduler.db.base import Base

INTEGRATION_STATUSES: tuple[str, ...] = ("connected", "disconnected", "reauth_required")
POST_STATUSES: tuple[str, ...] = (
    "scheduled",
    "processing",
    "retry_wait",
    "published",
    "failed",
    "publish_unknown",
    "cancelled",
)
ATTEMPT_OUTCOMES: tuple[str, ...] = (
    "success",
    "retryable_error",
    "permanent_error",
    "ambiguous_error",
    "lease_expired",
)


def _sql_in_list(values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{item}'" for item in values)
    return f"({quoted})"


class AppUser(Base):
    """Application user owning LinkedIn integrations and scheduled posts."""

    __tablename__ = "app_users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    integrations: Mapped[list["LinkedInIntegration"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    posts: Mapped[list["Post"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class LinkedInIntegration(Base):
    """Encrypted LinkedIn OAuth integration tied to a verified member URN."""

    __tablename__ = "linkedin_integrations"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_linkedin_integrations_user_id"),
        CheckConstraint(
            f"status IN {_sql_in_list(INTEGRATION_STATUSES)}",
            name="status_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("app_users.id", ondelete="CASCADE"),
        nullable=False,
    )
    linkedin_member_urn: Mapped[str] = mapped_column(String(255), nullable=False)
    access_token_ciphertext: Mapped[str] = mapped_column(Text, nullable=False)
    refresh_token_ciphertext: Mapped[str | None] = mapped_column(Text, nullable=True)
    access_token_expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    refresh_token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    granted_scopes: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="connected"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user: Mapped["AppUser"] = relationship(back_populates="integrations")
    posts: Mapped[list["Post"]] = relationship(back_populates="integration")


class Post(Base):
    """Durable scheduled post record claimed and published by the worker."""

    __tablename__ = "posts"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "idempotency_key", name="uq_posts_user_idempotency_key"
        ),
        CheckConstraint(
            f"status IN {_sql_in_list(POST_STATUSES)}",
            name="status_valid",
        ),
        CheckConstraint("attempt_count >= 0", name="attempt_count_nonnegative"),
        CheckConstraint("max_attempts >= 1", name="max_attempts_positive"),
        CheckConstraint("length(btrim(content)) > 0", name="content_nonblank"),
        Index(
            "ix_posts_due_work",
            "status",
            "next_attempt_at",
            "scheduled_at",
            "locked_until",
        ),
        Index("ix_posts_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("app_users.id", ondelete="CASCADE"),
        nullable=False,
    )
    integration_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("linkedin_integrations.id", ondelete="SET NULL"),
        nullable=True,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="scheduled"
    )
    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    next_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    linkedin_post_urn: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    locked_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    user: Mapped["AppUser"] = relationship(back_populates="posts")
    integration: Mapped["LinkedInIntegration | None"] = relationship(
        back_populates="posts"
    )
    attempts: Mapped[list["PublishAttempt"]] = relationship(
        back_populates="post",
        cascade="all, delete-orphan",
        order_by="PublishAttempt.attempt_number",
    )
    dead_letter: Mapped["DeadLetterPost | None"] = relationship(
        back_populates="post",
        cascade="all, delete-orphan",
        uselist=False,
    )


class PublishAttempt(Base):
    """Audit record for each publish attempt made by the worker."""

    __tablename__ = "publish_attempts"
    __table_args__ = (
        UniqueConstraint(
            "post_id", "attempt_number", name="uq_publish_attempts_post_attempt"
        ),
        CheckConstraint("attempt_number >= 1", name="attempt_number_positive"),
        CheckConstraint(
            f"outcome IN {_sql_in_list(ATTEMPT_OUTCOMES)}",
            name="outcome_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("posts.id", ondelete="CASCADE"),
        nullable=False,
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    linkedin_post_urn: Mapped[str | None] = mapped_column(String(255), nullable=True)
    error_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    post: Mapped["Post"] = relationship(back_populates="attempts")


class DeadLetterPost(Base):
    """Pointer record for posts requiring operator inspection or reconciliation."""

    __tablename__ = "dead_letter_posts"
    __table_args__ = (UniqueConstraint("post_id", name="uq_dead_letter_posts_post_id"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    post_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("posts.id", ondelete="CASCADE"),
        nullable=False,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolution: Mapped[str | None] = mapped_column(Text, nullable=True)

    post: Mapped["Post"] = relationship(back_populates="dead_letter")
