from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.common import ErrorResponse
from app.schemas.execution import (
    CreateGitDeliveryRequest,
    CreateGitDeliveryRollbackRequest,
    CreateRemotePullRequestPr,
    ExecutionArtifactResponse,
    GitDeliveryResponse,
    GitDeliveryRollbackResponse,
    MergeRemotePullRequest,
    PrepareRemotePullRequest,
    PushRemotePullRequest,
    ReconcileRemotePullRequest,
    RefreshRemotePullRequestStatus,
    RemotePrMergeReadinessResponse,
    RemotePrMergeResponse,
    RemotePullRequestResponse,
    RemotePrReadinessResponse,
    ResolveRemotePrManualCleanup,
    ValidateRemotePullRequest,
)
from app.services.git_delivery_service import (
    GitDeliveryRollbackView,
    GitDeliveryService,
    GitDeliveryView,
    RemotePrMergeReadinessView,
    RemotePrMergeView,
    RemotePullRequestView,
    RemotePrReadinessView,
)


router = APIRouter(tags=["git-delivery"])

git_delivery_service = GitDeliveryService()


def _git_delivery_response(view: GitDeliveryView) -> GitDeliveryResponse:
    delivery = view.delivery
    metadata = delivery.delivery_metadata or {}
    return GitDeliveryResponse(
        id=delivery.id,
        patch_application_id=delivery.patch_application_id,
        patch_proposal_id=delivery.patch_proposal_id,
        task_id=delivery.task_id,
        project_id=delivery.project_id,
        context_hash=delivery.context_hash,
        current_context_hash=view.current_context_hash,
        effective_stale=view.effective_stale,
        status=delivery.status,
        branch_name=delivery.branch_name,
        commit_sha=delivery.commit_sha,
        commit_message=delivery.commit_message,
        changed_paths=delivery.changed_paths,
        metadata=delivery.delivery_metadata,
        pushes=bool(metadata.get("pushes")),
        creates_remote_pr=bool(metadata.get("creates_remote_pr")),
        deploys=bool(metadata.get("deploys")),
        created_at=delivery.created_at,
        updated_at=delivery.updated_at,
    )


def _artifact_response(artifact) -> ExecutionArtifactResponse | None:
    if artifact is None:
        return None
    return ExecutionArtifactResponse(
        id=artifact.id,
        execution_attempt_id=artifact.execution_attempt_id,
        task_id=artifact.task_id,
        project_id=artifact.project_id,
        kind=artifact.kind,
        name=artifact.name,
        path=artifact.path,
        content_type=artifact.content_type,
        size_bytes=artifact.size_bytes,
        sha256=artifact.sha256,
        metadata=artifact.artifact_metadata,
        created_at=artifact.created_at,
    )


def _git_delivery_rollback_response(view: GitDeliveryRollbackView) -> GitDeliveryRollbackResponse:
    rollback = view.rollback
    metadata = rollback.rollback_metadata or {}
    return GitDeliveryRollbackResponse(
        id=rollback.id,
        git_delivery_id=rollback.git_delivery_id,
        patch_application_id=rollback.patch_application_id,
        patch_proposal_id=rollback.patch_proposal_id,
        task_id=rollback.task_id,
        project_id=rollback.project_id,
        rollback_artifact_id=rollback.rollback_artifact_id,
        context_hash=rollback.context_hash,
        current_context_hash=view.current_context_hash,
        effective_stale=view.effective_stale,
        status=rollback.status,
        branch_name=rollback.branch_name,
        original_commit_sha=rollback.original_commit_sha,
        revert_commit_sha=rollback.revert_commit_sha,
        approved_by=rollback.approved_by,
        changed_paths=rollback.changed_paths,
        metadata=rollback.rollback_metadata,
        rollback_artifact=_artifact_response(view.rollback_artifact),
        pushes=bool(metadata.get("pushes")),
        creates_remote_pr=bool(metadata.get("creates_remote_pr")),
        deploys=bool(metadata.get("deploys")),
        created_at=rollback.created_at,
        updated_at=rollback.updated_at,
    )


def _remote_pr_readiness_response(view: RemotePrReadinessView) -> RemotePrReadinessResponse:
    delivery = view.delivery
    return RemotePrReadinessResponse(
        git_delivery_id=delivery.id,
        task_id=delivery.task_id,
        project_id=delivery.project_id,
        branch_name=delivery.branch_name,
        commit_sha=delivery.commit_sha,
        current_context_hash=view.current_context_hash,
        delivery_context_hash=delivery.context_hash,
        effective_stale=view.effective_stale,
        credential_present=view.credential_present,
        credential_configured=view.credential_configured,
        credential_validated_remotely=view.credential_validated_remotely,
        remote_permission_validated=view.remote_permission_validated,
        credential_provider_name=view.credential_provider_name,
        credential_masked_identifier=view.credential_masked_identifier,
        readiness_scope=view.readiness_scope,
        warning=view.warning,
        remote_name=view.remote_name,
        remote_url_sanitized=view.remote_url_sanitized,
        source_branch=view.source_branch,
        target_branch=view.target_branch,
        target_branch_validated_remotely=view.target_branch_validated_remotely,
        source_branch_conflict_checked=view.source_branch_conflict_checked,
        remote_validation_scope=view.remote_validation_scope,
        remote_validation_status=view.remote_validation_status,
        remote_validation_checked_at=view.remote_validation_checked_at,
        remote_validation_warnings=view.remote_validation_warnings,
        remote_validation_blockers=view.remote_validation_blockers,
        calls_remote=view.calls_remote,
        mutates_remote=view.mutates_remote,
        uses_shell=view.uses_shell,
        ready=view.ready,
        blockers=view.blockers,
        checks=view.checks,
    )


def _remote_pull_request_response(view: RemotePullRequestView) -> RemotePullRequestResponse:
    remote_pr = view.remote_pr
    metadata = remote_pr.remote_pr_metadata or {}
    return RemotePullRequestResponse(
        id=remote_pr.id,
        git_delivery_id=remote_pr.git_delivery_id,
        task_id=remote_pr.task_id,
        project_id=remote_pr.project_id,
        status=remote_pr.status,
        readiness_snapshot=remote_pr.readiness_snapshot,
        context_hash=remote_pr.context_hash,
        current_context_hash=view.current_context_hash,
        effective_stale=view.effective_stale,
        remote_name=remote_pr.remote_name,
        remote_url_sanitized=remote_pr.remote_url_sanitized,
        source_branch=remote_pr.source_branch,
        target_branch=remote_pr.target_branch,
        commit_sha=remote_pr.commit_sha,
        credential_provider_name=remote_pr.credential_provider_name,
        credential_masked_identifier=remote_pr.credential_masked_identifier,
        credential_configured=remote_pr.credential_configured,
        credential_validated_remotely=remote_pr.credential_validated_remotely,
        remote_permission_validated=remote_pr.remote_permission_validated,
        target_branch_validated_remotely=remote_pr.target_branch_validated_remotely,
        source_branch_conflict_checked=remote_pr.source_branch_conflict_checked,
        remote_validation_scope=remote_pr.remote_validation_scope,
        remote_validation_status=remote_pr.remote_validation_status,
        remote_validation_snapshot=remote_pr.remote_validation_snapshot,
        remote_validation_checked_at=remote_pr.remote_validation_checked_at,
        push_performed=remote_pr.push_performed,
        pushed_at=remote_pr.pushed_at,
        remote_branch=remote_pr.remote_branch,
        remote_commit_sha=remote_pr.remote_commit_sha,
        push_status=remote_pr.push_status,
        remote_branch_residual=remote_pr.remote_branch_residual,
        push_artifact_id=remote_pr.push_artifact_id,
        push_artifact=_artifact_response(view.push_artifact),
        provider=remote_pr.provider,
        pr_created=remote_pr.pr_created,
        pr_created_at=remote_pr.pr_created_at,
        pr_url=remote_pr.pr_url,
        pr_number=remote_pr.pr_number,
        remote_pr_id=remote_pr.remote_pr_id,
        pr_title=remote_pr.pr_title,
        pr_body_artifact_id=remote_pr.pr_body_artifact_id,
        pr_body_artifact=_artifact_response(view.pr_body_artifact),
        pr_creation_status=remote_pr.pr_creation_status,
        pr_remote_state=remote_pr.pr_remote_state,
        pr_merged=remote_pr.pr_merged,
        pr_review_status=remote_pr.pr_review_status,
        pr_checks_status=remote_pr.pr_checks_status,
        pr_status_snapshot=remote_pr.pr_status_snapshot,
        pr_status_checked_at=remote_pr.pr_status_checked_at,
        reconciliation_status=remote_pr.reconciliation_status or "not_checked",
        reconciliation_snapshot=remote_pr.reconciliation_snapshot,
        reconciliation_checked_at=remote_pr.reconciliation_checked_at,
        reconciliation_remote_branch_exists=remote_pr.reconciliation_remote_branch_exists,
        manual_resolution_note=remote_pr.manual_resolution_note,
        manual_resolved_at=remote_pr.manual_resolved_at,
        manual_resolved_by=remote_pr.manual_resolved_by,
        merge_status=remote_pr.merge_status or "merge_not_ready",
        merge_method=remote_pr.merge_method,
        merge_commit_sha=remote_pr.merge_commit_sha,
        merged_at=remote_pr.merged_at,
        merge_snapshot=remote_pr.merge_snapshot,
        merge_checked_at=remote_pr.merge_checked_at,
        merge_artifact_id=remote_pr.merge_artifact_id,
        merge_artifact=None,
        failure_stage=remote_pr.failure_stage,
        failure_reason=remote_pr.failure_reason,
        manual_cleanup_required=remote_pr.manual_cleanup_required,
        metadata=remote_pr.remote_pr_metadata,
        calls_remote=bool(metadata.get("calls_remote")),
        mutates_remote=bool(metadata.get("mutates_remote")),
        uses_shell=bool(metadata.get("uses_shell")),
        pushes=bool(metadata.get("pushes")),
        creates_remote_pr=bool(metadata.get("creates_remote_pr")),
        deploys=bool(metadata.get("deploys")),
        remote_creation_enabled=bool(metadata.get("remote_creation_enabled")),
        created_at=remote_pr.created_at,
        updated_at=remote_pr.updated_at,
    )


