from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app.core.config import Settings
from app.core.errors import ConflictError, ExternalServiceError, NotFoundError
from app.models.chat import Chat
from app.models.execution import Execution
from app.models.project import Project
from app.schemas.common import ExecutionMode, ExecutionStatus
from app.services.execution_service import ExecutionService


class FakeSweAfClient:
    def __init__(self, create_response=None, create_error: Exception | None = None, get_response=None) -> None:
        self.create_response = create_response or {"execution_id": "remote-1", "status": "submitted"}
        self.create_error = create_error
        self.get_response = get_response or {"status": "completed"}
        self.create_calls: list[dict[str, str]] = []
        self.get_calls: list[str] = []

    async def create_safe_run(self, *, goal: str, repo_path: str, model: str) -> dict[str, object]:
        self.create_calls.append({"goal": goal, "repo_path": repo_path, "model": model})
        if self.create_error is not None:
            raise self.create_error
        return self.create_response

    async def get_execution(self, execution_id: str) -> dict[str, object]:
        self.get_calls.append(execution_id)
        return self.get_response


@pytest.mark.asyncio
async def test_create_execution_persists_safe_run_and_remote_id(memory_db_session) -> None:
    project = Project(name="ForgeDesk", host_path="/tmp/project", container_path="/workspace/project", default_model=None)
    memory_db_session.add(project)
    await memory_db_session.commit()
    chat = Chat(project_id=project.id, title="Main")
    memory_db_session.add(chat)
    await memory_db_session.commit()

    fake_client = FakeSweAfClient(create_response={"data": {"execution_id": "remote-42", "status": "pending"}})
    service = ExecutionService(
        swe_af_client=fake_client,
        settings=Settings(database_url="postgresql+asyncpg://user:pass@localhost/db", default_model="omniroute/cx/gpt-5.4"),
    )

    execution = await service.create_execution(
        memory_db_session,
        chat_id=chat.id,
        project_id=project.id,
        mode=ExecutionMode.SAFE_RUN,
        goal="Ship execution lifecycle",
        model=None,
    )

    assert fake_client.create_calls == [
        {"goal": "Ship execution lifecycle", "repo_path": "/workspace/project", "model": "omniroute/cx/gpt-5.4"}
    ]
    assert execution.mode == "safe_run"
    assert execution.status == ExecutionStatus.QUEUED.value
    assert execution.swe_execution_id == "remote-42"
    assert execution.remote_payload_json == {"data": {"execution_id": "remote-42", "status": "pending"}}
    assert execution.config_json == {
        "runtime": "open_code",
        "models": {"default": "omniroute/cx/gpt-5.4"},
        "enable_github_pr": False,
        "check_ci": False,
        "enable_learning": False,
        "max_concurrent_issues": 1,
    }


@pytest.mark.asyncio
async def test_create_execution_rejects_second_active_execution(memory_db_session) -> None:
    project = Project(name="ForgeDesk", host_path="/tmp/project-a", container_path="/workspace/project-a")
    memory_db_session.add(project)
    await memory_db_session.commit()
    chat = Chat(project_id=project.id, title="Main")
    memory_db_session.add(chat)
    await memory_db_session.commit()
    existing = Execution(
        chat_id=chat.id,
        project_id=project.id,
        swe_execution_id="remote-existing",
        mode="safe_run",
        goal="Existing",
        status="running",
        model="omniroute/cx/gpt-5.4",
        config_json={"runtime": "open_code"},
    )
    memory_db_session.add(existing)
    await memory_db_session.commit()

    service = ExecutionService(swe_af_client=FakeSweAfClient(), settings=Settings(database_url="postgresql+asyncpg://user:pass@localhost/db"))

    with pytest.raises(ConflictError, match="An active execution already exists for this chat."):
        await service.create_execution(
            memory_db_session,
            chat_id=chat.id,
            project_id=project.id,
            mode=ExecutionMode.SAFE_RUN,
            goal="New one",
            model=None,
        )


@pytest.mark.asyncio
async def test_create_execution_returns_not_found_when_chat_missing(memory_db_session) -> None:
    project = Project(name="ForgeDesk", host_path="/tmp/project-missing-chat", container_path="/workspace/project-missing-chat")
    memory_db_session.add(project)
    await memory_db_session.commit()

    service = ExecutionService(swe_af_client=FakeSweAfClient(), settings=Settings(database_url="postgresql+asyncpg://user:pass@localhost/db"))

    with pytest.raises(NotFoundError, match="chat not found:"):
        await service.create_execution(
            memory_db_session,
            chat_id=uuid4(),
            project_id=project.id,
            mode=ExecutionMode.SAFE_RUN,
            goal="Missing chat",
            model=None,
        )


