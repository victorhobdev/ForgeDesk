from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0006_gate_decision_status"
down_revision = "0005_task_execution_plan"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "gate_decisions",
        sa.Column("status", sa.String(length=50), nullable=False, server_default="active"),
    )
    op.add_column(
        "gate_decisions",
        sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column("gate_decisions", sa.Column("superseded_reason", sa.Text(), nullable=True))
    op.create_check_constraint(
        "ck_gate_decisions_status",
        "gate_decisions",
        "status in ('active', 'superseded')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_gate_decisions_status", "gate_decisions", type_="check")
    op.drop_column("gate_decisions", "superseded_reason")
    op.drop_column("gate_decisions", "superseded_at")
    op.drop_column("gate_decisions", "status")
