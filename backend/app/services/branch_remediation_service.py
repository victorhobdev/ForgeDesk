from __future__ import annotations

import json
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

from app.schemas.branch_audit import BranchAuditRecord, BranchDisposition
from app.schemas.branch_remediation import BranchAction, BranchRemediationResult, MergeExecutionRecord
from app.services.branch_audit_service import DEFAULT_CANONICAL_BRANCH, REQUIRED_BRANCHES


GitCommandRunner = Callable[[Sequence[str], Path], subprocess.CompletedProcess[str]]


def execute_branch_remediation(
    audit_records: Sequence[BranchAuditRecord],
    *,
    repo_path: Path | None = None,
    runner: GitCommandRunner | None = None,
) -> list[BranchRemediationResult]:
    root = repo_path or Path(__file__).resolve().parents[3]
    command_runner = runner or _run_git_command

    final_canonical_branch = determine_final_canonical_branch(audit_records)
    initial_head = _git_stdout(["git", "branch", "--show-current"], root, command_runner)

    checkout_error = _ensure_canonical_checkout(
        current_head=initial_head,
        canonical_branch=final_canonical_branch,
        repo_path=root,
        runner=command_runner,
        switch_requested=final_canonical_branch != DEFAULT_CANONICAL_BRANCH,
    )
    if checkout_error is not None:
        return [
            _build_checkout_failure_result(
                record,
                final_canonical_branch,
                initial_head,
                checkout_error,
                switch_requested=final_canonical_branch != DEFAULT_CANONICAL_BRANCH,
            )
            for record in audit_records
        ]

    results: list[BranchRemediationResult] = []
    canonical_switch_recorded = False
    try:
        for record in audit_records:
            if final_canonical_branch != DEFAULT_CANONICAL_BRANCH and record.branch == final_canonical_branch and not canonical_switch_recorded:
                results.append(
                    _build_canonical_switch_result(
                        record,
                        canonical_branch=final_canonical_branch,
                        repo_path=root,
                        runner=command_runner,
                    )
                )
                canonical_switch_recorded = True
                continue

            if record.recommended_decision == "merge-required":
                results.append(
                    _execute_merge_required_record(
                        record,
                        canonical_branch=final_canonical_branch,
                        repo_path=root,
                        runner=command_runner,
                    )
                )
                continue

            results.append(
                _execute_noop_record(
                    record,
                    canonical_branch=final_canonical_branch,
                    repo_path=root,
                    runner=command_runner,
                )
            )
    finally:
        _restore_final_canonical_checkout(
            canonical_branch=final_canonical_branch,
            repo_path=root,
            runner=command_runner,
        )

    return results


def determine_final_canonical_branch(audit_records: Sequence[BranchAuditRecord]) -> str:
    switch_candidates = [
        record.branch
        for record in audit_records
        if record.recommended_decision == "merge-required"
        and record.canonical_is_ancestor_of_branch
        and not record.is_ancestor_of_canonical
    ]

    if len(switch_candidates) > 1:
        raise ValueError("multiple canonical switch candidates found in branch audit evidence")

    return switch_candidates[0] if switch_candidates else DEFAULT_CANONICAL_BRANCH


def remediation_ready_for_downstream_validation(results: Sequence[BranchRemediationResult]) -> bool:
    return all(result.ready_for_downstream_validation for result in results)


def load_branch_audit_artifact(artifact_path: Path) -> list[BranchAuditRecord]:
    payload = json.loads(artifact_path.read_text())
    return [BranchAuditRecord.model_validate(item) for item in payload]


def write_branch_remediation_artifact(results: Sequence[BranchRemediationResult], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps([result.model_dump() for result in results], indent=2) + "\n")


def run_branch_remediation_from_artifact(
    *,
    audit_artifact_path: Path,
    output_path: Path,
    repo_path: Path | None = None,
    runner: GitCommandRunner | None = None,
) -> list[BranchRemediationResult]:
    audit_records = load_branch_audit_artifact(audit_artifact_path)
    results = execute_branch_remediation(audit_records, repo_path=repo_path, runner=runner)
    write_branch_remediation_artifact(results, output_path)
    return results


def _execute_noop_record(
    record: BranchAuditRecord,
    *,
    canonical_branch: str,
    repo_path: Path,
    runner: GitCommandRunner,
) -> BranchRemediationResult:
    head_before = _git_stdout(["git", "rev-parse", "--short", "HEAD"], repo_path, runner)
    head_after, head_on_canonical_after = _verify_post_action_state(record.branch, canonical_branch, repo_path, runner)
    contained_after = _is_branch_contained(record.branch, canonical_branch, repo_path, runner)

    action: BranchAction = "no-op-contained" if record.recommended_decision == "contained-obsolete" else "no-op-stale"
    summary = f"no merge performed; verification branch={head_after}; contained={contained_after}"
    ready = head_on_canonical_after
    impact = "none" if ready else f"final HEAD drifted from canonical branch {canonical_branch}"

    merge_record = MergeExecutionRecord(
        branch=record.branch,
        canonical_branch=canonical_branch,
        checkout_command=f"git checkout {canonical_branch}",
        merge_command=None,
        verification_command=f"git merge-base --is-ancestor {record.branch} {canonical_branch}",
        action=action,
        command_outcome_summary=summary,
        head_before=head_before,
        head_after=head_after,
        head_on_canonical_after=head_on_canonical_after,
        conflict_paths=[],
        error_detail=None if ready else impact,
    )
    return BranchRemediationResult(
        branch=record.branch,
        canonical_branch=canonical_branch,
        recommended_decision=record.recommended_decision,
        executed_decision=record.recommended_decision,
        executed_action=action,
        merge_record=merge_record,
        ready_for_downstream_validation=ready,
        readiness_impact=impact,
    )


