from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0016_patch_proposals"
down_revision = "0015_runtime_alpha_audit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_execution_artifacts_kind", "execution_artifacts", type_="check")
    op.create_check_constraint(
        "ck_execution_artifacts_kind",
        "execution_artifacts",
        "kind in ('context_snapshot', 'runtime_metadata', 'tool_output', 'diagnostic_report', 'patch_proposal_diff')",
    )

    op.create_table(
        "patch_proposals",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_operation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_attempt_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_result_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_artifact_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("context_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="proposed"),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("diff_sha256", sa.String(length=64), nullable=False),
        sa.Column("diff_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("file_count", sa.BigInteger(), nullable=False),
        sa.Column("changed_paths", sa.JSON(), nullable=False),
        sa.Column("allowed_paths", sa.JSON(), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint(
            "status in ('proposed', 'needs_review', 'rejected', 'accepted_for_application_later', 'stale')",
            name="ck_patch_proposals_status",
        ),
        sa.ForeignKeyConstraint(["execution_artifact_id"], ["execution_artifacts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_attempt_id"], ["execution_attempts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_operation_id"], ["execution_operations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_request_id"], ["execution_requests.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_result_id"], ["execution_results.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_patch_proposals_execution_artifact_id", "patch_proposals", ["execution_artifact_id"])
    op.create_index("ix_patch_proposals_execution_attempt_id", "patch_proposals", ["execution_attempt_id"])
    op.create_index("ix_patch_proposals_execution_operation_id", "patch_proposals", ["execution_operation_id"])
    op.create_index("ix_patch_proposals_execution_request_id", "patch_proposals", ["execution_request_id"])
    op.create_index("ix_patch_proposals_execution_result_id", "patch_proposals", ["execution_result_id"])
    op.create_index("ix_patch_proposals_project_id", "patch_proposals", ["project_id"])
    op.create_index("ix_patch_proposals_task_id", "patch_proposals", ["task_id"])


def downgrade() -> None:
    op.drop_index("ix_patch_proposals_task_id", table_name="patch_proposals")
    op.drop_index("ix_patch_proposals_project_id", table_name="patch_proposals")
    op.drop_index("ix_patch_proposals_execution_result_id", table_name="patch_proposals")
    op.drop_index("ix_patch_proposals_execution_request_id", table_name="patch_proposals")
    op.drop_index("ix_patch_proposals_execution_operation_id", table_name="patch_proposals")
    op.drop_index("ix_patch_proposals_execution_attempt_id", table_name="patch_proposals")
    op.drop_index("ix_patch_proposals_execution_artifact_id", table_name="patch_proposals")
    op.drop_table("patch_proposals")

    op.drop_constraint("ck_execution_artifacts_kind", "execution_artifacts", type_="check")
    op.create_check_constraint(
        "ck_execution_artifacts_kind",
        "execution_artifacts",
        "kind in ('context_snapshot', 'runtime_metadata', 'tool_output', 'diagnostic_report')",
    )
