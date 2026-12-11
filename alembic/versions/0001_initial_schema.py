"""Initial PostgreSQL schema for LinkedIn scheduler.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-11 15:45:00+00:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "app_users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_app_users")),
    )

    op.create_table(
        "linkedin_integrations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("linkedin_member_urn", sa.String(length=255), nullable=False),
        sa.Column("access_token_ciphertext", sa.Text(), nullable=False),
        sa.Column("refresh_token_ciphertext", sa.Text(), nullable=True),
        sa.Column(
            "access_token_expires_at", sa.DateTime(timezone=True), nullable=False
        ),
        sa.Column(
            "refresh_token_expires_at", sa.DateTime(timezone=True), nullable=True
        ),
        sa.Column(
            "granted_scopes",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('connected', 'disconnected', 'reauth_required')",
            name=op.f("ck_linkedin_integrations_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_users.id"],
            name=op.f("fk_linkedin_integrations_user_id_app_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_linkedin_integrations")),
        sa.UniqueConstraint("user_id", name="uq_linkedin_integrations_user_id"),
    )

    op.create_table(
        "posts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("integration_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("linkedin_post_urn", sa.String(length=255), nullable=True),
        sa.Column("last_error_code", sa.String(length=64), nullable=True),
        sa.Column("last_error_message", sa.Text(), nullable=True),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "attempt_count >= 0",
            name=op.f("ck_posts_attempt_count_nonnegative"),
        ),
        sa.CheckConstraint(
            "length(btrim(content)) > 0",
            name=op.f("ck_posts_content_nonblank"),
        ),
        sa.CheckConstraint(
            "max_attempts >= 1",
            name=op.f("ck_posts_max_attempts_positive"),
        ),
        sa.CheckConstraint(
            "status IN ('scheduled', 'processing', 'retry_wait', 'published', 'failed', 'publish_unknown', 'cancelled')",
            name=op.f("ck_posts_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["integration_id"],
            ["linkedin_integrations.id"],
            name=op.f("fk_posts_integration_id_linkedin_integrations"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_users.id"],
            name=op.f("fk_posts_user_id_app_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_posts")),
        sa.UniqueConstraint(
            "user_id",
            "idempotency_key",
            name="uq_posts_user_idempotency_key",
        ),
    )
    op.create_index(
        "ix_posts_due_work",
        "posts",
        ["status", "next_attempt_at", "scheduled_at", "locked_until"],
        unique=False,
    )
    op.create_index(
        "ix_posts_user_created",
        "posts",
        ["user_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "publish_attempts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("post_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("linkedin_post_urn", sa.String(length=255), nullable=True),
        sa.Column("error_category", sa.String(length=64), nullable=True),
        sa.Column("sanitized_error", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "attempt_number >= 1",
            name=op.f("ck_publish_attempts_attempt_number_positive"),
        ),
        sa.CheckConstraint(
            "outcome IN ('success', 'retryable_error', 'permanent_error', 'ambiguous_error', 'lease_expired')",
            name=op.f("ck_publish_attempts_outcome_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["post_id"],
            ["posts.id"],
            name=op.f("fk_publish_attempts_post_id_posts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_publish_attempts")),
        sa.UniqueConstraint(
            "post_id",
            "attempt_number",
            name="uq_publish_attempts_post_attempt",
        ),
    )

    op.create_table(
        "dead_letter_posts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("post_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["post_id"],
            ["posts.id"],
            name=op.f("fk_dead_letter_posts_post_id_posts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_dead_letter_posts")),
        sa.UniqueConstraint("post_id", name="uq_dead_letter_posts_post_id"),
    )


def downgrade() -> None:
    op.drop_table("dead_letter_posts")
    op.drop_table("publish_attempts")
    op.drop_index("ix_posts_user_created", table_name="posts")
    op.drop_index("ix_posts_due_work", table_name="posts")
    op.drop_table("posts")
    op.drop_table("linkedin_integrations")
    op.drop_table("app_users")
