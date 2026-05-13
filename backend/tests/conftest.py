from __future__ import annotations

import os
import subprocess
import time
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from uuid import uuid4

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession, async_sessionmaker, create_async_engine


DEFAULT_DATABASE_NAME = "forgedesk"
DEFAULT_DATABASE_PORT = 5432
DEFAULT_DATABASE_USER = "forgedesk"
DEFAULT_DATABASE_PASSWORD = "forgedesk"
DEFAULT_DATABASE_HOSTS = (
    "db",
    "postgres",
    "host.docker.internal",
    "host.containers.internal",
    "127.0.0.1",
    "localhost",
)
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
POSTGRES_STARTUP_TIMEOUT_SECONDS = 30
POSTGRES_CONTAINER_NAME = "forgedesk-test-postgres"


def _url_with_driver(url: URL, *, drivername: str, database: str | None = None) -> URL:
    return url.set(drivername=drivername, database=database or url.database)


def _configured_database_url() -> URL | None:
    raw_url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")

    if raw_url:
        return make_url(raw_url)

    return None


def _host_candidates() -> tuple[str, ...]:
    configured_hosts = []

    for env_name in ("TEST_DATABASE_HOST", "POSTGRES_HOST", "PGHOST"):
        value = os.environ.get(env_name)
        if value:
            configured_hosts.append(value)

    configured_hosts.extend(DEFAULT_DATABASE_HOSTS)

    unique_hosts: list[str] = []
    for host in configured_hosts:
        if host not in unique_hosts:
            unique_hosts.append(host)

    return tuple(unique_hosts)


def _default_database_urls() -> Iterator[URL]:
    port = int(os.environ.get("POSTGRES_PORT") or os.environ.get("PGPORT") or DEFAULT_DATABASE_PORT)
    username = os.environ.get("POSTGRES_USER") or os.environ.get("PGUSER") or DEFAULT_DATABASE_USER
    password = os.environ.get("POSTGRES_PASSWORD") or os.environ.get("PGPASSWORD") or DEFAULT_DATABASE_PASSWORD
    database = os.environ.get("POSTGRES_DB") or os.environ.get("PGDATABASE") or DEFAULT_DATABASE_NAME

    for host in _host_candidates():
        yield URL.create(
            drivername="postgresql+asyncpg",
            username=username,
            password=password,
            host=host,
            port=port,
            database=database,
        )


def _candidate_database_urls() -> tuple[URL, ...]:
    configured_url = _configured_database_url()
    if configured_url is not None:
        return (configured_url,)

    return tuple(_default_database_urls())


def _docker_compose_command() -> list[str] | None:
    for candidate in (("docker", "compose"), ("docker-compose",)):
        try:
            subprocess.run(
                [*candidate, "version"],
                check=True,
                cwd=REPO_ROOT,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return list(candidate)
        except (FileNotFoundError, subprocess.CalledProcessError):
            continue

    return None


def _docker_command() -> list[str] | None:
    try:
        subprocess.run(
            ["docker", "version"],
            check=True,
            cwd=REPO_ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None

    return ["docker"]


def _start_postgres_container() -> bool:
    docker_command = _docker_command()
    if docker_command is None:
        return False

    port = str(os.environ.get("POSTGRES_PORT") or os.environ.get("PGPORT") or DEFAULT_DATABASE_PORT)
    username = os.environ.get("POSTGRES_USER") or os.environ.get("PGUSER") or DEFAULT_DATABASE_USER
    password = os.environ.get("POSTGRES_PASSWORD") or os.environ.get("PGPASSWORD") or DEFAULT_DATABASE_PASSWORD
    database = os.environ.get("POSTGRES_DB") or os.environ.get("PGDATABASE") or DEFAULT_DATABASE_NAME

    try:
        inspect_result = subprocess.run(
            [*docker_command, "container", "inspect", POSTGRES_CONTAINER_NAME],
            check=False,
            cwd=REPO_ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if inspect_result.returncode == 0:
            subprocess.run(
                [*docker_command, "start", POSTGRES_CONTAINER_NAME],
                check=True,
                cwd=REPO_ROOT,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True

        subprocess.run(
            [
                *docker_command,
                "run",
                "--name",
                POSTGRES_CONTAINER_NAME,
                "-e",
                f"POSTGRES_DB={database}",
                "-e",
                f"POSTGRES_USER={username}",
                "-e",
                f"POSTGRES_PASSWORD={password}",
                "-p",
                f"{port}:5432",
                "-d",
                "postgres:16-alpine",
            ],
            check=True,
            cwd=REPO_ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except subprocess.CalledProcessError:
        return False

    return True


def _start_postgres_service() -> bool:
    compose_command = _docker_compose_command()
    if compose_command is not None:
        try:
            subprocess.run(
                [*compose_command, "up", "-d", "db"],
                check=True,
                cwd=REPO_ROOT,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        except subprocess.CalledProcessError:
            pass

    return _start_postgres_container()


def _try_connectable_database_url() -> URL | None:
    for candidate in _candidate_database_urls():
        admin_engine = create_engine(
            _url_with_driver(candidate, drivername="postgresql+psycopg", database="postgres"),
            isolation_level="AUTOCOMMIT",
            future=True,
        )

        try:
            with admin_engine.connect():
                return _url_with_driver(candidate, drivername="postgresql+asyncpg")
        except OperationalError:
            continue
        finally:
            admin_engine.dispose()

    return None


def _connectable_database_url() -> URL:
    connectable_url = _try_connectable_database_url()
    if connectable_url is not None:
        return connectable_url

    started_postgres = _start_postgres_service()
    if started_postgres:
        deadline = time.monotonic() + POSTGRES_STARTUP_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            connectable_url = _try_connectable_database_url()
            if connectable_url is not None:
                return connectable_url
            time.sleep(1)

    attempts: list[str] = []
    for candidate in _candidate_database_urls():
        admin_engine = create_engine(
            _url_with_driver(candidate, drivername="postgresql+psycopg", database="postgres"),
            isolation_level="AUTOCOMMIT",
            future=True,
        )

        try:
            with admin_engine.connect():
                return _url_with_driver(candidate, drivername="postgresql+asyncpg")
        except OperationalError as exc:
            attempts.append(f"{candidate.render_as_string(hide_password=True)} -> {exc}")
        finally:
            admin_engine.dispose()

    if started_postgres:
        compose_hint = " Attempted to start PostgreSQL for integration tests."
    else:
        compose_hint = " Docker Compose and direct Docker provisioning were not available to start PostgreSQL for integration tests."
    joined_attempts = "\n".join(attempts)
    raise RuntimeError(
        "Unable to connect to PostgreSQL for integration tests."
        f"{compose_hint} Attempts:\n{joined_attempts}"
    )


@pytest.fixture(scope="session")
def database_urls() -> Iterator[dict[str, str]]:
    try:
        base_url = _connectable_database_url()
    except RuntimeError as exc:
        pytest.skip(str(exc))

    database_name = f"forgedesk_test_{uuid4().hex}"
    admin_engine = create_engine(
        _url_with_driver(base_url, drivername="postgresql+psycopg", database="postgres"),
        isolation_level="AUTOCOMMIT",
        future=True,
    )

    with admin_engine.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{database_name}"'))

    try:
        yield {
            "async": str(base_url.set(database=database_name)),
            "sync": str(_url_with_driver(base_url, drivername="postgresql+psycopg", database=database_name)),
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
