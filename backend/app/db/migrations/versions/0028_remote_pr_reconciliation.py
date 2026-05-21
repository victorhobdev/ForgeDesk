from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0028_remote_pr_reconciliation"
down_revision = "0027_remote_pr_status_sync"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "remote_pull_requests",
        sa.Column("reconciliation_status", sa.String(length=50), server_default="not_checked", nullable=False),
    )
    op.add_column("remote_pull_requests", sa.Column("reconciliation_snapshot", sa.JSON(), nullable=True))
    op.add_column("remote_pull_requests", sa.Column("reconciliation_checked_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("remote_pull_requests", sa.Column("reconciliation_remote_branch_exists", sa.Boolean(), nullable=True))
    op.add_column("remote_pull_requests", sa.Column("manual_resolution_note", sa.Text(), nullable=True))
    op.add_column("remote_pull_requests", sa.Column("manual_resolved_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("remote_pull_requests", sa.Column("manual_resolved_by", sa.String(length=255), nullable=True))
    op.create_check_constraint(
        "ck_remote_pull_requests_reconciliation_status",
        "remote_pull_requests",
        "reconciliation_status in ('not_checked', 'blocked', 'reconciled', 'remote_branch_absent', "
        "'remote_branch_residual', 'diverged', 'failed', 'manual_resolved')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_remote_pull_requests_reconciliation_status",
        "remote_pull_requests",
        type_="check",
    )
    op.drop_column("remote_pull_requests", "manual_resolved_by")
    op.drop_column("remote_pull_requests", "manual_resolved_at")
    op.drop_column("remote_pull_requests", "manual_resolution_note")
    op.drop_column("remote_pull_requests", "reconciliation_remote_branch_exists")
    op.drop_column("remote_pull_requests", "reconciliation_checked_at")
    op.drop_column("remote_pull_requests", "reconciliation_snapshot")
    op.drop_column("remote_pull_requests", "reconciliation_status")
