from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0026_remote_pr_creation"
down_revision = "0025_remote_pr_controlled_push"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_remote_pull_requests_no_pr_created", "remote_pull_requests", type_="check")
    op.drop_constraint("ck_remote_pull_requests_status", "remote_pull_requests", type_="check")
    op.create_check_constraint(
        "ck_remote_pull_requests_status",
        "remote_pull_requests",
        "status in ('draft', 'blocked', 'prepared', 'remote_validated', 'ready_for_remote_creation', "
        "'remote_creation_not_enabled', 'push_ready', 'push_blocked', 'push_in_progress', 'pushed', "
        "'push_failed', 'push_uncertain', 'pr_creation_blocked', 'pr_creation_in_progress', "
        "'pr_created', 'pr_already_exists', 'pr_creation_failed', 'pr_creation_uncertain', "
        "'manual_cleanup_required', 'remote_branch_residual', 'failed')",
    )
    op.drop_constraint("ck_execution_artifacts_kind", "execution_artifacts", type_="check")
    op.create_check_constraint(
        "ck_execution_artifacts_kind",
        "execution_artifacts",
        "kind in ('context_snapshot', 'runtime_metadata', 'tool_output', 'diagnostic_report', "
        "'patch_proposal_diff', 'patch_application_backup', 'patch_application_result', "
        "'patch_review_report', 'local_check_report', 'git_delivery_rollback_report', "
        "'remote_pr_push_report', 'remote_pr_creation_report')",
    )
    op.add_column("remote_pull_requests", sa.Column("provider", sa.String(length=100), nullable=True))
    op.add_column("remote_pull_requests", sa.Column("pr_created_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("remote_pull_requests", sa.Column("pr_title", sa.String(length=255), nullable=True))
    op.add_column(
        "remote_pull_requests",
        sa.Column("pr_body_artifact_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "remote_pull_requests",
        sa.Column("pr_creation_status", sa.String(length=50), server_default="not_started", nullable=False),
    )
    op.create_check_constraint(
        "ck_remote_pull_requests_pr_creation_status",
        "remote_pull_requests",
        "pr_creation_status in ('not_started', 'blocked', 'in_progress', 'created', "
        "'already_exists', 'failed', 'uncertain')",
    )
    op.create_index("ix_remote_pull_requests_pr_body_artifact_id", "remote_pull_requests", ["pr_body_artifact_id"])
    op.create_foreign_key(
        "fk_remote_pull_requests_pr_body_artifact_id_execution_artifacts",
        "remote_pull_requests",
        "execution_artifacts",
        ["pr_body_artifact_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_remote_pull_requests_pr_body_artifact_id_execution_artifacts",
        "remote_pull_requests",
        type_="foreignkey",
    )
    op.drop_index("ix_remote_pull_requests_pr_body_artifact_id", table_name="remote_pull_requests")
    op.drop_constraint("ck_remote_pull_requests_pr_creation_status", "remote_pull_requests", type_="check")
    op.drop_column("remote_pull_requests", "pr_creation_status")
    op.drop_column("remote_pull_requests", "pr_body_artifact_id")
    op.drop_column("remote_pull_requests", "pr_title")
    op.drop_column("remote_pull_requests", "pr_created_at")
    op.drop_column("remote_pull_requests", "provider")
    op.drop_constraint("ck_execution_artifacts_kind", "execution_artifacts", type_="check")
    op.create_check_constraint(
        "ck_execution_artifacts_kind",
        "execution_artifacts",
        "kind in ('context_snapshot', 'runtime_metadata', 'tool_output', 'diagnostic_report', "
        "'patch_proposal_diff', 'patch_application_backup', 'patch_application_result', "
        "'patch_review_report', 'local_check_report', 'git_delivery_rollback_report', "
        "'remote_pr_push_report')",
    )
    op.drop_constraint("ck_remote_pull_requests_status", "remote_pull_requests", type_="check")
    op.create_check_constraint(
        "ck_remote_pull_requests_status",
        "remote_pull_requests",
        "status in ('draft', 'blocked', 'prepared', 'remote_validated', 'ready_for_remote_creation', "
        "'remote_creation_not_enabled', 'push_ready', 'push_blocked', 'push_in_progress', 'pushed', "
        "'push_failed', 'push_uncertain', 'manual_cleanup_required', 'remote_branch_residual', 'failed')",
    )
    op.create_check_constraint(
        "ck_remote_pull_requests_no_pr_created",
        "remote_pull_requests",
        "pr_created = false",
    )
