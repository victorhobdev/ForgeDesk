from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.common import ErrorResponse
from app.schemas.execution import (
    CreatePatchProposalRequest,
    ExecutionArtifactResponse,
    PatchProposalResponse,
    UpdatePatchProposalReviewStatusRequest,
)
from app.services.patch_proposal_service import PatchProposalService, PatchProposalView


router = APIRouter(tags=["patch-proposals"])

patch_proposal_service = PatchProposalService()


def _patch_proposal_response(view: PatchProposalView) -> PatchProposalResponse:
    proposal = view.proposal
    artifact = view.artifact
    return PatchProposalResponse(
        id=proposal.id,
        task_id=proposal.task_id,
        project_id=proposal.project_id,
        execution_request_id=proposal.execution_request_id,
        execution_operation_id=proposal.execution_operation_id,
        execution_attempt_id=proposal.execution_attempt_id,
        execution_result_id=proposal.execution_result_id,
        execution_artifact_id=proposal.execution_artifact_id,
        context_hash=proposal.context_hash,
        current_context_hash=view.current_context_hash,
        effective_stale=view.effective_stale,
        status=proposal.status,
        title=proposal.title,
        summary=proposal.summary,
        diff_sha256=proposal.diff_sha256,
        diff_size_bytes=proposal.diff_size_bytes,
        file_count=proposal.file_count,
        changed_paths=proposal.changed_paths,
        allowed_paths=proposal.allowed_paths,
        metadata=proposal.proposal_metadata,
        artifact=ExecutionArtifactResponse(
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
        ),
        created_at=proposal.created_at,
        updated_at=proposal.updated_at,
    )


@router.post(
    "/execution-attempts/{attempt_id}/patch-proposals",
    response_model=PatchProposalResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def create_patch_proposal(
    attempt_id: UUID,
    payload: CreatePatchProposalRequest,
    session: AsyncSession = Depends(get_session),
) -> PatchProposalResponse:
    view = await patch_proposal_service.create_patch_proposal(
        session,
        attempt_id,
        title=payload.title,
        summary=payload.summary,
        unified_diff=payload.unified_diff,
        allowed_paths=payload.allowed_paths,
        source_metadata=payload.source_metadata,
    )
    return _patch_proposal_response(view)


@router.get(
    "/execution-attempts/{attempt_id}/patch-proposals",
    response_model=list[PatchProposalResponse],
    responses={404: {"model": ErrorResponse}},
)
async def list_patch_proposals_for_attempt(
    attempt_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> list[PatchProposalResponse]:
    views = await patch_proposal_service.list_patch_proposals_for_attempt(session, attempt_id)
    return [_patch_proposal_response(view) for view in views]


@router.get(
    "/patch-proposals/{proposal_id}",
    response_model=PatchProposalResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_patch_proposal(
    proposal_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> PatchProposalResponse:
    view = await patch_proposal_service.get_patch_proposal(session, proposal_id)
    return _patch_proposal_response(view)


@router.post(
    "/patch-proposals/{proposal_id}/review-status",
    response_model=PatchProposalResponse,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def update_patch_proposal_review_status(
    proposal_id: UUID,
    payload: UpdatePatchProposalReviewStatusRequest,
    session: AsyncSession = Depends(get_session),
) -> PatchProposalResponse:
    view = await patch_proposal_service.update_review_status(
        session,
        proposal_id,
        status=payload.status,
        reason=payload.reason,
    )
    return _patch_proposal_response(view)


@router.post(
    "/patch-proposals/{proposal_id}/staleness-check",
    response_model=PatchProposalResponse,
    responses={404: {"model": ErrorResponse}},
)
async def refresh_patch_proposal_staleness(
    proposal_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> PatchProposalResponse:
    view = await patch_proposal_service.refresh_staleness(session, proposal_id)
    return _patch_proposal_response(view)
