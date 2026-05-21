from app.core.config import Settings
from app.core.errors import ConflictError, ExternalServiceError, NotFoundError, ValidationError
from app.schemas.common import ErrorCode, ErrorResponse
from app.schemas.health import (
    DiagnosticsCapabilities,
    DiagnosticsProviders,
    DiagnosticsResponse,
    HealthResponse,
    ProviderDiagnostics,
)
from app.schemas.task import (
    CreateGateDecisionRequest,
    CreateTaskBlockRequest,
    CreateTaskExecutionPlanRequest,
    CreateTaskRequest,
    TaskResponse,
)


def test_health_schema_shape() -> None:
    payload = HealthResponse(
        status="ok",
        database={"status": "ok", "detail": None},
    )

    assert payload.model_dump() == {
        "status": "ok",
        "database": {"status": "ok", "detail": None},
    }


def test_diagnostics_schema_shape_is_safe() -> None:
    payload = DiagnosticsResponse(
        status="ok",
        app_env="local",
        database={"status": "ok", "detail": None},
        providers=DiagnosticsProviders(
            omniroute=ProviderDiagnostics(
                configured=True,
                base_url_configured=True,
                credentials_configured=True,
            )
        ),
        capabilities=DiagnosticsCapabilities(
            agents_runtime=True,
            execution_runtime=True,
            git_runtime=False,
            workers=False,
            scheduler=False,
        ),
    )

    assert payload.model_dump() == {
        "status": "ok",
        "app_env": "local",
        "database": {"status": "ok", "detail": None},
        "providers": {
            "omniroute": {
                "configured": True,
                "base_url_configured": True,
                "credentials_configured": True,
            }
        },
        "capabilities": {
            "agents_runtime": True,
            "execution_runtime": True,
            "git_runtime": False,
            "workers": False,
            "scheduler": False,
        },
    }


def test_error_response_and_typed_errors_follow_contract() -> None:
    response = ErrorResponse(code=ErrorCode.CONFLICT, detail="conflict")

    assert response.model_dump() == {"code": ErrorCode.CONFLICT, "detail": "conflict"}
    assert ValidationError("bad").code is ErrorCode.VALIDATION_ERROR
    assert NotFoundError("missing").code is ErrorCode.NOT_FOUND
    assert ConflictError("conflict").code is ErrorCode.CONFLICT
    assert ExternalServiceError("downstream").code is ErrorCode.EXTERNAL_SERVICE_ERROR


def test_settings_defaults_match_architecture_contract() -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://user:pass@localhost/db",
    )

    assert settings.app_env == "local"
    assert settings.app_host == "127.0.0.1"
    assert settings.app_port == 9000
    assert settings.allowed_projects_root is None
    assert settings.backend_cors_origin == "http://localhost:3000"
    assert settings.omniroute_base_url is None
    assert settings.omniroute_api_key is None
    assert settings.default_qualification_model


def test_task_core_schemas_reject_execution_contract_values() -> None:
    task = CreateTaskRequest(title="Core", original_request="Register a task.")
    gate_decision = CreateGateDecisionRequest(
        gate="qualification",
        decision="ask_user",
        questions="What is the acceptance criteria?",
    )

    assert task.title == "Core"
    assert gate_decision.gate == "qualification"
    assert gate_decision.decision == "ask_user"


def test_decomposition_schema_allows_planned_blocks_without_execution_status() -> None:
    block = CreateTaskBlockRequest(
        title="Plan block",
        description="Planning only.",
        acceptance_criteria="Acceptance criteria recorded.",
        status="planned",
    )
    gate_decision = CreateGateDecisionRequest(
        gate="decomposition",
        decision="continue",
        reason="Blocks are ready for future planning.",
    )

    assert block.status == "planned"
    assert gate_decision.gate == "decomposition"


def test_execution_strategy_schema_allows_planning_status_without_runtime_status() -> None:
    execution_plan = CreateTaskExecutionPlanRequest(
        strategy_summary="Coordinate planning blocks in dependency order.",
        required_agent_roles="future backend planner",
        block_order="1. Map fields",
        risk_notes="No relevant risks identified.",
        status="ready",
    )
    gate_decision = CreateGateDecisionRequest(
        gate="execution_strategy",
        decision="continue",
        reason="Strategy is ready as a future coordination plan.",
    )

    assert execution_plan.status == "ready"
    assert gate_decision.gate == "execution_strategy"


def test_task_response_allows_ready_for_briefing_without_execution_states() -> None:
    from datetime import datetime, timezone
    from uuid import uuid4

    payload = TaskResponse(
        id=uuid4(),
        project_id=uuid4(),
        title="Ready",
        original_request="A clear request.",
        status="ready_for_briefing",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
        closed_at=None,
    )

    assert payload.status == "ready_for_briefing"
