from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0021_local_check_runs"
down_revision = "0020_git_delivery"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_execution_artifacts_kind", "execution_artifacts", type_="check")
    op.create_check_constraint(
        "ck_execution_artifacts_kind",
        "execution_artifacts",
        "kind in ('context_snapshot', 'runtime_metadata', 'tool_output', 'diagnostic_report', "
        "'patch_proposal_diff', 'patch_application_backup', 'patch_application_result', "
        "'patch_review_report', 'local_check_report', 'git_delivery_rollback_report')",
    )

    op.create_table(
        "local_check_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patch_application_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("git_delivery_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("execution_attempt_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_result_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("check_artifact_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("context_hash", sa.String(length=64), nullable=False),
        sa.Column("target_type", sa.String(length=50), nullable=False),
        sa.Column("check_name", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("status in ('succeeded', 'failed', 'blocked')", name="ck_local_check_runs_status"),
        sa.CheckConstraint(
            "target_type in ('patch_application', 'git_delivery')",
            name="ck_local_check_runs_target_type",
        ),
        sa.CheckConstraint(
            "(target_type = 'patch_application' and patch_application_id is not null and git_delivery_id is null) "
            "or (target_type = 'git_delivery' and git_delivery_id is not null)",
            name="ck_local_check_runs_target_reference",
        ),
        sa.ForeignKeyConstraint(["check_artifact_id"], ["execution_artifacts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_attempt_id"], ["execution_attempts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_result_id"], ["execution_results.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["git_delivery_id"], ["git_deliveries.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patch_application_id"], ["patch_applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_local_check_runs_check_artifact_id", "local_check_runs", ["check_artifact_id"])
    op.create_index("ix_local_check_runs_execution_attempt_id", "local_check_runs", ["execution_attempt_id"])
    op.create_index("ix_local_check_runs_execution_result_id", "local_check_runs", ["execution_result_id"])
    op.create_index("ix_local_check_runs_git_delivery_id", "local_check_runs", ["git_delivery_id"])
    op.create_index("ix_local_check_runs_patch_application_id", "local_check_runs", ["patch_application_id"])
    op.create_index("ix_local_check_runs_project_id", "local_check_runs", ["project_id"])
    op.create_index("ix_local_check_runs_task_id", "local_check_runs", ["task_id"])


def downgrade() -> None:
    op.drop_index("ix_local_check_runs_task_id", table_name="local_check_runs")
    op.drop_index("ix_local_check_runs_project_id", table_name="local_check_runs")
    op.drop_index("ix_local_check_runs_patch_application_id", table_name="local_check_runs")
    op.drop_index("ix_local_check_runs_git_delivery_id", table_name="local_check_runs")
    op.drop_index("ix_local_check_runs_execution_result_id", table_name="local_check_runs")
    op.drop_index("ix_local_check_runs_execution_attempt_id", table_name="local_check_runs")
    op.drop_index("ix_local_check_runs_check_artifact_id", table_name="local_check_runs")
    op.drop_table("local_check_runs")

    op.drop_constraint("ck_execution_artifacts_kind", "execution_artifacts", type_="check")
    op.create_check_constraint(
        "ck_execution_artifacts_kind",
        "execution_artifacts",
        "kind in ('context_snapshot', 'runtime_metadata', 'tool_output', 'diagnostic_report', "
        "'patch_proposal_diff', 'patch_application_backup', 'patch_application_result', 'patch_review_report')",
    )
