from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.db.base_class import Base


PATCH_PROPOSAL_STATUSES = {
    "proposed",
    "needs_review",
    "rejected",
    "accepted_for_application_later",
    "stale",
}
PATCH_APPLICATION_STATUSES = {"applied", "failed", "blocked", "rolled_back", "rollback_partial", "rollback_failed"}
PATCH_REVIEW_DECISIONS = {"approved", "rejected", "needs_human", "blocked"}
AGENT_ASSIGNMENT_STATUSES = {"assigned", "completed", "blocked", "conflict"}
AGENT_CONFLICT_STATUSES = {"open", "resolved"}
GIT_DELIVERY_STATUSES = {"committed", "blocked", "failed"}
LOCAL_CHECK_RUN_STATUSES = {"succeeded", "failed", "blocked"}
GIT_DELIVERY_ROLLBACK_STATUSES = {"reverted", "blocked", "failed"}
REMOTE_PULL_REQUEST_STATUSES = {
    "draft",
    "blocked",
    "prepared",
    "remote_validated",
    "ready_for_remote_creation",
    "remote_creation_not_enabled",
    "push_ready",
    "push_blocked",
    "push_in_progress",
    "pushed",
    "push_failed",
    "push_uncertain",
    "pr_creation_blocked",
    "pr_creation_in_progress",
    "pr_created",
    "pr_already_exists",
    "pr_creation_failed",
    "pr_creation_uncertain",
    "manual_cleanup_required",
    "remote_branch_residual",
    "merge_blocked",
    "merge_in_progress",
    "merged",
    "merge_failed",
    "merge_uncertain",
    "failed",
}
REMOTE_PR_CREATION_STATUSES = {
    "not_started",
    "blocked",
    "in_progress",
    "created",
    "already_exists",
    "failed",
    "uncertain",
}
REMOTE_PR_RECONCILIATION_STATUSES = {
    "not_checked",
    "blocked",
    "reconciled",
    "remote_branch_absent",
    "remote_branch_residual",
    "diverged",
    "failed",
    "manual_resolved",
}
REMOTE_PR_MERGE_STATUSES = {
    "merge_not_ready",
    "merge_ready",
    "merge_blocked",
    "merge_in_progress",
    "merged",
    "merge_failed",
    "merge_uncertain",
    "manual_cleanup_required",
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PatchProposal(Base):
    __tablename__ = "patch_proposals"
    __table_args__ = (
        CheckConstraint(
            "status in ('proposed', 'needs_review', 'rejected', 'accepted_for_application_later', 'stale')",
            name="ck_patch_proposals_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    execution_request_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    execution_operation_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_operations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    execution_attempt_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    execution_result_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_results.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    execution_artifact_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_artifacts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    context_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="proposed")
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    diff_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    diff_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    file_count: Mapped[int] = mapped_column(BigInteger, nullable=False)
    changed_paths: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    allowed_paths: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    proposal_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    @validates("status")
    def validate_status(self, _key: str, value: str) -> str:
        if value not in PATCH_PROPOSAL_STATUSES:
            raise ValueError(f"patch proposal status is not allowed: {value}")
        return value


class PatchApplication(Base):
    __tablename__ = "patch_applications"
    __table_args__ = (
        CheckConstraint(
            "status in ('applied', 'failed', 'blocked', 'rolled_back', 'rollback_partial', 'rollback_failed')",
            name="ck_patch_applications_status",
        ),
        CheckConstraint(
            "status != 'applied' or (backup_artifact_id is not null and result_artifact_id is not null)",
            name="ck_patch_applications_applied_artifacts",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    patch_proposal_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("patch_proposals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    task_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    execution_attempt_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    execution_result_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_results.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patch_artifact_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_artifacts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    backup_artifact_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_artifacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    result_artifact_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_artifacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    rollback_artifact_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_artifacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    context_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    approved_by: Mapped[str] = mapped_column(String(255), nullable=False)
    changed_paths: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    rollback_available: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rollback_performed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    application_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    @validates("status")
    def validate_status(self, _key: str, value: str) -> str:
        if value not in PATCH_APPLICATION_STATUSES:
            raise ValueError(f"patch application status is not allowed: {value}")
        return value


class PatchReview(Base):
    __tablename__ = "patch_reviews"
    __table_args__ = (
        CheckConstraint(
            "decision in ('approved', 'rejected', 'needs_human', 'blocked')",
            name="ck_patch_reviews_decision",
        ),
        CheckConstraint(
            "recommended_proposal_status in ('proposed', 'needs_review', 'rejected', "
            "'accepted_for_application_later', 'stale')",
            name="ck_patch_reviews_recommended_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    patch_proposal_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("patch_proposals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    task_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    execution_attempt_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    execution_result_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_results.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    review_artifact_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_artifacts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    context_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    reviewer_role: Mapped[str] = mapped_column(String(100), nullable=False)
    decision: Mapped[str] = mapped_column(String(50), nullable=False)
    recommended_proposal_status: Mapped[str] = mapped_column(String(50), nullable=False)
    findings: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    review_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    @validates("decision")
    def validate_decision(self, _key: str, value: str) -> str:
        if value not in PATCH_REVIEW_DECISIONS:
            raise ValueError(f"patch review decision is not allowed: {value}")
        return value


class AgentAssignment(Base):
    __tablename__ = "agent_assignments"
    __table_args__ = (
        CheckConstraint(
            "status in ('assigned', 'completed', 'blocked', 'conflict')",
            name="ck_agent_assignments_status",
        ),
        CheckConstraint(
            "ownership_kind in ('path', 'task_block', 'capability')",
            name="ck_agent_assignments_ownership_kind",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    context_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    role: Mapped[str] = mapped_column(String(100), nullable=False)
    capability: Mapped[str] = mapped_column(String(100), nullable=False)
    ownership_kind: Mapped[str] = mapped_column(String(50), nullable=False)
    owned_paths: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    task_block_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    depends_on: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="assigned")
    assignment_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    @validates("status")
    def validate_status(self, _key: str, value: str) -> str:
        if value not in AGENT_ASSIGNMENT_STATUSES:
            raise ValueError(f"agent assignment status is not allowed: {value}")
        return value


class AgentConflict(Base):
    __tablename__ = "agent_conflicts"
    __table_args__ = (
        CheckConstraint(
            "status in ('open', 'resolved')",
            name="ck_agent_conflicts_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assignment_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("agent_assignments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    conflicting_assignment_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("agent_assignments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    conflict_type: Mapped[str] = mapped_column(String(100), nullable=False)
    paths: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="open")
    resolution_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    @validates("status")
    def validate_status(self, _key: str, value: str) -> str:
        if value not in AGENT_CONFLICT_STATUSES:
            raise ValueError(f"agent conflict status is not allowed: {value}")
        return value


class GitDelivery(Base):
    __tablename__ = "git_deliveries"
    __table_args__ = (
        CheckConstraint(
            "status in ('committed', 'blocked', 'failed')",
            name="ck_git_deliveries_status",
        ),
        CheckConstraint(
            "status != 'committed' or commit_sha is not null",
            name="ck_git_deliveries_committed_sha",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    patch_application_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("patch_applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patch_proposal_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("patch_proposals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    task_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    context_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    branch_name: Mapped[str] = mapped_column(String(255), nullable=False)
    commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    commit_message: Mapped[str] = mapped_column(Text, nullable=False)
    changed_paths: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    delivery_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    @validates("status")
    def validate_status(self, _key: str, value: str) -> str:
        if value not in GIT_DELIVERY_STATUSES:
            raise ValueError(f"git delivery status is not allowed: {value}")
        return value


class LocalCheckRun(Base):
    __tablename__ = "local_check_runs"
    __table_args__ = (
        CheckConstraint(
            "status in ('succeeded', 'failed', 'blocked')",
            name="ck_local_check_runs_status",
        ),
        CheckConstraint(
            "target_type in ('patch_application', 'git_delivery')",
            name="ck_local_check_runs_target_type",
        ),
        CheckConstraint(
            "(target_type = 'patch_application' and patch_application_id is not null and git_delivery_id is null) "
            "or (target_type = 'git_delivery' and git_delivery_id is not null)",
            name="ck_local_check_runs_target_reference",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patch_application_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("patch_applications.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    git_delivery_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("git_deliveries.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    execution_attempt_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    execution_result_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_results.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    check_artifact_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_artifacts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    context_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    target_type: Mapped[str] = mapped_column(String(50), nullable=False)
    check_name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    check_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    @validates("status")
    def validate_status(self, _key: str, value: str) -> str:
        if value not in LOCAL_CHECK_RUN_STATUSES:
            raise ValueError(f"local check run status is not allowed: {value}")
        return value


class GitDeliveryRollback(Base):
    __tablename__ = "git_delivery_rollbacks"
    __table_args__ = (
        CheckConstraint(
            "status in ('reverted', 'blocked', 'failed')",
            name="ck_git_delivery_rollbacks_status",
        ),
        CheckConstraint(
            "status != 'reverted' or revert_commit_sha is not null",
            name="ck_git_delivery_rollbacks_reverted_sha",
        ),
        CheckConstraint(
            "status = 'blocked' or rollback_artifact_id is not null",
            name="ck_git_delivery_rollbacks_audit_artifact",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    git_delivery_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("git_deliveries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patch_application_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("patch_applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    patch_proposal_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("patch_proposals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    task_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rollback_artifact_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_artifacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    context_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    branch_name: Mapped[str] = mapped_column(String(255), nullable=False)
    original_commit_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    revert_commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_by: Mapped[str] = mapped_column(String(255), nullable=False)
    changed_paths: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    rollback_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    @validates("status")
    def validate_status(self, _key: str, value: str) -> str:
        if value not in GIT_DELIVERY_ROLLBACK_STATUSES:
            raise ValueError(f"git delivery rollback status is not allowed: {value}")
        return value


class RemotePullRequest(Base):
    __tablename__ = "remote_pull_requests"
    __table_args__ = (
        CheckConstraint(
            "status in ('draft', 'blocked', 'prepared', 'remote_validated', 'ready_for_remote_creation', "
            "'remote_creation_not_enabled', 'push_ready', 'push_blocked', 'push_in_progress', 'pushed', "
            "'push_failed', 'push_uncertain', 'pr_creation_blocked', 'pr_creation_in_progress', "
            "'pr_created', 'pr_already_exists', 'pr_creation_failed', 'pr_creation_uncertain', "
            "'manual_cleanup_required', 'remote_branch_residual', 'merge_blocked', 'merge_in_progress', "
            "'merged', 'merge_failed', 'merge_uncertain', 'failed')",
            name="ck_remote_pull_requests_status",
        ),
        CheckConstraint(
            "pr_creation_status in ('not_started', 'blocked', 'in_progress', 'created', "
            "'already_exists', 'failed', 'uncertain')",
            name="ck_remote_pull_requests_pr_creation_status",
        ),
        CheckConstraint(
            "reconciliation_status in ('not_checked', 'blocked', 'reconciled', 'remote_branch_absent', "
            "'remote_branch_residual', 'diverged', 'failed', 'manual_resolved')",
            name="ck_remote_pull_requests_reconciliation_status",
        ),
        CheckConstraint(
            "merge_status in ('merge_not_ready', 'merge_ready', 'merge_blocked', 'merge_in_progress', "
            "'merged', 'merge_failed', 'merge_uncertain', 'manual_cleanup_required')",
            name="ck_remote_pull_requests_merge_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    git_delivery_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("git_deliveries.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    task_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    project_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="draft")
    readiness_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    context_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    remote_name: Mapped[str] = mapped_column(String(100), nullable=False)
    remote_url_sanitized: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_branch: Mapped[str] = mapped_column(String(255), nullable=False)
    target_branch: Mapped[str | None] = mapped_column(String(255), nullable=True)
    commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    credential_provider_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    credential_masked_identifier: Mapped[str | None] = mapped_column(String(255), nullable=True)
    credential_configured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    credential_validated_remotely: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    remote_permission_validated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    target_branch_validated_remotely: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_branch_conflict_checked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    remote_validation_scope: Mapped[str | None] = mapped_column(String(50), nullable=True)
    remote_validation_status: Mapped[str] = mapped_column(String(50), nullable=False, default="not_checked")
    remote_validation_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    remote_validation_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    push_performed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pushed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    remote_branch: Mapped[str | None] = mapped_column(String(255), nullable=True)
    remote_commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    push_status: Mapped[str] = mapped_column(String(50), default="not_pushed", nullable=False)
    remote_branch_residual: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    push_artifact_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_artifacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    provider: Mapped[str | None] = mapped_column(String(100), nullable=True)
    pr_created: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pr_created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    pr_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    pr_number: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    remote_pr_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    pr_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    pr_body_artifact_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_artifacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    pr_creation_status: Mapped[str] = mapped_column(String(50), default="not_started", nullable=False)
    pr_remote_state: Mapped[str | None] = mapped_column(String(50), nullable=True)
    pr_merged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pr_review_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    pr_checks_status: Mapped[str | None] = mapped_column(String(50), nullable=True)
    pr_status_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    pr_status_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reconciliation_status: Mapped[str] = mapped_column(String(50), default="not_checked", nullable=False)
    reconciliation_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    reconciliation_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reconciliation_remote_branch_exists: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    manual_resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    manual_resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    manual_resolved_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    merge_status: Mapped[str] = mapped_column(String(50), default="merge_not_ready", nullable=False)
    merge_method: Mapped[str | None] = mapped_column(String(20), nullable=True)
    merge_commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    merged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    merge_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    merge_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    merge_artifact_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_artifacts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    failure_stage: Mapped[str | None] = mapped_column(String(100), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    manual_cleanup_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    remote_pr_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    @validates("status")
    def validate_status(self, _key: str, value: str) -> str:
        if value not in REMOTE_PULL_REQUEST_STATUSES:
            raise ValueError(f"remote pull request status is not allowed: {value}")
        return value

    @validates("pr_creation_status")
    def validate_pr_creation_status(self, _key: str, value: str) -> str:
        if value not in REMOTE_PR_CREATION_STATUSES:
            raise ValueError(f"remote pull request creation status is not allowed: {value}")
        return value

    @validates("reconciliation_status")
    def validate_reconciliation_status(self, _key: str, value: str) -> str:
        if value not in REMOTE_PR_RECONCILIATION_STATUSES:
            raise ValueError(f"remote pull request reconciliation status is not allowed: {value}")
        return value

    @validates("merge_status")
    def validate_merge_status(self, _key: str, value: str) -> str:
        if value not in REMOTE_PR_MERGE_STATUSES:
            raise ValueError(f"remote pull request merge status is not allowed: {value}")
        return value
