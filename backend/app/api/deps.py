from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession


async def get_session() -> AsyncIterator[AsyncSession]:
    from app.db.session import get_db_session

    async for session in get_db_session():
        yield session
