from __future__ import annotations

import subprocess
import re
from pathlib import Path
from uuid import uuid4

import pytest

from app.core.errors import ExternalServiceError, NotFoundError, ValidationError
from app.models.project import Project
from app.schemas.git import GitCommitRequest, GitCreatePrRequest, GitPullRebaseRequest, GitPushRequest
from app.services.git_service import GitService


def _completed_process(command: list[str], *, stdout: str = "", stderr: str = "", returncode: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(command, returncode, stdout=stdout, stderr=stderr)


@pytest.mark.asyncio
async def test_git_service_get_status_parses_branch_upstream_and_files(memory_db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo_path = tmp_path / "repo"
    (repo_path / ".git").mkdir(parents=True)
    project = Project(name="ForgeDesk", host_path=str(repo_path), container_path="/workspace/repo")
    memory_db_session.add(project)
    await memory_db_session.commit()

    outputs = {
        ("git", "status", "--short", "--branch"): _completed_process(
            ["git", "status", "--short", "--branch"],
            stdout="## feature/demo...origin/feature/demo [ahead 2, behind 1]\n M frontend/src/app/page.tsx\nA  backend/app/api/routes/git.py\n",
        ),
        ("git", "status", "--short"): _completed_process(
            ["git", "status", "--short"],
            stdout=" M frontend/src/app/page.tsx\nA  backend/app/api/routes/git.py\n",
        ),
    }
    calls: list[tuple[list[str], Path]] = []

    def fake_run(command, cwd, text, capture_output, check):
        calls.append((command, cwd))
        assert text is True
        assert capture_output is True
        assert check is False
        return outputs[tuple(command)]

    monkeypatch.setattr(subprocess, "run", fake_run)
    service = GitService()

    response = await service.get_status(memory_db_session, project.id)

    assert [call[0] for call in calls] == [
        ["git", "status", "--short", "--branch"],
        ["git", "status", "--short"],
    ]
    assert all(call[1] == repo_path for call in calls)
    assert response.branch == "feature/demo"
    assert response.upstream == "origin/feature/demo"
    assert response.ahead == 2
    assert response.behind == 1
    assert response.is_dirty is True
    assert response.short_text == "## feature/demo...origin/feature/demo [ahead 2, behind 1]\n M frontend/src/app/page.tsx\nA  backend/app/api/routes/git.py"
    assert [item.model_dump() for item in response.files] == [
        {"path": "frontend/src/app/page.tsx", "index_status": " ", "worktree_status": "M"},
        {"path": "backend/app/api/routes/git.py", "index_status": "A", "worktree_status": " "},
    ]


@pytest.mark.asyncio
async def test_git_service_get_diff_maps_stat_and_patch(memory_db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo_path = tmp_path / "repo"
    (repo_path / ".git").mkdir(parents=True)
    project = Project(name="ForgeDesk", host_path=str(repo_path), container_path="/workspace/repo")
    memory_db_session.add(project)
    await memory_db_session.commit()

    outputs = {
        ("git", "diff", "--stat"): _completed_process(["git", "diff", "--stat"], stdout=" file.py | 2 +-\n 1 file changed, 1 insertion(+), 1 deletion(-)\n"),
        ("git", "diff"): _completed_process(["git", "diff"], stdout="diff --git a/file.py b/file.py\n@@ -1 +1 @@\n-old\n+new\n"),
    }

    def fake_run(command, cwd, text, capture_output, check):
        return outputs[tuple(command)]

    monkeypatch.setattr(subprocess, "run", fake_run)
    service = GitService()

    response = await service.get_diff(memory_db_session, project.id)

    assert response.stat == " file.py | 2 +-\n 1 file changed, 1 insertion(+), 1 deletion(-)"
    assert response.diff == "diff --git a/file.py b/file.py\n@@ -1 +1 @@\n-old\n+new"


@pytest.mark.asyncio
async def test_git_service_commit_requires_confirmation_before_execution(memory_db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo_path = tmp_path / "repo"
    (repo_path / ".git").mkdir(parents=True)
    project = Project(name="ForgeDesk", host_path=str(repo_path), container_path="/workspace/repo")
    memory_db_session.add(project)
    await memory_db_session.commit()

    def fail_run(*args, **kwargs):
        raise AssertionError("subprocess should not execute")

    monkeypatch.setattr(subprocess, "run", fail_run)
    service = GitService()

    with pytest.raises(ValidationError, match=r"confirm=true is required for commit\."):
        await service.commit(memory_db_session, project.id, GitCommitRequest(message="Ship it", confirm=False))


@pytest.mark.asyncio
async def test_git_service_write_commands_construct_allowlisted_argv_and_parse_results(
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
        ("git", "commit", "-m", "Implement health route"): _completed_process(
            ["git", "commit", "-m", "Implement health route"],
            stdout="[feature/vertical-slice 01abc23] Implement health route\n 3 files changed\n",
        ),
        ("git", "pull", "--rebase"): _completed_process(["git", "pull", "--rebase"], stdout="Already up to date.\n"),
        ("git", "push"): _completed_process(["git", "push"], stdout="Everything up-to-date\n"),
        ("gh", "pr", "create", "--title", "Ship", "--body", "Body", "--base", "main"): _completed_process(
            ["gh", "pr", "create", "--title", "Ship", "--body", "Body", "--base", "main"],
            stdout="https://github.com/example/repo/pull/123\n",
        ),
    }
    calls: list[list[str]] = []

    def fake_run(command, cwd, text, capture_output, check):
        calls.append(command)
        return outputs[tuple(command)]

    monkeypatch.setattr(subprocess, "run", fake_run)
    service = GitService()

    commit_response = await service.commit(memory_db_session, project.id, GitCommitRequest(message="Implement health route", confirm=True))
    pull_response = await service.pull_rebase(memory_db_session, project.id, GitPullRebaseRequest(confirm=True))
    push_response = await service.push(memory_db_session, project.id, GitPushRequest(confirm=True))
    pr_response = await service.create_pr(
        memory_db_session,
        project.id,
        GitCreatePrRequest(title="Ship", body="Body", base="main", confirm=True),
    )

    assert calls == [
        ["git", "commit", "-m", "Implement health route"],
        ["git", "pull", "--rebase"],
        ["git", "push"],
        ["gh", "pr", "create", "--title", "Ship", "--body", "Body", "--base", "main"],
    ]
    assert commit_response.commit_hash == "01abc23"
    assert commit_response.pr_url is None
    assert pull_response.operation == "pull_rebase"
    assert push_response.operation == "push"
    assert pr_response.pr_url == "https://github.com/example/repo/pull/123"
    assert pr_response.commit_hash is None


@pytest.mark.asyncio
async def test_git_service_create_pr_without_base_uses_shorter_allowlisted_command(memory_db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo_path = tmp_path / "repo"
    (repo_path / ".git").mkdir(parents=True)
    project = Project(name="ForgeDesk", host_path=str(repo_path), container_path="/workspace/repo")
    memory_db_session.add(project)
    await memory_db_session.commit()

    captured: list[str] | None = None

    def fake_run(command, cwd, text, capture_output, check):
        nonlocal captured
        captured = command
        return _completed_process(command, stdout="created without url\n")

    monkeypatch.setattr(subprocess, "run", fake_run)
    service = GitService()

    response = await service.create_pr(
        memory_db_session,
        project.id,
        GitCreatePrRequest(title="Ship", body="Body", base=None, confirm=True),
    )

    assert captured == ["gh", "pr", "create", "--title", "Ship", "--body", "Body"]
    assert response.pr_url is None


@pytest.mark.asyncio
async def test_git_service_revalidates_repository_presence_before_command(memory_db_session, tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    (repo_path / ".git").mkdir(parents=True)
    project = Project(name="ForgeDesk", host_path=str(repo_path), container_path="/workspace/repo")
    memory_db_session.add(project)
    await memory_db_session.commit()
    (repo_path / ".git").rmdir()

    service = GitService()

    with pytest.raises(ValidationError, match=re.escape(f"host_path is not a Git repository: {repo_path}")):
        await service.get_status(memory_db_session, project.id)


@pytest.mark.asyncio
async def test_git_service_missing_project_raises_not_found(memory_db_session) -> None:
    service = GitService()

    with pytest.raises(NotFoundError, match="project not found:"):
        await service.get_diff(memory_db_session, uuid4())


@pytest.mark.asyncio
async def test_git_service_missing_executable_maps_to_external_service_error(memory_db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo_path = tmp_path / "repo"
    (repo_path / ".git").mkdir(parents=True)
    project = Project(name="ForgeDesk", host_path=str(repo_path), container_path="/workspace/repo")
    memory_db_session.add(project)
    await memory_db_session.commit()

    def fake_run(command, cwd, text, capture_output, check):
        raise FileNotFoundError(command[0])

    monkeypatch.setattr(subprocess, "run", fake_run)
    service = GitService()

    with pytest.raises(ExternalServiceError, match="command not available: git"):
        await service.push(memory_db_session, project.id, GitPushRequest(confirm=True))


@pytest.mark.asyncio
async def test_git_service_non_zero_command_passthrough_returns_response(memory_db_session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo_path = tmp_path / "repo"
    (repo_path / ".git").mkdir(parents=True)
    project = Project(name="ForgeDesk", host_path=str(repo_path), container_path="/workspace/repo")
    memory_db_session.add(project)
    await memory_db_session.commit()

    def fake_run(command, cwd, text, capture_output, check):
        return _completed_process(command, stdout="", stderr="nothing to commit", returncode=1)

    monkeypatch.setattr(subprocess, "run", fake_run)
    service = GitService()

    response = await service.commit(memory_db_session, project.id, GitCommitRequest(message="No changes", confirm=True))

    assert response.returncode == 1
    assert response.stderr == "nothing to commit"
    assert response.commit_hash is None