def _remote_pr_merge_readiness_response(view: RemotePrMergeReadinessView) -> RemotePrMergeReadinessResponse:
    remote_pr = view.remote_pr
    return RemotePrMergeReadinessResponse(
        remote_pr_id=remote_pr.id,
        git_delivery_id=remote_pr.git_delivery_id,
        task_id=remote_pr.task_id,
        project_id=remote_pr.project_id,
        policy_version=view.policy_version,
        status=view.status,
        merge_enabled=view.merge_enabled,
        merge_action_available=view.merge_action_available,
        deploy_enabled=view.deploy_enabled,
        blockers=view.blockers,
        warnings=view.warnings,
        checks=view.checks,
        required_checks=view.required_checks,
        required_reviews=view.required_reviews,
        latest_remote_status_snapshot=view.latest_remote_status_snapshot,
        expected_head_sha=view.expected_head_sha,
        source_branch=view.source_branch,
        target_branch=view.target_branch,
        allowed_merge_methods=view.allowed_merge_methods,
        default_merge_method=view.default_merge_method,
        confirmation_required=view.confirmation_required,
        confirmation_phrase=view.confirmation_phrase,
        pr_url=remote_pr.pr_url,
        pr_number=remote_pr.pr_number,
        pr_remote_state=remote_pr.pr_remote_state,
        pr_merged=remote_pr.pr_merged,
        pr_review_status=remote_pr.pr_review_status,
        pr_checks_status=remote_pr.pr_checks_status,
        pr_status_checked_at=remote_pr.pr_status_checked_at,
        calls_remote=False,
        mutates_remote=False,
        uses_shell=False,
        uses_cli=False,
        pushes=False,
        creates_remote_pr=False,
        deploys=False,
    )


def _remote_pr_merge_response(view: RemotePrMergeView) -> RemotePrMergeResponse:
    remote_pr = view.remote_pr
    metadata = remote_pr.remote_pr_metadata or {}
    return RemotePrMergeResponse(
        remote_pr_id=remote_pr.id,
        git_delivery_id=remote_pr.git_delivery_id,
        task_id=remote_pr.task_id,
        project_id=remote_pr.project_id,
        policy_version=view.policy_version,
        status=remote_pr.status,
        merge_status=remote_pr.merge_status or "merge_not_ready",
        merge_method=remote_pr.merge_method,
        merge_commit_sha=remote_pr.merge_commit_sha,
        merged_at=remote_pr.merged_at,
        merge_snapshot=remote_pr.merge_snapshot,
        merge_checked_at=remote_pr.merge_checked_at,
        merge_artifact=_artifact_response(view.merge_artifact),
        blockers=view.blockers,
        warnings=view.warnings,
        calls_remote=bool(metadata.get("calls_remote")),
        mutates_remote=bool(metadata.get("mutates_remote")),
        uses_shell=bool(metadata.get("uses_shell")),
        uses_cli=bool(metadata.get("uses_cli")),
        pushes=bool(metadata.get("pushes")),
        creates_remote_pr=bool(metadata.get("creates_remote_pr")),
        deploys=bool(metadata.get("deploys")),
    )


