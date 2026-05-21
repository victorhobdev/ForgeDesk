from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0031_autonomous_agent_coder_loop"
down_revision = "0030_default_autonomous_agent_runtime"
branch_labels = None
depends_on = None


OLD_STATUS_CHECK = "status in ('succeeded', 'failed', 'blocked')"
NEW_STATUS_CHECK = "status in ('succeeded', 'failed', 'blocked', 'needs_human')"


def upgrade() -> None:
    op.drop_constraint(
        "ck_default_autonomous_agent_invocations_status",
        "default_autonomous_agent_invocations",
        type_="check",
    )
    op.create_check_constraint(
        "ck_default_autonomous_agent_invocations_status",
        "default_autonomous_agent_invocations",
        NEW_STATUS_CHECK,
    )
    op.add_column(
        "default_autonomous_agent_invocations",
        sa.Column("file_candidates", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
    )
    op.add_column(
        "default_autonomous_agent_invocations",
        sa.Column("iterations_detail", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
    )
    op.add_column(
        "default_autonomous_agent_invocations",
        sa.Column("retry_decisions", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
    )
    op.add_column(
        "default_autonomous_agent_invocations",
        sa.Column("review", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
    )
    op.add_column(
        "default_autonomous_agent_invocations",
        sa.Column("final_result", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
    )


def downgrade() -> None:
    op.drop_column("default_autonomous_agent_invocations", "final_result")
    op.drop_column("default_autonomous_agent_invocations", "review")
    op.drop_column("default_autonomous_agent_invocations", "retry_decisions")
    op.drop_column("default_autonomous_agent_invocations", "iterations_detail")
    op.drop_column("default_autonomous_agent_invocations", "file_candidates")
    op.drop_constraint(
        "ck_default_autonomous_agent_invocations_status",
        "default_autonomous_agent_invocations",
        type_="check",
    )
    op.create_check_constraint(
        "ck_default_autonomous_agent_invocations_status",
        "default_autonomous_agent_invocations",
        OLD_STATUS_CHECK,
    )
