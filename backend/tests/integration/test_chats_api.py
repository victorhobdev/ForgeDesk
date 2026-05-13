from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_session
from app.core.config import get_settings
from app.main import app
from app.models.chat import Chat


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


async def _create_project(api_client: AsyncClient, repo_root: Path) -> dict[str, str]:
    repo_path = repo_root / "project-repo"
    (repo_path / ".git").mkdir(parents=True)
    response = await api_client.post(
        "/projects",
        json={"name": "ForgeDesk", "host_path": str(repo_path), "container_path": "/workspace/forgedesk"},
    )
    assert response.status_code == 201
    return response.json()


@pytest.mark.asyncio
async def test_chats_missing_project_returns_canonical_404(api_client: AsyncClient) -> None:
    missing_project_id = uuid4()

    list_response = await api_client.get(f"/projects/{missing_project_id}/chats")
    create_response = await api_client.post(f"/projects/{missing_project_id}/chats", json={"title": "Chat One"})

    expected = {"code": "not_found", "detail": f"project not found: {missing_project_id}"}
    assert list_response.status_code == 404
    assert list_response.json() == expected
    assert create_response.status_code == 404
    assert create_response.json() == expected


@pytest.mark.asyncio
async def test_chats_create_and_list_orders_by_created_at_then_id(
    api_client: AsyncClient,
    memory_db_session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    project = await _create_project(api_client, tmp_path)
    project_id = project["id"]

    first_response = await api_client.post(f"/projects/{project_id}/chats", json={"title": "Beta"})
    second_response = await api_client.post(f"/projects/{project_id}/chats", json={"title": "Alpha"})

    assert first_response.status_code == 201
    assert second_response.status_code == 201

    first_chat = first_response.json()
    second_chat = second_response.json()

    shared_timestamp = datetime(2024, 1, 1, tzinfo=timezone.utc)
    first_model = await memory_db_session.get(Chat, UUID(first_chat["id"]))
    second_model = await memory_db_session.get(Chat, UUID(second_chat["id"]))
    assert first_model is not None
    assert second_model is not None
    first_model.created_at = shared_timestamp
    second_model.created_at = shared_timestamp

    ordered_ids = sorted((first_chat["id"], second_chat["id"]))

    list_response = await api_client.get(f"/projects/{project_id}/chats")

    assert list_response.status_code == 200
    listed_ids = [chat["id"] for chat in list_response.json()]
    assert listed_ids == ordered_ids
