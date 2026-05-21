from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.api.deps import get_session
from app.api.routes import execution_requests as execution_request_routes
from app.api.routes import tasks as task_routes
from app.core.config import get_settings
from app.db.base import Base
from app.main import app
from app.models.execution_intent import ExecutionApprovalRecord, ExecutionOperation, ExecutionRequest
from app.models.gate_decision import GateDecision
from app.models.gate_state import GateState
from app.models.task import Task
from app.services.qualification_provider import QualificationProviderDecision, QualificationProviderError


class FakeQualificationProvider:
    def __init__(self, decision: QualificationProviderDecision | None = None, error: Exception | None = None):
        self.decision = decision
        self.error = error
        self.calls = []

    async def qualify(self, task):
        self.calls.append(task)
        if self.error is not None:
            raise self.error
        assert self.decision is not None
        return self.decision


def _use_qualification_provider(monkeypatch: pytest.MonkeyPatch, provider: FakeQualificationProvider) -> None:
    monkeypatch.setattr(task_routes.task_qualification_service, "provider", provider)


def _expected_context_snapshot_hash(snapshot: dict) -> str:
    canonical_json = json.dumps(
        snapshot,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()


def _assert_source_metadata_is_safe(gate_decision: dict) -> None:
    metadata = gate_decision["source_metadata"]
    if metadata is None:
        return

    serialized = json.dumps(metadata, ensure_ascii=False).lower()
    assert "api_key" not in serialized
    assert "authorization" not in serialized
    assert "bearer" not in serialized
    assert "token" not in serialized
    assert "secret" not in serialized
    assert "prompt" not in serialized


def _assert_event_metadata_is_safe(task_event: dict) -> None:
    metadata = task_event["metadata"]
    if metadata is None:
        return

    serialized = json.dumps(metadata, ensure_ascii=False).lower()
    assert "api_key" not in serialized
    assert "authorization" not in serialized
    assert "bearer" not in serialized
    assert "token" not in serialized
    assert "secret" not in serialized
    assert "prompt" not in serialized


async def _list_gate_states(memory_db_session, task_id: str, gate: str) -> list[GateState]:
    result = await memory_db_session.execute(
        select(GateState).where(
            GateState.task_id == UUID(task_id),
            GateState.gate == gate,
        )
    )
    return result.scalars().all()


async def _gate_state_for(memory_db_session, task_id: str, gate: str) -> GateState:
    gate_states = await _list_gate_states(memory_db_session, task_id, gate)
    assert len(gate_states) == 1
    return gate_states[0]


@pytest_asyncio.fixture
async def api_client(memory_db_session, monkeypatch: pytest.MonkeyPatch):
    async def override_get_session():
        yield memory_db_session

    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test_db")
    get_settings.cache_clear()
    app.dependency_overrides[get_session] = override_get_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client

    app.dependency_overrides.clear()
    get_settings.cache_clear()


async def _create_project(api_client: AsyncClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    repo_path = tmp_path / f"repo-{uuid4().hex}"
    (repo_path / ".git").mkdir(parents=True)
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))

    response = await api_client.post(
        "/projects",
        json={
            "name": "Task Core Project",
            "host_path": str(repo_path),
            "container_path": "/workspace/task-core",
        },
    )

    assert response.status_code == 201
    return response.json()


async def _create_task(
    api_client: AsyncClient,
    project_id: str,
    *,
    title: str = "Qualify package tracking",
    original_request: str = "Quero adicionar rastreamento de pacotes dos Correios.",
) -> dict:
    response = await api_client.post(
        f"/projects/{project_id}/tasks",
        json={
            "title": title,
            "original_request": original_request,
        },
    )

    assert response.status_code == 201
    return response.json()


async def _qualify_task_as_clear(
    api_client: AsyncClient,
    task_id: str,
    monkeypatch: pytest.MonkeyPatch,
) -> dict:
    provider = FakeQualificationProvider(
        QualificationProviderDecision(
            decision="continue",
            reason="A tarefa tem acao tecnica clara.",
            evidence="Pedido solicita uma mudanca tecnica planejavel.",
            confidence=0.9,
        )
    )
    _use_qualification_provider(monkeypatch, provider)

    response = await api_client.post(f"/tasks/{task_id}/qualify")
    assert response.status_code == 200
    assert response.json()["task"]["status"] == "ready_for_briefing"
    return response.json()


async def _create_briefing(api_client: AsyncClient, task_id: str, **overrides) -> dict:
    payload = {
        "objective": "Adicionar rastreamento de pacotes.",
        "included_scope": "Registrar codigo e exibir status no modulo de pedidos.",
        "excluded_scope": "Notificacoes automaticas.",
        "affected_users": "Operadores internos.",
        "expected_flow": "Operador consulta status do pacote no pedido.",
        "rules_and_exceptions": "Nada executa ainda.",
        "integrations": "Correios.",
        "acceptance_criteria": "Status do pacote visivel no pedido.",
        "open_questions": "sem pendências",
        "assumptions": "Codigo de rastreio ja existe.",
        "risks": "Baixo risco.",
        "status": "ready",
    }
    payload.update(overrides)

    response = await api_client.post(f"/tasks/{task_id}/briefing", json=payload)
    assert response.status_code == 201
    return response.json()


def _briefing_update_payload(briefing: dict, **overrides) -> dict:
    payload = {
        "objective": briefing["objective"],
        "included_scope": briefing["included_scope"],
        "excluded_scope": briefing["excluded_scope"],
        "affected_users": briefing["affected_users"],
        "expected_flow": briefing["expected_flow"],
        "rules_and_exceptions": briefing["rules_and_exceptions"],
        "integrations": briefing["integrations"],
        "acceptance_criteria": briefing["acceptance_criteria"],
        "open_questions": briefing["open_questions"],
        "assumptions": briefing["assumptions"],
        "risks": briefing["risks"],
        "status": briefing["status"],
    }
    payload.update(overrides)
    return payload


async def _create_briefing_ready_task(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> dict:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    await _create_briefing(api_client, task["id"])

    response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert response.status_code == 200
    assert response.json()["task"]["status"] == "briefing_ready"
    return response.json()["task"]


async def _create_decomposition_ready_task(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> dict:
    task = await _create_briefing_ready_task(api_client, tmp_path, monkeypatch)
    block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Map order tracking fields",
            "description": "Define fields needed to show package tracking on an order.",
            "area": "orders",
            "order_index": 1,
            "acceptance_criteria": "Fields are listed before future coordination planning.",
            "status": "planned",
        },
    )
    assert block_response.status_code == 201

    decomposition_response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")
    assert decomposition_response.status_code == 200
    assert decomposition_response.json()["gate_decision"]["gate"] == "decomposition"
    assert decomposition_response.json()["gate_decision"]["decision"] == "continue"
    return decomposition_response.json()["task"]


def _execution_plan_payload(**overrides) -> dict:
    payload = {
        "strategy_summary": "Coordinate the planning blocks in dependency order before any future implementation.",
        "required_agent_roles": "Future backend planner; future frontend planner.",
        "block_order": "1. Map order tracking fields.",
        "risk_notes": "No relevant risks identified for this planning strategy.",
        "human_approval_required": False,
        "status": "ready",
    }
    payload.update(overrides)
    return payload


async def _create_execution_ready_task(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> dict:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    plan_response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())
    assert plan_response.status_code == 201
    risk_response = await api_client.post(f"/tasks/{task['id']}/risk/validate")
    assert risk_response.status_code == 200
    strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert strategy_response.status_code == 200
    return task


@pytest.mark.asyncio
async def test_task_events_endpoint_returns_task_events_and_404(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    first_task = await _create_task(api_client, project["id"])
    second_task = await _create_task(api_client, project["id"], title="Second task")

    first_events_response = await api_client.get(f"/tasks/{first_task['id']}/events")
    second_events_response = await api_client.get(f"/tasks/{second_task['id']}/events")
    missing_response = await api_client.get(f"/tasks/{uuid4()}/events")

    assert first_events_response.status_code == 200
    assert [event["event_type"] for event in first_events_response.json()] == ["task_created"]
    assert all(event["task_id"] == first_task["id"] for event in first_events_response.json())
    assert second_events_response.status_code == 200
    assert [event["event_type"] for event in second_events_response.json()] == ["task_created"]
    assert all(event["task_id"] == second_task["id"] for event in second_events_response.json())
    assert missing_response.status_code == 404


@pytest.mark.asyncio
async def test_task_events_record_briefing_gate_supersede_and_status_changes_without_read_side_effects(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])

    validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert validation_response.status_code == 200
    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(briefing, objective="Objetivo revisado para auditoria."),
    )
    assert update_response.status_code == 200

    events_response = await api_client.get(f"/tasks/{task['id']}/events")
    assert events_response.status_code == 200
    events = events_response.json()
    event_types = [event["event_type"] for event in events]
    assert "task_created" in event_types
    assert "briefing_created" in event_types
    assert "gate_decision_created" in event_types
    assert "gate_decision_superseded" in event_types
    assert "briefing_updated" in event_types
    assert "task_status_changed" in event_types

    status_events = [event for event in events if event["event_type"] == "task_status_changed"]
    assert any(
        event["metadata"]["new_status"] == "briefing_ready"
        for event in status_events
    )
    assert any(
        event["metadata"]["old_status"] == "briefing_ready"
        and event["metadata"]["new_status"] == "ready_for_briefing"
        for event in status_events
    )
    superseded_event = next(event for event in events if event["event_type"] == "gate_decision_superseded")
    assert superseded_event["metadata"]["gate"] == "briefing"
    assert superseded_event["metadata"]["superseded_reason"] == "Briefing was updated after this gate decision."

    for event in events:
        _assert_event_metadata_is_safe(event)

    before_read_count = len(events)
    context_response = await api_client.get(f"/tasks/{task['id']}/context")
    gate_history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    events_read_response = await api_client.get(f"/tasks/{task['id']}/events")
    after_read_response = await api_client.get(f"/tasks/{task['id']}/events")

    assert context_response.status_code == 200
    assert gate_history_response.status_code == 200
    assert events_read_response.status_code == 200
    assert after_read_response.status_code == 200
    assert len(after_read_response.json()) == before_read_count


@pytest.mark.asyncio
async def test_gate_decision_creation_logs_safe_operational_metadata(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="app.services.task_service")
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    await _create_briefing(api_client, task["id"])

    response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")

    assert response.status_code == 200
    assert "gate_decision_created" in caplog.text
    assert f"task_id={task['id']}" in caplog.text
    assert "gate=briefing" in caplog.text
    assert "decision=continue" in caplog.text
    assert "context_snapshot" not in caplog.text


@pytest.mark.asyncio
async def test_task_events_record_task_block_and_execution_plan_changes(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)

    plan_response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())
    assert plan_response.status_code == 201
    update_response = await api_client.put(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(strategy_summary="Updated coordination strategy for audit."),
    )
    assert update_response.status_code == 200

    events_response = await api_client.get(f"/tasks/{task['id']}/events")

    assert events_response.status_code == 200
    events = events_response.json()
    event_types = [event["event_type"] for event in events]
    assert "task_block_created" in event_types
    assert "execution_plan_created" in event_types
    assert "execution_plan_updated" in event_types
    execution_update_event = next(event for event in events if event["event_type"] == "execution_plan_updated")
    assert execution_update_event["metadata"]["old_revision"] == 1
    assert execution_update_event["metadata"]["new_revision"] == 2


@pytest.mark.asyncio
async def test_qualification_with_same_idempotency_key_replays_gate_decision(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = FakeQualificationProvider(
        QualificationProviderDecision(
            decision="continue",
            reason="A tarefa tem acao tecnica clara.",
            evidence="Pedido solicita rastreamento de pacotes.",
            confidence=0.9,
        )
    )
    _use_qualification_provider(monkeypatch, provider)
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    headers = {"Idempotency-Key": "qualify-key"}

    first_response = await api_client.post(f"/tasks/{task['id']}/qualify", headers=headers)
    second_response = await api_client.post(f"/tasks/{task['id']}/qualify", headers=headers)
    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert second_response.json()["gate_decision"]["id"] == first_response.json()["gate_decision"]["id"]
    assert len([decision for decision in history_response.json() if decision["gate"] == "qualification"]) == 1
    assert len(provider.calls) == 1


@pytest.mark.asyncio
async def test_briefing_validation_with_same_idempotency_key_does_not_duplicate_gate(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    await _create_briefing(api_client, task["id"])
    headers = {"Idempotency-Key": "briefing-key"}

    first_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate", headers=headers)
    second_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate", headers=headers)
    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert second_response.json()["gate_decision"]["id"] == first_response.json()["gate_decision"]["id"]
    assert len([decision for decision in history_response.json() if decision["gate"] == "briefing"]) == 1


@pytest.mark.asyncio
async def test_decomposition_validation_with_same_idempotency_key_does_not_duplicate_gate(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_briefing_ready_task(api_client, tmp_path, monkeypatch)
    block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Map order tracking fields",
            "description": "Define fields needed to show package tracking on an order.",
            "area": "orders",
            "order_index": 1,
            "acceptance_criteria": "Fields are listed before future coordination planning.",
            "status": "planned",
        },
    )
    assert block_response.status_code == 201
    headers = {"Idempotency-Key": "decomposition-key"}

    first_response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate", headers=headers)
    second_response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate", headers=headers)
    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert second_response.json()["gate_decision"]["id"] == first_response.json()["gate_decision"]["id"]
    assert len([decision for decision in history_response.json() if decision["gate"] == "decomposition"]) == 1


@pytest.mark.asyncio
async def test_execution_strategy_validation_with_same_idempotency_key_does_not_duplicate_gate(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    plan_response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())
    assert plan_response.status_code == 201
    headers = {"Idempotency-Key": "strategy-key"}

    first_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate", headers=headers)
    second_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate", headers=headers)
    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert second_response.json()["gate_decision"]["id"] == first_response.json()["gate_decision"]["id"]
    assert len([decision for decision in history_response.json() if decision["gate"] == "execution_strategy"]) == 1


@pytest.mark.asyncio
async def test_briefing_validation_idempotency_key_conflicts_after_briefing_change(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])
    headers = {"Idempotency-Key": "briefing-context-key"}

    first_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate", headers=headers)
    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(
            briefing,
            objective="Objetivo revisado para alterar o contexto do briefing.",
        ),
    )
    conflict_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate", headers=headers)
    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")

    assert first_response.status_code == 200
    assert update_response.status_code == 200
    assert conflict_response.status_code == 409
    old_gate = next(
        decision
        for decision in history_response.json()
        if decision["id"] == first_response.json()["gate_decision"]["id"]
    )
    assert old_gate["status"] == "superseded"


