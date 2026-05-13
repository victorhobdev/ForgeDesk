from __future__ import annotations

from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_session
from app.core.config import get_settings
from app.main import app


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


@pytest.mark.asyncio
async def test_projects_create_list_and_get(api_client: AsyncClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo_path = tmp_path / "project-repo"
    (repo_path / ".git").mkdir(parents=True)

    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))

    create_response = await api_client.post(
        "/projects",
        json={
            "name": "ForgeDesk",
            "host_path": str(repo_path),
            "container_path": "/workspace/forgedesk",
            "repo_url": "https://example.com/forgedesk.git",
        },
    )

    assert create_response.status_code == 201
    created_project = create_response.json()
    assert created_project["host_path"] == str(repo_path)
    assert created_project["container_path"] == "/workspace/forgedesk"

    list_response = await api_client.get("/projects")

    assert list_response.status_code == 200
    assert [project["id"] for project in list_response.json()] == [created_project["id"]]

    get_response = await api_client.get(f"/projects/{created_project['id']}")

    assert get_response.status_code == 200
    assert get_response.json() == created_project


@pytest.mark.asyncio
async def test_projects_create_rejects_canonical_validation_errors(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))
    missing_repo = tmp_path / "missing"

    missing_response = await api_client.post(
        "/projects",
        json={"name": "Missing", "host_path": str(missing_repo), "container_path": "/workspace/missing"},
    )
    assert missing_response.status_code == 422
    assert missing_response.json() == {
        "code": "validation_error",
        "detail": f"host_path does not exist: {missing_repo}",
    }

    non_git_repo = tmp_path / "non-git"
    non_git_repo.mkdir()
    non_git_response = await api_client.post(
        "/projects",
        json={"name": "NonGit", "host_path": str(non_git_repo), "container_path": "/workspace/non-git"},
    )
    assert non_git_response.status_code == 422
    assert non_git_response.json() == {
        "code": "validation_error",
        "detail": f"host_path is not a Git repository: {non_git_repo}",
    }

    git_repo = tmp_path / "git-repo"
    (git_repo / ".git").mkdir(parents=True)
    blank_container_response = await api_client.post(
        "/projects",
        json={"name": "Blank", "host_path": str(git_repo), "container_path": "   "},
    )
    assert blank_container_response.status_code == 422
    assert blank_container_response.json() == {
        "code": "validation_error",
        "detail": "container_path must not be blank.",
    }


@pytest.mark.asyncio
async def test_projects_create_rejects_duplicate_host_path(
    api_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo_path = tmp_path / "project-repo"
    (repo_path / ".git").mkdir(parents=True)
    monkeypatch.setenv("ALLOWED_PROJECTS_ROOT", str(tmp_path))

    payload = {
        "name": "ForgeDesk",
        "host_path": str(repo_path),
        "container_path": "/workspace/forgedesk",
    }

    first_response = await api_client.post("/projects", json=payload)
    second_response = await api_client.post("/projects", json=payload)

    assert first_response.status_code == 201
    assert second_response.status_code == 409
    assert second_response.json() == {
        "code": "conflict",
        "detail": f"host_path is already registered: {repo_path}",
    }
