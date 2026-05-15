from pathlib import Path
import re

import pytest

from app.core.errors import ValidationError
from app.services.path_service import PathService


def test_ensure_host_path_exists_rejects_missing_path(tmp_path: Path) -> None:
    service = PathService()
    missing_path = tmp_path / "missing-repo"

    with pytest.raises(ValidationError, match=re.escape(f"host_path does not exist: {missing_path}")):
        service.ensure_host_path_exists(str(missing_path))


def test_ensure_git_repository_rejects_non_git_directory(tmp_path: Path) -> None:
    service = PathService()
    repo_path = tmp_path / "plain-dir"
    repo_path.mkdir()

    with pytest.raises(ValidationError, match=re.escape(f"host_path is not a Git repository: {repo_path}")):
        service.ensure_git_repository(repo_path)


def test_ensure_container_path_present_rejects_blank_value() -> None:
    service = PathService()

    with pytest.raises(ValidationError, match="container_path must not be blank."):
        service.ensure_container_path_present("   ")


def test_ensure_within_allowed_root_rejects_path_outside_root(tmp_path: Path) -> None:
    service = PathService()
    allowed_root = tmp_path / "allowed"
    outside_repo = tmp_path / "outside-repo"
    allowed_root.mkdir()
    outside_repo.mkdir()

    with pytest.raises(ValidationError, match=re.escape(f"host_path is outside allowed_projects_root: {outside_repo}")):
        service.ensure_within_allowed_root(outside_repo, str(allowed_root))


def test_validate_project_paths_accepts_valid_git_repo_within_allowed_root(tmp_path: Path) -> None:
    service = PathService()
    repo_path = tmp_path / "allowed" / "repo"
    (repo_path / ".git").mkdir(parents=True)

    service.validate_project_paths(
        host_path=str(repo_path),
        container_path="/workspace/repo",
        allowed_projects_root=str(tmp_path / "allowed"),
    )
