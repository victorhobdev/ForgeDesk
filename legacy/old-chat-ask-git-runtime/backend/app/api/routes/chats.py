from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.chat import ChatResponse, CreateChatRequest
from app.schemas.common import ErrorResponse
from app.services.chat_service import ChatService


router = APIRouter(tags=["chats"])

chat_service = ChatService()


@router.get(
    "/projects/{project_id}/chats",
    response_model=list[ChatResponse],
    responses={404: {"model": ErrorResponse}},
)
async def list_chats(project_id: UUID, session: AsyncSession = Depends(get_session)) -> list[ChatResponse]:
    chats = await chat_service.list_chats(session, project_id)
    return [ChatResponse.model_validate(chat, from_attributes=True) for chat in chats]


@router.post(
    "/projects/{project_id}/chats",
    response_model=ChatResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def create_chat(
    project_id: UUID,
    payload: CreateChatRequest,
    session: AsyncSession = Depends(get_session),
) -> ChatResponse:
    chat = await chat_service.create_chat(session, project_id, payload.title)
    return ChatResponse.model_validate(chat, from_attributes=True)


@router.get(
    "/chats/{chat_id}",
    response_model=ChatResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_chat(chat_id: UUID, session: AsyncSession = Depends(get_session)) -> ChatResponse:
    chat = await chat_service.get_chat(session, chat_id)
    return ChatResponse.model_validate(chat, from_attributes=True)
