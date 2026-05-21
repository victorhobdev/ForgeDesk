from types import SimpleNamespace
from uuid import uuid4

from app.services.runtime_alpha_policy_service import RuntimeAlphaPolicyService


def _intent_view(
    *,
    action_class: str = "read_only",
    effective_stale: bool = False,
    approval_decision: str = "approved_for_planning",
    permission_decision: str = "allowed_for_planning",
    request_status: str = "approved_for_planning",
    operation_status: str = "approved_for_planning",
    request_validity: str = "current",
    operation_validity: str = "current",
    approval_scope: str = "planning_only",
):
    task_id = uuid4()
    project_id = uuid4()
    return SimpleNamespace(
        request=SimpleNamespace(
            id=uuid4(),
            task_id=task_id,
            project_id=project_id,
            requested_action_class=action_class,
            status=request_status,
            validity_status=request_validity,
        ),
        operation=SimpleNamespace(
            id=uuid4(),
            task_id=task_id,
            project_id=project_id,
            requested_action_class=action_class,
            status=operation_status,
            validity_status=operation_validity,
        ),
        approval_record=SimpleNamespace(
            id=uuid4(),
            task_id=task_id,
            project_id=project_id,
            requested_action_class=action_class,
            decision=approval_decision,
            approval_scope=approval_scope,
            permission_decision=permission_decision,
        ),
        stale_flags=SimpleNamespace(
            current_context_hash="a" * 64,
            approved_context_hash="a" * 64,
            effective_stale=effective_stale,
        ),
    )


def test_runtime_alpha_allows_only_current_read_only_intent() -> None:
    preflight = RuntimeAlphaPolicyService().evaluate_intent(_intent_view())

    assert preflight.allowed is True
    assert preflight.blockers == []
    assert preflight.runtime_enabled is True
    assert preflight.sandbox_required is True
    assert preflight.logs_required is True
    assert preflight.artifacts_required is True
    assert preflight.working_tree_write_allowed is False
    assert preflight.shell_allowed is False
    assert preflight.git_allowed is False
    assert preflight.network_allowed is False
    assert preflight.secrets_allowed is False
    assert preflight.queue_allowed is False
    assert preflight.patch_application_allowed is False


def test_runtime_alpha_blocks_stale_context() -> None:
    preflight = RuntimeAlphaPolicyService().evaluate_intent(
        _intent_view(effective_stale=True)
    )

    assert preflight.allowed is False
    assert "context_stale" in preflight.blockers


def test_runtime_alpha_blocks_non_read_only_action() -> None:
    preflight = RuntimeAlphaPolicyService().evaluate_intent(
        _intent_view(action_class="write_project_files", permission_decision="requires_human_approval")
    )

    assert preflight.allowed is False
    assert "action_not_allowed_in_runtime_alpha" in preflight.blockers
    assert "policy_not_allowed_in_current_runtime" in preflight.blockers


def test_runtime_alpha_does_not_treat_planning_approval_as_unrestricted_authority() -> None:
    preflight = RuntimeAlphaPolicyService().evaluate_intent(
        _intent_view(request_status="blocked", operation_status="blocked")
    )

    assert preflight.allowed is False
    assert "request_not_approved_for_planning" in preflight.blockers
    assert "operation_not_approved_for_planning" in preflight.blockers


def test_runtime_alpha_blocks_action_class_mismatch_between_records() -> None:
    intent_view = _intent_view()
    intent_view.operation.requested_action_class = "write_project_files"

    preflight = RuntimeAlphaPolicyService().evaluate_intent(intent_view)

    assert preflight.allowed is False
    assert "operation_request_action_mismatch" in preflight.blockers
