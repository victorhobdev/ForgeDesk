from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.dry_run_execution_planner_service import (
    DryRunExecutionPlan,
    DryRunExecutionPlannerService,
)
from app.services.execution_approval_policy_service import (
    ExecutionApprovalEligibility,
    ExecutionApprovalPolicyService,
)
from app.services.permission_policy_service import PermissionPolicy, PermissionPolicyService
from app.services.task_context_service import TaskContextData, TaskContextService


PRE_EXECUTION_CHECKLIST_VERSION = "p30-pre-execution-review-checklist-v1"


@dataclass(frozen=True)
class PreExecutionChecklistItem:
    key: str
    passed: bool
    blocker: str | None


@dataclass(frozen=True)
class PreExecutionReviewChecklist:
    task_id: UUID
    checklist_version: str
    ready_for_runtime_milestone: bool
    items: list[PreExecutionChecklistItem]
    blockers: list[str]
    creates_approval: bool
    creates_execution: bool
    creates_operation: bool
    creates_gate_decision: bool
    changes_task_status: bool
    calls_runtime: bool


class PreExecutionReviewChecklistService:
    def __init__(
        self,
        task_context_service: TaskContextService | None = None,
        approval_policy_service: ExecutionApprovalPolicyService | None = None,
        dry_run_planner_service: DryRunExecutionPlannerService | None = None,
        permission_policy_service: PermissionPolicyService | None = None,
    ):
        self.task_context_service = task_context_service or TaskContextService()
        self.permission_policy_service = permission_policy_service or PermissionPolicyService(
            task_context_service=self.task_context_service
        )
        self.approval_policy_service = approval_policy_service or ExecutionApprovalPolicyService(
            task_context_service=self.task_context_service,
            permission_policy_service=self.permission_policy_service,
        )
        self.dry_run_planner_service = dry_run_planner_service or DryRunExecutionPlannerService(
            task_context_service=self.task_context_service,
            approval_policy_service=self.approval_policy_service,
            permission_policy_service=self.permission_policy_service,
        )

    async def preview_checklist(
        self,
        session: AsyncSession,
        task_id: UUID,
        requested_action_class: str = "read_only",
        *,
        sandbox_defined: bool = False,
        rollback_defined: bool = False,
        observability_defined: bool = False,
        secret_handling_defined: bool = False,
    ) -> PreExecutionReviewChecklist:
        context = await self.task_context_service.get_task_context(session, task_id)
        permission_preview = self.permission_policy_service.preview_for_context(
            task_id=task_id,
            execution_readiness=context.execution_readiness,
            action_class=requested_action_class,
        )
        approval = self.approval_policy_service.evaluate_context(
            context,
            permission_preview,
        )
        dry_run = self.dry_run_planner_service.build_plan(context, approval)
        policy = self.permission_policy_service.classify_action(requested_action_class)
        return self.evaluate(
            context,
            approval,
            dry_run,
            policy,
            sandbox_defined=sandbox_defined,
            rollback_defined=rollback_defined,
            observability_defined=observability_defined,
            secret_handling_defined=secret_handling_defined,
        )

    def evaluate(
        self,
        context: TaskContextData,
        approval: ExecutionApprovalEligibility,
        dry_run: DryRunExecutionPlan,
        policy: PermissionPolicy,
        *,
        sandbox_defined: bool,
        rollback_defined: bool,
        observability_defined: bool,
        secret_handling_defined: bool,
    ) -> PreExecutionReviewChecklist:
        items = [
            self._item("briefing_gate_current", self._has_gate_continue(context, "briefing")),
            self._item("decomposition_gate_current", self._has_gate_continue(context, "decomposition")),
            self._item("execution_strategy_gate_current", self._has_gate_continue(context, "execution_strategy")),
            self._item("risk_gate_current", self._has_gate_continue(context, "risk")),
            self._item(
                "execution_readiness_candidate",
                bool(context.execution_readiness["is_candidate"]),
            ),
            self._item("approval_eligible", approval.decision == "approved_for_planning"),
            self._item("policy_allowed_for_planning", policy.decision == "allowed_for_planning"),
            self._item("context_hash_available", self._has_required_context_hashes(context)),
            self._item("dry_run_without_blockers", not dry_run.blockers),
            self._item("sandbox_defined", sandbox_defined),
            self._item("rollback_defined", rollback_defined),
            self._item("observability_defined", observability_defined),
            self._item("secret_handling_defined", secret_handling_defined),
            self._item("no_legacy_reactivation", True),
            self._item("no_implicit_git", True),
        ]
        blockers = [item.blocker for item in items if item.blocker is not None]

        return PreExecutionReviewChecklist(
            task_id=context.task.id,
            checklist_version=PRE_EXECUTION_CHECKLIST_VERSION,
            ready_for_runtime_milestone=not blockers,
            items=items,
            blockers=blockers,
            creates_approval=False,
            creates_execution=False,
            creates_operation=False,
            creates_gate_decision=False,
            changes_task_status=False,
            calls_runtime=False,
        )

    def _item(self, key: str, passed: bool) -> PreExecutionChecklistItem:
        return PreExecutionChecklistItem(
            key=key,
            passed=passed,
            blocker=None if passed else key,
        )

    def _has_gate_continue(self, context: TaskContextData, gate: str) -> bool:
        gate_decision = context.active_gates.get(gate)
        return (
            gate_decision is not None
            and gate_decision.status == "active"
            and gate_decision.decision == "continue"
        )

    def _has_required_context_hashes(self, context: TaskContextData) -> bool:
        for gate in ("briefing", "decomposition", "execution_strategy", "risk"):
            gate_decision = context.active_gates.get(gate)
            if (
                gate_decision is None
                or gate_decision.status != "active"
                or gate_decision.decision != "continue"
                or not getattr(gate_decision, "context_snapshot_hash", None)
            ):
                return False
        return True
