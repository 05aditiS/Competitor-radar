"""Add business profiles and local LLM scoring.

Revision ID: 0003_business_profile_llm
Revises: 0002_change_detection
Create Date: 2026-12-06
"""

from typing import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003_business_profile_llm"
down_revision: str | None = "0002_change_detection"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    llm_status = postgresql.ENUM(
        "pending", "done", "failed", "skipped", name="llm_status", create_type=False
    )
    llm_status.create(op.get_bind(), checkfirst=True)
    op.add_column("changes", sa.Column("summary", sa.Text(), nullable=True))
    op.add_column("changes", sa.Column("impact_score", sa.Integer(), nullable=True))
    op.add_column("changes", sa.Column("impact_justification", sa.Text(), nullable=True))
    op.add_column("changes", sa.Column("recommended_action", sa.Text(), nullable=True))
    op.add_column(
        "changes",
        sa.Column("detector_category", postgresql.ENUM(name="change_category", create_type=False)),
    )
    op.add_column(
        "changes",
        sa.Column(
            "llm_status",
            llm_status,
            server_default="pending",
            nullable=False,
        ),
    )
    op.add_column("changes", sa.Column("llm_error", sa.Text(), nullable=True))
    op.add_column(
        "changes",
        sa.Column("llm_attempts", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column("changes", sa.Column("llm_model", sa.String(length=128), nullable=True))
    op.add_column(
        "changes", sa.Column("enriched_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.execute("UPDATE changes SET detector_category = category")
    op.execute("UPDATE changes SET llm_status = 'skipped' WHERE is_meaningful = false")
    op.create_index(op.f("ix_changes_llm_status"), "changes", ["llm_status"], unique=False)

    op.create_table(
        "business_profiles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("company_name", sa.String(length=255), server_default="", nullable=False),
        sa.Column("product", sa.Text(), server_default="", nullable=False),
        sa.Column("customers", sa.Text(), server_default="", nullable=False),
        sa.Column("price_point", sa.String(length=255), server_default="", nullable=False),
        sa.Column("differentiators", sa.Text(), server_default="", nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("id = 1", name="ck_business_profiles_singleton_id"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "competitor_theses",
        sa.Column("competitor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("headline", sa.String(length=255), nullable=False),
        sa.Column("narrative", sa.Text(), nullable=False),
        sa.Column("recommended_focus", sa.Text(), nullable=False),
        sa.Column("change_count", sa.Integer(), nullable=False),
        sa.Column(
            "generated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("llm_model", sa.String(length=128), nullable=False),
        sa.ForeignKeyConstraint(["competitor_id"], ["competitors.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("competitor_id"),
    )


def downgrade() -> None:
    op.drop_table("competitor_theses")
    op.drop_table("business_profiles")
    op.drop_index(op.f("ix_changes_llm_status"), table_name="changes")
    op.execute("UPDATE changes SET category = detector_category")
    for column in (
        "enriched_at",
        "llm_model",
        "llm_attempts",
        "llm_error",
        "llm_status",
        "detector_category",
        "recommended_action",
        "impact_justification",
        "impact_score",
        "summary",
    ):
        op.drop_column("changes", column)
    postgresql.ENUM(name="llm_status").drop(op.get_bind(), checkfirst=True)
