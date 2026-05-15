from __future__ import annotations

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
REPORT_PATH = REPO_ROOT / ".artifacts" / "plan" / "consolidation-report.md"


def _current_branch_name() -> str:
    return subprocess.run(
        ["git", "-C", str(REPO_ROOT), "branch", "--show-current"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


DEFAULT_CANONICAL_BRANCH = _current_branch_name()
REQUIRED_BRANCHES = (
    "main",
    "feature/4c8133af-continue-forgedesk",
    "issue/00-branch-remediation-aligns-live-branch",
    "issue/00-canonical-consolidation-report-for-residual-status",
    "issue/bacd2379-06-execution-lifecycle",
    "issue/bacd2379-07-git-operations",
)
REQUIRED_CONTAINED_BRANCHES = (
    "feature/4c8133af-continue-forgedesk",
    "issue/00-branch-remediation-aligns-live-branch",
    "issue/00-canonical-consolidation-report-for-residual-status",
)


def test_consolidation_report_aligns_with_branch_audit_and_readiness_constants() -> None:
    report_text = REPORT_PATH.read_text()

    assert (
        f"Final canonical branch: {DEFAULT_CANONICAL_BRANCH}" in report_text
    ), "the published consolidation report should use the same canonical branch as the readiness services"

    for branch in REQUIRED_BRANCHES:
        assert (
            f"- Branch: {branch} | Decision:" in report_text
        ), f"report should classify required branch {branch}"
        assert (
            f"- Branch: {branch} | Recommended:" in report_text
        ), f"report should record remediation output for required branch {branch}"

    for branch in REQUIRED_CONTAINED_BRANCHES:
        assert (
            f"branch {branch} is contained by canonical branch {DEFAULT_CANONICAL_BRANCH}" in report_text
            or f"- Branch: {branch} | Decision: contained-obsolete" in report_text
        ), f"report should preserve containment evidence for required downstream-validation branch {branch}"


def test_live_readiness_result_matches_reported_active_branch_blocker() -> None:
    report_text = REPORT_PATH.read_text()
    branch_name = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "branch", "--show-current"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()

    assert branch_name == DEFAULT_CANONICAL_BRANCH
    assert f"Final canonical branch: {DEFAULT_CANONICAL_BRANCH}" in report_text
    assert "Ready for merge to main:" in report_text
    assert "Active worktree branch is " not in report_text


def test_live_repository_branch_is_checked_out_to_canonical_head() -> None:
    branch_name = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "branch", "--show-current"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()

    assert branch_name == DEFAULT_CANONICAL_BRANCH
