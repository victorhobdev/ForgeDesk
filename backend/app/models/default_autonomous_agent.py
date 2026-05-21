from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.db.base_class import Base


DEFAULT_AUTONOMOUS_AGENT_STATUSES = {"succeeded", "failed", "blocked", "needs_human"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DefaultAutonomousAgentInvocation(Base):
    __tablename__ = "default_autonomous_agent_invocations"
    __table_args__ = (
        CheckConstraint(
            "status in ('succeeded', 'failed', 'blocked', 'needs_human')",
            name="ck_default_autonomous_agent_invocations_status",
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
    policy_version: Mapped[str] = mapped_column(String(100), nullable=False)
    provider_mode: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    context_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    plan: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    permissions: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    files_read: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    file_candidates: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    files_changed: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    command_runs: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    iterations_detail: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    retry_decisions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    review: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    final_result: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    iterations: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    max_iterations: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    diff_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    logs: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    artifacts: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    blockers: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    warnings: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    @validates("status")
    def validate_status(self, _key: str, value: str) -> str:
        if value not in DEFAULT_AUTONOMOUS_AGENT_STATUSES:
            raise ValueError(f"default autonomous agent status is not allowed: {value}")
        return value
