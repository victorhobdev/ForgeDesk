from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.execution_approval_policy_service import (
    ExecutionApprovalEligibility,
    ExecutionApprovalPolicyService,
)
from app.services.permission_policy_service import PermissionPolicyService
from app.services.task_context_service import TaskContextData, TaskContextService


DRY_RUN_PLANNER_VERSION = "p28-dry-run-execution-planner-v1"


@dataclass(frozen=True)
class DryRunExecutionStep:
    step_id: str
    title: str
    action_class: str
    permission_decision: str
    requires_approval: bool
    is_destructive: bool
    blocker: str | None
    will_execute: bool = False


@dataclass(frozen=True)
class DryRunExecutionPlan:
    task_id: UUID
    planner_version: str
    approval_decision: str
    execution_readiness_candidate: bool
    missing_requirements: list[str]
    blockers: list[str]
    required_permissions: list[str]
    steps: list[DryRunExecutionStep]
    creates_execution: bool
    creates_operation: bool
    creates_gate_decision: bool
    creates_task_event: bool
    changes_task_status: bool
    reads_project_files: bool
    calls_runtime: bool


class DryRunExecutionPlannerService:
    def __init__(
        self,
        task_context_service: TaskContextService | None = None,
        approval_policy_service: ExecutionApprovalPolicyService | None = None,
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

    async def preview_dry_run(
        self,
        session: AsyncSession,
        task_id: UUID,
        requested_action_class: str = "write_project_files",
    ) -> DryRunExecutionPlan:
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
        return self.build_plan(context, approval)

    def build_plan(
        self,
        context: TaskContextData,
        approval: ExecutionApprovalEligibility,
    ) -> DryRunExecutionPlan:
        missing_requirements = self._missing_requirements(context, approval)
        blockers = self._blockers(context, approval)
        steps = self._steps(blockers)
        blockers = self._blockers_with_step_blockers(blockers, steps)

        return DryRunExecutionPlan(
            task_id=context.task.id,
            planner_version=DRY_RUN_PLANNER_VERSION,
            approval_decision=approval.decision,
            execution_readiness_candidate=bool(context.execution_readiness["is_candidate"]),
            missing_requirements=missing_requirements,
            blockers=blockers,
            required_permissions=sorted({step.action_class for step in steps}),
            steps=steps,
            creates_execution=False,
            creates_operation=False,
            creates_gate_decision=False,
            creates_task_event=False,
            changes_task_status=False,
            reads_project_files=False,
            calls_runtime=False,
        )

    def _blockers_with_step_blockers(
        self,
        blockers: list[str],
        steps: list[DryRunExecutionStep],
    ) -> list[str]:
        combined = list(blockers)
        for step in steps:
            if step.blocker is not None and step.blocker not in combined:
                combined.append(step.blocker)
        return combined

    def _missing_requirements(
        self,
        context: TaskContextData,
        approval: ExecutionApprovalEligibility,
    ) -> list[str]:
        requirements: list[str] = []
        for requirement in context.execution_readiness["missing_requirements"]:
            if requirement not in requirements:
                requirements.append(requirement)
        for requirement in approval.missing_requirements:
            if requirement not in requirements:
                requirements.append(requirement)
        return requirements

    def _blockers(
        self,
        context: TaskContextData,
        approval: ExecutionApprovalEligibility,
    ) -> list[str]:
        blockers: list[str] = []

        if not context.execution_readiness["is_candidate"]:
            blockers.append("execution_readiness_incomplete")

        for reason in context.execution_readiness["blocking_reasons"]:
            if reason not in blockers:
                blockers.append(reason)

        if approval.decision != "approved_for_planning":
            blockers.append("execution_approval_not_granted")

        for reason in approval.blocking_reasons:
            if reason not in blockers:
                blockers.append(reason)

        if approval.permission_decision != "allowed_for_planning":
            policy_blocker = f"permission_policy_{approval.permission_decision}"
            if policy_blocker not in blockers:
                blockers.append(policy_blocker)

        return blockers

    def _steps(self, blockers: list[str]) -> list[DryRunExecutionStep]:
        return [
            self._step(
                step_id="check_context",
                title="Check current TaskContext snapshot.",
                action_class="read_only",
                blocker=None,
            ),
            self._step(
                step_id="confirm_approval",
                title="Confirm execution approval eligibility.",
                action_class="read_only",
                blocker="execution_approval_not_granted"
                if "execution_approval_not_granted" in blockers
                else None,
            ),
            self._step(
                step_id="prepare_future_file_changes",
                title="Prepare future file write scope without reading or writing project files.",
                action_class="write_project_files",
                blocker="permission_policy_requires_human_approval",
            ),
            self._step(
                step_id="prepare_future_tests",
                title="Prepare future test command list without running tests.",
                action_class="run_tests",
                blocker="permission_policy_requires_human_approval",
            ),
            self._step(
                step_id="prepare_future_review",
                title="Prepare future review evidence list without calling an agent.",
                action_class="read_only",
                blocker=None,
            ),
        ]

    def _step(
        self,
        *,
        step_id: str,
        title: str,
        action_class: str,
        blocker: str | None,
    ) -> DryRunExecutionStep:
        policy = self.permission_policy_service.classify_action(action_class)
        return DryRunExecutionStep(
            step_id=step_id,
            title=title,
            action_class=action_class,
            permission_decision=policy.decision,
            requires_approval=policy.requires_human_approval,
            is_destructive=policy.is_destructive,
            blocker=blocker,
        )
