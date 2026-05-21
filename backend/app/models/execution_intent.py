from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, JSON, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.db.base_class import Base


NON_RUNTIME_EXECUTION_STATUSES = {
    "draft",
    "requested",
    "approved_for_planning",
    "blocked",
    "cancelled",
}
EXECUTION_VALIDITY_STATUSES = {"current", "stale"}
APPROVAL_SCOPE = "planning_only"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _validate_non_runtime_status(value: str) -> str:
    if value not in NON_RUNTIME_EXECUTION_STATUSES:
        raise ValueError(f"runtime execution status is not allowed: {value}")
    return value


def _validate_validity_status(value: str) -> str:
    if value not in EXECUTION_VALIDITY_STATUSES:
        raise ValueError(f"execution validity status is not allowed: {value}")
    return value


class ExecutionApprovalRecord(Base):
    __tablename__ = "execution_approval_records"
    __table_args__ = (
        CheckConstraint(
            "decision in ('approved_for_planning', 'not_eligible', 'needs_human', 'blocked')",
            name="ck_execution_approval_records_decision",
        ),
        CheckConstraint(
            "approval_scope = 'planning_only'",
            name="ck_execution_approval_records_approval_scope",
        ),
        CheckConstraint(
            "permission_decision in ('allowed_for_planning', 'requires_human_approval', 'blocked', 'out_of_scope')",
            name="ck_execution_approval_records_permission_decision",
        ),
        CheckConstraint(
            "validity_status in ('current', 'stale')",
            name="ck_execution_approval_records_validity_status",
        ),
        CheckConstraint(
            "source_type in ('manual', 'internal_validator', 'provider', 'system', 'future_agent')",
            name="ck_execution_approval_records_source_type",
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
    requested_action_class: Mapped[str] = mapped_column(String(100), nullable=False)
    decision: Mapped[str] = mapped_column(String(50), nullable=False)
    approval_scope: Mapped[str] = mapped_column(String(50), nullable=False, default=APPROVAL_SCOPE)
    permission_decision: Mapped[str] = mapped_column(String(50), nullable=False)
    permission_policy_version: Mapped[str] = mapped_column(String(100), nullable=False)
    context_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    context_snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    missing_requirements: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    blocking_reasons: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    validity_status: Mapped[str] = mapped_column(String(50), nullable=False, default="current")
    source_type: Mapped[str] = mapped_column(String(50), nullable=False, default="system")
    source_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    @validates("approval_scope")
    def validate_approval_scope(self, _key: str, value: str) -> str:
        if value != APPROVAL_SCOPE:
            raise ValueError("execution approval records are planning_only in this milestone")
        return value

    @validates("validity_status")
    def validate_validity_status(self, _key: str, value: str) -> str:
        return _validate_validity_status(value)


class ExecutionRequest(Base):
    __tablename__ = "execution_requests"
    __table_args__ = (
        CheckConstraint(
            "status in ('draft', 'requested', 'approved_for_planning', 'blocked', 'cancelled')",
            name="ck_execution_requests_status",
        ),
        CheckConstraint(
            "validity_status in ('current', 'stale')",
            name="ck_execution_requests_validity_status",
        ),
        CheckConstraint(
            "source_type in ('manual', 'internal_validator', 'provider', 'system', 'future_agent')",
            name="ck_execution_requests_source_type",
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
    execution_approval_record_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_approval_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    requested_action_class: Mapped[str] = mapped_column(String(100), nullable=False)
    approved_context_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="requested")
    validity_status: Mapped[str] = mapped_column(String(50), nullable=False, default="current")
    source_type: Mapped[str] = mapped_column(String(50), nullable=False, default="system")
    source_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    @validates("status")
    def validate_status(self, _key: str, value: str) -> str:
        return _validate_non_runtime_status(value)

    @validates("validity_status")
    def validate_validity_status(self, _key: str, value: str) -> str:
        return _validate_validity_status(value)


class ExecutionOperation(Base):
    __tablename__ = "execution_operations"
    __table_args__ = (
        UniqueConstraint(
            "execution_request_id",
            name="uq_execution_operations_execution_request_id",
        ),
        CheckConstraint(
            "status in ('draft', 'requested', 'approved_for_planning', 'blocked', 'cancelled')",
            name="ck_execution_operations_status",
        ),
        CheckConstraint(
            "validity_status in ('current', 'stale')",
            name="ck_execution_operations_validity_status",
        ),
        CheckConstraint(
            "source_type in ('manual', 'internal_validator', 'provider', 'system', 'future_agent')",
            name="ck_execution_operations_source_type",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    execution_request_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("execution_requests.id", ondelete="CASCADE"),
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
    dry_run_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    dry_run_snapshot_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="requested")
    validity_status: Mapped[str] = mapped_column(String(50), nullable=False, default="current")
    source_type: Mapped[str] = mapped_column(String(50), nullable=False, default="system")
    source_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    @validates("status")
    def validate_status(self, _key: str, value: str) -> str:
        return _validate_non_runtime_status(value)

    @validates("validity_status")
    def validate_validity_status(self, _key: str, value: str) -> str:
        return _validate_validity_status(value)
