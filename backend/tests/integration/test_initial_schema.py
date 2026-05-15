from __future__ import annotations

import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from uuid import uuid4

import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from app.models.chat import Chat
from app.models.execution import Execution
from app.models.message import Message
from app.models.project import Project


pytestmark = pytest.mark.asyncio


async def _committing_session(async_engine) -> AsyncSession:
    session_factory = async_sessionmaker(bind=async_engine, class_=AsyncSession, expire_on_commit=False)
    return session_factory()


async def test_alembic_upgrade_creates_expected_tables(async_engine) -> None:
    async with async_engine.connect() as connection:
        tables = await connection.run_sync(
            lambda sync_connection: {
                table_name
                for table_name in inspect(sync_connection).get_table_names()
                if table_name != "alembic_version"
            }
        )

    assert tables == {"projects", "chats", "messages", "executions"}


def test_migration_verification_uses_only_initial_schema_revision() -> None:
    versions_dir = Path(__file__).resolve().parents[2] / "app" / "db" / "migrations" / "versions"
    version_files = sorted(path.name for path in versions_dir.glob("*.py") if path.name != "__init__.py")

    assert version_files == ["0001_initial_schema.py"]


def test_uvicorn_starts_cleanly_with_configured_postgres_database(database_urls) -> None:
    backend_dir = Path(__file__).resolve().parents[2]
    port = 9100

    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=backend_dir,
        env={**os.environ, "DATABASE_URL": database_urls["async"]},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if process.poll() is not None:
                stdout, stderr = process.communicate()
                raise AssertionError(
                    "uvicorn exited before startup completed."
                    f"\nstdout:\n{stdout}\nstderr:\n{stderr}"
                )

            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                probe.settimeout(0.2)
                if probe.connect_ex(("127.0.0.1", port)) == 0:
                    break

            time.sleep(0.2)
        else:
            stdout, stderr = process.communicate(timeout=5)
            raise AssertionError(
                "uvicorn did not open the expected port within 20 seconds."
                f"\nstdout:\n{stdout}\nstderr:\n{stderr}"
            )
    finally:
        process.terminate()
        try:
            process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate(timeout=5)


async def test_initial_schema_has_expected_foreign_keys_and_constraints(async_engine) -> None:
    async with async_engine.connect() as connection:
        def inspect_schema(sync_connection):
            schema = inspect(sync_connection)
            return {
                "projects_unique": schema.get_unique_constraints("projects"),
                "chats_foreign_keys": schema.get_foreign_keys("chats"),
                "messages_foreign_keys": schema.get_foreign_keys("messages"),
                "executions_foreign_keys": schema.get_foreign_keys("executions"),
                "executions_indexes": schema.get_indexes("executions"),
                "executions_checks": schema.get_check_constraints("executions"),
            }

        schema_details = await connection.run_sync(inspect_schema)

    project_uniques = {tuple(sorted(item["column_names"])) for item in schema_details["projects_unique"]}
    assert ("host_path",) in project_uniques

    chat_foreign_keys = {
        tuple(foreign_key["constrained_columns"]): tuple(foreign_key["referred_columns"])
        for foreign_key in schema_details["chats_foreign_keys"]
    }
    assert chat_foreign_keys[("project_id",)] == ("id",)

    message_foreign_keys = {
        tuple(foreign_key["constrained_columns"]): tuple(foreign_key["referred_columns"])
        for foreign_key in schema_details["messages_foreign_keys"]
    }
    assert message_foreign_keys[("chat_id",)] == ("id",)

    execution_foreign_keys = {
        tuple(foreign_key["constrained_columns"]): tuple(foreign_key["referred_columns"])
        for foreign_key in schema_details["executions_foreign_keys"]
    }
    assert execution_foreign_keys[("chat_id",)] == ("id",)
    assert execution_foreign_keys[("project_id",)] == ("id",)
    assert execution_foreign_keys[("chat_id", "project_id")] == ("id", "project_id")

    index_names = {index["name"] for index in schema_details["executions_indexes"]}
    assert "ix_executions_one_active_per_chat" in index_names

    check_names = {constraint["name"] for constraint in schema_details["executions_checks"]}
    assert "ck_executions_mode_safe_run" in check_names
    assert "ck_executions_status_valid" in check_names


async def test_initial_schema_supports_round_trip_persistence_and_unique_host_paths(async_engine) -> None:
    db_session = await _committing_session(async_engine)
    try:
        await _assert_initial_schema_supports_round_trip_persistence_and_unique_host_paths(db_session)
    finally:
        await db_session.close()


