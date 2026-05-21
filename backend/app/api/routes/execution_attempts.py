from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.common import ErrorResponse
from app.schemas.execution import (
    CreateExecutionAttemptRequest,
    ExecutionArtifactResponse,
    ExecutionAttemptDetailResponse,
    ExecutionAttemptResponse,
    ExecutionLogResponse,
    ExecutionResultResponse,
    RuntimeAlphaPreflightResponse,
)
from app.services.execution_runtime_service import ExecutionAttemptView, ExecutionRuntimeService


router = APIRouter(tags=["execution-attempts"])

execution_runtime_service = ExecutionRuntimeService()


def _attempt_response(view: ExecutionAttemptView) -> ExecutionAttemptDetailResponse:
    attempt = view.attempt
    result = view.result
    result_metadata = result.result_metadata if result is not None and result.result_metadata else {}
    return ExecutionAttemptDetailResponse(
        attempt=ExecutionAttemptResponse(
            id=attempt.id,
            execution_request_id=attempt.execution_request_id,
            execution_operation_id=attempt.execution_operation_id,
            execution_approval_record_id=attempt.execution_approval_record_id,
            task_id=attempt.task_id,
            project_id=attempt.project_id,
            requested_action_class=attempt.requested_action_class,
            approved_context_hash=attempt.approved_context_hash,
            current_context_hash=attempt.current_context_hash,
            runtime_policy_version=attempt.runtime_policy_version,
            sandbox_root=attempt.sandbox_root,
            status=attempt.status,
            failure_reason=attempt.failure_reason,
            metadata=attempt.attempt_metadata,
            started_at=attempt.started_at,
            finished_at=attempt.finished_at,
            created_at=attempt.created_at,
            updated_at=attempt.updated_at,
        ),
        result=(
            ExecutionResultResponse(
                id=result.id,
                execution_attempt_id=result.execution_attempt_id,
                task_id=result.task_id,
                project_id=result.project_id,
                status=result.status,
                summary=result.summary,
                error_message=result.error_message,
                metadata=result.result_metadata,
                created_at=result.created_at,
            )
            if result is not None
            else None
        ),
        logs=[
            ExecutionLogResponse(
                id=log.id,
                execution_attempt_id=log.execution_attempt_id,
                sequence=log.sequence,
                level=log.level,
                message=log.message,
                metadata=log.log_metadata,
                created_at=log.created_at,
            )
            for log in view.logs
        ],
        artifacts=[
            ExecutionArtifactResponse(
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
            for artifact in view.artifacts
        ],
        preflight=RuntimeAlphaPreflightResponse(**view.preflight.__dict__),
        uses_agents=bool(result_metadata.get("agent_invocations")),
    )


@router.post(
    "/execution-requests/{request_id}/attempts",
    response_model=ExecutionAttemptDetailResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def create_execution_attempt(
    request_id: UUID,
    payload: CreateExecutionAttemptRequest | None = None,
    session: AsyncSession = Depends(get_session),
) -> ExecutionAttemptDetailResponse:
    view = await execution_runtime_service.create_runtime_alpha_attempt(
        session,
        request_id,
        source_metadata=payload.source_metadata if payload is not None else None,
    )
    return _attempt_response(view)


@router.get(
    "/execution-attempts/{attempt_id}",
    response_model=ExecutionAttemptDetailResponse,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def get_execution_attempt(
    attempt_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> ExecutionAttemptDetailResponse:
    view = await execution_runtime_service.get_attempt(session, attempt_id)
    return _attempt_response(view)
