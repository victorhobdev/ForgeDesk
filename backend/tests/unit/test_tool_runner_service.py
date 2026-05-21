from pathlib import Path
import time
from uuid import uuid4

from app.services.sandbox_workspace_service import SandboxWorkspaceService
from app.services.tool_runner_service import ToolRunnerService


def _workspace(tmp_path: Path):
    sandbox_service = SandboxWorkspaceService(base_root=tmp_path / "sandboxes")
    return sandbox_service.prepare_workspace(
        task_id=uuid4(),
        attempt_id=uuid4(),
        context_hash="a" * 64,
    )


def test_tool_runner_runs_allowlisted_context_summary_tool(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)
    result = ToolRunnerService().run_tool(
        workspace=workspace,
        tool_name="summarize_task_context",
        input_payload={
            "context_snapshot": {
                "project": {"id": "project-id", "name": "ForgeDesk"},
                "task": {"id": "task-id", "title": "Runtime alpha"},
                "task_blocks": [{"id": "block-id"}],
                "active_gates": {
                    "briefing": {"decision": "continue"},
                    "risk": {"decision": "blocked"},
                },
            }
        },
    )

    assert result.status == "succeeded"
    assert result.error is None
    assert result.output["task_title"] == "Runtime alpha"
    assert result.output["task_block_count"] == 1
    assert result.output["active_continue_gates"] == ["briefing"]


def test_tool_runner_blocks_unknown_tool(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)
    result = ToolRunnerService().run_tool(
        workspace=workspace,
        tool_name="shell",
        input_payload={},
    )

    assert result.status == "blocked"
    assert result.error == "tool_not_allowed"


def test_tool_runner_blocks_artifact_path_escape(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)
    result = ToolRunnerService().run_tool(
        workspace=workspace,
        tool_name="write_text_artifact",
        input_payload={"relative_path": "../outside.txt", "content": "bad"},
    )

    assert result.status == "blocked"
    assert "escapes sandbox" in result.error


def test_tool_runner_blocks_symlink_escape_before_write(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)
    outside_dir = tmp_path / "outside"
    outside_dir.mkdir()
    link_path = workspace.artifacts_path / "outside-link"
    try:
        link_path.symlink_to(outside_dir, target_is_directory=True)
    except OSError as exc:
        import pytest

        pytest.skip(f"symlink creation is unavailable in this environment: {exc}")

    result = ToolRunnerService().run_tool(
        workspace=workspace,
        tool_name="write_text_artifact",
        input_payload={"relative_path": "artifacts/outside-link/report.txt", "content": "bad"},
    )

    assert result.status == "blocked"
    assert "escapes sandbox" in result.error
    assert not (outside_dir / "report.txt").exists()


def test_tool_runner_writes_only_under_artifacts(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)
    result = ToolRunnerService().run_tool(
        workspace=workspace,
        tool_name="write_text_artifact",
        input_payload={"relative_path": "artifacts/report.txt", "content": "safe"},
    )

    assert result.status == "succeeded"
    assert Path(result.output["path"]).read_text(encoding="utf-8") == "safe"
    assert Path(result.output["path"]).resolve().is_relative_to(workspace.artifacts_path.resolve())


def test_tool_runner_truncates_large_output(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)
    result = ToolRunnerService(max_output_chars=20).run_tool(
        workspace=workspace,
        tool_name="summarize_task_context",
        input_payload={
            "context_snapshot": {
                "project": {"id": "p", "name": "x" * 100},
                "task": {"id": "t", "title": "y" * 100},
                "task_blocks": [],
                "active_gates": {},
            }
        },
    )

    assert result.status == "succeeded"
    assert result.output_truncated is True
    assert result.output["truncated"] is True


def test_tool_runner_marks_slow_internal_tool_as_timeout(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)
    runner = ToolRunnerService(timeout_ms=10)

    def slow_tool(_workspace, _payload):
        time.sleep(0.2)
        return {"ok": True}

    runner._registry["summarize_task_context"] = slow_tool

    started = time.monotonic()
    result = runner.run_tool(
        workspace=workspace,
        tool_name="summarize_task_context",
        input_payload={},
    )

    assert result.status == "timeout"
    assert result.error == "tool_timeout"
    assert time.monotonic() - started < 0.15


def test_tool_runner_blocks_large_artifact_content(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)
    runner = ToolRunnerService(max_artifact_bytes=8)

    result = runner.run_tool(
        workspace=workspace,
        tool_name="write_text_artifact",
        input_payload={"relative_path": "artifacts/large.txt", "content": "x" * 9},
    )

    assert result.status == "blocked"
    assert result.error == "artifact content exceeds safe tool limit."
    assert not (workspace.artifacts_path / "large.txt").exists()
