from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from app.core.errors import ValidationError


MAX_PATCH_BYTES = 128_000
MAX_PATCH_FILES = 20
PATCH_DIFF_POLICY_VERSION = "patch-diff-policy-v1"

_HUNK_HEADER_RE = re.compile(r"^@@ -(?P<old_start>\d+)(?:,(?P<old_count>\d+))? \+(?P<new_start>\d+)(?:,(?P<new_count>\d+))? @@")


@dataclass(frozen=True)
class DiffLine:
    kind: str
    text: str


@dataclass(frozen=True)
class DiffHunk:
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    lines: tuple[DiffLine, ...]


@dataclass(frozen=True)
class FilePatch:
    old_path: str | None
    new_path: str | None
    hunks: tuple[DiffHunk, ...]

    @property
    def changed_path(self) -> str:
        return self.new_path or self.old_path or ""


@dataclass(frozen=True)
class ParsedPatch:
    files: tuple[FilePatch, ...]
    changed_paths: tuple[str, ...]
    size_bytes: int
    policy_version: str = PATCH_DIFF_POLICY_VERSION


@dataclass(frozen=True)
class PatchFileChange:
    path: Path
    relative_path: str
    operation: str
    before_bytes: bytes | None
    after_bytes: bytes | None


class ProjectPathGuard:
    def validate_relative_path(self, relative_path: str) -> Path:
        if not relative_path or relative_path == "/dev/null":
            raise ValidationError("patch path must not be empty.")
        if relative_path.startswith("/"):
            raise ValidationError("patch path must be relative.")
        if "\\" in relative_path:
            raise ValidationError("patch paths must use POSIX separators.")

        candidate = Path(relative_path)
        if candidate.is_absolute():
            raise ValidationError("patch path must be relative.")
        if any(part in {"", ".", ".."} for part in candidate.parts):
            raise ValidationError("patch path must not contain traversal segments.")
        return candidate

    def resolve_project_path(self, project_root: str | Path, relative_path: str) -> Path:
        candidate = self.validate_relative_path(relative_path)
        root = Path(project_root).expanduser().resolve()
        resolved = (root / candidate).resolve(strict=False)
        self._ensure_under_root(root, resolved)

        current = root
        for part in candidate.parts[:-1]:
            current = current / part
            if current.exists():
                self._ensure_under_root(root, current.resolve())

        if (root / candidate).exists():
            self._ensure_under_root(root, (root / candidate).resolve())
        return resolved

    def _ensure_under_root(self, root: Path, path: Path) -> None:
        try:
            path.relative_to(root)
        except ValueError as exc:
            raise ValidationError(f"patch path escapes project root: {path}") from exc


