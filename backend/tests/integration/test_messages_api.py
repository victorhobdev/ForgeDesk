from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from sqlalchemy import select
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_session
from app.core.config import get_settings
from app.main import app
from app.models.execution import Execution
from app.models.message import Message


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


async def _create_chat(api_client: AsyncClient, repo_root: Path) -> dict[str, str]:
    repo_path = repo_root / "project-repo"
    (repo_path / ".git").mkdir(parents=True)
    project_response = await api_client.post(
        "/projects",
        json={"name": "ForgeDesk", "host_path": str(repo_path), "container_path": "/workspace/forgedesk"},
    )
    assert project_response.status_code == 201
    project = project_response.json()

    chat_response = await api_client.post(f"/projects/{project['id']}/chats", json={"title": "Main Chat"})
    assert chat_response.status_code == 201
    return chat_response.json()


async def _create_project_and_chat(api_client: AsyncClient, repo_root: Path) -> tuple[dict[str, str], dict[str, str]]:
    repo_path = repo_root / "project-repo"
    (repo_path / ".git").mkdir(parents=True)
    (repo_path / "README.md").write_text("# ForgeDesk\n", encoding="utf-8")
    project_response = await api_client.post(
        "/projects",
        json={"name": "ForgeDesk", "host_path": str(repo_path), "container_path": "/workspace/forgedesk"},
    )
    assert project_response.status_code == 201
    project = project_response.json()

    chat_response = await api_client.post(f"/projects/{project['id']}/chats", json={"title": "Main Chat"})
    assert chat_response.status_code == 201
    return project, chat_response.json()


@pytest.mark.asyncio
async def test_messages_missing_chat_returns_canonical_404(api_client: AsyncClient) -> None:
    missing_chat_id = uuid4()

    list_response = await api_client.get(f"/chats/{missing_chat_id}/messages")
    create_response = await api_client.post(
        f"/chats/{missing_chat_id}/messages",
        json={"role": "user", "content": "Hello", "create_execution": False},
    )

    expected = {"code": "not_found", "detail": f"chat not found: {missing_chat_id}"}
    assert list_response.status_code == 404
    assert list_response.json() == expected
    assert create_response.status_code == 404
    assert create_response.json() == expected