@pytest.mark.asyncio
async def test_idempotency_conflict_logs_safe_operational_metadata(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING, logger="app.services.task_service")
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])
    headers = {"Idempotency-Key": "sensitive-idempotency-key"}

    first_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate", headers=headers)
    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(
            briefing,
            objective="Objetivo revisado com token sensivel que nao deve aparecer em logs.",
        ),
    )
    conflict_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate", headers=headers)

    assert first_response.status_code == 200
    assert update_response.status_code == 200
    assert conflict_response.status_code == 409
    assert "idempotency_conflict" in caplog.text
    assert f"task_id={task['id']}" in caplog.text
    assert "operation=briefing_validate" in caplog.text
    assert "sensitive-idempotency-key" not in caplog.text
    assert "token sensivel" not in caplog.text


@pytest.mark.asyncio
async def test_decomposition_validation_idempotency_key_conflicts_after_task_block_change(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_briefing_ready_task(api_client, tmp_path, monkeypatch)
    first_block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Map order tracking fields",
            "description": "Define fields needed to show package tracking on an order.",
            "area": "orders",
            "order_index": 1,
            "acceptance_criteria": "Fields are listed before future coordination planning.",
            "status": "planned",
        },
    )
    assert first_block_response.status_code == 201
    headers = {"Idempotency-Key": "decomposition-context-key"}

    first_response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate", headers=headers)
    second_block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Plan tracking display",
            "description": "Plan how package status appears in the order module.",
            "area": "orders",
            "order_index": 2,
            "acceptance_criteria": "Display planning criteria are recorded.",
            "status": "planned",
        },
    )
    conflict_response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate", headers=headers)
    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")

    assert first_response.status_code == 200
    assert second_block_response.status_code == 201
    assert conflict_response.status_code == 409
    old_gate = next(
        decision
        for decision in history_response.json()
        if decision["id"] == first_response.json()["gate_decision"]["id"]
    )
    assert old_gate["status"] == "superseded"


@pytest.mark.asyncio
async def test_execution_strategy_validation_idempotency_key_conflicts_after_plan_change(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    plan_response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())
    assert plan_response.status_code == 201
    headers = {"Idempotency-Key": "strategy-context-key"}

    first_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate", headers=headers)
    update_response = await api_client.put(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(strategy_summary="Updated strategy after the first validation."),
    )
    conflict_response = await api_client.post(
        f"/tasks/{task['id']}/execution-strategy/validate",
        headers=headers,
    )
    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")

    assert first_response.status_code == 200
    assert update_response.status_code == 200
    assert conflict_response.status_code == 409
    old_gate = next(
        decision
        for decision in history_response.json()
        if decision["id"] == first_response.json()["gate_decision"]["id"]
    )
    assert old_gate["status"] == "superseded"


@pytest.mark.asyncio
async def test_manual_gate_with_same_idempotency_key_does_not_duplicate_and_conflicts_on_payload_change(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    headers = {"Idempotency-Key": "manual-risk-key"}
    first_payload = {
        "gate": "risk",
        "decision": "ask_user",
        "questions": "Qual risco operacional deve ser registrado?",
    }

    first_response = await api_client.post(f"/tasks/{task['id']}/gate-decisions", json=first_payload, headers=headers)
    second_response = await api_client.post(f"/tasks/{task['id']}/gate-decisions", json=first_payload, headers=headers)
    conflict_response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={
            "gate": "risk",
            "decision": "ask_user",
            "questions": "Qual risco de produto deve ser registrado?",
        },
        headers=headers,
    )
    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")

    assert first_response.status_code == 201
    assert second_response.status_code == 201
    assert second_response.json()["id"] == first_response.json()["id"]
    assert conflict_response.status_code == 409
    assert len([decision for decision in history_response.json() if decision["gate"] == "risk"]) == 1


