from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models.briefing import Briefing
from app.models.gate_decision import GateDecision
from app.models.task import Task
from app.models.task_execution_plan import TaskExecutionPlan
from app.schemas.task import CreateGateDecisionRequest
from app.services.task_service import TaskService


RISK_MISSING_QUESTIONS = "\n".join(
    [
        "Quais riscos conhecidos devem ser registrados antes de continuar?",
        "Existe alguma aprovacao humana necessaria para o planejamento futuro?",
    ]
)


@dataclass(frozen=True)
class RiskValidationDecision:
    decision: str
    reason: str
    questions: str = ""
    evidence: str = ""


class RiskValidationService:
    def __init__(self, task_service: TaskService | None = None):
        self.task_service = task_service or TaskService()

    async def validate_risk(
        self,
        session: AsyncSession,
        task_id: UUID,
        *,
        idempotency_key: str | None = None,
        request_hash: str | None = None,
    ) -> tuple[Task, GateDecision]:
        task = await self.task_service.get_task(session, task_id)
        briefing = await self._get_optional_briefing(session, task_id)
        execution_plan = await self._get_optional_execution_plan(session, task_id)
        decision = self._evaluate(briefing, execution_plan)

        gate_decision = await self.task_service.create_internal_risk_gate_decision(
            session,
            task_id,
            CreateGateDecisionRequest(
                gate="risk",
                decision=decision.decision,
                reason=decision.reason,
                questions=decision.questions,
                evidence=decision.evidence,
            ),
            idempotency_key=idempotency_key,
            operation="risk_validate",
            request_hash=request_hash,
        )
        updated_task = await self.task_service.get_task(session, task.id)
        return updated_task, gate_decision

    async def _get_optional_briefing(self, session: AsyncSession, task_id: UUID) -> Briefing | None:
        try:
            return await self.task_service.get_briefing(session, task_id)
        except NotFoundError:
            return None

    async def _get_optional_execution_plan(
        self,
        session: AsyncSession,
        task_id: UUID,
    ) -> TaskExecutionPlan | None:
        try:
            return await self.task_service.get_execution_plan(session, task_id)
        except NotFoundError:
            return None

    def _evaluate(
        self,
        briefing: Briefing | None,
        execution_plan: TaskExecutionPlan | None,
    ) -> RiskValidationDecision:
        has_risk_input = False
        text_parts: list[str] = []

        if briefing is not None:
            has_risk_input = has_risk_input or bool(briefing.risks.strip())
            text_parts.extend([briefing.risks, briefing.assumptions])

        if execution_plan is not None:
            has_risk_input = has_risk_input or bool(execution_plan.risk_notes.strip())
            text_parts.append(execution_plan.risk_notes)
            if execution_plan.human_approval_required:
                return RiskValidationDecision(
                    decision="needs_human",
                    reason="Execution strategy planning declares human approval is required.",
                )

        if not has_risk_input:
            return RiskValidationDecision(
                decision="ask_user",
                reason="No risk information is available for validation.",
                questions=RISK_MISSING_QUESTIONS,
            )

        normalized = self._normalize(" ".join(text_parts))
        if self._has_blocking_signal(normalized):
            return RiskValidationDecision(
                decision="blocked",
                reason="Risk notes indicate a blocking or infeasible condition.",
            )

        if self._needs_human_decision(normalized):
            return RiskValidationDecision(
                decision="needs_human",
                reason="Risk notes require human review before future execution readiness.",
            )

        return RiskValidationDecision(
            decision="continue",
            reason="Risk notes do not contain blocking or human-approval signals.",
            evidence="Risk validation is deterministic and limited to recorded planning artifacts.",
        )

    def _has_blocking_signal(self, value: str) -> bool:
        blocking_terms = (
            "bloqueado",
            "blocked",
            "inviavel",
            "inviável",
            "impossivel",
            "impossível",
            "fora do escopo",
            "nao e possivel",
            "não é possível",
        )
        return any(term in value for term in blocking_terms)

    def _needs_human_decision(self, value: str) -> bool:
        human_terms = (
            "aprovacao humana",
            "aprovação humana",
            "precisa aprovacao",
            "precisa aprovação",
            "decisao humana",
            "decisão humana",
            "decisao de produto",
            "decisão de produto",
            "dados sensiveis",
            "dados sensíveis",
            "risco alto",
            "segredo",
            "secret",
        )
        return any(term in value for term in human_terms)

    def _normalize(self, value: str) -> str:
        return " ".join(value.lower().split())
