from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0009_gate_decision_source_metadata"
down_revision = "0008_gate_decision_context_snapshot_hash"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "gate_decisions",
        sa.Column("source_type", sa.String(length=50), nullable=False, server_default="system"),
    )
    op.add_column(
        "gate_decisions",
        sa.Column("source_name", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "gate_decisions",
        sa.Column("source_metadata", sa.JSON(), nullable=True),
    )
    op.create_check_constraint(
        "ck_gate_decisions_source_type",
        "gate_decisions",
        "source_type in ('manual', 'internal_validator', 'provider', 'system', 'future_agent')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_gate_decisions_source_type", "gate_decisions", type_="check")
    op.drop_column("gate_decisions", "source_metadata")
    op.drop_column("gate_decisions", "source_name")
    op.drop_column("gate_decisions", "source_type")