@pytest.mark.asyncio
async def test_same_idempotency_key_is_scoped_by_operation_and_task(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    first_task = await _create_task(api_client, project["id"])
    second_task = await _create_task(api_client, project["id"], title="Second task")
    await _create_briefing(api_client, first_task["id"])
    await _create_briefing(api_client, second_task["id"])
    headers = {"Idempotency-Key": "shared-key"}

    first_briefing_response = await api_client.post(
        f"/tasks/{first_task['id']}/briefing/validate",
        headers=headers,
    )
    risk_response = await api_client.post(f"/tasks/{first_task['id']}/risk/validate", headers=headers)
    second_briefing_response = await api_client.post(
        f"/tasks/{second_task['id']}/briefing/validate",
        headers=headers,
    )

    assert first_briefing_response.status_code == 200
    assert risk_response.status_code == 200
    assert second_briefing_response.status_code == 200
    assert first_briefing_response.json()["gate_decision"]["id"] != second_briefing_response.json()["gate_decision"]["id"]


@pytest.mark.asyncio
async def test_risk_validate_without_risk_artifacts_asks_user_and_records_state(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(f"/tasks/{task['id']}/risk/validate")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "qualifying"
    assert body["gate_decision"]["gate"] == "risk"
    assert body["gate_decision"]["decision"] == "ask_user"
    assert body["gate_decision"]["source_type"] == "internal_validator"
    assert body["gate_decision"]["source_name"] == "risk_validation_service"
    assert body["gate_decision"]["context_snapshot"] is not None
    assert body["gate_decision"]["context_snapshot_hash"] == _expected_context_snapshot_hash(
        body["gate_decision"]["context_snapshot"]
    )

    risk_state = await _gate_state_for(memory_db_session, task["id"], "risk")
    assert str(risk_state.current_decision_id) == body["gate_decision"]["id"]
    assert risk_state.current_decision == "ask_user"

    events_response = await api_client.get(f"/tasks/{task['id']}/events")
    assert events_response.status_code == 200
    assert any(
        event["event_type"] == "gate_decision_created"
        and event["metadata"]["gate"] == "risk"
        for event in events_response.json()
    )


@pytest.mark.asyncio
async def test_risk_validate_low_risk_continues_without_releasing_execution(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    await _create_briefing(api_client, task["id"], risks="Baixo risco operacional registrado.")

    response = await api_client.post(f"/tasks/{task['id']}/risk/validate")
    context_response = await api_client.get(f"/tasks/{task['id']}/context")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "received"
    assert body["gate_decision"]["gate"] == "risk"
    assert body["gate_decision"]["decision"] == "continue"
    assert context_response.status_code == 200
    assert context_response.json()["active_gates"]["risk"]["id"] == body["gate_decision"]["id"]
    assert context_response.json()["active_gates"]["decomposition"] is None
    assert context_response.json()["active_gates"]["execution_strategy"] is None


@pytest.mark.asyncio
async def test_risk_validate_human_approval_required_creates_needs_human(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    plan_response = await api_client.post(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(human_approval_required=True),
    )
    assert plan_response.status_code == 201

    response = await api_client.post(f"/tasks/{task['id']}/risk/validate")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "needs_human"
    assert body["gate_decision"]["gate"] == "risk"
    assert body["gate_decision"]["decision"] == "needs_human"


@pytest.mark.asyncio
async def test_risk_validate_blocking_signal_blocks_task(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    await _create_briefing(api_client, task["id"], risks="Bloqueado por dependencia externa inviavel.")

    response = await api_client.post(f"/tasks/{task['id']}/risk/validate")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "blocked"
    assert body["gate_decision"]["gate"] == "risk"
    assert body["gate_decision"]["decision"] == "blocked"


@pytest.mark.asyncio
async def test_risk_validate_idempotency_and_artifact_invalidation(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"], risks="Baixo risco operacional registrado.")
    headers = {"Idempotency-Key": "risk-key"}

    first_response = await api_client.post(f"/tasks/{task['id']}/risk/validate", headers=headers)
    second_response = await api_client.post(f"/tasks/{task['id']}/risk/validate", headers=headers)
    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(briefing, risks="Baixo risco operacional registrado e revisado."),
    )
    conflict_response = await api_client.post(f"/tasks/{task['id']}/risk/validate", headers=headers)
    context_response = await api_client.get(f"/tasks/{task['id']}/context")
    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert second_response.json()["gate_decision"]["id"] == first_response.json()["gate_decision"]["id"]
    assert update_response.status_code == 200
    assert conflict_response.status_code == 409
    assert context_response.status_code == 200
    assert context_response.json()["active_gates"]["risk"] is None
    risk_history = [decision for decision in history_response.json() if decision["gate"] == "risk"]
    assert [decision["status"] for decision in risk_history] == ["superseded"]


@pytest.mark.asyncio
async def test_manual_risk_continue_gate_decision_is_rejected_without_changing_task_status(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={
            "gate": "risk",
            "decision": "continue",
            "reason": "Manual risk bypass should not be accepted.",
        },
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "Manual risk continue gate decisions are not allowed; use risk validation.",
    }

    task_response = await api_client.get(f"/tasks/{task['id']}")
    assert task_response.status_code == 200
    assert task_response.json()["status"] == "received"


@pytest.mark.asyncio
async def test_execution_readiness_false_when_required_gates_are_missing(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)

    response = await api_client.get(f"/tasks/{task['id']}/context")

    assert response.status_code == 200
    execution_readiness = response.json()["execution_readiness"]
    assert execution_readiness["is_candidate"] is False
    assert execution_readiness["has_required_gates"] is False
    assert execution_readiness["has_policy_clearance"] is False
    assert "execution_plan" in execution_readiness["missing_requirements"]
    assert "risk_gate" in execution_readiness["missing_requirements"]
    assert "execution_strategy_gate" in execution_readiness["missing_requirements"]


@pytest.mark.asyncio
async def test_execution_readiness_true_only_with_all_current_required_gates(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    plan_response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())
    assert plan_response.status_code == 201
    risk_response = await api_client.post(f"/tasks/{task['id']}/risk/validate")
    assert risk_response.status_code == 200
    strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert strategy_response.status_code == 200

    before_history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    before_events_response = await api_client.get(f"/tasks/{task['id']}/events")
    before_task_response = await api_client.get(f"/tasks/{task['id']}")
    context_response = await api_client.get(f"/tasks/{task['id']}/context")
    after_history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    after_events_response = await api_client.get(f"/tasks/{task['id']}/events")
    after_task_response = await api_client.get(f"/tasks/{task['id']}")

    assert context_response.status_code == 200
    execution_readiness = context_response.json()["execution_readiness"]
    assert execution_readiness == {
        "is_candidate": True,
        "missing_requirements": [],
        "blocking_reasons": [],
        "requires_human_approval": False,
        "has_required_gates": True,
        "has_policy_clearance": False,
    }
    assert len(after_history_response.json()) == len(before_history_response.json())
    assert len(after_events_response.json()) == len(before_events_response.json())
    assert after_task_response.json()["status"] == before_task_response.json()["status"]


@pytest.mark.asyncio
async def test_execution_readiness_ignores_superseded_required_gates(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    plan_response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())
    assert plan_response.status_code == 201
    risk_response = await api_client.post(f"/tasks/{task['id']}/risk/validate")
    assert risk_response.status_code == 200
    strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert strategy_response.status_code == 200

    update_response = await api_client.put(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(strategy_summary="Updated strategy after readiness check."),
    )
    assert update_response.status_code == 200
    context_response = await api_client.get(f"/tasks/{task['id']}/context")

    assert context_response.status_code == 200
    body = context_response.json()
    assert body["active_gates"]["risk"] is None
    assert body["active_gates"]["execution_strategy"] is None
    assert body["execution_readiness"]["is_candidate"] is False
    assert "risk_gate" in body["execution_readiness"]["missing_requirements"]
    assert "execution_strategy_gate" in body["execution_readiness"]["missing_requirements"]


@pytest.mark.asyncio
async def test_permission_preview_read_only_is_planning_only_and_has_no_side_effects(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    before_history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    before_events_response = await api_client.get(f"/tasks/{task['id']}/events")
    before_task_response = await api_client.get(f"/tasks/{task['id']}")
    response = await api_client.post(
        f"/tasks/{task['id']}/permission/preview",
        json={"action_class": "read_only"},
    )
    after_history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    after_events_response = await api_client.get(f"/tasks/{task['id']}/events")
    after_task_response = await api_client.get(f"/tasks/{task['id']}")

    assert response.status_code == 200
    body = response.json()
    assert body["task_id"] == task["id"]
    assert body["action_class"] == "read_only"
    assert body["decision"] == "allowed_for_planning"
    assert body["requires_human_approval"] is False
    assert body["is_destructive"] is False
    assert body["execution_readiness_candidate"] is False
    assert body["uses_execution_readiness_as_authority"] is False
    assert body["requires_sandbox"] is True
    assert body["requires_logging"] is True
    assert body["requires_rollback_plan"] is False
    assert body["allowed_in_dry_run"] is True
    assert body["allowed_in_current_runtime"] is True
    assert body["policy_version"] == "p29-tool-permission-matrix-v1"
    assert after_task_response.json()["status"] == before_task_response.json()["status"]
    assert len(after_history_response.json()) == len(before_history_response.json())
    assert len(after_events_response.json()) == len(before_events_response.json())


@pytest.mark.asyncio
async def test_permission_preview_does_not_allow_future_actions_from_execution_readiness_alone(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    plan_response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())
    assert plan_response.status_code == 201
    risk_response = await api_client.post(f"/tasks/{task['id']}/risk/validate")
    assert risk_response.status_code == 200
    strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert strategy_response.status_code == 200

    context_response = await api_client.get(f"/tasks/{task['id']}/context")
    assert context_response.status_code == 200
    assert context_response.json()["execution_readiness"]["is_candidate"] is True

    expected = {
        "write_project_files": ("requires_human_approval", True, True, True),
        "run_tests": ("requires_human_approval", True, False, False),
        "run_commands": ("requires_human_approval", True, True, True),
        "git_branch": ("requires_human_approval", True, False, False),
        "git_commit": ("requires_human_approval", True, True, True),
        "git_push": ("requires_human_approval", True, True, True),
        "deploy": ("blocked", True, True, True),
    }
    before_history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    before_events_response = await api_client.get(f"/tasks/{task['id']}/events")
    before_task_response = await api_client.get(f"/tasks/{task['id']}")

    for action_class, (
        decision,
        requires_human_approval,
        is_destructive,
        requires_rollback_plan,
    ) in expected.items():
        response = await api_client.post(
            f"/tasks/{task['id']}/permission/preview",
            json={"action_class": action_class},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["action_class"] == action_class
        assert body["decision"] == decision
        assert body["requires_human_approval"] is requires_human_approval
        assert body["is_destructive"] is is_destructive
        assert body["execution_readiness_candidate"] is True
        assert body["uses_execution_readiness_as_authority"] is False
        assert body["requires_sandbox"] is True
        assert body["requires_logging"] is True
        assert body["requires_rollback_plan"] is requires_rollback_plan
        assert body["allowed_in_dry_run"] is True
        assert body["allowed_in_current_runtime"] is False

    after_history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    after_events_response = await api_client.get(f"/tasks/{task['id']}/events")
    after_task_response = await api_client.get(f"/tasks/{task['id']}")
    assert after_task_response.json()["status"] == before_task_response.json()["status"]
    assert len(after_history_response.json()) == len(before_history_response.json())
    assert len(after_events_response.json()) == len(before_events_response.json())


@pytest.mark.asyncio
async def test_permission_preview_blocks_unknown_action_class(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(
        f"/tasks/{task['id']}/permission/preview",
        json={"action_class": "shell"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["action_class"] == "shell"
    assert body["decision"] == "blocked"
    assert body["requires_human_approval"] is True
    assert body["is_destructive"] is True
    assert body["allowed_in_current_runtime"] is False


@pytest.mark.asyncio
async def test_task_context_without_briefing_returns_empty_current_context(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.get(f"/tasks/{task['id']}/context")

    assert response.status_code == 200
    body = response.json()
    assert body["project"] == {
        "id": project["id"],
        "name": project["name"],
        "host_path": project["host_path"],
        "container_path": project["container_path"],
        "description": project["description"],
    }
    assert body["task"]["id"] == task["id"]
    assert body["briefing"] is None
    assert body["active_gates"] == {
        "qualification": None,
        "briefing": None,
        "risk": None,
        "decomposition": None,
        "execution_strategy": None,
    }
    assert body["superseded_gates_summary"] == {
        "qualification": 0,
        "briefing": 0,
        "risk": 0,
        "decomposition": 0,
        "execution_strategy": 0,
    }
    assert body["task_blocks"] == []
    assert body["execution_plan"] is None
    assert body["readiness"] == {
        "has_briefing": False,
        "has_active_briefing_continue": False,
        "has_task_blocks": False,
        "has_active_decomposition_continue": False,
        "has_execution_plan": False,
        "has_active_execution_strategy_continue": False,
    }


@pytest.mark.asyncio
async def test_task_context_with_validated_briefing_exposes_active_gate_and_is_read_only(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])

    validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert validation_response.status_code == 200
    briefing_gate = validation_response.json()["gate_decision"]

    before_history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert before_history_response.status_code == 200
    before_history_count = len(before_history_response.json())

    response = await api_client.get(f"/tasks/{task['id']}/context")

    assert response.status_code == 200
    body = response.json()
    assert body["briefing"]["id"] == briefing["id"]
    assert body["briefing"]["revision"] == 1
    assert body["active_gates"]["briefing"]["id"] == briefing_gate["id"]
    assert body["active_gates"]["briefing"]["decision"] == "continue"
    assert body["active_gates"]["briefing"]["status"] == "active"
    assert body["active_gates"]["decomposition"] is None
    assert body["readiness"]["has_briefing"] is True
    assert body["readiness"]["has_active_briefing_continue"] is True
    assert body["readiness"]["has_task_blocks"] is False
    assert body["readiness"]["has_active_decomposition_continue"] is False
    assert body["superseded_gates_summary"]["briefing"] == 0

    after_history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert after_history_response.status_code == 200
    assert len(after_history_response.json()) == before_history_count


@pytest.mark.asyncio
async def test_task_context_reports_superseded_gates_only_in_summary(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])

    validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert validation_response.status_code == 200
    briefing_gate = validation_response.json()["gate_decision"]

    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(briefing, objective="Objetivo revisado para obsoletar o gate."),
    )
    assert update_response.status_code == 200

    response = await api_client.get(f"/tasks/{task['id']}/context")

    assert response.status_code == 200
    body = response.json()
    assert body["briefing"]["objective"] == "Objetivo revisado para obsoletar o gate."
    assert body["briefing"]["revision"] == 2
    assert body["active_gates"]["briefing"] is None
    assert body["superseded_gates_summary"]["briefing"] == 1
    assert body["readiness"]["has_briefing"] is True
    assert body["readiness"]["has_active_briefing_continue"] is False

    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert history_response.status_code == 200
    current_briefing_gate = next(
        decision for decision in history_response.json() if decision["id"] == briefing_gate["id"]
    )
    assert current_briefing_gate["status"] == "superseded"


@pytest.mark.asyncio
async def test_task_context_uses_latest_active_gate_per_gate(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    await _create_briefing(api_client, task["id"])

    first_risk_response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={
            "gate": "risk",
            "decision": "ask_user",
            "questions": "Qual risco operacional deve ser registrado?",
        },
    )
    assert first_risk_response.status_code == 201
    second_risk_response = await api_client.post(f"/tasks/{task['id']}/risk/validate")
    assert second_risk_response.status_code == 200
    second_risk_gate = second_risk_response.json()["gate_decision"]

    response = await api_client.get(f"/tasks/{task['id']}/context")

    assert response.status_code == 200
    body = response.json()
    assert body["active_gates"]["risk"]["id"] == second_risk_gate["id"]
    assert body["active_gates"]["risk"]["decision"] == "continue"
    assert body["active_gates"]["risk"]["id"] != first_risk_response.json()["id"]
    assert body["superseded_gates_summary"]["risk"] == 0
    gate_states = await _list_gate_states(memory_db_session, task["id"], "risk")
    assert len(gate_states) == 1
    assert gate_states[0].state == "active"
    assert gate_states[0].current_decision_id == UUID(second_risk_gate["id"])
    assert gate_states[0].current_decision == "continue"


@pytest.mark.asyncio
async def test_task_context_orders_blocks_includes_plan_and_readiness_from_active_gates(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    await _create_briefing(api_client, task["id"])

    briefing_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert briefing_response.status_code == 200
    briefing_gate = briefing_response.json()["gate_decision"]

    later_block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Plan tracking display",
            "description": "Plan how package status appears in the order module.",
            "area": "orders",
            "order_index": 2,
            "acceptance_criteria": "Display planning criteria are recorded.",
            "status": "planned",
        },
    )
    assert later_block_response.status_code == 201
    earlier_block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Map order tracking fields",
            "description": "Define fields needed to show package tracking on an order.",
            "area": "orders",
            "order_index": 1,
            "acceptance_criteria": "Fields are listed before future coordination planning.",
            "status": "planned",
        },
    )
    assert earlier_block_response.status_code == 201

    decomposition_response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")
    assert decomposition_response.status_code == 200
    decomposition_gate = decomposition_response.json()["gate_decision"]

    execution_plan_response = await api_client.post(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(),
    )
    assert execution_plan_response.status_code == 201

    execution_strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert execution_strategy_response.status_code == 200
    execution_strategy_gate = execution_strategy_response.json()["gate_decision"]

    before_history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert before_history_response.status_code == 200
    before_history_count = len(before_history_response.json())

    response = await api_client.get(f"/tasks/{task['id']}/context")

    assert response.status_code == 200
    body = response.json()
    assert [block["id"] for block in body["task_blocks"]] == [
        earlier_block_response.json()["id"],
        later_block_response.json()["id"],
    ]
    assert [block["revision"] for block in body["task_blocks"]] == [1, 1]
    assert body["execution_plan"]["id"] == execution_plan_response.json()["id"]
    assert body["execution_plan"]["revision"] == 1
    assert body["active_gates"]["briefing"]["id"] == briefing_gate["id"]
    assert body["active_gates"]["decomposition"]["id"] == decomposition_gate["id"]
    assert body["active_gates"]["execution_strategy"]["id"] == execution_strategy_gate["id"]
    assert body["readiness"] == {
        "has_briefing": True,
        "has_active_briefing_continue": True,
        "has_task_blocks": True,
        "has_active_decomposition_continue": True,
        "has_execution_plan": True,
        "has_active_execution_strategy_continue": True,
    }

    after_history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert after_history_response.status_code == 200
    assert len(after_history_response.json()) == before_history_count


@pytest.mark.asyncio
async def test_internal_gate_validations_update_gate_state(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    task = await _create_briefing_ready_task(api_client, tmp_path, monkeypatch)
    briefing_history = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    briefing_gate = next(decision for decision in briefing_history.json() if decision["gate"] == "briefing")
    briefing_state = await _gate_state_for(memory_db_session, task["id"], "briefing")
    assert briefing_state.state == "active"
    assert briefing_state.current_decision_id == UUID(briefing_gate["id"])
    assert briefing_state.current_decision == "continue"

    block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Map order tracking fields",
            "description": "Define fields needed to show package tracking on an order.",
            "area": "orders",
            "order_index": 1,
            "acceptance_criteria": "Fields are listed before future coordination planning.",
            "status": "planned",
        },
    )
    assert block_response.status_code == 201

    decomposition_response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")
    assert decomposition_response.status_code == 200
    decomposition_gate = decomposition_response.json()["gate_decision"]
    decomposition_state = await _gate_state_for(memory_db_session, task["id"], "decomposition")
    assert decomposition_state.state == "active"
    assert decomposition_state.current_decision_id == UUID(decomposition_gate["id"])
    assert decomposition_state.current_decision == "continue"

    plan_response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())
    assert plan_response.status_code == 201

    strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert strategy_response.status_code == 200
    strategy_gate = strategy_response.json()["gate_decision"]
    strategy_state = await _gate_state_for(memory_db_session, task["id"], "execution_strategy")
    assert strategy_state.state == "active"
    assert strategy_state.current_decision_id == UUID(strategy_gate["id"])
    assert strategy_state.current_decision == "continue"


@pytest.mark.asyncio
async def test_decomposition_precondition_uses_briefing_gate_state(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    task = await _create_briefing_ready_task(api_client, tmp_path, monkeypatch)
    briefing_state = await _gate_state_for(memory_db_session, task["id"], "briefing")
    briefing_state.state = "missing"
    briefing_state.current_decision_id = None
    briefing_state.current_decision = None

    block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Map order tracking fields",
            "description": "Define fields needed to show package tracking on an order.",
            "area": "orders",
            "order_index": 1,
            "acceptance_criteria": "Fields are listed before future coordination planning.",
            "status": "planned",
        },
    )
    context_response = await api_client.get(f"/tasks/{task['id']}/context")

    assert block_response.status_code == 422
    assert block_response.json() == {
        "code": "validation_error",
        "detail": "Task must have active briefing + continue before Gate 3 decomposition.",
    }
    assert context_response.status_code == 200
    assert context_response.json()["readiness"]["has_active_briefing_continue"] is False


@pytest.mark.asyncio
async def test_execution_plan_precondition_uses_decomposition_gate_state(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    decomposition_state = await _gate_state_for(memory_db_session, task["id"], "decomposition")
    decomposition_state.state = "missing"
    decomposition_state.current_decision_id = None
    decomposition_state.current_decision = None

    plan_response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())
    context_response = await api_client.get(f"/tasks/{task['id']}/context")

    assert plan_response.status_code == 422
    assert plan_response.json() == {
        "code": "validation_error",
        "detail": "Task must have decomposition + continue before execution strategy planning.",
    }
    assert context_response.status_code == 200
    assert context_response.json()["readiness"]["has_active_decomposition_continue"] is False


@pytest.mark.asyncio
async def test_execution_strategy_precondition_uses_decomposition_gate_state(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    plan_response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())
    assert plan_response.status_code == 201
    decomposition_state = await _gate_state_for(memory_db_session, task["id"], "decomposition")
    decomposition_state.state = "missing"
    decomposition_state.current_decision_id = None
    decomposition_state.current_decision = None

    strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")

    assert strategy_response.status_code == 422
    assert strategy_response.json() == {
        "code": "validation_error",
        "detail": "Task must have decomposition + continue before execution strategy planning.",
    }


@pytest.mark.asyncio
async def test_gate_state_selects_vigente_gate_when_multiple_gate_decisions_are_active(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    decomposition_state = await _gate_state_for(memory_db_session, task["id"], "decomposition")
    active_ask_user_gate = GateDecision(
        task_id=UUID(task["id"]),
        gate="decomposition",
        decision="ask_user",
        reason="Current decomposition state requires clarification.",
        questions="Which block should be planned first?",
        evidence="GateState points at this current clarification decision.",
        status="active",
        source_type="system",
    )
    memory_db_session.add(active_ask_user_gate)
    await memory_db_session.commit()
    decomposition_state.current_decision_id = active_ask_user_gate.id
    decomposition_state.current_decision = "ask_user"
    decomposition_state.state = "active"

    plan_response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())
    context_response = await api_client.get(f"/tasks/{task['id']}/context")

    assert plan_response.status_code == 422
    assert context_response.status_code == 200
    assert context_response.json()["active_gates"]["decomposition"]["id"] == str(active_ask_user_gate.id)
    assert context_response.json()["readiness"]["has_active_decomposition_continue"] is False


@pytest.mark.asyncio
async def test_task_context_falls_back_to_active_gate_decision_without_gate_state(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    legacy_gate_decision = GateDecision(
        task_id=UUID(task["id"]),
        gate="risk",
        decision="continue",
        reason="Legacy active risk gate.",
        questions="",
        evidence="",
        status="active",
        source_type="system",
    )
    memory_db_session.add(legacy_gate_decision)
    await memory_db_session.commit()

    response = await api_client.get(f"/tasks/{task['id']}/context")

    assert response.status_code == 200
    assert response.json()["active_gates"]["risk"]["id"] == str(legacy_gate_decision.id)


@pytest.mark.asyncio
async def test_briefing_update_clears_dependent_gate_states_and_new_gate_reactivates_state(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    plan_response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())
    assert plan_response.status_code == 201
    strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert strategy_response.status_code == 200

    briefing_response = await api_client.get(f"/tasks/{task['id']}/briefing")
    assert briefing_response.status_code == 200
    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(
            briefing_response.json(),
            objective="Objetivo revisado para invalidar os gates dependentes.",
        ),
    )
    assert update_response.status_code == 200

    for gate in ("briefing", "decomposition", "execution_strategy"):
        gate_state = await _gate_state_for(memory_db_session, task["id"], gate)
        assert gate_state.state == "missing"
        assert gate_state.current_decision_id is None
        assert gate_state.current_decision is None

    second_validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert second_validation_response.status_code == 200
    second_briefing_gate = second_validation_response.json()["gate_decision"]
    briefing_state = await _gate_state_for(memory_db_session, task["id"], "briefing")
    assert briefing_state.state == "active"
    assert briefing_state.current_decision_id == UUID(second_briefing_gate["id"])
    assert briefing_state.current_decision == "continue"


@pytest.mark.asyncio
async def test_task_block_change_clears_decomposition_and_execution_strategy_gate_states(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    plan_response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())
    assert plan_response.status_code == 201
    strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert strategy_response.status_code == 200

    block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Plan tracking display",
            "description": "Plan how package status appears in the order module.",
            "area": "orders",
            "order_index": 2,
            "acceptance_criteria": "Display planning criteria are recorded.",
            "status": "planned",
        },
    )
    assert block_response.status_code == 201

    briefing_state = await _gate_state_for(memory_db_session, task["id"], "briefing")
    assert briefing_state.state == "active"
    for gate in ("decomposition", "execution_strategy"):
        gate_state = await _gate_state_for(memory_db_session, task["id"], gate)
        assert gate_state.state == "missing"
        assert gate_state.current_decision_id is None
        assert gate_state.current_decision is None


@pytest.mark.asyncio
async def test_execution_plan_update_clears_execution_strategy_gate_state(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    plan_response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())
    assert plan_response.status_code == 201
    strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert strategy_response.status_code == 200

    update_response = await api_client.put(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(strategy_summary="Updated execution strategy planning artifact."),
    )
    assert update_response.status_code == 200

    decomposition_state = await _gate_state_for(memory_db_session, task["id"], "decomposition")
    assert decomposition_state.state == "active"
    strategy_state = await _gate_state_for(memory_db_session, task["id"], "execution_strategy")
    assert strategy_state.state == "missing"
    assert strategy_state.current_decision_id is None
    assert strategy_state.current_decision is None


