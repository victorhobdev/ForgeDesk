from app.core.config import Settings
from app.core.errors import ConflictError, ExternalServiceError, NotFoundError, ValidationError
from app.schemas.ask import AskRequest
from app.schemas.common import ErrorCode, ErrorResponse, ExecutionMode
from app.schemas.health import HealthResponse
from app.schemas.message import CreateMessageRequest
from pydantic import ValidationError as PydanticValidationError


def test_health_schema_shape() -> None:
    payload = HealthResponse(
        status="ok",
        database={"status": "ok", "detail": None},
        swe_af={
            "status": "disabled",
            "detail": "SWE health checks disabled by configuration.",
            "control_plane": {
                "status": "disabled",
                "detail": "SWE health checks disabled by configuration.",
            },
            "planner": {
                "status": "disabled",
                "detail": "SWE health checks disabled by configuration.",
            },
            "fast": {
                "status": "disabled",
                "detail": "SWE health checks disabled by configuration.",
            },
        },
    )

    assert payload.model_dump() == {
        "status": "ok",
        "database": {"status": "ok", "detail": None},
        "swe_af": {
            "status": "disabled",
            "detail": "SWE health checks disabled by configuration.",
            "control_plane": {
                "status": "disabled",
                "detail": "SWE health checks disabled by configuration.",
            },
            "planner": {
                "status": "disabled",
                "detail": "SWE health checks disabled by configuration.",
            },
            "fast": {
                "status": "disabled",
                "detail": "SWE health checks disabled by configuration.",
            },
        },
    }


def test_execution_mode_accepts_only_safe_run() -> None:
    assert ExecutionMode.SAFE_RUN.value == "safe_run"

    try:
        ExecutionMode("plan")
    except ValueError as exc:
        assert "plan" in str(exc)
    else:
        raise AssertionError("ExecutionMode unexpectedly accepted a widened public mode")


def test_create_message_request_requires_execution_when_requested() -> None:
    try:
        CreateMessageRequest(role="user", content="Ship it", create_execution=True)
    except PydanticValidationError as exc:
        assert "execution is required when create_execution is true" in str(exc)
    else:
        raise AssertionError("CreateMessageRequest accepted missing execution payload")


def test_create_message_request_rejects_execution_without_flag() -> None:
    try:
        CreateMessageRequest(
            role="user",
            content="Ship it",
            create_execution=False,
            execution={"mode": "safe_run"},
        )
    except PydanticValidationError as exc:
        assert "execution must be omitted when create_execution is false" in str(exc)
    else:
        raise AssertionError("CreateMessageRequest accepted execution payload without flag")


def test_create_message_request_allows_safe_run_pairing() -> None:
    payload = CreateMessageRequest(
        role="user",
        content="Ship it",
        create_execution=True,
        execution={"mode": "safe_run", "model": "omniroute/cx/gpt-5.4"},
    )

    assert payload.execution is not None
    assert payload.execution.mode is ExecutionMode.SAFE_RUN


def test_ask_request_accepts_optional_files_and_model() -> None:
    payload = AskRequest(
        project_id="00000000-0000-0000-0000-000000000001",
        prompt="Read README.md",
        file_paths=["README.md"],
        model="cx/gpt-5.4",
    )

    assert payload.prompt == "Read README.md"
    assert payload.file_paths == ["README.md"]
    assert payload.model == "cx/gpt-5.4"


def test_error_response_and_typed_errors_follow_contract() -> None:
    response = ErrorResponse(code=ErrorCode.CONFLICT, detail="conflict")

    assert response.model_dump() == {"code": ErrorCode.CONFLICT, "detail": "conflict"}
    assert ValidationError("bad").code is ErrorCode.VALIDATION_ERROR
    assert NotFoundError("missing").code is ErrorCode.NOT_FOUND
    assert ConflictError("conflict").code is ErrorCode.CONFLICT
    assert ExternalServiceError("downstream").code is ErrorCode.EXTERNAL_SERVICE_ERROR


def test_settings_defaults_match_architecture_contract() -> None:
    settings = Settings(
        database_url="postgresql+asyncpg://user:pass@localhost/db",
        omniroute_base_url=None,
        omniroute_api_key=None,
    )

    assert settings.app_env == "local"
    assert settings.app_host == "127.0.0.1"
    assert settings.app_port == 9000
    assert settings.swe_af_base_url == "http://localhost:8080"
    assert settings.swe_planner_health_url == "http://localhost:8003/health"
    assert settings.swe_fast_health_url == "http://localhost:8004/health"
    assert settings.swe_health_enabled is True
    assert settings.default_runtime == "open_code"
    assert settings.default_model == "omniroute/cx/gpt-5.4"
    assert settings.omniroute_base_url is None
    assert settings.omniroute_api_key is None
    assert settings.default_ask_model == "cx/gpt-5.4"
    assert settings.ask_context_max_bytes == 24000
    assert settings.allowed_projects_root is None
    assert settings.backend_cors_origin == "http://localhost:3000"
