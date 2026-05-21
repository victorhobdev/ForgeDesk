from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.services.permission_policy_service import PermissionPolicyService


RUNTIME_ALPHA_POLICY_VERSION = "runtime-alpha-policy-v1"
ALLOWED_RUNTIME_ALPHA_ACTIONS = {"read_only"}


@dataclass(frozen=True)
class RuntimeAlphaPreflight:
    allowed: bool
    blockers: list[str]
    policy_version: str
    runtime_enabled: bool
    sandbox_required: bool
    logs_required: bool
    artifacts_required: bool
    working_tree_write_allowed: bool
    shell_allowed: bool
    git_allowed: bool
    network_allowed: bool
    secrets_allowed: bool
    queue_allowed: bool
    patch_application_allowed: bool


class RuntimeAlphaPolicyService:
    def __init__(self, permission_policy_service: PermissionPolicyService | None = None):
        self.permission_policy_service = permission_policy_service or PermissionPolicyService()

    def evaluate_intent(self, intent_view: Any) -> RuntimeAlphaPreflight:
        request = intent_view.request
        operation = intent_view.operation
        approval_record = intent_view.approval_record
        permission_policy = self.permission_policy_service.classify_action(
            request.requested_action_class
        )
        blockers: list[str] = []

        if intent_view.stale_flags.effective_stale:
            blockers.append("context_stale")
        if approval_record.approval_scope != "planning_only":
            blockers.append("approval_scope_not_supported")
        if approval_record.decision != "approved_for_planning":
            blockers.append("approval_not_granted")
        if approval_record.permission_decision != "allowed_for_planning":
            blockers.append("permission_not_allowed_for_planning")
        if request.status != "approved_for_planning":
            blockers.append("request_not_approved_for_planning")
        if operation.status != "approved_for_planning":
            blockers.append("operation_not_approved_for_planning")
        if request.validity_status != "current" or operation.validity_status != "current":
            blockers.append("intent_not_current")
        if request.requested_action_class not in ALLOWED_RUNTIME_ALPHA_ACTIONS:
            blockers.append("action_not_allowed_in_runtime_alpha")
        if approval_record.requested_action_class != request.requested_action_class:
            blockers.append("approval_request_action_mismatch")
        if operation.requested_action_class != request.requested_action_class:
            blockers.append("operation_request_action_mismatch")
        if not permission_policy.allowed_in_current_runtime:
            blockers.append("policy_not_allowed_in_current_runtime")
        if not permission_policy.requires_sandbox:
            blockers.append("policy_must_require_sandbox")
        if not permission_policy.requires_logging:
            blockers.append("policy_must_require_logging")
        if permission_policy.is_destructive:
            blockers.append("destructive_action_not_allowed_in_runtime_alpha")

        return RuntimeAlphaPreflight(
            allowed=not blockers,
            blockers=blockers,
            policy_version=RUNTIME_ALPHA_POLICY_VERSION,
            runtime_enabled=True,
            sandbox_required=True,
            logs_required=True,
            artifacts_required=True,
            working_tree_write_allowed=False,
            shell_allowed=False,
            git_allowed=False,
            network_allowed=False,
            secrets_allowed=False,
            queue_allowed=False,
            patch_application_allowed=False,
        )
