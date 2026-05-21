from pathlib import Path
from typing import get_args

from app.api.router import api_router
from app.schemas.task import TaskExecutionPlanStatus, TaskStatus


REPO_ROOT = Path(__file__).resolve().parents[3]
CONTRACT_PATH = REPO_ROOT / "docs" / "EXECUTION_OPERATION_MODEL.md"


def _contract_text() -> str:
    return CONTRACT_PATH.read_text(encoding="utf-8")


def test_execution_operation_model_contract_exists_without_runtime() -> None:
    text = _contract_text().lower()

    assert CONTRACT_PATH.exists()
    assert "milestone d cria persistencia de intencao" in text
    assert "ele nao cria runtime" in text
    assert "nao ha fila" in text
    assert "worker" in text
    assert "scheduler" in text
    assert "git operacional" in text


def test_execution_operation_model_defines_persisted_intent_and_reserved_runtime_entities() -> None:
    text = _contract_text()

    assert "### ExecutionApprovalRecord" in text
    assert "### ExecutionRequest" in text
    assert "### ExecutionOperation" in text
    assert "### ExecutionAttempt" in text
    assert "### ExecutionResult" in text
    assert "approval_scope = planning_only" in text
    assert "Registro da intencao de preparar uma execucao futura." in text
    assert "Envelope planejado e auditavel da operacao futura." in text
    assert "Attempt so pode existir quando houver executor real" in text
    assert "Result tecnico nao aprova entrega sozinho." in text


def test_execution_operation_model_keeps_taskevent_as_audit_not_queue() -> None:
    text = _contract_text()

    assert "`TaskEvent` continua trilha operacional/auditoria leve." in text
    assert "nao transforma `TaskEvent` em fila" in text
    assert "nao mecanismo de execucao" in text


def test_active_task_statuses_do_not_include_operation_runtime_states() -> None:
    runtime_states = {"queued", "running", "completed", "failed", "executing", "needs_review"}

    assert set(get_args(TaskStatus)).isdisjoint(runtime_states)
    assert set(get_args(TaskExecutionPlanStatus)).isdisjoint(runtime_states)


def test_active_api_exposes_intent_and_runtime_alpha_attempt_routes_but_not_dangerous_runtime_routes() -> None:
    paths = {route.path for route in api_router.routes}

    assert "/tasks/{task_id}/execution-requests" in paths
    assert "/execution-requests/{request_id}" in paths
    assert "/execution-requests/{request_id}/attempts" in paths
    assert "/execution-attempts/{attempt_id}" in paths
    assert not any("/execution-operations" in path for path in paths)
    assert not any("/operations" in path for path in paths)
    assert not any("/execute" in path for path in paths)
    assert not any("/run" in path for path in paths)
    assert not any("/dispatch" in path for path in paths)


def test_active_api_has_no_operational_delete_routes_for_audit_records() -> None:
    delete_paths = sorted(
        route.path
        for route in api_router.routes
        if "DELETE" in getattr(route, "methods", set())
    )

    assert delete_paths == []


def test_active_backend_has_intent_runtime_alpha_and_local_git_delivery_without_workers() -> None:
    active_files = {
        str(path.relative_to(REPO_ROOT)).replace("\\", "/")
        for root in (REPO_ROOT / "backend" / "app" / "models", REPO_ROOT / "backend" / "app" / "api" / "routes")
        for path in root.rglob("*.py")
    }

    assert "backend/app/models/execution_intent.py" in active_files
    assert "backend/app/models/execution_runtime.py" in active_files
    assert "backend/app/api/routes/execution_requests.py" in active_files
    assert "backend/app/api/routes/execution_attempts.py" in active_files
    assert "backend/app/api/routes/git_delivery.py" in active_files
    assert not any(
        "git" in path and path != "backend/app/api/routes/git_delivery.py"
        for path in active_files
        if "legacy/" not in path
    )
    assert not any("worker" in path for path in active_files if "legacy/" not in path)
