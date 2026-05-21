from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.models.change_control import (
    GitDelivery,
    GitDeliveryRollback,
    LocalCheckRun,
    PatchApplication,
    PatchProposal,
    PatchReview,
    RemotePullRequest,
)
from app.models.execution_runtime import ExecutionArtifact
from app.models.project import Project
from app.services.artifact_storage_service import ArtifactStorageService, StoredArtifact
from app.services.git_remote_guard_service import GitRemoteGuard
from app.services.patch_diff_service import ProjectPathGuard
from app.services.remote_pr_credential_service import RemotePrCredentialService
from app.services.remote_pr_provider_service import (
    REMOTE_VALIDATION_SCOPE,
    GitHubRemotePrProvider,
    RemoteProviderBranchInspectionResult,
    RemoteProviderPrCreationResult,
    RemoteProviderPrMergeResult,
    RemoteProviderPrStatusResult,
    RemoteProviderValidationResult,
)
from app.services.task_context_service import TaskContextService, calculate_context_snapshot_hash


GIT_DELIVERY_POLICY_VERSION = "git-delivery-policy-v1"
REMOTE_PR_READINESS_SCOPE = "local_preflight_only"
REMOTE_PR_READINESS_WARNING = (
    "Remote PR readiness validates local prerequisites and credential configuration only; "
    "it does not validate remote token permissions, does not call remote providers, "
    "does not push, and does not create a PR."
)
BRANCH_RE = re.compile(r"^[A-Za-z0-9._/-]+$")
GIT_OUTPUT_LIMIT_BYTES = 65536
REMOTE_PR_VALIDATION_MAX_AGE_SECONDS = 30 * 60
REMOTE_PR_PUSH_CONFIRMATION_PREFIX = "push remote-pr"
REMOTE_PR_CREATE_CONFIRMATION_PREFIX = "create remote-pr"
REMOTE_PR_MANUAL_RESOLUTION_CONFIRMATION_PREFIX = "resolve remote-pr-cleanup"
REMOTE_PR_MERGE_GOVERNANCE_POLICY_VERSION = "remote-pr-merge-governance-beta-v1"
REMOTE_PR_MERGE_CONFIRMATION_PREFIX = "merge remote-pr"
REMOTE_PR_ALLOWED_MERGE_METHODS = {"squash"}
REMOTE_PR_DEFAULT_MERGE_METHOD = "squash"
CONTROLLED_PUSH_TIMEOUT_SECONDS = 30


@dataclass(frozen=True)
class GitDeliveryView:
    delivery: GitDelivery
    current_context_hash: str
    effective_stale: bool


@dataclass(frozen=True)
class GitDeliveryRollbackView:
    rollback: GitDeliveryRollback
    rollback_artifact: ExecutionArtifact | None
    current_context_hash: str
    effective_stale: bool


@dataclass(frozen=True)
class RemotePrReadinessView:
    delivery: GitDelivery
    current_context_hash: str
    effective_stale: bool
    credential_present: bool
    credential_configured: bool
    credential_validated_remotely: bool
    remote_permission_validated: bool
    readiness_scope: str
    warning: str
    credential_provider_name: str | None
    credential_masked_identifier: str | None
    remote_name: str
    remote_url_sanitized: str | None
    source_branch: str
    target_branch: str | None
    target_branch_validated_remotely: bool
    source_branch_conflict_checked: bool
    remote_validation_scope: str | None
    remote_validation_status: str
    remote_validation_checked_at: datetime | None
    remote_validation_warnings: list[str]
    remote_validation_blockers: list[str]
    calls_remote: bool
    mutates_remote: bool
    uses_shell: bool
    ready: bool
    blockers: list[str]
    checks: dict


@dataclass(frozen=True)
class RemotePullRequestView:
    remote_pr: RemotePullRequest
    push_artifact: ExecutionArtifact | None
    current_context_hash: str
    effective_stale: bool
    pr_body_artifact: ExecutionArtifact | None = None


@dataclass(frozen=True)
class RemotePrMergeReadinessView:
    remote_pr: RemotePullRequest
    policy_version: str
    status: str
    merge_enabled: bool
    merge_action_available: bool
    deploy_enabled: bool
    blockers: list[str]
    warnings: list[str]
    checks: dict
    required_checks: list[str]
    required_reviews: list[str]
    latest_remote_status_snapshot: dict | None
    expected_head_sha: str | None
    source_branch: str | None
    target_branch: str | None
    allowed_merge_methods: list[str]
    default_merge_method: str
    confirmation_required: bool
    confirmation_phrase: str | None


@dataclass(frozen=True)
class RemotePrMergeView:
    remote_pr: RemotePullRequest
    policy_version: str
    blockers: list[str]
    warnings: list[str]
    merge_artifact: ExecutionArtifact | None


@dataclass(frozen=True)
class ControlledPushProcessResult:
    returncode: int
    stdout: str
    stderr: str


