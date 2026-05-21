from app.services.diagnostic_agent_service import DiagnosticAgentService


def test_diagnostic_agent_returns_structured_success_output() -> None:
    output = DiagnosticAgentService().run(
        context_hash="a" * 64,
        context_summary={
            "task_title": "Runtime alpha",
            "active_continue_gates": ["briefing", "decomposition", "execution_strategy", "risk"],
        },
        context_snapshot={
            "briefing": {"id": "briefing-id"},
            "task_blocks": [{"id": "block-id"}],
            "execution_plan": {"id": "plan-id"},
            "execution_readiness": {"is_candidate": True},
        },
    )

    assert output.agent_id == "diagnostic_agent"
    assert output.status == "succeeded"
    assert output.blockers == []
    assert "briefing_present" in output.findings
    assert output.context_hash == "a" * 64


def test_diagnostic_agent_reports_control_plane_blockers() -> None:
    output = DiagnosticAgentService().run(
        context_hash="a" * 64,
        context_summary={"task_title": "Runtime alpha", "active_continue_gates": []},
        context_snapshot={
            "briefing": None,
            "task_blocks": [],
            "execution_plan": None,
            "execution_readiness": {"is_candidate": False},
        },
    )

    assert output.status == "blocked"
    assert "briefing_missing" in output.blockers
    assert "task_blocks_missing" in output.blockers
    assert "execution_plan_missing" in output.blockers
    assert "execution_readiness_not_candidate" in output.blockers
    assert "risk_gate_not_continue" in output.blockers
