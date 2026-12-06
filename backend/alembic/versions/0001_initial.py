"""Create competitors and page snapshots.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-06
"""

from typing import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    competitor_status = postgresql.ENUM(
        "active", "paused", "error", name="competitor_status", create_type=False
    )
    competitor_status.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "competitors",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("url", sa.String(length=2048), nullable=False),
        sa.Column("css_selector", sa.String(length=512), nullable=True),
        sa.Column(
            "status",
            competitor_status,
            server_default="active",
            nullable=False,
        ),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("url"),
    )
    op.create_table(
        "page_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("competitor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scraped_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("clean_text", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("char_count", sa.Integer(), nullable=False),
        sa.Column("http_status", sa.Integer(), nullable=False),
        sa.Column("extraction_method", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["competitor_id"], ["competitors.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_page_snapshots_competitor_id"),
        "page_snapshots",
        ["competitor_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_page_snapshots_scraped_at"),
        "page_snapshots",
        ["scraped_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_page_snapshots_scraped_at"), table_name="page_snapshots")
    op.drop_index(op.f("ix_page_snapshots_competitor_id"), table_name="page_snapshots")
    op.drop_table("page_snapshots")
    op.drop_table("competitors")
    postgresql.ENUM(name="competitor_status").drop(op.get_bind(), checkfirst=True)
