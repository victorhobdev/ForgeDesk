import importlib
import os

import pytest
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.base import Base
from app.models.execution import Execution
from app.models.message import Message


def test_base_metadata_registers_vertical_slice_tables() -> None:
    assert set(Base.metadata.tables) == {"projects", "chats", "messages", "executions"}


@pytest.mark.asyncio
async def test_get_db_session_yields_async_session_instance(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost/test_db")
    session_module = importlib.import_module("app.db.session")
    session_module = importlib.reload(session_module)

    assert isinstance(session_module.SessionLocal, async_sessionmaker)

    session_generator = session_module.get_db_session()
    session = await anext(session_generator)

    try:
        assert isinstance(session, AsyncSession)
        assert session.sync_session.expire_on_commit is False
    finally:
        await session_generator.aclose()


def test_database_foundation_modules_are_wired_for_postgresql_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost/test_db")
    session_module = importlib.import_module("app.db.session")
    session_module = importlib.reload(session_module)

    assert session_module.engine.url.drivername == "postgresql+asyncpg"
    assert isinstance(Message.__table__.c.metadata_json.type, JSONB)
    assert isinstance(Execution.__table__.c.config_json.type, JSONB)
    assert isinstance(Execution.__table__.c.id.type, PGUUID)
    assert Base.metadata.tables["projects"] is not None
    assert Base.metadata.tables["chats"] is not None
    assert Base.metadata.tables["messages"] is not None
    assert Base.metadata.tables["executions"] is not None