@pytest.mark.asyncio
async def test_create_execution_returns_not_found_when_project_missing(memory_db_session) -> None:
    project = Project(name="ForgeDesk", host_path="/tmp/project-missing-project", container_path="/workspace/project-missing-project")
    memory_db_session.add(project)
    await memory_db_session.commit()
    chat = Chat(project_id=project.id, title="Main")
    memory_db_session.add(chat)
    await memory_db_session.commit()

    service = ExecutionService(swe_af_client=FakeSweAfClient(), settings=Settings(database_url="postgresql+asyncpg://user:pass@localhost/db"))

    with pytest.raises(NotFoundError, match="project not found:"):
        await service.create_execution(
            memory_db_session,
            chat_id=chat.id,
            project_id=uuid4(),
            mode=ExecutionMode.SAFE_RUN,
            goal="Missing project",
            model=None,
        )


@pytest.mark.asyncio
async def test_create_execution_rejects_chat_project_mismatch(memory_db_session) -> None:
    first_project = Project(name="ForgeDesk A", host_path="/tmp/project-e", container_path="/workspace/project-e")
    second_project = Project(name="ForgeDesk B", host_path="/tmp/project-f", container_path="/workspace/project-f")
    memory_db_session.add(first_project)
    memory_db_session.add(second_project)
    await memory_db_session.commit()
    chat = Chat(project_id=first_project.id, title="Main")
    memory_db_session.add(chat)
    await memory_db_session.commit()

    service = ExecutionService(swe_af_client=FakeSweAfClient(), settings=Settings(database_url="postgresql+asyncpg://user:pass@localhost/db"))

    with pytest.raises(ConflictError, match="chat does not belong to the specified project."):
        await service.create_execution(
            memory_db_session,
            chat_id=chat.id,
            project_id=second_project.id,
            mode=ExecutionMode.SAFE_RUN,
            goal="Mismatch",
            model=None,
        )


@pytest.mark.asyncio
async def test_create_execution_persists_failed_row_on_remote_failure(memory_db_session) -> None:
    project = Project(name="ForgeDesk", host_path="/tmp/project-b", container_path="/workspace/project-b")
    memory_db_session.add(project)
    await memory_db_session.commit()
    chat = Chat(project_id=project.id, title="Main")
    memory_db_session.add(chat)
    await memory_db_session.commit()

    service = ExecutionService(
        swe_af_client=FakeSweAfClient(create_error=ExternalServiceError("planner unavailable")),
        settings=Settings(database_url="postgresql+asyncpg://user:pass@localhost/db"),
    )

    with pytest.raises(ExternalServiceError, match="planner unavailable"):
        await service.create_execution(
            memory_db_session,
            chat_id=chat.id,
            project_id=project.id,
            mode=ExecutionMode.SAFE_RUN,
            goal="Broken submit",
            model=None,
        )

    persisted = next(iter(memory_db_session._executions.values()))
    assert persisted.status == ExecutionStatus.FAILED.value
    assert persisted.error_message == "planner unavailable"
    assert persisted.finished_at is not None


def test_normalize_remote_status_matches_architecture_mapping() -> None:
    service = ExecutionService(swe_af_client=FakeSweAfClient(), settings=Settings(database_url="postgresql+asyncpg://user:pass@localhost/db"))

    assert service.normalize_remote_status({"status": "created"}) is ExecutionStatus.CREATED
    assert service.normalize_remote_status({"status": "pending"}) is ExecutionStatus.QUEUED
    assert service.normalize_remote_status({"status": "in_progress"}) is ExecutionStatus.RUNNING
    assert service.normalize_remote_status({"status": "succeeded"}) is ExecutionStatus.COMPLETED
    assert service.normalize_remote_status({"status": "error"}) is ExecutionStatus.FAILED
    assert service.normalize_remote_status({"status": "canceled"}) is ExecutionStatus.CANCELLED
    assert service.normalize_remote_status({"unexpected": True}) is ExecutionStatus.UNKNOWN