async def _assert_initial_schema_supports_round_trip_persistence_and_unique_host_paths(db_session) -> None:
    project = Project(
        name="ForgeDesk",
        host_path=f"/tmp/forge-{uuid4().hex}",
        container_path="/workspace/forge",
        repo_url=None,
        default_branch=None,
        default_model=None,
        description=None,
    )
    chat = Chat(project=project, title="Investigate database foundation")
    message = Message(chat=chat, role="user", content="Ship the schema", metadata_json={"source": "integration-test"})
    execution = Execution(
        chat=chat,
        project=project,
        swe_execution_id=None,
        mode="safe_run",
        goal="Ship the schema",
        status="created",
        model="omniroute/cx/gpt-5.4",
        config_json={"runtime": "open_code"},
        remote_payload_json=None,
        remote_status_json=None,
        started_at=None,
        finished_at=None,
        final_summary=None,
        error_message=None,
    )

    db_session.add_all([project, chat, message, execution])
    await db_session.commit()
    await db_session.refresh(project)
    project_id = project.id
    project_host_path = project.host_path

    duplicate_project = Project(
        name="Duplicate",
        host_path=project_host_path,
        container_path="/workspace/duplicate",
    )
    db_session.add(duplicate_project)

    with pytest.raises(IntegrityError):
        await db_session.commit()

    await db_session.rollback()

    persisted_project = await db_session.scalar(
        select(Project)
        .options(
            selectinload(Project.chats).selectinload(Chat.messages),
            selectinload(Project.executions),
        )
        .where(Project.id == project_id)
    )

    assert persisted_project is not None
    assert persisted_project.repo_url is None
    assert persisted_project.default_branch is None
    assert persisted_project.default_model is None
    assert persisted_project.description is None
    assert len(persisted_project.chats) == 1
    assert persisted_project.chats[0].title == "Investigate database foundation"
    assert len(persisted_project.chats[0].messages) == 1
    assert persisted_project.chats[0].messages[0].metadata_json == {"source": "integration-test"}
    assert len(persisted_project.executions) == 1
    assert persisted_project.executions[0].mode == "safe_run"
    assert persisted_project.executions[0].status == "created"
    assert persisted_project.executions[0].remote_payload_json is None
    assert persisted_project.executions[0].remote_status_json is None
    assert persisted_project.executions[0].started_at is None
    assert persisted_project.executions[0].finished_at is None
    assert persisted_project.executions[0].final_summary is None
    assert persisted_project.executions[0].error_message is None


async def test_execution_constraints_reject_mismatched_chat_project_and_invalid_mode_or_status(async_engine) -> None:
    db_session = await _committing_session(async_engine)
    try:
        await _assert_execution_constraints_reject_mismatched_chat_project_and_invalid_mode_or_status(db_session)
    finally:
        await db_session.close()


async def _assert_execution_constraints_reject_mismatched_chat_project_and_invalid_mode_or_status(db_session) -> None:
    project = Project(
        name="Primary",
        host_path=f"/tmp/forge-primary-{uuid4().hex}",
        container_path="/workspace/primary",
    )
    other_project = Project(
        name="Secondary",
        host_path=f"/tmp/forge-secondary-{uuid4().hex}",
        container_path="/workspace/secondary",
    )
    chat = Chat(project=project, title="Primary chat")

    db_session.add_all([project, other_project, chat])
    await db_session.commit()
    project_id = project.id
    other_project_id = other_project.id
    chat_id = chat.id

    mismatched_execution = Execution(
        chat_id=chat_id,
        project_id=other_project_id,
        swe_execution_id=None,
        mode="safe_run",
        goal="Mismatch project ownership",
        status="created",
        model="omniroute/cx/gpt-5.4",
        config_json={"runtime": "open_code"},
    )
    db_session.add(mismatched_execution)

    with pytest.raises(IntegrityError):
        await db_session.commit()

    await db_session.rollback()

    invalid_mode_execution = Execution(
        chat_id=chat_id,
        project_id=project_id,
        swe_execution_id=None,
        mode="plan",
        goal="Reject unsupported mode",
        status="created",
        model="omniroute/cx/gpt-5.4",
        config_json={"runtime": "open_code"},
    )
    db_session.add(invalid_mode_execution)

    with pytest.raises(IntegrityError):
        await db_session.commit()

    await db_session.rollback()

    invalid_status_execution = Execution(
        chat_id=chat_id,
        project_id=project_id,
        swe_execution_id=None,
        mode="safe_run",
        goal="Reject unsupported status",
        status="pending",
        model="omniroute/cx/gpt-5.4",
        config_json={"runtime": "open_code"},
    )
    db_session.add(invalid_status_execution)

    with pytest.raises(IntegrityError):
        await db_session.commit()

    await db_session.rollback()


async def test_execution_partial_unique_index_allows_only_one_active_execution_per_chat(async_engine) -> None:
    db_session = await _committing_session(async_engine)
    try:
        await _assert_execution_partial_unique_index_allows_only_one_active_execution_per_chat(db_session)
    finally:
        await db_session.close()


async def _assert_execution_partial_unique_index_allows_only_one_active_execution_per_chat(db_session) -> None:
    project = Project(
        name="ForgeDesk",
        host_path=f"/tmp/forge-active-{uuid4().hex}",
        container_path="/workspace/forge",
    )
    chat = Chat(project=project, title="Active execution guard")
    db_session.add_all([project, chat])
    await db_session.commit()
    project_id = project.id
    chat_id = chat.id

    first_active_execution = Execution(
        chat_id=chat_id,
        project_id=project_id,
        swe_execution_id=None,
        mode="safe_run",
        goal="First active execution",
        status="created",
        model="omniroute/cx/gpt-5.4",
        config_json={"runtime": "open_code"},
    )
    db_session.add(first_active_execution)
    await db_session.commit()

    second_active_execution = Execution(
        chat_id=chat_id,
        project_id=project_id,
        swe_execution_id=None,
        mode="safe_run",
        goal="Second active execution",
        status="running",
        model="omniroute/cx/gpt-5.4",
        config_json={"runtime": "open_code"},
    )
    db_session.add(second_active_execution)

    with pytest.raises(IntegrityError):
        await db_session.commit()

    await db_session.rollback()

    completed_execution = Execution(
        chat_id=chat_id,
        project_id=project_id,
        swe_execution_id=None,
        mode="safe_run",
        goal="Completed execution remains allowed",
        status="completed",
        model="omniroute/cx/gpt-5.4",
        config_json={"runtime": "open_code"},
    )
    db_session.add(completed_execution)
    await db_session.commit()

    executions = (await db_session.scalars(select(Execution).where(Execution.chat_id == chat_id))).all()
    assert {execution.status for execution in executions} == {"created", "completed"}
