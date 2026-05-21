from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0020_git_delivery"
down_revision = "0019_agent_coordination"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "git_deliveries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patch_application_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patch_proposal_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("context_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("branch_name", sa.String(length=255), nullable=False),
        sa.Column("commit_sha", sa.String(length=64), nullable=True),
        sa.Column("commit_message", sa.Text(), nullable=False),
        sa.Column("changed_paths", sa.JSON(), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("status in ('committed', 'blocked', 'failed')", name="ck_git_deliveries_status"),
        sa.CheckConstraint("status != 'committed' or commit_sha is not null", name="ck_git_deliveries_committed_sha"),
        sa.ForeignKeyConstraint(["patch_application_id"], ["patch_applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patch_proposal_id"], ["patch_proposals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_git_deliveries_patch_application_id", "git_deliveries", ["patch_application_id"])
    op.create_index("ix_git_deliveries_patch_proposal_id", "git_deliveries", ["patch_proposal_id"])
    op.create_index("ix_git_deliveries_project_id", "git_deliveries", ["project_id"])
    op.create_index("ix_git_deliveries_task_id", "git_deliveries", ["task_id"])


def downgrade() -> None:
    op.drop_index("ix_git_deliveries_task_id", table_name="git_deliveries")
    op.drop_index("ix_git_deliveries_project_id", table_name="git_deliveries")
    op.drop_index("ix_git_deliveries_patch_proposal_id", table_name="git_deliveries")
    op.drop_index("ix_git_deliveries_patch_application_id", table_name="git_deliveries")
    op.drop_table("git_deliveries")
