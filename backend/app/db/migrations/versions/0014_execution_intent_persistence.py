from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0014_execution_intent_persistence"
down_revision = "0013_idempotency_records"
branch_labels = None
depends_on = None


SOURCE_TYPE_CHECK = "source_type in ('manual', 'internal_validator', 'provider', 'system', 'future_agent')"
VALIDITY_STATUS_CHECK = "validity_status in ('current', 'stale')"
NON_RUNTIME_STATUS_CHECK = "status in ('draft', 'requested', 'approved_for_planning', 'blocked', 'cancelled')"


def upgrade() -> None:
    op.create_table(
        "execution_approval_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requested_action_class", sa.String(length=100), nullable=False),
        sa.Column("decision", sa.String(length=50), nullable=False),
        sa.Column("approval_scope", sa.String(length=50), nullable=False, server_default="planning_only"),
        sa.Column("permission_decision", sa.String(length=50), nullable=False),
        sa.Column("permission_policy_version", sa.String(length=100), nullable=False),
        sa.Column("context_snapshot", sa.JSON(), nullable=False),
        sa.Column("context_snapshot_hash", sa.String(length=64), nullable=False),
        sa.Column("missing_requirements", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.Column("blocking_reasons", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.Column("validity_status", sa.String(length=50), nullable=False, server_default="current"),
        sa.Column("source_type", sa.String(length=50), nullable=False, server_default="system"),
        sa.Column("source_name", sa.String(length=255), nullable=True),
        sa.Column("source_metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint(
            "decision in ('approved_for_planning', 'not_eligible', 'needs_human', 'blocked')",
            name="ck_execution_approval_records_decision",
        ),
        sa.CheckConstraint(
            "approval_scope = 'planning_only'",
            name="ck_execution_approval_records_approval_scope",
        ),
        sa.CheckConstraint(
            "permission_decision in ('allowed_for_planning', 'requires_human_approval', 'blocked', 'out_of_scope')",
            name="ck_execution_approval_records_permission_decision",
        ),
        sa.CheckConstraint(VALIDITY_STATUS_CHECK, name="ck_execution_approval_records_validity_status"),
        sa.CheckConstraint(SOURCE_TYPE_CHECK, name="ck_execution_approval_records_source_type"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_execution_approval_records_project_id", "execution_approval_records", ["project_id"])
    op.create_index("ix_execution_approval_records_task_id", "execution_approval_records", ["task_id"])

    op.create_table(
        "execution_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_approval_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requested_action_class", sa.String(length=100), nullable=False),
        sa.Column("approved_context_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="requested"),
        sa.Column("validity_status", sa.String(length=50), nullable=False, server_default="current"),
        sa.Column("source_type", sa.String(length=50), nullable=False, server_default="system"),
        sa.Column("source_name", sa.String(length=255), nullable=True),
        sa.Column("source_metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint(NON_RUNTIME_STATUS_CHECK, name="ck_execution_requests_status"),
        sa.CheckConstraint(VALIDITY_STATUS_CHECK, name="ck_execution_requests_validity_status"),
        sa.CheckConstraint(SOURCE_TYPE_CHECK, name="ck_execution_requests_source_type"),
        sa.ForeignKeyConstraint(["execution_approval_record_id"], ["execution_approval_records.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_execution_requests_execution_approval_record_id", "execution_requests", ["execution_approval_record_id"])
    op.create_index("ix_execution_requests_project_id", "execution_requests", ["project_id"])
    op.create_index("ix_execution_requests_task_id", "execution_requests", ["task_id"])

    op.create_table(
        "execution_operations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_approval_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requested_action_class", sa.String(length=100), nullable=False),
        sa.Column("approved_context_hash", sa.String(length=64), nullable=False),
        sa.Column("dry_run_snapshot", sa.JSON(), nullable=True),
        sa.Column("dry_run_snapshot_hash", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="requested"),
        sa.Column("validity_status", sa.String(length=50), nullable=False, server_default="current"),
        sa.Column("source_type", sa.String(length=50), nullable=False, server_default="system"),
        sa.Column("source_name", sa.String(length=255), nullable=True),
        sa.Column("source_metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint(NON_RUNTIME_STATUS_CHECK, name="ck_execution_operations_status"),
        sa.CheckConstraint(VALIDITY_STATUS_CHECK, name="ck_execution_operations_validity_status"),
        sa.CheckConstraint(SOURCE_TYPE_CHECK, name="ck_execution_operations_source_type"),
        sa.ForeignKeyConstraint(["execution_approval_record_id"], ["execution_approval_records.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_request_id"], ["execution_requests.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("execution_request_id", name="uq_execution_operations_execution_request_id"),
    )
    op.create_index("ix_execution_operations_execution_approval_record_id", "execution_operations", ["execution_approval_record_id"])
    op.create_index("ix_execution_operations_execution_request_id", "execution_operations", ["execution_request_id"])
    op.create_index("ix_execution_operations_project_id", "execution_operations", ["project_id"])
    op.create_index("ix_execution_operations_task_id", "execution_operations", ["task_id"])


def downgrade() -> None:
    op.drop_index("ix_execution_operations_task_id", table_name="execution_operations")
    op.drop_index("ix_execution_operations_project_id", table_name="execution_operations")
    op.drop_index("ix_execution_operations_execution_request_id", table_name="execution_operations")
    op.drop_index("ix_execution_operations_execution_approval_record_id", table_name="execution_operations")
    op.drop_table("execution_operations")

    op.drop_index("ix_execution_requests_task_id", table_name="execution_requests")
    op.drop_index("ix_execution_requests_project_id", table_name="execution_requests")
    op.drop_index("ix_execution_requests_execution_approval_record_id", table_name="execution_requests")
    op.drop_table("execution_requests")

    op.drop_index("ix_execution_approval_records_task_id", table_name="execution_approval_records")
    op.drop_index("ix_execution_approval_records_project_id", table_name="execution_approval_records")
    op.drop_table("execution_approval_records")
