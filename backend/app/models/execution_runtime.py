from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.db.base_class import Base


EXECUTION_ATTEMPT_STATUSES = {"created", "succeeded", "failed", "blocked"}
EXECUTION_RESULT_STATUSES = {"succeeded", "failed", "blocked"}
EXECUTION_LOG_LEVELS = {"info", "warning", "error"}
EXECUTION_ARTIFACT_KINDS = {
    "context_snapshot",
    "runtime_metadata",
    "tool_output",
    "diagnostic_report",
    "patch_proposal_diff",
    "patch_application_backup",
    "patch_application_result",
    "patch_review_report",
    "local_check_report",
    "git_delivery_rollback_report",
    "remote_pr_push_report",
    "remote_pr_creation_report",
    "remote_pr_merge_report",
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _validate_status(value: str, allowed: set[str], label: str) -> str:
    if value not in allowed:
        raise ValueError(f"{label} status is not allowed: {value}")
    return value


class ExecutionAttempt(Base):
    __tablename__ = "execution_attempts"
    __table_args__ = (
        CheckConstraint(
            "status in ('created', 'succeeded', 'failed', 'blocked')",
            name="ck_execution_attempts_status",
        ),
        CheckConstraint(
            "requested_action_class = 'read_only'",
            name="ck_execution_attempts_runtime_alpha_action",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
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
    execution_approval_record_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_approval_records.id", ondelete="CASCADE"),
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
    requested_action_class: Mapped[str] = mapped_column(String(100), nullable=False)
    approved_context_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    current_context_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    runtime_policy_version: Mapped[str] = mapped_column(String(100), nullable=False)
    sandbox_root: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="created")
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempt_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    @validates("status")
    def validate_status(self, _key: str, value: str) -> str:
        return _validate_status(value, EXECUTION_ATTEMPT_STATUSES, "execution attempt")


class ExecutionResult(Base):
    __tablename__ = "execution_results"
    __table_args__ = (
        UniqueConstraint("execution_attempt_id", name="uq_execution_results_execution_attempt_id"),
        CheckConstraint(
            "status in ('succeeded', 'failed', 'blocked')",
            name="ck_execution_results_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    execution_attempt_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_attempts.id", ondelete="CASCADE"),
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
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    @validates("status")
    def validate_status(self, _key: str, value: str) -> str:
        return _validate_status(value, EXECUTION_RESULT_STATUSES, "execution result")


class ExecutionLog(Base):
    __tablename__ = "execution_logs"
    __table_args__ = (
        CheckConstraint(
            "level in ('info', 'warning', 'error')",
            name="ck_execution_logs_level",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    execution_attempt_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    level: Mapped[str] = mapped_column(String(20), nullable=False, default="info")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    log_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    @validates("level")
    def validate_level(self, _key: str, value: str) -> str:
        if value not in EXECUTION_LOG_LEVELS:
            raise ValueError(f"execution log level is not allowed: {value}")
        return value


class ExecutionArtifact(Base):
    __tablename__ = "execution_artifacts"
    __table_args__ = (
        CheckConstraint(
            "kind in ('context_snapshot', 'runtime_metadata', 'tool_output', 'diagnostic_report', "
            "'patch_proposal_diff', 'patch_application_backup', 'patch_application_result', "
            "'patch_review_report', 'local_check_report', 'git_delivery_rollback_report', "
            "'remote_pr_push_report', 'remote_pr_creation_report', 'remote_pr_merge_report')",
            name="ck_execution_artifacts_kind",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    execution_attempt_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_attempts.id", ondelete="CASCADE"),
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
    kind: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    path: Mapped[str] = mapped_column(Text, nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False, default="application/json")
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_metadata: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    @validates("kind")
    def validate_kind(self, _key: str, value: str) -> str:
        if value not in EXECUTION_ARTIFACT_KINDS:
            raise ValueError(f"execution artifact kind is not allowed: {value}")
        return value
