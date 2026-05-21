from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from app.core.errors import ValidationError


ARTIFACT_STORAGE_POLICY_VERSION = "artifact-storage-v1"


@dataclass(frozen=True)
class StoredArtifact:
    path: Path
    size_bytes: int
    sha256: str
    retention_policy: str
    created_at: datetime
    storage_policy_version: str = ARTIFACT_STORAGE_POLICY_VERSION


class ArtifactStorageService:
    def __init__(self, root_path: str | Path | None = None):
        root = Path(root_path) if root_path is not None else Path.home() / ".forgedesk" / "artifacts"
        self.root_path = root.expanduser().resolve()
        self.retention_policy = "retain_until_explicit_cleanup"

    def store_text(
        self,
        *,
        namespace: str,
        owner_id: UUID,
        filename: str,
        content: str,
    ) -> StoredArtifact:
        self._validate_safe_segment(namespace, "namespace")
        self._validate_safe_segment(filename, "filename")
        owner_segment = str(owner_id)
        target_dir = (self.root_path / namespace / owner_segment).resolve()
        self._ensure_within_root(target_dir)
        target_dir.mkdir(parents=True, exist_ok=True)

        target_path = (target_dir / filename).resolve()
        self._ensure_within_root(target_path)
        encoded = content.encode("utf-8")
        target_path.write_bytes(encoded)
        return StoredArtifact(
            path=target_path,
            size_bytes=len(encoded),
            sha256=hashlib.sha256(encoded).hexdigest(),
            retention_policy=self.retention_policy,
            created_at=datetime.now(timezone.utc),
        )

    def lifecycle_metadata(
        self,
        stored: StoredArtifact,
        *,
        artifact_type: str,
        cleanup_eligible: bool = False,
    ) -> dict:
        return {
            "artifact_type": artifact_type,
            "created_at": stored.created_at.isoformat(),
            "retention_policy": stored.retention_policy,
            "cleanup_eligible": cleanup_eligible,
            "size_bytes": stored.size_bytes,
            "content_hash": stored.sha256,
            "storage_policy_version": stored.storage_policy_version,
        }

    def managed_path(self, path: str | Path) -> Path:
        resolved = Path(path).expanduser().resolve()
        self._ensure_within_root(resolved)
        return resolved

    def _validate_safe_segment(self, value: str, label: str) -> None:
        if not value or value in {".", ".."}:
            raise ValidationError(f"artifact {label} must be a safe path segment.")
        if "/" in value or "\\" in value:
            raise ValidationError(f"artifact {label} must not contain path separators.")

    def _ensure_within_root(self, path: Path) -> None:
        try:
            path.resolve().relative_to(self.root_path)
        except ValueError as exc:
            raise ValidationError(f"artifact path escapes storage root: {path}") from exc
