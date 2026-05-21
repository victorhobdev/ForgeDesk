from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_session
from app.core.config import get_settings
from app.main import app
from app.models.execution import Execution
from app.services.swe_af_client import SweAfClient


class FakeSweAfClient:
    def __init__(self) -> None:
        self.create_calls: list[dict[str, str]] = []
        self.refresh_payloads: dict[str, dict[str, object]] = {}

    async def create_safe_run(self, *, goal: str, repo_path: str, model: str) -> dict[str, object]:
        self.create_calls.append({"goal": goal, "repo_path": repo_path, "model": model})
        execution_number = len(self.create_calls)
        return {"execution_id": f"remote-{execution_number}", "status": "submitted"}

    async def get_execution(self, execution_id: str) -> dict[str, object]:
        return self.refresh_payloads[execution_id]


@pytest_asyncio.fixture
async def api_client(memory_db_session, monkeypatch: pytest.MonkeyPatch):
    fake_client = FakeSweAfClient()

    async def override_get_session():
        yield memory_db_session

    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test_db")
    get_settings.cache_clear()
    monkeypatch.setattr(SweAfClient, "create_safe_run", fake_client.create_safe_run)
    monkeypatch.setattr(SweAfClient, "get_execution", fake_client.get_execution)
    app.dependency_overrides[get_session] = override_get_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client, memory_db_session, fake_client

    app.dependency_overrides.clear()
    get_settings.cache_clear()


async def _create_project_and_chat(api_client: AsyncClient, repo_root: Path) -> tuple[dict[str, str], dict[str, str]]:
    repo_path = repo_root / "project-repo"
    (repo_path / ".git").mkdir(parents=True)
    project_response = await api_client.post(
        "/projects",
        json={
            "name": "ForgeDesk",
            "host_path": str(repo_path),
            "container_path": "/workspace/forgedesk",
            "default_model": "custom/project-model",
        },
    )
    assert project_response.status_code == 201
    project = project_response.json()

    chat_response = await api_client.post(f"/projects/{project['id']}/chats", json={"title": "Execution Chat"})
    assert chat_response.status_code == 201
    return project, chat_response.json()


