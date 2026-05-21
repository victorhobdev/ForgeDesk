from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0004_task_blocks"
down_revision = "0003_ready_for_briefing_status"
branch_labels = None
depends_on = None


OLD_GATE_CHECK = "gate in ('qualification', 'briefing', 'risk')"
NEW_GATE_CHECK = "gate in ('qualification', 'briefing', 'risk', 'decomposition')"


def upgrade() -> None:
    op.create_table(
        "task_blocks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("area", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("depends_on", sa.Text(), nullable=False, server_default=""),
        sa.Column("acceptance_criteria", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="planned"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("status in ('planned', 'blocked', 'skipped')", name="ck_task_blocks_status"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_task_blocks_task_id", "task_blocks", ["task_id"])

    op.drop_constraint("ck_gate_decisions_gate", "gate_decisions", type_="check")
    op.create_check_constraint("ck_gate_decisions_gate", "gate_decisions", NEW_GATE_CHECK)


def downgrade() -> None:
    op.drop_constraint("ck_gate_decisions_gate", "gate_decisions", type_="check")
    op.create_check_constraint("ck_gate_decisions_gate", "gate_decisions", OLD_GATE_CHECK)

    op.drop_index("ix_task_blocks_task_id", table_name="task_blocks")
    op.drop_table("task_blocks")