@router.post(
    "/patch-applications/{application_id}/git-deliveries",
    response_model=GitDeliveryResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def create_git_delivery(
    application_id: UUID,
    payload: CreateGitDeliveryRequest,
    session: AsyncSession = Depends(get_session),
) -> GitDeliveryResponse:
    view = await git_delivery_service.create_git_delivery(
        session,
        application_id,
        approved_for_git=payload.approved_for_git,
        branch_name=payload.branch_name,
        commit_message=payload.commit_message,
        run_local_tests=payload.run_local_tests,
    )
    return _git_delivery_response(view)


@router.get(
    "/git-deliveries/{delivery_id}",
    response_model=GitDeliveryResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_git_delivery(
    delivery_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> GitDeliveryResponse:
    view = await git_delivery_service.get_git_delivery(session, delivery_id)
    return _git_delivery_response(view)


@router.post(
    "/git-deliveries/{delivery_id}/rollback",
    response_model=GitDeliveryRollbackResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def rollback_git_delivery(
    delivery_id: UUID,
    payload: CreateGitDeliveryRollbackRequest,
    session: AsyncSession = Depends(get_session),
) -> GitDeliveryRollbackResponse:
    view = await git_delivery_service.rollback_git_delivery(
        session,
        delivery_id,
        approved_for_rollback=payload.approved_for_rollback,
        approved_by=payload.approved_by,
        source_metadata=payload.source_metadata,
    )
    return _git_delivery_rollback_response(view)


@router.get(
    "/git-deliveries/{delivery_id}/remote-pr-readiness",
    response_model=RemotePrReadinessResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_remote_pr_readiness(
    delivery_id: UUID,
    remote_name: str = "origin",
    target_branch: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> RemotePrReadinessResponse:
    view = await git_delivery_service.preview_remote_pr_readiness(
        session,
        delivery_id,
        remote_name=remote_name,
        target_branch=target_branch,
    )
    return _remote_pr_readiness_response(view)


@router.post(
    "/git-deliveries/{delivery_id}/remote-prs/prepare",
    response_model=RemotePullRequestResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def prepare_remote_pr(
    delivery_id: UUID,
    payload: PrepareRemotePullRequest,
    session: AsyncSession = Depends(get_session),
) -> RemotePullRequestResponse:
    view = await git_delivery_service.prepare_remote_pr(
        session,
        delivery_id,
        remote_name=payload.remote_name,
        target_branch=payload.target_branch,
        source_metadata=payload.source_metadata,
    )
    return _remote_pull_request_response(view)


@router.post(
    "/remote-prs/{remote_pr_id}/create-pr",
    response_model=RemotePullRequestResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def create_remote_pr(
    remote_pr_id: UUID,
    payload: CreateRemotePullRequestPr,
    session: AsyncSession = Depends(get_session),
) -> RemotePullRequestResponse:
    view = await git_delivery_service.create_remote_pr(
        session,
        remote_pr_id,
        confirm_remote_pr_creation=payload.confirm_remote_pr_creation,
        payload_remote_pr_id=payload.remote_pr_id,
        git_delivery_id=payload.git_delivery_id,
        expected_remote_branch=payload.expected_remote_branch,
        expected_remote_commit_sha=payload.expected_remote_commit_sha,
        expected_target_branch=payload.expected_target_branch,
        expected_provider=payload.expected_provider,
        title=payload.title,
        body=payload.body,
        confirmation_phrase=payload.confirmation_phrase,
        source_metadata=payload.source_metadata,
    )
    return _remote_pull_request_response(view)


@router.post(
    "/remote-prs/{remote_pr_id}/refresh-status",
    response_model=RemotePullRequestResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def refresh_remote_pr_status(
    remote_pr_id: UUID,
    payload: RefreshRemotePullRequestStatus,
    session: AsyncSession = Depends(get_session),
) -> RemotePullRequestResponse:
    view = await git_delivery_service.refresh_remote_pr_status(
        session,
        remote_pr_id,
        source_metadata=payload.source_metadata,
    )
    return _remote_pull_request_response(view)


@router.get(
    "/remote-prs/{remote_pr_id}/merge-readiness",
    response_model=RemotePrMergeReadinessResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_remote_pr_merge_readiness(
    remote_pr_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> RemotePrMergeReadinessResponse:
    view = await git_delivery_service.get_remote_pr_merge_readiness(session, remote_pr_id)
    return _remote_pr_merge_readiness_response(view)


@router.post(
    "/remote-prs/{remote_pr_id}/merge",
    response_model=RemotePrMergeResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def merge_remote_pr(
    remote_pr_id: UUID,
    payload: MergeRemotePullRequest,
    session: AsyncSession = Depends(get_session),
) -> RemotePrMergeResponse:
    view = await git_delivery_service.merge_remote_pr(
        session,
        remote_pr_id,
        confirm_remote_merge=payload.confirm_remote_merge,
        expected_remote_pr_id=payload.expected_remote_pr_id,
        expected_pr_number=payload.expected_pr_number,
        expected_source_branch=payload.expected_source_branch,
        expected_target_branch=payload.expected_target_branch,
        expected_head_sha=payload.expected_head_sha,
        expected_merge_method=payload.expected_merge_method,
        confirmation_phrase=payload.confirmation_phrase,
        source_metadata=payload.source_metadata,
    )
    return _remote_pr_merge_response(view)


@router.post(
    "/remote-prs/{remote_pr_id}/reconcile-remote",
    response_model=RemotePullRequestResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def reconcile_remote_pr(
    remote_pr_id: UUID,
    payload: ReconcileRemotePullRequest,
    session: AsyncSession = Depends(get_session),
) -> RemotePullRequestResponse:
    view = await git_delivery_service.reconcile_remote_pr(
        session,
        remote_pr_id,
        source_metadata=payload.source_metadata,
    )
    return _remote_pull_request_response(view)


@router.post(
    "/remote-prs/{remote_pr_id}/resolve-manual-cleanup",
    response_model=RemotePullRequestResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def resolve_remote_pr_manual_cleanup(
    remote_pr_id: UUID,
    payload: ResolveRemotePrManualCleanup,
    session: AsyncSession = Depends(get_session),
) -> RemotePullRequestResponse:
    view = await git_delivery_service.resolve_remote_pr_manual_cleanup(
        session,
        remote_pr_id,
        confirm_manual_resolution=payload.confirm_manual_resolution,
        payload_remote_pr_id=payload.remote_pr_id,
        resolution_note=payload.resolution_note,
        resolved_by=payload.resolved_by,
        confirmation_phrase=payload.confirmation_phrase,
        source_metadata=payload.source_metadata,
    )
    return _remote_pull_request_response(view)


@router.post(
    "/git-deliveries/{delivery_id}/remote-prs/validate-remote",
    response_model=RemotePullRequestResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def validate_remote_pr(
    delivery_id: UUID,
    payload: ValidateRemotePullRequest,
    session: AsyncSession = Depends(get_session),
) -> RemotePullRequestResponse:
    view = await git_delivery_service.validate_remote_pr_read_only(
        session,
        delivery_id,
        remote_name=payload.remote_name,
        target_branch=payload.target_branch,
        source_metadata=payload.source_metadata,
    )
    return _remote_pull_request_response(view)


@router.post(
    "/remote-prs/{remote_pr_id}/push",
    response_model=RemotePullRequestResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def push_remote_pr(
    remote_pr_id: UUID,
    payload: PushRemotePullRequest,
    session: AsyncSession = Depends(get_session),
) -> RemotePullRequestResponse:
    view = await git_delivery_service.push_remote_pr(
        session,
        remote_pr_id,
        confirm_remote_mutation=payload.confirm_remote_mutation,
        payload_remote_pr_id=payload.remote_pr_id,
        git_delivery_id=payload.git_delivery_id,
        expected_commit_sha=payload.expected_commit_sha,
        expected_source_branch=payload.expected_source_branch,
        expected_target_branch=payload.expected_target_branch,
        expected_remote_name=payload.expected_remote_name,
        confirmation_phrase=payload.confirmation_phrase,
        source_metadata=payload.source_metadata,
    )
    return _remote_pull_request_response(view)