@pytest.mark.asyncio
async def test_post_executions_uses_container_repo_path_forced_config_and_persists_remote_id(
    api_client,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, memory_db_session, fake_client = api_client
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    project, chat = await _create_project_and_chat(client, tmp_path)

    response = await client.post(
        "/executions",
        json={
            "chat_id": chat["id"],
            "project_id": project["id"],
            "mode": "safe_run",
            "goal": "Implement lifecycle",
            "model": None,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert fake_client.create_calls == [
        {"goal": "Implement lifecycle", "repo_path": "/workspace/forgedesk", "model": "custom/project-model"}
    ]
    assert body["swe_execution_id"] == "remote-1"
    assert body["status"] == "submitted"
    assert body["config_json"] == {
        "runtime": "open_code",
        "models": {"default": "custom/project-model"},
        "enable_github_pr": False,
        "check_ci": False,
        "enable_learning": False,
        "max_concurrent_issues": 1,
    }

    persisted = next(iter(memory_db_session._executions.values()))
    assert persisted.swe_execution_id == "remote-1"


@pytest.mark.asyncio
async def test_post_executions_returns_409_for_duplicate_active_execution(
    api_client,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _, _ = api_client
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    project, chat = await _create_project_and_chat(client, tmp_path)
    payload = {
        "chat_id": chat["id"],
        "project_id": project["id"],
        "mode": "safe_run",
        "goal": "Implement lifecycle",
    }

    first = await client.post("/executions", json=payload)
    second = await client.post("/executions", json=payload)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json() == {"code": "conflict", "detail": "An active execution already exists for this chat."}


@pytest.mark.asyncio
async def test_post_executions_rejects_invalid_public_mode_at_schema_boundary(
    api_client,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _, _ = api_client
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    project, chat = await _create_project_and_chat(client, tmp_path)

    response = await client.post(
        "/executions",
        json={
            "chat_id": chat["id"],
            "project_id": project["id"],
            "mode": "fast_run",
            "goal": "Reject unsupported mode",
        },
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_post_executions_returns_409_for_chat_project_mismatch(
    api_client,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _, _ = api_client
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    first_project, chat = await _create_project_and_chat(client, tmp_path)

    other_repo = tmp_path / "other-project-repo"
    (other_repo / ".git").mkdir(parents=True)
    second_project_response = await client.post(
        "/projects",
        json={
            "name": "Other Project",
            "host_path": str(other_repo),
            "container_path": "/workspace/other-project",
        },
    )
    assert second_project_response.status_code == 201
    second_project = second_project_response.json()

    response = await client.post(
        "/executions",
        json={
            "chat_id": chat["id"],
            "project_id": second_project["id"],
            "mode": "safe_run",
            "goal": "Mismatch",
        },
    )

    assert response.status_code == 409
    assert response.json() == {
        "code": "conflict",
        "detail": "chat does not belong to the specified project.",
    }


@pytest.mark.asyncio
async def test_post_message_without_execution_returns_null_execution_and_persists_message(
    api_client,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _, fake_client = api_client
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    _, chat = await _create_project_and_chat(client, tmp_path)

    response = await client.post(
        f"/chats/{chat['id']}/messages",
        json={
            "role": "user",
            "content": "Persist message only.",
            "create_execution": False,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["message"]["content"] == "Persist message only."
    assert body["execution"] is None
    assert fake_client.create_calls == []


@pytest.mark.asyncio
async def test_post_message_rejects_create_execution_without_execution_payload(
    api_client,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _, _ = api_client
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    _, chat = await _create_project_and_chat(client, tmp_path)

    response = await client.post(
        f"/chats/{chat['id']}/messages",
        json={
            "role": "user",
            "content": "Need execution",
            "create_execution": True,
        },
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_post_message_rejects_execution_payload_when_create_execution_false(
    api_client,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _, _ = api_client
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    _, chat = await _create_project_and_chat(client, tmp_path)

    response = await client.post(
        f"/chats/{chat['id']}/messages",
        json={
            "role": "user",
            "content": "Do not execute",
            "create_execution": False,
            "execution": {"mode": "safe_run"},
        },
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_post_message_rejects_non_user_role_even_with_execution_request(
    api_client,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _, _ = api_client
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    _, chat = await _create_project_and_chat(client, tmp_path)

    response = await client.post(
        f"/chats/{chat['id']}/messages",
        json={
            "role": "assistant",
            "content": "I should be rejected",
            "create_execution": True,
            "execution": {"mode": "safe_run"},
        },
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "role must be 'user' for public message creation.",
    }


@pytest.mark.asyncio
async def test_refresh_execution_updates_status_remote_summary_error_and_finished_at(
    api_client,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, memory_db_session, fake_client = api_client
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    project, chat = await _create_project_and_chat(client, tmp_path)

    create_response = await client.post(
        "/executions",
        json={
            "chat_id": chat["id"],
            "project_id": project["id"],
            "mode": "safe_run",
            "goal": "Implement lifecycle",
        },
    )
    assert create_response.status_code == 201
    execution_id = create_response.json()["id"]

    fake_client.refresh_payloads["remote-1"] = {
        "status": "completed",
        "summary": "All tasks finished.",
        "error": "non-fatal warning",
    }

    response = await client.post(f"/executions/{execution_id}/refresh")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["remote_status_json"] == {
        "status": "completed",
        "summary": "All tasks finished.",
        "error": "non-fatal warning",
    }
    assert body["final_summary"] == "All tasks finished."
    assert body["error_message"] == "non-fatal warning"
    assert body["finished_at"] is not None

    persisted = await memory_db_session.get(Execution, UUID(execution_id))
    assert persisted is not None
    assert persisted.finished_at is not None


@pytest.mark.asyncio
async def test_refresh_execution_without_remote_id_returns_409(
    api_client,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, memory_db_session, _ = api_client
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    project, chat = await _create_project_and_chat(client, tmp_path)

    execution = Execution(
        chat_id=UUID(chat["id"]),
        project_id=UUID(project["id"]),
        swe_execution_id=None,
        mode="safe_run",
        goal="Local only",
        status="failed",
        model="omniroute/cx/gpt-5.4",
        config_json={"runtime": "open_code"},
    )
    memory_db_session.add(execution)
    await memory_db_session.commit()

    response = await client.post(f"/executions/{execution.id}/refresh")

    assert response.status_code == 409
    assert response.json() == {
        "code": "conflict",
        "detail": "Execution cannot be refreshed because swe_execution_id is missing.",
    }


@pytest.mark.asyncio
async def test_execution_get_and_list_support_reload_persistence_ordering(
    api_client,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, memory_db_session, fake_client = api_client
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    project, chat = await _create_project_and_chat(client, tmp_path)

    first = await client.post(
        "/executions",
        json={"chat_id": chat["id"], "project_id": project["id"], "mode": "safe_run", "goal": "First"},
    )
    assert first.status_code == 201
    first_model = await memory_db_session.get(Execution, UUID(first.json()["id"]))
    assert first_model is not None
    first_model.status = "completed"
    first_model.created_at = datetime.now(timezone.utc) - timedelta(minutes=5)

    second = await client.post(
        "/executions",
        json={"chat_id": chat["id"], "project_id": project["id"], "mode": "safe_run", "goal": "Second"},
    )
    assert second.status_code == 201

    get_response = await client.get(f"/executions/{second.json()['id']}")
    list_response = await client.get(f"/chats/{chat['id']}/executions")

    assert get_response.status_code == 200
    assert get_response.json()["id"] == second.json()["id"]
    assert list_response.status_code == 200
    assert [item["id"] for item in list_response.json()] == [second.json()["id"], first.json()["id"]]
    assert fake_client.create_calls[0]["repo_path"] == "/workspace/forgedesk"


@pytest.mark.asyncio
async def test_post_message_can_create_safe_run_execution_in_same_response(
    api_client,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _, fake_client = api_client
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    _, chat = await _create_project_and_chat(client, tmp_path)

    response = await client.post(
        f"/chats/{chat['id']}/messages",
        json={
            "role": "user",
            "content": "Add multiply(a, b) and a basic test.",
            "create_execution": True,
            "execution": {"mode": "safe_run", "model": "omniroute/cx/gpt-5.4"},
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["message"]["content"] == "Add multiply(a, b) and a basic test."
    assert body["execution"] is not None
    assert body["execution"]["mode"] == "safe_run"
    assert body["execution"]["swe_execution_id"] == "remote-1"
    assert fake_client.create_calls == [
        {
            "goal": "Add multiply(a, b) and a basic test.",
            "repo_path": "/workspace/forgedesk",
            "model": "omniroute/cx/gpt-5.4",
        }
    ]
