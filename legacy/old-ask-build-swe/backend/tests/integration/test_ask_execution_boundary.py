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
async def test_ask_preserves_existing_build_execution_rows_without_creating_new_ones(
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
    preserved_execution = Execution(
        chat_id=UUID(chat["id"]),
        project_id=UUID(project["id"]),
        swe_execution_id="remote-existing",
        mode="safe_run",
        goal="Existing build",
        status="created",
        model="cx/gpt-5.4",
        config_json={"runtime": "safe_run"},
        remote_payload_json={"id": "remote-existing"},
        remote_status_json=None,
        started_at=None,
        finished_at=None,
        final_summary=None,
        error_message=None,
    )
    memory_db_session.add(preserved_execution)
    await memory_db_session.commit()

    response = await api_client.post(
        f"/chats/{chat['id']}/ask",
        json={
            "project_id": project["id"],
            "prompt": "Can I ask a question while a build is still tracked?",
        },
    )

    assert response.status_code == 201
    assert response.json()["provider"] is None
    assert response.json()["used_context_files"] == []

    persisted_messages = (
        await memory_db_session.execute(select(Message).where(Message.chat_id == UUID(chat["id"])))
    ).scalars().all()
    assert [message.role for message in persisted_messages] == ["user", "assistant"]
    assert [message.content for message in persisted_messages] == [
        "Can I ask a question while a build is still tracked?",
        "Ask provider is not configured.",
    ]

    execution_rows = (
        await memory_db_session.execute(select(Execution).where(Execution.chat_id == UUID(chat["id"])))
    ).scalars().all()
    assert len(execution_rows) == 1
    assert execution_rows[0].id == preserved_execution.id
    assert execution_rows[0].goal == "Existing build"
    assert execution_rows[0].status == "created"


@pytest.mark.asyncio
async def test_ask_chat_project_conflict_returns_409_without_persisting_messages(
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
    other_repo = tmp_path / "other-project"
    (other_repo / ".git").mkdir(parents=True)
    other_project_response = await api_client.post(
        "/projects",
        json={"name": "Other", "host_path": str(other_repo), "container_path": "/workspace/other"},
    )
    assert other_project_response.status_code == 201
    other_project = other_project_response.json()

    response = await api_client.post(
        f"/chats/{chat['id']}/ask",
        json={
            "project_id": other_project["id"],
            "prompt": "This should fail because the chat belongs elsewhere.",
        },
    )

    assert response.status_code == 409
    assert response.json() == {"code": "conflict", "detail": "chat does not belong to project."}

    persisted_messages = (
        await memory_db_session.execute(select(Message).where(Message.chat_id == UUID(chat["id"])))
    ).scalars().all()
    assert persisted_messages == []

    execution_rows = (
        await memory_db_session.execute(select(Execution).where(Execution.chat_id == UUID(chat["id"])))
    ).scalars().all()
    assert execution_rows == []
