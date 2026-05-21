from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0022_git_delivery_rollbacks"
down_revision = "0021_local_check_runs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "git_delivery_rollbacks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("git_delivery_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patch_application_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patch_proposal_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rollback_artifact_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("context_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("branch_name", sa.String(length=255), nullable=False),
        sa.Column("original_commit_sha", sa.String(length=64), nullable=False),
        sa.Column("revert_commit_sha", sa.String(length=64), nullable=True),
        sa.Column("approved_by", sa.String(length=255), nullable=False),
        sa.Column("changed_paths", sa.JSON(), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("status in ('reverted', 'blocked', 'failed')", name="ck_git_delivery_rollbacks_status"),
        sa.CheckConstraint(
            "status != 'reverted' or revert_commit_sha is not null",
            name="ck_git_delivery_rollbacks_reverted_sha",
        ),
        sa.CheckConstraint(
            "status = 'blocked' or rollback_artifact_id is not null",
            name="ck_git_delivery_rollbacks_audit_artifact",
        ),
        sa.ForeignKeyConstraint(["git_delivery_id"], ["git_deliveries.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patch_application_id"], ["patch_applications.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patch_proposal_id"], ["patch_proposals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["rollback_artifact_id"], ["execution_artifacts.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_git_delivery_rollbacks_git_delivery_id", "git_delivery_rollbacks", ["git_delivery_id"])
    op.create_index("ix_git_delivery_rollbacks_patch_application_id", "git_delivery_rollbacks", ["patch_application_id"])
    op.create_index("ix_git_delivery_rollbacks_patch_proposal_id", "git_delivery_rollbacks", ["patch_proposal_id"])
    op.create_index("ix_git_delivery_rollbacks_project_id", "git_delivery_rollbacks", ["project_id"])
    op.create_index("ix_git_delivery_rollbacks_rollback_artifact_id", "git_delivery_rollbacks", ["rollback_artifact_id"])
    op.create_index("ix_git_delivery_rollbacks_task_id", "git_delivery_rollbacks", ["task_id"])


def downgrade() -> None:
    op.drop_index("ix_git_delivery_rollbacks_task_id", table_name="git_delivery_rollbacks")
    op.drop_index("ix_git_delivery_rollbacks_rollback_artifact_id", table_name="git_delivery_rollbacks")
    op.drop_index("ix_git_delivery_rollbacks_project_id", table_name="git_delivery_rollbacks")
    op.drop_index("ix_git_delivery_rollbacks_patch_proposal_id", table_name="git_delivery_rollbacks")
    op.drop_index("ix_git_delivery_rollbacks_patch_application_id", table_name="git_delivery_rollbacks")
    op.drop_index("ix_git_delivery_rollbacks_git_delivery_id", table_name="git_delivery_rollbacks")
    op.drop_table("git_delivery_rollbacks")
