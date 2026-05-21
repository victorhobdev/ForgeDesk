from __future__ import annotations

import os
import subprocess
import time
from collections.abc import AsyncIterator, Iterator
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.models.briefing import Briefing
from app.models.change_control import (
    AgentAssignment,
    AgentConflict,
    GitDelivery,
    GitDeliveryRollback,
    LocalCheckRun,
    PatchApplication,
    PatchProposal,
    PatchReview,
    RemotePullRequest,
)
from app.models.default_autonomous_agent import DefaultAutonomousAgentInvocation
from app.models.execution_intent import ExecutionApprovalRecord, ExecutionOperation, ExecutionRequest
from app.models.execution_runtime import ExecutionArtifact, ExecutionAttempt, ExecutionLog, ExecutionResult
from app.models.gate_decision import GateDecision
from app.models.gate_state import GateState
from app.models.idempotency_record import IdempotencyRecord
from app.models.project import Project
from app.models.task import Task
from app.models.task_block import TaskBlock
from app.models.task_event import TaskEvent
from app.models.task_execution_plan import TaskExecutionPlan


os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://forgedesk:forgedesk@localhost:5432/forgedesk")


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


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class _InMemoryScalarResult:
    def __init__(self, items: list[object]) -> None:
        self._items = items

    def scalars(self) -> "_InMemoryScalarResult":
        return self

    def all(self) -> list[object]:
        return list(self._items)


