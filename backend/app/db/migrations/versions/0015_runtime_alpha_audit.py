from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0015_runtime_alpha_audit"
down_revision = "0014_execution_intent_persistence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "execution_attempts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_operation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_approval_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requested_action_class", sa.String(length=100), nullable=False),
        sa.Column("approved_context_hash", sa.String(length=64), nullable=False),
        sa.Column("current_context_hash", sa.String(length=64), nullable=False),
        sa.Column("runtime_policy_version", sa.String(length=100), nullable=False),
        sa.Column("sandbox_root", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="created"),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint(
            "status in ('created', 'succeeded', 'failed', 'blocked')",
            name="ck_execution_attempts_status",
        ),
        sa.CheckConstraint(
            "requested_action_class = 'read_only'",
            name="ck_execution_attempts_runtime_alpha_action",
        ),
        sa.ForeignKeyConstraint(["execution_approval_record_id"], ["execution_approval_records.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_operation_id"], ["execution_operations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_request_id"], ["execution_requests.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_execution_attempts_execution_approval_record_id", "execution_attempts", ["execution_approval_record_id"])
    op.create_index("ix_execution_attempts_execution_operation_id", "execution_attempts", ["execution_operation_id"])
    op.create_index("ix_execution_attempts_execution_request_id", "execution_attempts", ["execution_request_id"])
    op.create_index("ix_execution_attempts_project_id", "execution_attempts", ["project_id"])
    op.create_index("ix_execution_attempts_task_id", "execution_attempts", ["task_id"])

    op.create_table(
        "execution_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_attempt_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint(
            "status in ('succeeded', 'failed', 'blocked')",
            name="ck_execution_results_status",
        ),
        sa.ForeignKeyConstraint(["execution_attempt_id"], ["execution_attempts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("execution_attempt_id", name="uq_execution_results_execution_attempt_id"),
    )
    op.create_index("ix_execution_results_execution_attempt_id", "execution_results", ["execution_attempt_id"])
    op.create_index("ix_execution_results_project_id", "execution_results", ["project_id"])
    op.create_index("ix_execution_results_task_id", "execution_results", ["task_id"])

    op.create_table(
        "execution_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_attempt_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("level", sa.String(length=20), nullable=False, server_default="info"),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("level in ('info', 'warning', 'error')", name="ck_execution_logs_level"),
        sa.ForeignKeyConstraint(["execution_attempt_id"], ["execution_attempts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_execution_logs_execution_attempt_id", "execution_logs", ["execution_attempt_id"])

    op.create_table(
        "execution_artifacts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_attempt_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=False, server_default="application/json"),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint(
            "kind in ('context_snapshot', 'runtime_metadata', 'tool_output', 'diagnostic_report')",
            name="ck_execution_artifacts_kind",
        ),
        sa.ForeignKeyConstraint(["execution_attempt_id"], ["execution_attempts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_execution_artifacts_execution_attempt_id", "execution_artifacts", ["execution_attempt_id"])
    op.create_index("ix_execution_artifacts_project_id", "execution_artifacts", ["project_id"])
    op.create_index("ix_execution_artifacts_task_id", "execution_artifacts", ["task_id"])


def downgrade() -> None:
    op.drop_index("ix_execution_artifacts_task_id", table_name="execution_artifacts")
    op.drop_index("ix_execution_artifacts_project_id", table_name="execution_artifacts")
    op.drop_index("ix_execution_artifacts_execution_attempt_id", table_name="execution_artifacts")
    op.drop_table("execution_artifacts")

    op.drop_index("ix_execution_logs_execution_attempt_id", table_name="execution_logs")
    op.drop_table("execution_logs")

    op.drop_index("ix_execution_results_task_id", table_name="execution_results")
    op.drop_index("ix_execution_results_project_id", table_name="execution_results")
    op.drop_index("ix_execution_results_execution_attempt_id", table_name="execution_results")
    op.drop_table("execution_results")

    op.drop_index("ix_execution_attempts_task_id", table_name="execution_attempts")
    op.drop_index("ix_execution_attempts_project_id", table_name="execution_attempts")
    op.drop_index("ix_execution_attempts_execution_request_id", table_name="execution_attempts")
    op.drop_index("ix_execution_attempts_execution_operation_id", table_name="execution_attempts")
    op.drop_index("ix_execution_attempts_execution_approval_record_id", table_name="execution_attempts")
    op.drop_table("execution_attempts")