@pytest.mark.asyncio
async def test_briefing_validation_persists_context_snapshot(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])

    response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")

    assert response.status_code == 200
    gate_decision = response.json()["gate_decision"]
    snapshot = gate_decision["context_snapshot"]
    snapshot_hash = gate_decision["context_snapshot_hash"]
    assert snapshot is not None
    assert snapshot_hash is not None
    assert len(snapshot_hash) == 64
    int(snapshot_hash, 16)
    assert snapshot_hash == _expected_context_snapshot_hash(snapshot)
    assert snapshot["project"]["id"] == project["id"]
    assert snapshot["task"]["id"] == task["id"]
    assert snapshot["briefing"]["id"] == briefing["id"]
    assert snapshot["briefing"]["revision"] == 1
    assert snapshot["active_gates"]["briefing"] is None
    assert snapshot["readiness"]["has_briefing"] is True
    assert snapshot["readiness"]["has_active_briefing_continue"] is False

    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert history_response.status_code == 200
    [history_gate_decision] = history_response.json()
    assert history_gate_decision["context_snapshot_hash"] == snapshot_hash


@pytest.mark.asyncio
async def test_context_snapshot_is_preserved_when_gate_is_superseded(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])

    validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert validation_response.status_code == 200
    gate_decision = validation_response.json()["gate_decision"]
    original_snapshot = gate_decision["context_snapshot"]
    original_snapshot_hash = gate_decision["context_snapshot_hash"]
    original_source_type = gate_decision["source_type"]
    original_source_name = gate_decision["source_name"]
    original_source_metadata = gate_decision["source_metadata"]
    assert original_snapshot["briefing"]["objective"] == briefing["objective"]
    assert original_snapshot_hash == _expected_context_snapshot_hash(original_snapshot)

    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(briefing, objective="Objetivo revisado depois do gate."),
    )
    assert update_response.status_code == 200

    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert history_response.status_code == 200
    superseded_gate = next(
        decision for decision in history_response.json() if decision["id"] == gate_decision["id"]
    )
    assert superseded_gate["status"] == "superseded"
    assert superseded_gate["context_snapshot"] == original_snapshot
    assert superseded_gate["context_snapshot_hash"] == original_snapshot_hash
    assert superseded_gate["source_type"] == original_source_type
    assert superseded_gate["source_name"] == original_source_name
    assert superseded_gate["source_metadata"] == original_source_metadata
    assert superseded_gate["context_snapshot"]["briefing"]["objective"] == briefing["objective"]


@pytest.mark.asyncio
async def test_decomposition_validation_snapshot_contains_task_blocks(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_briefing_ready_task(api_client, tmp_path, monkeypatch)
    block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Map order tracking fields",
            "description": "Define fields needed to show package tracking on an order.",
            "area": "orders",
            "order_index": 1,
            "acceptance_criteria": "Fields are listed before future coordination planning.",
            "status": "planned",
        },
    )
    assert block_response.status_code == 201

    response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")

    assert response.status_code == 200
    gate_decision = response.json()["gate_decision"]
    snapshot = gate_decision["context_snapshot"]
    assert snapshot is not None
    assert gate_decision["context_snapshot_hash"] == _expected_context_snapshot_hash(snapshot)
    assert [block["id"] for block in snapshot["task_blocks"]] == [block_response.json()["id"]]
    assert [block["revision"] for block in snapshot["task_blocks"]] == [1]
    assert snapshot["readiness"]["has_task_blocks"] is True
    assert snapshot["readiness"]["has_active_briefing_continue"] is True


@pytest.mark.asyncio
async def test_execution_strategy_validation_snapshot_contains_execution_plan(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    plan_response = await api_client.post(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(),
    )
    assert plan_response.status_code == 201

    response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")

    assert response.status_code == 200
    gate_decision = response.json()["gate_decision"]
    snapshot = gate_decision["context_snapshot"]
    assert snapshot is not None
    assert gate_decision["context_snapshot_hash"] == _expected_context_snapshot_hash(snapshot)
    assert snapshot["execution_plan"]["id"] == plan_response.json()["id"]
    assert snapshot["execution_plan"]["revision"] == 1
    assert snapshot["active_gates"]["decomposition"]["decision"] == "continue"
    assert snapshot["readiness"]["has_execution_plan"] is True
    assert snapshot["readiness"]["has_active_decomposition_continue"] is True


@pytest.mark.asyncio
async def test_task_context_returns_404_for_missing_task(api_client: AsyncClient) -> None:
    response = await api_client.get(f"/tasks/{uuid4()}/context")

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_qualify_clear_task_creates_continue_gate_decision_without_briefing(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = FakeQualificationProvider(
        QualificationProviderDecision(
            decision="continue",
            reason="A tarefa tem acao tecnica e objeto funcional claros.",
            evidence="Pedido solicita adicionar rastreamento de pacotes ao modulo de pedidos.",
            confidence=0.86,
        )
    )
    _use_qualification_provider(monkeypatch, provider)
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(
        api_client,
        project["id"],
        original_request="Adicionar rastreamento de pacotes dos Correios ao módulo de pedidos.",
    )

    response = await api_client.post(f"/tasks/{task['id']}/qualify")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "ready_for_briefing"
    assert body["gate_decision"]["gate"] == "qualification"
    assert body["gate_decision"]["decision"] == "continue"
    assert body["gate_decision"]["reason"]
    assert body["gate_decision"]["evidence"]
    assert body["gate_decision"]["status"] == "active"
    assert body["gate_decision"]["superseded_at"] is None
    assert body["gate_decision"]["superseded_reason"] is None
    assert body["gate_decision"]["source_type"] == "provider"
    assert body["gate_decision"]["source_name"] == "omniroute_qualification_provider"
    assert body["gate_decision"]["source_metadata"] is None
    _assert_source_metadata_is_safe(body["gate_decision"])
    assert provider.calls[0].title == task["title"]
    assert provider.calls[0].original_request == task["original_request"]

    gate_decisions_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert gate_decisions_response.status_code == 200
    assert [decision["decision"] for decision in gate_decisions_response.json()] == ["continue"]

    briefing_response = await api_client.get(f"/tasks/{task['id']}/briefing")
    assert briefing_response.status_code == 404


@pytest.mark.asyncio
async def test_update_briefing_supersedes_active_briefing_dependent_gates(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])

    qualification_response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={
            "gate": "qualification",
            "decision": "ask_user",
            "reason": "Falta contexto complementar.",
            "questions": "Qual usuario sera afetado?",
        },
    )
    assert qualification_response.status_code == 201
    assert qualification_response.json()["status"] == "active"

    first_validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert first_validation_response.status_code == 200
    first_gate_decision = first_validation_response.json()["gate_decision"]
    assert first_gate_decision["gate"] == "briefing"
    assert first_gate_decision["decision"] == "continue"
    assert first_gate_decision["status"] == "active"

    first_update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(
            briefing,
            objective="Adicionar rastreamento de pacotes com objetivo revisado uma vez.",
        ),
    )
    assert first_update_response.status_code == 200

    superseded_history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert superseded_history_response.status_code == 200
    first_superseded_briefing_gate = next(
        decision for decision in superseded_history_response.json() if decision["id"] == first_gate_decision["id"]
    )
    assert first_superseded_briefing_gate["status"] == "superseded"
    first_superseded_at = first_superseded_briefing_gate["superseded_at"]
    first_superseded_reason = first_superseded_briefing_gate["superseded_reason"]

    second_validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert second_validation_response.status_code == 200
    second_validation = second_validation_response.json()
    assert second_validation["task"]["status"] == "briefing_ready"
    second_briefing_gate = second_validation["gate_decision"]
    assert second_briefing_gate["gate"] == "briefing"
    assert second_briefing_gate["decision"] == "continue"
    assert second_briefing_gate["status"] == "active"
    assert second_briefing_gate["context_snapshot"]["briefing"]["revision"] == 2

    block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Map order tracking fields",
            "description": "Define fields needed to show package tracking on an order.",
            "area": "orders",
            "order_index": 1,
            "depends_on": "",
            "acceptance_criteria": "Fields are listed before future coordination planning.",
            "status": "planned",
        },
    )
    assert block_response.status_code == 201
    block = block_response.json()

    decomposition_response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")
    assert decomposition_response.status_code == 200
    decomposition_gate = decomposition_response.json()["gate_decision"]
    assert decomposition_gate["gate"] == "decomposition"
    assert decomposition_gate["decision"] == "continue"
    assert decomposition_gate["status"] == "active"

    execution_plan_response = await api_client.post(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(),
    )
    assert execution_plan_response.status_code == 201
    execution_plan = execution_plan_response.json()

    execution_strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert execution_strategy_response.status_code == 200
    execution_strategy_gate = execution_strategy_response.json()["gate_decision"]
    assert execution_strategy_gate["gate"] == "execution_strategy"
    assert execution_strategy_gate["decision"] == "continue"
    assert execution_strategy_gate["status"] == "active"

    risk_response = await api_client.post(f"/tasks/{task['id']}/risk/validate")
    assert risk_response.status_code == 200
    assert risk_response.json()["gate_decision"]["status"] == "active"

    second_update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(
            first_update_response.json(),
            objective="Adicionar rastreamento de pacotes com objetivo revisado novamente.",
        ),
    )
    assert second_update_response.status_code == 200

    task_after_update_response = await api_client.get(f"/tasks/{task['id']}")
    assert task_after_update_response.status_code == 200
    assert task_after_update_response.json()["status"] == "ready_for_briefing"

    gate_decisions_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert gate_decisions_response.status_code == 200
    gate_decisions = gate_decisions_response.json()

    first_briefing_gate_after_update = next(
        decision for decision in gate_decisions if decision["id"] == first_gate_decision["id"]
    )
    assert first_briefing_gate_after_update["status"] == "superseded"
    assert first_briefing_gate_after_update["superseded_at"] == first_superseded_at
    assert first_briefing_gate_after_update["superseded_reason"] == first_superseded_reason

    qualification_gate = next(decision for decision in gate_decisions if decision["gate"] == "qualification")
    risk_gate = next(decision for decision in gate_decisions if decision["gate"] == "risk")
    current_briefing_gate = next(decision for decision in gate_decisions if decision["id"] == second_briefing_gate["id"])
    current_decomposition_gate = next(
        decision for decision in gate_decisions if decision["id"] == decomposition_gate["id"]
    )
    current_execution_strategy_gate = next(
        decision for decision in gate_decisions if decision["id"] == execution_strategy_gate["id"]
    )
    assert qualification_gate["status"] == "active"
    assert qualification_gate["superseded_at"] is None
    assert qualification_gate["superseded_reason"] is None
    assert risk_gate["status"] == "superseded"
    assert risk_gate["superseded_at"]
    assert risk_gate["superseded_reason"] == "Briefing was updated after this risk decision."
    assert current_briefing_gate["status"] == "superseded"
    assert current_briefing_gate["superseded_at"]
    assert current_briefing_gate["superseded_reason"] == "Briefing was updated after this gate decision."
    assert current_decomposition_gate["status"] == "superseded"
    assert current_decomposition_gate["superseded_at"]
    assert (
        current_decomposition_gate["superseded_reason"]
        == "Briefing was updated after this decomposition decision."
    )
    assert current_execution_strategy_gate["status"] == "superseded"
    assert current_execution_strategy_gate["superseded_at"]
    assert (
        current_execution_strategy_gate["superseded_reason"]
        == "Briefing was updated after this execution strategy decision."
    )

    blocks_response = await api_client.get(f"/tasks/{task['id']}/blocks")
    assert blocks_response.status_code == 200
    assert [item["id"] for item in blocks_response.json()] == [block["id"]]

    execution_plan_after_update_response = await api_client.get(f"/tasks/{task['id']}/execution-plan")
    assert execution_plan_after_update_response.status_code == 200
    assert execution_plan_after_update_response.json()["id"] == execution_plan["id"]

    third_validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert third_validation_response.status_code == 200
    third_validation = third_validation_response.json()
    assert third_validation["task"]["status"] == "briefing_ready"
    third_briefing_gate = third_validation["gate_decision"]
    assert third_briefing_gate["gate"] == "briefing"
    assert third_briefing_gate["decision"] == "continue"
    assert third_briefing_gate["status"] == "active"
    assert third_briefing_gate["superseded_at"] is None
    assert third_briefing_gate["superseded_reason"] is None

    blocked_plan_update_response = await api_client.put(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(strategy_summary="Attempt update with superseded decomposition gate."),
    )
    assert blocked_plan_update_response.status_code == 422
    assert blocked_plan_update_response.json() == {
        "code": "validation_error",
        "detail": "Task must have decomposition + continue before execution strategy planning.",
    }

    blocked_strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert blocked_strategy_response.status_code == 422
    assert blocked_strategy_response.json() == {
        "code": "validation_error",
        "detail": "Task must have decomposition + continue before execution strategy planning.",
    }

    second_decomposition_response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")
    assert second_decomposition_response.status_code == 200
    second_decomposition_gate = second_decomposition_response.json()["gate_decision"]
    assert second_decomposition_gate["gate"] == "decomposition"
    assert second_decomposition_gate["decision"] == "continue"
    assert second_decomposition_gate["status"] == "active"

    allowed_plan_update_response = await api_client.put(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(strategy_summary="Updated after active decomposition gate."),
    )
    assert allowed_plan_update_response.status_code == 200
    assert allowed_plan_update_response.json()["strategy_summary"] == "Updated after active decomposition gate."

    allowed_strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert allowed_strategy_response.status_code == 200
    second_execution_strategy_gate = allowed_strategy_response.json()["gate_decision"]
    assert second_execution_strategy_gate["gate"] == "execution_strategy"
    assert second_execution_strategy_gate["decision"] == "continue"
    assert second_execution_strategy_gate["status"] == "active"

    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert history_response.status_code == 200
    history = history_response.json()
    briefing_history = [decision for decision in history if decision["gate"] == "briefing"]
    assert [decision["id"] for decision in briefing_history] == [
        first_gate_decision["id"],
        second_briefing_gate["id"],
        third_briefing_gate["id"],
    ]
    assert [decision["status"] for decision in briefing_history] == ["superseded", "superseded", "active"]
    assert any(decision["gate"] == "decomposition" and decision["status"] == "superseded" for decision in history)
    assert any(decision["gate"] == "decomposition" and decision["status"] == "active" for decision in history)
    assert any(
        decision["gate"] == "execution_strategy" and decision["status"] == "superseded"
        for decision in history
    )
    assert any(
        decision["gate"] == "execution_strategy" and decision["status"] == "active"
        for decision in history
    )
    assert any(decision["gate"] == "qualification" and decision["status"] == "active" for decision in history)
    assert any(decision["gate"] == "risk" and decision["status"] == "superseded" for decision in history)


