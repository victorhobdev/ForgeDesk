from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base

if TYPE_CHECKING:
    from app.models.chat import Chat
    from app.models.project import Project


ACTIVE_EXECUTION_STATUSES = ("created", "submitted", "queued", "running")
ALL_EXECUTION_STATUSES = ACTIVE_EXECUTION_STATUSES + ("completed", "failed", "cancelled", "unknown")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Execution(Base):
    __tablename__ = "executions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["chat_id", "project_id"],
            ["chats.id", "chats.project_id"],
            ondelete="CASCADE",
            name="fk_executions_chat_project",
        ),
        CheckConstraint("mode = 'safe_run'", name="ck_executions_mode_safe_run"),
        CheckConstraint(
            "status IN ('created', 'submitted', 'queued', 'running', 'completed', 'failed', 'cancelled', 'unknown')",
            name="ck_executions_status_valid",
        ),
        Index(
            "ix_executions_one_active_per_chat",
            "chat_id",
            unique=True,
            postgresql_where=text("status IN ('created', 'submitted', 'queued', 'running')"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    chat_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("chats.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    swe_execution_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    mode: Mapped[str] = mapped_column(String(32), nullable=False)
    goal: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(255), nullable=False)
    config_json: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    remote_payload_json: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    remote_status_json: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    final_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )

    chat: Mapped[Chat] = relationship(back_populates="executions", foreign_keys=[chat_id])
    project: Mapped[Project] = relationship(back_populates="executions", foreign_keys=[project_id])