def _execute_merge_required_record(
    record: BranchAuditRecord,
    *,
    canonical_branch: str,
    repo_path: Path,
    runner: GitCommandRunner,
) -> BranchRemediationResult:
    checkout_command = f"git checkout {canonical_branch}"
    merge_command = f"git merge --no-ff {record.branch}"
    verification_command = f"git merge-base --is-ancestor {record.branch} {canonical_branch}"

    current_head = _git_stdout(["git", "branch", "--show-current"], repo_path, runner)
    checkout_error = _ensure_canonical_checkout(
        current_head=current_head,
        canonical_branch=canonical_branch,
        repo_path=repo_path,
        runner=runner,
        switch_requested=False,
    )
    if checkout_error is not None:
        return _build_checkout_failure_result(record, canonical_branch, current_head, checkout_error, switch_requested=False)

    head_before = _git_stdout(["git", "rev-parse", "--short", "HEAD"], repo_path, runner)
    merge_result = runner(["git", "merge", "--no-ff", record.branch], repo_path)
    head_after, head_on_canonical_after = _verify_post_action_state(record.branch, canonical_branch, repo_path, runner)
    contained_after = _is_branch_contained(record.branch, canonical_branch, repo_path, runner)

    combined_output = _join_output(merge_result.stdout, merge_result.stderr)
    conflict_paths = _extract_conflict_paths(combined_output)

    action: BranchAction
    error_detail: str | None = None
    readiness_impact = "none"
    ready = head_on_canonical_after and contained_after and merge_result.returncode == 0
    if merge_result.returncode == 0:
        action = "merge-completed"
        summary = f"merge succeeded; verification branch={head_after}; contained={contained_after}"
    elif conflict_paths or "CONFLICT" in combined_output:
        action = "merge-conflict"
        ready = False
        error_detail = combined_output or "merge conflict"
        readiness_impact = f"local merge conflict unresolved for {record.branch}"
        summary = f"merge reported conflicts; verification branch={head_after}; contained={contained_after}"
    else:
        action = "merge-failed"
        ready = False
        error_detail = combined_output or f"git merge exited with status {merge_result.returncode}"
        readiness_impact = f"merge command failed for {record.branch}: {error_detail}"
        summary = f"merge failed; verification branch={head_after}; contained={contained_after}"

    if not head_on_canonical_after:
        ready = False
        drift_message = f"final HEAD drifted from canonical branch {canonical_branch}"
        error_detail = drift_message if error_detail is None else f"{error_detail}; {drift_message}"
        readiness_impact = drift_message

    merge_record = MergeExecutionRecord(
        branch=record.branch,
        canonical_branch=canonical_branch,
        checkout_command=checkout_command,
        merge_command=merge_command,
        verification_command=verification_command,
        action=action,
        command_outcome_summary=summary,
        head_before=head_before,
        head_after=head_after,
        head_on_canonical_after=head_on_canonical_after,
        conflict_paths=conflict_paths,
        error_detail=error_detail,
    )
    return BranchRemediationResult(
        branch=record.branch,
        canonical_branch=canonical_branch,
        recommended_decision=record.recommended_decision,
        executed_decision=record.recommended_decision,
        executed_action=action,
        merge_record=merge_record,
        ready_for_downstream_validation=ready,
        readiness_impact=readiness_impact if not ready else "none",
    )


def _build_canonical_switch_result(
    record: BranchAuditRecord,
    *,
    canonical_branch: str,
    repo_path: Path,
    runner: GitCommandRunner,
) -> BranchRemediationResult:
    head_before = _git_stdout(["git", "rev-parse", "--short", "HEAD"], repo_path, runner)
    head_after, head_on_canonical_after = _verify_post_action_state(record.branch, canonical_branch, repo_path, runner)
    ready = head_on_canonical_after
    impact = "none" if ready else f"final HEAD drifted from canonical branch {canonical_branch}"
    merge_record = MergeExecutionRecord(
        branch=record.branch,
        canonical_branch=canonical_branch,
        checkout_command=f"git checkout {canonical_branch}",
        merge_command=None,
        verification_command=f"git merge-base --is-ancestor {record.branch} {canonical_branch}",
        action="canonical-switch-completed",
        command_outcome_summary=f"canonical branch switched to {canonical_branch}; verification branch={head_after}",
        head_before=head_before,
        head_after=head_after,
        head_on_canonical_after=head_on_canonical_after,
        conflict_paths=[],
        error_detail=None if ready else impact,
    )
    return BranchRemediationResult(
        branch=record.branch,
        canonical_branch=canonical_branch,
        recommended_decision=record.recommended_decision,
        executed_decision="contained-obsolete",
        executed_action="canonical-switch-completed",
        merge_record=merge_record,
        ready_for_downstream_validation=ready,
        readiness_impact=impact,
    )


