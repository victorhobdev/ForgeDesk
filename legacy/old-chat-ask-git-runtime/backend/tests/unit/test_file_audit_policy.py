from __future__ import annotations

import json
import subprocess
from pathlib import Path

from app.services.file_audit_service import REQUIRED_IGNORE_RULES, build_file_audit, write_file_audit_artifact

REPO_ROOT = Path(__file__).resolve().parents[3]


def _records_by_path() -> dict[str, dict[str, str]]:
    return {record.path: record.model_dump() for record in build_file_audit(REPO_ROOT)}


def test_file_audit_covers_mandatory_paths_and_live_frontend_residue() -> None:
    records = _records_by_path()

    assert records[".gitignore"]["disposition"] == "keep-tracked"
    assert records["frontend/next-env.d.ts"]["disposition"] in {"commit", "keep-tracked"}
    assert records[".agentfield_output.json"]["disposition"] == "keep-ignored-untracked"
    assert records["frontend/pnpm-lock.yaml"]["disposition"] in {"commit", "keep-tracked"}
    assert records["frontend/package-lock.json"]["disposition"] == "not-present"
    assert records["backend/tests/"]["disposition"] == "keep-tracked"
    assert records["frontend/tests/"]["disposition"] == "keep-tracked"
    assert records["frontend/node_modules/**"]["disposition"] == "keep-ignored-untracked"
    assert records["frontend/.next/**"]["disposition"] == "keep-ignored-untracked"


def test_file_audit_repository_policy_matches_live_git_state() -> None:
    gitignore_text = (REPO_ROOT / ".gitignore").read_text()
    for rule in REQUIRED_IGNORE_RULES:
        assert rule in gitignore_text

    assert (REPO_ROOT / "frontend/next-env.d.ts").exists()
    assert (REPO_ROOT / "frontend" / "pnpm-lock.yaml").exists()
    assert not (REPO_ROOT / "frontend/package-lock.json").exists()

    source_status_output = subprocess.run(
        ["git", "status", "--short", "--", "frontend/next-env.d.ts", "frontend/pnpm-lock.yaml"],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    ).stdout
    assert "!! frontend/next-env.d.ts" not in source_status_output
    assert "!! frontend/pnpm-lock.yaml" not in source_status_output

    package_lock_ignored = subprocess.run(
        ["git", "check-ignore", "frontend/package-lock.json"],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert package_lock_ignored.returncode != 0

    ignored_output = subprocess.run(
        [
            "git",
            "status",
            "--short",
            "--ignored",
            "--",
            ".agentfield_output.json",
            "frontend/node_modules",
            "frontend/.next",
        ],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    ).stdout
    assert "!! frontend/node_modules/" in ignored_output
    assert "!! frontend/.next/" in ignored_output

    staged_output = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    ).stdout.splitlines()
    assert not any(path.startswith("frontend/node_modules/") or path.startswith("frontend/.next/") for path in staged_output)


def test_file_audit_adds_explicit_file_level_record_for_validation_driven_test_delta() -> None:
    records = build_file_audit(REPO_ROOT, implementation_delta_paths=["backend/tests/unit/test_new_regression.py"])
    by_path = {record.path: record.model_dump() for record in records}

    assert by_path["backend/tests/unit/test_new_regression.py"]["disposition"] == "commit"
    assert "validation-driven regression coverage" in by_path["backend/tests/unit/test_new_regression.py"]["reason"]


def test_file_audit_artifact_matches_live_policy_snapshot(tmp_path: Path) -> None:
    artifact_path = tmp_path / "file-audit.json"
    write_file_audit_artifact(artifact_path, repo_root=REPO_ROOT)
    artifact_payload = json.loads(artifact_path.read_text())
    live_payload = [record.model_dump() for record in build_file_audit(REPO_ROOT)]

    assert artifact_payload == live_payload


def test_file_audit_uses_standard_reference_check_for_present_next_env(tmp_path: Path) -> None:
    repo_root = tmp_path / "repo"
    (repo_root / "frontend").mkdir(parents=True)
    (repo_root / "backend" / "tests").mkdir(parents=True)
    (repo_root / "frontend" / "tests").mkdir(parents=True)
    (repo_root / ".gitignore").write_text(".agentfield_output.json\nnode_modules/\n.next/\n")
    (repo_root / "frontend" / "package-lock.json").write_text("{}\n")
    (repo_root / "frontend" / "node_modules").mkdir()
    (repo_root / "frontend" / ".next").mkdir()
    (repo_root / "frontend" / "next-env.d.ts").write_text("// custom header\n")

    records = {record.path: record for record in build_file_audit(repo_root)}

    assert records["frontend/next-env.d.ts"].disposition == "reject-duplicate"
    assert records["frontend/next-env.d.ts"].reason == "nonstandard Next.js support file must not be preserved as source residue"
    assert records["frontend/next-env.d.ts"].evidence == "present with standard references=False; tracked=False"


def test_file_audit_removes_tracked_nonstandard_next_env(tmp_path: Path, monkeypatch) -> None:
    repo_root = tmp_path / "repo"
    (repo_root / "frontend").mkdir(parents=True)
    (repo_root / "backend" / "tests").mkdir(parents=True)
    (repo_root / "frontend" / "tests").mkdir(parents=True)
    (repo_root / ".gitignore").write_text(".agentfield_output.json\nnode_modules/\n.next/\n")
    (repo_root / "frontend" / "next-env.d.ts").write_text("// custom header\n")

    monkeypatch.setattr("app.services.file_audit_service._is_tracked", lambda root, relative_path: relative_path == "frontend/next-env.d.ts")

    records = {record.path: record for record in build_file_audit(repo_root)}

    assert records["frontend/next-env.d.ts"].disposition == "remove-from-tracking"
    assert records["frontend/next-env.d.ts"].reason == "nonstandard Next.js support file must not be preserved as source residue"
    assert records["frontend/next-env.d.ts"].evidence == "present with standard references=False; tracked=True"
