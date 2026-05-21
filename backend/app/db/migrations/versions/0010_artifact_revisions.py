from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0010_artifact_revisions"
down_revision = "0009_gate_decision_source_metadata"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "briefings",
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "task_blocks",
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "task_execution_plans",
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
    )


def downgrade() -> None:
    op.drop_column("task_execution_plans", "revision")
    op.drop_column("task_blocks", "revision")
    op.drop_column("briefings", "revision")
