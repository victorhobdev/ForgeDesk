from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0024_remote_pr_read_only_validation"
down_revision = "0023_remote_pull_requests"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_remote_pull_requests_no_remote_credential_validation",
        "remote_pull_requests",
        type_="check",
    )
    op.drop_constraint(
        "ck_remote_pull_requests_no_remote_permission_validation",
        "remote_pull_requests",
        type_="check",
    )
    op.add_column(
        "remote_pull_requests",
        sa.Column("target_branch_validated_remotely", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "remote_pull_requests",
        sa.Column("source_branch_conflict_checked", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column("remote_pull_requests", sa.Column("remote_validation_scope", sa.String(length=50), nullable=True))
    op.add_column(
        "remote_pull_requests",
        sa.Column("remote_validation_status", sa.String(length=50), server_default="not_checked", nullable=False),
    )
    op.add_column("remote_pull_requests", sa.Column("remote_validation_snapshot", sa.JSON(), nullable=True))
    op.add_column(
        "remote_pull_requests",
        sa.Column("remote_validation_checked_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("remote_pull_requests", "remote_validation_checked_at")
    op.drop_column("remote_pull_requests", "remote_validation_snapshot")
    op.drop_column("remote_pull_requests", "remote_validation_status")
    op.drop_column("remote_pull_requests", "remote_validation_scope")
    op.drop_column("remote_pull_requests", "source_branch_conflict_checked")
    op.drop_column("remote_pull_requests", "target_branch_validated_remotely")
    op.create_check_constraint(
        "ck_remote_pull_requests_no_remote_permission_validation",
        "remote_pull_requests",
        "remote_permission_validated = false",
    )
    op.create_check_constraint(
        "ck_remote_pull_requests_no_remote_credential_validation",
        "remote_pull_requests",
        "credential_validated_remotely = false",
    )