class GitDeliveryService:
    def __init__(
        self,
        *,
        task_context_service: TaskContextService | None = None,
        path_guard: ProjectPathGuard | None = None,
        artifact_storage_service: ArtifactStorageService | None = None,
        remote_guard: GitRemoteGuard | None = None,
        credential_service: RemotePrCredentialService | None = None,
        remote_provider: GitHubRemotePrProvider | None = None,
    ):
        self.task_context_service = task_context_service or TaskContextService()
        self.path_guard = path_guard or ProjectPathGuard()
        self.artifact_storage_service = artifact_storage_service or ArtifactStorageService()
        self.remote_guard = remote_guard or GitRemoteGuard()
        self.credential_service = credential_service or RemotePrCredentialService()
        self.remote_provider = remote_provider or GitHubRemotePrProvider()

    async def create_git_delivery(
        self,
        session: AsyncSession,
        application_id: UUID,
        *,
        approved_for_git: bool,
        branch_name: str | None,
        commit_message: str,
        run_local_tests: bool = False,
    ) -> GitDeliveryView:
        application = await self._get_application(session, application_id)
        proposal = await self._get_proposal(session, application.patch_proposal_id)
        project = await self._get_project(session, application.project_id)
        resolved_branch = branch_name or f"forgedesk/task-{str(application.task_id)[:8]}/{str(application.id)[:8]}"
        self._validate_branch_name(resolved_branch)

        if not approved_for_git:
            delivery = await self._persist_delivery(
                session,
                application=application,
                proposal=proposal,
                branch_name=resolved_branch,
                commit_message=commit_message,
                status="blocked",
                commit_sha=None,
                metadata={"blocked_reason": "approval_required"},
            )
            raise ConflictError(f"git delivery blocked: approval_required:{delivery.id}")
        if run_local_tests:
            delivery = await self._persist_delivery(
                session,
                application=application,
                proposal=proposal,
                branch_name=resolved_branch,
                commit_message=commit_message,
                status="blocked",
                commit_sha=None,
                metadata={"blocked_reason": "local_tests_not_enabled"},
            )
            raise ConflictError(f"git delivery blocked: local_tests_not_enabled:{delivery.id}")
        if application.status != "applied":
            delivery = await self._persist_delivery(
                session,
                application=application,
                proposal=proposal,
                branch_name=resolved_branch,
                commit_message=commit_message,
                status="blocked",
                commit_sha=None,
                metadata={"blocked_reason": "application_not_applied"},
            )
            raise ConflictError(f"git delivery blocked: application_not_applied:{delivery.id}")

        current_context_hash = await self._current_context_hash(session, application.task_id)
        if current_context_hash != application.context_hash:
            delivery = await self._persist_delivery(
                session,
                application=application,
                proposal=proposal,
                branch_name=resolved_branch,
                commit_message=commit_message,
                status="blocked",
                commit_sha=None,
                metadata={"blocked_reason": "context_stale"},
            )
            raise ConflictError(f"git delivery blocked: context_stale:{delivery.id}")

        repo_root = Path(project.host_path).expanduser().resolve()
        self._ensure_git_repo(repo_root)
        allowed_paths = [self.path_guard.validate_relative_path(path).as_posix() for path in application.changed_paths]
        for path in allowed_paths:
            self.path_guard.resolve_project_path(repo_root, path)
        configured_clean_filters = self._configured_clean_filters(repo_root, allowed_paths)
        if configured_clean_filters:
            delivery = await self._persist_delivery(
                session,
                application=application,
                proposal=proposal,
                branch_name=resolved_branch,
                commit_message=commit_message,
                status="blocked",
                commit_sha=None,
                metadata={
                    "blocked_reason": "git_clean_filters_configured",
                    "configured_clean_filters": configured_clean_filters,
                },
            )
            raise ConflictError(f"git delivery blocked: git_clean_filters_configured:{delivery.id}")
        dirty_paths = self._dirty_paths(repo_root)
        outside_scope = sorted(path for path in dirty_paths if path not in set(allowed_paths))
        if outside_scope:
            delivery = await self._persist_delivery(
                session,
                application=application,
                proposal=proposal,
                branch_name=resolved_branch,
                commit_message=commit_message,
                status="blocked",
                commit_sha=None,
                metadata={"blocked_reason": "dirty_paths_outside_scope", "outside_scope": outside_scope},
            )
            raise ConflictError(f"git delivery blocked: dirty_paths_outside_scope:{delivery.id}")

        try:
            operation_steps: list[dict] = []
            branch_created = False
            staged_paths: list[str] = []
            self._run_tracked_git(
                repo_root,
                "switch",
                "-c",
                resolved_branch,
                operation_steps=operation_steps,
                stage="create_branch",
                command_label="git switch -c <validated_branch>",
            )
            branch_created = True
            self._run_tracked_git(
                repo_root,
                "add",
                "--",
                *allowed_paths,
                operation_steps=operation_steps,
                stage="stage_paths",
                command_label="git add -- <allowed_paths>",
            )
            staged_paths = allowed_paths
            self._run_tracked_git(
                repo_root,
                "-c",
                "core.hooksPath=.git/forgedesk-disabled-hooks",
                "-c",
                "user.name=ForgeDesk",
                "-c",
                "user.email=forgedesk.local@example.invalid",
                "commit",
                "--no-verify",
                "-m",
                commit_message,
                operation_steps=operation_steps,
                stage="commit",
                command_label="git commit --no-verify -m <omitted>",
            )
            commit_sha = self._run_tracked_git(
                repo_root,
                "rev-parse",
                "HEAD",
                operation_steps=operation_steps,
                stage="resolve_commit_sha",
                command_label="git rev-parse HEAD",
            ).strip()
            status = "committed"
            metadata = {
                "policy_version": GIT_DELIVERY_POLICY_VERSION,
                "operation_steps": operation_steps,
                "branch_created": branch_created,
                "staged_paths": staged_paths,
                "manual_cleanup_required": False,
                "remote_pr_created": False,
                "remote_pr_blocked_reason": "credentials_not_provided",
                "local_tests": {"executed": False, "reason": "not_configured"},
                "pushed": False,
                "deploys": False,
            }
        except Exception as exc:
            commit_sha = None
            status = "failed"
            branch_created = locals().get("branch_created", False)
            staged_paths = locals().get("staged_paths", [])
            operation_steps = locals().get("operation_steps", [])
            manual_cleanup_required = bool(branch_created or staged_paths)
            metadata = {
                "policy_version": GIT_DELIVERY_POLICY_VERSION,
                "error": type(exc).__name__,
                "failure_stage": self._failed_stage(operation_steps),
                "operation_steps": operation_steps,
                "branch_created": branch_created,
                "branch_name": resolved_branch,
                "target_paths": allowed_paths,
                "staged_paths": staged_paths,
                "residual_branch_possible": branch_created,
                "residual_index_possible": bool(staged_paths),
                "cleanup_attempted": False,
                "cleanup_strategy": "manual_only_no_reset_checkout_clean",
                "manual_cleanup_required": manual_cleanup_required,
                "manual_cleanup_reason": (
                    "git_delivery_failed_after_partial_local_state" if manual_cleanup_required else None
                ),
                "pushed": False,
                "deploys": False,
            }

        delivery = await self._persist_delivery(
            session,
            application=application,
            proposal=proposal,
            branch_name=resolved_branch,
            commit_message=commit_message,
            status=status,
            commit_sha=commit_sha,
            metadata=metadata,
        )
        if status != "committed":
            raise ConflictError(f"git delivery failed: {delivery.id}")
        return await self.get_git_delivery(session, delivery.id)

    async def get_git_delivery(self, session: AsyncSession, delivery_id: UUID) -> GitDeliveryView:
        delivery = await session.get(GitDelivery, delivery_id)
        if delivery is None:
            raise NotFoundError(f"git delivery not found: {delivery_id}")
        current_context_hash = await self._current_context_hash(session, delivery.task_id)
        return GitDeliveryView(
            delivery=delivery,
            current_context_hash=current_context_hash,
            effective_stale=current_context_hash != delivery.context_hash,
        )

    async def rollback_git_delivery(
        self,
        session: AsyncSession,
        delivery_id: UUID,
        *,
        approved_for_rollback: bool,
        approved_by: str,
        source_metadata: dict | None = None,
    ) -> GitDeliveryRollbackView:
        delivery = await self._get_delivery(session, delivery_id)
        application = await self._get_application(session, delivery.patch_application_id)
        project = await self._get_project(session, delivery.project_id)

        if not approved_for_rollback:
            rollback = await self._persist_git_rollback(
                session,
                delivery=delivery,
                approved_by=approved_by,
                status="blocked",
                revert_commit_sha=None,
                artifact=None,
                metadata={"blocked_reason": "approval_required", "source_metadata_present": source_metadata is not None},
            )
            raise ConflictError(f"git delivery rollback blocked: approval_required:{rollback.id}")
        if delivery.status != "committed" or not delivery.commit_sha:
            rollback = await self._persist_git_rollback(
                session,
                delivery=delivery,
                approved_by=approved_by,
                status="blocked",
                revert_commit_sha=None,
                artifact=None,
                metadata={"blocked_reason": "delivery_not_committed", "source_metadata_present": source_metadata is not None},
            )
            raise ConflictError(f"git delivery rollback blocked: delivery_not_committed:{rollback.id}")
        existing_reverted = await self._existing_reverted_rollback_count(session, delivery.id)
        if existing_reverted:
            rollback = await self._persist_git_rollback(
                session,
                delivery=delivery,
                approved_by=approved_by,
                status="blocked",
                revert_commit_sha=None,
                artifact=None,
                metadata={"blocked_reason": "already_reverted", "source_metadata_present": source_metadata is not None},
            )
            raise ConflictError(f"git delivery rollback blocked: already_reverted:{rollback.id}")
        existing_inconsistent = await self._existing_inconsistent_rollback_count(session, delivery.id)
        if existing_inconsistent:
            rollback = await self._persist_git_rollback(
                session,
                delivery=delivery,
                approved_by=approved_by,
                status="blocked",
                revert_commit_sha=None,
                artifact=None,
                metadata={
                    "blocked_reason": "prior_rollback_manual_cleanup_required",
                    "source_metadata_present": source_metadata is not None,
                    "manual_cleanup_required": True,
                },
            )
            raise ConflictError(f"git delivery rollback blocked: prior_rollback_manual_cleanup_required:{rollback.id}")

        current_context_hash = await self._current_context_hash(session, delivery.task_id)
        if current_context_hash != delivery.context_hash:
            rollback = await self._persist_git_rollback(
                session,
                delivery=delivery,
                approved_by=approved_by,
                status="blocked",
                revert_commit_sha=None,
                artifact=None,
                metadata={"blocked_reason": "context_stale", "source_metadata_present": source_metadata is not None},
            )
            raise ConflictError(f"git delivery rollback blocked: context_stale:{rollback.id}")

        repo_root = Path(project.host_path).expanduser().resolve()
        self._ensure_git_repo(repo_root)
        branch = self._run_git(repo_root, "branch", "--show-current").strip()
        if branch != delivery.branch_name:
            rollback = await self._persist_git_rollback(
                session,
                delivery=delivery,
                approved_by=approved_by,
                status="blocked",
                revert_commit_sha=None,
                artifact=None,
                metadata={"blocked_reason": "branch_mismatch", "current_branch": branch},
            )
            raise ConflictError(f"git delivery rollback blocked: branch_mismatch:{rollback.id}")

        allowed_paths = [self.path_guard.validate_relative_path(path).as_posix() for path in delivery.changed_paths]
        for path in allowed_paths:
            self.path_guard.resolve_project_path(repo_root, path)
        dirty_paths = self._dirty_paths(repo_root)
        if dirty_paths:
            rollback = await self._persist_git_rollback(
                session,
                delivery=delivery,
                approved_by=approved_by,
                status="blocked",
                revert_commit_sha=None,
                artifact=None,
                metadata={"blocked_reason": "dirty_working_tree", "dirty_paths": sorted(dirty_paths)},
            )
            raise ConflictError(f"git delivery rollback blocked: dirty_working_tree:{rollback.id}")
        changed_paths_in_commit = self._commit_changed_paths(repo_root, delivery.commit_sha)
        if not changed_paths_in_commit.issubset(set(allowed_paths)):
            rollback = await self._persist_git_rollback(
                session,
                delivery=delivery,
                approved_by=approved_by,
                status="blocked",
                revert_commit_sha=None,
                artifact=None,
                metadata={
                    "blocked_reason": "commit_paths_outside_scope",
                    "commit_paths": sorted(changed_paths_in_commit),
                    "allowed_paths": allowed_paths,
                },
            )
            raise ConflictError(f"git delivery rollback blocked: commit_paths_outside_scope:{rollback.id}")

        operation_steps = []
        revert_started = False
        try:
            self._run_tracked_git(
                repo_root,
                "merge-base",
                "--is-ancestor",
                delivery.commit_sha,
                "HEAD",
                operation_steps=operation_steps,
                stage="verify_commit_ancestor",
                command_label="git merge-base --is-ancestor <commit> HEAD",
            )
            revert_started = True
            self._run_tracked_git(
                repo_root,
                "-c",
                "core.hooksPath=.git/forgedesk-disabled-hooks",
                "-c",
                "user.name=ForgeDesk",
                "-c",
                "user.email=forgedesk.local@example.invalid",
                "revert",
                "--no-edit",
                delivery.commit_sha,
                operation_steps=operation_steps,
                stage="revert_commit",
                command_label="git revert --no-edit <commit>",
            )
            revert_commit_sha = self._run_tracked_git(
                repo_root,
                "rev-parse",
                "HEAD",
                operation_steps=operation_steps,
                stage="resolve_revert_commit_sha",
                command_label="git rev-parse HEAD",
            ).strip()
            status = "reverted"
            report = {
                "status": status,
                "branch_name": delivery.branch_name,
                "original_commit_sha": delivery.commit_sha,
                "revert_commit_sha": revert_commit_sha,
                "changed_paths": sorted(changed_paths_in_commit),
                "operation_steps": operation_steps,
                "manual_cleanup_required": False,
                "policy_version": GIT_DELIVERY_POLICY_VERSION,
                "uses_shell": False,
                "pushes": False,
                "creates_remote_pr": False,
                "deploys": False,
            }
        except Exception as exc:
            abort_report = self._abort_revert(repo_root) if revert_started else {
                "revert_abort_attempted": False,
                "revert_abort_succeeded": None,
                "revert_abort_output_limited": False,
                "revert_abort_command": None,
            }
            revert_commit_sha = None
            status = "failed"
            manual_cleanup_required = bool(revert_started and not abort_report.get("revert_abort_succeeded"))
            report = {
                "status": status,
                "branch_name": delivery.branch_name,
                "original_commit_sha": delivery.commit_sha,
                "error": type(exc).__name__,
                "failure_stage": self._failed_stage(operation_steps),
                "operation_steps": operation_steps,
                **abort_report,
                "manual_cleanup_required": manual_cleanup_required,
                "manual_cleanup_reason": (
                    "git_revert_abort_failed_or_unavailable" if manual_cleanup_required else None
                ),
                "policy_version": GIT_DELIVERY_POLICY_VERSION,
                "uses_shell": False,
                "pushes": False,
                "creates_remote_pr": False,
                "deploys": False,
            }

        artifact = self._store_git_rollback_artifact(delivery, application, report)
        session.add(artifact)
        await session.flush()
        rollback = await self._persist_git_rollback(
            session,
            delivery=delivery,
            approved_by=approved_by,
            status=status,
            revert_commit_sha=revert_commit_sha,
            artifact=artifact,
            metadata={"source_metadata_present": source_metadata is not None, **report},
        )
        if status != "reverted":
            raise ConflictError(f"git delivery rollback failed: {rollback.id}")
        return await self.get_git_delivery_rollback(session, rollback.id)

    async def get_git_delivery_rollback(
        self,
        session: AsyncSession,
        rollback_id: UUID,
    ) -> GitDeliveryRollbackView:
        rollback = await session.get(GitDeliveryRollback, rollback_id)
        if rollback is None:
            raise NotFoundError(f"git delivery rollback not found: {rollback_id}")
        artifact = await session.get(ExecutionArtifact, rollback.rollback_artifact_id) if rollback.rollback_artifact_id else None
        current_context_hash = await self._current_context_hash(session, rollback.task_id)
        return GitDeliveryRollbackView(
            rollback=rollback,
            rollback_artifact=artifact,
            current_context_hash=current_context_hash,
            effective_stale=current_context_hash != rollback.context_hash,
        )

    async def preview_remote_pr_readiness(
        self,
        session: AsyncSession,
        delivery_id: UUID,
        *,
        remote_name: str = "origin",
        target_branch: str | None = None,
    ) -> RemotePrReadinessView:
        delivery = await self._get_delivery(session, delivery_id)
        project = await self._get_project(session, delivery.project_id)
        application = await session.get(PatchApplication, delivery.patch_application_id)
        proposal = await session.get(PatchProposal, delivery.patch_proposal_id)
        current_context_hash = await self._current_context_hash(session, delivery.task_id)
        blockers = []
        if delivery.status != "committed":
            blockers.append("git_delivery_not_committed")
        if not delivery.commit_sha:
            blockers.append("commit_sha_missing")
        if current_context_hash != delivery.context_hash:
            blockers.append("context_stale")
        if (delivery.delivery_metadata or {}).get("manual_cleanup_required") is True:
            blockers.append("manual_cleanup_required")
        if await self._existing_inconsistent_rollback_count(session, delivery.id):
            blockers.append("rollback_manual_cleanup_required")
        if application is None or proposal is None:
            blockers.append("lineage_incomplete")
        elif application.status != "applied":
            blockers.append("application_not_applied")
        else:
            if application.patch_proposal_id != proposal.id:
                blockers.append("lineage_incomplete")
            if (
                application.task_id != delivery.task_id
                or application.project_id != delivery.project_id
                or proposal.task_id != delivery.task_id
                or proposal.project_id != delivery.project_id
            ):
                blockers.append("lineage_incomplete")
            delivery_paths = {path.replace("\\", "/") for path in delivery.changed_paths}
            application_paths = {path.replace("\\", "/") for path in application.changed_paths}
            if not delivery_paths.issubset(application_paths):
                blockers.append("changed_paths_exceed_application_scope")

        reviews = await self._reviews_for_proposal(session, delivery.patch_proposal_id)
        approved_reviews = [review for review in reviews if review.decision == "approved"]
        approved_review_count = len(approved_reviews)
        if approved_review_count < 1:
            blockers.append("approved_review_missing")
        elif not any(review.context_hash == current_context_hash for review in approved_reviews):
            blockers.append("approved_review_stale")

        check_runs = await self._checks_for_delivery(session, delivery.id)
        succeeded_check_count = len([check_run for check_run in check_runs if check_run.status == "succeeded"])
        current_succeeded_check_count = len(
            [
                check_run
                for check_run in check_runs
                if check_run.status == "succeeded" and check_run.context_hash == current_context_hash
            ]
        )
        failed_check_count = len([check_run for check_run in check_runs if check_run.status == "failed"])
        if not check_runs:
            blockers.append("local_checks_missing")
        elif current_succeeded_check_count < 1:
            if failed_check_count:
                blockers.append("local_checks_failed")
            else:
                blockers.append("local_checks_stale")

        guard_result = self.remote_guard.validate_remote_pr_inputs(
            project=project,
            delivery=delivery,
            remote_name=remote_name,
            target_branch=target_branch,
        )
        blockers.extend(guard_result.blockers)

        credential_snapshot = self.credential_service.snapshot()
        if not credential_snapshot.credential_configured:
            blockers.append("remote_pr_credentials_missing")
        latest_remote_pr = await self._latest_remote_pr_for_delivery(session, delivery.id)
        remote_validation_snapshot = (
            latest_remote_pr.remote_validation_snapshot
            if latest_remote_pr is not None and latest_remote_pr.remote_validation_snapshot
            else {}
        )

        return RemotePrReadinessView(
            delivery=delivery,
            current_context_hash=current_context_hash,
            effective_stale=current_context_hash != delivery.context_hash,
            credential_present=credential_snapshot.credential_present,
            credential_configured=credential_snapshot.credential_configured,
            credential_validated_remotely=bool(remote_validation_snapshot.get("credential_validated_remotely")),
            remote_permission_validated=bool(remote_validation_snapshot.get("remote_permission_validated")),
            readiness_scope=REMOTE_PR_READINESS_SCOPE,
            warning=REMOTE_PR_READINESS_WARNING,
            credential_provider_name=credential_snapshot.provider_name,
            credential_masked_identifier=credential_snapshot.masked_identifier,
            remote_name=guard_result.remote_name,
            remote_url_sanitized=guard_result.remote_url_sanitized,
            source_branch=guard_result.source_branch,
            target_branch=guard_result.target_branch,
            target_branch_validated_remotely=bool(remote_validation_snapshot.get("target_branch_validated_remotely")),
            source_branch_conflict_checked=bool(remote_validation_snapshot.get("source_branch_conflict_checked")),
            remote_validation_scope=remote_validation_snapshot.get("remote_validation_scope"),
            remote_validation_status=remote_validation_snapshot.get("validation_status") or "not_checked",
            remote_validation_checked_at=latest_remote_pr.remote_validation_checked_at if latest_remote_pr else None,
            remote_validation_warnings=list(remote_validation_snapshot.get("warnings") or []),
            remote_validation_blockers=list(remote_validation_snapshot.get("blockers") or []),
            calls_remote=False,
            mutates_remote=False,
            uses_shell=False,
            ready=not blockers,
            blockers=sorted(set(blockers)),
            checks={
                "approved_review_count": approved_review_count,
                "succeeded_local_check_count": succeeded_check_count,
                "current_succeeded_local_check_count": current_succeeded_check_count,
                "failed_local_check_count": failed_check_count,
                "remote_action_executed": False,
                "calls_remote": False,
                "push_will_execute": False,
                "pr_will_be_created": False,
                "credential_validated_remotely": bool(remote_validation_snapshot.get("credential_validated_remotely")),
                "remote_permission_validated": bool(remote_validation_snapshot.get("remote_permission_validated")),
                "target_branch_validated_remotely": bool(
                    remote_validation_snapshot.get("target_branch_validated_remotely")
                ),
                "source_branch_conflict_checked": bool(remote_validation_snapshot.get("source_branch_conflict_checked")),
                "remote_validation_status": remote_validation_snapshot.get("validation_status") or "not_checked",
                "remote_validation_scope": remote_validation_snapshot.get("remote_validation_scope"),
                "remote_validation_calls_remote": bool(remote_validation_snapshot.get("calls_remote")),
                "mutates_remote": False,
                "readiness_scope": REMOTE_PR_READINESS_SCOPE,
                "guard": guard_result.checks,
            },
        )

    async def prepare_remote_pr(
        self,
        session: AsyncSession,
        delivery_id: UUID,
        *,
        remote_name: str = "origin",
        target_branch: str,
        source_metadata: dict | None = None,
    ) -> RemotePullRequestView:
        readiness = await self.preview_remote_pr_readiness(
            session,
            delivery_id,
            remote_name=remote_name,
            target_branch=target_branch,
        )
        delivery = readiness.delivery
        status = "ready_for_remote_creation" if readiness.ready else "blocked"
        remote_pr = RemotePullRequest(
            git_delivery_id=delivery.id,
            task_id=delivery.task_id,
            project_id=delivery.project_id,
            status=status,
            readiness_snapshot=self._remote_pr_readiness_snapshot(readiness),
            context_hash=readiness.current_context_hash,
            remote_name=readiness.remote_name,
            remote_url_sanitized=readiness.remote_url_sanitized,
            source_branch=readiness.source_branch,
            target_branch=readiness.target_branch,
            commit_sha=readiness.delivery.commit_sha,
            credential_provider_name=readiness.credential_provider_name,
            credential_masked_identifier=readiness.credential_masked_identifier,
            credential_configured=readiness.credential_configured,
            credential_validated_remotely=False,
            remote_permission_validated=False,
            target_branch_validated_remotely=False,
            source_branch_conflict_checked=False,
            remote_validation_scope=None,
            remote_validation_status="not_checked",
            remote_validation_snapshot=None,
            remote_validation_checked_at=None,
            push_performed=False,
            pushed_at=None,
            remote_branch=None,
            remote_commit_sha=None,
            push_status="not_pushed",
            remote_branch_residual=False,
            push_artifact_id=None,
            provider=readiness.credential_provider_name,
            pr_created=False,
            pr_created_at=None,
            pr_url=None,
            pr_number=None,
            remote_pr_id=None,
            pr_title=None,
            pr_body_artifact_id=None,
            pr_creation_status="not_started",
            pr_remote_state=None,
            pr_merged=False,
            pr_review_status=None,
            pr_checks_status=None,
            pr_status_snapshot=None,
            pr_status_checked_at=None,
            failure_stage="readiness" if not readiness.ready else None,
            failure_reason=",".join(readiness.blockers) if not readiness.ready else None,
            manual_cleanup_required=False,
            remote_pr_metadata={
                "policy_version": GIT_DELIVERY_POLICY_VERSION,
                "readiness_scope": REMOTE_PR_READINESS_SCOPE,
                "calls_remote": False,
                "uses_shell": False,
                "pushes": False,
                "creates_remote_pr": False,
                "deploys": False,
                "remote_creation_enabled": False,
                "source_metadata_present": source_metadata is not None,
                "mutates_remote": False,
            },
        )
        session.add(remote_pr)
        await session.commit()
        await session.refresh(remote_pr)
        return RemotePullRequestView(
            remote_pr=remote_pr,
            push_artifact=None,
            current_context_hash=readiness.current_context_hash,
            effective_stale=readiness.effective_stale,
        )

    async def validate_remote_pr_read_only(
        self,
        session: AsyncSession,
        delivery_id: UUID,
        *,
        remote_name: str = "origin",
        target_branch: str,
        source_metadata: dict | None = None,
    ) -> RemotePullRequestView:
        readiness = await self.preview_remote_pr_readiness(
            session,
            delivery_id,
            remote_name=remote_name,
            target_branch=target_branch,
        )
        delivery = readiness.delivery
        credential = self.credential_service.resolve()
        local_blockers = list(readiness.blockers)
        if credential is None:
            remote_validation = self._remote_validation_not_called(
                provider=readiness.credential_provider_name,
                repository=None,
                status="blocked",
                blockers=["remote_pr_credentials_missing"],
                failure_stage="credential_configuration",
                failure_reason="remote credential is not configured",
            )
        elif local_blockers:
            remote_validation = self._remote_validation_not_called(
                provider=readiness.credential_provider_name,
                repository=None,
                status="blocked",
                blockers=local_blockers,
                failure_stage="local_preflight",
                failure_reason="local preflight blockers prevent remote validation",
            )
        else:
            remote_validation = await self.remote_provider.validate_read_only(
                remote_url_sanitized=readiness.remote_url_sanitized,
                target_branch=readiness.target_branch,
                source_branch=readiness.source_branch,
                credential_value=credential.secret_value,
            )

        remote_pr = await self._latest_remote_pr_for_delivery(session, delivery.id)
        if remote_pr is None:
            remote_pr = RemotePullRequest(
                git_delivery_id=delivery.id,
                task_id=delivery.task_id,
                project_id=delivery.project_id,
                status="draft",
                readiness_snapshot=self._remote_pr_readiness_snapshot(readiness),
                context_hash=readiness.current_context_hash,
                remote_name=readiness.remote_name,
                remote_url_sanitized=readiness.remote_url_sanitized,
                source_branch=readiness.source_branch,
                target_branch=readiness.target_branch,
                commit_sha=delivery.commit_sha,
                credential_provider_name=readiness.credential_provider_name,
                credential_masked_identifier=readiness.credential_masked_identifier,
                credential_configured=readiness.credential_configured,
                credential_validated_remotely=False,
                remote_permission_validated=False,
                push_performed=False,
                pushed_at=None,
                remote_branch=None,
                remote_commit_sha=None,
                push_status="not_pushed",
                remote_branch_residual=False,
                push_artifact_id=None,
                provider=readiness.credential_provider_name,
                pr_created=False,
                pr_created_at=None,
                pr_url=None,
                pr_number=None,
                remote_pr_id=None,
                pr_title=None,
                pr_body_artifact_id=None,
                pr_creation_status="not_started",
                pr_remote_state=None,
                pr_merged=False,
                pr_review_status=None,
                pr_checks_status=None,
                pr_status_snapshot=None,
                pr_status_checked_at=None,
                failure_stage=None,
                failure_reason=None,
                manual_cleanup_required=False,
                remote_pr_metadata={},
            )
            session.add(remote_pr)

        self._apply_remote_validation(
            remote_pr,
            readiness=readiness,
            remote_validation=remote_validation,
            credential_secret=credential.secret_value if credential is not None else None,
            source_metadata_present=source_metadata is not None,
        )
        await session.commit()
        await session.refresh(remote_pr)
        return RemotePullRequestView(
            remote_pr=remote_pr,
            push_artifact=None,
            current_context_hash=readiness.current_context_hash,
            effective_stale=readiness.effective_stale,
        )

    async def push_remote_pr(
        self,
        session: AsyncSession,
        remote_pr_id: UUID,
        *,
        confirm_remote_mutation: bool,
        payload_remote_pr_id: UUID,
        git_delivery_id: UUID,
        expected_commit_sha: str,
        expected_source_branch: str,
        expected_target_branch: str,
        expected_remote_name: str,
        confirmation_phrase: str,
        source_metadata: dict | None = None,
    ) -> RemotePullRequestView:
        remote_pr = await self._get_remote_pr(session, remote_pr_id)
        delivery = await self._get_delivery(session, remote_pr.git_delivery_id)
        project = await self._get_project(session, delivery.project_id)
        application = await self._get_application(session, delivery.patch_application_id)
        credential = self.credential_service.resolve()
        readiness = await self.preview_remote_pr_readiness(
            session,
            delivery.id,
            remote_name=remote_pr.remote_name,
            target_branch=remote_pr.target_branch,
        )
        current_context_hash = readiness.current_context_hash

        blockers = self._controlled_push_blockers(
            remote_pr=remote_pr,
            delivery=delivery,
            readiness=readiness,
            confirm_remote_mutation=confirm_remote_mutation,
            payload_remote_pr_id=payload_remote_pr_id,
            git_delivery_id=git_delivery_id,
            expected_commit_sha=expected_commit_sha,
            expected_source_branch=expected_source_branch,
            expected_target_branch=expected_target_branch,
            expected_remote_name=expected_remote_name,
            confirmation_phrase=confirmation_phrase,
            credential_present=credential is not None,
        )

        repo_root = Path(project.host_path).expanduser().resolve()
        if not blockers:
            dirty_paths = self._dirty_paths(repo_root)
            if dirty_paths:
                blockers.append("dirty_working_tree")

        if blockers:
            self._apply_remote_pr_push_result(
                remote_pr,
                push_report={
                    "push_status": "push_blocked",
                    "push_performed": False,
                    "remote_branch": None,
                    "remote_commit_sha": None,
                    "remote_branch_residual": False,
                    "manual_cleanup_required": False,
                    "failure_stage": "push_preflight",
                    "failure_reason": ",".join(sorted(set(blockers))),
                    "blockers": sorted(set(blockers)),
                    "calls_remote": False,
                    "remote_mutation_attempted": False,
                    "source_metadata_present": source_metadata is not None,
                },
                credential_secret=credential.secret_value if credential is not None else None,
                push_artifact=None,
            )
            await session.commit()
            await session.refresh(remote_pr)
            return RemotePullRequestView(
                remote_pr=remote_pr,
                push_artifact=None,
                current_context_hash=current_context_hash,
                effective_stale=current_context_hash != remote_pr.context_hash,
            )

        remote_pr.status = "push_in_progress"
        remote_pr.push_status = "push_in_progress"
        remote_pr.failure_stage = None
        remote_pr.failure_reason = None
        remote_pr.remote_pr_metadata = {
            **(remote_pr.remote_pr_metadata or {}),
            "policy_version": GIT_DELIVERY_POLICY_VERSION,
            "controlled_push_policy_version": "remote-pr-controlled-push-v1",
            "mutates_remote": True,
            "uses_shell": False,
            "pushes": False,
            "creates_remote_pr": False,
            "deploys": False,
            "remote_mutation_attempted": False,
            "source_metadata_present": source_metadata is not None,
        }
        remote_pr.updated_at = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(remote_pr)

        push_report = self._run_controlled_git_push(
            repo_root,
            remote_name=remote_pr.remote_name,
            source_branch=remote_pr.source_branch,
            commit_sha=remote_pr.commit_sha or "",
            credential_secret=credential.secret_value if credential is not None else None,
        )
        push_report["source_metadata_present"] = source_metadata is not None

        push_artifact = None
        try:
            push_artifact = self._store_remote_pr_push_artifact(
                remote_pr=remote_pr,
                application=application,
                report=push_report,
                credential_secret=credential.secret_value if credential is not None else None,
            )
            session.add(push_artifact)
            await session.flush()
            self._apply_remote_pr_push_result(
                remote_pr,
                push_report=push_report,
                credential_secret=credential.secret_value if credential is not None else None,
                push_artifact=push_artifact,
            )
            await session.commit()
        except Exception as exc:
            failure_report = {
                **push_report,
                "push_status": "push_uncertain",
                "failure_stage": "local_persistence_after_push",
                "failure_reason": self._sanitize_text(str(exc), credential.secret_value if credential is not None else None),
                "manual_cleanup_required": True,
                "remote_branch_residual": True,
            }
            self._apply_remote_pr_push_result(
                remote_pr,
                push_report=failure_report,
                credential_secret=credential.secret_value if credential is not None else None,
                push_artifact=push_artifact,
            )
            await session.commit()

        await session.refresh(remote_pr)
        if remote_pr.push_artifact_id is not None and push_artifact is None:
            push_artifact = await session.get(ExecutionArtifact, remote_pr.push_artifact_id)
        elif push_artifact is not None:
            await session.refresh(push_artifact)
        return RemotePullRequestView(
            remote_pr=remote_pr,
            push_artifact=push_artifact,
            current_context_hash=current_context_hash,
            effective_stale=current_context_hash != remote_pr.context_hash,
        )

    async def create_remote_pr(
        self,
        session: AsyncSession,
        remote_pr_id: UUID,
        *,
        confirm_remote_pr_creation: bool,
        payload_remote_pr_id: UUID,
        git_delivery_id: UUID,
        expected_remote_branch: str,
        expected_remote_commit_sha: str,
        expected_target_branch: str,
        expected_provider: str,
        title: str,
        body: str,
        confirmation_phrase: str,
        source_metadata: dict | None = None,
    ) -> RemotePullRequestView:
        remote_pr = await self._get_remote_pr(session, remote_pr_id)
        delivery = await self._get_delivery(session, remote_pr.git_delivery_id)
        application = await self._get_application(session, delivery.patch_application_id)
        credential = self.credential_service.resolve()
        readiness = await self.preview_remote_pr_readiness(
            session,
            delivery.id,
            remote_name=remote_pr.remote_name,
            target_branch=remote_pr.target_branch,
        )
        current_context_hash = readiness.current_context_hash

        blockers = self._remote_pr_creation_blockers(
            remote_pr=remote_pr,
            delivery=delivery,
            readiness=readiness,
            confirm_remote_pr_creation=confirm_remote_pr_creation,
            payload_remote_pr_id=payload_remote_pr_id,
            git_delivery_id=git_delivery_id,
            expected_remote_branch=expected_remote_branch,
            expected_remote_commit_sha=expected_remote_commit_sha,
            expected_target_branch=expected_target_branch,
            expected_provider=expected_provider,
            title=title,
            body=body,
            confirmation_phrase=confirmation_phrase,
            credential_present=credential is not None,
        )

        credential_secret = credential.secret_value if credential is not None else None
        if blockers:
            creation_report = {
                "policy_version": GIT_DELIVERY_POLICY_VERSION,
                "remote_pr_creation_policy_version": "remote-pr-creation-v1",
                "creation_status": "blocked",
                "pr_created": False,
                "provider": expected_provider,
                "blockers": sorted(set(blockers)),
                "failure_stage": "pr_creation_preflight",
                "failure_reason": ",".join(sorted(set(blockers))),
                "calls_remote": False,
                "mutates_remote": True,
                "uses_shell": False,
                "uses_cli": False,
                "pushes": False,
                "creates_remote_pr": False,
                "deploys": False,
                "remote_mutation_attempted": False,
                "source_metadata_present": source_metadata is not None,
            }
            artifact = self._store_remote_pr_creation_artifact(
                remote_pr=remote_pr,
                application=application,
                title=title,
                body=body,
                report=creation_report,
                credential_secret=credential_secret,
            )
            session.add(artifact)
            await session.flush()
            self._apply_remote_pr_creation_result(
                remote_pr,
                creation_report=creation_report,
                title=title,
                credential_secret=credential_secret,
                pr_body_artifact=artifact,
            )
            await session.commit()
            await session.refresh(remote_pr)
            await session.refresh(artifact)
            return RemotePullRequestView(
                remote_pr=remote_pr,
                push_artifact=await session.get(ExecutionArtifact, remote_pr.push_artifact_id)
                if remote_pr.push_artifact_id
                else None,
                current_context_hash=current_context_hash,
                effective_stale=current_context_hash != remote_pr.context_hash,
                pr_body_artifact=artifact,
            )

        remote_pr.status = "pr_creation_in_progress"
        remote_pr.pr_creation_status = "in_progress"
        remote_pr.provider = expected_provider
        remote_pr.pr_title = title
        remote_pr.failure_stage = None
        remote_pr.failure_reason = None
        remote_pr.remote_pr_metadata = {
            **(remote_pr.remote_pr_metadata or {}),
            "policy_version": GIT_DELIVERY_POLICY_VERSION,
            "remote_pr_creation_policy_version": "remote-pr-creation-v1",
            "calls_remote": False,
            "mutates_remote": True,
            "uses_shell": False,
            "uses_cli": False,
            "pushes": False,
            "creates_remote_pr": False,
            "deploys": False,
            "remote_mutation_attempted": False,
            "source_metadata_present": source_metadata is not None,
        }
        remote_pr.updated_at = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(remote_pr)

        try:
            provider_result = await self.remote_provider.create_pull_request(
                remote_url_sanitized=remote_pr.remote_url_sanitized,
                source_branch=remote_pr.remote_branch or remote_pr.source_branch,
                target_branch=remote_pr.target_branch or "",
                expected_remote_commit_sha=remote_pr.remote_commit_sha or "",
                title=title,
                body=body,
                credential_value=credential.secret_value if credential is not None else "",
            )
        except Exception as exc:
            provider_result = self._remote_pr_creation_failed(
                provider=expected_provider,
                status="failed",
                blockers=["remote_provider_error"],
                failure_stage="remote_provider_call",
                failure_reason=str(exc),
            )

        creation_report = {
            "policy_version": GIT_DELIVERY_POLICY_VERSION,
            "remote_pr_creation_policy_version": "remote-pr-creation-v1",
            **provider_result.snapshot(),
            "title": title,
            "body_present": bool(body),
            "source_branch": remote_pr.remote_branch,
            "target_branch": remote_pr.target_branch,
            "expected_remote_commit_sha": remote_pr.remote_commit_sha,
            "uses_shell": False,
            "uses_cli": False,
            "pushes": False,
            "deploys": False,
            "source_metadata_present": source_metadata is not None,
        }
        pr_body_artifact = None
        try:
            pr_body_artifact = self._store_remote_pr_creation_artifact(
                remote_pr=remote_pr,
                application=application,
                title=title,
                body=body,
                report=creation_report,
                credential_secret=credential_secret,
            )
            session.add(pr_body_artifact)
            await session.flush()
            self._apply_remote_pr_creation_result(
                remote_pr,
                creation_report=creation_report,
                title=title,
                credential_secret=credential_secret,
                pr_body_artifact=pr_body_artifact,
            )
            await session.commit()
        except Exception as exc:
            uncertain_report = {
                **creation_report,
                "creation_status": "uncertain",
                "pr_created": bool(provider_result.pr_created),
                "pr_url": provider_result.pr_url,
                "pr_number": provider_result.pr_number,
                "remote_pr_id": provider_result.remote_pr_id,
                "failure_stage": "local_persistence_after_pr_creation",
                "failure_reason": self._sanitize_text(str(exc), credential_secret),
                "manual_cleanup_required": True,
                "remote_mutation_attempted": bool(provider_result.remote_mutation_attempted),
                "calls_remote": bool(provider_result.calls_remote),
                "mutates_remote": True,
            }
            self._apply_remote_pr_creation_result(
                remote_pr,
                creation_report=uncertain_report,
                title=title,
                credential_secret=credential_secret,
                pr_body_artifact=pr_body_artifact,
            )
            await session.commit()

        await session.refresh(remote_pr)
        push_artifact = await session.get(ExecutionArtifact, remote_pr.push_artifact_id) if remote_pr.push_artifact_id else None
        if remote_pr.pr_body_artifact_id is not None and pr_body_artifact is None:
            pr_body_artifact = await session.get(ExecutionArtifact, remote_pr.pr_body_artifact_id)
        elif pr_body_artifact is not None:
            await session.refresh(pr_body_artifact)
        return RemotePullRequestView(
            remote_pr=remote_pr,
            push_artifact=push_artifact,
            current_context_hash=current_context_hash,
            effective_stale=current_context_hash != remote_pr.context_hash,
            pr_body_artifact=pr_body_artifact,
        )

    async def refresh_remote_pr_status(
        self,
        session: AsyncSession,
        remote_pr_id: UUID,
        *,
        source_metadata: dict | None = None,
    ) -> RemotePullRequestView:
        remote_pr = await self._get_remote_pr(session, remote_pr_id)
        credential = self.credential_service.resolve()
        current_context_hash = await self._current_context_hash(session, remote_pr.task_id)
        push_artifact = await session.get(ExecutionArtifact, remote_pr.push_artifact_id) if remote_pr.push_artifact_id else None
        pr_body_artifact = (
            await session.get(ExecutionArtifact, remote_pr.pr_body_artifact_id)
            if remote_pr.pr_body_artifact_id
            else None
        )
        blockers = self._remote_pr_status_refresh_blockers(remote_pr, credential_present=credential is not None)
        credential_secret = credential.secret_value if credential is not None else None

        if blockers:
            status_report = {
                "policy_version": GIT_DELIVERY_POLICY_VERSION,
                "remote_pr_status_sync_policy_version": "remote-pr-status-sync-v1",
                "refresh_status": "blocked",
                "blockers": sorted(set(blockers)),
                "failure_stage": "pr_status_refresh_preflight",
                "failure_reason": ",".join(sorted(set(blockers))),
                "calls_remote": False,
                "mutates_remote": False,
                "uses_shell": False,
                "uses_cli": False,
                "pushes": False,
                "creates_remote_pr": False,
                "deploys": False,
                "source_metadata_present": source_metadata is not None,
            }
            self._apply_remote_pr_status_result(
                remote_pr,
                status_report=status_report,
                credential_secret=credential_secret,
            )
            await session.commit()
            await session.refresh(remote_pr)
            return RemotePullRequestView(
                remote_pr=remote_pr,
                push_artifact=push_artifact,
                current_context_hash=current_context_hash,
                effective_stale=current_context_hash != remote_pr.context_hash,
                pr_body_artifact=pr_body_artifact,
            )

        try:
            provider_result = await self.remote_provider.refresh_pull_request_status(
                remote_url_sanitized=remote_pr.remote_url_sanitized,
                pr_number=remote_pr.pr_number or 0,
                remote_pr_id=remote_pr.remote_pr_id,
                expected_remote_commit_sha=remote_pr.remote_commit_sha or "",
                credential_value=credential.secret_value if credential is not None else "",
            )
        except Exception as exc:
            provider_result = self._remote_pr_status_refresh_failed(
                provider=remote_pr.provider,
                blockers=["remote_provider_error"],
                failure_stage="remote_provider_call",
                failure_reason=str(exc),
            )

        status_report = {
            "policy_version": GIT_DELIVERY_POLICY_VERSION,
            "remote_pr_status_sync_policy_version": "remote-pr-status-sync-v1",
            **provider_result.snapshot(),
            "uses_shell": False,
            "uses_cli": False,
            "pushes": False,
            "creates_remote_pr": False,
            "deploys": False,
            "source_metadata_present": source_metadata is not None,
        }
        self._apply_remote_pr_status_result(
            remote_pr,
            status_report=status_report,
            credential_secret=credential_secret,
        )
        await session.commit()
        await session.refresh(remote_pr)
        return RemotePullRequestView(
            remote_pr=remote_pr,
            push_artifact=push_artifact,
            current_context_hash=current_context_hash,
            effective_stale=current_context_hash != remote_pr.context_hash,
            pr_body_artifact=pr_body_artifact,
        )

    async def reconcile_remote_pr(
        self,
        session: AsyncSession,
        remote_pr_id: UUID,
        *,
        source_metadata: dict | None = None,
    ) -> RemotePullRequestView:
        remote_pr = await self._get_remote_pr(session, remote_pr_id)
        credential = self.credential_service.resolve()
        current_context_hash = await self._current_context_hash(session, remote_pr.task_id)
        push_artifact = await session.get(ExecutionArtifact, remote_pr.push_artifact_id) if remote_pr.push_artifact_id else None
        pr_body_artifact = (
            await session.get(ExecutionArtifact, remote_pr.pr_body_artifact_id)
            if remote_pr.pr_body_artifact_id
            else None
        )
        credential_secret = credential.secret_value if credential is not None else None
        if credential is None:
            result = self._remote_branch_inspection_not_called(
                provider=remote_pr.provider or remote_pr.credential_provider_name,
                status="blocked",
                blockers=["remote_pr_credentials_missing"],
                failure_stage="remote_branch_reconciliation_preflight",
                failure_reason="remote_pr_credentials_missing",
            )
        else:
            try:
                result = await self.remote_provider.inspect_remote_branch(
                    remote_url_sanitized=remote_pr.remote_url_sanitized,
                    remote_branch=remote_pr.remote_branch or remote_pr.source_branch,
                    expected_remote_commit_sha=remote_pr.remote_commit_sha or remote_pr.commit_sha or "",
                    credential_value=credential.secret_value,
                )
            except Exception as exc:
                result = self._remote_branch_inspection_not_called(
                    provider=remote_pr.provider or remote_pr.credential_provider_name,
                    status="failed",
                    blockers=["remote_provider_error"],
                    failure_stage="remote_provider_call",
                    failure_reason=str(exc),
                )

        reconciliation_report = {
            "policy_version": GIT_DELIVERY_POLICY_VERSION,
            "remote_pr_reconciliation_policy_version": "remote-pr-reconciliation-v1",
            **result.snapshot(),
            "uses_shell": False,
            "uses_cli": False,
            "pushes": False,
            "creates_remote_pr": False,
            "deploys": False,
            "source_metadata_present": source_metadata is not None,
        }
        self._apply_remote_pr_reconciliation_result(
            remote_pr,
            reconciliation_report=reconciliation_report,
            credential_secret=credential_secret,
        )
        await session.commit()
        await session.refresh(remote_pr)
        return RemotePullRequestView(
            remote_pr=remote_pr,
            push_artifact=push_artifact,
            current_context_hash=current_context_hash,
            effective_stale=current_context_hash != remote_pr.context_hash,
            pr_body_artifact=pr_body_artifact,
        )

    async def resolve_remote_pr_manual_cleanup(
        self,
        session: AsyncSession,
        remote_pr_id: UUID,
        *,
        confirm_manual_resolution: bool,
        payload_remote_pr_id: UUID,
        resolution_note: str,
        resolved_by: str,
        confirmation_phrase: str,
        source_metadata: dict | None = None,
    ) -> RemotePullRequestView:
        remote_pr = await self._get_remote_pr(session, remote_pr_id)
        current_context_hash = await self._current_context_hash(session, remote_pr.task_id)
        push_artifact = await session.get(ExecutionArtifact, remote_pr.push_artifact_id) if remote_pr.push_artifact_id else None
        pr_body_artifact = (
            await session.get(ExecutionArtifact, remote_pr.pr_body_artifact_id)
            if remote_pr.pr_body_artifact_id
            else None
        )
        blockers = self._remote_pr_manual_cleanup_resolution_blockers(
            remote_pr,
            confirm_manual_resolution=confirm_manual_resolution,
            payload_remote_pr_id=payload_remote_pr_id,
            resolution_note=resolution_note,
            resolved_by=resolved_by,
            confirmation_phrase=confirmation_phrase,
        )
        if blockers:
            report = self._remote_pr_manual_cleanup_resolution_report(
                remote_pr=remote_pr,
                status="blocked",
                blockers=blockers,
                resolution_note_present=bool(resolution_note.strip()),
                resolved_by_present=bool(resolved_by.strip()),
                source_metadata_present=source_metadata is not None,
            )
            self._apply_remote_pr_reconciliation_result(
                remote_pr,
                reconciliation_report=report,
                credential_secret=None,
            )
            await session.commit()
            raise ConflictError(f"manual cleanup resolution blocked: {','.join(sorted(set(blockers)))}")

        report = self._remote_pr_manual_cleanup_resolution_report(
            remote_pr=remote_pr,
            status="manual_resolved",
            blockers=[],
            resolution_note_present=True,
            resolved_by_present=True,
            source_metadata_present=source_metadata is not None,
        )
        now = datetime.now(timezone.utc)
        self._apply_remote_pr_reconciliation_result(
            remote_pr,
            reconciliation_report=report,
            credential_secret=None,
        )
        remote_pr.manual_cleanup_required = False
        remote_pr.remote_branch_residual = False
        remote_pr.manual_resolution_note = resolution_note.strip()
        remote_pr.manual_resolved_by = resolved_by.strip()
        remote_pr.manual_resolved_at = now
        if remote_pr.push_performed and remote_pr.push_status == "pushed":
            remote_pr.status = "pushed"
        elif remote_pr.remote_validation_status == "validated":
            remote_pr.status = "remote_validated"
        else:
            remote_pr.status = "prepared"
        remote_pr.updated_at = now
        await session.commit()
        await session.refresh(remote_pr)
        return RemotePullRequestView(
            remote_pr=remote_pr,
            push_artifact=push_artifact,
            current_context_hash=current_context_hash,
            effective_stale=current_context_hash != remote_pr.context_hash,
            pr_body_artifact=pr_body_artifact,
        )

    async def get_remote_pr_merge_readiness(
        self,
        session: AsyncSession,
        remote_pr_id: UUID,
    ) -> RemotePrMergeReadinessView:
        remote_pr = await self._get_remote_pr(session, remote_pr_id)
        blockers, warnings, checks = await self._remote_pr_merge_readiness_checks(session, remote_pr)
        ready = not blockers
        merge_status = "merge_ready" if ready else "merge_not_ready"
        if remote_pr.merge_status != "merged":
            remote_pr.merge_status = merge_status
            await session.commit()
            await session.refresh(remote_pr)
        remote_status_snapshot = remote_pr.pr_status_snapshot
        expected_head_sha = remote_pr.remote_commit_sha or remote_pr.commit_sha
        confirmation_phrase = self._remote_pr_merge_confirmation_phrase(remote_pr, REMOTE_PR_DEFAULT_MERGE_METHOD)
        return RemotePrMergeReadinessView(
            remote_pr=remote_pr,
            policy_version=REMOTE_PR_MERGE_GOVERNANCE_POLICY_VERSION,
            status="merge_ready" if ready else "merge_not_ready",
            merge_enabled=ready,
            merge_action_available=ready,
            deploy_enabled=False,
            blockers=blockers,
            warnings=warnings,
            checks=checks,
            required_checks=["combined_status_success"],
            required_reviews=["approved_review"],
            latest_remote_status_snapshot=remote_status_snapshot,
            expected_head_sha=expected_head_sha,
            source_branch=remote_pr.source_branch,
            target_branch=remote_pr.target_branch,
            allowed_merge_methods=sorted(REMOTE_PR_ALLOWED_MERGE_METHODS),
            default_merge_method=REMOTE_PR_DEFAULT_MERGE_METHOD,
            confirmation_required=True,
            confirmation_phrase=confirmation_phrase if ready else None,
        )

    async def merge_remote_pr(
        self,
        session: AsyncSession,
        remote_pr_id: UUID,
        *,
        confirm_remote_merge: bool,
        expected_remote_pr_id: UUID,
        expected_pr_number: int,
        expected_source_branch: str,
        expected_target_branch: str,
        expected_head_sha: str,
        expected_merge_method: str,
        confirmation_phrase: str,
        source_metadata: dict | None = None,
    ) -> RemotePrMergeView:
        remote_pr = await self._get_remote_pr(session, remote_pr_id)
        readiness = await self.get_remote_pr_merge_readiness(session, remote_pr_id)
        credential = self.credential_service.resolve()
        blockers = list(readiness.blockers)
        blockers.extend(
            self._remote_pr_merge_confirmation_blockers(
                remote_pr,
                confirm_remote_merge=confirm_remote_merge,
                expected_remote_pr_id=expected_remote_pr_id,
                expected_pr_number=expected_pr_number,
                expected_source_branch=expected_source_branch,
                expected_target_branch=expected_target_branch,
                expected_head_sha=expected_head_sha,
                expected_merge_method=expected_merge_method,
                confirmation_phrase=confirmation_phrase,
                credential_present=credential is not None,
            )
        )
        if blockers:
            merge_report = self._remote_pr_merge_failed(
                provider=remote_pr.provider or remote_pr.credential_provider_name,
                status="merge_blocked",
                blockers=blockers,
                failure_stage="remote_merge_preflight",
                failure_reason=",".join(sorted(set(blockers))),
                expected_merge_method=expected_merge_method,
                remote_mutation_attempted=False,
            ).snapshot()
            self._apply_remote_pr_merge_result(
                remote_pr,
                merge_report=merge_report,
                credential_secret=credential.secret_value if credential is not None else None,
                merge_artifact=None,
                source_metadata_present=source_metadata is not None,
            )
            await session.commit()
            raise ConflictError(f"remote PR merge blocked: {','.join(sorted(set(blockers)))}")

        try:
            result = await self.remote_provider.merge_pull_request(
                remote_url_sanitized=remote_pr.remote_url_sanitized,
                pr_number=expected_pr_number,
                remote_pr_id=remote_pr.remote_pr_id,
                expected_head_sha=expected_head_sha,
                merge_method=expected_merge_method,
                credential_value=credential.secret_value,
            )
        except Exception as exc:
            result = self._remote_pr_merge_failed(
                provider=remote_pr.provider or remote_pr.credential_provider_name,
                status="merge_uncertain",
                blockers=["remote_provider_error"],
                failure_stage="remote_provider_call",
                failure_reason=str(exc),
                expected_merge_method=expected_merge_method,
                remote_mutation_attempted=True,
            )

        merge_report = result.snapshot()
        application = await self._application_for_delivery(session, remote_pr.git_delivery_id)
        merge_artifact = self._store_remote_pr_merge_artifact(
            remote_pr=remote_pr,
            application=application,
            report=merge_report,
            credential_secret=credential.secret_value,
        )
        session.add(merge_artifact)
        await session.flush()
        self._apply_remote_pr_merge_result(
            remote_pr,
            merge_report=merge_report,
            credential_secret=credential.secret_value,
            merge_artifact=merge_artifact,
            source_metadata_present=source_metadata is not None,
        )
        await session.commit()
        await session.refresh(remote_pr)
        await session.refresh(merge_artifact)
        if remote_pr.merge_status not in {"merged"}:
            raise ConflictError(f"remote PR merge failed: {remote_pr.failure_reason or remote_pr.merge_status}")
        return RemotePrMergeView(
            remote_pr=remote_pr,
            policy_version=REMOTE_PR_MERGE_GOVERNANCE_POLICY_VERSION,
            blockers=[],
            warnings=[],
            merge_artifact=merge_artifact,
        )

    def _controlled_push_blockers(
        self,
        *,
        remote_pr: RemotePullRequest,
        delivery: GitDelivery,
        readiness: RemotePrReadinessView,
        confirm_remote_mutation: bool,
        payload_remote_pr_id: UUID,
        git_delivery_id: UUID,
        expected_commit_sha: str,
        expected_source_branch: str,
        expected_target_branch: str,
        expected_remote_name: str,
        confirmation_phrase: str,
        credential_present: bool,
    ) -> list[str]:
        blockers = list(readiness.blockers)
        snapshot = remote_pr.remote_validation_snapshot or {}
        expected_phrase = self._controlled_push_confirmation_phrase(remote_pr)

        if not confirm_remote_mutation:
            blockers.append("confirm_remote_mutation_required")
        if payload_remote_pr_id != remote_pr.id:
            blockers.append("remote_pr_confirmation_mismatch")
        if git_delivery_id != remote_pr.git_delivery_id:
            blockers.append("git_delivery_confirmation_mismatch")
        if expected_commit_sha != (remote_pr.commit_sha or ""):
            blockers.append("commit_confirmation_mismatch")
        if expected_source_branch != remote_pr.source_branch:
            blockers.append("source_branch_confirmation_mismatch")
        if expected_target_branch != (remote_pr.target_branch or ""):
            blockers.append("target_branch_confirmation_mismatch")
        if expected_remote_name != remote_pr.remote_name:
            blockers.append("remote_name_confirmation_mismatch")
        if confirmation_phrase != expected_phrase:
            blockers.append("confirmation_phrase_mismatch")

        if remote_pr.status not in {"ready_for_remote_creation", "remote_validated", "push_ready", "push_blocked"}:
            blockers.append("remote_pr_not_prepared")
        if remote_pr.push_performed:
            blockers.append("remote_pr_already_pushed")
        if remote_pr.manual_cleanup_required:
            blockers.append("manual_cleanup_required")
        if remote_pr.git_delivery_id != delivery.id:
            blockers.append("remote_pr_delivery_mismatch")
        if remote_pr.task_id != delivery.task_id or remote_pr.project_id != delivery.project_id:
            blockers.append("remote_pr_lineage_mismatch")
        if remote_pr.commit_sha != delivery.commit_sha:
            blockers.append("remote_pr_commit_mismatch")
        if remote_pr.source_branch != delivery.branch_name:
            blockers.append("remote_pr_source_branch_mismatch")
        if remote_pr.context_hash != readiness.current_context_hash:
            blockers.append("remote_pr_context_stale")
        if remote_pr.remote_url_sanitized != readiness.remote_url_sanitized:
            blockers.append("remote_url_changed_since_validation")
        readiness_snapshot = remote_pr.readiness_snapshot or {}
        if readiness_snapshot.get("remote_name") != remote_pr.remote_name:
            blockers.append("remote_name_changed_since_validation")
        if readiness_snapshot.get("source_branch") != remote_pr.source_branch:
            blockers.append("source_branch_changed_since_validation")
        if readiness_snapshot.get("target_branch") != remote_pr.target_branch:
            blockers.append("target_branch_changed_since_validation")
        if readiness_snapshot.get("commit_sha") != remote_pr.commit_sha:
            blockers.append("commit_changed_since_validation")
        if not remote_pr.credential_validated_remotely:
            blockers.append("remote_credential_not_validated")
        if not remote_pr.remote_permission_validated:
            blockers.append("remote_permission_not_validated")
        if readiness_snapshot.get("remote_url_sanitized") != remote_pr.remote_url_sanitized:
            blockers.append("remote_url_changed_since_validation")

        if not credential_present:
            blockers.append("remote_pr_credentials_missing")
        if remote_pr.remote_validation_checked_at is None or remote_pr.remote_validation_snapshot is None:
            blockers.append("remote_validation_missing")
        elif self._remote_validation_is_stale(remote_pr.remote_validation_checked_at):
            blockers.append("remote_validation_stale")
        if remote_pr.remote_validation_status != "validated":
            blockers.append("remote_validation_not_validated")
        if remote_pr.remote_validation_scope != REMOTE_VALIDATION_SCOPE:
            blockers.append("remote_validation_scope_invalid")
        if not remote_pr.credential_validated_remotely:
            blockers.append("credential_not_validated_remotely")
        if not remote_pr.remote_permission_validated:
            permission_status = snapshot.get("remote_permission_status")
            if permission_status == "unknown_without_mutation":
                blockers.append("remote_permission_unknown_without_mutation")
            else:
                blockers.append("remote_permission_not_validated")
        if not remote_pr.target_branch_validated_remotely:
            blockers.append("target_branch_not_validated_remotely")
        if not remote_pr.source_branch_conflict_checked:
            blockers.append("source_branch_conflict_not_checked")
        elif snapshot.get("source_branch_exists") is True:
            blockers.append("source_branch_already_exists")
        elif snapshot.get("source_branch_exists") is not False:
            blockers.append("source_branch_conflict_unknown")

        if not self.remote_guard.is_safe_remote_name(remote_pr.remote_name):
            blockers.append("remote_name_unsafe")
        if not self.remote_guard.is_safe_branch_name(remote_pr.source_branch):
            blockers.append("source_branch_unsafe")
        if not remote_pr.target_branch or not self.remote_guard.is_safe_branch_name(remote_pr.target_branch):
            blockers.append("target_branch_unsafe")

        return sorted(set(blockers))

    def _controlled_push_confirmation_phrase(self, remote_pr: RemotePullRequest) -> str:
        return f"{REMOTE_PR_PUSH_CONFIRMATION_PREFIX} {remote_pr.id} commit {remote_pr.commit_sha}"

    def _remote_pr_creation_blockers(
        self,
        *,
        remote_pr: RemotePullRequest,
        delivery: GitDelivery,
        readiness: RemotePrReadinessView,
        confirm_remote_pr_creation: bool,
        payload_remote_pr_id: UUID,
        git_delivery_id: UUID,
        expected_remote_branch: str,
        expected_remote_commit_sha: str,
        expected_target_branch: str,
        expected_provider: str,
        title: str,
        body: str,
        confirmation_phrase: str,
        credential_present: bool,
    ) -> list[str]:
        blockers = list(readiness.blockers)
        snapshot = remote_pr.remote_validation_snapshot or {}
        expected_phrase = self._remote_pr_creation_confirmation_phrase(remote_pr)
        provider = remote_pr.provider or remote_pr.credential_provider_name

        if not confirm_remote_pr_creation:
            blockers.append("confirm_remote_pr_creation_required")
        if payload_remote_pr_id != remote_pr.id:
            blockers.append("remote_pr_confirmation_mismatch")
        if git_delivery_id != remote_pr.git_delivery_id:
            blockers.append("git_delivery_confirmation_mismatch")
        if expected_remote_branch != (remote_pr.remote_branch or ""):
            blockers.append("remote_branch_confirmation_mismatch")
        if expected_remote_commit_sha != (remote_pr.remote_commit_sha or ""):
            blockers.append("remote_commit_confirmation_mismatch")
        if expected_target_branch != (remote_pr.target_branch or ""):
            blockers.append("target_branch_confirmation_mismatch")
        if expected_provider != (provider or ""):
            blockers.append("provider_confirmation_mismatch")
        if confirmation_phrase != expected_phrase:
            blockers.append("confirmation_phrase_mismatch")
        if not title.strip():
            blockers.append("pr_title_required")
        if not body.strip():
            blockers.append("pr_body_required")

        if remote_pr.pr_created:
            blockers.append("remote_pr_already_created")
        if remote_pr.git_delivery_id != delivery.id:
            blockers.append("remote_pr_delivery_mismatch")
        if remote_pr.task_id != delivery.task_id or remote_pr.project_id != delivery.project_id:
            blockers.append("remote_pr_lineage_mismatch")
        if remote_pr.context_hash != readiness.current_context_hash:
            blockers.append("remote_pr_context_stale")
        if remote_pr.commit_sha != delivery.commit_sha:
            blockers.append("remote_pr_commit_mismatch")
        if remote_pr.source_branch != delivery.branch_name:
            blockers.append("remote_pr_source_branch_mismatch")
        if not remote_pr.push_performed:
            blockers.append("remote_pr_push_missing")
        if remote_pr.push_status != "pushed":
            blockers.append("remote_pr_push_status_not_pushed")
        if not remote_pr.remote_branch:
            blockers.append("remote_branch_missing")
        elif remote_pr.remote_branch != remote_pr.source_branch:
            blockers.append("remote_branch_mismatch")
        if not remote_pr.remote_commit_sha:
            blockers.append("remote_commit_sha_missing")
        elif remote_pr.remote_commit_sha != remote_pr.commit_sha:
            blockers.append("remote_commit_does_not_match_delivery")
        if not remote_pr.target_branch:
            blockers.append("target_branch_missing")
        if remote_pr.manual_cleanup_required:
            blockers.append("manual_cleanup_required")
        if remote_pr.remote_branch_residual:
            blockers.append("remote_branch_residual")
        if not credential_present:
            blockers.append("remote_pr_credentials_missing")
        if remote_pr.remote_validation_checked_at is None or remote_pr.remote_validation_snapshot is None:
            blockers.append("remote_validation_missing")
        elif self._remote_validation_is_stale(remote_pr.remote_validation_checked_at):
            blockers.append("remote_validation_stale")
        if remote_pr.remote_validation_status != "validated":
            blockers.append("remote_validation_not_validated")
        if remote_pr.remote_validation_scope != REMOTE_VALIDATION_SCOPE:
            blockers.append("remote_validation_scope_invalid")
        if not remote_pr.credential_validated_remotely:
            blockers.append("credential_not_validated_remotely")
        if not remote_pr.remote_permission_validated:
            blockers.append("remote_permission_not_validated")
        if not remote_pr.target_branch_validated_remotely:
            blockers.append("target_branch_not_validated_remotely")
        if not remote_pr.source_branch_conflict_checked:
            blockers.append("source_branch_conflict_not_checked")
        elif snapshot.get("source_branch_exists") is not False:
            blockers.append("source_branch_pre_push_state_invalid")

        readiness_snapshot = remote_pr.readiness_snapshot or {}
        if readiness_snapshot.get("remote_name") != remote_pr.remote_name:
            blockers.append("remote_name_changed_since_validation")
        if readiness_snapshot.get("source_branch") != remote_pr.source_branch:
            blockers.append("source_branch_changed_since_validation")
        if readiness_snapshot.get("target_branch") != remote_pr.target_branch:
            blockers.append("target_branch_changed_since_validation")
        if readiness_snapshot.get("commit_sha") != remote_pr.commit_sha:
            blockers.append("commit_changed_since_validation")
        if readiness_snapshot.get("remote_url_sanitized") != remote_pr.remote_url_sanitized:
            blockers.append("remote_url_changed_since_validation")

        if provider != "github":
            blockers.append("remote_provider_unsupported")
        if not self.remote_guard.is_safe_branch_name(remote_pr.remote_branch or ""):
            blockers.append("remote_branch_unsafe")
        if not remote_pr.target_branch or not self.remote_guard.is_safe_branch_name(remote_pr.target_branch):
            blockers.append("target_branch_unsafe")

        return sorted(set(blockers))

    def _remote_pr_creation_confirmation_phrase(self, remote_pr: RemotePullRequest) -> str:
        return f"{REMOTE_PR_CREATE_CONFIRMATION_PREFIX} {remote_pr.id} commit {remote_pr.remote_commit_sha}"

    def _remote_pr_creation_failed(
        self,
        *,
        provider: str | None,
        status: str,
        blockers: list[str],
        failure_stage: str | None,
        failure_reason: str | None,
    ) -> RemoteProviderPrCreationResult:
        return RemoteProviderPrCreationResult(
            provider=provider,
            provider_supported=provider is not None,
            repository=None,
            creation_status=status,
            pr_created=False,
            pr_url=None,
            pr_number=None,
            remote_pr_id=None,
            pr_state=None,
            created_by_forgedesk=False,
            blockers=sorted(set(blockers)),
            warnings=[],
            failure_stage=failure_stage,
            failure_reason=failure_reason,
            checks={},
            checked_at=datetime.now(timezone.utc),
            calls_remote=False,
            mutates_remote=True,
            remote_mutation_attempted=False,
        )

    def _remote_pr_status_refresh_blockers(
        self,
        remote_pr: RemotePullRequest,
        *,
        credential_present: bool,
    ) -> list[str]:
        blockers: list[str] = []
        provider = remote_pr.provider or remote_pr.credential_provider_name
        if not remote_pr.pr_created:
            blockers.append("remote_pr_not_created")
        if remote_pr.pr_number is None:
            blockers.append("remote_pr_number_missing")
        if not remote_pr.remote_pr_id:
            blockers.append("remote_pr_id_missing")
        if not remote_pr.pr_url:
            blockers.append("remote_pr_url_missing")
        if provider != "github":
            blockers.append("remote_provider_unsupported")
        if not credential_present:
            blockers.append("remote_pr_credentials_missing")
        if remote_pr.manual_cleanup_required:
            blockers.append("manual_cleanup_required")
        if not remote_pr.remote_commit_sha:
            blockers.append("remote_commit_sha_missing")
        return sorted(set(blockers))

    def _remote_pr_status_refresh_failed(
        self,
        *,
        provider: str | None,
        blockers: list[str],
        failure_stage: str | None,
        failure_reason: str | None,
    ) -> RemoteProviderPrStatusResult:
        return RemoteProviderPrStatusResult(
            provider=provider,
            provider_supported=provider is not None,
            repository=None,
            refresh_status="failed",
            pr_url=None,
            pr_number=None,
            remote_pr_id=None,
            pr_remote_state=None,
            pr_merged=False,
            pr_review_status=None,
            pr_checks_status=None,
            blockers=sorted(set(blockers)),
            warnings=[],
            failure_stage=failure_stage,
            failure_reason=failure_reason,
            checks={},
            checked_at=datetime.now(timezone.utc),
            calls_remote=False,
            mutates_remote=False,
        )

    def _remote_branch_inspection_not_called(
        self,
        *,
        provider: str | None,
        status: str,
        blockers: list[str],
        failure_stage: str | None,
        failure_reason: str | None,
    ) -> RemoteProviderBranchInspectionResult:
        return RemoteProviderBranchInspectionResult(
            provider=provider,
            provider_supported=provider is not None,
            repository=None,
            reconciliation_status=status,
            remote_branch=None,
            remote_branch_exists=None,
            remote_commit_sha=None,
            blockers=sorted(set(blockers)),
            warnings=[],
            failure_stage=failure_stage,
            failure_reason=failure_reason,
            checks={"remote_branch_inspection_skipped": True},
            checked_at=datetime.now(timezone.utc),
            calls_remote=False,
            mutates_remote=False,
        )

    def _remote_pr_manual_cleanup_resolution_blockers(
        self,
        remote_pr: RemotePullRequest,
        *,
        confirm_manual_resolution: bool,
        payload_remote_pr_id: UUID,
        resolution_note: str,
        resolved_by: str,
        confirmation_phrase: str,
    ) -> list[str]:
        blockers: list[str] = []
        if not confirm_manual_resolution:
            blockers.append("confirm_manual_resolution_required")
        if payload_remote_pr_id != remote_pr.id:
            blockers.append("remote_pr_confirmation_mismatch")
        if not resolution_note.strip():
            blockers.append("resolution_note_required")
        if not resolved_by.strip():
            blockers.append("resolved_by_required")
        if confirmation_phrase != self._remote_pr_manual_cleanup_resolution_phrase(remote_pr):
            blockers.append("confirmation_phrase_mismatch")
        if not remote_pr.manual_cleanup_required and not remote_pr.remote_branch_residual:
            blockers.append("manual_cleanup_not_required")
        return sorted(set(blockers))

    def _remote_pr_manual_cleanup_resolution_phrase(self, remote_pr: RemotePullRequest) -> str:
        return f"{REMOTE_PR_MANUAL_RESOLUTION_CONFIRMATION_PREFIX} {remote_pr.id}"

    def _remote_pr_manual_cleanup_resolution_report(
        self,
        *,
        remote_pr: RemotePullRequest,
        status: str,
        blockers: list[str],
        resolution_note_present: bool,
        resolved_by_present: bool,
        source_metadata_present: bool,
    ) -> dict:
        return {
            "policy_version": GIT_DELIVERY_POLICY_VERSION,
            "remote_pr_reconciliation_policy_version": "remote-pr-reconciliation-v1",
            "reconciliation_status": status,
            "remote_branch": remote_pr.remote_branch,
            "remote_branch_exists": remote_pr.remote_branch_residual if status != "manual_resolved" else False,
            "remote_commit_sha": remote_pr.remote_commit_sha,
            "blockers": sorted(set(blockers)),
            "warnings": [],
            "failure_stage": "manual_cleanup_resolution_preflight" if blockers else None,
            "failure_reason": ",".join(sorted(set(blockers))) if blockers else None,
            "checks": {
                "manual_resolution": True,
                "resolution_note_present": resolution_note_present,
                "resolved_by_present": resolved_by_present,
            },
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "calls_remote": False,
            "mutates_remote": False,
            "uses_shell": False,
            "uses_cli": False,
            "pushes": False,
            "creates_remote_pr": False,
            "deploys": False,
            "source_metadata_present": source_metadata_present,
        }

    async def _remote_pr_merge_readiness_checks(
        self,
        session: AsyncSession,
        remote_pr: RemotePullRequest,
    ) -> tuple[list[str], list[str], dict]:
        delivery = await self._get_delivery(session, remote_pr.git_delivery_id)
        application = await self._get_application(session, delivery.patch_application_id)
        proposal = await self._get_proposal(session, delivery.patch_proposal_id)
        current_context_hash = await self._current_context_hash(session, remote_pr.task_id)
        reviews = await self._reviews_for_proposal(session, proposal.id)
        checks_for_delivery = await self._checks_for_delivery(session, delivery.id)
        status_snapshot = remote_pr.pr_status_snapshot or {}
        provider_checks = status_snapshot.get("checks") if isinstance(status_snapshot.get("checks"), dict) else {}

        approved_reviews = [review for review in reviews if review.decision == "approved"]
        current_approved_reviews = [review for review in approved_reviews if review.context_hash == current_context_hash]
        current_successful_checks = [
            check for check in checks_for_delivery if check.status == "succeeded" and check.context_hash == current_context_hash
        ]

        blockers: list[str] = []
        warnings: list[str] = []
        if remote_pr.pr_status_checked_at is None:
            warnings.append("remote_pr_status_not_synced")
        elif datetime.now(timezone.utc) - remote_pr.pr_status_checked_at > timedelta(seconds=REMOTE_PR_VALIDATION_MAX_AGE_SECONDS):
            blockers.append("remote_pr_status_stale")
        if current_context_hash != remote_pr.context_hash:
            blockers.append("remote_pr_context_stale")
        if delivery.context_hash != current_context_hash:
            blockers.append("git_delivery_stale")
        if application.status != "applied":
            blockers.append("patch_application_not_applied")
        if application.context_hash != current_context_hash:
            blockers.append("patch_application_stale")
        if not approved_reviews:
            blockers.append("patch_review_missing")
        elif not current_approved_reviews:
            blockers.append("patch_review_stale")
        if not current_successful_checks:
            blockers.append("local_checks_missing_or_stale")
        if not remote_pr.pr_created:
            blockers.append("remote_pr_not_created")
        if not remote_pr.pr_url:
            blockers.append("remote_pr_url_missing")
        if remote_pr.pr_number is None:
            blockers.append("remote_pr_number_missing")
        if remote_pr.pr_remote_state != "open":
            blockers.append("remote_pr_not_open")
        if remote_pr.pr_merged:
            blockers.append("remote_pr_already_merged")
        if provider_checks.get("draft") is True:
            blockers.append("remote_pr_is_draft")
        if remote_pr.pr_review_status != "approved":
            blockers.append("remote_pr_review_not_approved")
        if remote_pr.pr_checks_status != "success":
            blockers.append("remote_pr_checks_not_success")
        if remote_pr.pr_status_checked_at is None:
            blockers.append("remote_pr_status_snapshot_missing")
        if provider_checks.get("mergeable") is not True:
            blockers.append("remote_pr_mergeability_unknown" if provider_checks.get("mergeable") is None else "remote_pr_not_mergeable")
        if provider_checks.get("head_sha") and provider_checks.get("head_sha") != (remote_pr.remote_commit_sha or remote_pr.commit_sha):
            blockers.append("remote_pr_head_commit_mismatch")
        if provider_checks.get("head_ref") and provider_checks.get("head_ref") != remote_pr.source_branch:
            blockers.append("source_branch_changed_since_status_sync")
        if provider_checks.get("base_ref") and provider_checks.get("base_ref") != remote_pr.target_branch:
            blockers.append("target_branch_changed_since_status_sync")
        readiness_snapshot = remote_pr.readiness_snapshot or {}
        if readiness_snapshot.get("source_branch") != remote_pr.source_branch:
            blockers.append("source_branch_changed_since_validation")
        if readiness_snapshot.get("target_branch") != remote_pr.target_branch:
            blockers.append("target_branch_changed_since_validation")
        if readiness_snapshot.get("commit_sha") != remote_pr.commit_sha:
            blockers.append("commit_changed_since_validation")
        if remote_pr.manual_cleanup_required:
            blockers.append("manual_cleanup_required")
        if remote_pr.remote_branch_residual:
            blockers.append("remote_branch_residual")
        if remote_pr.reconciliation_status in {"remote_branch_residual", "diverged", "blocked", "failed"}:
            blockers.append("remote_pr_reconciliation_not_clean")
        if (remote_pr.provider or remote_pr.credential_provider_name) != "github":
            blockers.append("remote_provider_unsupported")

        checks = {
            "pr_created": remote_pr.pr_created,
            "pr_has_url": bool(remote_pr.pr_url),
            "pr_has_number": remote_pr.pr_number is not None,
            "remote_pr_id_present": bool(remote_pr.remote_pr_id),
            "pr_remote_state": remote_pr.pr_remote_state,
            "pr_merged": remote_pr.pr_merged,
            "pr_review_status": remote_pr.pr_review_status,
            "pr_checks_status": remote_pr.pr_checks_status,
            "pr_status_checked_at": remote_pr.pr_status_checked_at.isoformat() if remote_pr.pr_status_checked_at else None,
            "expected_head_sha": remote_pr.remote_commit_sha or remote_pr.commit_sha,
            "source_branch": remote_pr.source_branch,
            "target_branch": remote_pr.target_branch,
            "provider_checks": provider_checks,
            "approved_review_count": len(approved_reviews),
            "current_approved_review_count": len(current_approved_reviews),
            "current_successful_local_check_count": len(current_successful_checks),
            "manual_cleanup_required": remote_pr.manual_cleanup_required,
            "reconciliation_status": remote_pr.reconciliation_status or "not_checked",
            "merge_mutation_supported": True,
            "allowed_merge_methods": sorted(REMOTE_PR_ALLOWED_MERGE_METHODS),
            "default_merge_method": REMOTE_PR_DEFAULT_MERGE_METHOD,
            "confirmation_required": True,
            "deploy_supported": False,
            "uses_shell": False,
            "uses_cli": False,
        }
        return sorted(set(blockers)), sorted(set(warnings)), checks

    def _remote_pr_merge_confirmation_blockers(
        self,
        remote_pr: RemotePullRequest,
        *,
        confirm_remote_merge: bool,
        expected_remote_pr_id: UUID,
        expected_pr_number: int,
        expected_source_branch: str,
        expected_target_branch: str,
        expected_head_sha: str,
        expected_merge_method: str,
        confirmation_phrase: str,
        credential_present: bool,
    ) -> list[str]:
        blockers: list[str] = []
        if not confirm_remote_merge:
            blockers.append("confirm_remote_merge_required")
        if expected_remote_pr_id != remote_pr.id:
            blockers.append("remote_pr_confirmation_mismatch")
        if expected_pr_number != remote_pr.pr_number:
            blockers.append("pr_number_confirmation_mismatch")
        if expected_source_branch != remote_pr.source_branch:
            blockers.append("source_branch_confirmation_mismatch")
        if expected_target_branch != remote_pr.target_branch:
            blockers.append("target_branch_confirmation_mismatch")
        if expected_head_sha != (remote_pr.remote_commit_sha or remote_pr.commit_sha):
            blockers.append("head_sha_confirmation_mismatch")
        if expected_merge_method not in REMOTE_PR_ALLOWED_MERGE_METHODS:
            blockers.append("merge_method_not_allowed")
        if confirmation_phrase != self._remote_pr_merge_confirmation_phrase(remote_pr, expected_merge_method):
            blockers.append("confirmation_phrase_mismatch")
        if not credential_present:
            blockers.append("remote_pr_credentials_missing")
        return sorted(set(blockers))

    def _remote_pr_merge_confirmation_phrase(self, remote_pr: RemotePullRequest, merge_method: str) -> str:
        return (
            f"{REMOTE_PR_MERGE_CONFIRMATION_PREFIX} {remote_pr.id} "
            f"pr {remote_pr.pr_number} commit {remote_pr.remote_commit_sha or remote_pr.commit_sha} method {merge_method}"
        )

    def _remote_pr_merge_failed(
        self,
        *,
        provider: str | None,
        status: str,
        blockers: list[str],
        failure_stage: str | None,
        failure_reason: str | None,
        expected_merge_method: str | None,
        remote_mutation_attempted: bool,
    ) -> RemoteProviderPrMergeResult:
        return RemoteProviderPrMergeResult(
            provider=provider,
            provider_supported=provider is not None,
            repository=None,
            merge_status=status,
            pr_url=None,
            pr_number=None,
            remote_pr_id=None,
            merge_method=expected_merge_method,
            merge_commit_sha=None,
            blockers=sorted(set(blockers)),
            warnings=[],
            failure_stage=failure_stage,
            failure_reason=failure_reason,
            checks={"merge_preflight_skipped": True},
            checked_at=datetime.now(timezone.utc),
            calls_remote=False,
            mutates_remote=True,
            remote_mutation_attempted=remote_mutation_attempted,
        )

    def _remote_validation_is_stale(self, checked_at: datetime) -> bool:
        if checked_at.tzinfo is None:
            checked_at = checked_at.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - checked_at > timedelta(seconds=REMOTE_PR_VALIDATION_MAX_AGE_SECONDS)

    def _run_controlled_git_push(
        self,
        repo_root: Path,
        *,
        remote_name: str,
        source_branch: str,
        commit_sha: str,
        credential_secret: str | None,
    ) -> dict:
        refspec = f"refs/heads/{source_branch}:refs/heads/{source_branch}"
        args = ["git", "push", "--porcelain", remote_name, refspec]
        command_label = "git push --porcelain <validated_remote> <validated_refspec>"
        report = {
            "policy_version": GIT_DELIVERY_POLICY_VERSION,
            "controlled_push_policy_version": "remote-pr-controlled-push-v1",
            "git_command": command_label,
            "git_args": ["git", "push", "--porcelain", "<validated_remote>", "<validated_refspec>"],
            "refspec_count": 1,
            "force_push": False,
            "pushes_tags": False,
            "pushes_all": False,
            "pushes_mirror": False,
            "uses_shell": False,
            "creates_remote_pr": False,
            "deploys": False,
            "remote_name": remote_name,
            "remote_branch": source_branch,
            "remote_commit_sha": commit_sha,
            "remote_mutation_attempted": True,
            "calls_remote": True,
        }
        try:
            result = self._run_push_subprocess(repo_root, args)
        except subprocess.TimeoutExpired as exc:
            return {
                **report,
                "push_status": "push_uncertain",
                "push_performed": False,
                "failure_stage": "push_timeout",
                "failure_reason": "git push timed out before ForgeDesk could prove the remote result",
                "manual_cleanup_required": True,
                "remote_branch_residual": True,
                "stdout": self._limited_sanitized_output(exc.stdout, credential_secret),
                "stderr": self._limited_sanitized_output(exc.stderr, credential_secret),
            }

        stdout = self._limited_sanitized_output(result.stdout, credential_secret)
        stderr = self._limited_sanitized_output(result.stderr, credential_secret)
        if result.returncode == 0:
            return {
                **report,
                "push_status": "pushed",
                "push_performed": True,
                "failure_stage": None,
                "failure_reason": None,
                "manual_cleanup_required": False,
                "remote_branch_residual": False,
                "stdout": stdout,
                "stderr": stderr,
            }

        failure_stage = self._classify_push_failure_stage(f"{stdout}\n{stderr}")
        residual = self._push_output_indicates_residual_branch(f"{stdout}\n{stderr}")
        return {
            **report,
            "push_status": "push_uncertain" if residual else "push_failed",
            "push_performed": False,
            "failure_stage": failure_stage,
            "failure_reason": failure_stage,
            "manual_cleanup_required": residual,
            "remote_branch_residual": residual,
            "stdout": stdout,
            "stderr": stderr,
        }

    def _run_push_subprocess(self, repo_root: Path, args: list[str]) -> ControlledPushProcessResult:
        result = subprocess.run(
            args,
            cwd=repo_root,
            check=False,
            text=True,
            capture_output=True,
            shell=False,
            timeout=CONTROLLED_PUSH_TIMEOUT_SECONDS,
        )
        return ControlledPushProcessResult(
            returncode=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
        )

    def _classify_push_failure_stage(self, output: str) -> str:
        normalized = output.lower()
        if "non-fast-forward" in normalized or "fetch first" in normalized:
            return "push_non_fast_forward"
        if "permission denied" in normalized or "403" in normalized or "not permitted" in normalized:
            return "push_permission_denied"
        if "authentication" in normalized or "credential" in normalized or "401" in normalized:
            return "push_credential_rejected"
        if "rejected" in normalized:
            return "push_rejected"
        return "push_failed"

    def _push_output_indicates_residual_branch(self, output: str) -> bool:
        normalized = output.lower()
        return any(marker in normalized for marker in ("[new branch]", "new branch", "remote branch created"))

    def _limited_sanitized_output(self, value: object, credential_secret: str | None) -> str:
        if value is None:
            return ""
        if isinstance(value, bytes):
            text = value.decode("utf-8", errors="replace")
        else:
            text = str(value)
        text = self._sanitize_text(text, credential_secret) or ""
        encoded = text.encode("utf-8", errors="replace")
        if len(encoded) <= GIT_OUTPUT_LIMIT_BYTES:
            return text
        return encoded[:GIT_OUTPUT_LIMIT_BYTES].decode("utf-8", errors="replace") + "\n<truncated>"

    def _apply_remote_pr_push_result(
        self,
        remote_pr: RemotePullRequest,
        *,
        push_report: dict,
        credential_secret: str | None,
        push_artifact: ExecutionArtifact | None,
    ) -> None:
        status = push_report["push_status"]
        push_performed = bool(push_report.get("push_performed"))
        manual_cleanup_required = bool(push_report.get("manual_cleanup_required"))
        remote_branch_residual = bool(push_report.get("remote_branch_residual"))
        sanitized_report = self._sanitize_remote_validation_snapshot(push_report, credential_secret)

        remote_pr.status = status
        remote_pr.push_status = status
        remote_pr.push_performed = push_performed
        remote_pr.pushed_at = datetime.now(timezone.utc) if push_performed else None
        remote_pr.remote_branch = push_report.get("remote_branch") if push_performed or remote_branch_residual else None
        remote_pr.remote_commit_sha = push_report.get("remote_commit_sha") if push_performed else None
        remote_pr.remote_branch_residual = remote_branch_residual
        remote_pr.push_artifact_id = push_artifact.id if push_artifact is not None else remote_pr.push_artifact_id
        remote_pr.provider = remote_pr.provider or remote_pr.credential_provider_name
        if not remote_pr.pr_created:
            remote_pr.pr_created = False
            remote_pr.pr_created_at = None
            remote_pr.pr_url = None
            remote_pr.pr_number = None
            remote_pr.remote_pr_id = None
            remote_pr.pr_title = None
            remote_pr.pr_body_artifact_id = None
            remote_pr.pr_creation_status = "not_started"
        remote_pr.failure_stage = push_report.get("failure_stage")
        remote_pr.failure_reason = self._sanitize_text(push_report.get("failure_reason"), credential_secret)
        remote_pr.manual_cleanup_required = manual_cleanup_required
        remote_pr.remote_pr_metadata = {
            **(remote_pr.remote_pr_metadata or {}),
            "policy_version": GIT_DELIVERY_POLICY_VERSION,
            "controlled_push_policy_version": "remote-pr-controlled-push-v1",
            "push_report": sanitized_report,
            "calls_remote": bool(push_report.get("calls_remote")),
            "mutates_remote": True,
            "uses_shell": False,
            "pushes": push_performed,
            "creates_remote_pr": False,
            "deploys": False,
            "remote_creation_enabled": False,
            "remote_mutation_attempted": bool(push_report.get("remote_mutation_attempted")),
        }
        remote_pr.updated_at = datetime.now(timezone.utc)

    def _apply_remote_pr_creation_result(
        self,
        remote_pr: RemotePullRequest,
        *,
        creation_report: dict,
        title: str,
        credential_secret: str | None,
        pr_body_artifact: ExecutionArtifact | None,
    ) -> None:
        sanitized_report = self._sanitize_remote_validation_snapshot(creation_report, credential_secret)
        creation_status = str(creation_report.get("creation_status") or "failed")
        status_by_creation_status = {
            "blocked": "pr_creation_blocked",
            "in_progress": "pr_creation_in_progress",
            "created": "pr_created",
            "already_exists": "pr_already_exists",
            "failed": "pr_creation_failed",
            "uncertain": "pr_creation_uncertain",
        }
        pr_created = bool(creation_report.get("pr_created"))
        manual_cleanup_required = bool(creation_report.get("manual_cleanup_required")) or creation_status == "uncertain"

        remote_pr.status = status_by_creation_status.get(creation_status, "pr_creation_failed")
        remote_pr.provider = creation_report.get("provider") or remote_pr.provider or remote_pr.credential_provider_name
        remote_pr.pr_creation_status = creation_status
        remote_pr.pr_created = pr_created
        remote_pr.pr_created_at = datetime.now(timezone.utc) if pr_created else None
        remote_pr.pr_url = creation_report.get("pr_url") if pr_created else None
        remote_pr.pr_number = creation_report.get("pr_number") if pr_created else None
        remote_pr.remote_pr_id = creation_report.get("remote_pr_id") if pr_created else None
        remote_pr.pr_title = title
        remote_pr.pr_body_artifact_id = pr_body_artifact.id if pr_body_artifact is not None else remote_pr.pr_body_artifact_id
        if pr_created:
            remote_pr.pr_remote_state = creation_report.get("pr_state")
            remote_pr.pr_merged = False
        remote_pr.failure_stage = creation_report.get("failure_stage")
        remote_pr.failure_reason = self._sanitize_text(creation_report.get("failure_reason"), credential_secret)
        remote_pr.manual_cleanup_required = manual_cleanup_required
        remote_pr.remote_pr_metadata = {
            **(remote_pr.remote_pr_metadata or {}),
            "policy_version": GIT_DELIVERY_POLICY_VERSION,
            "remote_pr_creation_policy_version": "remote-pr-creation-v1",
            "pr_creation_report": sanitized_report,
            "calls_remote": bool(creation_report.get("calls_remote")),
            "mutates_remote": True,
            "uses_shell": False,
            "uses_cli": False,
            "pushes": False,
            "creates_remote_pr": pr_created,
            "deploys": False,
            "remote_creation_enabled": True,
            "remote_mutation_attempted": bool(creation_report.get("remote_mutation_attempted")),
        }
        remote_pr.updated_at = datetime.now(timezone.utc)

    def _apply_remote_pr_status_result(
        self,
        remote_pr: RemotePullRequest,
        *,
        status_report: dict,
        credential_secret: str | None,
    ) -> None:
        sanitized_report = self._sanitize_remote_validation_snapshot(status_report, credential_secret)
        remote_pr.pr_status_snapshot = sanitized_report
        remote_pr.pr_status_checked_at = datetime.now(timezone.utc)
        if status_report.get("refresh_status") == "refreshed":
            remote_pr.pr_url = status_report.get("pr_url") or remote_pr.pr_url
            remote_pr.pr_number = status_report.get("pr_number") or remote_pr.pr_number
            remote_pr.remote_pr_id = status_report.get("remote_pr_id") or remote_pr.remote_pr_id
            remote_pr.pr_remote_state = status_report.get("pr_remote_state")
            remote_pr.pr_merged = bool(status_report.get("pr_merged"))
            remote_pr.pr_review_status = status_report.get("pr_review_status")
            remote_pr.pr_checks_status = status_report.get("pr_checks_status")
            remote_pr.failure_stage = None
            remote_pr.failure_reason = None
        else:
            remote_pr.failure_stage = status_report.get("failure_stage")
            remote_pr.failure_reason = self._sanitize_text(status_report.get("failure_reason"), credential_secret)
        remote_pr.remote_pr_metadata = {
            **(remote_pr.remote_pr_metadata or {}),
            "policy_version": GIT_DELIVERY_POLICY_VERSION,
            "remote_pr_status_sync_policy_version": "remote-pr-status-sync-v1",
            "pr_status_report": sanitized_report,
            "calls_remote": bool(status_report.get("calls_remote")),
            "mutates_remote": False,
            "uses_shell": False,
            "uses_cli": False,
            "pushes": False,
            "creates_remote_pr": False,
            "deploys": False,
        }
        remote_pr.updated_at = datetime.now(timezone.utc)

    def _apply_remote_pr_reconciliation_result(
        self,
        remote_pr: RemotePullRequest,
        *,
        reconciliation_report: dict,
        credential_secret: str | None,
    ) -> None:
        sanitized_report = self._sanitize_remote_validation_snapshot(reconciliation_report, credential_secret)
        status_value = str(reconciliation_report.get("reconciliation_status") or "failed")
        remote_pr.reconciliation_status = status_value
        remote_pr.reconciliation_snapshot = sanitized_report
        remote_pr.reconciliation_checked_at = datetime.now(timezone.utc)
        remote_pr.reconciliation_remote_branch_exists = reconciliation_report.get("remote_branch_exists")
        if status_value == "remote_branch_residual":
            remote_pr.manual_cleanup_required = True
            remote_pr.remote_branch_residual = True
            remote_pr.status = "remote_branch_residual"
        elif status_value == "diverged":
            remote_pr.manual_cleanup_required = True
            remote_pr.remote_branch_residual = True
            remote_pr.status = "manual_cleanup_required"
        elif status_value in {"reconciled", "remote_branch_absent", "manual_resolved"}:
            remote_pr.manual_cleanup_required = False
            remote_pr.remote_branch_residual = False
        remote_pr.failure_stage = reconciliation_report.get("failure_stage")
        remote_pr.failure_reason = self._sanitize_text(reconciliation_report.get("failure_reason"), credential_secret)
        remote_pr.remote_pr_metadata = {
            **(remote_pr.remote_pr_metadata or {}),
            "policy_version": GIT_DELIVERY_POLICY_VERSION,
            "remote_pr_reconciliation_policy_version": "remote-pr-reconciliation-v1",
            "remote_pr_reconciliation_report": sanitized_report,
            "calls_remote": bool(reconciliation_report.get("calls_remote")),
            "mutates_remote": False,
            "uses_shell": False,
            "uses_cli": False,
            "pushes": False,
            "creates_remote_pr": False,
            "deploys": False,
        }
        remote_pr.updated_at = datetime.now(timezone.utc)

    def _apply_remote_pr_merge_result(
        self,
        remote_pr: RemotePullRequest,
        *,
        merge_report: dict,
        credential_secret: str | None,
        merge_artifact: ExecutionArtifact | None,
        source_metadata_present: bool,
    ) -> None:
        sanitized_report = self._sanitize_remote_validation_snapshot(merge_report, credential_secret)
        merge_status = str(merge_report.get("merge_status") or "merge_failed")
        remote_pr.merge_status = merge_status
        remote_pr.merge_method = merge_report.get("merge_method") or remote_pr.merge_method
        remote_pr.merge_commit_sha = merge_report.get("merge_commit_sha") or remote_pr.merge_commit_sha
        remote_pr.merge_snapshot = sanitized_report
        remote_pr.merge_checked_at = datetime.now(timezone.utc)
        remote_pr.merge_artifact_id = merge_artifact.id if merge_artifact is not None else remote_pr.merge_artifact_id
        remote_pr.failure_stage = merge_report.get("failure_stage")
        remote_pr.failure_reason = self._sanitize_text(merge_report.get("failure_reason"), credential_secret)
        if merge_status == "merged":
            remote_pr.status = "merged"
            remote_pr.pr_remote_state = "merged"
            remote_pr.pr_merged = True
            remote_pr.merged_at = datetime.now(timezone.utc)
            remote_pr.manual_cleanup_required = False
            remote_pr.remote_branch_residual = False
        elif merge_status == "merge_uncertain":
            remote_pr.status = "merge_uncertain"
            remote_pr.manual_cleanup_required = True
        elif merge_status == "manual_cleanup_required":
            remote_pr.status = "manual_cleanup_required"
            remote_pr.manual_cleanup_required = True
        elif merge_status == "merge_blocked":
            remote_pr.status = "merge_blocked"
        else:
            remote_pr.status = "merge_failed"

        remote_pr.remote_pr_metadata = {
            **(remote_pr.remote_pr_metadata or {}),
            "policy_version": GIT_DELIVERY_POLICY_VERSION,
            "remote_pr_merge_policy_version": REMOTE_PR_MERGE_GOVERNANCE_POLICY_VERSION,
            "remote_pr_merge_report": sanitized_report,
            "calls_remote": bool(merge_report.get("calls_remote")),
            "mutates_remote": bool(merge_report.get("mutates_remote")),
            "uses_shell": False,
            "uses_cli": False,
            "pushes": False,
            "creates_remote_pr": False,
            "deploys": False,
            "remote_mutation_attempted": bool(merge_report.get("remote_mutation_attempted")),
            "source_metadata_present": source_metadata_present,
        }
        remote_pr.updated_at = datetime.now(timezone.utc)

    def _remote_pr_readiness_snapshot(self, readiness: RemotePrReadinessView) -> dict:
        delivery = readiness.delivery
        return {
            "git_delivery_id": str(delivery.id),
            "task_id": str(delivery.task_id),
            "project_id": str(delivery.project_id),
            "branch_name": delivery.branch_name,
            "commit_sha": delivery.commit_sha,
            "current_context_hash": readiness.current_context_hash,
            "delivery_context_hash": delivery.context_hash,
            "effective_stale": readiness.effective_stale,
            "readiness_scope": readiness.readiness_scope,
            "ready": readiness.ready,
            "blockers": list(readiness.blockers),
            "checks": readiness.checks,
            "credential_provider_name": readiness.credential_provider_name,
            "credential_masked_identifier": readiness.credential_masked_identifier,
            "credential_configured": readiness.credential_configured,
            "credential_validated_remotely": False,
            "remote_permission_validated": False,
            "target_branch_validated_remotely": readiness.target_branch_validated_remotely,
            "source_branch_conflict_checked": readiness.source_branch_conflict_checked,
            "remote_validation_scope": readiness.remote_validation_scope,
            "remote_validation_status": readiness.remote_validation_status,
            "remote_validation_checked_at": (
                readiness.remote_validation_checked_at.isoformat() if readiness.remote_validation_checked_at else None
            ),
            "remote_validation_warnings": readiness.remote_validation_warnings,
            "remote_validation_blockers": readiness.remote_validation_blockers,
            "remote_name": readiness.remote_name,
            "remote_url_sanitized": readiness.remote_url_sanitized,
            "source_branch": readiness.source_branch,
            "target_branch": readiness.target_branch,
            "calls_remote": False,
            "uses_shell": False,
            "pushes": False,
            "creates_remote_pr": False,
            "deploys": False,
        }

    def _remote_validation_not_called(
        self,
        *,
        provider: str | None,
        repository: str | None,
        status: str,
        blockers: list[str],
        failure_stage: str | None,
        failure_reason: str | None,
    ) -> RemoteProviderValidationResult:
        checked_at = datetime.now(timezone.utc)
        return RemoteProviderValidationResult(
            provider=provider,
            provider_supported=provider is not None,
            repository=repository,
            remote_repository_validated=False,
            credential_validated_remotely=False,
            remote_permission_validated=False,
            remote_permission_status="not_checked",
            target_branch_validated_remotely=False,
            source_branch_conflict_checked=False,
            source_branch_exists=None,
            validation_status=status,
            blockers=sorted(set(blockers)),
            warnings=[],
            failure_stage=failure_stage,
            failure_reason=failure_reason,
            checks={"remote_validation_skipped": True},
            checked_at=checked_at,
            calls_remote=False,
            mutates_remote=False,
        )

    def _apply_remote_validation(
        self,
        remote_pr: RemotePullRequest,
        *,
        readiness: RemotePrReadinessView,
        remote_validation: RemoteProviderValidationResult,
        credential_secret: str | None,
        source_metadata_present: bool,
    ) -> None:
        snapshot = self._sanitize_remote_validation_snapshot(remote_validation.snapshot(), credential_secret)
        push_already_performed = remote_pr.push_performed
        if not push_already_performed:
            remote_pr.status = "ready_for_remote_creation" if remote_validation.validation_status == "validated" else "blocked"
        remote_pr.readiness_snapshot = self._remote_pr_readiness_snapshot(readiness)
        remote_pr.context_hash = readiness.current_context_hash
        remote_pr.remote_name = readiness.remote_name
        remote_pr.remote_url_sanitized = readiness.remote_url_sanitized
        remote_pr.source_branch = readiness.source_branch
        remote_pr.target_branch = readiness.target_branch
        remote_pr.commit_sha = readiness.delivery.commit_sha
        remote_pr.credential_provider_name = readiness.credential_provider_name
        remote_pr.credential_masked_identifier = readiness.credential_masked_identifier
        remote_pr.credential_configured = readiness.credential_configured
        remote_pr.provider = readiness.credential_provider_name
        remote_pr.credential_validated_remotely = remote_validation.credential_validated_remotely
        remote_pr.remote_permission_validated = remote_validation.remote_permission_validated
        remote_pr.target_branch_validated_remotely = remote_validation.target_branch_validated_remotely
        remote_pr.source_branch_conflict_checked = remote_validation.source_branch_conflict_checked
        remote_pr.remote_validation_scope = REMOTE_VALIDATION_SCOPE if remote_validation.calls_remote else None
        remote_pr.remote_validation_status = remote_validation.validation_status
        remote_pr.remote_validation_snapshot = snapshot
        remote_pr.remote_validation_checked_at = remote_validation.checked_at
        if not push_already_performed:
            remote_pr.push_performed = False
            remote_pr.pushed_at = None
            remote_pr.remote_branch = None
            remote_pr.remote_commit_sha = None
            remote_pr.push_status = "not_pushed"
            remote_pr.remote_branch_residual = False
            remote_pr.push_artifact_id = None
        if not remote_pr.pr_created:
            remote_pr.pr_created = False
            remote_pr.pr_created_at = None
            remote_pr.pr_url = None
            remote_pr.pr_number = None
            remote_pr.remote_pr_id = None
            remote_pr.pr_title = None
            remote_pr.pr_body_artifact_id = None
            remote_pr.pr_creation_status = "not_started"
        remote_pr.failure_stage = remote_validation.failure_stage
        remote_pr.failure_reason = self._sanitize_text(remote_validation.failure_reason, credential_secret)
        remote_pr.manual_cleanup_required = False
        remote_pr.remote_pr_metadata = {
            "policy_version": GIT_DELIVERY_POLICY_VERSION,
            "readiness_scope": REMOTE_PR_READINESS_SCOPE,
            "remote_validation_scope": remote_pr.remote_validation_scope,
            "remote_validation_status": remote_validation.validation_status,
            "remote_validation_snapshot": snapshot,
            "calls_remote": remote_validation.calls_remote,
            "mutates_remote": False,
            "uses_shell": False,
            "pushes": False,
            "creates_remote_pr": False,
            "deploys": False,
            "remote_creation_enabled": False,
            "source_metadata_present": source_metadata_present,
        }
        remote_pr.updated_at = datetime.now(timezone.utc)

    def _sanitize_remote_validation_snapshot(self, value, credential_secret: str | None):
        if isinstance(value, dict):
            return {key: self._sanitize_remote_validation_snapshot(item, credential_secret) for key, item in value.items()}
        if isinstance(value, list):
            return [self._sanitize_remote_validation_snapshot(item, credential_secret) for item in value]
        if isinstance(value, str):
            return self._sanitize_text(value, credential_secret)
        return value

    def _sanitize_text(self, value: str | None, credential_secret: str | None) -> str | None:
        if value is None:
            return None
        if credential_secret:
            return value.replace(credential_secret, "<redacted>")
        return value

    async def _persist_delivery(
        self,
        session: AsyncSession,
        *,
        application: PatchApplication,
        proposal: PatchProposal,
        branch_name: str,
        commit_message: str,
        status: str,
        commit_sha: str | None,
        metadata: dict,
    ) -> GitDelivery:
        delivery = GitDelivery(
            patch_application_id=application.id,
            patch_proposal_id=proposal.id,
            task_id=application.task_id,
            project_id=application.project_id,
            context_hash=application.context_hash,
            status=status,
            branch_name=branch_name,
            commit_sha=commit_sha,
            commit_message=commit_message,
            changed_paths=list(application.changed_paths),
            delivery_metadata={
                "policy_version": GIT_DELIVERY_POLICY_VERSION,
                "uses_shell": False,
                "pushes": False,
                "creates_remote_pr": False,
                **metadata,
            },
        )
        session.add(delivery)
        await session.commit()
        await session.refresh(delivery)
        return delivery

    async def _persist_git_rollback(
        self,
        session: AsyncSession,
        *,
        delivery: GitDelivery,
        approved_by: str,
        status: str,
        revert_commit_sha: str | None,
        artifact: ExecutionArtifact | None,
        metadata: dict,
    ) -> GitDeliveryRollback:
        rollback = GitDeliveryRollback(
            git_delivery_id=delivery.id,
            patch_application_id=delivery.patch_application_id,
            patch_proposal_id=delivery.patch_proposal_id,
            task_id=delivery.task_id,
            project_id=delivery.project_id,
            rollback_artifact_id=artifact.id if artifact is not None else None,
            context_hash=delivery.context_hash,
            status=status,
            branch_name=delivery.branch_name,
            original_commit_sha=delivery.commit_sha or "",
            revert_commit_sha=revert_commit_sha,
            approved_by=approved_by,
            changed_paths=list(delivery.changed_paths),
            rollback_metadata={
                "policy_version": GIT_DELIVERY_POLICY_VERSION,
                "uses_shell": False,
                "pushes": False,
                "creates_remote_pr": False,
                "deploys": False,
                **metadata,
            },
        )
        session.add(rollback)
        await session.commit()
        await session.refresh(rollback)
        return rollback

    async def _get_application(self, session: AsyncSession, application_id: UUID) -> PatchApplication:
        application = await session.get(PatchApplication, application_id)
        if application is None:
            raise NotFoundError(f"patch application not found: {application_id}")
        return application

    async def _get_delivery(self, session: AsyncSession, delivery_id: UUID) -> GitDelivery:
        delivery = await session.get(GitDelivery, delivery_id)
        if delivery is None:
            raise NotFoundError(f"git delivery not found: {delivery_id}")
        return delivery

    async def _application_for_delivery(self, session: AsyncSession, delivery_id: UUID) -> PatchApplication:
        delivery = await self._get_delivery(session, delivery_id)
        return await self._get_application(session, delivery.patch_application_id)

    async def _get_remote_pr(self, session: AsyncSession, remote_pr_id: UUID) -> RemotePullRequest:
        remote_pr = await session.get(RemotePullRequest, remote_pr_id)
        if remote_pr is None:
            raise NotFoundError(f"remote pull request not found: {remote_pr_id}")
        return remote_pr

    async def _get_proposal(self, session: AsyncSession, proposal_id: UUID) -> PatchProposal:
        proposal = await session.get(PatchProposal, proposal_id)
        if proposal is None:
            raise NotFoundError(f"patch proposal not found: {proposal_id}")
        return proposal

    async def _get_project(self, session: AsyncSession, project_id: UUID) -> Project:
        project = await session.get(Project, project_id)
        if project is None:
            raise NotFoundError(f"project not found: {project_id}")
        return project

    async def _current_context_hash(self, session: AsyncSession, task_id: UUID) -> str:
        context_snapshot = await self.task_context_service.get_task_context_snapshot(session, task_id)
        context_hash = calculate_context_snapshot_hash(context_snapshot)
        if context_hash is None:
            raise NotFoundError(f"task context snapshot not found for task: {task_id}")
        return context_hash

    def _validate_branch_name(self, branch_name: str) -> None:
        parts = branch_name.split("/")
        if (
            not branch_name
            or not BRANCH_RE.match(branch_name)
            or branch_name.startswith("-")
            or branch_name.startswith("/")
            or branch_name.endswith("/")
            or branch_name.endswith(".lock")
            or ".." in branch_name
            or "@{" in branch_name
            or "//" in branch_name
            or any(
                part in {"", ".", ".."} or part.startswith(".") or part.endswith(".") or part.endswith(".lock")
                for part in parts
            )
        ):
            raise ValidationError("git branch name is not allowed.")

    def _ensure_git_repo(self, repo_root: Path) -> None:
        if not (repo_root / ".git").exists():
            raise ValidationError("project host_path is not a Git repository.")
        self._run_git(repo_root, "rev-parse", "--is-inside-work-tree")

    def _dirty_paths(self, repo_root: Path) -> set[str]:
        output = self._run_git(repo_root, "status", "--porcelain")
        paths = set()
        for line in output.splitlines():
            if not line:
                continue
            path = line[3:].strip()
            if " -> " in path:
                path = path.split(" -> ", 1)[1]
            paths.add(path.replace("\\", "/"))
        return paths

    def _configured_clean_filters(self, repo_root: Path, paths: list[str]) -> list[str]:
        output = self._run_git(repo_root, "check-attr", "filter", "--", *paths)
        configured = []
        for line in output.splitlines():
            value = line.rsplit(": ", 1)[-1].strip()
            if value and value not in {"unspecified", "unset"}:
                configured.append(line[:512])
        return configured

    def _commit_changed_paths(self, repo_root: Path, commit_sha: str) -> set[str]:
        output = self._run_git(repo_root, "show", "--name-only", "--format=", commit_sha)
        return {line.replace("\\", "/") for line in output.splitlines() if line.strip()}

    async def _approved_review_count(self, session: AsyncSession, proposal_id: UUID) -> int:
        result = await session.execute(
            select(PatchReview).where(
                PatchReview.patch_proposal_id == proposal_id,
                PatchReview.decision == "approved",
            )
        )
        return len(result.scalars().all())

    async def _reviews_for_proposal(self, session: AsyncSession, proposal_id: UUID) -> list[PatchReview]:
        result = await session.execute(select(PatchReview).where(PatchReview.patch_proposal_id == proposal_id))
        return result.scalars().all()

    async def _succeeded_check_count(self, session: AsyncSession, delivery_id: UUID) -> int:
        result = await session.execute(
            select(LocalCheckRun).where(
                LocalCheckRun.git_delivery_id == delivery_id,
                LocalCheckRun.status == "succeeded",
            )
        )
        return len(result.scalars().all())

    async def _checks_for_delivery(self, session: AsyncSession, delivery_id: UUID) -> list[LocalCheckRun]:
        result = await session.execute(select(LocalCheckRun).where(LocalCheckRun.git_delivery_id == delivery_id))
        return result.scalars().all()

    async def _latest_remote_pr_for_delivery(
        self,
        session: AsyncSession,
        delivery_id: UUID,
    ) -> RemotePullRequest | None:
        result = await session.execute(
            select(RemotePullRequest).where(RemotePullRequest.git_delivery_id == delivery_id)
        )
        remote_prs = result.scalars().all()
        if not remote_prs:
            return None
        return remote_prs[-1]

    async def _existing_reverted_rollback_count(self, session: AsyncSession, delivery_id: UUID) -> int:
        result = await session.execute(
            select(GitDeliveryRollback).where(
                GitDeliveryRollback.git_delivery_id == delivery_id,
                GitDeliveryRollback.status == "reverted",
            )
        )
        return len(result.scalars().all())

    async def _existing_inconsistent_rollback_count(self, session: AsyncSession, delivery_id: UUID) -> int:
        result = await session.execute(
            select(GitDeliveryRollback).where(
                GitDeliveryRollback.git_delivery_id == delivery_id,
                GitDeliveryRollback.status == "failed",
            )
        )
        return sum(
            1
            for rollback in result.scalars().all()
            if (rollback.rollback_metadata or {}).get("manual_cleanup_required") is True
        )

    def _store_git_rollback_artifact(
        self,
        delivery: GitDelivery,
        application: PatchApplication,
        report: dict,
    ) -> ExecutionArtifact:
        rollback_id = uuid4()
        stored = self.artifact_storage_service.store_text(
            namespace="git-delivery-rollbacks",
            owner_id=rollback_id,
            filename="git_delivery_rollback_report.json",
            content=json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True),
        )
        return self._execution_artifact(
            attempt_id=application.execution_attempt_id,
            task_id=delivery.task_id,
            project_id=delivery.project_id,
            stored=stored,
            metadata={
                "git_delivery_id": str(delivery.id),
                "contains_secrets": False,
            },
        )

    def _store_remote_pr_push_artifact(
        self,
        *,
        remote_pr: RemotePullRequest,
        application: PatchApplication,
        report: dict,
        credential_secret: str | None,
    ) -> ExecutionArtifact:
        sanitized_report = self._sanitize_remote_validation_snapshot(report, credential_secret)
        stored = self.artifact_storage_service.store_text(
            namespace="remote-pr-pushes",
            owner_id=remote_pr.id,
            filename="remote_pr_push_report.json",
            content=json.dumps(sanitized_report, ensure_ascii=False, indent=2, sort_keys=True),
        )
        return ExecutionArtifact(
            execution_attempt_id=application.execution_attempt_id,
            task_id=remote_pr.task_id,
            project_id=remote_pr.project_id,
            kind="remote_pr_push_report",
            name="remote_pr_push_report.json",
            path=str(stored.path),
            content_type="application/json",
            size_bytes=stored.size_bytes,
            sha256=stored.sha256,
            artifact_metadata={
                "remote_pull_request_id": str(remote_pr.id),
                "git_delivery_id": str(remote_pr.git_delivery_id),
                "contains_secrets": False,
                **self.artifact_storage_service.lifecycle_metadata(
                    stored,
                    artifact_type="remote_pr_push_report",
                    cleanup_eligible=False,
                ),
            },
        )

    def _store_remote_pr_creation_artifact(
        self,
        *,
        remote_pr: RemotePullRequest,
        application: PatchApplication,
        title: str,
        body: str,
        report: dict,
        credential_secret: str | None,
    ) -> ExecutionArtifact:
        sanitized_report = self._sanitize_remote_validation_snapshot(report, credential_secret)
        stored = self.artifact_storage_service.store_text(
            namespace="remote-pr-creations",
            owner_id=remote_pr.id,
            filename="remote_pr_creation_report.json",
            content=json.dumps(
                {
                    "title": self._sanitize_text(title, credential_secret),
                    "body": self._sanitize_text(body, credential_secret),
                    "report": sanitized_report,
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            ),
        )
        return ExecutionArtifact(
            execution_attempt_id=application.execution_attempt_id,
            task_id=remote_pr.task_id,
            project_id=remote_pr.project_id,
            kind="remote_pr_creation_report",
            name="remote_pr_creation_report.json",
            path=str(stored.path),
            content_type="application/json",
            size_bytes=stored.size_bytes,
            sha256=stored.sha256,
            artifact_metadata={
                "remote_pull_request_id": str(remote_pr.id),
                "git_delivery_id": str(remote_pr.git_delivery_id),
                "contains_secrets": False,
                **self.artifact_storage_service.lifecycle_metadata(
                    stored,
                    artifact_type="remote_pr_creation_report",
                    cleanup_eligible=False,
                ),
            },
        )

    def _store_remote_pr_merge_artifact(
        self,
        *,
        remote_pr: RemotePullRequest,
        application: PatchApplication,
        report: dict,
        credential_secret: str | None,
    ) -> ExecutionArtifact:
        sanitized_report = self._sanitize_remote_validation_snapshot(report, credential_secret)
        stored = self.artifact_storage_service.store_text(
            namespace="remote-pr-merges",
            owner_id=remote_pr.id,
            filename="remote_pr_merge_report.json",
            content=json.dumps(sanitized_report, ensure_ascii=False, indent=2, sort_keys=True),
        )
        return ExecutionArtifact(
            execution_attempt_id=application.execution_attempt_id,
            task_id=remote_pr.task_id,
            project_id=remote_pr.project_id,
            kind="remote_pr_merge_report",
            name="remote_pr_merge_report.json",
            path=str(stored.path),
            content_type="application/json",
            size_bytes=stored.size_bytes,
            sha256=stored.sha256,
            artifact_metadata={
                "remote_pull_request_id": str(remote_pr.id),
                "git_delivery_id": str(remote_pr.git_delivery_id),
                "contains_secrets": False,
                **self.artifact_storage_service.lifecycle_metadata(
                    stored,
                    artifact_type="remote_pr_merge_report",
                    cleanup_eligible=False,
                ),
            },
        )

    def _execution_artifact(
        self,
        *,
        attempt_id: UUID,
        task_id: UUID,
        project_id: UUID,
        stored: StoredArtifact,
        metadata: dict,
    ) -> ExecutionArtifact:
        return ExecutionArtifact(
            execution_attempt_id=attempt_id,
            task_id=task_id,
            project_id=project_id,
            kind="git_delivery_rollback_report",
            name="git_delivery_rollback_report.json",
            path=str(stored.path),
            content_type="application/json",
            size_bytes=stored.size_bytes,
            sha256=stored.sha256,
            artifact_metadata={
                **metadata,
                **self.artifact_storage_service.lifecycle_metadata(
                    stored,
                    artifact_type="git_delivery_rollback_report",
                    cleanup_eligible=False,
                ),
            },
        )

    def _run_git(self, repo_root: Path, *args: str) -> str:
        result = subprocess.run(
            ["git", *args],
            cwd=repo_root,
            check=False,
            text=True,
            capture_output=True,
            shell=False,
            timeout=10,
        )
        stdout_bytes = result.stdout.encode("utf-8", errors="replace")
        stderr_bytes = result.stderr.encode("utf-8", errors="replace")
        if len(stdout_bytes) > GIT_OUTPUT_LIMIT_BYTES or len(stderr_bytes) > GIT_OUTPUT_LIMIT_BYTES:
            raise ConflictError("git command output exceeded limit.")
        if result.returncode != 0:
            raise ConflictError("git command failed.")
        return result.stdout

    def _run_tracked_git(
        self,
        repo_root: Path,
        *args: str,
        operation_steps: list[dict],
        stage: str,
        command_label: str,
    ) -> str:
        step = {
            "stage": stage,
            "git_command": command_label,
            "status": "started",
        }
        operation_steps.append(step)
        try:
            output = self._run_git(repo_root, *args)
        except Exception as exc:
            step["status"] = "failed"
            step["error"] = type(exc).__name__
            raise
        step["status"] = "succeeded"
        return output

    def _failed_stage(self, operation_steps: list[dict]) -> str | None:
        for step in reversed(operation_steps):
            if step.get("status") == "failed":
                return step.get("stage")
        return None

    def _abort_revert(self, repo_root: Path) -> dict:
        result = subprocess.run(
            ["git", "revert", "--abort"],
            cwd=repo_root,
            check=False,
            text=True,
            capture_output=True,
            shell=False,
            timeout=10,
        )
        return {
            "revert_abort_attempted": True,
            "revert_abort_command": "git revert --abort",
            "revert_abort_succeeded": result.returncode == 0,
            "revert_abort_output_limited": (
                len(result.stdout.encode("utf-8", errors="replace")) > GIT_OUTPUT_LIMIT_BYTES
                or len(result.stderr.encode("utf-8", errors="replace")) > GIT_OUTPUT_LIMIT_BYTES
            ),
        }
