from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0017_patch_applications"
down_revision = "0016_patch_proposals"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_execution_artifacts_kind", "execution_artifacts", type_="check")
    op.create_check_constraint(
        "ck_execution_artifacts_kind",
        "execution_artifacts",
        "kind in ('context_snapshot', 'runtime_metadata', 'tool_output', 'diagnostic_report', "
        "'patch_proposal_diff', 'patch_application_backup', 'patch_application_result')",
    )

    op.create_table(
        "patch_applications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patch_proposal_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_attempt_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_result_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patch_artifact_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("backup_artifact_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("result_artifact_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("rollback_artifact_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("context_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("approved_by", sa.String(length=255), nullable=False),
        sa.Column("changed_paths", sa.JSON(), nullable=False),
        sa.Column("rollback_available", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("rollback_performed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint(
            "status in ('applied', 'failed', 'blocked', 'rolled_back', 'rollback_partial', 'rollback_failed')",
            name="ck_patch_applications_status",
        ),
        sa.CheckConstraint(
            "status != 'applied' or (backup_artifact_id is not null and result_artifact_id is not null)",
            name="ck_patch_applications_applied_artifacts",
        ),
        sa.ForeignKeyConstraint(["backup_artifact_id"], ["execution_artifacts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["execution_attempt_id"], ["execution_attempts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_result_id"], ["execution_results.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patch_artifact_id"], ["execution_artifacts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patch_proposal_id"], ["patch_proposals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["result_artifact_id"], ["execution_artifacts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["rollback_artifact_id"], ["execution_artifacts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_patch_applications_backup_artifact_id", "patch_applications", ["backup_artifact_id"])
    op.create_index("ix_patch_applications_execution_attempt_id", "patch_applications", ["execution_attempt_id"])
    op.create_index("ix_patch_applications_execution_result_id", "patch_applications", ["execution_result_id"])
    op.create_index("ix_patch_applications_patch_artifact_id", "patch_applications", ["patch_artifact_id"])
    op.create_index("ix_patch_applications_patch_proposal_id", "patch_applications", ["patch_proposal_id"])
    op.create_index("ix_patch_applications_project_id", "patch_applications", ["project_id"])
    op.create_index("ix_patch_applications_result_artifact_id", "patch_applications", ["result_artifact_id"])
    op.create_index("ix_patch_applications_rollback_artifact_id", "patch_applications", ["rollback_artifact_id"])
    op.create_index("ix_patch_applications_task_id", "patch_applications", ["task_id"])


def downgrade() -> None:
    op.drop_index("ix_patch_applications_task_id", table_name="patch_applications")
    op.drop_index("ix_patch_applications_rollback_artifact_id", table_name="patch_applications")
    op.drop_index("ix_patch_applications_result_artifact_id", table_name="patch_applications")
    op.drop_index("ix_patch_applications_project_id", table_name="patch_applications")
    op.drop_index("ix_patch_applications_patch_proposal_id", table_name="patch_applications")
    op.drop_index("ix_patch_applications_patch_artifact_id", table_name="patch_applications")
    op.drop_index("ix_patch_applications_execution_result_id", table_name="patch_applications")
    op.drop_index("ix_patch_applications_execution_attempt_id", table_name="patch_applications")
    op.drop_index("ix_patch_applications_backup_artifact_id", table_name="patch_applications")
    op.drop_table("patch_applications")

    op.drop_constraint("ck_execution_artifacts_kind", "execution_artifacts", type_="check")
    op.create_check_constraint(
        "ck_execution_artifacts_kind",
        "execution_artifacts",
        "kind in ('context_snapshot', 'runtime_metadata', 'tool_output', 'diagnostic_report', 'patch_proposal_diff')",
    )
