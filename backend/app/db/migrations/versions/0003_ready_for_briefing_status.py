from __future__ import annotations

from alembic import op


# revision identifiers, used by Alembic.
revision = "0003_ready_for_briefing_status"
down_revision = "0002_task_briefing_gate_core"
branch_labels = None
depends_on = None


OLD_TASK_STATUS_CHECK = (
    "status in ('received', 'qualifying', 'briefing_ready', 'blocked', 'needs_human', 'cancelled')"
)
NEW_TASK_STATUS_CHECK = (
    "status in ('received', 'qualifying', 'ready_for_briefing', 'briefing_ready', "
    "'blocked', 'needs_human', 'cancelled')"
)


def upgrade() -> None:
    op.drop_constraint("ck_tasks_status", "tasks", type_="check")
    op.create_check_constraint("ck_tasks_status", "tasks", NEW_TASK_STATUS_CHECK)


def downgrade() -> None:
    op.drop_constraint("ck_tasks_status", "tasks", type_="check")
    op.create_check_constraint("ck_tasks_status", "tasks", OLD_TASK_STATUS_CHECK)