@pytest.mark.asyncio
async def test_create_execution_plan_requires_active_decomposition_after_briefing_revalidation(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])

    qualification_response = await _qualify_task_as_clear(api_client, task["id"], monkeypatch)
    risk_response = await api_client.post(f"/tasks/{task['id']}/risk/validate")
    assert risk_response.status_code == 200

    briefing_validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert briefing_validation_response.status_code == 200
    assert briefing_validation_response.json()["task"]["status"] == "briefing_ready"

    block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Map order tracking fields",
            "description": "Define fields needed to show package tracking on an order.",
            "area": "orders",
            "order_index": 1,
            "depends_on": "",
            "acceptance_criteria": "Fields are listed before future coordination planning.",
            "status": "planned",
        },
    )
    assert block_response.status_code == 201

    first_decomposition_response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")
    assert first_decomposition_response.status_code == 200
    first_decomposition_gate = first_decomposition_response.json()["gate_decision"]
    assert first_decomposition_gate["status"] == "active"

    briefing_update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(briefing, objective="Objetivo revisado antes do plano."),
    )
    assert briefing_update_response.status_code == 200

    second_briefing_validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert second_briefing_validation_response.status_code == 200
    assert second_briefing_validation_response.json()["task"]["status"] == "briefing_ready"

    blocked_plan_create_response = await api_client.post(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(),
    )
    assert blocked_plan_create_response.status_code == 422
    assert blocked_plan_create_response.json() == {
        "code": "validation_error",
        "detail": "Task must have decomposition + continue before execution strategy planning.",
    }

    second_decomposition_response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")
    assert second_decomposition_response.status_code == 200
    second_decomposition_gate = second_decomposition_response.json()["gate_decision"]
    assert second_decomposition_gate["status"] == "active"

    allowed_plan_create_response = await api_client.post(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(),
    )
    assert allowed_plan_create_response.status_code == 201

    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert history_response.status_code == 200
    history = history_response.json()
    decomposition_history = [decision for decision in history if decision["gate"] == "decomposition"]
    assert [decision["id"] for decision in decomposition_history] == [
        first_decomposition_gate["id"],
        second_decomposition_gate["id"],
    ]
    assert [decision["status"] for decision in decomposition_history] == ["superseded", "active"]
    assert any(decision["gate"] == "qualification" and decision["status"] == "active" for decision in history)
    assert any(decision["gate"] == "risk" and decision["status"] == "superseded" for decision in history)


@pytest.mark.asyncio
async def test_update_briefing_regresses_task_when_active_briefing_gate_is_superseded(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])

    first_validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert first_validation_response.status_code == 200
    first_gate_decision = first_validation_response.json()["gate_decision"]

    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(
            briefing,
            objective="Adicionar rastreamento de pacotes com objetivo revisado.",
        ),
    )
    assert update_response.status_code == 200
    task_after_update_response = await api_client.get(f"/tasks/{task['id']}")
    assert task_after_update_response.status_code == 200
    assert task_after_update_response.json()["status"] == "ready_for_briefing"

    gate_decisions_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert gate_decisions_response.status_code == 200
    briefing_gate = next(decision for decision in gate_decisions_response.json() if decision["gate"] == "briefing")
    assert briefing_gate["id"] == first_gate_decision["id"]
    assert briefing_gate["status"] == "superseded"
    assert briefing_gate["superseded_at"]
    assert briefing_gate["superseded_reason"] == "Briefing was updated after this gate decision."

    second_validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert second_validation_response.status_code == 200
    second_validation = second_validation_response.json()
    assert second_validation["task"]["status"] == "briefing_ready"
    second_gate_decision = second_validation["gate_decision"]
    assert second_gate_decision["gate"] == "briefing"
    assert second_gate_decision["decision"] == "continue"
    assert second_gate_decision["status"] == "active"
    assert second_gate_decision["superseded_at"] is None
    assert second_gate_decision["superseded_reason"] is None

    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert history_response.status_code == 200
    briefing_history = [decision for decision in history_response.json() if decision["gate"] == "briefing"]
    assert [decision["id"] for decision in briefing_history] == [
        first_gate_decision["id"],
        second_gate_decision["id"],
    ]
    assert [decision["status"] for decision in briefing_history] == ["superseded", "active"]


@pytest.mark.asyncio
async def test_update_briefing_without_relevant_changes_keeps_task_status_and_active_gate(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])

    validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert validation_response.status_code == 200
    assert validation_response.json()["task"]["status"] == "briefing_ready"

    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(briefing),
    )
    assert update_response.status_code == 200

    task_response = await api_client.get(f"/tasks/{task['id']}")
    assert task_response.status_code == 200
    assert task_response.json()["status"] == "briefing_ready"

    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert history_response.status_code == 200
    briefing_history = [decision for decision in history_response.json() if decision["gate"] == "briefing"]
    assert [decision["status"] for decision in briefing_history] == ["active"]


@pytest.mark.asyncio
async def test_update_briefing_does_not_regress_without_active_briefing_gate(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])

    validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert validation_response.status_code == 200

    first_update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(briefing, objective="Objetivo revisado uma vez."),
    )
    assert first_update_response.status_code == 200
    task_response = await api_client.get(f"/tasks/{task['id']}")
    assert task_response.status_code == 200
    assert task_response.json()["status"] == "ready_for_briefing"

    task_model = await memory_db_session.get(Task, UUID(task["id"]))
    assert task_model is not None
    task_model.status = "briefing_ready"

    second_update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(first_update_response.json(), included_scope="Escopo revisado sem gate ativo."),
    )
    assert second_update_response.status_code == 200

    task_after_second_update_response = await api_client.get(f"/tasks/{task['id']}")
    assert task_after_second_update_response.status_code == 200
    assert task_after_second_update_response.json()["status"] == "briefing_ready"

    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert history_response.status_code == 200
    briefing_history = [decision for decision in history_response.json() if decision["gate"] == "briefing"]
    assert [decision["status"] for decision in briefing_history] == ["superseded"]


@pytest.mark.parametrize(
    ("gate_payload", "expected_status"),
    [
        (
            {"gate": "risk", "decision": "blocked", "reason": "Risco operacional bloqueante."},
            "blocked",
        ),
        (
            {"gate": "risk", "decision": "needs_human", "reason": "Precisa de decisao humana."},
            "needs_human",
        ),
    ],
)
@pytest.mark.asyncio
async def test_update_briefing_supersedes_gate_but_keeps_blocked_or_needs_human_task_status(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    gate_payload: dict,
    expected_status: str,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])

    validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert validation_response.status_code == 200
    assert validation_response.json()["task"]["status"] == "briefing_ready"

    gate_response = await api_client.post(f"/tasks/{task['id']}/gate-decisions", json=gate_payload)
    assert gate_response.status_code == 201
    task_before_update_response = await api_client.get(f"/tasks/{task['id']}")
    assert task_before_update_response.status_code == 200
    assert task_before_update_response.json()["status"] == expected_status

    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(briefing, objective=f"Objetivo revisado para {expected_status}."),
    )
    assert update_response.status_code == 200

    task_after_update_response = await api_client.get(f"/tasks/{task['id']}")
    assert task_after_update_response.status_code == 200
    assert task_after_update_response.json()["status"] == expected_status

    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert history_response.status_code == 200
    briefing_history = [decision for decision in history_response.json() if decision["gate"] == "briefing"]
    assert [decision["status"] for decision in briefing_history] == ["superseded"]


@pytest.mark.asyncio
async def test_update_briefing_supersedes_gate_but_keeps_cancelled_task_status(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])

    validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert validation_response.status_code == 200
    assert validation_response.json()["task"]["status"] == "briefing_ready"

    task_model = await memory_db_session.get(Task, UUID(task["id"]))
    assert task_model is not None
    task_model.status = "cancelled"

    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(briefing, objective="Objetivo revisado para task cancelada."),
    )
    assert update_response.status_code == 200

    task_after_update_response = await api_client.get(f"/tasks/{task['id']}")
    assert task_after_update_response.status_code == 200
    assert task_after_update_response.json()["status"] == "cancelled"

    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert history_response.status_code == 200
    briefing_history = [decision for decision in history_response.json() if decision["gate"] == "briefing"]
    assert [decision["status"] for decision in briefing_history] == ["superseded"]


