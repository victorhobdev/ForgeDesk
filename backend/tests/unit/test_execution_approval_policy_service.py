from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from app.services.execution_approval_policy_service import (
    APPROVAL_GATE_NAME,
    ExecutionApprovalPolicyService,
    REQUIRED_APPROVAL_GATES,
)


REPO_ROOT = Path(__file__).resolve().parents[3]


def _gate(decision: str = "continue", status: str = "active"):
    return SimpleNamespace(decision=decision, status=status)


def _policy(
    *,
    decision: str = "allowed_for_planning",
    requires_human_approval: bool = False,
    action_class: str = "read_only",
):
    return SimpleNamespace(
        action_class=action_class,
        decision=decision,
        requires_human_approval=requires_human_approval,
        policy_version="p29-tool-permission-matrix-v1",
    )


def _context(
    *,
    active_overrides: dict[str, object | None] | None = None,
    missing_requirements: list[str] | None = None,
    blocking_reasons: list[str] | None = None,
    requires_human_approval: bool = False,
    superseded: set[str] | None = None,
):
    active_gates = {gate: _gate() for gate in REQUIRED_APPROVAL_GATES}
    if active_overrides:
        active_gates.update(active_overrides)

    superseded = superseded or set()
    return SimpleNamespace(
        task=SimpleNamespace(id=uuid4()),
        active_gates=active_gates,
        superseded_gates_summary={gate: (1 if gate in superseded else 0) for gate in REQUIRED_APPROVAL_GATES},
        execution_readiness={
            "is_candidate": not missing_requirements and not blocking_reasons and not requires_human_approval,
            "missing_requirements": missing_requirements or [],
            "blocking_reasons": blocking_reasons or [],
            "requires_human_approval": requires_human_approval,
        },
    )


def test_execution_approval_eligibility_is_false_when_required_gate_is_missing() -> None:
    service = ExecutionApprovalPolicyService()
    context = _context(
        active_overrides={"risk": None},
        missing_requirements=["risk_gate"],
    )

    result = service.evaluate_context(context, _policy())

    assert result.gate == APPROVAL_GATE_NAME
    assert result.eligible is False
    assert result.decision == "not_eligible"
    assert "risk_gate" in result.missing_requirements
    assert result.creates_execution is False
    assert result.creates_operation is False
    assert result.creates_job is False


def test_execution_approval_eligibility_does_not_count_superseded_gates() -> None:
    service = ExecutionApprovalPolicyService()
    context = _context(
        active_overrides={"execution_strategy": None},
        missing_requirements=["execution_strategy_gate"],
        superseded={"execution_strategy"},
    )

    result = service.evaluate_context(context, _policy())

    assert result.eligible is False
    assert result.decision == "not_eligible"
    assert "execution_strategy_gate" in result.missing_requirements
    assert "execution_strategy_gate_has_only_superseded_history" in result.blocking_reasons


def test_execution_approval_eligibility_is_false_when_risk_requires_human() -> None:
    service = ExecutionApprovalPolicyService()
    context = _context(
        active_overrides={"risk": _gate(decision="needs_human")},
        blocking_reasons=["risk gate needs human review"],
        requires_human_approval=True,
    )

    result = service.evaluate_context(context, _policy())

    assert result.eligible is False
    assert result.requires_human_approval is True
    assert "risk_gate" in result.missing_requirements
    assert "execution_readiness_requires_human_approval" in result.blocking_reasons


def test_execution_approval_eligibility_is_blocked_when_risk_is_blocked() -> None:
    service = ExecutionApprovalPolicyService()
    context = _context(
        active_overrides={"risk": _gate(decision="blocked")},
        blocking_reasons=["risk gate is blocked"],
    )

    result = service.evaluate_context(context, _policy())

    assert result.eligible is False
    assert result.decision == "blocked"
    assert "risk_gate" in result.missing_requirements
    assert "risk gate is blocked" in result.blocking_reasons


def test_execution_approval_eligibility_is_false_when_policy_requires_approval() -> None:
    service = ExecutionApprovalPolicyService()
    context = _context()

    result = service.evaluate_context(
        context,
        _policy(
            action_class="write_project_files",
            decision="requires_human_approval",
            requires_human_approval=True,
        ),
    )

    assert result.eligible is False
    assert result.decision == "needs_human"
    assert result.permission_decision == "requires_human_approval"
    assert "permission_policy_requires_human_approval" in result.blocking_reasons
    assert result.uses_execution_readiness_as_authority is False


def test_execution_approval_eligibility_is_blocked_when_policy_blocks_action() -> None:
    service = ExecutionApprovalPolicyService()
    context = _context()

    result = service.evaluate_context(
        context,
        _policy(
            action_class="deploy",
            decision="blocked",
            requires_human_approval=True,
        ),
    )

    assert result.eligible is False
    assert result.decision == "blocked"
    assert "permission_policy_blocked" in result.blocking_reasons


def test_execution_approval_can_only_approve_planning_when_inputs_are_current() -> None:
    service = ExecutionApprovalPolicyService()
    context = _context()

    result = service.evaluate_context(context, _policy())

    assert result.eligible is True
    assert result.decision == "approved_for_planning"
    assert result.execution_readiness_candidate is True
    assert result.uses_execution_readiness_as_authority is False
    assert result.creates_execution is False
    assert result.creates_operation is False
    assert result.creates_job is False


def test_execution_approval_service_has_no_runtime_or_provider_calls() -> None:
    source = (REPO_ROOT / "backend" / "app" / "services" / "execution_approval_policy_service.py").read_text()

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
