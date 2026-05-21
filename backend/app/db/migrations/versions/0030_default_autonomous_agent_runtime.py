from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0030_default_autonomous_agent_runtime"
down_revision = "0029_remote_pr_merge_governance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "default_autonomous_agent_invocations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("policy_version", sa.String(length=100), nullable=False),
        sa.Column("provider_mode", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("context_hash", sa.String(length=64), nullable=False),
        sa.Column("plan", sa.JSON(), nullable=False),
        sa.Column("permissions", sa.JSON(), nullable=False),
        sa.Column("files_read", sa.JSON(), nullable=False),
        sa.Column("files_changed", sa.JSON(), nullable=False),
        sa.Column("command_runs", sa.JSON(), nullable=False),
        sa.Column("iterations", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("max_iterations", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("diff_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("logs", sa.JSON(), nullable=False),
        sa.Column("artifacts", sa.JSON(), nullable=False),
        sa.Column("blockers", sa.JSON(), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status in ('succeeded', 'failed', 'blocked')",
            name="ck_default_autonomous_agent_invocations_status",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_default_autonomous_agent_invocations_project_id",
        "default_autonomous_agent_invocations",
        ["project_id"],
    )
    op.create_index(
        "ix_default_autonomous_agent_invocations_task_id",
        "default_autonomous_agent_invocations",
        ["task_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_default_autonomous_agent_invocations_task_id",
        table_name="default_autonomous_agent_invocations",
    )
    op.drop_index(
        "ix_default_autonomous_agent_invocations_project_id",
        table_name="default_autonomous_agent_invocations",
    )
    op.drop_table("default_autonomous_agent_invocations")
