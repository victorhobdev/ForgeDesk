from __future__ import annotations

import logging
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.gate_decision import GateDecision
from app.models.task import Task
from app.schemas.task import CreateGateDecisionRequest
from app.services.qualification_provider import (
    OmniRouteQualificationClient,
    QualificationProviderDecision,
    QualificationProviderError,
)
from app.services.gate_decision_factory import (
    OMNIROUTE_QUALIFICATION_PROVIDER_SOURCE_NAME,
    QUALIFICATION_PROVIDER_FAILURE_FALLBACK_SOURCE_NAME,
)
from app.services.task_service import TaskService


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class QualificationDecision:
    decision: str
    reason: str
    questions: str = ""
    evidence: str = ""
    source_type: str = "provider"
    source_name: str = OMNIROUTE_QUALIFICATION_PROVIDER_SOURCE_NAME


class TaskQualificationService:
    def __init__(
        self,
        task_service: TaskService | None = None,
        provider: OmniRouteQualificationClient | None = None,
    ):
        self.task_service = task_service or TaskService()
        self.provider = provider or OmniRouteQualificationClient()

    async def qualify_task(
        self,
        session: AsyncSession,
        task_id: UUID,
        *,
        idempotency_key: str | None = None,
        request_hash: str | None = None,
    ) -> tuple[Task, GateDecision]:
        existing_gate_decision = await self.task_service.get_idempotent_gate_decision(
            session,
            task_id,
            operation="qualify",
            idempotency_key=idempotency_key,
            request_hash=request_hash,
        )
        if existing_gate_decision is not None:
            task = await self.task_service.get_task(session, task_id)
            return task, existing_gate_decision

        task = await self.task_service.get_task(session, task_id)
        qualification = await self._qualify_with_provider(task)
        request = CreateGateDecisionRequest(
            gate="qualification",
            decision=qualification.decision,
            reason=qualification.reason,
            questions=qualification.questions,
            evidence=qualification.evidence,
        )
        if qualification.source_type == "system":
            gate_decision = await self.task_service.create_system_gate_decision(
                session,
                task.id,
                request,
                source_name=qualification.source_name,
                idempotency_key=idempotency_key,
                operation="qualify",
                request_hash=request_hash,
            )
        else:
            gate_decision = await self.task_service.create_provider_gate_decision(
                session,
                task.id,
                request,
                source_name=qualification.source_name,
                idempotency_key=idempotency_key,
                operation="qualify",
                request_hash=request_hash,
            )
        updated_task = await self.task_service.get_task(session, task.id)
        return updated_task, gate_decision

    async def _qualify_with_provider(self, task: Task) -> QualificationDecision:
        try:
            provider_decision = await self.provider.qualify(task)
        except QualificationProviderError as exc:
            logger.warning(
                "qualification_provider_failure task_id=%s provider=omniroute error_type=%s",
                task.id,
                exc.__class__.__name__,
            )
            return QualificationDecision(
                decision="needs_human",
                reason="Automatic qualification failed; human review is required.",
                source_type="system",
                source_name=QUALIFICATION_PROVIDER_FAILURE_FALLBACK_SOURCE_NAME,
            )

        return self._from_provider_decision(provider_decision)

    def _from_provider_decision(self, provider_decision: QualificationProviderDecision) -> QualificationDecision:
        return QualificationDecision(
            decision=provider_decision.decision,
            reason=provider_decision.reason,
            questions="\n".join(provider_decision.questions),
            evidence=provider_decision.evidence,
        )
