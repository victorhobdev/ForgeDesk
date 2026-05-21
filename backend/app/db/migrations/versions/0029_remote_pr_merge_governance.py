from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0029_remote_pr_merge_governance"
down_revision = "0028_remote_pr_reconciliation"
branch_labels = None
depends_on = None


OLD_REMOTE_PR_STATUS_CHECK = (
    "status in ('draft', 'blocked', 'prepared', 'remote_validated', 'ready_for_remote_creation', "
    "'remote_creation_not_enabled', 'push_ready', 'push_blocked', 'push_in_progress', 'pushed', "
    "'push_failed', 'push_uncertain', 'pr_creation_blocked', 'pr_creation_in_progress', "
    "'pr_created', 'pr_already_exists', 'pr_creation_failed', 'pr_creation_uncertain', "
    "'manual_cleanup_required', 'remote_branch_residual', 'failed')"
)

NEW_REMOTE_PR_STATUS_CHECK = (
    "status in ('draft', 'blocked', 'prepared', 'remote_validated', 'ready_for_remote_creation', "
    "'remote_creation_not_enabled', 'push_ready', 'push_blocked', 'push_in_progress', 'pushed', "
    "'push_failed', 'push_uncertain', 'pr_creation_blocked', 'pr_creation_in_progress', "
    "'pr_created', 'pr_already_exists', 'pr_creation_failed', 'pr_creation_uncertain', "
    "'manual_cleanup_required', 'remote_branch_residual', 'merge_blocked', 'merge_in_progress', "
    "'merged', 'merge_failed', 'merge_uncertain', 'failed')"
)

OLD_ARTIFACT_KIND_CHECK = (
    "kind in ('context_snapshot', 'runtime_metadata', 'tool_output', 'diagnostic_report', "
    "'patch_proposal_diff', 'patch_application_backup', 'patch_application_result', "
    "'patch_review_report', 'local_check_report', 'git_delivery_rollback_report', "
    "'remote_pr_push_report', 'remote_pr_creation_report')"
)

NEW_ARTIFACT_KIND_CHECK = (
    "kind in ('context_snapshot', 'runtime_metadata', 'tool_output', 'diagnostic_report', "
    "'patch_proposal_diff', 'patch_application_backup', 'patch_application_result', "
    "'patch_review_report', 'local_check_report', 'git_delivery_rollback_report', "
    "'remote_pr_push_report', 'remote_pr_creation_report', 'remote_pr_merge_report')"
)


def upgrade() -> None:
    op.drop_constraint("ck_execution_artifacts_kind", "execution_artifacts", type_="check")
    op.create_check_constraint("ck_execution_artifacts_kind", "execution_artifacts", NEW_ARTIFACT_KIND_CHECK)
    op.drop_constraint("ck_remote_pull_requests_status", "remote_pull_requests", type_="check")
    op.create_check_constraint("ck_remote_pull_requests_status", "remote_pull_requests", NEW_REMOTE_PR_STATUS_CHECK)
    op.add_column(
        "remote_pull_requests",
        sa.Column("merge_status", sa.String(length=50), server_default="merge_not_ready", nullable=False),
    )
    op.add_column("remote_pull_requests", sa.Column("merge_method", sa.String(length=20), nullable=True))
    op.add_column("remote_pull_requests", sa.Column("merge_commit_sha", sa.String(length=64), nullable=True))
    op.add_column("remote_pull_requests", sa.Column("merged_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("remote_pull_requests", sa.Column("merge_snapshot", sa.JSON(), nullable=True))
    op.add_column("remote_pull_requests", sa.Column("merge_checked_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "remote_pull_requests",
        sa.Column("merge_artifact_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index("ix_remote_pull_requests_merge_artifact_id", "remote_pull_requests", ["merge_artifact_id"])
    op.create_foreign_key(
        "fk_remote_pull_requests_merge_artifact_id_execution_artifacts",
        "remote_pull_requests",
        "execution_artifacts",
        ["merge_artifact_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        "ck_remote_pull_requests_merge_status",
        "remote_pull_requests",
        "merge_status in ('merge_not_ready', 'merge_ready', 'merge_blocked', 'merge_in_progress', "
        "'merged', 'merge_failed', 'merge_uncertain', 'manual_cleanup_required')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_remote_pull_requests_merge_status", "remote_pull_requests", type_="check")
    op.drop_constraint(
        "fk_remote_pull_requests_merge_artifact_id_execution_artifacts",
        "remote_pull_requests",
        type_="foreignkey",
    )
    op.drop_index("ix_remote_pull_requests_merge_artifact_id", table_name="remote_pull_requests")
    op.drop_column("remote_pull_requests", "merge_artifact_id")
    op.drop_column("remote_pull_requests", "merge_checked_at")
    op.drop_column("remote_pull_requests", "merge_snapshot")
    op.drop_column("remote_pull_requests", "merged_at")
    op.drop_column("remote_pull_requests", "merge_commit_sha")
    op.drop_column("remote_pull_requests", "merge_method")
    op.drop_column("remote_pull_requests", "merge_status")
    op.drop_constraint("ck_remote_pull_requests_status", "remote_pull_requests", type_="check")
    op.create_check_constraint("ck_remote_pull_requests_status", "remote_pull_requests", OLD_REMOTE_PR_STATUS_CHECK)
    op.drop_constraint("ck_execution_artifacts_kind", "execution_artifacts", type_="check")
    op.create_check_constraint("ck_execution_artifacts_kind", "execution_artifacts", OLD_ARTIFACT_KIND_CHECK)
