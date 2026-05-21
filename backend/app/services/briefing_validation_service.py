from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models.briefing import Briefing
from app.models.gate_decision import GateDecision
from app.models.task import Task
from app.schemas.task import CreateGateDecisionRequest
from app.services.task_service import TaskService


BRIEFING_MISSING_QUESTIONS = "\n".join(
    [
        "Qual é o objetivo consolidado da tarefa?",
        "O que entra no escopo do briefing?",
        "Quais critérios de aceite confirmam que a tarefa foi concluída corretamente?",
    ]
)


@dataclass(frozen=True)
class BriefingValidationDecision:
    decision: str
    reason: str
    questions: str = ""
    evidence: str = ""


class BriefingValidationService:
    def __init__(self, task_service: TaskService | None = None):
        self.task_service = task_service or TaskService()

    async def validate_briefing(
        self,
        session: AsyncSession,
        task_id: UUID,
        *,
        idempotency_key: str | None = None,
        request_hash: str | None = None,
    ) -> tuple[Task, GateDecision]:
        task = await self.task_service.get_task(session, task_id)
        try:
            briefing = await self.task_service.get_briefing(session, task_id)
        except NotFoundError:
            decision = BriefingValidationDecision(
                decision="ask_user",
                reason="Briefing has not been created yet.",
                questions=BRIEFING_MISSING_QUESTIONS,
            )
        else:
            decision = self._evaluate(briefing)

        gate_decision = await self.task_service.create_internal_briefing_gate_decision(
            session,
            task.id,
            CreateGateDecisionRequest(
                gate="briefing",
                decision=decision.decision,
                reason=decision.reason,
                questions=decision.questions,
                evidence=decision.evidence,
            ),
            idempotency_key=idempotency_key,
            operation="briefing_validate",
            request_hash=request_hash,
        )
        updated_task = await self.task_service.get_task(session, task.id)
        return updated_task, gate_decision

    def _evaluate(self, briefing: Briefing) -> BriefingValidationDecision:
        if self._has_blocking_signal(briefing):
            return BriefingValidationDecision(
                decision="blocked",
                reason="Briefing indicates the task is blocked, infeasible, or outside the current scope.",
            )

        if self._needs_human_decision(briefing):
            return BriefingValidationDecision(
                decision="needs_human",
                reason="Briefing contains risks or assumptions that require a human decision.",
            )

        missing_fields = self._missing_required_fields(briefing)
        has_pending_questions = bool(briefing.open_questions.strip()) and not self._means_no_pending_questions(
            briefing.open_questions
        )
        if missing_fields or has_pending_questions:
            questions = self._questions_for_missing_briefing(missing_fields, has_pending_questions)
            return BriefingValidationDecision(
                decision="ask_user",
                reason="Briefing is not complete enough to become the task contract.",
                questions=questions,
            )

        return BriefingValidationDecision(
            decision="continue",
            reason="Briefing has objective, included scope, acceptance criteria, and no pending open questions.",
            evidence="Minimum briefing contract fields are complete.",
        )

    def _missing_required_fields(self, briefing: Briefing) -> list[str]:
        missing_fields: list[str] = []
        if not briefing.objective.strip():
            missing_fields.append("objective")
        if not briefing.included_scope.strip():
            missing_fields.append("included_scope")
        if not briefing.acceptance_criteria.strip():
            missing_fields.append("acceptance_criteria")
        return missing_fields

    def _questions_for_missing_briefing(self, missing_fields: list[str], has_pending_questions: bool) -> str:
        questions: list[str] = []
        if "objective" in missing_fields:
            questions.append("Qual é o objetivo consolidado da tarefa?")
        if "included_scope" in missing_fields:
            questions.append("O que deve entrar no escopo do briefing?")
        if "acceptance_criteria" in missing_fields:
            questions.append("Quais critérios de aceite confirmam a conclusão correta?")
        if has_pending_questions:
            questions.append("Quais perguntas abertas precisam ser respondidas antes de avançar?")
        return "\n".join(questions)

    def _means_no_pending_questions(self, value: str) -> bool:
        normalized = self._normalize(value)
        no_pending_terms = (
            "sem pendencias",
            "sem pendências",
            "nenhuma",
            "nao ha",
            "não há",
            "n/a",
            "na",
            "none",
            "no pending questions",
        )
        return normalized in no_pending_terms

    def _needs_human_decision(self, briefing: Briefing) -> bool:
        value = self._normalize(f"{briefing.risks} {briefing.assumptions}")
        human_terms = (
            "decisao humana",
            "decisão humana",
            "decisao de produto",
            "decisão de produto",
            "precisa aprovacao",
            "precisa aprovação",
            "aprovação humana",
            "aprovacao humana",
            "dados sensiveis",
            "dados sensíveis",
            "risco alto",
        )
        return any(term in value for term in human_terms)

    def _has_blocking_signal(self, briefing: Briefing) -> bool:
        value = self._normalize(
            " ".join(
                [
                    briefing.objective,
                    briefing.rules_and_exceptions,
                    briefing.open_questions,
                    briefing.assumptions,
                    briefing.risks,
                ]
            )
        )
        blocking_terms = (
            "inviavel",
            "inviável",
            "impossivel",
            "impossível",
            "fora do escopo do forgedesk",
            "bloqueado",
            "blocked",
            "nao e possivel",
            "não é possível",
        )
        return any(term in value for term in blocking_terms)

    def _normalize(self, value: str) -> str:
        return " ".join(value.lower().split())
