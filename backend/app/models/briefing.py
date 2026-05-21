from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base_class import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Briefing(Base):
    __tablename__ = "briefings"
    __table_args__ = (
        CheckConstraint(
            "status in ('draft', 'ready', 'approved', 'needs_revision')",
            name="ck_briefings_status",
        ),
        UniqueConstraint("task_id", name="uq_briefings_task_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    objective: Mapped[str] = mapped_column(Text, nullable=False, default="")
    included_scope: Mapped[str] = mapped_column(Text, nullable=False, default="")
    excluded_scope: Mapped[str] = mapped_column(Text, nullable=False, default="")
    affected_users: Mapped[str] = mapped_column(Text, nullable=False, default="")
    expected_flow: Mapped[str] = mapped_column(Text, nullable=False, default="")
    rules_and_exceptions: Mapped[str] = mapped_column(Text, nullable=False, default="")
    integrations: Mapped[str] = mapped_column(Text, nullable=False, default="")
    acceptance_criteria: Mapped[str] = mapped_column(Text, nullable=False, default="")
    open_questions: Mapped[str] = mapped_column(Text, nullable=False, default="")
    assumptions: Mapped[str] = mapped_column(Text, nullable=False, default="")
    risks: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="draft")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )
