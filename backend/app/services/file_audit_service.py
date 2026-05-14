from __future__ import annotations

import json
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

REPO_ROOT = Path(__file__).resolve().parents[3]
FILE_AUDIT_ARTIFACT_PATH = REPO_ROOT / ".artifacts" / "plan" / "file-audit.json"
REQUIRED_IGNORE_RULES = (
    ".agentfield_output.json",
    "node_modules/",
    ".next/",
)
MANDATORY_PATH_GROUPS = (
    ".gitignore",
    "frontend/next-env.d.ts",
    ".agentfield_output.json",
    "frontend/pnpm-lock.yaml",
    "frontend/package-lock.json",
    "backend/tests/",
    "frontend/tests/",
    "frontend/node_modules/**",
    "frontend/.next/**",
)
STANDARD_NEXT_ENV_REFERENCES = (
    '/// <reference types="next" />',
    '/// <reference types="next/image-types/global" />',
)


@dataclass(frozen=True)
class FileAuditRecord:
    path: str
    disposition: str
    reason: str
    evidence: str

    def model_dump(self) -> dict[str, str]:
        return asdict(self)


def build_file_audit(
    repo_root: Path | None = None,
    implementation_delta_paths: Iterable[str] = (),
) -> list[FileAuditRecord]:
    root = repo_root or REPO_ROOT
    records: list[FileAuditRecord] = []

    gitignore_path = root / ".gitignore"
    gitignore_text = gitignore_path.read_text() if gitignore_path.exists() else ""
    missing_ignore_rules = [rule for rule in REQUIRED_IGNORE_RULES if rule not in gitignore_text]
    records.append(
        FileAuditRecord(
            path=".gitignore",
            disposition="keep-tracked",
            reason="tracked ignore policy governs orchestration and generated residue",
            evidence=(
                f"required ignore rules present: {', '.join(REQUIRED_IGNORE_RULES)}"
                if not missing_ignore_rules
                else f"missing required ignore rules: {', '.join(missing_ignore_rules)}"
            ),
        )
    )

    next_env_relative_path = "frontend/next-env.d.ts"
    next_env_path = root / next_env_relative_path
    if not next_env_path.exists():
        records.append(
            FileAuditRecord(
                path=next_env_relative_path,
                disposition="missing",
                reason="standard Next.js TypeScript support file should be versioned for clean checkouts",
                evidence="path is absent from the working tree",
            )
        )
    else:
        next_env_text = next_env_path.read_text()
        has_standard_references = all(reference in next_env_text for reference in STANDARD_NEXT_ENV_REFERENCES)
        tracked = _is_tracked(root, next_env_relative_path)
        if has_standard_references:
            disposition = "keep-tracked" if tracked else "commit"
            reason = "Next.js support file is source-worthy when present with standard references"
        else:
            disposition = "remove-from-tracking" if tracked else "reject-duplicate"
            reason = "nonstandard Next.js support file must not be preserved as source residue"
        records.append(
            FileAuditRecord(
                path=next_env_relative_path,
                disposition=disposition,
                reason=reason,
                evidence=(
                    f"present with standard references={has_standard_references}; tracked={tracked}"
                ),
            )
        )

    records.append(
        FileAuditRecord(
            path=".agentfield_output.json",
            disposition="keep-ignored-untracked",
            reason="agent output is an orchestration artifact and must remain outside source control",
            evidence=_ignored_evidence(root, ".agentfield_output.json"),
        )
    )
    records.append(
        _tracked_source_record(
            root=root,
            relative_path="frontend/pnpm-lock.yaml",
            present_reason="pnpm lockfile is the versioned frontend dependency contract",
            absent_reason="pnpm lockfile is missing from the working tree",
        )
    )
    records.append(
        _presence_based_generated_record(
            root=root,
            relative_path="frontend/package-lock.json",
            present_reason="npm lockfile conflicts with the pnpm package-management policy",
            absent_reason="npm lockfile is absent under the pnpm package-management policy",
            present_disposition="reject",
        )
    )
    records.append(_tests_directory_record(root, "backend/tests/"))
    records.append(_tests_directory_record(root, "frontend/tests/"))
    records.append(
        _presence_based_generated_record(
            root=root,
            relative_path="frontend/node_modules",
            record_path="frontend/node_modules/**",
            present_reason="generated dependency tree is visible locally and must remain ignored and unstaged",
            absent_reason="generated dependency tree is not currently visible in the working tree",
        )
    )
    records.append(
        _presence_based_generated_record(
            root=root,
            relative_path="frontend/.next",
            record_path="frontend/.next/**",
            present_reason="generated Next.js build output is visible locally and must remain ignored and unstaged",
            absent_reason="generated Next.js build output is not currently visible in the working tree",
        )
    )

    for delta_path in implementation_delta_paths:
        if delta_path.startswith("backend/tests/") or delta_path.startswith("frontend/tests/"):
            records.append(
                FileAuditRecord(
                    path=delta_path,
                    disposition="commit",
                    reason="validation-driven regression coverage must receive an explicit file-level disposition",
                    evidence="path was supplied as an implementation delta under a mandatory test directory",
                )
            )

    return records


