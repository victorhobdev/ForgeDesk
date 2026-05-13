from __future__ import annotations

import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ExternalServiceError, NotFoundError, ValidationError
from app.models.project import Project
from app.schemas.git import (
    GitCommandResponse,
    GitCommitRequest,
    GitCreatePrRequest,
    GitDiffResponse,
    GitPullRebaseRequest,
    GitPushRequest,
    GitStatusFile,
    GitStatusResponse,
)
from app.services.path_service import PathService


class GitService:
    def __init__(self, path_service: PathService | None = None) -> None:
        self.path_service = path_service or PathService()

    # Allowlisted commands: git status --short --branch, git status --short,
    # git diff --stat, git diff, git commit -m <message>, git pull --rebase,
    # git push, gh pr create.

    async def get_status(self, session: AsyncSession, project_id: UUID) -> GitStatusResponse:
        repo_path = await self._get_project_repo_path(session, project_id)
        short_branch_command = ["git", "status", "--short", "--branch"]
        short_command = ["git", "status", "--short"]
        short_branch_completed = self._run_command(repo_path, short_branch_command)
        short_completed = self._run_command(repo_path, short_command)

        branch, upstream, ahead, behind = self._parse_status_branch(short_branch_completed.stdout)
        files = self._parse_status_files(short_completed.stdout)

        return GitStatusResponse(
            branch=branch,
            upstream=upstream,
            ahead=ahead,
            behind=behind,
            is_dirty=bool(files),
            short_text=short_branch_completed.stdout.rstrip("\n"),
            files=files,
        )

    async def get_diff(self, session: AsyncSession, project_id: UUID) -> GitDiffResponse:
        repo_path = await self._get_project_repo_path(session, project_id)
        stat_command = ["git", "diff", "--stat"]
        diff_command = ["git", "diff"]
        stat_completed = self._run_command(repo_path, stat_command)
        diff_completed = self._run_command(repo_path, diff_command)

        return GitDiffResponse(
            stat=stat_completed.stdout.rstrip("\n"),
            diff=diff_completed.stdout.rstrip("\n"),
        )

    async def commit(self, session: AsyncSession, project_id: UUID, payload: GitCommitRequest) -> GitCommandResponse:
        self._require_confirmation(payload.confirm, "commit")
        repo_path = await self._get_project_repo_path(session, project_id)
        command = ["git", "commit", "-m", payload.message]
        completed = self._run_command(repo_path, command)
        return self._build_command_response(operation="commit", command=command, completed=completed)

    async def pull_rebase(
        self,
        session: AsyncSession,
        project_id: UUID,
        payload: GitPullRebaseRequest,
    ) -> GitCommandResponse:
        self._require_confirmation(payload.confirm, "pull_rebase")
        repo_path = await self._get_project_repo_path(session, project_id)
        command = ["git", "pull", "--rebase"]
        completed = self._run_command(repo_path, command)
        return self._build_command_response(operation="pull_rebase", command=command, completed=completed)

    async def push(self, session: AsyncSession, project_id: UUID, payload: GitPushRequest) -> GitCommandResponse:
        self._require_confirmation(payload.confirm, "push")
        repo_path = await self._get_project_repo_path(session, project_id)
        command = ["git", "push"]
        completed = self._run_command(repo_path, command)
        return self._build_command_response(operation="push", command=command, completed=completed)

    async def create_pr(
        self,
        session: AsyncSession,
        project_id: UUID,
        payload: GitCreatePrRequest,
    ) -> GitCommandResponse:
        self._require_confirmation(payload.confirm, "pr_create")
        repo_path = await self._get_project_repo_path(session, project_id)
        command = ["gh", "pr", "create", "--title", payload.title, "--body", payload.body]
        if payload.base is not None:
            command.extend(["--base", payload.base])
        completed = self._run_command(repo_path, command)
        return self._build_command_response(operation="pr_create", command=command, completed=completed)

    async def _get_project_repo_path(self, session: AsyncSession, project_id: UUID) -> Path:
        project = await session.get(Project, project_id)
        if project is None:
            raise NotFoundError(f"project not found: {project_id}")

        repo_path = self.path_service.ensure_host_path_exists(project.host_path)
        self.path_service.ensure_git_repository(repo_path)
        return repo_path

    def _require_confirmation(self, confirm: bool, operation: str) -> None:
        if not confirm:
            raise ValidationError(f"confirm=true is required for {operation}.")

    def _run_command(self, repo_path: Path, command: list[str]) -> subprocess.CompletedProcess[str]:
        self.path_service.ensure_host_path_exists(str(repo_path))
        self.path_service.ensure_git_repository(repo_path)

        try:
            return subprocess.run(
                command,
                cwd=repo_path,
                text=True,
                capture_output=True,
                check=False,
            )
        except FileNotFoundError as exc:
            executable = command[0] if command else "command"
            raise ExternalServiceError(f"command not available: {executable}") from exc

    def _parse_status_branch(self, short_branch_output: str) -> tuple[str | None, str | None, int, int]:
        for line in short_branch_output.splitlines():
            if not line.startswith("## "):
                continue

            summary = line[3:]
            metadata = None
            if " [" in summary and summary.endswith("]"):
                summary, metadata = summary[:-1].split(" [", 1)

            branch = summary
            upstream = None
            if "..." in summary:
                branch, upstream = summary.split("...", 1)

            if branch == "HEAD (no branch)":
                branch = None

            ahead = 0
            behind = 0
            if metadata:
                ahead_match = re.search(r"ahead (\d+)", metadata)
                behind_match = re.search(r"behind (\d+)", metadata)
                if ahead_match:
                    ahead = int(ahead_match.group(1))
                if behind_match:
                    behind = int(behind_match.group(1))

            return branch or None, upstream or None, ahead, behind

        return None, None, 0, 0

    def _parse_status_files(self, short_porcelain_output: str) -> list[GitStatusFile]:
        files: list[GitStatusFile] = []
        for line in short_porcelain_output.splitlines():
            if not line:
                continue
            files.append(
                GitStatusFile(
                    index_status=line[0],
                    worktree_status=line[1],
                    path=line[3:],
                )
            )
        return files

    def _build_command_response(
        self,
        *,
        operation: Literal["commit", "pull_rebase", "push", "pr_create"],
        command: list[str],
        completed: subprocess.CompletedProcess[str],
    ) -> GitCommandResponse:
        stdout = completed.stdout or ""
        commit_hash = self._extract_commit_hash(stdout) if operation == "commit" else None
        pr_url = self._extract_pr_url(stdout) if operation == "pr_create" else None
        return GitCommandResponse(
            operation=operation,
            command=command,
            stdout=stdout,
            stderr=completed.stderr or "",
            returncode=completed.returncode,
            commit_hash=commit_hash,
            pr_url=pr_url,
            executed_at=datetime.now(timezone.utc),
        )

    def _extract_commit_hash(self, stdout: str) -> str | None:
        for line in stdout.splitlines():
            match = re.search(r"\b([0-9a-fA-F]{7,40})\b", line)
            if match:
                return match.group(1)
        return None

    def _extract_pr_url(self, stdout: str) -> str | None:
        match = re.search(r"https://\S+", stdout)
        return match.group(0) if match else None
