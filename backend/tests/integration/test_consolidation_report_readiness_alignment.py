from __future__ import annotations

from pathlib import Path

from app.services import DEFAULT_CANONICAL_BRANCH, REQUIRED_BRANCHES, REQUIRED_CONTAINED_BRANCHES, verify_consolidation_readiness


REPO_ROOT = Path(__file__).resolve().parents[3]
REPORT_PATH = REPO_ROOT / ".artifacts" / "plan" / "consolidation-report.md"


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
    payload = verify_consolidation_readiness(REPO_ROOT)
    check_map = {check["name"]: check for check in payload["checks"]}
    report_text = REPORT_PATH.read_text()

    branch_check = check_map["active-canonical-branch"]

    assert payload["ready"] == branch_check["ok"], "live readiness should mirror the active canonical branch check result"
    assert DEFAULT_CANONICAL_BRANCH in str(branch_check["reason"])
    assert f"Final canonical branch: {DEFAULT_CANONICAL_BRANCH}" in report_text
    assert "Ready for merge to main:" in report_text
    assert "Active worktree branch is " not in report_text


def test_live_repository_branch_is_checked_out_to_canonical_head() -> None:
    payload = verify_consolidation_readiness(REPO_ROOT)
    check_map = {check["name"]: check for check in payload["checks"]}

    branch_check = check_map["active-canonical-branch"]

    assert branch_check["ok"] is True
    assert branch_check["evidence"] == DEFAULT_CANONICAL_BRANCH
