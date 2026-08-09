"""Initial tenant-scoped TugmaAI schema.

Revision ID: 20260809_0001
Revises:
Create Date: 2026-08-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "20260809_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def tenant_columns() -> list[sa.Column]:
    return [
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    ]


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "images",
        *tenant_columns(),
        sa.Column("external_id", sa.String(255), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("subject", sa.String(120)),
        sa.Column("category", sa.String(120)),
        sa.Column("caption", sa.Text()),
        sa.Column("confidence", sa.Float()),
        sa.Column("low_confidence", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("attributes", sa.JSON(), server_default="[]", nullable=False),
        sa.UniqueConstraint("tenant_id", "external_id", name="uq_images_tenant_external"),
    )
    op.create_index("ix_images_tenant_id", "images", ["tenant_id"])
    op.create_index("ix_images_tenant_category", "images", ["tenant_id", "category"])

    op.create_table(
        "tags",
        *tenant_columns(),
        sa.Column(
            "image_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("images.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(120), nullable=False),
        sa.UniqueConstraint("tenant_id", "image_id", "name", name="uq_tags_image_name"),
    )
    op.create_index("ix_tags_tenant_id", "tags", ["tenant_id"])
    op.create_index("ix_tags_image_id", "tags", ["image_id"])

    op.create_table(
        "embeddings",
        *tenant_columns(),
        sa.Column(
            "image_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("images.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("vector", Vector(768), nullable=False),
        sa.UniqueConstraint("tenant_id", "image_id", name="uq_embeddings_tenant_image"),
    )
    op.create_index("ix_embeddings_tenant_id", "embeddings", ["tenant_id"])
    op.create_index("ix_embeddings_image_id", "embeddings", ["image_id"])
    op.create_index(
        "ix_embeddings_vector_hnsw",
        "embeddings",
        ["vector"],
        postgresql_using="hnsw",
        postgresql_ops={"vector": "vector_cosine_ops"},
    )

    op.create_table(
        "posts",
        *tenant_columns(),
        sa.Column("expected_category", sa.String(120), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(768)),
    )
    op.create_index("ix_posts_tenant_id", "posts", ["tenant_id"])
    op.create_index("ix_posts_tenant_category", "posts", ["tenant_id", "expected_category"])

    op.create_table(
        "suggestions",
        *tenant_columns(),
        sa.Column(
            "post_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("posts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "image_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("images.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("status", sa.String(32), server_default="SUGGESTED", nullable=False),
        sa.Column("reason", sa.Text()),
        sa.UniqueConstraint(
            "tenant_id", "post_id", "image_id", name="uq_suggestions_post_image"
        ),
    )
    op.create_index("ix_suggestions_tenant_id", "suggestions", ["tenant_id"])
    op.create_index(
        "ix_suggestions_tenant_post_score",
        "suggestions",
        ["tenant_id", "post_id", "score"],
    )

    op.create_table(
        "approvals_rejections",
        *tenant_columns(),
        sa.Column(
            "post_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("posts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "image_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("images.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "suggestion_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("suggestions.id", ondelete="SET NULL"),
        ),
        sa.Column("decision", sa.String(32), nullable=False),
        sa.Column("reason", sa.Text()),
    )
    op.create_index(
        "ix_approvals_rejections_tenant_id", "approvals_rejections", ["tenant_id"]
    )
    op.create_index(
        "ix_decisions_tenant_post", "approvals_rejections", ["tenant_id", "post_id"]
    )

    op.create_table(
        "ai_cost_logs",
        *tenant_columns(),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("operation", sa.String(64), nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("input_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("output_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("cost_usd", sa.Float(), server_default="0", nullable=False),
    )
    op.create_index("ix_ai_cost_logs_tenant_id", "ai_cost_logs", ["tenant_id"])
    op.create_index(
        "ix_costs_tenant_created", "ai_cost_logs", ["tenant_id", "created_at"]
    )

    op.create_table(
        "jobs",
        *tenant_columns(),
        sa.Column("idempotency_key", sa.String(255), nullable=False),
        sa.Column("status", sa.String(32), server_default="PENDING", nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("progress", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default="5", nullable=False),
        sa.Column(
            "available_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("locked_at", sa.DateTime(timezone=True)),
        sa.Column("error", sa.Text()),
        sa.UniqueConstraint(
            "tenant_id", "idempotency_key", name="uq_jobs_tenant_idempotency"
        ),
    )
    op.create_index("ix_jobs_tenant_id", "jobs", ["tenant_id"])
    op.create_index(
        "ix_jobs_claim", "jobs", ["status", "available_at", "created_at"]
    )


def downgrade() -> None:
    op.drop_table("jobs")
    op.drop_table("ai_cost_logs")
    op.drop_table("approvals_rejections")
    op.drop_table("suggestions")
    op.drop_table("posts")
    op.drop_table("embeddings")
    op.drop_table("tags")
    op.drop_table("images")
