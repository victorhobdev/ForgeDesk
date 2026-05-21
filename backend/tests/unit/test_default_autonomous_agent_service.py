from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import Settings
from app.core.errors import ValidationError
from app.models.project import Project
from app.models.task import Task
from app.schemas.default_autonomous_agent import (
    AutonomousAgentFileEdit,
    ProviderAgentEditProposal,
    ProviderAgentPlan,
    RunDefaultAutonomousAgentRequest,
)
from app.services.autonomous_agent_provider_service import (
    AutonomousAgentProviderClient,
    AutonomousAgentProviderError,
    OmniRouteAutonomousAgentClient,
)
from app.services.default_autonomous_agent_service import DefaultAutonomousAgentService
from app.services.guided_delivery_flow_service import GuidedDeliveryFlowService


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://user:pass@localhost/db",
        autonomous_agent_command_timeout_seconds=30,
        autonomous_agent_output_limit_bytes=5000,
        autonomous_agent_max_files_read=5,
        autonomous_agent_max_files_changed=5,
    )


def _fake_settings() -> Settings:
    settings = _settings()
    settings.autonomous_agent_use_fake_provider = True
    settings.autonomous_agent_model = "fake-autonomous-agent-v1"
    return settings


def _real_provider_settings(api_key: str = "omniroute-test-token") -> Settings:
    settings = _settings()
    settings.omniroute_base_url = "https://omniroute.example/v1"
    settings.omniroute_api_key = api_key
    settings.autonomous_agent_provider = "omniroute"
    settings.autonomous_agent_model = "cx/test-model"
    settings.autonomous_agent_use_fake_provider = False
    return settings


async def _project_and_task(memory_db_session, repo_path: Path) -> Task:
    project = Project(name="Repo", host_path=str(repo_path), container_path="/workspace/repo")
    memory_db_session.add(project)
    await memory_db_session.commit()
    task = Task(project_id=project.id, title="Add feature", original_request="Make tests pass")
    memory_db_session.add(task)
    await memory_db_session.commit()
    return task


class StubAutonomousAgentProvider:
    name = "fake"
    model = "stub-provider-model"
    is_fake = True

    def __init__(self, *, plan_output=None, edit_output=None, retry_output=None) -> None:
        self.plan_output = plan_output
        self.edit_output = edit_output
        self.retry_output = retry_output

    async def plan(self, **_kwargs):
        if self.plan_output is not None:
            return self.plan_output
        return ProviderAgentPlan(
            provider=self.name,
            model=self.model,
            is_fake=True,
            objective="Stub plan",
            summary="Stub provider plan",
            validation_command=None,
        )

    async def propose_edits(self, **_kwargs):
        if self.edit_output is not None:
            return self.edit_output
        return ProviderAgentEditProposal(
            provider=self.name,
            model=self.model,
            is_fake=True,
            summary="Stub edit",
            edits=[AutonomousAgentFileEdit(path="stub.txt", content="stub\n")],
        )

    async def analyze_command_result(self, *, iteration: int, command_result: dict):
        return {
            "provider": self.name,
            "model": self.model,
            "is_fake": True,
            "iteration": iteration,
            "summary": f"status={command_result['status']}",
            "retryable": command_result["status"] == "failed",
            "findings": [],
        }

    async def propose_retry_edits(self, *, error_context: dict, files: list[dict]):
        if self.retry_output is not None:
            return self.retry_output
        return {
            "provider": self.name,
            "model": self.model,
            "is_fake": True,
            "iteration": error_context["iteration"],
            "action": "needs_human",
            "reason": "stub_no_retry",
            "next_action": "review_autonomous_agent_failure",
            "edits": [],
        }

    async def review_final_result(self, *, invocation_context: dict):
        status = invocation_context["status"]
        final_status = "success" if status == "succeeded" else status
        command_runs = invocation_context["command_runs"]
        command_passed = None if not command_runs else command_runs[-1]["status"] == "succeeded"
        return {
            "provider": self.name,
            "model": self.model,
            "is_fake": True,
            "review": {
                "related_to_task": True,
                "files_make_sense": True,
                "command_passed": command_passed,
                "blockers": invocation_context["blockers"],
                "warnings": invocation_context["warnings"],
                "next_action": "review_autonomous_agent_output"
                if status == "succeeded"
                else "review_autonomous_agent_failure",
            },
            "final_result": {
                "status": final_status,
                "complete": final_status == "success",
                "summary": "stub final result",
                "files_changed": [change["path"] for change in invocation_context["files_changed"]],
                "tests_passed": command_passed,
                "test_summary": "stub",
                "blockers": invocation_context["blockers"],
                "warnings": invocation_context["warnings"],
                "learnings": [],
                "next_action": "review_autonomous_agent_output"
                if status == "succeeded"
                else "review_autonomous_agent_failure",
            },
        }


