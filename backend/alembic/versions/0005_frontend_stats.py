"""Track the most recent pipeline run."""

from typing import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0005_frontend_stats"
down_revision: str | None = "0004_crm_digest_auth"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "app_state",
        sa.Column("last_pipeline_run_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("app_state", "last_pipeline_run_at")
