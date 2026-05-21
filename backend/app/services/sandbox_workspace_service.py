from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from app.core.errors import ValidationError


SANDBOX_MARKER_FILENAME = ".forgedesk-sandbox"


@dataclass(frozen=True)
class SandboxWorkspace:
    task_id: UUID
    attempt_id: UUID
    context_hash: str
    root_path: Path
    artifacts_path: Path
    logs_path: Path
    created_at: datetime
    cleanup_policy: str = "manual"


class SandboxWorkspaceService:
    def __init__(self, base_root: str | Path | None = None):
        root = Path(base_root) if base_root is not None else Path(tempfile.gettempdir()) / "forgedesk-sandboxes"
        self.base_root = root.expanduser().resolve()

    def prepare_workspace(
        self,
        *,
        task_id: UUID,
        attempt_id: UUID,
        context_hash: str,
    ) -> SandboxWorkspace:
        workspace_root = (self.base_root / str(task_id) / str(attempt_id)).resolve()
        self._ensure_within_base_root(workspace_root)
        artifacts_path = workspace_root / "artifacts"
        logs_path = workspace_root / "logs"

        artifacts_path.mkdir(parents=True, exist_ok=False)
        logs_path.mkdir(parents=True, exist_ok=False)
        (workspace_root / SANDBOX_MARKER_FILENAME).write_text(
            "ForgeDesk Runtime Alpha sandbox workspace\n",
            encoding="utf-8",
        )

        return SandboxWorkspace(
            task_id=task_id,
            attempt_id=attempt_id,
            context_hash=context_hash,
            root_path=workspace_root,
            artifacts_path=artifacts_path,
            logs_path=logs_path,
            created_at=datetime.now(timezone.utc),
        )

    def resolve_inside_workspace(self, workspace: SandboxWorkspace, relative_path: str | Path) -> Path:
        candidate_path = Path(relative_path)
        if candidate_path.is_absolute():
            raise ValidationError("sandbox path must be relative.")

        resolved = (workspace.root_path / candidate_path).resolve()
        self.ensure_path_in_workspace(workspace, resolved)
        return resolved

    def ensure_path_in_workspace(self, workspace: SandboxWorkspace, path: str | Path) -> Path:
        resolved_root = workspace.root_path.resolve()
        resolved_path = Path(path).expanduser().resolve()
        try:
            resolved_path.relative_to(resolved_root)
        except ValueError as exc:
            raise ValidationError(f"path escapes sandbox workspace: {path}") from exc
        return resolved_path

    def cleanup_workspace(self, workspace: SandboxWorkspace) -> None:
        resolved_root = workspace.root_path.resolve()
        self._ensure_within_base_root(resolved_root)
        marker_path = resolved_root / SANDBOX_MARKER_FILENAME
        if not marker_path.is_file():
            raise ValidationError("refusing to cleanup unmarked sandbox workspace.")
        shutil.rmtree(resolved_root)

    def _ensure_within_base_root(self, path: Path) -> None:
        resolved_base = self.base_root.resolve()
        resolved_path = path.resolve()
        try:
            resolved_path.relative_to(resolved_base)
        except ValueError as exc:
            raise ValidationError(f"sandbox path escapes configured base root: {path}") from exc