def test_extract_remote_execution_id_checks_top_level_and_data() -> None:
    service = ExecutionService(swe_af_client=FakeSweAfClient(), settings=Settings(database_url="postgresql+asyncpg://user:pass@localhost/db"))

    assert service.extract_remote_execution_id({"execution_id": "top-level"}) == "top-level"
    assert service.extract_remote_execution_id({"id": "fallback-id"}) == "fallback-id"
    assert service.extract_remote_execution_id({"data": {"execution_id": "nested-id"}}) == "nested-id"
    assert service.extract_remote_execution_id({"data": {"id": "nested-fallback"}}) == "nested-fallback"
    assert service.extract_remote_execution_id({"data": {"id": "   "}}) is None


@pytest.mark.asyncio
async def test_refresh_execution_persists_remote_status_summary_error_and_finished_at(memory_db_session) -> None:
    project = Project(name="ForgeDesk", host_path="/tmp/project-c", container_path="/workspace/project-c")
    memory_db_session.add(project)
    await memory_db_session.commit()
    chat = Chat(project_id=project.id, title="Main")
    memory_db_session.add(chat)
    await memory_db_session.commit()
    execution = Execution(
        chat_id=chat.id,
        project_id=project.id,
        swe_execution_id="remote-123",
        mode="safe_run",
        goal="Refresh me",
        status="running",
        model="omniroute/cx/gpt-5.4",
        config_json={"runtime": "open_code"},
    )
    memory_db_session.add(execution)
    await memory_db_session.commit()

    fake_client = FakeSweAfClient(
        get_response={
            "data": {"status": "completed", "final_summary": "Done"},
            "error_message": "warning retained",
        }
    )
    service = ExecutionService(swe_af_client=fake_client, settings=Settings(database_url="postgresql+asyncpg://user:pass@localhost/db"))

    refreshed = await service.refresh_execution(memory_db_session, execution.id)

    assert fake_client.get_calls == ["remote-123"]
    assert refreshed.status == ExecutionStatus.COMPLETED.value
    assert refreshed.remote_status_json == {
        "data": {"status": "completed", "final_summary": "Done"},
        "error_message": "warning retained",
    }
    assert refreshed.final_summary == "Done"
    assert refreshed.error_message == "warning retained"
    assert refreshed.finished_at is not None


@pytest.mark.asyncio
async def test_create_execution_allows_missing_remote_id_and_persists_local_row(memory_db_session) -> None:
    project = Project(name="ForgeDesk", host_path="/tmp/project-g", container_path="/workspace/project-g", default_model=None)
    memory_db_session.add(project)
    await memory_db_session.commit()
    chat = Chat(project_id=project.id, title="Main")
    memory_db_session.add(chat)
    await memory_db_session.commit()

    fake_client = FakeSweAfClient(create_response={"status": "submitted"})
    service = ExecutionService(
        swe_af_client=fake_client,
        settings=Settings(database_url="postgresql+asyncpg://user:pass@localhost/db", default_model="omniroute/cx/gpt-5.4"),
    )

    execution = await service.create_execution(
        memory_db_session,
        chat_id=chat.id,
        project_id=project.id,
        mode=ExecutionMode.SAFE_RUN,
        goal="No remote id yet",
        model=None,
    )

    assert execution.status == ExecutionStatus.SUBMITTED.value
    assert execution.swe_execution_id is None
    assert execution.remote_payload_json == {"status": "submitted"}


@pytest.mark.asyncio
async def test_refresh_execution_requires_remote_id(memory_db_session) -> None:
    project = Project(name="ForgeDesk", host_path="/tmp/project-d", container_path="/workspace/project-d")
    memory_db_session.add(project)
    await memory_db_session.commit()
    chat = Chat(project_id=project.id, title="Main")
    memory_db_session.add(chat)
    await memory_db_session.commit()
    execution = Execution(
        chat_id=chat.id,
        project_id=project.id,
        swe_execution_id=None,
        mode="safe_run",
        goal="No remote id",
        status="created",
        model="omniroute/cx/gpt-5.4",
        config_json={"runtime": "open_code"},
        created_at=datetime.now(timezone.utc),
    )
    memory_db_session.add(execution)
    await memory_db_session.commit()

    service = ExecutionService(swe_af_client=FakeSweAfClient(), settings=Settings(database_url="postgresql+asyncpg://user:pass@localhost/db"))

    with pytest.raises(ConflictError, match="Execution cannot be refreshed because swe_execution_id is missing."):
        await service.refresh_execution(memory_db_session, execution.id)