class MockProviderRuntimeClient:
    def __init__(self, outputs: dict[str, object] | None = None, error_operation: str | None = None) -> None:
        self.outputs = outputs or {}
        self.error_operation = error_operation
        self.calls: list[dict] = []

    async def run_structured(self, *, provider: str, agent_role: str, input_payload: dict) -> object:
        self.calls.append({"provider": provider, "agent_role": agent_role, "input_payload": input_payload})
        operation = input_payload["operation"]
        if self.error_operation == operation:
            raise AutonomousAgentProviderError("provider_response_parse_failed", "mock provider returned invalid JSON")
        if operation in self.outputs:
            return self.outputs[operation]
        if operation == "plan":
            return {
                "provider": provider,
                "model": input_payload["model"],
                "is_fake": False,
                "objective": "Mock real provider plan",
                "summary": "Mock real provider generated a plan.",
                "steps": [{"id": "edit", "title": "Edit files", "kind": "coding", "status": "planned"}],
                "file_candidates": [],
                "validation_command": None,
                "risks": [],
                "success_criteria": ["structured output validates"],
            }
        if operation == "propose_edits":
            return {
                "provider": provider,
                "model": input_payload["model"],
                "is_fake": False,
                "summary": "Mock real provider generated edits.",
                "edits": [{"path": "real_provider.txt", "content": "real provider edit\n"}],
                "warnings": [],
            }
        if operation == "analyze_command_result":
            return {
                "provider": provider,
                "model": input_payload["model"],
                "is_fake": False,
                "iteration": input_payload["payload"]["iteration"],
                "summary": "Mock command analysis.",
                "retryable": True,
                "findings": ["failed"],
            }
        if operation == "propose_retry_edits":
            return {
                "provider": provider,
                "model": input_payload["model"],
                "is_fake": False,
                "iteration": input_payload["payload"]["error_context"]["iteration"],
                "action": "needs_human",
                "reason": "mock has no retry",
                "next_action": "review_autonomous_agent_failure",
                "edits": [],
                "warnings": [],
            }
        if operation == "review_final_result":
            status = input_payload["payload"]["invocation_context"]["status"]
            final_status = "success" if status == "succeeded" else status
            return {
                "provider": provider,
                "model": input_payload["model"],
                "is_fake": False,
                "review": {
                    "related_to_task": True,
                    "files_make_sense": True,
                    "command_passed": None,
                    "blockers": input_payload["payload"]["invocation_context"]["blockers"],
                    "warnings": input_payload["payload"]["invocation_context"]["warnings"],
                    "next_action": "review_autonomous_agent_output"
                    if status == "succeeded"
                    else "review_autonomous_agent_failure",
                },
                "final_result": {
                    "status": final_status,
                    "complete": final_status == "success",
                    "summary": "mock review",
                    "files_changed": [
                        change["path"] for change in input_payload["payload"]["invocation_context"]["files_changed"]
                    ],
                    "tests_passed": None,
                    "test_summary": "mock",
                    "blockers": input_payload["payload"]["invocation_context"]["blockers"],
                    "warnings": input_payload["payload"]["invocation_context"]["warnings"],
                    "learnings": [],
                    "next_action": "review_autonomous_agent_output"
                    if status == "succeeded"
                    else "review_autonomous_agent_failure",
                },
            }
        raise AssertionError(f"unexpected operation: {operation}")


def _service_with_stub_provider(provider: StubAutonomousAgentProvider) -> DefaultAutonomousAgentService:
    return DefaultAutonomousAgentService(
        autonomous_agent_provider_client=AutonomousAgentProviderClient(fake_provider=provider)
    )


def _service_with_mock_real_provider(client: MockProviderRuntimeClient) -> DefaultAutonomousAgentService:
    return DefaultAutonomousAgentService(
        autonomous_agent_provider_client=AutonomousAgentProviderClient(provider_runtime_client=client)
    )


def test_omniroute_autonomous_agent_client_parses_chat_completion_json() -> None:
    client = OmniRouteAutonomousAgentClient(settings=_real_provider_settings())
    payload = client._extract_structured_payload(
        {
            "choices": [
                {
                    "message": {
                        "content": '{"provider":"omniroute","model":"cx/test-model","is_fake":false}'
                    }
                }
            ]
        }
    )

    assert payload == {"provider": "omniroute", "model": "cx/test-model", "is_fake": False}


def test_omniroute_autonomous_agent_client_rejects_invalid_chat_completion_json() -> None:
    client = OmniRouteAutonomousAgentClient(settings=_real_provider_settings())

    with pytest.raises(AutonomousAgentProviderError) as exc_info:
        client._extract_structured_payload({"choices": [{"message": {"content": "not-json"}}]})

    assert exc_info.value.blocker == "provider_response_parse_failed"


def test_omniroute_autonomous_agent_client_parses_event_stream_json() -> None:
    client = OmniRouteAutonomousAgentClient(settings=_real_provider_settings())
    payload = client._extract_streaming_payload(
        "\n".join(
            [
                'data: {"choices":[{"delta":{"content":"{\\"provider\\":\\"omniroute\\","}}]}',
                'data: {"choices":[{"delta":{"content":"\\"model\\":\\"cx/test-model\\",\\"is_fake\\":false}"}}]}',
                "data: [DONE]",
            ]
        )
    )

    assert payload == {"provider": "omniroute", "model": "cx/test-model", "is_fake": False}


def test_omniroute_autonomous_agent_client_rejects_invalid_event_stream_json() -> None:
    client = OmniRouteAutonomousAgentClient(settings=_real_provider_settings())

    with pytest.raises(AutonomousAgentProviderError) as exc_info:
        client._extract_streaming_payload('data: {"choices":[{"delta":{"content":"not-json"}}]}\ndata: [DONE]')

    assert exc_info.value.blocker == "provider_response_parse_failed"


@pytest.mark.asyncio
async def test_default_autonomous_agent_writes_file_runs_allowlisted_command_and_records_artifacts(
    tmp_path: Path,
    memory_db_session,
) -> None:
    (tmp_path / "test_sample.py").write_text("def test_sample():\n    assert True\n", encoding="utf-8")
    task = await _project_and_task(memory_db_session, tmp_path)

    view = await DefaultAutonomousAgentService().run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(
            read_paths=["test_sample.py"],
            file_edits=[AutonomousAgentFileEdit(path="feature.txt", content="implemented\n")],
            command=["python", "-m", "pytest"],
        ),
        settings=_settings(),
    )

    invocation = view.invocation
    assert invocation.status == "succeeded"
    assert (tmp_path / "feature.txt").read_text(encoding="utf-8") == "implemented\n"
    assert invocation.files_read[0]["path"] == "test_sample.py"
    assert invocation.files_changed[0]["path"] == "feature.txt"
    assert invocation.command_runs[0]["command"] == ["python", "-m", "pytest"]
    assert invocation.command_runs[0]["uses_shell"] is False
    assert invocation.artifacts[0]["kind"] == "default_autonomous_agent_report"
    assert invocation.plan["objective"] == "Make tests pass"
    assert invocation.final_result["status"] == "success"
    assert invocation.review["command_passed"] is True
    assert invocation.iterations_detail[0]["retry_decision"]["action"] == "none"
    assert not (tmp_path / "forgedesk_agent_result.md").exists()
    assert invocation.iterations_detail[0]["applied_edits"][0]["source"] == "manual_override"


@pytest.mark.asyncio
async def test_file_edits_override_does_not_call_real_provider(
    tmp_path: Path,
    memory_db_session,
) -> None:
    (tmp_path / "test_sample.py").write_text("def test_sample():\n    assert True\n", encoding="utf-8")
    task = await _project_and_task(memory_db_session, tmp_path)
    client = MockProviderRuntimeClient(error_operation="review_final_result")

    view = await _service_with_mock_real_provider(client).run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(
            read_paths=["test_sample.py"],
            file_edits=[AutonomousAgentFileEdit(path="feature.txt", content="implemented\n")],
            command=["python", "-m", "pytest"],
        ),
        settings=_real_provider_settings(),
    )

    assert view.invocation.status == "succeeded"
    assert (tmp_path / "feature.txt").read_text(encoding="utf-8") == "implemented\n"
    assert client.calls == []


@pytest.mark.asyncio
async def test_default_autonomous_agent_without_file_edits_uses_fake_provider(
    tmp_path: Path,
    memory_db_session,
) -> None:
    task = await _project_and_task(memory_db_session, tmp_path)

    view = await DefaultAutonomousAgentService().run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(
            provider_mode="fake",
            prompt="Adicionar filtro por status na lista de tickets",
            discovery_terms=["status", "ticket"],
            apply_provider_edits=True,
        ),
        settings=_fake_settings(),
    )

    invocation = view.invocation
    assert invocation.status == "succeeded"
    assert (tmp_path / "forgedesk_agent_result.md").exists()
    assert invocation.plan["provider"]["provider"] == "fake"
    assert invocation.plan["provider"]["is_fake"] is True
    assert invocation.plan["objective"] == "Adicionar filtro por status na lista de tickets"
    assert invocation.iterations_detail[0]["provider_edit_proposal"]["edits"][0]["path"] == "forgedesk_agent_result.md"
    assert invocation.iterations_detail[0]["applied_edits"][0]["source"] == "provider"
    assert invocation.review["source"] == "provider"
    assert invocation.final_result["source"] == "provider"


@pytest.mark.asyncio
async def test_default_autonomous_agent_fake_provider_generates_plan_and_edit(
    tmp_path: Path,
    memory_db_session,
) -> None:
    (tmp_path / "tickets.py").write_text("STATUS = 'open'\n", encoding="utf-8")
    task = await _project_and_task(memory_db_session, tmp_path)

    view = await DefaultAutonomousAgentService().run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(
            provider_mode="fake",
            prompt="Add status filter",
            discovery_terms=["status"],
            discovery_extensions=["py"],
            apply_provider_edits=True,
        ),
        settings=_fake_settings(),
    )

    invocation = view.invocation
    assert invocation.plan["summary"] == "Deterministic fake provider plan for controlled local edits."
    assert invocation.file_candidates[0]["path"] == "tickets.py"
    assert invocation.files_changed[0]["path"] == "forgedesk_agent_result.md"


@pytest.mark.asyncio
async def test_default_autonomous_agent_real_provider_mock_generates_plan_and_dry_run_edit(
    tmp_path: Path,
    memory_db_session,
) -> None:
    task = await _project_and_task(memory_db_session, tmp_path)
    client = MockProviderRuntimeClient()

    view = await _service_with_mock_real_provider(client).run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(prompt="Add status filter"),
        settings=_real_provider_settings(),
    )

    invocation = view.invocation
    assert invocation.status == "succeeded"
    assert invocation.plan["provider"]["provider"] == "omniroute"
    assert invocation.plan["provider"]["is_fake"] is False
    assert invocation.iterations_detail[0]["provider_dry_run"] is True
    assert invocation.iterations_detail[0]["provider_edits_applied"] is False
    assert invocation.iterations_detail[0]["provider_edit_proposal"]["edits"][0]["path"] == "real_provider.txt"
    assert not (tmp_path / "real_provider.txt").exists()
    assert [call["input_payload"]["operation"] for call in client.calls] == [
        "plan",
        "propose_edits",
        "review_final_result",
    ]


@pytest.mark.asyncio
async def test_default_autonomous_agent_apply_provider_edits_applies_real_provider_edit(
    tmp_path: Path,
    memory_db_session,
) -> None:
    task = await _project_and_task(memory_db_session, tmp_path)

    view = await _service_with_mock_real_provider(MockProviderRuntimeClient()).run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(prompt="Add status filter", apply_provider_edits=True),
        settings=_real_provider_settings(),
    )

    invocation = view.invocation
    assert invocation.status == "succeeded"
    assert (tmp_path / "real_provider.txt").read_text(encoding="utf-8") == "real provider edit\n"
    assert invocation.files_changed[0]["path"] == "real_provider.txt"
    assert invocation.iterations_detail[0]["provider_dry_run"] is False
    assert invocation.iterations_detail[0]["provider_edits_applied"] is True


@pytest.mark.asyncio
async def test_default_autonomous_agent_real_provider_parse_error_becomes_blocker(
    tmp_path: Path,
    memory_db_session,
) -> None:
    task = await _project_and_task(memory_db_session, tmp_path)
    client = MockProviderRuntimeClient(error_operation="plan")

    view = await _service_with_mock_real_provider(client).run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(prompt="Invalid provider response"),
        settings=_real_provider_settings(),
    )

    assert view.invocation.status == "blocked"
    assert "provider_response_parse_failed" in view.invocation.blockers
    assert view.invocation.files_changed == []


@pytest.mark.asyncio
async def test_default_autonomous_agent_real_provider_invalid_path_is_blocked(
    tmp_path: Path,
    memory_db_session,
) -> None:
    task = await _project_and_task(memory_db_session, tmp_path)
    client = MockProviderRuntimeClient(
        outputs={
            "propose_edits": {
                "provider": "omniroute",
                "model": "cx/test-model",
                "is_fake": False,
                "summary": "bad path",
                "edits": [{"path": "../outside.txt", "content": "bad\n"}],
                "warnings": [],
            }
        }
    )

    view = await _service_with_mock_real_provider(client).run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(prompt="Bad path", apply_provider_edits=True),
        settings=_real_provider_settings(),
    )

    assert view.invocation.status == "blocked"
    assert "provider_edit_path_invalid" in view.invocation.blockers
    assert not (tmp_path.parent / "outside.txt").exists()


@pytest.mark.asyncio
async def test_default_autonomous_agent_real_provider_non_allowlisted_command_is_blocked(
    tmp_path: Path,
    memory_db_session,
) -> None:
    task = await _project_and_task(memory_db_session, tmp_path)
    client = MockProviderRuntimeClient(
        outputs={
            "plan": {
                "provider": "omniroute",
                "model": "cx/test-model",
                "is_fake": False,
                "objective": "bad command",
                "summary": "bad command",
                "steps": [],
                "file_candidates": [],
                "validation_command": ["python", "-c", "print('unsafe')"],
                "risks": [],
                "success_criteria": [],
            }
        }
    )

    view = await _service_with_mock_real_provider(client).run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(prompt="Bad command", apply_provider_edits=True),
        settings=_real_provider_settings(),
    )

    assert view.invocation.status == "blocked"
    assert "provider_command_not_allowlisted" in view.invocation.blockers
    assert view.invocation.command_runs == []


@pytest.mark.asyncio
async def test_default_autonomous_agent_real_provider_sanitizes_secret_outputs(
    tmp_path: Path,
    memory_db_session,
) -> None:
    token = "omniroute-secret-token"
    task = await _project_and_task(memory_db_session, tmp_path)
    client = MockProviderRuntimeClient(
        outputs={
            "plan": {
                "provider": "omniroute",
                "model": "cx/test-model",
                "is_fake": False,
                "objective": f"plan {token}",
                "summary": f"summary {token}",
                "steps": [],
                "file_candidates": [],
                "validation_command": None,
                "risks": [f"risk {token}"],
                "success_criteria": [],
            },
            "propose_edits": {
                "provider": "omniroute",
                "model": "cx/test-model",
                "is_fake": False,
                "summary": f"edit {token}",
                "edits": [{"path": "secret_output.txt", "content": f"value={token}\n"}],
                "warnings": [f"warning {token}"],
            },
        }
    )

    view = await _service_with_mock_real_provider(client).run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(prompt=f"Use {token}"),
        settings=_real_provider_settings(api_key=token),
    )

    serialized = str(
        {
            "plan": view.invocation.plan,
            "iterations_detail": view.invocation.iterations_detail,
            "logs": view.invocation.logs,
            "artifacts": view.invocation.artifacts,
        }
    )
    assert token not in serialized
    assert "<redacted>" in serialized


@pytest.mark.asyncio
async def test_default_autonomous_agent_rejects_file_write_outside_project(
    tmp_path: Path,
    memory_db_session,
) -> None:
    task = await _project_and_task(memory_db_session, tmp_path)

    with pytest.raises(ValidationError, match="escapes project"):
        await DefaultAutonomousAgentService().run(
            memory_db_session,
            task_id=task.id,
            payload=RunDefaultAutonomousAgentRequest(
                file_edits=[AutonomousAgentFileEdit(path="../outside.txt", content="bad\n")]
            ),
            settings=_settings(),
        )


@pytest.mark.asyncio
async def test_default_autonomous_agent_blocks_provider_generated_path_outside_project(
    tmp_path: Path,
    memory_db_session,
) -> None:
    task = await _project_and_task(memory_db_session, tmp_path)
    provider = StubAutonomousAgentProvider(
        edit_output=ProviderAgentEditProposal(
            provider="fake",
            model="stub-provider-model",
            is_fake=True,
            summary="bad path",
            edits=[AutonomousAgentFileEdit(path="../outside.txt", content="bad\n")],
        )
    )

    view = await _service_with_stub_provider(provider).run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(
            provider_mode="fake",
            prompt="Write file",
            apply_provider_edits=True,
        ),
        settings=_fake_settings(),
    )

    assert view.invocation.status == "blocked"
    assert "provider_edit_path_invalid" in view.invocation.blockers
    assert not (tmp_path.parent / "outside.txt").exists()


@pytest.mark.asyncio
async def test_default_autonomous_agent_blocks_non_allowlisted_command(
    tmp_path: Path,
    memory_db_session,
) -> None:
    task = await _project_and_task(memory_db_session, tmp_path)

    view = await DefaultAutonomousAgentService().run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(command=["python", "-c", "print('unsafe')"]),
        settings=_settings(),
    )

    assert view.invocation.status == "blocked"
    assert "project_command_not_allowlisted" in view.invocation.blockers
    assert view.invocation.command_runs == []


@pytest.mark.asyncio
async def test_default_autonomous_agent_blocks_provider_generated_non_allowlisted_command(
    tmp_path: Path,
    memory_db_session,
) -> None:
    task = await _project_and_task(memory_db_session, tmp_path)
    provider = StubAutonomousAgentProvider(
        plan_output=ProviderAgentPlan(
            provider="fake",
            model="stub-provider-model",
            is_fake=True,
            objective="bad command",
            summary="bad command",
            validation_command=["python", "-c", "print('unsafe')"],
        )
    )

    view = await _service_with_stub_provider(provider).run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(
            provider_mode="fake",
            prompt="Run generated command",
            apply_provider_edits=True,
        ),
        settings=_fake_settings(),
    )

    assert view.invocation.status == "blocked"
    assert "provider_command_not_allowlisted" in view.invocation.blockers
    assert view.invocation.command_runs == []
    assert not (tmp_path / "stub.txt").exists()


@pytest.mark.asyncio
async def test_default_autonomous_agent_invalid_provider_output_becomes_blocker(
    tmp_path: Path,
    memory_db_session,
) -> None:
    task = await _project_and_task(memory_db_session, tmp_path)
    provider = StubAutonomousAgentProvider(plan_output={"not": "a valid provider plan"})

    view = await _service_with_stub_provider(provider).run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(provider_mode="fake", prompt="Invalid provider output"),
        settings=_fake_settings(),
    )

    assert view.invocation.status == "blocked"
    assert "provider_plan_invalid_output" in view.invocation.blockers
    assert view.invocation.files_changed == []


@pytest.mark.asyncio
async def test_default_autonomous_agent_blocks_when_fake_provider_is_disabled_without_file_edits(
    tmp_path: Path,
    memory_db_session,
) -> None:
    task = await _project_and_task(memory_db_session, tmp_path)
    settings = _settings()
    settings.autonomous_agent_use_fake_provider = False

    view = await DefaultAutonomousAgentService().run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(provider_mode="fake", prompt="Needs provider"),
        settings=settings,
    )

    assert view.invocation.status == "blocked"
    assert "fake_provider_disabled" in view.invocation.blockers
    assert view.invocation.files_changed == []


@pytest.mark.asyncio
async def test_default_autonomous_agent_applies_fallback_edit_after_failed_command(
    tmp_path: Path,
    memory_db_session,
) -> None:
    (tmp_path / "test_sample.py").write_text("def test_sample():\n    assert False\n", encoding="utf-8")
    task = await _project_and_task(memory_db_session, tmp_path)

    view = await DefaultAutonomousAgentService().run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(
            provider_mode="fake",
            fallback_file_edits=[
                AutonomousAgentFileEdit(path="test_sample.py", content="def test_sample():\n    assert True\n")
            ],
            command=["python", "-m", "pytest"],
            apply_provider_edits=True,
        ),
        settings=_fake_settings(),
    )

    assert view.invocation.status == "succeeded"
    assert view.invocation.iterations == 2
    assert len(view.invocation.command_runs) == 2
    assert view.invocation.command_runs[0]["status"] == "failed"
    assert view.invocation.command_runs[1]["status"] == "succeeded"
    assert view.invocation.retry_decisions[0]["action"] == "retry_modified"
    assert view.invocation.final_result["tests_passed"] is True


@pytest.mark.asyncio
async def test_default_autonomous_agent_provider_retry_edits_after_failed_command(
    tmp_path: Path,
    memory_db_session,
) -> None:
    (tmp_path / "test_sample.py").write_text("def test_sample():\n    assert False\n", encoding="utf-8")
    task = await _project_and_task(memory_db_session, tmp_path)

    view = await DefaultAutonomousAgentService().run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(
            provider_mode="fake",
            read_paths=["test_sample.py"],
            command=["python", "-m", "pytest"],
            max_iterations=3,
            apply_provider_edits=True,
        ),
        settings=_fake_settings(),
    )

    invocation = view.invocation
    assert invocation.status == "succeeded"
    assert invocation.iterations == 2
    assert invocation.retry_decisions[0]["source"] == "provider"
    assert invocation.retry_decisions[0]["action"] == "retry_modified"
    assert invocation.retry_decisions[0]["edit_paths"] == ["test_sample.py"]
    assert (tmp_path / "test_sample.py").read_text(encoding="utf-8") == "def test_sample():\n    assert True\n"


@pytest.mark.asyncio
async def test_default_autonomous_agent_fake_planner_discovers_files_and_ignores_large_dirs(
    tmp_path: Path,
    memory_db_session,
) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "status_filter.py").write_text("STATUS = 'open'\n", encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "status_filter.py").write_text("ignored\n", encoding="utf-8")
    task = await _project_and_task(memory_db_session, tmp_path)

    view = await DefaultAutonomousAgentService().run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(
            provider_mode="fake",
            prompt="Add status filter",
            discovery_terms=["status"],
            discovery_extensions=["py"],
            apply_provider_edits=True,
        ),
        settings=_fake_settings(),
    )

    candidate_paths = [candidate["path"] for candidate in view.invocation.file_candidates]
    assert "src/status_filter.py" in candidate_paths
    assert all("node_modules" not in path for path in candidate_paths)
    assert view.invocation.files_read[0]["path"] == "src/status_filter.py"
    assert view.invocation.plan["validation_command"] is None


@pytest.mark.asyncio
async def test_default_autonomous_agent_respects_max_iterations(
    tmp_path: Path,
    memory_db_session,
) -> None:
    (tmp_path / "test_sample.py").write_text("def test_sample():\n    assert False\n", encoding="utf-8")
    task = await _project_and_task(memory_db_session, tmp_path)

    view = await DefaultAutonomousAgentService().run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(
            provider_mode="fake",
            fallback_file_edits=[
                AutonomousAgentFileEdit(path="test_sample.py", content="def test_sample():\n    assert True\n")
            ],
            command=["python", "-m", "pytest"],
            permissions={"max_iterations": 1},
            apply_provider_edits=True,
        ),
        settings=_fake_settings(),
    )

    assert view.invocation.status == "failed"
    assert view.invocation.iterations == 1
    assert len(view.invocation.command_runs) == 1
    assert view.invocation.retry_decisions[0]["reason"] == "max_iterations_reached"


@pytest.mark.asyncio
async def test_default_autonomous_agent_repeated_failure_needs_human(
    tmp_path: Path,
    memory_db_session,
) -> None:
    failing_test = "def test_sample():\n    assert False\n"
    (tmp_path / "test_sample.py").write_text(failing_test, encoding="utf-8")
    task = await _project_and_task(memory_db_session, tmp_path)

    view = await DefaultAutonomousAgentService().run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(
            provider_mode="fake",
            fallback_file_edits=[AutonomousAgentFileEdit(path="test_sample.py", content=failing_test)],
            command=["python", "-m", "pytest"],
            permissions={"max_iterations": 3},
            apply_provider_edits=True,
        ),
        settings=_fake_settings(),
    )

    assert view.invocation.status == "needs_human"
    assert view.invocation.iterations == 2
    assert view.invocation.retry_decisions[-1]["reason"] == "repeated_command_failure"
    assert "autonomous_agent_needs_human_review" in view.invocation.blockers

    flow = await GuidedDeliveryFlowService().get_flow(memory_db_session, task.id)

    assert flow.flow_stage == "default_autonomous_agent"
    assert flow.next_action == "review_autonomous_agent_failure"
    assert flow.autonomous_agent_status == "needs_human"
    assert "autonomous_agent_needs_human_review" in flow.blockers


@pytest.mark.asyncio
async def test_default_autonomous_agent_blocks_when_file_change_limit_is_exceeded(
    tmp_path: Path,
    memory_db_session,
) -> None:
    task = await _project_and_task(memory_db_session, tmp_path)

    view = await DefaultAutonomousAgentService().run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(
            file_edits=[
                AutonomousAgentFileEdit(path="one.txt", content="1\n"),
                AutonomousAgentFileEdit(path="two.txt", content="2\n"),
            ],
            permissions={"max_files_changed": 1},
        ),
        settings=_settings(),
    )

    assert view.invocation.status == "blocked"
    assert "max_files_changed_exceeded" in view.invocation.blockers
    assert not (tmp_path / "one.txt").exists()


