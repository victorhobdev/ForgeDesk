from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0019_agent_coordination"
down_revision = "0018_patch_reviews"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agent_assignments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("context_hash", sa.String(length=64), nullable=False),
        sa.Column("role", sa.String(length=100), nullable=False),
        sa.Column("capability", sa.String(length=100), nullable=False),
        sa.Column("ownership_kind", sa.String(length=50), nullable=False),
        sa.Column("owned_paths", sa.JSON(), nullable=False),
        sa.Column("task_block_ids", sa.JSON(), nullable=False),
        sa.Column("depends_on", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="assigned"),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint(
            "status in ('assigned', 'completed', 'blocked', 'conflict')",
            name="ck_agent_assignments_status",
        ),
        sa.CheckConstraint(
            "ownership_kind in ('path', 'task_block', 'capability')",
            name="ck_agent_assignments_ownership_kind",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_assignments_project_id", "agent_assignments", ["project_id"])
    op.create_index("ix_agent_assignments_task_id", "agent_assignments", ["task_id"])

    op.create_table(
        "agent_conflicts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assignment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("conflicting_assignment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("conflict_type", sa.String(length=100), nullable=False),
        sa.Column("paths", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="open"),
        sa.Column("resolution_metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("status in ('open', 'resolved')", name="ck_agent_conflicts_status"),
        sa.ForeignKeyConstraint(["assignment_id"], ["agent_assignments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["conflicting_assignment_id"], ["agent_assignments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_conflicts_assignment_id", "agent_conflicts", ["assignment_id"])
    op.create_index("ix_agent_conflicts_conflicting_assignment_id", "agent_conflicts", ["conflicting_assignment_id"])
    op.create_index("ix_agent_conflicts_project_id", "agent_conflicts", ["project_id"])
    op.create_index("ix_agent_conflicts_task_id", "agent_conflicts", ["task_id"])


def downgrade() -> None:
    op.drop_index("ix_agent_conflicts_task_id", table_name="agent_conflicts")
    op.drop_index("ix_agent_conflicts_project_id", table_name="agent_conflicts")
    op.drop_index("ix_agent_conflicts_conflicting_assignment_id", table_name="agent_conflicts")
    op.drop_index("ix_agent_conflicts_assignment_id", table_name="agent_conflicts")
    op.drop_table("agent_conflicts")

    op.drop_index("ix_agent_assignments_task_id", table_name="agent_assignments")
    op.drop_index("ix_agent_assignments_project_id", table_name="agent_assignments")
    op.drop_table("agent_assignments")
