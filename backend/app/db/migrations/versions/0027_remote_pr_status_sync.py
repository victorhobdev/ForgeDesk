from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0027_remote_pr_status_sync"
down_revision = "0026_remote_pr_creation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("remote_pull_requests", sa.Column("pr_remote_state", sa.String(length=50), nullable=True))
    op.add_column(
        "remote_pull_requests",
        sa.Column("pr_merged", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column("remote_pull_requests", sa.Column("pr_review_status", sa.String(length=50), nullable=True))
    op.add_column("remote_pull_requests", sa.Column("pr_checks_status", sa.String(length=50), nullable=True))
    op.add_column("remote_pull_requests", sa.Column("pr_status_snapshot", sa.JSON(), nullable=True))
    op.add_column("remote_pull_requests", sa.Column("pr_status_checked_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("remote_pull_requests", "pr_status_checked_at")
    op.drop_column("remote_pull_requests", "pr_status_snapshot")
    op.drop_column("remote_pull_requests", "pr_checks_status")
    op.drop_column("remote_pull_requests", "pr_review_status")
    op.drop_column("remote_pull_requests", "pr_merged")
    op.drop_column("remote_pull_requests", "pr_remote_state")
