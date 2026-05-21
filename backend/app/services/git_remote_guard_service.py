from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from app.core.errors import ConflictError, ValidationError
from app.models.change_control import GitDelivery
from app.models.project import Project


BRANCH_RE = re.compile(r"^[A-Za-z0-9._/-]+$")
REMOTE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
GIT_OUTPUT_LIMIT_BYTES = 65536


@dataclass(frozen=True)
class GitRemoteGuardResult:
    blockers: list[str]
    remote_name: str
    remote_url_sanitized: str | None
    source_branch: str
    target_branch: str | None
    commit_sha: str | None
    checks: dict


class GitRemoteGuard:
    def validate_remote_pr_inputs(
        self,
        *,
        project: Project,
        delivery: GitDelivery,
        remote_name: str,
        target_branch: str | None,
    ) -> GitRemoteGuardResult:
        blockers: list[str] = []
        checks: dict = {
            "repo_cwd_controlled": False,
            "remote_name_safe": False,
            "remote_configured": False,
            "remote_url_sanitized": None,
            "source_branch_safe": False,
            "target_branch_safe": False,
            "commit_sha_valid": False,
            "commit_exists_locally": False,
            "branch_exists_locally": False,
            "branch_matches_delivery": False,
            "branch_head_matches_commit": False,
            "commit_paths_within_delivery": False,
        }

        if not self.is_safe_remote_name(remote_name):
            blockers.append("remote_name_unsafe")
        else:
            checks["remote_name_safe"] = True

        if not self.is_safe_branch_name(delivery.branch_name):
            blockers.append("source_branch_unsafe")
        else:
            checks["source_branch_safe"] = True

        if target_branch is None or not target_branch.strip():
            blockers.append("target_branch_missing")
        elif not self.is_safe_branch_name(target_branch):
            blockers.append("target_branch_unsafe")
        else:
            checks["target_branch_safe"] = True

        if not delivery.commit_sha:
            blockers.append("commit_sha_missing")
        elif not COMMIT_SHA_RE.match(delivery.commit_sha):
            blockers.append("commit_sha_invalid")
        else:
            checks["commit_sha_valid"] = True

        if (delivery.delivery_metadata or {}).get("manual_cleanup_required") is True:
            blockers.append("manual_cleanup_required")

        repo_root = Path(project.host_path).expanduser().resolve()
        try:
            self._ensure_git_repo(repo_root)
            checks["repo_cwd_controlled"] = True
        except Exception:
            blockers.append("repo_cwd_not_controlled")
            return GitRemoteGuardResult(
                blockers=sorted(set(blockers)),
                remote_name=remote_name,
                remote_url_sanitized=None,
                source_branch=delivery.branch_name,
                target_branch=target_branch,
                commit_sha=delivery.commit_sha,
                checks=checks,
            )

        remote_url_sanitized = None
        if checks["remote_name_safe"]:
            try:
                remote_url = self._run_git(repo_root, "remote", "get-url", remote_name).strip()
                remote_url_sanitized = self.sanitize_remote_url(remote_url)
                if self.is_safe_remote_url(remote_url_sanitized):
                    checks["remote_configured"] = True
                    checks["remote_url_sanitized"] = remote_url_sanitized
                else:
                    blockers.append("remote_url_unsafe")
            except Exception:
                blockers.append("remote_not_configured")

        if delivery.commit_sha and checks["commit_sha_valid"]:
            try:
                self._run_git(repo_root, "cat-file", "-e", f"{delivery.commit_sha}^{{commit}}")
                checks["commit_exists_locally"] = True
            except Exception:
                blockers.append("local_commit_missing")

        if checks["source_branch_safe"]:
            ref_name = f"refs/heads/{delivery.branch_name}"
            try:
                self._run_git(repo_root, "rev-parse", "--verify", ref_name)
                checks["branch_exists_locally"] = True
            except Exception:
                blockers.append("local_branch_missing")

        if checks["branch_exists_locally"]:
            try:
                current_branch = self._run_git(repo_root, "branch", "--show-current").strip()
                checks["current_branch"] = current_branch
                if current_branch == delivery.branch_name:
                    checks["branch_matches_delivery"] = True
                else:
                    blockers.append("branch_mismatch")
            except Exception:
                blockers.append("branch_mismatch")

        if checks["branch_exists_locally"] and delivery.commit_sha and checks["commit_exists_locally"]:
            try:
                branch_head = self._run_git(repo_root, "rev-parse", f"refs/heads/{delivery.branch_name}").strip()
                checks["branch_head_sha"] = branch_head
                if branch_head == delivery.commit_sha:
                    checks["branch_head_matches_commit"] = True
                else:
                    blockers.append("branch_commit_mismatch")
            except Exception:
                blockers.append("branch_commit_mismatch")

        if delivery.commit_sha and checks["commit_exists_locally"]:
            try:
                commit_paths = self._commit_changed_paths(repo_root, delivery.commit_sha)
                allowed_paths = {path.replace("\\", "/") for path in delivery.changed_paths}
                checks["commit_paths"] = sorted(commit_paths)
                if commit_paths.issubset(allowed_paths):
                    checks["commit_paths_within_delivery"] = True
                else:
                    blockers.append("commit_paths_outside_delivery_scope")
            except Exception:
                blockers.append("commit_paths_unavailable")

        return GitRemoteGuardResult(
            blockers=sorted(set(blockers)),
            remote_name=remote_name,
            remote_url_sanitized=remote_url_sanitized,
            source_branch=delivery.branch_name,
            target_branch=target_branch,
            commit_sha=delivery.commit_sha,
            checks=checks,
        )

    def is_safe_remote_name(self, remote_name: str) -> bool:
        return (
            bool(remote_name)
            and bool(REMOTE_NAME_RE.match(remote_name))
            and remote_name not in {".", ".."}
            and not remote_name.startswith("-")
            and not remote_name.endswith(".lock")
            and ".." not in remote_name
            and "@{" not in remote_name
        )

    def is_safe_branch_name(self, branch_name: str) -> bool:
        parts = branch_name.split("/")
        return not (
            not branch_name
            or not BRANCH_RE.match(branch_name)
            or branch_name.startswith("-")
            or branch_name.startswith("/")
            or branch_name.endswith("/")
            or branch_name.endswith(".lock")
            or ".." in branch_name
            or "@{" in branch_name
            or "//" in branch_name
            or any(
                part in {"", ".", ".."} or part.startswith(".") or part.endswith(".") or part.endswith(".lock")
                for part in parts
            )
        )

    def sanitize_remote_url(self, remote_url: str) -> str:
        if "://" not in remote_url:
            return remote_url.strip()
        parsed = urlsplit(remote_url.strip())
        host = parsed.hostname or ""
        if parsed.port is not None:
            host = f"{host}:{parsed.port}"
        return urlunsplit((parsed.scheme, host, parsed.path, "", ""))

    def is_safe_remote_url(self, remote_url: str | None) -> bool:
        if not remote_url or any(char.isspace() for char in remote_url):
            return False
        if any(ord(char) < 32 for char in remote_url):
            return False
        if "://" in remote_url:
            parsed = urlsplit(remote_url)
            return parsed.scheme in {"https", "ssh"} and bool(parsed.netloc) and bool(parsed.path)
        return bool(re.match(r"^[A-Za-z0-9._-]+@[A-Za-z0-9.-]+:[A-Za-z0-9._/-]+(?:\.git)?$", remote_url))

    def _ensure_git_repo(self, repo_root: Path) -> None:
        if not (repo_root / ".git").exists():
            raise ValidationError("project host_path is not a Git repository.")
        self._run_git(repo_root, "rev-parse", "--is-inside-work-tree")

    def _commit_changed_paths(self, repo_root: Path, commit_sha: str) -> set[str]:
        output = self._run_git(repo_root, "show", "--name-only", "--format=", commit_sha)
        return {line.replace("\\", "/") for line in output.splitlines() if line.strip()}

    def _run_git(self, repo_root: Path, *args: str) -> str:
        result = subprocess.run(
            ["git", *args],
            cwd=repo_root,
            check=False,
            text=True,
            capture_output=True,
            shell=False,
            timeout=10,
        )
        stdout_bytes = result.stdout.encode("utf-8", errors="replace")
        stderr_bytes = result.stderr.encode("utf-8", errors="replace")
        if len(stdout_bytes) > GIT_OUTPUT_LIMIT_BYTES or len(stderr_bytes) > GIT_OUTPUT_LIMIT_BYTES:
            raise ConflictError("git command output exceeded limit.")
        if result.returncode != 0:
            raise ConflictError("git command failed.")
        return result.stdout