class InMemoryAsyncSession:
    def __init__(self) -> None:
        self._projects: dict[object, Project] = {}
        self._tasks: dict[object, Task] = {}
        self._task_blocks: dict[object, TaskBlock] = {}
        self._task_execution_plans: dict[object, TaskExecutionPlan] = {}
        self._briefings: dict[object, Briefing] = {}
        self._patch_proposals: dict[object, PatchProposal] = {}
        self._patch_applications: dict[object, PatchApplication] = {}
        self._patch_reviews: dict[object, PatchReview] = {}
        self._agent_assignments: dict[object, AgentAssignment] = {}
        self._agent_conflicts: dict[object, AgentConflict] = {}
        self._git_deliveries: dict[object, GitDelivery] = {}
        self._git_delivery_rollbacks: dict[object, GitDeliveryRollback] = {}
        self._local_check_runs: dict[object, LocalCheckRun] = {}
        self._remote_pull_requests: dict[object, RemotePullRequest] = {}
        self._default_autonomous_agent_invocations: dict[object, DefaultAutonomousAgentInvocation] = {}
        self._execution_approval_records: dict[object, ExecutionApprovalRecord] = {}
        self._execution_requests: dict[object, ExecutionRequest] = {}
        self._execution_operations: dict[object, ExecutionOperation] = {}
        self._execution_attempts: dict[object, ExecutionAttempt] = {}
        self._execution_results: dict[object, ExecutionResult] = {}
        self._execution_logs: dict[object, ExecutionLog] = {}
        self._execution_artifacts: dict[object, ExecutionArtifact] = {}
        self._gate_decisions: dict[object, GateDecision] = {}
        self._gate_states: dict[object, GateState] = {}
        self._idempotency_records: dict[object, IdempotencyRecord] = {}
        self._task_events: dict[object, TaskEvent] = {}
        self._pending: list[object] = []

    async def get(self, model: type[object], identifier: object) -> object | None:
        return self._storage_for(model).get(identifier)

    def add(self, instance: object) -> None:
        self._pending.append(instance)

    async def commit(self) -> None:
        for instance in self._pending:
            if isinstance(instance, Project):
                if any(project.host_path == instance.host_path for project in self._projects.values()):
                    self._pending.clear()
                    raise IntegrityError("", {}, Exception("duplicate host_path"))

                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._projects[instance.id] = instance
                continue

            if isinstance(instance, Task):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._tasks[instance.id] = instance
                continue

            if isinstance(instance, Briefing):
                if any(briefing.task_id == instance.task_id for briefing in self._briefings.values()):
                    self._pending.clear()
                    raise IntegrityError("", {}, Exception("duplicate task_id"))

                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._briefings[instance.id] = instance
                continue

            if isinstance(instance, PatchProposal):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._patch_proposals[instance.id] = instance
                continue

            if isinstance(instance, PatchApplication):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._patch_applications[instance.id] = instance
                continue

            if isinstance(instance, PatchReview):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                self._patch_reviews[instance.id] = instance
                continue

            if isinstance(instance, AgentAssignment):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._agent_assignments[instance.id] = instance
                continue

            if isinstance(instance, AgentConflict):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._agent_conflicts[instance.id] = instance
                continue

            if isinstance(instance, GitDelivery):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._git_deliveries[instance.id] = instance
                continue

            if isinstance(instance, LocalCheckRun):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                self._local_check_runs[instance.id] = instance
                continue

            if isinstance(instance, GitDeliveryRollback):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._git_delivery_rollbacks[instance.id] = instance
                continue

            if isinstance(instance, RemotePullRequest):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._remote_pull_requests[instance.id] = instance
                continue

            if isinstance(instance, DefaultAutonomousAgentInvocation):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.started_at is None:
                    instance.started_at = _utcnow()
                if instance.finished_at is None:
                    instance.finished_at = _utcnow()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._default_autonomous_agent_invocations[instance.id] = instance
                continue

            if isinstance(instance, TaskBlock):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._task_blocks[instance.id] = instance
                continue

            if isinstance(instance, TaskExecutionPlan):
                if any(
                    execution_plan.task_id == instance.task_id
                    for execution_plan in self._task_execution_plans.values()
                ):
                    self._pending.clear()
                    raise IntegrityError("", {}, Exception("duplicate task_id"))

                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._task_execution_plans[instance.id] = instance
                continue

            if isinstance(instance, GateDecision):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.status is None:
                    instance.status = "active"
                if instance.source_type is None:
                    instance.source_type = "system"
                self._gate_decisions[instance.id] = instance
                continue

            if isinstance(instance, ExecutionApprovalRecord):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._execution_approval_records[instance.id] = instance
                continue

            if isinstance(instance, ExecutionRequest):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._execution_requests[instance.id] = instance
                continue

            if isinstance(instance, ExecutionOperation):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._execution_operations[instance.id] = instance
                continue

            if isinstance(instance, ExecutionAttempt):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.started_at is None:
                    instance.started_at = _utcnow()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._execution_attempts[instance.id] = instance
                continue

            if isinstance(instance, ExecutionResult):
                if any(
                    result.execution_attempt_id == instance.execution_attempt_id
                    for result in self._execution_results.values()
                ):
                    self._pending.clear()
                    raise IntegrityError("", {}, Exception("duplicate execution_attempt_id"))

                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                self._execution_results[instance.id] = instance
                continue

            if isinstance(instance, ExecutionLog):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                self._execution_logs[instance.id] = instance
                continue

            if isinstance(instance, ExecutionArtifact):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                self._execution_artifacts[instance.id] = instance
                continue

            if isinstance(instance, GateState):
                if any(
                    gate_state.task_id == instance.task_id and gate_state.gate == instance.gate
                    for gate_state in self._gate_states.values()
                ):
                    self._pending.clear()
                    raise IntegrityError("", {}, Exception("duplicate task_id gate"))

                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                if instance.updated_at is None:
                    instance.updated_at = _utcnow()
                self._gate_states[instance.id] = instance
                continue

            if isinstance(instance, TaskEvent):
                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                self._task_events[instance.id] = instance
                continue

            if isinstance(instance, IdempotencyRecord):
                if any(
                    record.task_id == instance.task_id
                    and record.operation == instance.operation
                    and record.key == instance.key
                    for record in self._idempotency_records.values()
                ):
                    self._pending.clear()
                    raise IntegrityError("", {}, Exception("duplicate idempotency key"))

                if instance.id is None:
                    instance.id = uuid4()
                if instance.created_at is None:
                    instance.created_at = _utcnow()
                self._idempotency_records[instance.id] = instance
                continue

        self._pending.clear()

    async def rollback(self) -> None:
        self._pending.clear()

    async def refresh(self, _instance: object) -> None:
        return None

    async def flush(self) -> None:
        for instance in self._pending:
            if getattr(instance, "id", None) is None:
                instance.id = uuid4()
            if getattr(instance, "created_at", None) is None:
                instance.created_at = _utcnow()
            if hasattr(instance, "updated_at") and getattr(instance, "updated_at", None) is None:
                instance.updated_at = _utcnow()

    async def close(self) -> None:
        return None

    async def execute(self, statement):
        model = statement.column_descriptions[0]["entity"]
        items = list(self._storage_for(model).values())

        for criterion in statement._where_criteria:
            operator_name = getattr(getattr(criterion, "operator", None), "__name__", "")
            attribute_name = getattr(getattr(criterion, "left", None), "key", None)

            if attribute_name is None:
                continue

            if operator_name == "eq":
                expected_value = getattr(getattr(criterion, "right", None), "value", None)
                items = [item for item in items if getattr(item, attribute_name) == expected_value]
                continue

            if operator_name == "in_op":
                expected_values = tuple(getattr(getattr(criterion, "right", None), "value", ()) or ())
                items = [item for item in items if getattr(item, attribute_name) in expected_values]

        items.sort(key=lambda item: (getattr(item, "created_at", None), str(getattr(item, "id", ""))))
        return _InMemoryScalarResult(items)

    def _storage_for(self, model: type[object]) -> dict[object, object]:
        if model is Project:
            return self._projects
        if model is Task:
            return self._tasks
        if model is Briefing:
            return self._briefings
        if model is PatchProposal:
            return self._patch_proposals
        if model is PatchApplication:
            return self._patch_applications
        if model is PatchReview:
            return self._patch_reviews
        if model is AgentAssignment:
            return self._agent_assignments
        if model is AgentConflict:
            return self._agent_conflicts
        if model is GitDelivery:
            return self._git_deliveries
        if model is LocalCheckRun:
            return self._local_check_runs
        if model is GitDeliveryRollback:
            return self._git_delivery_rollbacks
        if model is RemotePullRequest:
            return self._remote_pull_requests
        if model is DefaultAutonomousAgentInvocation:
            return self._default_autonomous_agent_invocations
        if model is ExecutionApprovalRecord:
            return self._execution_approval_records
        if model is ExecutionRequest:
            return self._execution_requests
        if model is ExecutionOperation:
            return self._execution_operations
        if model is ExecutionAttempt:
            return self._execution_attempts
        if model is ExecutionResult:
            return self._execution_results
        if model is ExecutionLog:
            return self._execution_logs
        if model is ExecutionArtifact:
            return self._execution_artifacts
        if model is TaskBlock:
            return self._task_blocks
        if model is TaskEvent:
            return self._task_events
        if model is TaskExecutionPlan:
            return self._task_execution_plans
        if model is GateDecision:
            return self._gate_decisions
        if model is GateState:
            return self._gate_states
        if model is IdempotencyRecord:
            return self._idempotency_records
        raise TypeError(f"unsupported in-memory model: {model!r}")


@pytest_asyncio.fixture
async def memory_db_session() -> AsyncIterator[InMemoryAsyncSession]:
    session = InMemoryAsyncSession()
    try:
        yield session
    finally:
        await session.close()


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
        async_url = base_url.set(database=database_name)
        sync_url = _url_with_driver(base_url, drivername="postgresql+psycopg", database=database_name)
        yield {
            "async": async_url.render_as_string(hide_password=False),
            "sync": sync_url.render_as_string(hide_password=False),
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


@pytest_asyncio.fixture
async def async_engine(migrated_database: dict[str, str]) -> AsyncIterator:
    engine = create_async_engine(migrated_database["async"], future=True, poolclass=NullPool)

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
