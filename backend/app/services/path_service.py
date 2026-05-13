from pathlib import Path

from app.core.errors import ValidationError


class PathService:
    def validate_project_paths(
        self,
        *,
        host_path: str,
        container_path: str,
        allowed_projects_root: str | None,
    ) -> None:
        resolved_host_path = self.ensure_host_path_exists(host_path)
        self.ensure_git_repository(resolved_host_path)
        self.ensure_container_path_present(container_path)
        self.ensure_within_allowed_root(resolved_host_path, allowed_projects_root)

    def ensure_host_path_exists(self, host_path: str) -> Path:
        path = Path(host_path).expanduser().resolve()
        if not path.exists():
            raise ValidationError(f"host_path does not exist: {host_path}")
        return path

    def ensure_git_repository(self, host_path: Path) -> None:
        if not (host_path / ".git").is_dir():
            raise ValidationError(f"host_path is not a Git repository: {host_path}")

    def ensure_container_path_present(self, container_path: str) -> str:
        normalized = container_path.strip()
        if not normalized:
            raise ValidationError("container_path must not be blank.")
        return normalized

    def ensure_within_allowed_root(self, host_path: Path, allowed_projects_root: str | None) -> None:
        if allowed_projects_root is None:
            return

        allowed_root = Path(allowed_projects_root).expanduser().resolve()

        try:
            host_path.relative_to(allowed_root)
        except ValueError as exc:
            raise ValidationError(f"host_path is outside allowed_projects_root: {host_path}") from exc
