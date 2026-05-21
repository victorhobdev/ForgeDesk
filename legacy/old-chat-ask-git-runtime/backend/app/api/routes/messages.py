from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.ask import AskRequest, AskResponse
from app.schemas.common import ErrorResponse
from app.schemas.message import CreateMessageRequest, CreateMessageResponse, MessageResponse
from app.services.ask_service import AskService
from app.services.message_service import MessageService


router = APIRouter(tags=["messages"])

message_service = MessageService()


def get_ask_service() -> AskService:
    return AskService()


@router.get(
    "/chats/{chat_id}/messages",
    response_model=list[MessageResponse],
    responses={404: {"model": ErrorResponse}},
)
async def list_messages(chat_id: UUID, session: AsyncSession = Depends(get_session)) -> list[MessageResponse]:
    messages = await message_service.list_messages(session, chat_id)
    return [MessageResponse.model_validate(message, from_attributes=True) for message in messages]


@router.post(
    "/chats/{chat_id}/messages",
    response_model=CreateMessageResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}},
)
async def create_message(
    chat_id: UUID,
    payload: CreateMessageRequest,
    session: AsyncSession = Depends(get_session),
) -> CreateMessageResponse:
    message = await message_service.create_message(session, chat_id, payload)
    return CreateMessageResponse(message=MessageResponse.model_validate(message, from_attributes=True))


@router.post(
    "/chats/{chat_id}/ask",
    response_model=AskResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}},
)
async def ask_chat(
    chat_id: UUID,
    payload: AskRequest,
    session: AsyncSession = Depends(get_session),
    ask_service: AskService = Depends(get_ask_service),
) -> AskResponse:
    result = await ask_service.ask(session, chat_id, payload)
    return AskResponse(
        user_message=MessageResponse.model_validate(result.user_message, from_attributes=True),
        assistant_message=MessageResponse.model_validate(result.assistant_message, from_attributes=True),
        provider=result.provider,
        used_context_files=result.used_context_files,
    )
