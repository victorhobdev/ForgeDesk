from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0018_patch_reviews"
down_revision = "0017_patch_applications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_execution_artifacts_kind", "execution_artifacts", type_="check")
    op.create_check_constraint(
        "ck_execution_artifacts_kind",
        "execution_artifacts",
        "kind in ('context_snapshot', 'runtime_metadata', 'tool_output', 'diagnostic_report', "
        "'patch_proposal_diff', 'patch_application_backup', 'patch_application_result', 'patch_review_report')",
    )

    op.create_table(
        "patch_reviews",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patch_proposal_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_attempt_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("execution_result_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("review_artifact_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("context_hash", sa.String(length=64), nullable=False),
        sa.Column("reviewer_role", sa.String(length=100), nullable=False),
        sa.Column("decision", sa.String(length=50), nullable=False),
        sa.Column("recommended_proposal_status", sa.String(length=50), nullable=False),
        sa.Column("findings", sa.JSON(), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint(
            "decision in ('approved', 'rejected', 'needs_human', 'blocked')",
            name="ck_patch_reviews_decision",
        ),
        sa.CheckConstraint(
            "recommended_proposal_status in ('proposed', 'needs_review', 'rejected', "
            "'accepted_for_application_later', 'stale')",
            name="ck_patch_reviews_recommended_status",
        ),
        sa.ForeignKeyConstraint(["execution_attempt_id"], ["execution_attempts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_result_id"], ["execution_results.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patch_proposal_id"], ["patch_proposals.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["review_artifact_id"], ["execution_artifacts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_patch_reviews_execution_attempt_id", "patch_reviews", ["execution_attempt_id"])
    op.create_index("ix_patch_reviews_execution_result_id", "patch_reviews", ["execution_result_id"])
    op.create_index("ix_patch_reviews_patch_proposal_id", "patch_reviews", ["patch_proposal_id"])
    op.create_index("ix_patch_reviews_project_id", "patch_reviews", ["project_id"])
    op.create_index("ix_patch_reviews_review_artifact_id", "patch_reviews", ["review_artifact_id"])
    op.create_index("ix_patch_reviews_task_id", "patch_reviews", ["task_id"])


def downgrade() -> None:
    op.drop_index("ix_patch_reviews_task_id", table_name="patch_reviews")
    op.drop_index("ix_patch_reviews_review_artifact_id", table_name="patch_reviews")
    op.drop_index("ix_patch_reviews_project_id", table_name="patch_reviews")
    op.drop_index("ix_patch_reviews_patch_proposal_id", table_name="patch_reviews")
    op.drop_index("ix_patch_reviews_execution_result_id", table_name="patch_reviews")
    op.drop_index("ix_patch_reviews_execution_attempt_id", table_name="patch_reviews")
    op.drop_table("patch_reviews")

    op.drop_constraint("ck_execution_artifacts_kind", "execution_artifacts", type_="check")
    op.create_check_constraint(
        "ck_execution_artifacts_kind",
        "execution_artifacts",
        "kind in ('context_snapshot', 'runtime_metadata', 'tool_output', 'diagnostic_report', "
        "'patch_proposal_diff', 'patch_application_backup', 'patch_application_result')",
    )