@pytest.mark.asyncio
async def test_qualify_vague_task_creates_ask_user_gate_decision(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = FakeQualificationProvider(
        QualificationProviderDecision(
            decision="ask_user",
            reason="O pedido usa linguagem generica e nao define resultado tecnico.",
            questions=[
                "Qual resultado tecnico voce quer produzir com essa melhoria?",
                "Qual parte do produto deve ser alterada?",
            ],
            confidence=0.78,
        )
    )
    _use_qualification_provider(monkeypatch, provider)
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"], original_request="Melhorar")

    response = await api_client.post(f"/tasks/{task['id']}/qualify")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "qualifying"
    assert body["gate_decision"]["gate"] == "qualification"
    assert body["gate_decision"]["decision"] == "ask_user"
    assert "Qual resultado tecnico voce quer produzir" in body["gate_decision"]["questions"]
    assert "Qual parte do produto deve ser alterada" in body["gate_decision"]["questions"]


@pytest.mark.asyncio
async def test_qualify_meta_task_never_creates_continue_gate_decision(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = FakeQualificationProvider(
        QualificationProviderDecision(
            decision="ask_user",
            reason="A mensagem parece testar o ForgeDesk e nao descreve uma tarefa tecnica.",
            questions=[
                "Essa Task e apenas um teste do ForgeDesk?",
                "Qual trabalho tecnico voce quer que o ForgeDesk planeje?",
                "Qual resultado voce espera obter?",
            ],
            confidence=0.82,
        )
    )
    _use_qualification_provider(monkeypatch, provider)
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(
        api_client,
        project["id"],
        original_request="quero saber o que acontece se eu criar essa task assim",
    )

    response = await api_client.post(f"/tasks/{task['id']}/qualify")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "qualifying"
    assert body["gate_decision"]["gate"] == "qualification"
    assert body["gate_decision"]["decision"] != "continue"
    assert "apenas um teste" in body["gate_decision"]["questions"]


@pytest.mark.asyncio
async def test_qualify_invalid_provider_response_creates_needs_human_gate_decision(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = FakeQualificationProvider(
        error=QualificationProviderError("OmniRoute returned invalid qualification JSON.")
    )
    _use_qualification_provider(monkeypatch, provider)
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(
        api_client,
        project["id"],
        original_request="Adicionar rastreamento de pacotes dos Correios ao módulo de pedidos.",
    )

    response = await api_client.post(f"/tasks/{task['id']}/qualify")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "needs_human"
    assert body["gate_decision"]["gate"] == "qualification"
    assert body["gate_decision"]["decision"] == "needs_human"
    assert "Automatic qualification failed" in body["gate_decision"]["reason"]
    assert body["gate_decision"]["questions"] == ""
    assert body["gate_decision"]["source_type"] == "system"
    assert body["gate_decision"]["source_name"] == "qualification_provider_failure_fallback"
    assert body["gate_decision"]["source_metadata"] is None
    _assert_source_metadata_is_safe(body["gate_decision"])


@pytest.mark.asyncio
async def test_qualification_provider_failure_log_and_reason_do_not_expose_raw_provider_detail(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING, logger="app.services.task_qualification_service")
    provider = FakeQualificationProvider(
        error=QualificationProviderError("provider failed with secret token abc123")
    )
    _use_qualification_provider(monkeypatch, provider)
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(f"/tasks/{task['id']}/qualify")

    assert response.status_code == 200
    body = response.json()
    assert body["gate_decision"]["decision"] == "needs_human"
    assert body["gate_decision"]["reason"] == "Automatic qualification failed; human review is required."
    assert "qualification_provider_failure" in caplog.text
    assert f"task_id={task['id']}" in caplog.text
    assert "provider failed with secret token" not in caplog.text
    assert "abc123" not in caplog.text


@pytest.mark.asyncio
async def test_qualify_unavailable_provider_does_not_use_mock_questions(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = FakeQualificationProvider(
        error=QualificationProviderError("OmniRoute qualification request failed.")
    )
    _use_qualification_provider(monkeypatch, provider)
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"], original_request="Melhorar")

    response = await api_client.post(f"/tasks/{task['id']}/qualify")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "needs_human"
    assert body["gate_decision"]["decision"] == "needs_human"
    assert body["gate_decision"]["questions"] == ""


@pytest.mark.asyncio
async def test_qualify_missing_task_returns_404(api_client: AsyncClient) -> None:
    missing_task_id = uuid4()

    response = await api_client.post(f"/tasks/{missing_task_id}/qualify")

    assert response.status_code == 404
    assert response.json() == {
        "code": "not_found",
        "detail": f"task not found: {missing_task_id}",
    }


@pytest.mark.asyncio
async def test_create_list_and_get_task_for_existing_project(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)

    created_task = await _create_task(api_client, project["id"])

    assert created_task["project_id"] == project["id"]
    assert created_task["title"] == "Qualify package tracking"
    assert created_task["original_request"] == "Quero adicionar rastreamento de pacotes dos Correios."
    assert created_task["status"] == "received"
    assert created_task["closed_at"] is None

    list_response = await api_client.get(f"/projects/{project['id']}/tasks")
    assert list_response.status_code == 200
    assert [task["id"] for task in list_response.json()] == [created_task["id"]]

    get_response = await api_client.get(f"/tasks/{created_task['id']}")
    assert get_response.status_code == 200
    assert get_response.json() == created_task


@pytest.mark.asyncio
async def test_create_task_rejects_missing_project(api_client: AsyncClient) -> None:
    missing_project_id = uuid4()

    response = await api_client.post(
        f"/projects/{missing_project_id}/tasks",
        json={"title": "Missing", "original_request": "This project does not exist."},
    )

    assert response.status_code == 404
    assert response.json() == {
        "code": "not_found",
        "detail": f"project not found: {missing_project_id}",
    }


@pytest.mark.asyncio
async def test_create_and_get_briefing_for_existing_task(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    briefing_payload = {
        "objective": "Entender escopo do rastreamento.",
        "included_scope": "Perguntas e contrato inicial.",
        "excluded_scope": "Execucao tecnica.",
        "affected_users": "Operador local.",
        "expected_flow": "Criar task, preencher briefing, registrar gates.",
        "rules_and_exceptions": "Nada executa ainda.",
        "integrations": "Nenhuma.",
        "acceptance_criteria": "Briefing persistido e legivel.",
        "open_questions": "Quem visualiza o status?",
        "assumptions": "Projeto existente.",
        "risks": "Escopo ainda incompleto.",
        "status": "ready",
    }

    create_response = await api_client.post(f"/tasks/{task['id']}/briefing", json=briefing_payload)
    assert create_response.status_code == 201
    created_briefing = create_response.json()
    assert created_briefing["task_id"] == task["id"]
    assert created_briefing["status"] == "ready"
    assert created_briefing["revision"] == 1

    get_response = await api_client.get(f"/tasks/{task['id']}/briefing")
    assert get_response.status_code == 200
    assert get_response.json() == created_briefing


@pytest.mark.asyncio
async def test_update_briefing_for_existing_task(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    await _create_briefing(api_client, task["id"])

    response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json={
            "objective": "Objetivo atualizado.",
            "included_scope": "Escopo atualizado.",
            "acceptance_criteria": "Criterio atualizado.",
            "open_questions": "sem pendências",
            "status": "ready",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["objective"] == "Objetivo atualizado."
    assert body["included_scope"] == "Escopo atualizado."
    assert body["acceptance_criteria"] == "Criterio atualizado."
    assert body["revision"] == 2


@pytest.mark.asyncio
async def test_update_briefing_without_relevant_change_keeps_revision(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])

    response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(briefing),
    )

    assert response.status_code == 200
    assert response.json()["revision"] == 1


@pytest.mark.asyncio
async def test_create_briefing_rejects_missing_task(api_client: AsyncClient) -> None:
    missing_task_id = uuid4()

    response = await api_client.post(
        f"/tasks/{missing_task_id}/briefing",
        json={"objective": "No task."},
    )

    assert response.status_code == 404
    assert response.json() == {
        "code": "not_found",
        "detail": f"task not found: {missing_task_id}",
    }


@pytest.mark.asyncio
async def test_validate_complete_briefing_creates_continue_gate_decision(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    await _create_briefing(api_client, task["id"])

    response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "briefing_ready"
    assert body["gate_decision"]["gate"] == "briefing"
    assert body["gate_decision"]["decision"] == "continue"
    assert body["gate_decision"]["reason"]
    assert body["gate_decision"]["evidence"]
    assert body["gate_decision"]["source_type"] == "internal_validator"
    assert body["gate_decision"]["source_name"] == "briefing_validation_service"
    assert body["gate_decision"]["source_metadata"] is None


@pytest.mark.asyncio
async def test_validate_incomplete_briefing_creates_ask_user_gate_decision(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    await _create_briefing(api_client, task["id"], objective="", acceptance_criteria="")

    response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "qualifying"
    assert body["gate_decision"]["gate"] == "briefing"
    assert body["gate_decision"]["decision"] == "ask_user"
    assert "objetivo" in body["gate_decision"]["questions"].lower()
    assert "critérios" in body["gate_decision"]["questions"].lower()


@pytest.mark.asyncio
async def test_validate_missing_briefing_creates_ask_user_gate_decision_without_creating_briefing(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "qualifying"
    assert body["gate_decision"]["gate"] == "briefing"
    assert body["gate_decision"]["decision"] == "ask_user"
    assert body["gate_decision"]["questions"]

    briefing_response = await api_client.get(f"/tasks/{task['id']}/briefing")
    assert briefing_response.status_code == 404


@pytest.mark.asyncio
async def test_validate_briefing_with_human_risk_creates_needs_human_gate_decision(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    await _create_briefing(
        api_client,
        task["id"],
        risks="Risco alto: precisa aprovação humana antes de avançar.",
    )

    response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "needs_human"
    assert body["gate_decision"]["gate"] == "briefing"
    assert body["gate_decision"]["decision"] == "needs_human"
    assert body["gate_decision"]["reason"]


@pytest.mark.asyncio
async def test_validate_blocked_briefing_creates_blocked_gate_decision(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    await _create_briefing(
        api_client,
        task["id"],
        risks="Bloqueado: tarefa inviável no contexto atual.",
    )

    response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "blocked"
    assert body["task"]["closed_at"] is not None
    assert body["gate_decision"]["gate"] == "briefing"
    assert body["gate_decision"]["decision"] == "blocked"
    assert body["gate_decision"]["reason"]


@pytest.mark.asyncio
async def test_validate_briefing_missing_task_returns_404(api_client: AsyncClient) -> None:
    missing_task_id = uuid4()

    response = await api_client.post(f"/tasks/{missing_task_id}/briefing/validate")

    assert response.status_code == 404
    assert response.json() == {
        "code": "not_found",
        "detail": f"task not found: {missing_task_id}",
    }


@pytest.mark.asyncio
async def test_create_task_block_is_allowed_for_briefing_ready_task(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_briefing_ready_task(api_client, tmp_path, monkeypatch)

    response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Map order tracking fields",
            "description": "Define fields needed to show package tracking on an order.",
            "area": "orders",
            "order_index": 1,
            "depends_on": "",
            "acceptance_criteria": "Fields are listed before any future execution.",
            "status": "planned",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["task_id"] == task["id"]
    assert body["title"] == "Map order tracking fields"
    assert body["status"] == "planned"
    assert body["revision"] == 1

    task_response = await api_client.get(f"/tasks/{task['id']}")
    assert task_response.status_code == 200
    assert task_response.json()["status"] == "briefing_ready"


@pytest.mark.asyncio
async def test_create_task_block_is_rejected_before_briefing_ready(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Premature block",
            "description": "Should not be accepted before briefing_ready.",
            "acceptance_criteria": "Rejected.",
        },
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "Task must have a validated briefing before Gate 3 decomposition.",
    }


@pytest.mark.asyncio
async def test_create_task_block_requires_active_briefing_continue_gate(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    qualification_response = await _qualify_task_as_clear(api_client, task["id"], monkeypatch)
    risk_response = await api_client.post(f"/tasks/{task['id']}/risk/validate")
    assert risk_response.status_code == 200

    task_model = await memory_db_session.get(Task, UUID(task["id"]))
    assert task_model is not None
    task_model.status = "briefing_ready"

    response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Bypass block",
            "description": "Should not be accepted without an active briefing gate.",
            "acceptance_criteria": "Rejected.",
        },
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "Task must have active briefing + continue before Gate 3 decomposition.",
    }

    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert history_response.status_code == 200
    history = history_response.json()
    assert any(decision["gate"] == "qualification" and decision["status"] == "active" for decision in history)
    assert any(decision["gate"] == "risk" and decision["status"] == "active" for decision in history)
    assert not any(decision["gate"] == "briefing" and decision["status"] == "active" for decision in history)


@pytest.mark.asyncio
async def test_superseded_briefing_continue_does_not_allow_decomposition(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])

    validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert validation_response.status_code == 200
    briefing_gate = validation_response.json()["gate_decision"]
    assert briefing_gate["gate"] == "briefing"
    assert briefing_gate["decision"] == "continue"
    assert briefing_gate["status"] == "active"

    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(briefing, objective="Objetivo revisado invalida o gate vigente."),
    )
    assert update_response.status_code == 200

    task_model = await memory_db_session.get(Task, UUID(task["id"]))
    assert task_model is not None
    task_model.status = "briefing_ready"

    block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Bypass block after supersede",
            "description": "Should not be accepted with only a superseded briefing gate.",
            "acceptance_criteria": "Rejected.",
        },
    )
    assert block_response.status_code == 422
    assert block_response.json() == {
        "code": "validation_error",
        "detail": "Task must have active briefing + continue before Gate 3 decomposition.",
    }

    decomposition_response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")
    assert decomposition_response.status_code == 422
    assert decomposition_response.json() == {
        "code": "validation_error",
        "detail": "Task must have active briefing + continue before Gate 3 decomposition.",
    }

    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert history_response.status_code == 200
    briefing_history = [decision for decision in history_response.json() if decision["gate"] == "briefing"]
    assert [decision["id"] for decision in briefing_history] == [briefing_gate["id"]]
    assert [decision["status"] for decision in briefing_history] == ["superseded"]


@pytest.mark.asyncio
async def test_validate_decomposition_requires_active_briefing_continue_gate(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    qualification_response = await _qualify_task_as_clear(api_client, task["id"], monkeypatch)
    risk_response = await api_client.post(f"/tasks/{task['id']}/risk/validate")
    assert risk_response.status_code == 200

    task_model = await memory_db_session.get(Task, UUID(task["id"]))
    assert task_model is not None
    task_model.status = "briefing_ready"

    response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "Task must have active briefing + continue before Gate 3 decomposition.",
    }


@pytest.mark.asyncio
async def test_new_briefing_validation_reallows_decomposition_after_superseded_gate(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    briefing = await _create_briefing(api_client, task["id"])

    first_validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert first_validation_response.status_code == 200
    first_briefing_gate = first_validation_response.json()["gate_decision"]
    assert first_briefing_gate["status"] == "active"

    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(briefing, objective="Objetivo revisado antes da decomposicao."),
    )
    assert update_response.status_code == 200

    second_validation_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert second_validation_response.status_code == 200
    second_validation = second_validation_response.json()
    assert second_validation["task"]["status"] == "briefing_ready"
    second_briefing_gate = second_validation["gate_decision"]
    assert second_briefing_gate["gate"] == "briefing"
    assert second_briefing_gate["decision"] == "continue"
    assert second_briefing_gate["status"] == "active"
    assert second_briefing_gate["context_snapshot"]["briefing"]["revision"] == 2

    block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Map order tracking fields",
            "description": "Define fields needed to show package tracking on an order.",
            "area": "orders",
            "order_index": 1,
            "acceptance_criteria": "Fields are listed before future work.",
            "status": "planned",
        },
    )
    assert block_response.status_code == 201

    decomposition_response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")
    assert decomposition_response.status_code == 200
    decomposition_gate = decomposition_response.json()["gate_decision"]
    assert decomposition_gate["gate"] == "decomposition"
    assert decomposition_gate["decision"] == "continue"
    assert decomposition_gate["status"] == "active"

    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert history_response.status_code == 200
    history = history_response.json()
    briefing_history = [decision for decision in history if decision["gate"] == "briefing"]
    assert [decision["id"] for decision in briefing_history] == [
        first_briefing_gate["id"],
        second_briefing_gate["id"],
    ]
    assert [decision["status"] for decision in briefing_history] == ["superseded", "active"]
    assert any(decision["gate"] == "decomposition" and decision["status"] == "active" for decision in history)


@pytest.mark.asyncio
async def test_create_task_block_supersedes_decomposition_and_execution_strategy_gates(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    await _create_briefing(api_client, task["id"])

    qualification_response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={
            "gate": "qualification",
            "decision": "ask_user",
            "reason": "Falta contexto complementar.",
            "questions": "Qual usuario sera afetado?",
        },
    )
    assert qualification_response.status_code == 201

    briefing_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert briefing_response.status_code == 200
    briefing_gate = briefing_response.json()["gate_decision"]
    assert briefing_gate["status"] == "active"

    first_block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Map order tracking fields",
            "description": "Define fields needed to show package tracking on an order.",
            "area": "orders",
            "order_index": 1,
            "acceptance_criteria": "Fields are listed before future coordination planning.",
            "status": "planned",
        },
    )
    assert first_block_response.status_code == 201
    first_block = first_block_response.json()

    decomposition_response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")
    assert decomposition_response.status_code == 200
    decomposition_gate = decomposition_response.json()["gate_decision"]
    assert decomposition_gate["gate"] == "decomposition"
    assert decomposition_gate["decision"] == "continue"
    assert decomposition_gate["status"] == "active"

    execution_plan_response = await api_client.post(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(),
    )
    assert execution_plan_response.status_code == 201
    execution_plan = execution_plan_response.json()

    execution_strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert execution_strategy_response.status_code == 200
    execution_strategy_gate = execution_strategy_response.json()["gate_decision"]
    assert execution_strategy_gate["gate"] == "execution_strategy"
    assert execution_strategy_gate["decision"] == "continue"
    assert execution_strategy_gate["status"] == "active"

    risk_response = await api_client.post(f"/tasks/{task['id']}/risk/validate")
    assert risk_response.status_code == 200
    risk_gate = risk_response.json()["gate_decision"]

    second_block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Plan tracking display",
            "description": "Plan how package status appears in the order module.",
            "area": "orders",
            "order_index": 2,
            "depends_on": "Map order tracking fields",
            "acceptance_criteria": "Display planning criteria are recorded.",
            "status": "planned",
        },
    )
    assert second_block_response.status_code == 201
    second_block = second_block_response.json()

    blocked_plan_update_response = await api_client.put(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(strategy_summary="Attempt update after task blocks changed."),
    )
    assert blocked_plan_update_response.status_code == 422
    assert blocked_plan_update_response.json() == {
        "code": "validation_error",
        "detail": "Task must have decomposition + continue before execution strategy planning.",
    }

    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert history_response.status_code == 200
    history = history_response.json()
    qualification_gate = next(decision for decision in history if decision["id"] == qualification_response.json()["id"])
    current_briefing_gate = next(decision for decision in history if decision["id"] == briefing_gate["id"])
    risk_gate_after_update = next(decision for decision in history if decision["id"] == risk_gate["id"])
    current_decomposition_gate = next(decision for decision in history if decision["id"] == decomposition_gate["id"])
    current_execution_strategy_gate = next(
        decision for decision in history if decision["id"] == execution_strategy_gate["id"]
    )
    assert qualification_gate["status"] == "active"
    assert current_briefing_gate["status"] == "active"
    assert risk_gate_after_update["status"] == "active"
    assert current_decomposition_gate["status"] == "superseded"
    assert current_decomposition_gate["superseded_at"]
    assert (
        current_decomposition_gate["superseded_reason"]
        == "Task blocks were changed after this decomposition decision."
    )
    assert current_execution_strategy_gate["status"] == "superseded"
    assert current_execution_strategy_gate["superseded_at"]
    assert (
        current_execution_strategy_gate["superseded_reason"]
        == "Task blocks were changed after this execution strategy decision."
    )

    blocks_response = await api_client.get(f"/tasks/{task['id']}/blocks")
    assert blocks_response.status_code == 200
    assert [block["id"] for block in blocks_response.json()] == [first_block["id"], second_block["id"]]

    execution_plan_after_blocks_response = await api_client.get(f"/tasks/{task['id']}/execution-plan")
    assert execution_plan_after_blocks_response.status_code == 200
    assert execution_plan_after_blocks_response.json()["id"] == execution_plan["id"]

    second_decomposition_response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")
    assert second_decomposition_response.status_code == 200
    second_decomposition_gate = second_decomposition_response.json()["gate_decision"]
    assert second_decomposition_gate["gate"] == "decomposition"
    assert second_decomposition_gate["decision"] == "continue"
    assert second_decomposition_gate["status"] == "active"

    allowed_plan_update_response = await api_client.put(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(strategy_summary="Updated after task block revalidation."),
    )
    assert allowed_plan_update_response.status_code == 200
    assert allowed_plan_update_response.json()["strategy_summary"] == "Updated after task block revalidation."

    allowed_strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert allowed_strategy_response.status_code == 200
    second_execution_strategy_gate = allowed_strategy_response.json()["gate_decision"]
    assert second_execution_strategy_gate["gate"] == "execution_strategy"
    assert second_execution_strategy_gate["decision"] == "continue"
    assert second_execution_strategy_gate["status"] == "active"

    final_history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert final_history_response.status_code == 200
    final_history = final_history_response.json()
    assert any(decision["gate"] == "decomposition" and decision["status"] == "superseded" for decision in final_history)
    assert any(decision["gate"] == "decomposition" and decision["status"] == "active" for decision in final_history)
    assert any(
        decision["gate"] == "execution_strategy" and decision["status"] == "superseded"
        for decision in final_history
    )
    assert any(
        decision["gate"] == "execution_strategy" and decision["status"] == "active"
        for decision in final_history
    )


