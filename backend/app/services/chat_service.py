from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models.chat import Chat
from app.models.project import Project


class ChatService:
    async def list_chats(self, session: AsyncSession, project_id: UUID) -> list[Chat]:
        await self._ensure_project_exists(session, project_id)
        result = await session.execute(
            select(Chat)
            .where(Chat.project_id == project_id)
            .order_by(Chat.created_at.asc(), Chat.id.asc())
        )
        return list(result.scalars().all())

    async def get_chat(self, session: AsyncSession, chat_id: UUID) -> Chat:
        chat = await session.get(Chat, chat_id)
        if chat is None:
            raise NotFoundError(f"chat not found: {chat_id}")
        return chat

    async def create_chat(self, session: AsyncSession, project_id: UUID, title: str) -> Chat:
        await self._ensure_project_exists(session, project_id)

        chat = Chat(project_id=project_id, title=title)
        session.add(chat)
        await session.commit()
        await session.refresh(chat)
        return chat

    async def _ensure_project_exists(self, session: AsyncSession, project_id: UUID) -> None:
        if await session.get(Project, project_id) is None:
            raise NotFoundError(f"project not found: {project_id}")
