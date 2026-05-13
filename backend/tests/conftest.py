from __future__ import annotations

import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from uuid import uuid4

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession, async_sessionmaker, create_async_engine


DEFAULT_DATABASE_URL = "postgresql+asyncpg://forgedesk:forgedesk@localhost:5432/forgedesk"
BACKEND_DIR = Path(__file__).resolve().parents[1]


def _base_database_url() -> URL:
    raw_url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL") or DEFAULT_DATABASE_URL
    return make_url(raw_url)


def _sync_database_url(url: URL, *, database: str) -> URL:
    return url.set(drivername="postgresql+psycopg", database=database)


@pytest.fixture(scope="session")
def database_urls() -> Iterator[dict[str, str]]:
    base_url = _base_database_url()
    database_name = f"forgedesk_test_{uuid4().hex}"
    admin_engine = create_engine(
        _sync_database_url(base_url, database="postgres"),
        isolation_level="AUTOCOMMIT",
        future=True,
    )

    with admin_engine.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{database_name}"'))

    try:
        yield {
            "async": str(base_url.set(database=database_name)),
            "sync": str(_sync_database_url(base_url, database=database_name)),
        }
    finally:
        with admin_engine.connect() as connection:
            connection.execute(
                text(
                    "SELECT pg_terminate_backend(pid) "
                    "FROM pg_stat_activity "
                    "WHERE datname = :database_name AND pid <> pg_backend_pid()"
                ),
                {"database_name": database_name},
            )
            connection.execute(text(f'DROP DATABASE IF EXISTS "{database_name}"'))
        admin_engine.dispose()


@pytest.fixture(scope="session")
def alembic_config(database_urls: dict[str, str]) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "app" / "db" / "migrations"))
    config.set_main_option("sqlalchemy.url", database_urls["async"])
    return config


@pytest.fixture(scope="session")
def migrated_database(alembic_config: Config, database_urls: dict[str, str]) -> dict[str, str]:
    command.upgrade(alembic_config, "head")
    return database_urls


@pytest_asyncio.fixture(scope="session")
async def async_engine(migrated_database: dict[str, str]) -> AsyncIterator:
    engine = create_async_engine(migrated_database["async"], future=True)

    try:
        yield engine
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def db_connection(async_engine) -> AsyncIterator[AsyncConnection]:
    async with async_engine.connect() as connection:
        transaction = await connection.begin()

        try:
            yield connection
        finally:
            await transaction.rollback()


@pytest_asyncio.fixture
async def db_session(db_connection: AsyncConnection) -> AsyncIterator[AsyncSession]:
    session_factory = async_sessionmaker(bind=db_connection, class_=AsyncSession, expire_on_commit=False)

    async with session_factory() as session:
        try:
            yield session
        finally:
            await session.close()