@pytest.mark.asyncio
async def test_messages_create_rejects_non_user_role(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    chat = await _create_chat(api_client, tmp_path)

    response = await api_client.post(
        f"/chats/{chat['id']}/messages",
        json={"role": "assistant", "content": "Hi", "create_execution": False},
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "validation_error",
        "detail": "role must be 'user' for public message creation.",
    }


@pytest.mark.asyncio
async def test_messages_create_persists_public_user_message(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    chat = await _create_chat(api_client, tmp_path)

    response = await api_client.post(
        f"/chats/{chat['id']}/messages",
        json={"role": "user", "content": "Hello from QA", "create_execution": False},
    )

    assert response.status_code == 201
    assert response.json()["execution"] is None
    assert response.json()["message"]["chat_id"] == chat["id"]
    assert response.json()["message"]["role"] == "user"
    assert response.json()["message"]["content"] == "Hello from QA"

    list_response = await api_client.get(f"/chats/{chat['id']}/messages")

    assert list_response.status_code == 200
    assert [message["content"] for message in list_response.json()] == ["Hello from QA"]
    assert [message["role"] for message in list_response.json()] == ["user"]


@pytest.mark.asyncio
async def test_messages_create_and_list_orders_by_created_at_then_id(
    api_client: AsyncClient,
    memory_db_session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    chat = await _create_chat(api_client, tmp_path)
    chat_id = chat["id"]

    first_response = await api_client.post(
        f"/chats/{chat_id}/messages",
        json={"role": "user", "content": "Second", "create_execution": False},
    )
    second_response = await api_client.post(
        f"/chats/{chat_id}/messages",
        json={"role": "user", "content": "First", "create_execution": False},
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 201

    first_message = first_response.json()["message"]
    second_message = second_response.json()["message"]

    shared_timestamp = datetime(2024, 1, 1, tzinfo=timezone.utc)
    first_model = await memory_db_session.get(Message, UUID(first_message["id"]))
    second_model = await memory_db_session.get(Message, UUID(second_message["id"]))
    assert first_model is not None
    assert second_model is not None
    first_model.created_at = shared_timestamp
    second_model.created_at = shared_timestamp

    ordered_ids = sorted((first_message["id"], second_message["id"]))

    list_response = await api_client.get(f"/chats/{chat_id}/messages")

    assert list_response.status_code == 200
    listed_ids = [message["id"] for message in list_response.json()]
    assert listed_ids == ordered_ids


@pytest.mark.asyncio
async def test_ask_persists_user_and_assistant_messages(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    project, chat = await _create_project_and_chat(api_client, tmp_path)

    async def fake_provider(*args, **kwargs) -> str:
        return "Add a small installation note."

    monkeypatch.setenv("OMNIROUTE_BASE_URL", "http://provider.test/v1")
    monkeypatch.setenv("OMNIROUTE_API_KEY", "test-key")
    get_settings.cache_clear()
    monkeypatch.setattr("app.services.ask_service.AskService._call_ask_provider", fake_provider)

    response = await api_client.post(
        f"/chats/{chat['id']}/ask",
        json={
            "project_id": project["id"],
            "prompt": "Read README.md and suggest one small improvement.",
            "file_paths": ["README.md"],
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["provider"] == "omniroute"
    assert payload["used_context_files"] == ["README.md"]
    assert payload["user_message"]["role"] == "user"
    assert payload["assistant_message"]["role"] == "assistant"
    assert payload["assistant_message"]["content"] == "Add a small installation note."

    list_response = await api_client.get(f"/chats/{chat['id']}/messages")

    assert list_response.status_code == 200
    assert [message["role"] for message in list_response.json()] == ["user", "assistant"]


@pytest.mark.asyncio
async def test_ask_returns_provider_and_used_context_files_for_prompt_only_requests(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    project, chat = await _create_project_and_chat(api_client, tmp_path)

    async def fake_provider(*args, **kwargs) -> str:
        return "Prompt-only answer."

    monkeypatch.setenv("OMNIROUTE_BASE_URL", "http://provider.test/v1")
    monkeypatch.setenv("OMNIROUTE_API_KEY", "test-key")
    get_settings.cache_clear()
    monkeypatch.setattr("app.services.ask_service.AskService._call_ask_provider", fake_provider)

    response = await api_client.post(
        f"/chats/{chat['id']}/ask",
        json={
            "project_id": project["id"],
            "prompt": "Answer without files.",
        },
    )

    assert response.status_code == 201
    assert response.json()["provider"] == "omniroute"
    assert response.json()["used_context_files"] == []


@pytest.mark.asyncio
async def test_post_message_build_path_still_creates_safe_run_execution(
    api_client: AsyncClient,
    memory_db_session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    project, chat = await _create_project_and_chat(api_client, tmp_path)
    create_execution_calls: list[dict[str, object]] = []

    class FakeExecutionService:
        async def create_execution(self, session, *, chat_id, project_id, mode, goal, model):
            create_execution_calls.append(
                {
                    "chat_id": chat_id,
                    "project_id": project_id,
                    "mode": mode.value,
                    "goal": goal,
                    "model": model,
                }
            )
            execution = Execution(
                chat_id=chat_id,
                project_id=project_id,
                swe_execution_id="remote-1",
                mode=mode.value,
                goal=goal,
                status="created",
                model=model or "cx/gpt-5.4",
                config_json={"runtime": "safe_run"},
                remote_payload_json={"id": "remote-1"},
                remote_status_json=None,
                started_at=None,
                finished_at=None,
                final_summary=None,
                error_message=None,
            )
            session.add(execution)
            await session.commit()
            await session.refresh(execution)
            return execution

    monkeypatch.setattr("app.api.routes.messages.get_execution_service", lambda: FakeExecutionService())

    response = await api_client.post(
        f"/chats/{chat['id']}/messages",
        json={
            "role": "user",
            "content": "Build this.",
            "create_execution": True,
            "execution": {"mode": "safe_run", "model": "omniroute/cx/gpt-5.4"},
        },
    )

    assert response.status_code == 201
    assert response.json()["execution"]["mode"] == "safe_run"
    assert response.json()["execution"]["swe_execution_id"] == "remote-1"
    assert create_execution_calls == [
        {
            "chat_id": UUID(chat["id"]),
            "project_id": UUID(project["id"]),
            "mode": "safe_run",
            "goal": "Build this.",
            "model": "omniroute/cx/gpt-5.4",
        }
    ]
    executions = (await memory_db_session.execute(select(Execution).where(Execution.chat_id == UUID(chat["id"]))))
    assert len(executions.scalars().all()) == 1
