from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.common import ErrorResponse
from app.schemas.execution import (
    CreatePatchApplicationRequest,
    ExecutionArtifactResponse,
    PatchApplicationResponse,
    RollbackPatchApplicationRequest,
)
from app.services.patch_application_service import PatchApplicationService, PatchApplicationView


router = APIRouter(tags=["patch-applications"])

patch_application_service = PatchApplicationService()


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


def _patch_application_response(view: PatchApplicationView) -> PatchApplicationResponse:
    application = view.application
    return PatchApplicationResponse(
        id=application.id,
        patch_proposal_id=application.patch_proposal_id,
        task_id=application.task_id,
        project_id=application.project_id,
        execution_attempt_id=application.execution_attempt_id,
        execution_result_id=application.execution_result_id,
        patch_artifact_id=application.patch_artifact_id,
        backup_artifact_id=application.backup_artifact_id,
        result_artifact_id=application.result_artifact_id,
        rollback_artifact_id=application.rollback_artifact_id,
        context_hash=application.context_hash,
        current_context_hash=view.current_context_hash,
        effective_stale=view.effective_stale,
        status=application.status,
        approved_by=application.approved_by,
        changed_paths=application.changed_paths,
        rollback_available=application.rollback_available,
        rollback_performed=application.rollback_performed,
        metadata=application.application_metadata,
        patch_artifact=_artifact_response(view.patch_artifact),
        backup_artifact=_artifact_response(view.backup_artifact),
        result_artifact=_artifact_response(view.result_artifact),
        rollback_artifact=_artifact_response(view.rollback_artifact),
        created_at=application.created_at,
        updated_at=application.updated_at,
    )


@router.post(
    "/patch-proposals/{proposal_id}/applications",
    response_model=PatchApplicationResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def create_patch_application(
    proposal_id: UUID,
    payload: CreatePatchApplicationRequest,
    session: AsyncSession = Depends(get_session),
) -> PatchApplicationResponse:
    view = await patch_application_service.apply_patch_proposal(
        session,
        proposal_id,
        approved_for_application=payload.approved_for_application,
        approved_by=payload.approved_by,
        source_metadata=payload.source_metadata,
    )
    return _patch_application_response(view)


@router.get(
    "/patch-applications/{application_id}",
    response_model=PatchApplicationResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_patch_application(
    application_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> PatchApplicationResponse:
    view = await patch_application_service.get_patch_application(session, application_id)
    return _patch_application_response(view)


@router.post(
    "/patch-applications/{application_id}/rollback",
    response_model=PatchApplicationResponse,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def rollback_patch_application(
    application_id: UUID,
    payload: RollbackPatchApplicationRequest,
    session: AsyncSession = Depends(get_session),
) -> PatchApplicationResponse:
    view = await patch_application_service.rollback_patch_application(
        session,
        application_id,
        approved_for_rollback=payload.approved_for_rollback,
        approved_by=payload.approved_by,
    )
    return _patch_application_response(view)
