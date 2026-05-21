from pathlib import Path
from uuid import uuid4

import pytest

from app.core.errors import ValidationError
from app.services.sandbox_workspace_service import SANDBOX_MARKER_FILENAME, SandboxWorkspaceService


def test_prepare_workspace_creates_marked_temp_workspace(tmp_path: Path) -> None:
    service = SandboxWorkspaceService(base_root=tmp_path / "sandboxes")
    task_id = uuid4()
    attempt_id = uuid4()

    workspace = service.prepare_workspace(
        task_id=task_id,
        attempt_id=attempt_id,
        context_hash="a" * 64,
    )

    assert workspace.root_path == (tmp_path / "sandboxes" / str(task_id) / str(attempt_id)).resolve()
    assert workspace.root_path.is_dir()
    assert workspace.artifacts_path.is_dir()
    assert workspace.logs_path.is_dir()
    assert (workspace.root_path / SANDBOX_MARKER_FILENAME).is_file()
    assert workspace.context_hash == "a" * 64


def test_resolve_inside_workspace_blocks_absolute_and_parent_escape(tmp_path: Path) -> None:
    service = SandboxWorkspaceService(base_root=tmp_path / "sandboxes")
    workspace = service.prepare_workspace(
        task_id=uuid4(),
        attempt_id=uuid4(),
        context_hash="a" * 64,
    )

    safe_path = service.resolve_inside_workspace(workspace, "artifacts/report.json")

    assert safe_path == (workspace.root_path / "artifacts" / "report.json").resolve()

    with pytest.raises(ValidationError, match="must be relative"):
        service.resolve_inside_workspace(workspace, tmp_path.resolve())

    with pytest.raises(ValidationError, match="escapes sandbox"):
        service.resolve_inside_workspace(workspace, "..\\outside.txt")


def test_resolve_inside_workspace_blocks_symlink_escape(tmp_path: Path) -> None:
    service = SandboxWorkspaceService(base_root=tmp_path / "sandboxes")
    workspace = service.prepare_workspace(
        task_id=uuid4(),
        attempt_id=uuid4(),
        context_hash="a" * 64,
    )
    outside_dir = tmp_path / "outside"
    outside_dir.mkdir()
    link_path = workspace.artifacts_path / "outside-link"
    try:
        link_path.symlink_to(outside_dir, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"symlink creation is unavailable in this environment: {exc}")

    with pytest.raises(ValidationError, match="escapes sandbox"):
        service.resolve_inside_workspace(workspace, "artifacts/outside-link/escape.txt")


def test_cleanup_workspace_requires_marker_and_base_root_guard(tmp_path: Path) -> None:
    service = SandboxWorkspaceService(base_root=tmp_path / "sandboxes")
    workspace = service.prepare_workspace(
        task_id=uuid4(),
        attempt_id=uuid4(),
        context_hash="a" * 64,
    )
    unmarked_workspace = service.prepare_workspace(
        task_id=uuid4(),
        attempt_id=uuid4(),
        context_hash="b" * 64,
    )
    (unmarked_workspace.root_path / SANDBOX_MARKER_FILENAME).unlink()

    with pytest.raises(ValidationError, match="unmarked"):
        service.cleanup_workspace(unmarked_workspace)

    service.cleanup_workspace(workspace)

    assert not workspace.root_path.exists()
    assert unmarked_workspace.root_path.exists()
