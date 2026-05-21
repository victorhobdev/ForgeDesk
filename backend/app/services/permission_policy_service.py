from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.task_context_service import TaskContextService


POLICY_VERSION = "p29-tool-permission-matrix-v1"


@dataclass(frozen=True)
class PermissionPolicy:
    decision: str
    reason: str
    requires_human_approval: bool
    is_destructive: bool
    requires_sandbox: bool
    requires_logging: bool
    requires_rollback_plan: bool
    allowed_in_dry_run: bool
    allowed_in_current_runtime: bool

    @property
    def requires_approval(self) -> bool:
        return self.requires_human_approval


@dataclass(frozen=True)
class PermissionPreview:
    task_id: UUID
    action_class: str
    decision: str
    reason: str
    requires_human_approval: bool
    is_destructive: bool
    execution_readiness_candidate: bool
    uses_execution_readiness_as_authority: bool
    requires_sandbox: bool
    requires_logging: bool
    requires_rollback_plan: bool
    allowed_in_dry_run: bool
    allowed_in_current_runtime: bool
    policy_version: str = POLICY_VERSION


ACTION_POLICIES = {
    "read_only": PermissionPolicy(
        decision="allowed_for_planning",
        reason="Read-only runtime alpha inspection is allowed only with sandboxing and logging.",
        requires_human_approval=False,
        is_destructive=False,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=False,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=True,
    ),
    "read_project_metadata": PermissionPolicy(
        decision="allowed_for_planning",
        reason="Project metadata may be used as planning context only.",
        requires_human_approval=False,
        is_destructive=False,
        requires_sandbox=False,
        requires_logging=True,
        requires_rollback_plan=False,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "read_project_files": PermissionPolicy(
        decision="allowed_for_planning",
        reason="Project file reads require a future sandboxed read policy before runtime use.",
        requires_human_approval=False,
        is_destructive=False,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=False,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "file_read": PermissionPolicy(
        decision="allowed_for_planning",
        reason="File reads are planning-only until a sandboxed file read tool exists.",
        requires_human_approval=False,
        is_destructive=False,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=False,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "write_project_files": PermissionPolicy(
        decision="requires_human_approval",
        reason="Writing project files requires a future approval gate and execution policy.",
        requires_human_approval=True,
        is_destructive=True,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=True,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "file_write": PermissionPolicy(
        decision="requires_human_approval",
        reason="File writes require future approval, sandboxing, logging, and rollback planning.",
        requires_human_approval=True,
        is_destructive=True,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=True,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "run_tests": PermissionPolicy(
        decision="requires_human_approval",
        reason="Running tests requires a future command execution policy.",
        requires_human_approval=True,
        is_destructive=False,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=False,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "run_commands": PermissionPolicy(
        decision="requires_human_approval",
        reason="Running commands requires a future command approval and execution plane.",
        requires_human_approval=True,
        is_destructive=True,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=True,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "run_arbitrary_command": PermissionPolicy(
        decision="requires_human_approval",
        reason="Arbitrary commands require future approval, sandboxing, logging, and rollback planning.",
        requires_human_approval=True,
        is_destructive=True,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=True,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "git_status": PermissionPolicy(
        decision="allowed_for_planning",
        reason="Git status is planning-only until a sandboxed Git read policy exists.",
        requires_human_approval=False,
        is_destructive=False,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=False,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "git_diff": PermissionPolicy(
        decision="allowed_for_planning",
        reason="Git diff is planning-only until a sandboxed Git read policy exists.",
        requires_human_approval=False,
        is_destructive=False,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=False,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "git_read": PermissionPolicy(
        decision="allowed_for_planning",
        reason="Git read operations are planning-only until a sandboxed Git read service exists.",
        requires_human_approval=False,
        is_destructive=False,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=False,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "git_branch": PermissionPolicy(
        decision="requires_human_approval",
        reason="Git branch operations require a future Git approval policy.",
        requires_human_approval=True,
        is_destructive=False,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=False,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "git_commit": PermissionPolicy(
        decision="requires_human_approval",
        reason="Git commit operations require a future Git approval policy.",
        requires_human_approval=True,
        is_destructive=True,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=True,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "git_push": PermissionPolicy(
        decision="requires_human_approval",
        reason="Git push operations require explicit future approval and are not available now.",
        requires_human_approval=True,
        is_destructive=True,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=True,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "git_write": PermissionPolicy(
        decision="requires_human_approval",
        reason="Git write operations require future approval, sandboxing, logging, and rollback planning.",
        requires_human_approval=True,
        is_destructive=True,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=True,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "network_access": PermissionPolicy(
        decision="requires_human_approval",
        reason="Network access requires future approval and egress policy.",
        requires_human_approval=True,
        is_destructive=False,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=False,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "network": PermissionPolicy(
        decision="requires_human_approval",
        reason="Network access requires future approval and egress policy.",
        requires_human_approval=True,
        is_destructive=False,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=False,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "secret_access": PermissionPolicy(
        decision="blocked",
        reason="Secret access is blocked until a secrets policy and manager exist.",
        requires_human_approval=True,
        is_destructive=True,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=False,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "secrets_access": PermissionPolicy(
        decision="blocked",
        reason="Secrets access is blocked until a secrets policy and manager exist.",
        requires_human_approval=True,
        is_destructive=True,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=False,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "deploy": PermissionPolicy(
        decision="blocked",
        reason="Deploy is outside the current Control Plane scope.",
        requires_human_approval=True,
        is_destructive=True,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=True,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "rollback": PermissionPolicy(
        decision="requires_human_approval",
        reason="Rollback requires future approval, observability, and containment policy.",
        requires_human_approval=True,
        is_destructive=True,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=True,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
    "external_executor": PermissionPolicy(
        decision="blocked",
        reason="External executors are blocked until execution runtime and approval contracts exist.",
        requires_human_approval=True,
        is_destructive=True,
        requires_sandbox=True,
        requires_logging=True,
        requires_rollback_plan=True,
        allowed_in_dry_run=True,
        allowed_in_current_runtime=False,
    ),
}

UNKNOWN_ACTION_POLICY = PermissionPolicy(
    decision="blocked",
    reason="Unknown action class is blocked by default.",
    requires_human_approval=True,
    is_destructive=True,
    requires_sandbox=True,
    requires_logging=True,
    requires_rollback_plan=True,
    allowed_in_dry_run=True,
    allowed_in_current_runtime=False,
)


class PermissionPolicyService:
    def __init__(self, task_context_service: TaskContextService | None = None):
        self.task_context_service = task_context_service or TaskContextService()

    async def preview_permission(
        self,
        session: AsyncSession,
        task_id: UUID,
        action_class: str,
    ) -> PermissionPreview:
        context = await self.task_context_service.get_task_context(session, task_id)
        return self.preview_for_context(
            task_id=task_id,
            execution_readiness=context.execution_readiness,
            action_class=action_class,
        )

    def preview_for_context(
        self,
        *,
        task_id: UUID,
        execution_readiness: dict,
        action_class: str,
    ) -> PermissionPreview:
        policy = self.classify_action(action_class)
        return PermissionPreview(
            task_id=task_id,
            action_class=action_class,
            decision=policy.decision,
            reason=policy.reason,
            requires_human_approval=policy.requires_human_approval,
            is_destructive=policy.is_destructive,
            execution_readiness_candidate=bool(execution_readiness["is_candidate"]),
            uses_execution_readiness_as_authority=False,
            requires_sandbox=policy.requires_sandbox,
            requires_logging=policy.requires_logging,
            requires_rollback_plan=policy.requires_rollback_plan,
            allowed_in_dry_run=policy.allowed_in_dry_run,
            allowed_in_current_runtime=policy.allowed_in_current_runtime,
        )

    def classify_action(self, action_class: str) -> PermissionPolicy:
        return ACTION_POLICIES.get(action_class, UNKNOWN_ACTION_POLICY)
