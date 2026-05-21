from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0023_remote_pull_requests"
down_revision = "0022_git_delivery_rollbacks"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "remote_pull_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("git_delivery_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("readiness_snapshot", sa.JSON(), nullable=False),
        sa.Column("context_hash", sa.String(length=64), nullable=False),
        sa.Column("remote_name", sa.String(length=100), nullable=False),
        sa.Column("remote_url_sanitized", sa.Text(), nullable=True),
        sa.Column("source_branch", sa.String(length=255), nullable=False),
        sa.Column("target_branch", sa.String(length=255), nullable=True),
        sa.Column("commit_sha", sa.String(length=64), nullable=True),
        sa.Column("credential_provider_name", sa.String(length=100), nullable=True),
        sa.Column("credential_masked_identifier", sa.String(length=255), nullable=True),
        sa.Column("credential_configured", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("credential_validated_remotely", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("remote_permission_validated", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("push_performed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("pr_created", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("pr_url", sa.Text(), nullable=True),
        sa.Column("pr_number", sa.BigInteger(), nullable=True),
        sa.Column("remote_pr_id", sa.String(length=255), nullable=True),
        sa.Column("failure_stage", sa.String(length=100), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("manual_cleanup_required", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint(
            "status in ('draft', 'blocked', 'ready_for_remote_creation', 'remote_creation_not_enabled', 'failed')",
            name="ck_remote_pull_requests_status",
        ),
        sa.CheckConstraint(
            "credential_validated_remotely = false",
            name="ck_remote_pull_requests_no_remote_credential_validation",
        ),
        sa.CheckConstraint(
            "remote_permission_validated = false",
            name="ck_remote_pull_requests_no_remote_permission_validation",
        ),
        sa.CheckConstraint("push_performed = false", name="ck_remote_pull_requests_no_push_performed"),
        sa.CheckConstraint("pr_created = false", name="ck_remote_pull_requests_no_pr_created"),
        sa.ForeignKeyConstraint(["git_delivery_id"], ["git_deliveries.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_remote_pull_requests_git_delivery_id", "remote_pull_requests", ["git_delivery_id"])
    op.create_index("ix_remote_pull_requests_project_id", "remote_pull_requests", ["project_id"])
    op.create_index("ix_remote_pull_requests_task_id", "remote_pull_requests", ["task_id"])


def downgrade() -> None:
    op.drop_index("ix_remote_pull_requests_task_id", table_name="remote_pull_requests")
    op.drop_index("ix_remote_pull_requests_project_id", table_name="remote_pull_requests")
    op.drop_index("ix_remote_pull_requests_git_delivery_id", table_name="remote_pull_requests")
    op.drop_table("remote_pull_requests")
