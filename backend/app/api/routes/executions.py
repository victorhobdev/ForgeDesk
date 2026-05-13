from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.common import ErrorResponse
from app.schemas.execution import CreateExecutionRequest, ExecutionResponse
from app.services.execution_service import ExecutionService


router = APIRouter(tags=["executions"])


def get_execution_service() -> ExecutionService:
    return ExecutionService()


@router.post(
    "/executions",
    response_model=ExecutionResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}},
)
async def create_execution(
    payload: CreateExecutionRequest,
    session: AsyncSession = Depends(get_session),
) -> ExecutionResponse:
    execution = await get_execution_service().create_execution(
        session,
        chat_id=payload.chat_id,
        project_id=payload.project_id,
        mode=payload.mode,
        goal=payload.goal,
        model=payload.model,
    )
    return ExecutionResponse.model_validate(execution, from_attributes=True)


@router.get(
    "/executions/{execution_id}",
    response_model=ExecutionResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_execution(execution_id: UUID, session: AsyncSession = Depends(get_session)) -> ExecutionResponse:
    execution = await get_execution_service().get_execution(session, execution_id)
    return ExecutionResponse.model_validate(execution, from_attributes=True)


@router.get(
    "/chats/{chat_id}/executions",
    response_model=list[ExecutionResponse],
    responses={404: {"model": ErrorResponse}},
)
async def list_chat_executions(chat_id: UUID, session: AsyncSession = Depends(get_session)) -> list[ExecutionResponse]:
    executions = await get_execution_service().list_chat_executions(session, chat_id)
    return [ExecutionResponse.model_validate(execution, from_attributes=True) for execution in executions]


@router.post(
    "/executions/{execution_id}/refresh",
    response_model=ExecutionResponse,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 502: {"model": ErrorResponse}},
)
async def refresh_execution(execution_id: UUID, session: AsyncSession = Depends(get_session)) -> ExecutionResponse:
    execution = await get_execution_service().refresh_execution(session, execution_id)
    return ExecutionResponse.model_validate(execution, from_attributes=True)
