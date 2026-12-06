"""Add embeddings and detected changes.

Revision ID: 0002_change_detection
Revises: 0001_initial
Create Date: 2026-12-06
"""

from typing import Sequence

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0002_change_detection"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("page_snapshots", sa.Column("embedding", Vector(384), nullable=True))
    op.add_column(
        "page_snapshots",
        sa.Column("structured", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    category_type = postgresql.ENUM(
        "pricing",
        "product",
        "hiring",
        "messaging",
        "leadership",
        "other",
        name="change_category",
        create_type=False,
    )
    category_type.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "changes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("competitor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("from_snapshot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("to_snapshot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("similarity", sa.Float(), nullable=False),
        sa.Column("is_meaningful", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column(
            "signals",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("category", category_type, nullable=True),
        sa.Column("structured_diff", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("added_text", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.Column("removed_text", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.Column("is_read", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.ForeignKeyConstraint(["competitor_id"], ["competitors.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["from_snapshot_id"], ["page_snapshots.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["to_snapshot_id"], ["page_snapshots.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_changes_competitor_id"), "changes", ["competitor_id"], unique=False)
    op.create_index(op.f("ix_changes_detected_at"), "changes", ["detected_at"], unique=False)
    op.create_index(op.f("ix_changes_is_meaningful"), "changes", ["is_meaningful"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_changes_is_meaningful"), table_name="changes")
    op.drop_index(op.f("ix_changes_detected_at"), table_name="changes")
    op.drop_index(op.f("ix_changes_competitor_id"), table_name="changes")
    op.drop_table("changes")
    postgresql.ENUM(name="change_category").drop(op.get_bind(), checkfirst=True)
    op.drop_column("page_snapshots", "structured")
    op.drop_column("page_snapshots", "embedding")
