from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.common import ErrorResponse
from app.schemas.execution import CreateLocalCheckRunRequest, ExecutionArtifactResponse, LocalCheckRunResponse
from app.services.local_check_service import LocalCheckRunView, LocalCheckService


router = APIRouter(tags=["local-checks"])

local_check_service = LocalCheckService()


def _artifact_response(artifact) -> ExecutionArtifactResponse:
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


def _local_check_response(view: LocalCheckRunView) -> LocalCheckRunResponse:
    check_run = view.check_run
    return LocalCheckRunResponse(
        id=check_run.id,
        task_id=check_run.task_id,
        project_id=check_run.project_id,
        patch_application_id=check_run.patch_application_id,
        git_delivery_id=check_run.git_delivery_id,
        execution_attempt_id=check_run.execution_attempt_id,
        execution_result_id=check_run.execution_result_id,
        check_artifact_id=check_run.check_artifact_id,
        context_hash=check_run.context_hash,
        current_context_hash=view.current_context_hash,
        effective_stale=view.effective_stale,
        target_type=check_run.target_type,
        check_name=check_run.check_name,
        status=check_run.status,
        summary=check_run.summary,
        metadata=check_run.check_metadata,
        artifact=_artifact_response(view.artifact),
        created_at=check_run.created_at,
    )


@router.post(
    "/patch-applications/{application_id}/local-checks",
    response_model=LocalCheckRunResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def create_patch_application_local_check(
    application_id: UUID,
    payload: CreateLocalCheckRunRequest,
    session: AsyncSession = Depends(get_session),
) -> LocalCheckRunResponse:
    view = await local_check_service.run_for_patch_application(
        session,
        application_id,
        check_name=payload.check_name,
        source_metadata=payload.source_metadata,
    )
    return _local_check_response(view)


@router.post(
    "/git-deliveries/{delivery_id}/local-checks",
    response_model=LocalCheckRunResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def create_git_delivery_local_check(
    delivery_id: UUID,
    payload: CreateLocalCheckRunRequest,
    session: AsyncSession = Depends(get_session),
) -> LocalCheckRunResponse:
    view = await local_check_service.run_for_git_delivery(
        session,
        delivery_id,
        check_name=payload.check_name,
        source_metadata=payload.source_metadata,
    )
    return _local_check_response(view)


@router.get(
    "/local-checks/{check_run_id}",
    response_model=LocalCheckRunResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_local_check(
    check_run_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> LocalCheckRunResponse:
    view = await local_check_service.get_check_run(session, check_run_id)
    return _local_check_response(view)
