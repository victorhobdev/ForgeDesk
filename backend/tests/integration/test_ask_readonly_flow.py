from __future__ import annotations

from pathlib import Path
from uuid import UUID

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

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


async def _create_project_and_chat(api_client: AsyncClient, repo_root: Path) -> tuple[dict[str, str], dict[str, str]]:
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
    return project, chat_response.json()


@pytest.mark.asyncio
async def test_ask_without_provider_returns_201_and_persists_exact_messages(
    api_client: AsyncClient,
    memory_db_session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    monkeypatch.delenv("OMNIROUTE_BASE_URL", raising=False)
    monkeypatch.delenv("OMNIROUTE_API_KEY", raising=False)
    get_settings.cache_clear()
    project, chat = await _create_project_and_chat(api_client, tmp_path)

    response = await api_client.post(
        f"/chats/{chat['id']}/ask",
        json={
            "project_id": project["id"],
            "prompt": "What should I do next?",
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["provider"] is None
    assert payload["used_context_files"] == []
    assert payload["user_message"]["content"] == "What should I do next?"
    assert payload["assistant_message"]["content"] == "Ask provider is not configured."

    messages = (await memory_db_session.execute(select(Message).where(Message.chat_id == UUID(chat["id"]))))
    persisted_messages = messages.scalars().all()
    assert [message.role for message in persisted_messages] == ["user", "assistant"]
    assert [message.content for message in persisted_messages] == ["What should I do next?", "Ask provider is not configured."]
    assert persisted_messages[0].metadata_json == {"mode": "ask", "used_context_files": []}
    assert persisted_messages[1].metadata_json == {
        "mode": "ask",
        "provider": None,
        "used_context_files": [],
        "ask_status": "provider_not_configured",
    }


@pytest.mark.asyncio
async def test_ask_without_provider_creates_no_execution_rows(
    api_client: AsyncClient,
    memory_db_session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    monkeypatch.delenv("OMNIROUTE_BASE_URL", raising=False)
    monkeypatch.delenv("OMNIROUTE_API_KEY", raising=False)
    get_settings.cache_clear()
    project, chat = await _create_project_and_chat(api_client, tmp_path)

    response = await api_client.post(
        f"/chats/{chat['id']}/ask",
        json={
            "project_id": project["id"],
            "prompt": "Answer this without running anything.",
            "file_paths": [],
        },
    )

    assert response.status_code == 201
    executions = (await memory_db_session.execute(select(Execution).where(Execution.chat_id == UUID(chat["id"]))))
    assert executions.scalars().all() == []
