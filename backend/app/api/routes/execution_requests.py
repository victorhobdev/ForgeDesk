from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.common import ErrorResponse
from app.schemas.execution import (
    CreateExecutionRequestIntentRequest,
    ExecutionApprovalRecordResponse,
    ExecutionIntentResponse,
    ExecutionIntentStaleFlagsResponse,
    ExecutionOperationResponse,
    ExecutionRequestResponse,
)
from app.services.execution_intent_service import ExecutionIntentService, ExecutionIntentView


router = APIRouter(tags=["execution-requests"])

execution_intent_service = ExecutionIntentService()


def _execution_intent_response(view: ExecutionIntentView) -> ExecutionIntentResponse:
    return ExecutionIntentResponse(
        request=ExecutionRequestResponse.model_validate(view.request, from_attributes=True),
        approval_record=ExecutionApprovalRecordResponse.model_validate(
            view.approval_record,
            from_attributes=True,
        ),
        planned_operation=ExecutionOperationResponse.model_validate(
            view.operation,
            from_attributes=True,
        ),
        stale_flags=ExecutionIntentStaleFlagsResponse(
            current_context_hash=view.stale_flags.current_context_hash,
            approved_context_hash=view.stale_flags.approved_context_hash,
            approval_record_stale=view.stale_flags.approval_record_stale,
            request_stale=view.stale_flags.request_stale,
            operation_stale=view.stale_flags.operation_stale,
            effective_stale=view.stale_flags.effective_stale,
        ),
    )


@router.post(
    "/tasks/{task_id}/execution-requests",
    response_model=ExecutionIntentResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def create_execution_request(
    task_id: UUID,
    payload: CreateExecutionRequestIntentRequest,
    session: AsyncSession = Depends(get_session),
) -> ExecutionIntentResponse:
    view = await execution_intent_service.create_execution_request(
        session,
        task_id,
        requested_action_class=payload.requested_action_class,
        source_metadata=payload.source_metadata,
    )
    return _execution_intent_response(view)


@router.get(
    "/tasks/{task_id}/execution-requests",
    response_model=list[ExecutionIntentResponse],
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def list_execution_requests(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> list[ExecutionIntentResponse]:
    views = await execution_intent_service.list_execution_requests(session, task_id)
    return [_execution_intent_response(view) for view in views]


@router.get(
    "/execution-requests/{request_id}",
    response_model=ExecutionIntentResponse,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def get_execution_request(
    request_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> ExecutionIntentResponse:
    view = await execution_intent_service.get_execution_request(session, request_id)
    return _execution_intent_response(view)