@pytest.mark.asyncio
async def test_list_task_blocks_for_task_returns_planning_blocks(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_briefing_ready_task(api_client, tmp_path, monkeypatch)
    first_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Map order tracking fields",
            "description": "Define fields needed to show package tracking on an order.",
            "area": "orders",
            "order_index": 1,
            "acceptance_criteria": "Fields are listed before future work.",
            "status": "planned",
        },
    )
    second_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Plan tracking display",
            "description": "Plan how package status appears in the order module.",
            "area": "orders",
            "order_index": 2,
            "depends_on": "Map order tracking fields",
            "acceptance_criteria": "Display planning criteria are recorded.",
            "status": "planned",
        },
    )
    assert first_response.status_code == 201
    assert second_response.status_code == 201

    response = await api_client.get(f"/tasks/{task['id']}/blocks")

    assert response.status_code == 200
    assert [block["title"] for block in response.json()] == [
        "Map order tracking fields",
        "Plan tracking display",
    ]


@pytest.mark.asyncio
async def test_validate_decomposition_with_complete_blocks_creates_continue_gate_decision(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_briefing_ready_task(api_client, tmp_path, monkeypatch)
    block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Map order tracking fields",
            "description": "Define fields needed to show package tracking on an order.",
            "area": "orders",
            "order_index": 1,
            "acceptance_criteria": "Fields are listed before future work.",
            "status": "planned",
        },
    )
    assert block_response.status_code == 201

    response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "briefing_ready"
    assert body["gate_decision"]["gate"] == "decomposition"
    assert body["gate_decision"]["decision"] == "continue"
    assert body["gate_decision"]["evidence"]
    assert body["gate_decision"]["source_type"] == "internal_validator"
    assert body["gate_decision"]["source_name"] == "decomposition_validation_service"
    assert body["gate_decision"]["source_metadata"] is None
    assert "execution" not in body


@pytest.mark.asyncio
async def test_validate_decomposition_without_blocks_asks_user_without_execution(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_briefing_ready_task(api_client, tmp_path, monkeypatch)

    response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "briefing_ready"
    assert body["gate_decision"]["gate"] == "decomposition"
    assert body["gate_decision"]["decision"] == "ask_user"
    assert "blocos internos" in body["gate_decision"]["questions"]
    assert "execution" not in body


@pytest.mark.asyncio
async def test_validate_decomposition_with_incomplete_block_asks_user(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_briefing_ready_task(api_client, tmp_path, monkeypatch)
    block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Incomplete planning block",
            "description": "Missing acceptance criteria.",
            "area": "orders",
            "order_index": 1,
            "acceptance_criteria": "",
            "status": "planned",
        },
    )
    assert block_response.status_code == 201

    response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "briefing_ready"
    assert body["gate_decision"]["gate"] == "decomposition"
    assert body["gate_decision"]["decision"] == "ask_user"
    assert "Incomplete planning block" in body["gate_decision"]["questions"]


@pytest.mark.asyncio
async def test_validate_decomposition_is_rejected_before_briefing_ready(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "Task must have a validated briefing before Gate 3 decomposition.",
    }


@pytest.mark.asyncio
async def test_create_execution_plan_is_rejected_before_briefing_ready(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "Task must have a validated briefing before Gate 4 execution strategy planning.",
    }


@pytest.mark.asyncio
async def test_create_execution_plan_is_rejected_without_decomposition_continue(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_briefing_ready_task(api_client, tmp_path, monkeypatch)

    response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "Task must have decomposition + continue before execution strategy planning.",
    }


@pytest.mark.asyncio
async def test_create_update_and_get_execution_plan_after_decomposition(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)

    create_response = await api_client.post(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(status="draft"),
    )

    assert create_response.status_code == 201
    created = create_response.json()
    assert created["task_id"] == task["id"]
    assert created["status"] == "draft"
    assert created["revision"] == 1
    assert "executor_id" not in created
    assert "agent_id" not in created

    update_response = await api_client.put(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(strategy_summary="Updated coordination strategy.", status="ready"),
    )

    assert update_response.status_code == 200
    assert update_response.json()["strategy_summary"] == "Updated coordination strategy."
    assert update_response.json()["status"] == "ready"
    assert update_response.json()["revision"] == 2

    get_response = await api_client.get(f"/tasks/{task['id']}/execution-plan")
    assert get_response.status_code == 200
    assert get_response.json() == update_response.json()


@pytest.mark.asyncio
async def test_update_execution_plan_without_relevant_change_keeps_revision(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    payload = _execution_plan_payload()

    create_response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=payload)
    assert create_response.status_code == 201
    assert create_response.json()["revision"] == 1

    update_response = await api_client.put(f"/tasks/{task['id']}/execution-plan", json=payload)

    assert update_response.status_code == 200
    assert update_response.json()["revision"] == 1


@pytest.mark.asyncio
async def test_create_execution_plan_supersedes_existing_execution_strategy_gate(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)

    missing_plan_strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert missing_plan_strategy_response.status_code == 200
    missing_plan_strategy_gate = missing_plan_strategy_response.json()["gate_decision"]
    assert missing_plan_strategy_gate["gate"] == "execution_strategy"
    assert missing_plan_strategy_gate["decision"] == "ask_user"
    assert missing_plan_strategy_gate["status"] == "active"

    commit_count = 0
    original_commit = memory_db_session.commit

    async def counting_commit() -> None:
        nonlocal commit_count
        commit_count += 1
        await original_commit()

    monkeypatch.setattr(memory_db_session, "commit", counting_commit)
    plan_response = await api_client.post(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(),
    )
    assert plan_response.status_code == 201
    assert commit_count == 1

    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert history_response.status_code == 200
    history = history_response.json()
    current_strategy_gate = next(
        decision for decision in history if decision["id"] == missing_plan_strategy_gate["id"]
    )
    assert current_strategy_gate["status"] == "superseded"
    assert current_strategy_gate["superseded_at"]
    assert (
        current_strategy_gate["superseded_reason"]
        == "Execution plan was changed after this execution strategy decision."
    )
    assert any(decision["gate"] == "briefing" and decision["status"] == "active" for decision in history)
    assert any(decision["gate"] == "decomposition" and decision["status"] == "active" for decision in history)

    events_response = await api_client.get(f"/tasks/{task['id']}/events")
    assert events_response.status_code == 200
    events = events_response.json()
    assert any(
        event["event_type"] == "execution_plan_created"
        and event["entity_id"] == plan_response.json()["id"]
        for event in events
    )
    assert any(
        event["event_type"] == "gate_decision_superseded"
        and event["metadata"]["decision_id"] == missing_plan_strategy_gate["id"]
        for event in events
    )

    strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert strategy_response.status_code == 200
    strategy_gate = strategy_response.json()["gate_decision"]
    assert strategy_gate["gate"] == "execution_strategy"
    assert strategy_gate["decision"] == "continue"
    assert strategy_gate["status"] == "active"


@pytest.mark.asyncio
async def test_create_execution_plan_rolls_back_when_supersede_fails(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    commit_count = 0
    original_commit = memory_db_session.commit

    async def counting_commit() -> None:
        nonlocal commit_count
        commit_count += 1
        await original_commit()

    async def fail_supersede(_session, _task_id, _superseded_at) -> dict[str, int]:
        raise RuntimeError("supersede failed")

    monkeypatch.setattr(memory_db_session, "commit", counting_commit)
    monkeypatch.setattr(
        task_routes.task_service,
        "_supersede_active_execution_plan_dependent_gate_decisions",
        fail_supersede,
    )

    with pytest.raises(RuntimeError, match="supersede failed"):
        await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())

    get_response = await api_client.get(f"/tasks/{task['id']}/execution-plan")

    assert commit_count == 0
    assert get_response.status_code == 404


@pytest.mark.asyncio
async def test_validate_execution_strategy_complete_plan_creates_continue_without_runtime(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    plan_response = await api_client.post(f"/tasks/{task['id']}/execution-plan", json=_execution_plan_payload())
    assert plan_response.status_code == 201

    response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"task", "gate_decision"}
    assert body["task"]["status"] == "briefing_ready"
    assert body["gate_decision"]["gate"] == "execution_strategy"
    assert body["gate_decision"]["decision"] == "continue"
    assert body["gate_decision"]["evidence"]
    assert body["gate_decision"]["source_type"] == "internal_validator"
    assert body["gate_decision"]["source_name"] == "execution_strategy_validation_service"
    assert body["gate_decision"]["source_metadata"] is None
    assert "executor_id" not in str(body).lower()
    assert "agent_id" not in str(body).lower()
    assert "execution_id" not in str(body).lower()
    assert "safe_run" not in str(body).lower()


@pytest.mark.asyncio
async def test_update_execution_plan_supersedes_risk_and_execution_strategy_gates(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])
    await _create_briefing(api_client, task["id"])

    qualification_response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={
            "gate": "qualification",
            "decision": "ask_user",
            "reason": "Falta contexto complementar.",
            "questions": "Qual usuario sera afetado?",
        },
    )
    assert qualification_response.status_code == 201

    briefing_response = await api_client.post(f"/tasks/{task['id']}/briefing/validate")
    assert briefing_response.status_code == 200
    briefing_gate = briefing_response.json()["gate_decision"]
    assert briefing_gate["status"] == "active"

    block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Map order tracking fields",
            "description": "Define fields needed to show package tracking on an order.",
            "area": "orders",
            "order_index": 1,
            "acceptance_criteria": "Fields are listed before future coordination planning.",
            "status": "planned",
        },
    )
    assert block_response.status_code == 201

    decomposition_response = await api_client.post(f"/tasks/{task['id']}/decomposition/validate")
    assert decomposition_response.status_code == 200
    decomposition_gate = decomposition_response.json()["gate_decision"]
    assert decomposition_gate["status"] == "active"

    plan_response = await api_client.post(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(),
    )
    assert plan_response.status_code == 201
    execution_plan = plan_response.json()

    risk_response = await api_client.post(f"/tasks/{task['id']}/risk/validate")
    assert risk_response.status_code == 200
    risk_gate = risk_response.json()["gate_decision"]

    strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert strategy_response.status_code == 200
    strategy_gate = strategy_response.json()["gate_decision"]
    assert strategy_gate["gate"] == "execution_strategy"
    assert strategy_gate["decision"] == "continue"
    assert strategy_gate["status"] == "active"

    update_response = await api_client.put(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(strategy_summary="Updated execution strategy planning artifact."),
    )
    assert update_response.status_code == 200
    assert update_response.json()["id"] == execution_plan["id"]
    assert update_response.json()["strategy_summary"] == "Updated execution strategy planning artifact."

    plan_after_update_response = await api_client.get(f"/tasks/{task['id']}/execution-plan")
    assert plan_after_update_response.status_code == 200
    assert plan_after_update_response.json() == update_response.json()

    history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert history_response.status_code == 200
    history = history_response.json()
    qualification_gate = next(decision for decision in history if decision["id"] == qualification_response.json()["id"])
    current_briefing_gate = next(decision for decision in history if decision["id"] == briefing_gate["id"])
    current_decomposition_gate = next(decision for decision in history if decision["id"] == decomposition_gate["id"])
    current_risk_gate = next(decision for decision in history if decision["id"] == risk_gate["id"])
    current_strategy_gate = next(decision for decision in history if decision["id"] == strategy_gate["id"])
    assert qualification_gate["status"] == "active"
    assert current_briefing_gate["status"] == "active"
    assert current_decomposition_gate["status"] == "active"
    assert current_risk_gate["status"] == "superseded"
    assert current_risk_gate["superseded_reason"] == "Execution plan was changed after this risk decision."
    assert current_strategy_gate["status"] == "superseded"
    assert current_strategy_gate["superseded_at"]
    assert (
        current_strategy_gate["superseded_reason"]
        == "Execution plan was changed after this execution strategy decision."
    )

    second_strategy_response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")
    assert second_strategy_response.status_code == 200
    second_strategy_gate = second_strategy_response.json()["gate_decision"]
    assert second_strategy_gate["gate"] == "execution_strategy"
    assert second_strategy_gate["decision"] == "continue"
    assert second_strategy_gate["status"] == "active"

    final_history_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert final_history_response.status_code == 200
    strategy_history = [
        decision for decision in final_history_response.json() if decision["gate"] == "execution_strategy"
    ]
    assert [decision["id"] for decision in strategy_history] == [
        strategy_gate["id"],
        second_strategy_gate["id"],
    ]
    assert [decision["status"] for decision in strategy_history] == ["superseded", "active"]


@pytest.mark.asyncio
async def test_validate_execution_strategy_without_plan_asks_user(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)

    response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "briefing_ready"
    assert body["gate_decision"]["gate"] == "execution_strategy"
    assert body["gate_decision"]["decision"] == "ask_user"
    assert "estrategia" in body["gate_decision"]["questions"].lower()


