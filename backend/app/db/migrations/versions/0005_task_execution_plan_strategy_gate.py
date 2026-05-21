from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0005_task_execution_plan"
down_revision = "0004_task_blocks"
branch_labels = None
depends_on = None


OLD_GATE_CHECK = "gate in ('qualification', 'briefing', 'risk', 'decomposition')"
NEW_GATE_CHECK = "gate in ('qualification', 'briefing', 'risk', 'decomposition', 'execution_strategy')"


def upgrade() -> None:
    op.create_table(
        "task_execution_plans",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("strategy_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("required_agent_roles", sa.Text(), nullable=False, server_default=""),
        sa.Column("block_order", sa.Text(), nullable=False, server_default=""),
        sa.Column("risk_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("human_approval_required", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="draft"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint(
            "status in ('draft', 'ready', 'needs_revision', 'blocked')",
            name="ck_task_execution_plans_status",
        ),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("task_id", name="uq_task_execution_plans_task_id"),
    )
    op.create_index("ix_task_execution_plans_task_id", "task_execution_plans", ["task_id"])

    op.drop_constraint("ck_gate_decisions_gate", "gate_decisions", type_="check")
    op.create_check_constraint("ck_gate_decisions_gate", "gate_decisions", NEW_GATE_CHECK)


def downgrade() -> None:
    op.drop_constraint("ck_gate_decisions_gate", "gate_decisions", type_="check")
    op.create_check_constraint("ck_gate_decisions_gate", "gate_decisions", OLD_GATE_CHECK)

    op.drop_index("ix_task_execution_plans_task_id", table_name="task_execution_plans")
    op.drop_table("task_execution_plans")