@pytest.mark.asyncio
async def test_default_autonomous_agent_sanitizes_secret_values_from_outputs_and_diffs(
    tmp_path: Path,
    memory_db_session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = "ghs_super_secret_test_token"
    monkeypatch.setenv("GITHUB_TOKEN", token)
    (tmp_path / "test_sample.py").write_text("def test_sample():\n    assert True\n", encoding="utf-8")
    task = await _project_and_task(memory_db_session, tmp_path)

    view = await DefaultAutonomousAgentService().run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(
            file_edits=[AutonomousAgentFileEdit(path="feature.txt", content=f"value={token}\n")],
            command=["python", "-m", "pytest"],
        ),
        settings=_settings(),
    )

    serialized = str(
        {
            "diff": view.invocation.diff_summary,
            "files_changed": view.invocation.files_changed,
            "command_runs": view.invocation.command_runs,
            "artifacts": view.invocation.artifacts,
            "logs": view.invocation.logs,
        }
    )
    assert token not in serialized
    assert "<redacted>" in serialized


@pytest.mark.asyncio
async def test_default_autonomous_agent_sanitizes_secret_values_from_provider_prompt_outputs(
    tmp_path: Path,
    memory_db_session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = "ghs_prompt_secret_token"
    monkeypatch.setenv("GITHUB_TOKEN", token)
    task = await _project_and_task(memory_db_session, tmp_path)

    view = await DefaultAutonomousAgentService().run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(provider_mode="fake", prompt=f"write summary with {token}"),
        settings=_fake_settings(),
    )

    serialized = str(
        {
            "plan": view.invocation.plan,
            "files_changed": view.invocation.files_changed,
            "iterations_detail": view.invocation.iterations_detail,
            "logs": view.invocation.logs,
            "diff": view.invocation.diff_summary,
        }
    )
    assert token not in serialized
    assert "<redacted>" in serialized


@pytest.mark.asyncio
async def test_default_autonomous_agent_blocks_real_provider_when_not_configured(
    tmp_path: Path,
    memory_db_session,
) -> None:
    task = await _project_and_task(memory_db_session, tmp_path)

    view = await DefaultAutonomousAgentService().run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(provider_mode="real"),
        settings=_settings(),
    )

    assert view.invocation.status == "blocked"
    assert "provider_not_configured" in view.invocation.blockers
    assert not (tmp_path / "forgedesk_agent_result.md").exists()


@pytest.mark.asyncio
async def test_guided_delivery_flow_reports_latest_default_autonomous_agent_run(
    tmp_path: Path,
    memory_db_session,
) -> None:
    (tmp_path / "test_sample.py").write_text("def test_sample():\n    assert True\n", encoding="utf-8")
    task = await _project_and_task(memory_db_session, tmp_path)
    await DefaultAutonomousAgentService().run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(
            file_edits=[AutonomousAgentFileEdit(path="feature.txt", content="ok\n")],
            command=["python", "-m", "pytest"],
        ),
        settings=_settings(),
    )

    flow = await GuidedDeliveryFlowService().get_flow(memory_db_session, task.id)

    assert flow.flow_stage == "default_autonomous_agent"
    assert flow.next_action == "review_autonomous_agent_output"
    assert flow.autonomous_agent_status == "succeeded"
    assert flow.autonomous_agent_files_changed[0]["path"] == "feature.txt"
    assert flow.autonomous_agent_command_runs[0]["status"] == "succeeded"
    assert flow.autonomous_agent_final_result["status"] == "success"
    assert flow.autonomous_agent_iterations_detail[0]["status"] == "succeeded"
    assert flow.autonomous_agent_provider["provider"] == "omniroute"
    assert flow.autonomous_agent_provider["is_fake"] is False


@pytest.mark.asyncio
async def test_guided_delivery_flow_reports_real_provider_dry_run_preview(
    tmp_path: Path,
    memory_db_session,
) -> None:
    task = await _project_and_task(memory_db_session, tmp_path)
    await _service_with_mock_real_provider(MockProviderRuntimeClient()).run(
        memory_db_session,
        task_id=task.id,
        payload=RunDefaultAutonomousAgentRequest(prompt="Preview real provider"),
        settings=_real_provider_settings(),
    )

    flow = await GuidedDeliveryFlowService().get_flow(memory_db_session, task.id)

    assert flow.autonomous_agent_provider["provider"] == "omniroute"
    assert flow.autonomous_agent_provider["is_fake"] is False
    assert flow.autonomous_agent_provider_dry_run is True
    assert flow.autonomous_agent_provider_edits_applied is False
    assert flow.autonomous_agent_provider_generated_edits[0]["edits"][0]["path"] == "real_provider.txt"
