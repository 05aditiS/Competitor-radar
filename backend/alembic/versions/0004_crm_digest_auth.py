"""Add CRM synchronization and digest state.

Revision ID: 0004_crm_digest_auth
Revises: 0003_business_profile_llm
Create Date: 2026-12-06
"""

from typing import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0004_crm_digest_auth"
down_revision: str | None = "0003_business_profile_llm"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    crm_status = postgresql.ENUM(
        "pending", "synced", "failed", "skipped",
        name="crm_status",
        create_type=False,
    )
    crm_status.create(op.get_bind(), checkfirst=True)
    op.add_column("changes", sa.Column("crm_status", crm_status, server_default="pending", nullable=False))
    op.add_column("changes", sa.Column("crm_page_id", sa.String(length=128), nullable=True))
    op.add_column("changes", sa.Column("crm_error", sa.Text(), nullable=True))
    op.add_column("changes", sa.Column("crm_attempts", sa.Integer(), server_default="0", nullable=False))
    op.add_column("changes", sa.Column("crm_synced_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index(op.f("ix_changes_crm_status"), "changes", ["crm_status"], unique=False)

    op.create_table(
        "app_state",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("last_digest_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_digest_count", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint("id = 1", name="ck_app_state_singleton_id"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("app_state")
    op.drop_index(op.f("ix_changes_crm_status"), table_name="changes")
    for column in (
        "crm_synced_at",
        "crm_attempts",
        "crm_error",
        "crm_page_id",
        "crm_status",
    ):
        op.drop_column("changes", column)
    postgresql.ENUM(name="crm_status").drop(op.get_bind(), checkfirst=True)
