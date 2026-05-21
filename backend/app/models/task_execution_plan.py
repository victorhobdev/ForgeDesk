from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base_class import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TaskExecutionPlan(Base):
    __tablename__ = "task_execution_plans"
    __table_args__ = (
        CheckConstraint(
            "status in ('draft', 'ready', 'needs_revision', 'blocked')",
            name="ck_task_execution_plans_status",
        ),
        UniqueConstraint("task_id", name="uq_task_execution_plans_task_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    strategy_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    required_agent_roles: Mapped[str] = mapped_column(Text, nullable=False, default="")
    block_order: Mapped[str] = mapped_column(Text, nullable=False, default="")
    risk_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    human_approval_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="draft")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )
