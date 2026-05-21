from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError, ValidationError
from app.models.chat import Chat
from app.models.message import Message
from app.schemas.common import MessageRole
from app.schemas.message import CreateMessageRequest


class MessageService:
    async def list_messages(self, session: AsyncSession, chat_id: UUID) -> list[Message]:
        await self._ensure_chat_exists(session, chat_id)
        result = await session.execute(
            select(Message)
            .where(Message.chat_id == chat_id)
            .order_by(Message.created_at.asc(), Message.id.asc())
        )
        return list(result.scalars().all())

    async def create_message(self, session: AsyncSession, chat_id: UUID, data: CreateMessageRequest) -> Message:
        await self._ensure_chat_exists(session, chat_id)

        if data.role is not MessageRole.USER:
            raise ValidationError("role must be 'user' for public message creation.")

        message = Message(chat_id=chat_id, role=data.role.value, content=data.content, metadata_json=None)
        session.add(message)
        await session.commit()
        await session.refresh(message)
        return message

    async def get_chat(self, session: AsyncSession, chat_id: UUID) -> Chat:
        chat = await session.get(Chat, chat_id)
        if chat is None:
            raise NotFoundError(f"chat not found: {chat_id}")
        return chat

    async def _ensure_chat_exists(self, session: AsyncSession, chat_id: UUID) -> None:
        await self.get_chat(session, chat_id)
