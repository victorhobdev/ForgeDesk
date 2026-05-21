from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models.gate_decision import GateDecision
from app.models.task import Task
from app.models.task_execution_plan import TaskExecutionPlan
from app.schemas.task import CreateGateDecisionRequest
from app.services.task_service import TaskService


EXECUTION_PLAN_MISSING_QUESTIONS = "\n".join(
    [
        "Registre um plano de estrategia de coordenacao para esta tarefa.",
        "Confirme os papeis futuros, ordem dos blocos e riscos antes de validar a estrategia.",
    ]
)


@dataclass(frozen=True)
class ExecutionStrategyValidationDecision:
    decision: str
    reason: str
    questions: str = ""
    evidence: str = ""


class ExecutionStrategyValidationService:
    def __init__(self, task_service: TaskService | None = None):
        self.task_service = task_service or TaskService()

    async def validate_execution_strategy(
        self,
        session: AsyncSession,
        task_id: UUID,
        *,
        idempotency_key: str | None = None,
        request_hash: str | None = None,
    ) -> tuple[Task, GateDecision]:
        task = await self.task_service.get_task(session, task_id)
        await self.task_service.ensure_execution_strategy_allowed(session, task)

        try:
            execution_plan = await self.task_service.get_execution_plan(session, task_id)
            decision = self._evaluate(execution_plan)
        except NotFoundError:
            decision = ExecutionStrategyValidationDecision(
                decision="ask_user",
                reason="No execution strategy planning artifact is registered yet.",
                questions=EXECUTION_PLAN_MISSING_QUESTIONS,
            )

        gate_decision = await self.task_service.create_internal_execution_strategy_gate_decision(
            session,
            task_id,
            CreateGateDecisionRequest(
                gate="execution_strategy",
                decision=decision.decision,
                reason=decision.reason,
                questions=decision.questions,
                evidence=decision.evidence,
            ),
            idempotency_key=idempotency_key,
            operation="execution_strategy_validate",
            request_hash=request_hash,
        )
        updated_task = await self.task_service.get_task(session, task_id)
        return updated_task, gate_decision

    def _evaluate(self, execution_plan: TaskExecutionPlan) -> ExecutionStrategyValidationDecision:
        if execution_plan.status == "blocked":
            return ExecutionStrategyValidationDecision(
                decision="blocked",
                reason="The execution strategy planning artifact is explicitly blocked.",
            )

        if execution_plan.human_approval_required and not self._is_observation_only(execution_plan):
            return ExecutionStrategyValidationDecision(
                decision="needs_human",
                reason="The execution strategy requires human approval before it can be considered ready.",
            )

        missing_fields = self._missing_required_fields(execution_plan)
        if missing_fields:
            return ExecutionStrategyValidationDecision(
                decision="ask_user",
                reason="The execution strategy planning artifact is incomplete.",
                questions=f"Complete these strategy fields: {', '.join(missing_fields)}.",
            )

        if execution_plan.status != "ready":
            return ExecutionStrategyValidationDecision(
                decision="ask_user",
                reason="The execution strategy planning artifact is not marked ready.",
                questions="Set the strategy status to ready when the coordination strategy is complete.",
            )

        return ExecutionStrategyValidationDecision(
            decision="continue",
            reason="Execution strategy is ready as a future coordination plan.",
            evidence="Strategy summary, future roles, block order, and risk notes are recorded.",
        )

    def _missing_required_fields(self, execution_plan: TaskExecutionPlan) -> list[str]:
        missing_fields: list[str] = []
        if not execution_plan.strategy_summary.strip():
            missing_fields.append("strategy_summary")
        if not execution_plan.required_agent_roles.strip():
            missing_fields.append("required_agent_roles")
        if not execution_plan.block_order.strip():
            missing_fields.append("block_order")
        if not execution_plan.risk_notes.strip():
            missing_fields.append("risk_notes")
        return missing_fields

    def _is_observation_only(self, execution_plan: TaskExecutionPlan) -> bool:
        value = self._normalize(
            " ".join(
                [
                    execution_plan.strategy_summary,
                    execution_plan.required_agent_roles,
                    execution_plan.block_order,
                    execution_plan.risk_notes,
                ]
            )
        )
        observation_terms = (
            "apenas observacao",
            "apenas observação",
            "somente observacao",
            "somente observação",
            "nao requer aprovacao",
            "não requer aprovação",
            "no approval required",
            "observation only",
        )
        return any(term in value for term in observation_terms)

    def _normalize(self, value: str) -> str:
        return " ".join(value.lower().split())
