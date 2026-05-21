from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0008_gate_decision_context_snapshot_hash"
down_revision = "0007_gate_decision_context_snapshot"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "gate_decisions",
        sa.Column("context_snapshot_hash", sa.String(length=64), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("gate_decisions", "context_snapshot_hash")