class PatchDiffService:
    def __init__(
        self,
        *,
        max_patch_bytes: int = MAX_PATCH_BYTES,
        max_patch_files: int = MAX_PATCH_FILES,
        path_guard: ProjectPathGuard | None = None,
    ):
        self.max_patch_bytes = max_patch_bytes
        self.max_patch_files = max_patch_files
        self.path_guard = path_guard or ProjectPathGuard()

    def parse_and_validate(
        self,
        *,
        unified_diff: str,
        project_root: str | Path,
        allowed_paths: list[str] | None = None,
    ) -> ParsedPatch:
        size_bytes = len(unified_diff.encode("utf-8"))
        if size_bytes == 0:
            raise ValidationError("patch diff must not be empty.")
        if size_bytes > self.max_patch_bytes:
            raise ValidationError("patch diff exceeds maximum size.")

        files = self._parse(unified_diff)
        if not files:
            raise ValidationError("patch diff must contain at least one file patch.")
        if len(files) > self.max_patch_files:
            raise ValidationError("patch diff changes too many files.")

        changed_paths = tuple(file_patch.changed_path for file_patch in files)
        if len(set(changed_paths)) != len(changed_paths):
            raise ValidationError("patch diff must not contain duplicate file paths.")

        normalized_allowed_paths = self._normalize_allowed_paths(allowed_paths)
        for changed_path in changed_paths:
            self.path_guard.resolve_project_path(project_root, changed_path)
            if normalized_allowed_paths and not self._is_in_allowed_scope(changed_path, normalized_allowed_paths):
                raise ValidationError("patch path is outside allowed scope.")

        return ParsedPatch(
            files=files,
            changed_paths=tuple(sorted(changed_paths)),
            size_bytes=size_bytes,
        )

    def build_application_plan(
        self,
        *,
        unified_diff: str,
        project_root: str | Path,
        allowed_paths: list[str],
    ) -> tuple[ParsedPatch, tuple[PatchFileChange, ...]]:
        parsed = self.parse_and_validate(
            unified_diff=unified_diff,
            project_root=project_root,
            allowed_paths=allowed_paths,
        )
        changes: list[PatchFileChange] = []
        for file_patch in parsed.files:
            target_path = self.path_guard.resolve_project_path(project_root, file_patch.changed_path)
            operation = self._operation_for_file_patch(file_patch)
            if operation == "create":
                if target_path.exists():
                    raise ValidationError("patch create target already exists.")
                before_bytes = None
                original_text = ""
            else:
                if not target_path.is_file():
                    raise ValidationError("patch target file does not exist.")
                before_bytes = target_path.read_bytes()
                try:
                    original_text = before_bytes.decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise ValidationError("patch target file must be UTF-8 text.") from exc

            after_text = None if operation == "delete" else self._apply_file_patch(file_patch, original_text)
            changes.append(
                PatchFileChange(
                    path=target_path,
                    relative_path=file_patch.changed_path,
                    operation=operation,
                    before_bytes=before_bytes,
                    after_bytes=after_text.encode("utf-8") if after_text is not None else None,
                )
            )
        return parsed, tuple(changes)

    def apply_changes(self, changes: tuple[PatchFileChange, ...]) -> None:
        try:
            for change in changes:
                if change.after_bytes is None:
                    if change.path.exists():
                        change.path.unlink()
                    continue

                change.path.parent.mkdir(parents=True, exist_ok=True)
                change.path.write_bytes(change.after_bytes)
        except Exception:
            self.rollback_changes(changes)
            raise

    def rollback_changes(self, changes: tuple[PatchFileChange, ...]) -> None:
        for change in changes:
            if change.before_bytes is None:
                if change.path.exists():
                    change.path.unlink()
                continue

            change.path.parent.mkdir(parents=True, exist_ok=True)
            change.path.write_bytes(change.before_bytes)

    def _parse(self, unified_diff: str) -> tuple[FilePatch, ...]:
        lines = unified_diff.splitlines(keepends=True)
        files: list[FilePatch] = []
        index = 0

        while index < len(lines):
            line = lines[index]
            if line.startswith("diff --git "):
                index += 1
                continue
            if not line.startswith("--- "):
                index += 1
                continue

            old_path = self._clean_header_path(line[4:].strip())
            index += 1
            if index >= len(lines) or not lines[index].startswith("+++ "):
                raise ValidationError("patch diff has malformed file header.")

            new_path = self._clean_header_path(lines[index][4:].strip())
            index += 1
            if old_path is None and new_path is None:
                raise ValidationError("patch diff must change a real path.")
            if old_path is not None:
                self.path_guard.validate_relative_path(old_path)
            if new_path is not None:
                self.path_guard.validate_relative_path(new_path)

            hunks: list[DiffHunk] = []
            while index < len(lines) and not lines[index].startswith("--- "):
                if lines[index].startswith("diff --git "):
                    index += 1
                    continue
                if not lines[index].startswith("@@ "):
                    index += 1
                    continue

                match = _HUNK_HEADER_RE.match(lines[index])
                if match is None:
                    raise ValidationError("patch diff has malformed hunk header.")
                old_start = int(match.group("old_start"))
                old_count = int(match.group("old_count") or "1")
                new_start = int(match.group("new_start"))
                new_count = int(match.group("new_count") or "1")
                index += 1

                hunk_lines: list[DiffLine] = []
                while index < len(lines) and not lines[index].startswith("@@ ") and not lines[index].startswith("--- "):
                    if lines[index].startswith("\\ No newline at end of file"):
                        index += 1
                        continue
                    kind = lines[index][:1]
                    if kind not in {" ", "-", "+"}:
                        raise ValidationError("patch diff contains unsupported hunk line.")
                    hunk_lines.append(DiffLine(kind=kind, text=lines[index][1:]))
                    index += 1
                hunks.append(
                    DiffHunk(
                        old_start=old_start,
                        old_count=old_count,
                        new_start=new_start,
                        new_count=new_count,
                        lines=tuple(hunk_lines),
                    )
                )

            if not hunks:
                raise ValidationError("patch diff file patch must contain a hunk.")
            files.append(FilePatch(old_path=old_path, new_path=new_path, hunks=tuple(hunks)))

        return tuple(files)

    def _operation_for_file_patch(self, file_patch: FilePatch) -> str:
        if file_patch.old_path is None:
            return "create"
        if file_patch.new_path is None:
            return "delete"
        return "update"

    def _apply_file_patch(self, file_patch: FilePatch, original_text: str) -> str:
        original_lines = original_text.splitlines(keepends=True)
        output_lines: list[str] = []
        cursor = 0

        for hunk in file_patch.hunks:
            hunk_start = max(hunk.old_start - 1, 0)
            if hunk_start < cursor:
                raise ValidationError("patch hunks overlap or are out of order.")
            output_lines.extend(original_lines[cursor:hunk_start])
            cursor = hunk_start

            for line in hunk.lines:
                if line.kind == " ":
                    self._assert_original_line(original_lines, cursor, line.text)
                    output_lines.append(original_lines[cursor])
                    cursor += 1
                    continue

                if line.kind == "-":
                    self._assert_original_line(original_lines, cursor, line.text)
                    cursor += 1
                    continue

                if line.kind == "+":
                    output_lines.append(line.text)

        output_lines.extend(original_lines[cursor:])
        return "".join(output_lines)

    def _assert_original_line(self, original_lines: list[str], cursor: int, expected: str) -> None:
        if cursor >= len(original_lines) or original_lines[cursor] != expected:
            raise ValidationError("patch does not match current file contents.")

    def _clean_header_path(self, raw_path: str) -> str | None:
        if raw_path == "/dev/null":
            return None
        if raw_path.startswith("a/") or raw_path.startswith("b/"):
            return raw_path[2:]
        return raw_path

    def _normalize_allowed_paths(self, allowed_paths: list[str] | None) -> tuple[str, ...]:
        if not allowed_paths:
            return ()
        normalized = []
        for allowed_path in allowed_paths:
            candidate = self.path_guard.validate_relative_path(allowed_path).as_posix()
            normalized.append(candidate.rstrip("/"))
        return tuple(sorted(set(normalized)))

    def _is_in_allowed_scope(self, changed_path: str, allowed_paths: tuple[str, ...]) -> bool:
        return any(changed_path == allowed_path or changed_path.startswith(f"{allowed_path}/") for allowed_path in allowed_paths)
