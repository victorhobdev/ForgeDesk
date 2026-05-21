from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0011_gate_states"
down_revision = "0010_artifact_revisions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "gate_states",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("gate", sa.String(length=50), nullable=False),
        sa.Column("current_decision_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("current_decision", sa.String(length=50), nullable=True),
        sa.Column("state", sa.String(length=50), nullable=False, server_default="missing"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint(
            "gate in ('qualification', 'briefing', 'risk', 'decomposition', 'execution_strategy')",
            name="ck_gate_states_gate",
        ),
        sa.CheckConstraint(
            "current_decision is null or current_decision in ('continue', 'ask_user', 'needs_human', 'blocked')",
            name="ck_gate_states_current_decision",
        ),
        sa.CheckConstraint("state in ('active', 'missing')", name="ck_gate_states_state"),
        sa.ForeignKeyConstraint(["current_decision_id"], ["gate_decisions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("task_id", "gate", name="uq_gate_states_task_id_gate"),
    )
    op.create_index("ix_gate_states_current_decision_id", "gate_states", ["current_decision_id"])
    op.create_index("ix_gate_states_task_id", "gate_states", ["task_id"])


def downgrade() -> None:
    op.drop_index("ix_gate_states_task_id", table_name="gate_states")
    op.drop_index("ix_gate_states_current_decision_id", table_name="gate_states")
    op.drop_table("gate_states")
