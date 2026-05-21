from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from app.services.permission_policy_service import PermissionPolicyService
from app.services.pre_execution_review_checklist_service import PreExecutionReviewChecklistService


REPO_ROOT = Path(__file__).resolve().parents[3]


def _gate(decision: str = "continue", status: str = "active", hash_value: str | None = "hash"):
    return SimpleNamespace(decision=decision, status=status, context_snapshot_hash=hash_value)


def _context(
    *,
    active_overrides: dict[str, object | None] | None = None,
    is_candidate: bool = True,
):
    active_gates = {
        "briefing": _gate(),
        "decomposition": _gate(),
        "execution_strategy": _gate(),
        "risk": _gate(),
    }
    if active_overrides:
        active_gates.update(active_overrides)
    return SimpleNamespace(
        task=SimpleNamespace(id=uuid4(), status="briefing_ready"),
        active_gates=active_gates,
        execution_readiness={"is_candidate": is_candidate},
    )


def _approval(decision: str = "approved_for_planning"):
    return SimpleNamespace(decision=decision)


def _dry_run(blockers: list[str] | None = None):
    return SimpleNamespace(blockers=blockers or [])


def _policy(action_class: str = "read_only"):
    return PermissionPolicyService().classify_action(action_class)


def _evaluate_ready_defaults(
    service: PreExecutionReviewChecklistService,
    *,
    context=None,
    approval=None,
    dry_run=None,
    policy=None,
    sandbox_defined: bool = True,
    rollback_defined: bool = True,
    observability_defined: bool = True,
    secret_handling_defined: bool = True,
):
    return service.evaluate(
        context or _context(),
        approval or _approval(),
        dry_run or _dry_run(),
        policy or _policy(),
        sandbox_defined=sandbox_defined,
        rollback_defined=rollback_defined,
        observability_defined=observability_defined,
        secret_handling_defined=secret_handling_defined,
    )


def test_pre_execution_checklist_false_when_approval_is_missing() -> None:
    service = PreExecutionReviewChecklistService()

    checklist = _evaluate_ready_defaults(service, approval=_approval("not_eligible"))

    assert checklist.ready_for_runtime_milestone is False
    assert "approval_eligible" in checklist.blockers
    assert checklist.creates_approval is False
    assert checklist.creates_execution is False


def test_pre_execution_checklist_false_when_policy_is_not_allowed() -> None:
    service = PreExecutionReviewChecklistService()

    checklist = _evaluate_ready_defaults(service, policy=_policy("file_write"))

    assert checklist.ready_for_runtime_milestone is False
    assert "policy_allowed_for_planning" in checklist.blockers


def test_pre_execution_checklist_false_without_sandbox_and_rollback() -> None:
    service = PreExecutionReviewChecklistService()

    checklist = _evaluate_ready_defaults(
        service,
        sandbox_defined=False,
        rollback_defined=False,
    )

    assert checklist.ready_for_runtime_milestone is False
    assert "sandbox_defined" in checklist.blockers
    assert "rollback_defined" in checklist.blockers


def test_pre_execution_checklist_false_when_required_gate_is_superseded_or_missing() -> None:
    service = PreExecutionReviewChecklistService()
    context = _context(
        active_overrides={"risk": _gate(status="superseded")},
        is_candidate=False,
    )

    checklist = _evaluate_ready_defaults(service, context=context)

    assert checklist.ready_for_runtime_milestone is False
    assert "risk_gate_current" in checklist.blockers
    assert "execution_readiness_candidate" in checklist.blockers


def test_pre_execution_checklist_requires_hashes_for_all_required_gates() -> None:
    service = PreExecutionReviewChecklistService()
    context = _context(active_overrides={"risk": _gate(hash_value=None)})

    checklist = _evaluate_ready_defaults(service, context=context)

    assert checklist.ready_for_runtime_milestone is False
    assert "context_hash_available" in checklist.blockers


def test_pre_execution_checklist_true_still_does_not_execute() -> None:
    service = PreExecutionReviewChecklistService()

    checklist = _evaluate_ready_defaults(service)

    assert checklist.ready_for_runtime_milestone is True
    assert checklist.creates_approval is False
    assert checklist.creates_execution is False
    assert checklist.creates_operation is False
    assert checklist.creates_gate_decision is False
    assert checklist.changes_task_status is False
    assert checklist.calls_runtime is False


def test_pre_execution_checklist_service_has_no_runtime_or_git_calls() -> None:
    source = (REPO_ROOT / "backend" / "app" / "services" / "pre_execution_review_checklist_service.py").read_text()

    for forbidden in (
        "subprocess",
        "os.system",
        "Popen",
        "asyncio.create_subprocess",
        "git_service",
        "httpx",
        "requests",
        "celery",
        "rq",
        "agent.run",
    ):
        assert forbidden not in source
