from __future__ import annotations

import subprocess
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
REPORT_PATH = REPO_ROOT / ".artifacts" / "plan" / "consolidation-report.md"
TEST_PATH = Path(__file__).resolve().relative_to(REPO_ROOT)


def _extract_residual_status_block(report_text: str) -> str:
    marker = "## Residual worktree status\n```text\n"
    start = report_text.index(marker) + len(marker)
    end = report_text.index("\n```", start)
    return report_text[start:end]


def test_consolidation_report_records_current_git_status_residuals() -> None:
    report_text = REPORT_PATH.read_text()
    residual_block = _extract_residual_status_block(report_text)
    live_status = subprocess.run(
        [
            "git",
            "-C",
            str(REPO_ROOT),
            "status",
            "--short",
            "--untracked-files=all",
            "--",
            ".",
            ":(exclude).artifacts/plan/consolidation-report.md",
            f":(exclude){TEST_PATH.as_posix()}",
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.rstrip()

    expected_status = live_status or "CLEAN"

    assert residual_block == expected_status, (
        "the consolidation report should record every current git status residual "
        "exactly as reported by git status --short --untracked-files=all, "
        "excluding the report file and this contract test file that are updated "
        "to publish and validate that snapshot"
    )
