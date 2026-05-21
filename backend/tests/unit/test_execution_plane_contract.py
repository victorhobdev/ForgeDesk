from pathlib import Path
from typing import get_args

from app.api.router import api_router
from app.schemas.task import TaskExecutionPlanStatus, TaskStatus


REPO_ROOT = Path(__file__).resolve().parents[3]
CONTRACT_PATH = REPO_ROOT / "docs" / "EXECUTION_PLANE_CONTRACT.md"


def _contract_text() -> str:
    return CONTRACT_PATH.read_text(encoding="utf-8")


def test_execution_plane_contract_exists_and_is_contract_only() -> None:
    assert CONTRACT_PATH.exists()

    text = _contract_text().lower()

    assert "execution plane e apenas contrato e modelo conceitual" in text
    assert "nao executa codigo" in text
    assert "nao altera arquivos" in text
    assert "nao opera git" in text
    assert "nao chama agentes" in text
    assert "nao cria fila" in text
    assert "nao inicia worker" in text
    assert "nao agenda scheduler" in text


def test_execution_plane_contract_separates_planning_from_operation_model() -> None:
    text = _contract_text()

    assert "`TaskExecutionPlan` existe hoje e permanece artefato de planejamento." in text
    assert "`ExecutionRequest` sera uma intencao futura" in text
    assert "`ExecutionOperation` sera o envelope auditavel" in text
    assert "`ExecutionAttempt` sera uma tentativa futura de runtime" in text
    assert "`ExecutionResult` sera o resultado futuro" in text
    assert "ExecutionOperation audita uma operacao governada." in text
    assert "ExecutionAttempt existe apenas no Runtime Alpha read-only." in text
    assert "PatchApplication e GitDelivery sao fluxos separados e controlados." in text


def test_execution_plane_contract_keeps_readiness_policy_and_risk_non_authoritative() -> None:
    text = _contract_text().lower()

    assert "`execution_readiness` e checklist informativo." in text
    assert "readiness nunca deve ser usada como autoridade unica" in text
    assert "`risk + continue`" in text
    assert "nao e approval de execucao" in text
    assert "`permissionpolicyservice` continua preview avaliativo" in text
    assert "policy preview classifica uma acao hipotetica" in text


def test_active_api_exposes_only_runtime_alpha_attempt_endpoints() -> None:
    paths = {route.path for route in api_router.routes}

    assert "/tasks/{task_id}/execution-plan" in paths
    assert "/tasks/{task_id}/execution-requests" in paths
    assert "/execution-requests/{request_id}" in paths
    assert "/execution-requests/{request_id}/attempts" in paths
    assert "/execution-attempts/{attempt_id}" in paths
    assert not any("/execute" in path for path in paths)
    assert not any("/execution-operations" in path for path in paths)
    assert not any("/operations" in path for path in paths)
    assert not any("/dispatch" in path for path in paths)


def test_active_status_contracts_do_not_include_runtime_execution_states() -> None:
    task_statuses = set(get_args(TaskStatus))
    execution_plan_statuses = set(get_args(TaskExecutionPlanStatus))
    runtime_states = {"queued", "running", "completed", "failed", "executing"}

    assert task_statuses.isdisjoint(runtime_states)
    assert execution_plan_statuses.isdisjoint(runtime_states)


def test_active_backend_has_only_controlled_local_git_runtime_calls() -> None:
    active_sources_by_path = {
        str(path.relative_to(REPO_ROOT)).replace("\\", "/"): path.read_text(encoding="utf-8")
        for root in (
            REPO_ROOT / "backend" / "app" / "api" / "routes",
            REPO_ROOT / "backend" / "app" / "models",
            REPO_ROOT / "backend" / "app" / "schemas",
            REPO_ROOT / "backend" / "app" / "services",
        )
        for path in root.rglob("*.py")
    }
    active_sources = "\n".join(active_sources_by_path.values())

    forbidden_runtime_calls = (
        "os.system",
        "Popen",
        "asyncio.create_subprocess",
        "shell=True",
        "celery",
        "agent.run",
    )

    for forbidden in forbidden_runtime_calls:
        assert forbidden not in active_sources

    subprocess_files = [
        path
        for path, source in active_sources_by_path.items()
        if "subprocess" in source
    ]
    assert set(subprocess_files) == {
        "backend/app/services/default_autonomous_agent_service.py",
        "backend/app/services/git_delivery_service.py",
        "backend/app/services/git_remote_guard_service.py",
    }
    git_push_files = [
        path
        for path, source in active_sources_by_path.items()
        if "git push" in source
    ]
    assert set(git_push_files) == {"backend/app/services/git_delivery_service.py"}
    git_delivery_source = active_sources_by_path["backend/app/services/git_delivery_service.py"]
    assert "git push --porcelain <validated_remote> <validated_refspec>" in git_delivery_source
    assert '"push", "--porcelain"' in git_delivery_source
    assert "--force" not in git_delivery_source
    assert "--mirror" not in git_delivery_source
    assert "--tags" not in git_delivery_source
    assert "shell=False" in active_sources_by_path["backend/app/services/git_remote_guard_service.py"]
    assert "shell=False" in active_sources_by_path["backend/app/services/default_autonomous_agent_service.py"]
    assert "shell=False" in git_delivery_source