def write_file_audit_artifact(
    output_path: Path | None = None,
    *,
    repo_root: Path | None = None,
    implementation_delta_paths: Iterable[str] = (),
) -> list[FileAuditRecord]:
    records = build_file_audit(repo_root=repo_root, implementation_delta_paths=implementation_delta_paths)
    destination = output_path or FILE_AUDIT_ARTIFACT_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps([record.model_dump() for record in records], indent=2) + "\n")
    return records


def _tests_directory_record(root: Path, directory_path: str) -> FileAuditRecord:
    tracked_paths = _git_stdout(root, ["git", "ls-files", "--", directory_path]).splitlines()
    evidence = (
        f"tracked entries detected under {directory_path}: {len(tracked_paths)}"
        if tracked_paths
        else f"no tracked entries detected under {directory_path}"
    )
    return FileAuditRecord(
        path=directory_path,
        disposition="keep-tracked",
        reason="tracked contract coverage under the test directory remains authoritative",
        evidence=evidence,
    )


def _presence_based_generated_record(
    *,
    root: Path,
    relative_path: str,
    present_reason: str,
    absent_reason: str,
    record_path: str | None = None,
    present_disposition: str = "keep-ignored-untracked",
) -> FileAuditRecord:
    candidate_path = root / relative_path
    visible = candidate_path.exists()
    effective_record_path = record_path or relative_path
    if visible:
        return FileAuditRecord(
            path=effective_record_path,
            disposition=present_disposition,
            reason=present_reason,
            evidence=_ignored_evidence(root, relative_path),
        )

    return FileAuditRecord(
        path=effective_record_path,
        disposition="not-present",
        reason=absent_reason,
        evidence="path is absent from the working tree",
    )


def _tracked_source_record(
    *,
    root: Path,
    relative_path: str,
    present_reason: str,
    absent_reason: str,
) -> FileAuditRecord:
    candidate_path = root / relative_path
    if candidate_path.exists():
        tracked = _is_tracked(root, relative_path)
        return FileAuditRecord(
            path=relative_path,
            disposition="keep-tracked" if tracked else "commit",
            reason=present_reason,
            evidence=f"present=True; tracked={tracked}; path={relative_path}",
        )

    return FileAuditRecord(
        path=relative_path,
        disposition="missing",
        reason=absent_reason,
        evidence="path is absent from the working tree",
    )


def _ignored_evidence(root: Path, relative_path: str) -> str:
    ignored = _is_ignored(root, relative_path)
    tracked = _is_tracked(root, relative_path)
    return f"ignored={ignored}; tracked={tracked}; path={relative_path}"


def _is_tracked(root: Path, relative_path: str) -> bool:
    completed = subprocess.run(
        ["git", "ls-files", "--error-unmatch", "--", relative_path],
        cwd=root,
        text=True,
        capture_output=True,
        check=False,
    )
    return completed.returncode == 0


def _is_ignored(root: Path, relative_path: str) -> bool:
    completed = subprocess.run(
        ["git", "check-ignore", relative_path],
        cwd=root,
        text=True,
        capture_output=True,
        check=False,
    )
    return completed.returncode == 0


def _git_stdout(root: Path, command: list[str]) -> str:
    completed = subprocess.run(
        command,
        cwd=root,
        text=True,
        capture_output=True,
        check=False,
    )
    return completed.stdout.strip()


__all__ = [
    "FILE_AUDIT_ARTIFACT_PATH",
    "FileAuditRecord",
    "MANDATORY_PATH_GROUPS",
    "REQUIRED_IGNORE_RULES",
    "STANDARD_NEXT_ENV_REFERENCES",
    "build_file_audit",
    "write_file_audit_artifact",
]
