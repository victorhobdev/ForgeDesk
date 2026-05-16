from pathlib import Path
from uuid import uuid4

import pytest
import httpx

from app.core.config import Settings
from app.core.errors import ExternalServiceError, ValidationError
from app.models.chat import Chat
from app.models.execution import Execution
from app.models.project import Project
from app.schemas.ask import AskRequest
from app.services.ask_service import AskProviderResult, AskService, ReadFileContext


def _settings(**overrides: object) -> Settings:
    defaults = {
        "database_url": "postgresql+asyncpg://user:pass@localhost/db",
        "omniroute_base_url": "http://provider.test/v1",
        "omniroute_api_key": "test-key",
        "default_ask_model": "cx/gpt-5.4",
    }
    defaults.update(overrides)
    return Settings(**defaults)


async def _create_project_chat(memory_db_session, repo_path: Path) -> tuple[Project, Chat]:
    project = Project(name="ForgeDesk", host_path=str(repo_path), container_path="/workspace/forgedesk")
    memory_db_session.add(project)
    await memory_db_session.commit()

    chat = Chat(project_id=project.id, title="Main")
    memory_db_session.add(chat)
    await memory_db_session.commit()
    return project, chat


@pytest.mark.asyncio
async def test_ask_reads_readme_and_persists_user_and_assistant_messages(memory_db_session, tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    repo_path.mkdir()
    (repo_path / "README.md").write_text("# ForgeDesk\n", encoding="utf-8")
    project, chat = await _create_project_chat(memory_db_session, repo_path)
    service = AskService(settings=_settings())
    captured_context: list[ReadFileContext] = []

    async def fake_provider(*, model: str, prompt: str, file_contexts: list[ReadFileContext]) -> str:
        captured_context.extend(file_contexts)
        assert model == "cx/gpt-5.4"
        assert prompt == "Suggest one improvement"
        return "Add a short setup section."

    service._call_ask_provider = fake_provider  # type: ignore[method-assign]

    result = await service.ask(
        memory_db_session,
        chat.id,
        AskRequest(project_id=project.id, prompt="Suggest one improvement", file_paths=["README.md"]),
    )

    assert [item.relative_path for item in captured_context] == ["README.md"]
    assert captured_context[0].content.replace("\r\n", "\n") == "# ForgeDesk\n"
    assert result.user_message.role == "user"
    assert result.assistant_message.role == "assistant"
    assert result.assistant_message.content == "Add a short setup section."
    assert result.provider == "omniroute"
    assert result.used_context_files == ["README.md"]
    assert result.user_message.metadata_json == {"mode": "ask", "used_context_files": ["README.md"]}
    assert result.assistant_message.metadata_json == {
        "mode": "ask",
        "provider": "omniroute",
        "used_context_files": ["README.md"],
        "ask_status": "answered",
    }


@pytest.mark.asyncio
async def test_ask_with_omitted_file_paths_uses_prompt_only_context(memory_db_session, tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    repo_path.mkdir()
    project, chat = await _create_project_chat(memory_db_session, repo_path)
    service = AskService(settings=_settings())
    captured_context: list[ReadFileContext] = []

    async def fake_provider(*, model: str, prompt: str, file_contexts: list[ReadFileContext]) -> str:
        captured_context.extend(file_contexts)
        assert prompt == "Prompt only"
        return "Prompt-only answer."

    service._call_ask_provider = fake_provider  # type: ignore[method-assign]

    result = await service.ask(
        memory_db_session,
        chat.id,
        AskRequest(project_id=project.id, prompt="Prompt only"),
    )

    assert captured_context == []
    assert result.used_context_files == []
    assert result.provider == "omniroute"


@pytest.mark.asyncio
async def test_ask_with_empty_file_paths_uses_prompt_only_context(memory_db_session, tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    repo_path.mkdir()
    project, chat = await _create_project_chat(memory_db_session, repo_path)
    service = AskService(settings=_settings())

    async def fake_provider(*, model: str, prompt: str, file_contexts: list[ReadFileContext]) -> str:
        assert file_contexts == []
        return "Prompt-only answer."

    service._call_ask_provider = fake_provider  # type: ignore[method-assign]

    result = await service.ask(
        memory_db_session,
        chat.id,
        AskRequest(project_id=project.id, prompt="Prompt only", file_paths=[]),
    )

    assert result.used_context_files == []


@pytest.mark.asyncio
async def test_ask_rejects_path_traversal(memory_db_session, tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    repo_path.mkdir()
    (tmp_path / "README.md").write_text("outside", encoding="utf-8")
    project, chat = await _create_project_chat(memory_db_session, repo_path)

    with pytest.raises(ValidationError, match="outside project root"):
        await AskService(settings=_settings()).ask(
            memory_db_session,
            chat.id,
            AskRequest(project_id=project.id, prompt="Read", file_paths=["../README.md"]),
        )


@pytest.mark.asyncio
async def test_ask_rejects_absolute_paths(memory_db_session, tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    repo_path.mkdir()
    outside = tmp_path / "README.md"
    outside.write_text("outside", encoding="utf-8")
    project, chat = await _create_project_chat(memory_db_session, repo_path)

    with pytest.raises(ValidationError, match="must be relative"):
        await AskService(settings=_settings()).ask(
            memory_db_session,
            chat.id,
            AskRequest(project_id=project.id, prompt="Read", file_paths=[str(outside.resolve())]),
        )


@pytest.mark.asyncio
async def test_ask_rejects_unsafe_file_extensions(memory_db_session, tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    repo_path.mkdir()
    (repo_path / "script.sh").write_text("echo unsafe", encoding="utf-8")
    project, chat = await _create_project_chat(memory_db_session, repo_path)

    with pytest.raises(ValidationError, match="file extension is not allowed"):
        await AskService(settings=_settings()).ask(
            memory_db_session,
            chat.id,
            AskRequest(project_id=project.id, prompt="Read", file_paths=["script.sh"]),
        )


@pytest.mark.asyncio
async def test_ask_rejects_context_empty_after_size_limit(memory_db_session, tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    repo_path.mkdir()
    (repo_path / "README.md").write_text("# ForgeDesk\n", encoding="utf-8")
    project, chat = await _create_project_chat(memory_db_session, repo_path)

    with pytest.raises(ValidationError, match=r"Ask context is empty after applying size limits\."):
        await AskService(settings=_settings(ask_context_max_bytes=0)).ask(
            memory_db_session,
            chat.id,
            AskRequest(project_id=project.id, prompt="Read", file_paths=["README.md"]),
        )


@pytest.mark.asyncio
async def test_ask_returns_persisted_provider_not_configured_messages(memory_db_session, tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    repo_path.mkdir()
    project, chat = await _create_project_chat(memory_db_session, repo_path)

    result = await AskService(settings=_settings(omniroute_api_key=None)).ask(
        memory_db_session,
        chat.id,
        AskRequest(project_id=project.id, prompt="Read"),
    )

    assert result.provider is None
    assert result.used_context_files == []
    assert result.assistant_message.content == "Ask provider is not configured."
    assert result.user_message.metadata_json == {"mode": "ask", "used_context_files": []}
    assert result.assistant_message.metadata_json == {
        "mode": "ask",
        "provider": None,
        "used_context_files": [],
        "ask_status": "provider_not_configured",
    }


@pytest.mark.asyncio
async def test_ask_does_not_create_execution_rows(memory_db_session, tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    repo_path.mkdir()
    project, chat = await _create_project_chat(memory_db_session, repo_path)
    service = AskService(settings=_settings())

    memory_db_session.add(
        Execution(
            id=uuid4(),
            chat_id=uuid4(),
            project_id=uuid4(),
            swe_execution_id=None,
            mode="safe_run",
            goal="other execution",
            status="completed",
            model="cx/gpt-5.4",
            config_json={},
            remote_payload_json=None,
            remote_status_json=None,
            started_at=None,
            finished_at=None,
            final_summary=None,
            error_message=None,
        )
    )
    await memory_db_session.commit()

    async def fake_provider(*, model: str, prompt: str, file_contexts: list[ReadFileContext]) -> str:
        return "No execution created."

    service._call_ask_provider = fake_provider  # type: ignore[method-assign]

    before = len(memory_db_session._executions)
    await service.ask(
        memory_db_session,
        chat.id,
        AskRequest(project_id=project.id, prompt="Explain"),
    )
    after = len(memory_db_session._executions)

    assert after == before


@pytest.mark.asyncio
async def test_resolve_ask_provider_raises_for_configured_provider_failures() -> None:
    service = AskService(settings=_settings())

    async def failing_provider(*, model: str, prompt: str, file_contexts: list[ReadFileContext]) -> str:
        raise ExternalServiceError("Ask provider request failed: boom")

    service._call_ask_provider = failing_provider  # type: ignore[method-assign]

    with pytest.raises(ExternalServiceError, match="Ask provider request failed: boom"):
        await service._resolve_ask_provider(model="cx/gpt-5.4", prompt="Explain", file_contexts=[])


@pytest.mark.asyncio
async def test_resolve_ask_provider_returns_unconfigured_result_without_http() -> None:
    service = AskService(settings=_settings(omniroute_base_url="", omniroute_api_key=""))

    async def unexpected_provider(*, model: str, prompt: str, file_contexts: list[ReadFileContext]) -> str:
        raise AssertionError("provider should not be called")

    service._call_ask_provider = unexpected_provider  # type: ignore[method-assign]

    result = await service._resolve_ask_provider(model="cx/gpt-5.4", prompt="Explain", file_contexts=[])

    assert result == AskProviderResult(answer="Ask provider is not configured.", provider=None)


def test_extract_provider_answer_supports_omniroute_event_stream_chunks() -> None:
    response = httpx.Response(
        200,
        headers={"content-type": "text/event-stream"},
        text=(
            'data: {"choices":[{"delta":{"content":"Hello"},"finish_reason":null}]}\n\n'
            'data: {"choices":[{"delta":{"content":" world"},"finish_reason":null}]}\n\n'
            'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
        ),
    )

    assert AskService(settings=_settings())._extract_provider_answer(response) == "Hello world"


def test_extract_provider_answer_preserves_json_completion_shape() -> None:
    response = httpx.Response(
        200,
        headers={"content-type": "application/json"},
        json={"choices": [{"message": {"content": "JSON answer"}}]},
    )

    assert AskService(settings=_settings())._extract_provider_answer(response) == "JSON answer"


def test_extract_provider_answer_reports_provider_error_payload() -> None:
    response = httpx.Response(
        200,
        headers={"content-type": "application/json"},
        json={"error": {"message": "model is unavailable"}},
    )

    with pytest.raises(ExternalServiceError, match="model is unavailable"):
        AskService(settings=_settings())._extract_provider_answer(response)


@pytest.mark.asyncio
async def test_resolve_ask_provider_rejects_blank_model_before_http() -> None:
    service = AskService(settings=_settings())

    async def unexpected_provider(*, model: str, prompt: str, file_contexts: list[ReadFileContext]) -> str:
        raise AssertionError("provider should not be called")

    service._call_ask_provider = unexpected_provider  # type: ignore[method-assign]

    with pytest.raises(ValidationError, match="Ask model must be configured"):
        await service._resolve_ask_provider(model=" ", prompt="Explain", file_contexts=[])
