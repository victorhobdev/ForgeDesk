from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.core.errors import ConflictError
from app.models.execution_runtime import ExecutionArtifact, ExecutionAttempt, ExecutionLog, ExecutionResult
from app.services.execution_runtime_service import ExecutionRuntimeService
from app.services.runtime_alpha_policy_service import RuntimeAlphaPreflight
from app.services.sandbox_workspace_service import SandboxWorkspaceService
from app.services.tool_runner_service import ToolResult


def test_execution_runtime_models_reject_invalid_statuses_and_artifact_kinds() -> None:
    with pytest.raises(ValueError):
        ExecutionAttempt(
            execution_request_id=uuid4(),
            execution_operation_id=uuid4(),
            execution_approval_record_id=uuid4(),
            task_id=uuid4(),
            project_id=uuid4(),
            requested_action_class="read_only",
            approved_context_hash="a" * 64,
            current_context_hash="a" * 64,
            runtime_policy_version="runtime-alpha-policy-v1",
            sandbox_root="sandbox",
            status="queued",
        )

    with pytest.raises(ValueError):
        ExecutionResult(
            execution_attempt_id=uuid4(),
            task_id=uuid4(),
            project_id=uuid4(),
            status="completed",
        )

    with pytest.raises(ValueError):
        ExecutionLog(
            execution_attempt_id=uuid4(),
            sequence=1,
            level="debug",
            message="debug is not part of the audit contract",
        )

    with pytest.raises(ValueError):
        ExecutionArtifact(
            execution_attempt_id=uuid4(),
            task_id=uuid4(),
            project_id=uuid4(),
            kind="secret_dump",
            name="bad.json",
            path="bad.json",
            sha256="a" * 64,
        )


@pytest.mark.asyncio
async def test_execution_runtime_service_creates_attempt_result_log_and_artifact(
    memory_db_session,
    tmp_path: Path,
) -> None:
    task_id = uuid4()
    project_id = uuid4()
    approval_id = uuid4()
    request_id = uuid4()
    operation_id = uuid4()
    context_hash = "a" * 64
    intent_view = SimpleNamespace(
        approval_record=SimpleNamespace(
            id=approval_id,
            task_id=task_id,
            project_id=project_id,
            requested_action_class="read_only",
            decision="approved_for_planning",
            approval_scope="planning_only",
            permission_decision="allowed_for_planning",
            context_snapshot={"task": {"id": str(task_id)}},
        ),
        request=SimpleNamespace(
            id=request_id,
            task_id=task_id,
            project_id=project_id,
            execution_approval_record_id=approval_id,
            requested_action_class="read_only",
            approved_context_hash=context_hash,
            status="approved_for_planning",
            validity_status="current",
        ),
        operation=SimpleNamespace(
            id=operation_id,
            task_id=task_id,
            project_id=project_id,
            execution_request_id=request_id,
            execution_approval_record_id=approval_id,
            requested_action_class="read_only",
            approved_context_hash=context_hash,
            status="approved_for_planning",
            validity_status="current",
        ),
        stale_flags=SimpleNamespace(
            current_context_hash=context_hash,
            approved_context_hash=context_hash,
            effective_stale=False,
        ),
    )

    async def get_execution_request(_session, _request_id):
        return intent_view

    service = ExecutionRuntimeService(
        execution_intent_service=SimpleNamespace(get_execution_request=get_execution_request),
        sandbox_workspace_service=SandboxWorkspaceService(base_root=tmp_path / "sandboxes"),
    )

    view = await service.create_runtime_alpha_attempt(memory_db_session, request_id)

    assert view.attempt.status == "succeeded"
    assert view.result is not None
    assert view.result.status == "succeeded"
    assert [log.sequence for log in view.logs] == [1, 2, 3, 4, 5, 6, 7]
    assert [artifact.kind for artifact in view.artifacts] == [
        "context_snapshot",
        "runtime_metadata",
        "diagnostic_report",
    ]
    assert Path(view.artifacts[0].path).is_file()
    assert Path(view.artifacts[1].path).is_file()
    assert Path(view.artifacts[2].path).is_file()
    assert view.preflight.allowed is True
    assert view.attempt.attempt_metadata["preflight"]["shell_allowed"] is False
    assert view.attempt.attempt_metadata["tool_results"][0]["tool_name"] == "write_context_snapshot_artifact"
    assert view.attempt.attempt_metadata["tool_results"][1]["tool_name"] == "summarize_task_context"
    assert view.attempt.attempt_metadata["agent_output"]["agent_id"] == "diagnostic_agent"
    assert view.result.result_metadata["writes_working_tree"] is False
    assert view.result.result_metadata["tool_calls"] == 4
    assert view.result.result_metadata["agent_invocations"] == 1


@pytest.mark.asyncio
async def test_execution_runtime_service_blocks_when_preflight_blocks(
    memory_db_session,
    tmp_path: Path,
) -> None:
    request_id = uuid4()
    intent_view = SimpleNamespace(request=SimpleNamespace(requested_action_class="read_only"))

    class BlockingPolicy:
        def evaluate_intent(self, _intent_view):
            return RuntimeAlphaPreflight(
                allowed=False,
                blockers=["context_stale"],
                policy_version="runtime-alpha-policy-v1",
                runtime_enabled=True,
                sandbox_required=True,
                logs_required=True,
                artifacts_required=True,
                working_tree_write_allowed=False,
                shell_allowed=False,
                git_allowed=False,
                network_allowed=False,
                secrets_allowed=False,
                queue_allowed=False,
                patch_application_allowed=False,
            )

    async def get_execution_request(_session, _request_id):
        return intent_view

    service = ExecutionRuntimeService(
        execution_intent_service=SimpleNamespace(get_execution_request=get_execution_request),
        runtime_alpha_policy_service=BlockingPolicy(),
        sandbox_workspace_service=SandboxWorkspaceService(base_root=tmp_path / "sandboxes"),
    )

    with pytest.raises(ConflictError, match="context_stale"):
        await service.create_runtime_alpha_attempt(memory_db_session, request_id)


