from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from app.services.dry_run_execution_planner_service import DryRunExecutionPlannerService


REPO_ROOT = Path(__file__).resolve().parents[3]


def _context(
    *,
    status: str = "briefing_ready",
    is_candidate: bool = True,
    missing_requirements: list[str] | None = None,
    blocking_reasons: list[str] | None = None,
):
    return SimpleNamespace(
        task=SimpleNamespace(id=uuid4(), status=status),
        execution_readiness={
            "is_candidate": is_candidate,
            "missing_requirements": missing_requirements or [],
            "blocking_reasons": blocking_reasons or [],
        },
    )


def _approval(
    *,
    decision: str = "approved_for_planning",
    missing_requirements: list[str] | None = None,
    blocking_reasons: list[str] | None = None,
    permission_decision: str = "allowed_for_planning",
):
    return SimpleNamespace(
        decision=decision,
        missing_requirements=missing_requirements or [],
        blocking_reasons=blocking_reasons or [],
        permission_decision=permission_decision,
    )


def test_dry_run_without_approval_returns_blockers() -> None:
    service = DryRunExecutionPlannerService()

    plan = service.build_plan(
        _context(),
        _approval(
            decision="not_eligible",
            missing_requirements=["risk_gate"],
        ),
    )

    assert plan.creates_execution is False
    assert plan.creates_operation is False
    assert "execution_approval_not_granted" in plan.blockers
    assert "risk_gate" in plan.missing_requirements
    assert any(step.step_id == "confirm_approval" and step.will_execute is False for step in plan.steps)


def test_dry_run_with_incomplete_readiness_returns_missing_requirements() -> None:
    service = DryRunExecutionPlannerService()

    plan = service.build_plan(
        _context(
            is_candidate=False,
            missing_requirements=["execution_plan", "risk_gate"],
            blocking_reasons=["risk gate is asking the user"],
        ),
        _approval(
            decision="not_eligible",
            missing_requirements=["risk_gate"],
        ),
    )

    assert plan.execution_readiness_candidate is False
    assert plan.missing_requirements == ["execution_plan", "risk_gate"]
    assert "execution_readiness_incomplete" in plan.blockers
    assert "risk gate is asking the user" in plan.blockers


def test_dry_run_with_destructive_future_steps_lists_permissions_and_blockers() -> None:
    service = DryRunExecutionPlannerService()

    plan = service.build_plan(_context(), _approval())
    write_step = next(step for step in plan.steps if step.action_class == "write_project_files")
    test_step = next(step for step in plan.steps if step.action_class == "run_tests")

    assert "write_project_files" in plan.required_permissions
    assert "run_tests" in plan.required_permissions
    assert write_step.is_destructive is True
    assert write_step.requires_approval is True
    assert write_step.blocker == "permission_policy_requires_human_approval"
    assert test_step.requires_approval is True
    assert test_step.will_execute is False
    assert "permission_policy_requires_human_approval" in plan.blockers


def test_dry_run_does_not_change_task_status_or_create_domain_records() -> None:
    service = DryRunExecutionPlannerService()
    context = _context(status="briefing_ready")

    plan = service.build_plan(context, _approval())

    assert context.task.status == "briefing_ready"
    assert plan.changes_task_status is False
    assert plan.creates_gate_decision is False
    assert plan.creates_task_event is False
    assert plan.reads_project_files is False
    assert plan.calls_runtime is False


def test_dry_run_planner_service_has_no_runtime_or_project_file_calls() -> None:
    source = (REPO_ROOT / "backend" / "app" / "services" / "dry_run_execution_planner_service.py").read_text()

    for forbidden in (
        "subprocess",
        "os.system",
        "Popen",
        "asyncio.create_subprocess",
        "git_service",
        "httpx",
        "requests",
        "open(",
        "Path(",
        "GateDecision",
        "TaskEvent",
        "agent.run",
    ):
        assert forbidden not in source
