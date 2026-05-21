from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.gate_decision import GateDecision
from app.models.task import Task
from app.models.task_block import TaskBlock
from app.schemas.task import CreateGateDecisionRequest
from app.services.task_service import TaskService


DECOMPOSITION_MISSING_QUESTIONS = "\n".join(
    [
        "Quais blocos internos compoem essa tarefa?",
        "Qual criterio de aceite confirma cada bloco?",
    ]
)


@dataclass(frozen=True)
class DecompositionValidationDecision:
    decision: str
    reason: str
    questions: str = ""
    evidence: str = ""


class DecompositionValidationService:
    def __init__(self, task_service: TaskService | None = None):
        self.task_service = task_service or TaskService()

    async def validate_decomposition(
        self,
        session: AsyncSession,
        task_id: UUID,
        *,
        idempotency_key: str | None = None,
        request_hash: str | None = None,
    ) -> tuple[Task, GateDecision]:
        task = await self.task_service.get_task(session, task_id)
        await self.task_service.ensure_decomposition_allowed(session, task)
        blocks = await self.task_service.list_task_blocks(session, task_id)
        decision = self._evaluate(blocks)

        gate_decision = await self.task_service.create_internal_decomposition_gate_decision(
            session,
            task_id,
            CreateGateDecisionRequest(
                gate="decomposition",
                decision=decision.decision,
                reason=decision.reason,
                questions=decision.questions,
                evidence=decision.evidence,
            ),
            idempotency_key=idempotency_key,
            operation="decomposition_validate",
            request_hash=request_hash,
        )
        updated_task = await self.task_service.get_task(session, task_id)
        return updated_task, gate_decision

    def _evaluate(self, blocks: list[TaskBlock]) -> DecompositionValidationDecision:
        if not blocks:
            return DecompositionValidationDecision(
                decision="ask_user",
                reason=(
                    "No internal planning blocks are registered yet. "
                    "Confirm whether this task is simple enough to proceed without formal decomposition, "
                    "or register planning blocks before advancing."
                ),
                questions=DECOMPOSITION_MISSING_QUESTIONS,
            )

        if self._has_blocking_signal(blocks):
            return DecompositionValidationDecision(
                decision="blocked",
                reason="At least one decomposition block is explicitly blocked.",
            )

        if self._needs_human_decision(blocks):
            return DecompositionValidationDecision(
                decision="needs_human",
                reason="The decomposition contains a product decision, high risk, or conflicting dependency.",
            )

        incomplete_blocks = [block for block in blocks if self._is_incomplete(block)]
        if incomplete_blocks:
            titles = ", ".join(block.title or f"block {block.order_index}" for block in incomplete_blocks)
            return DecompositionValidationDecision(
                decision="ask_user",
                reason="At least one decomposition block is missing required planning fields.",
                questions=f"Complete title, description, and acceptance criteria for: {titles}.",
            )

        order_issue = self._order_issue(blocks)
        if order_issue:
            return DecompositionValidationDecision(
                decision="ask_user",
                reason="The decomposition block order or dependency is ambiguous.",
                questions=order_issue,
            )

        return DecompositionValidationDecision(
            decision="continue",
            reason="Task has at least one complete decomposition block.",
            evidence="Every block has title, description, and acceptance criteria.",
        )

    def _is_incomplete(self, block: TaskBlock) -> bool:
        return not (
            block.title.strip()
            and block.description.strip()
            and block.acceptance_criteria.strip()
        )

    def _order_issue(self, blocks: list[TaskBlock]) -> str:
        order_indexes = [block.order_index for block in blocks]
        if any(order_index < 0 for order_index in order_indexes):
            return "Use non-negative order_index values for every planning block."

        duplicate_indexes = sorted(
            order_index for order_index in set(order_indexes) if order_indexes.count(order_index) > 1
        )
        if duplicate_indexes:
            return f"Use a unique order_index for each planning block. Duplicates: {duplicate_indexes}."

        for block in blocks:
            title = block.title.strip()
            depends_on = block.depends_on.strip()
            if title and depends_on and title.lower() in depends_on.lower():
                return f"Block '{title}' cannot depend on itself."

        return ""

    def _needs_human_decision(self, blocks: list[TaskBlock]) -> bool:
        for block in blocks:
            title = block.title.strip()
            depends_on = block.depends_on.strip()
            if title and depends_on and title.lower() in depends_on.lower():
                return True

        value = self._normalize(" ".join(self._block_text(block) for block in blocks))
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
            "conflito",
        )
        return any(term in value for term in human_terms)

    def _has_blocking_signal(self, blocks: list[TaskBlock]) -> bool:
        if any(block.status == "blocked" for block in blocks):
            return True

        value = self._normalize(" ".join(self._block_text(block) for block in blocks))
        blocking_terms = (
            "inviavel",
            "inviável",
            "impossivel",
            "impossível",
            "bloqueado",
            "blocked",
            "nao e possivel",
            "não é possível",
        )
        return any(term in value for term in blocking_terms)

    def _block_text(self, block: TaskBlock) -> str:
        return " ".join(
            [
                block.title,
                block.description,
                block.area,
                block.depends_on,
                block.acceptance_criteria,
            ]
        )

    def _normalize(self, value: str) -> str:
        return " ".join(value.lower().split())
