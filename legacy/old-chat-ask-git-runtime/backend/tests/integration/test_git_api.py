from __future__ import annotations

import subprocess
from pathlib import Path
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_session
from app.api.router import api_router
from app.core.config import get_settings
from app.main import app
from app.models.project import Project


def _completed_process(command: list[str], *, stdout: str = "", stderr: str = "", returncode: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(command, returncode, stdout=stdout, stderr=stderr)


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
async def test_git_routes_are_registered() -> None:
    paths = {route.path for route in api_router.routes}
    assert {
        "/projects/{project_id}/git/status",
        "/projects/{project_id}/git/diff",
        "/projects/{project_id}/git/commit",
        "/projects/{project_id}/git/pull-rebase",
        "/projects/{project_id}/git/push",
        "/projects/{project_id}/git/pr",
    }.issubset(paths)


@pytest.mark.asyncio
async def test_git_status_and_diff_routes_return_mapped_payloads(
    api_client: AsyncClient,
    memory_db_session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo_path = tmp_path / "repo"
    (repo_path / ".git").mkdir(parents=True)
    project = Project(name="ForgeDesk", host_path=str(repo_path), container_path="/workspace/repo")
    memory_db_session.add(project)
    await memory_db_session.commit()

    outputs = {
        ("git", "status", "--short", "--branch"): _completed_process(
            ["git", "status", "--short", "--branch"],
            stdout="## main...origin/main [ahead 1]\n M app.py\n",
        ),
        ("git", "status", "--short"): _completed_process(["git", "status", "--short"], stdout=" M app.py\n"),
        ("git", "diff", "--stat"): _completed_process(["git", "diff", "--stat"], stdout=" app.py | 2 +-\n"),
        ("git", "diff"): _completed_process(["git", "diff"], stdout="diff --git a/app.py b/app.py\n"),
    }

    def fake_run(command, cwd, text, capture_output, check):
        return outputs[tuple(command)]

    monkeypatch.setattr(subprocess, "run", fake_run)

    status_response = await api_client.get(f"/projects/{project.id}/git/status")
    diff_response = await api_client.get(f"/projects/{project.id}/git/diff")

    assert status_response.status_code == 200
    assert status_response.json() == {
        "branch": "main",
        "upstream": "origin/main",
        "ahead": 1,
        "behind": 0,
        "is_dirty": True,
        "short_text": "## main...origin/main [ahead 1]\n M app.py",
        "files": [{"path": "app.py", "index_status": " ", "worktree_status": "M"}],
    }
    assert diff_response.status_code == 200
    assert diff_response.json() == {
        "stat": " app.py | 2 +-",
        "diff": "diff --git a/app.py b/app.py",
    }


@pytest.mark.asyncio
async def test_git_write_routes_require_confirmation_for_every_operation(
    api_client: AsyncClient,
    memory_db_session,
    tmp_path: Path,
) -> None:
    repo_path = tmp_path / "repo"
    (repo_path / ".git").mkdir(parents=True)
    project = Project(name="ForgeDesk", host_path=str(repo_path), container_path="/workspace/repo")
    memory_db_session.add(project)
    await memory_db_session.commit()

    responses = [
        await api_client.post(f"/projects/{project.id}/git/commit", json={"message": "Ship", "confirm": False}),
        await api_client.post(f"/projects/{project.id}/git/pull-rebase", json={"confirm": False}),
        await api_client.post(f"/projects/{project.id}/git/push", json={"confirm": False}),
        await api_client.post(
            f"/projects/{project.id}/git/pr",
            json={"title": "Ship", "body": "Body", "confirm": False},
        ),
    ]

    assert [response.status_code for response in responses] == [422, 422, 422, 422]
    assert [response.json() for response in responses] == [
        {"code": "validation_error", "detail": "confirm=true is required for commit."},
        {"code": "validation_error", "detail": "confirm=true is required for pull_rebase."},
        {"code": "validation_error", "detail": "confirm=true is required for push."},
        {"code": "validation_error", "detail": "confirm=true is required for pr_create."},
    ]


@pytest.mark.asyncio
async def test_git_routes_return_404_for_missing_project(api_client: AsyncClient) -> None:
    response = await api_client.get(f"/projects/{uuid4()}/git/status")

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


@pytest.mark.asyncio
async def test_git_non_zero_write_result_is_passed_through(
    api_client: AsyncClient,
    memory_db_session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo_path = tmp_path / "repo"
    (repo_path / ".git").mkdir(parents=True)
    project = Project(name="ForgeDesk", host_path=str(repo_path), container_path="/workspace/repo")
    memory_db_session.add(project)
    await memory_db_session.commit()

    def fake_run(command, cwd, text, capture_output, check):
        return _completed_process(command, stdout="", stderr="nothing to commit", returncode=1)

    monkeypatch.setattr(subprocess, "run", fake_run)

    response = await api_client.post(
        f"/projects/{project.id}/git/commit",
        json={"message": "Ship", "confirm": True},
    )

    assert response.status_code == 200
    assert response.json()["returncode"] == 1
    assert response.json()["stderr"] == "nothing to commit"
    assert response.json()["operation"] == "commit"


@pytest.mark.asyncio
async def test_git_pr_route_extracts_pr_url(
    api_client: AsyncClient,
    memory_db_session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo_path = tmp_path / "repo"
    (repo_path / ".git").mkdir(parents=True)
    project = Project(name="ForgeDesk", host_path=str(repo_path), container_path="/workspace/repo")
    memory_db_session.add(project)
    await memory_db_session.commit()

    def fake_run(command, cwd, text, capture_output, check):
        return _completed_process(command, stdout="https://github.com/example/repo/pull/456\n")

    monkeypatch.setattr(subprocess, "run", fake_run)

    response = await api_client.post(
        f"/projects/{project.id}/git/pr",
        json={"title": "Ship", "body": "Body", "confirm": True},
    )

    assert response.status_code == 200
    assert response.json()["pr_url"] == "https://github.com/example/repo/pull/456"