@pytest.mark.asyncio
async def test_execution_runtime_service_persists_failed_attempt_when_internal_tool_fails(
    memory_db_session,
    tmp_path: Path,
) -> None:
    task_id = uuid4()
    project_id = uuid4()
    approval_id = uuid4()
    request_id = uuid4()
    operation_id = uuid4()
    context_hash = "a" * 64
    intent_view = SimpleNamespace(
        approval_record=SimpleNamespace(
            id=approval_id,
            task_id=task_id,
            project_id=project_id,
            requested_action_class="read_only",
            decision="approved_for_planning",
            approval_scope="planning_only",
            permission_decision="allowed_for_planning",
            context_snapshot={"task": {"id": str(task_id), "title": "Runtime alpha"}},
        ),
        request=SimpleNamespace(
            id=request_id,
            task_id=task_id,
            project_id=project_id,
            execution_approval_record_id=approval_id,
            requested_action_class="read_only",
            approved_context_hash=context_hash,
            status="approved_for_planning",
            validity_status="current",
        ),
        operation=SimpleNamespace(
            id=operation_id,
            task_id=task_id,
            project_id=project_id,
            execution_request_id=request_id,
            execution_approval_record_id=approval_id,
            requested_action_class="read_only",
            approved_context_hash=context_hash,
            status="approved_for_planning",
            validity_status="current",
        ),
        stale_flags=SimpleNamespace(
            current_context_hash=context_hash,
            approved_context_hash=context_hash,
            effective_stale=False,
        ),
    )

    async def get_execution_request(_session, _request_id):
        return intent_view

    class FailingArtifactToolRunner:
        def run_tool(self, *, workspace, tool_name, input_payload):
            if tool_name == "summarize_task_context":
                return ToolResult(
                    tool_name=tool_name,
                    status="succeeded",
                    output={
                        "task_title": "Runtime alpha",
                        "active_continue_gates": [],
                        "task_block_count": 0,
                    },
                    error=None,
                    stdout="",
                    stderr="",
                    duration_ms=0,
                    output_truncated=False,
                )
            return ToolResult(
                tool_name=tool_name,
                status="blocked",
                output=None,
                error="simulated_artifact_block",
                stdout="",
                stderr="simulated_artifact_block",
                duration_ms=0,
                output_truncated=False,
            )

    service = ExecutionRuntimeService(
        execution_intent_service=SimpleNamespace(get_execution_request=get_execution_request),
        sandbox_workspace_service=SandboxWorkspaceService(base_root=tmp_path / "sandboxes"),
        tool_runner_service=FailingArtifactToolRunner(),
    )

    view = await service.create_runtime_alpha_attempt(memory_db_session, request_id)

    assert view.attempt.status == "failed"
    assert view.result is not None
    assert view.result.status == "failed"
    assert view.result.error_message == "simulated_artifact_block"
    assert any(log.level == "error" for log in view.logs)
    assert [artifact.kind for artifact in view.artifacts] == ["context_snapshot"]


@pytest.mark.asyncio
async def test_execution_runtime_service_persists_failed_attempt_when_context_artifact_write_fails(
    memory_db_session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task_id = uuid4()
    project_id = uuid4()
    approval_id = uuid4()
    request_id = uuid4()
    operation_id = uuid4()
    context_hash = "a" * 64
    intent_view = SimpleNamespace(
        approval_record=SimpleNamespace(
            id=approval_id,
            task_id=task_id,
            project_id=project_id,
            requested_action_class="read_only",
            decision="approved_for_planning",
            approval_scope="planning_only",
            permission_decision="allowed_for_planning",
            context_snapshot={"task": {"id": str(task_id), "title": "Runtime alpha"}},
        ),
        request=SimpleNamespace(
            id=request_id,
            task_id=task_id,
            project_id=project_id,
            execution_approval_record_id=approval_id,
            requested_action_class="read_only",
            approved_context_hash=context_hash,
            status="approved_for_planning",
            validity_status="current",
        ),
        operation=SimpleNamespace(
            id=operation_id,
            task_id=task_id,
            project_id=project_id,
            execution_request_id=request_id,
            execution_approval_record_id=approval_id,
            requested_action_class="read_only",
            approved_context_hash=context_hash,
            status="approved_for_planning",
            validity_status="current",
        ),
        stale_flags=SimpleNamespace(
            current_context_hash=context_hash,
            approved_context_hash=context_hash,
            effective_stale=False,
        ),
    )

    async def get_execution_request(_session, _request_id):
        return intent_view

    service = ExecutionRuntimeService(
        execution_intent_service=SimpleNamespace(get_execution_request=get_execution_request),
        sandbox_workspace_service=SandboxWorkspaceService(base_root=tmp_path / "sandboxes"),
    )

    def fail_context_artifact(*_args, **_kwargs):
        raise OSError("simulated disk failure")

    monkeypatch.setattr(service, "_write_json_artifact", fail_context_artifact)

    view = await service.create_runtime_alpha_attempt(memory_db_session, request_id)

    assert view.attempt.status == "failed"
    assert view.result is not None
    assert view.result.status == "failed"
    assert view.result.error_message == "OSError"
    assert any(log.level == "error" for log in view.logs)
    assert view.artifacts == []
