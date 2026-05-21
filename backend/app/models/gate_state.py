from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base_class import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class GateState(Base):
    __tablename__ = "gate_states"
    __table_args__ = (
        CheckConstraint(
            "gate in ('qualification', 'briefing', 'risk', 'decomposition', 'execution_strategy')",
            name="ck_gate_states_gate",
        ),
        CheckConstraint(
            "current_decision is null or current_decision in ('continue', 'ask_user', 'needs_human', 'blocked')",
            name="ck_gate_states_current_decision",
        ),
        CheckConstraint(
            "state in ('active', 'missing')",
            name="ck_gate_states_state",
        ),
        UniqueConstraint("task_id", "gate", name="uq_gate_states_task_id_gate"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    task_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    gate: Mapped[str] = mapped_column(String(50), nullable=False)
    current_decision_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("gate_decisions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    current_decision: Mapped[str | None] = mapped_column(String(50), nullable=True)
    state: Mapped[str] = mapped_column(String(50), nullable=False, default="missing")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
    )