@pytest.mark.asyncio
async def test_validate_execution_strategy_incomplete_plan_asks_user(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    plan_response = await api_client.post(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(required_agent_roles="", status="ready"),
    )
    assert plan_response.status_code == 201

    response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "briefing_ready"
    assert body["gate_decision"]["gate"] == "execution_strategy"
    assert body["gate_decision"]["decision"] == "ask_user"
    assert "required_agent_roles" in body["gate_decision"]["questions"]


@pytest.mark.asyncio
async def test_validate_execution_strategy_human_approval_creates_needs_human(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    plan_response = await api_client.post(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(human_approval_required=True),
    )
    assert plan_response.status_code == 201

    response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "needs_human"
    assert body["gate_decision"]["gate"] == "execution_strategy"
    assert body["gate_decision"]["decision"] == "needs_human"


@pytest.mark.asyncio
async def test_validate_execution_strategy_blocked_plan_creates_blocked_decision(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_decomposition_ready_task(api_client, tmp_path, monkeypatch)
    plan_response = await api_client.post(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(status="blocked"),
    )
    assert plan_response.status_code == 201

    response = await api_client.post(f"/tasks/{task['id']}/execution-strategy/validate")

    assert response.status_code == 200
    body = response.json()
    assert body["task"]["status"] == "blocked"
    assert body["gate_decision"]["gate"] == "execution_strategy"
    assert body["gate_decision"]["decision"] == "blocked"


@pytest.mark.asyncio
async def test_create_and_list_gate_decisions_for_existing_task(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    first_response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={
            "gate": "qualification",
            "decision": "ask_user",
            "reason": "Falta definir visibilidade.",
            "questions": "Quem visualiza o rastreamento?",
            "evidence": "Pedido inicial nao fecha usuario afetado.",
        },
    )
    second_response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={
            "gate": "briefing",
            "decision": "blocked",
            "reason": "Escopo essencial ausente.",
        },
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 201
    assert first_response.json()["decision"] == "ask_user"
    assert second_response.json()["decision"] == "blocked"
    assert first_response.json()["status"] == "active"
    assert first_response.json()["superseded_at"] is None
    assert first_response.json()["superseded_reason"] is None
    assert first_response.json()["context_snapshot"] is None
    assert first_response.json()["context_snapshot_hash"] is None
    assert first_response.json()["source_type"] == "manual"
    assert first_response.json()["source_name"] == "manual_gate_decision_endpoint"
    assert first_response.json()["source_metadata"] is None
    assert second_response.json()["status"] == "active"
    assert second_response.json()["context_snapshot"] is None
    assert second_response.json()["context_snapshot_hash"] is None
    assert second_response.json()["source_type"] == "manual"
    assert second_response.json()["source_name"] == "manual_gate_decision_endpoint"
    assert second_response.json()["source_metadata"] is None

    list_response = await api_client.get(f"/tasks/{task['id']}/gate-decisions")
    assert list_response.status_code == 200
    assert [gate_decision["decision"] for gate_decision in list_response.json()] == ["ask_user", "blocked"]
    assert [gate_decision["status"] for gate_decision in list_response.json()] == ["active", "active"]
    assert [gate_decision["source_type"] for gate_decision in list_response.json()] == ["manual", "manual"]
    assert [gate_decision["source_name"] for gate_decision in list_response.json()] == [
        "manual_gate_decision_endpoint",
        "manual_gate_decision_endpoint",
    ]
    assert [gate_decision["source_metadata"] for gate_decision in list_response.json()] == [None, None]
    assert [gate_decision["context_snapshot"] for gate_decision in list_response.json()] == [None, None]
    assert [gate_decision["context_snapshot_hash"] for gate_decision in list_response.json()] == [
        None,
        None,
    ]

    task_response = await api_client.get(f"/tasks/{task['id']}")
    assert task_response.status_code == 200
    assert task_response.json()["status"] == "blocked"


@pytest.mark.asyncio
async def test_manual_qualification_continue_gate_decision_is_rejected_without_changing_task_status(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={
            "gate": "qualification",
            "decision": "continue",
            "reason": "Pedido claro o suficiente para montar briefing.",
        },
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "Manual qualification continue gate decisions are not allowed; use task qualification.",
    }

    task_response = await api_client.get(f"/tasks/{task['id']}")
    assert task_response.status_code == 200
    assert task_response.json()["status"] == "received"


@pytest.mark.asyncio
async def test_manual_briefing_continue_gate_decision_is_rejected_without_changing_task_status(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={
            "gate": "briefing",
            "decision": "continue",
            "evidence": "Briefing consolidado e criterios de aceite registrados.",
        },
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "Manual briefing continue gate decisions are not allowed; use briefing validation.",
    }

    task_response = await api_client.get(f"/tasks/{task['id']}")
    assert task_response.status_code == 200
    assert task_response.json()["status"] == "received"


@pytest.mark.asyncio
async def test_manual_briefing_ask_user_gate_decision_is_allowed(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={
            "gate": "briefing",
            "decision": "ask_user",
            "reason": "Briefing incompleto.",
            "questions": "Quais criterios de aceite confirmam a conclusao?",
        },
    )

    assert response.status_code == 201
    assert response.json()["gate"] == "briefing"
    assert response.json()["decision"] == "ask_user"
    assert response.json()["status"] == "active"

    task_response = await api_client.get(f"/tasks/{task['id']}")
    assert task_response.status_code == 200
    assert task_response.json()["status"] == "qualifying"


@pytest.mark.asyncio
async def test_manual_briefing_blocked_gate_decision_is_allowed(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={
            "gate": "briefing",
            "decision": "blocked",
            "reason": "Escopo essencial ausente.",
        },
    )

    assert response.status_code == 201
    assert response.json()["gate"] == "briefing"
    assert response.json()["decision"] == "blocked"
    assert response.json()["status"] == "active"

    task_response = await api_client.get(f"/tasks/{task['id']}")
    assert task_response.status_code == 200
    assert task_response.json()["status"] == "blocked"


@pytest.mark.asyncio
async def test_gate_decision_rejects_invalid_gate_and_decision(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    invalid_gate_response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={"gate": "execution", "decision": "continue"},
    )
    invalid_decision_response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={"gate": "qualification", "decision": "execute"},
    )

    assert invalid_gate_response.status_code == 422
    assert invalid_gate_response.json()["code"] == "validation_error"
    assert invalid_decision_response.status_code == 422
    assert invalid_decision_response.json()["code"] == "validation_error"


@pytest.mark.asyncio
async def test_manual_decomposition_gate_decision_is_rejected(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={
            "gate": "decomposition",
            "decision": "continue",
            "reason": "Manual decomposition bypass should not be accepted.",
        },
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "Manual decomposition gate decisions are not allowed; use decomposition validation.",
    }


@pytest.mark.asyncio
async def test_manual_execution_strategy_gate_decision_is_rejected(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={
            "gate": "execution_strategy",
            "decision": "continue",
            "reason": "Manual execution strategy bypass should not be accepted.",
        },
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "Manual execution strategy gate decisions are not allowed; use execution strategy validation.",
    }


@pytest.mark.asyncio
async def test_blocked_gate_decision_requires_reason(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={"gate": "risk", "decision": "blocked"},
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "blocked gate decision requires reason.",
    }


@pytest.mark.asyncio
async def test_ask_user_gate_decision_requires_questions(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={"gate": "qualification", "decision": "ask_user", "reason": "Falta escopo."},
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "ask_user gate decision requires questions.",
    }


@pytest.mark.asyncio
async def test_needs_human_gate_decision_requires_reason_or_questions(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={"gate": "risk", "decision": "needs_human"},
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "needs_human gate decision requires reason or questions.",
    }


@pytest.mark.asyncio
async def test_manual_risk_continue_gate_decision_without_reason_is_rejected_as_protected_gate(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = await _create_project(api_client, tmp_path, monkeypatch)
    task = await _create_task(api_client, project["id"])

    response = await api_client.post(
        f"/tasks/{task['id']}/gate-decisions",
        json={"gate": "risk", "decision": "continue"},
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "Manual risk continue gate decisions are not allowed; use risk validation.",
    }


@pytest.mark.asyncio
async def test_create_execution_request_persists_approval_request_and_operation_without_runtime(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    before_task_response = await api_client.get(f"/tasks/{task['id']}")

    response = await api_client.post(
        f"/tasks/{task['id']}/execution-requests",
        json={"requested_action_class": "read_only"},
    )
    after_task_response = await api_client.get(f"/tasks/{task['id']}")

    assert response.status_code == 201
    body = response.json()
    assert body["request"]["task_id"] == task["id"]
    assert body["request"]["status"] == "approved_for_planning"
    assert body["request"]["validity_status"] == "current"
    assert body["approval_record"]["approval_scope"] == "planning_only"
    assert body["approval_record"]["decision"] == "approved_for_planning"
    assert body["approval_record"]["context_snapshot_hash"] == _expected_context_snapshot_hash(
        body["approval_record"]["context_snapshot"]
    )
    assert body["planned_operation"]["execution_request_id"] == body["request"]["id"]
    assert body["planned_operation"]["status"] == "approved_for_planning"
    assert body["planned_operation"]["dry_run_snapshot"] is not None
    assert body["stale_flags"]["effective_stale"] is False
    assert body["calls_runtime"] is False
    assert body["creates_attempt"] is False
    assert body["creates_result"] is False
    assert body["uses_shell"] is False
    assert body["uses_git"] is False
    assert body["uses_agents"] is False
    assert body["uses_queue"] is False
    assert after_task_response.json()["status"] == before_task_response.json()["status"]

    list_response = await api_client.get(f"/tasks/{task['id']}/execution-requests")
    get_response = await api_client.get(f"/execution-requests/{body['request']['id']}")

    assert list_response.status_code == 200
    assert [item["request"]["id"] for item in list_response.json()] == [body["request"]["id"]]
    assert get_response.status_code == 200
    assert get_response.json()["request"]["id"] == body["request"]["id"]


@pytest.mark.asyncio
async def test_execution_request_with_blocked_policy_persists_blocked_intent_without_runtime(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)

    response = await api_client.post(
        f"/tasks/{task['id']}/execution-requests",
        json={"requested_action_class": "deploy"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["approval_record"]["decision"] == "blocked"
    assert body["approval_record"]["permission_decision"] == "blocked"
    assert body["request"]["status"] == "blocked"
    assert body["planned_operation"]["status"] == "blocked"
    assert body["calls_runtime"] is False
    assert body["creates_attempt"] is False
    assert body["creates_result"] is False


@pytest.mark.asyncio
async def test_execution_intent_becomes_stale_after_briefing_change(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    create_response = await api_client.post(f"/tasks/{task['id']}/execution-requests", json={})
    briefing_response = await api_client.get(f"/tasks/{task['id']}/briefing")
    update_response = await api_client.put(
        f"/tasks/{task['id']}/briefing",
        json=_briefing_update_payload(
            briefing_response.json(),
            objective="Objetivo revisado apos approval de planejamento.",
        ),
    )
    get_response = await api_client.get(f"/execution-requests/{create_response.json()['request']['id']}")

    assert update_response.status_code == 200
    assert get_response.status_code == 200
    body = get_response.json()
    assert body["approval_record"]["validity_status"] == "stale"
    assert body["request"]["validity_status"] == "stale"
    assert body["planned_operation"]["validity_status"] == "stale"
    assert body["stale_flags"]["effective_stale"] is True


@pytest.mark.asyncio
async def test_execution_intent_becomes_stale_after_execution_plan_change(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    create_response = await api_client.post(f"/tasks/{task['id']}/execution-requests", json={})
    update_response = await api_client.put(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(strategy_summary="Updated strategy after execution intent."),
    )
    get_response = await api_client.get(f"/execution-requests/{create_response.json()['request']['id']}")

    assert update_response.status_code == 200
    assert get_response.status_code == 200
    assert get_response.json()["request"]["validity_status"] == "stale"
    assert get_response.json()["planned_operation"]["validity_status"] == "stale"
    assert get_response.json()["stale_flags"]["effective_stale"] is True


@pytest.mark.asyncio
async def test_execution_intent_becomes_stale_after_task_block_change(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    create_response = await api_client.post(f"/tasks/{task['id']}/execution-requests", json={})
    block_response = await api_client.post(
        f"/tasks/{task['id']}/blocks",
        json={
            "title": "Map delivery notification fields",
            "description": "Define fields needed for future notification planning.",
            "area": "orders",
            "order_index": 2,
            "acceptance_criteria": "Fields are listed before any future implementation.",
            "status": "planned",
        },
    )
    get_response = await api_client.get(f"/execution-requests/{create_response.json()['request']['id']}")

    assert block_response.status_code == 201
    assert get_response.status_code == 200
    assert get_response.json()["approval_record"]["validity_status"] == "stale"
    assert get_response.json()["request"]["validity_status"] == "stale"
    assert get_response.json()["planned_operation"]["validity_status"] == "stale"


@pytest.mark.asyncio
async def test_execution_intent_becomes_stale_after_new_relevant_gate_current(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    create_response = await api_client.post(f"/tasks/{task['id']}/execution-requests", json={})
    risk_response = await api_client.post(f"/tasks/{task['id']}/risk/validate")
    get_response = await api_client.get(f"/execution-requests/{create_response.json()['request']['id']}")

    assert risk_response.status_code == 200
    assert get_response.status_code == 200
    assert get_response.json()["stale_flags"]["effective_stale"] is True
    assert get_response.json()["request"]["validity_status"] == "stale"


@pytest.mark.asyncio
async def test_execution_request_get_exposes_effective_stale_when_only_hash_diverges(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    create_response = await api_client.post(f"/tasks/{task['id']}/execution-requests", json={})
    request_id = create_response.json()["request"]["id"]
    update_response = await api_client.put(
        f"/tasks/{task['id']}/execution-plan",
        json=_execution_plan_payload(strategy_summary="Updated strategy while simulating missed eager invalidation."),
    )
    assert update_response.status_code == 200

    for model in (ExecutionApprovalRecord, ExecutionRequest, ExecutionOperation):
        result = await memory_db_session.execute(select(model).where(model.task_id == UUID(task["id"])))
        for record in result.scalars().all():
            record.validity_status = "current"

    get_response = await api_client.get(f"/execution-requests/{request_id}")

    assert get_response.status_code == 200
    body = get_response.json()
    assert body["request"]["validity_status"] == "current"
    assert body["planned_operation"]["validity_status"] == "current"
    assert body["stale_flags"]["request_stale"] is True
    assert body["stale_flags"]["operation_stale"] is True
    assert body["stale_flags"]["effective_stale"] is True


@pytest.mark.asyncio
async def test_execution_request_get_rejects_inconsistent_audit_trail(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)
    create_response = await api_client.post(f"/tasks/{task['id']}/execution-requests", json={})
    request_id = UUID(create_response.json()["request"]["id"])
    result = await memory_db_session.execute(
        select(ExecutionOperation).where(ExecutionOperation.execution_request_id == request_id)
    )
    operation = result.scalars().all()[0]
    operation.approved_context_hash = "b" * 64

    get_response = await api_client.get(f"/execution-requests/{request_id}")

    assert get_response.status_code == 409
    assert get_response.json()["code"] == "conflict"
    assert get_response.json()["detail"] == "execution intent records are internally inconsistent."


@pytest.mark.asyncio
async def test_execution_request_creation_rolls_back_partial_intent_when_operation_creation_fails(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    memory_db_session,
) -> None:
    task = await _create_execution_ready_task(api_client, tmp_path, monkeypatch)

    def fail_operation_creation(**_kwargs):
        raise RuntimeError("operation creation failed")

    monkeypatch.setattr(
        execution_request_routes.execution_intent_service,
        "_build_operation",
        fail_operation_creation,
    )

    with pytest.raises(RuntimeError, match="operation creation failed"):
        await api_client.post(f"/tasks/{task['id']}/execution-requests", json={})

    for model in (ExecutionApprovalRecord, ExecutionRequest, ExecutionOperation):
        result = await memory_db_session.execute(select(model).where(model.task_id == UUID(task["id"])))
        assert result.scalars().all() == []


@pytest.mark.asyncio
async def test_execution_intent_routes_and_tables_do_not_create_runtime_surface(
    api_client: AsyncClient,
) -> None:
    route_paths = {route.path for route in app.routes}

    assert "/tasks/{task_id}/execution-requests" in route_paths
    assert "/execution-requests/{request_id}" in route_paths
    for forbidden_path in ("/execute", "/run", "/dispatch"):
        assert all(forbidden_path not in path for path in route_paths)

    assert "execution_approval_records" in Base.metadata.tables
    assert "execution_requests" in Base.metadata.tables
    assert "execution_operations" in Base.metadata.tables
    assert "execution_attempts" in Base.metadata.tables
    assert "execution_results" in Base.metadata.tables
    assert "execution_logs" in Base.metadata.tables
    assert "execution_artifacts" in Base.metadata.tables
    for forbidden_table in (
        "jobs",
        "queues",
        "workers",
        "schedulers",
    ):
        assert forbidden_table not in Base.metadata.tables
