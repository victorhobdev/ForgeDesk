from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0025_remote_pr_controlled_push"
down_revision = "0024_remote_pr_read_only_validation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_remote_pull_requests_no_push_performed", "remote_pull_requests", type_="check")
    op.drop_constraint("ck_remote_pull_requests_status", "remote_pull_requests", type_="check")
    op.create_check_constraint(
        "ck_remote_pull_requests_status",
        "remote_pull_requests",
        "status in ('draft', 'blocked', 'prepared', 'remote_validated', 'ready_for_remote_creation', "
        "'remote_creation_not_enabled', 'push_ready', 'push_blocked', 'push_in_progress', 'pushed', "
        "'push_failed', 'push_uncertain', 'manual_cleanup_required', 'remote_branch_residual', 'failed')",
    )
    op.drop_constraint("ck_execution_artifacts_kind", "execution_artifacts", type_="check")
    op.create_check_constraint(
        "ck_execution_artifacts_kind",
        "execution_artifacts",
        "kind in ('context_snapshot', 'runtime_metadata', 'tool_output', 'diagnostic_report', "
        "'patch_proposal_diff', 'patch_application_backup', 'patch_application_result', "
        "'patch_review_report', 'local_check_report', 'git_delivery_rollback_report', "
        "'remote_pr_push_report')",
    )
    op.add_column("remote_pull_requests", sa.Column("pushed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("remote_pull_requests", sa.Column("remote_branch", sa.String(length=255), nullable=True))
    op.add_column("remote_pull_requests", sa.Column("remote_commit_sha", sa.String(length=64), nullable=True))
    op.add_column(
        "remote_pull_requests",
        sa.Column("push_status", sa.String(length=50), server_default="not_pushed", nullable=False),
    )
    op.add_column(
        "remote_pull_requests",
        sa.Column("remote_branch_residual", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "remote_pull_requests",
        sa.Column("push_artifact_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index("ix_remote_pull_requests_push_artifact_id", "remote_pull_requests", ["push_artifact_id"])
    op.create_foreign_key(
        "fk_remote_pull_requests_push_artifact_id_execution_artifacts",
        "remote_pull_requests",
        "execution_artifacts",
        ["push_artifact_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_remote_pull_requests_push_artifact_id_execution_artifacts",
        "remote_pull_requests",
        type_="foreignkey",
    )
    op.drop_index("ix_remote_pull_requests_push_artifact_id", table_name="remote_pull_requests")
    op.drop_column("remote_pull_requests", "push_artifact_id")
    op.drop_column("remote_pull_requests", "remote_branch_residual")
    op.drop_column("remote_pull_requests", "push_status")
    op.drop_column("remote_pull_requests", "remote_commit_sha")
    op.drop_column("remote_pull_requests", "remote_branch")
    op.drop_column("remote_pull_requests", "pushed_at")
    op.drop_constraint("ck_execution_artifacts_kind", "execution_artifacts", type_="check")
    op.create_check_constraint(
        "ck_execution_artifacts_kind",
        "execution_artifacts",
        "kind in ('context_snapshot', 'runtime_metadata', 'tool_output', 'diagnostic_report', "
        "'patch_proposal_diff', 'patch_application_backup', 'patch_application_result', "
        "'patch_review_report', 'local_check_report', 'git_delivery_rollback_report')",
    )
    op.drop_constraint("ck_remote_pull_requests_status", "remote_pull_requests", type_="check")
    op.create_check_constraint(
        "ck_remote_pull_requests_status",
        "remote_pull_requests",
        "status in ('draft', 'blocked', 'ready_for_remote_creation', 'remote_creation_not_enabled', 'failed')",
    )
    op.create_check_constraint(
        "ck_remote_pull_requests_no_push_performed",
        "remote_pull_requests",
        "push_performed = false",
    )
