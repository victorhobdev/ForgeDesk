from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.permission_policy_service import PermissionPolicyService
from app.services.task_context_service import TaskContextService


APPROVAL_GATE_NAME = "execution_approval"
APPROVAL_POLICY_VERSION = "p26-execution-approval-eligibility-v1"
REQUIRED_APPROVAL_GATES = ("briefing", "decomposition", "execution_strategy", "risk")


@dataclass(frozen=True)
class ExecutionApprovalEligibility:
    task_id: UUID
    gate: str
    decision: str
    eligible: bool
    reason: str
    missing_requirements: list[str]
    blocking_reasons: list[str]
    action_class: str
    permission_decision: str
    permission_policy_version: str
    execution_readiness_candidate: bool
    requires_human_approval: bool
    uses_execution_readiness_as_authority: bool
    creates_execution: bool
    creates_operation: bool
    creates_job: bool
    policy_version: str = APPROVAL_POLICY_VERSION


class ExecutionApprovalPolicyService:
    def __init__(
        self,
        task_context_service: TaskContextService | None = None,
        permission_policy_service: PermissionPolicyService | None = None,
    ):
        self.task_context_service = task_context_service or TaskContextService()
        self.permission_policy_service = permission_policy_service or PermissionPolicyService(
            task_context_service=self.task_context_service
        )

    async def preview_approval(
        self,
        session: AsyncSession,
        task_id: UUID,
        action_class: str = "read_only",
    ) -> ExecutionApprovalEligibility:
        context = await self.task_context_service.get_task_context(session, task_id)
        permission_preview = self.permission_policy_service.preview_for_context(
            task_id=task_id,
            execution_readiness=context.execution_readiness,
            action_class=action_class,
        )
        return self.evaluate_context(context, permission_preview)

    def evaluate_context(
        self,
        context: Any,
        permission_preview: Any,
    ) -> ExecutionApprovalEligibility:
        missing_requirements = self._missing_requirements(context)
        blocking_reasons = self._blocking_reasons(context, permission_preview)
        requires_human_approval = bool(
            context.execution_readiness.get("requires_human_approval")
            or getattr(permission_preview, "requires_human_approval", False)
        )

        eligible = not missing_requirements and not blocking_reasons
        decision = self._decision(
            eligible=eligible,
            missing_requirements=missing_requirements,
            blocking_reasons=blocking_reasons,
            requires_human_approval=requires_human_approval,
        )

        return ExecutionApprovalEligibility(
            task_id=context.task.id,
            gate=APPROVAL_GATE_NAME,
            decision=decision,
            eligible=eligible,
            reason=self._reason(decision),
            missing_requirements=missing_requirements,
            blocking_reasons=blocking_reasons,
            action_class=permission_preview.action_class,
            permission_decision=permission_preview.decision,
            permission_policy_version=permission_preview.policy_version,
            execution_readiness_candidate=bool(context.execution_readiness.get("is_candidate")),
            requires_human_approval=requires_human_approval,
            uses_execution_readiness_as_authority=False,
            creates_execution=False,
            creates_operation=False,
            creates_job=False,
        )

    def _missing_requirements(self, context: Any) -> list[str]:
        missing_requirements = list(context.execution_readiness.get("missing_requirements", []))

        for gate in REQUIRED_APPROVAL_GATES:
            gate_decision = context.active_gates.get(gate)
            requirement = f"{gate}_gate"
            if (
                gate_decision is None
                or gate_decision.status != "active"
                or gate_decision.decision != "continue"
            ) and requirement not in missing_requirements:
                missing_requirements.append(requirement)

        return missing_requirements

    def _blocking_reasons(self, context: Any, permission_preview: Any) -> list[str]:
        blocking_reasons = list(context.execution_readiness.get("blocking_reasons", []))

        for gate in REQUIRED_APPROVAL_GATES:
            gate_decision = context.active_gates.get(gate)
            if gate_decision is None and context.superseded_gates_summary.get(gate, 0) > 0:
                blocking_reasons.append(f"{gate}_gate_has_only_superseded_history")
            elif gate_decision is not None and gate_decision.status != "active":
                blocking_reasons.append(f"{gate}_gate_is_not_current")

        if context.execution_readiness.get("requires_human_approval"):
            blocking_reasons.append("execution_readiness_requires_human_approval")

        if permission_preview.decision in {"blocked", "out_of_scope"}:
            blocking_reasons.append(f"permission_policy_{permission_preview.decision}")
        elif permission_preview.requires_human_approval:
            blocking_reasons.append("permission_policy_requires_human_approval")

        return blocking_reasons

    def _decision(
        self,
        *,
        eligible: bool,
        missing_requirements: list[str],
        blocking_reasons: list[str],
        requires_human_approval: bool,
    ) -> str:
        if eligible:
            return "approved_for_planning"
        if any(
            reason.startswith("permission_policy_blocked")
            or reason.startswith("permission_policy_out_of_scope")
            or "is blocked" in reason
            for reason in blocking_reasons
        ):
            return "blocked"
        if requires_human_approval:
            return "needs_human"
        if missing_requirements:
            return "not_eligible"
        return "blocked"

    def _reason(self, decision: str) -> str:
        reasons = {
            "approved_for_planning": "Execution approval eligibility is satisfied for planning only.",
            "not_eligible": "Execution approval is not eligible until required current gates are present.",
            "needs_human": "Execution approval requires human review before any future operation.",
            "blocked": "Execution approval is blocked by current gates or policy.",
        }
        return reasons[decision]