def _build_checkout_failure_result(
    record: BranchAuditRecord,
    canonical_branch: str,
    initial_head: str,
    checkout_error: str,
    *,
    switch_requested: bool,
) -> BranchRemediationResult:
    action: BranchAction = "canonical-switch-failed" if switch_requested else "checkout-failed"
    readiness_impact = (
        f"canonical branch switch failed for {canonical_branch}: {checkout_error}"
        if switch_requested
        else f"canonical branch checkout failed for {canonical_branch}: {checkout_error}"
    )
    merge_record = MergeExecutionRecord(
        branch=record.branch,
        canonical_branch=canonical_branch,
        checkout_command=f"git checkout {canonical_branch}",
        merge_command=None,
        verification_command=f"git merge-base --is-ancestor {record.branch} {canonical_branch}",
        action=action,
        command_outcome_summary=readiness_impact,
        head_before=initial_head,
        head_after=initial_head,
        head_on_canonical_after=False,
        conflict_paths=[],
        error_detail=checkout_error,
    )
    return BranchRemediationResult(
        branch=record.branch,
        canonical_branch=canonical_branch,
        recommended_decision=record.recommended_decision,
        executed_decision=record.recommended_decision,
        executed_action=action,
        merge_record=merge_record,
        ready_for_downstream_validation=False,
        readiness_impact=readiness_impact,
    )


def _ensure_canonical_checkout(
    *,
    current_head: str,
    canonical_branch: str,
    repo_path: Path,
    runner: GitCommandRunner,
    switch_requested: bool,
) -> str | None:
    if current_head == canonical_branch:
        return None

    checkout_result = runner(["git", "checkout", canonical_branch], repo_path)
    if checkout_result.returncode == 0:
        return None

    failure_label = "canonical switch" if switch_requested else "canonical checkout"
    detail = _join_output(checkout_result.stdout, checkout_result.stderr)
    return detail or f"{failure_label} exited with status {checkout_result.returncode}"


def _restore_final_canonical_checkout(
    *,
    canonical_branch: str,
    repo_path: Path,
    runner: GitCommandRunner,
) -> None:
    current_head = _git_stdout(["git", "branch", "--show-current"], repo_path, runner)
    checkout_error = _ensure_canonical_checkout(
        current_head=current_head,
        canonical_branch=canonical_branch,
        repo_path=repo_path,
        runner=runner,
        switch_requested=False,
    )
    if checkout_error is not None:
        raise RuntimeError(f"failed to restore canonical branch {canonical_branch}: {checkout_error}")


def _verify_post_action_state(branch: str, canonical_branch: str, repo_path: Path, runner: GitCommandRunner) -> tuple[str, bool]:
    current_branch = _git_stdout(["git", "branch", "--show-current"], repo_path, runner)
    return current_branch, current_branch == canonical_branch


def _is_branch_contained(branch: str, canonical_branch: str, repo_path: Path, runner: GitCommandRunner) -> bool:
    result = runner(["git", "merge-base", "--is-ancestor", branch, canonical_branch], repo_path)
    _raise_for_unexpected_returncode(result, allowed_returncodes={0, 1})
    return result.returncode == 0


def _git_stdout(command: Sequence[str], repo_path: Path, runner: GitCommandRunner) -> str:
    result = runner(command, repo_path)
    _raise_for_unexpected_returncode(result, allowed_returncodes={0})
    return result.stdout.strip()


def _extract_conflict_paths(output: str) -> list[str]:
    conflict_paths: list[str] = []
    for line in output.splitlines():
        if "CONFLICT" not in line or " in " not in line:
            continue
        conflict_paths.append(line.rsplit(" in ", 1)[1].strip())
    return conflict_paths


def _join_output(stdout: str, stderr: str) -> str:
    pieces = [piece.strip() for piece in (stdout, stderr) if piece and piece.strip()]
    return " | ".join(pieces)


def _run_git_command(command: Sequence[str], repo_path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(command),
        cwd=repo_path,
        text=True,
        capture_output=True,
        check=False,
    )


def _raise_for_unexpected_returncode(result: subprocess.CompletedProcess[str], *, allowed_returncodes: set[int]) -> None:
    if result.returncode not in allowed_returncodes:
        raise RuntimeError(
            f"git command failed with return code {result.returncode}: stdout={result.stdout!r} stderr={result.stderr!r}"
        )


__all__ = [
    "REQUIRED_BRANCHES",
    "determine_final_canonical_branch",
    "execute_branch_remediation",
    "load_branch_audit_artifact",
    "remediation_ready_for_downstream_validation",
    "run_branch_remediation_from_artifact",
    "write_branch_remediation_artifact",
]
