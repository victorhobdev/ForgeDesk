from __future__ import annotations

import json
import subprocess
from pathlib import Path

from app.services.file_audit_service import FILE_AUDIT_ARTIFACT_PATH, REQUIRED_IGNORE_RULES, build_file_audit

REPO_ROOT = Path(__file__).resolve().parents[3]


def _records_by_path() -> dict[str, dict[str, str]]:
    return {record.path: record.model_dump() for record in build_file_audit(REPO_ROOT)}


def test_file_audit_covers_mandatory_paths_and_live_frontend_residue() -> None:
    records = _records_by_path()

    assert records[".gitignore"]["disposition"] == "keep-tracked"
    assert records["frontend/next-env.d.ts"]["disposition"] == "not-present"
    assert records[".agentfield_output.json"]["disposition"] == "keep-ignored-untracked"
    assert records["frontend/package-lock.json"]["disposition"] == "keep-ignored-untracked"
    assert records["backend/tests/"]["disposition"] == "keep-tracked"
    assert records["frontend/tests/"]["disposition"] == "keep-tracked"
    assert records["frontend/node_modules/**"]["disposition"] == "keep-ignored-untracked"
    assert records["frontend/.next/**"]["disposition"] == "keep-ignored-untracked"


def test_file_audit_repository_policy_matches_live_git_state() -> None:
    gitignore_text = (REPO_ROOT / ".gitignore").read_text()
    for rule in REQUIRED_IGNORE_RULES:
        assert rule in gitignore_text

    assert not (REPO_ROOT / "frontend/next-env.d.ts").exists()

    tracked_output = subprocess.run(
        ["git", "ls-files", "--", "frontend/next-env.d.ts"],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    ).stdout.strip()
    assert tracked_output == ""

    ignored_output = subprocess.run(
        [
            "git",
            "status",
            "--short",
            "--ignored",
            "--",
            ".agentfield_output.json",
            "frontend/package-lock.json",
            "frontend/node_modules",
            "frontend/.next",
        ],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    ).stdout
    assert "!! frontend/package-lock.json" in ignored_output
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


def test_file_audit_artifact_matches_live_policy_snapshot() -> None:
    artifact_payload = json.loads(FILE_AUDIT_ARTIFACT_PATH.read_text())
    live_payload = [record.model_dump() for record in build_file_audit(REPO_ROOT)]

    assert artifact_payload == live_payload
