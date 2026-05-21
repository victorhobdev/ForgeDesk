from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.common import ErrorResponse
from app.schemas.execution import CreatePatchReviewRequest, ExecutionArtifactResponse, PatchReviewResponse
from app.services.patch_review_service import PatchReviewService, PatchReviewView


router = APIRouter(tags=["patch-reviews"])

patch_review_service = PatchReviewService()


def _patch_review_response(view: PatchReviewView) -> PatchReviewResponse:
    review = view.review
    artifact = view.review_artifact
    return PatchReviewResponse(
        id=review.id,
        patch_proposal_id=review.patch_proposal_id,
        task_id=review.task_id,
        project_id=review.project_id,
        execution_attempt_id=review.execution_attempt_id,
        execution_result_id=review.execution_result_id,
        review_artifact_id=review.review_artifact_id,
        context_hash=review.context_hash,
        current_context_hash=view.current_context_hash,
        effective_stale=view.effective_stale,
        reviewer_role=review.reviewer_role,
        decision=review.decision,
        recommended_proposal_status=review.recommended_proposal_status,
        findings=review.findings,
        metadata=review.review_metadata,
        proposal_status_after_review=view.proposal.status,
        review_artifact=ExecutionArtifactResponse(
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
        created_at=review.created_at,
    )


@router.post(
    "/patch-proposals/{proposal_id}/reviews",
    response_model=PatchReviewResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def create_patch_review(
    proposal_id: UUID,
    payload: CreatePatchReviewRequest | None = None,
    session: AsyncSession = Depends(get_session),
) -> PatchReviewResponse:
    view = await patch_review_service.review_patch_proposal(
        session,
        proposal_id,
        reviewer_role=payload.reviewer_role if payload is not None else "reviewer_agent",
        source_metadata=payload.source_metadata if payload is not None else None,
    )
    return _patch_review_response(view)


@router.get(
    "/patch-reviews/{review_id}",
    response_model=PatchReviewResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_patch_review(
    review_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> PatchReviewResponse:
    view = await patch_review_service.get_patch_review(session, review_id)
    return _patch_review_response(view)
