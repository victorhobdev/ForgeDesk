from __future__ import annotations

import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from app.core.errors import ValidationError
from app.services.sandbox_workspace_service import SandboxWorkspace, SandboxWorkspaceService


TOOL_RUNNER_POLICY_VERSION = "runtime-alpha-tool-runner-v1"
SAFE_TOOL_NAMES = {"summarize_task_context", "write_text_artifact"}


@dataclass(frozen=True)
class ToolResult:
    tool_name: str
    status: str
    output: dict[str, Any] | None
    error: str | None
    stdout: str
    stderr: str
    duration_ms: int
    output_truncated: bool
    policy_version: str = TOOL_RUNNER_POLICY_VERSION


class ToolRunnerService:
    def __init__(
        self,
        sandbox_workspace_service: SandboxWorkspaceService | None = None,
        *,
        timeout_ms: int = 1_000,
        max_output_chars: int = 4_000,
        max_artifact_bytes: int = 64_000,
    ):
        self.sandbox_workspace_service = sandbox_workspace_service or SandboxWorkspaceService()
        self.timeout_ms = timeout_ms
        self.max_output_chars = max_output_chars
        self.max_artifact_bytes = max_artifact_bytes
        self._registry: dict[str, Callable[[SandboxWorkspace, dict[str, Any]], dict[str, Any]]] = {
            "summarize_task_context": self._summarize_task_context,
            "write_text_artifact": self._write_text_artifact,
        }

    def run_tool(
        self,
        *,
        workspace: SandboxWorkspace,
        tool_name: str,
        input_payload: dict[str, Any],
    ) -> ToolResult:
        started = time.monotonic()
        tool = self._registry.get(tool_name)
        if tool is None or tool_name not in SAFE_TOOL_NAMES:
            return self._result(
                tool_name=tool_name,
                status="blocked",
                output=None,
                error="tool_not_allowed",
                started=started,
            )

        try:
            executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="forgedesk-tool-runner")
            future = executor.submit(tool, workspace, input_payload)
            try:
                output = future.result(timeout=self.timeout_ms / 1000)
            except FutureTimeoutError:
                future.cancel()
                executor.shutdown(wait=False, cancel_futures=True)
                return ToolResult(
                    tool_name=tool_name,
                    status="timeout",
                    output=None,
                    error="tool_timeout",
                    stdout="",
                    stderr="tool_timeout",
                    duration_ms=int((time.monotonic() - started) * 1000),
                    output_truncated=False,
                )
            finally:
                if not future.cancelled() and future.done():
                    executor.shutdown(wait=True)
        except ValidationError as exc:
            return self._result(
                tool_name=tool_name,
                status="blocked",
                output=None,
                error=exc.detail,
                started=started,
            )
        except Exception as exc:
            return self._result(
                tool_name=tool_name,
                status="failed",
                output=None,
                error=type(exc).__name__,
                started=started,
            )

        duration_ms = int((time.monotonic() - started) * 1000)
        output, output_truncated = self._limit_output(output)
        return ToolResult(
            tool_name=tool_name,
            status="succeeded",
            output=output,
            error=None,
            stdout="",
            stderr="",
            duration_ms=duration_ms,
            output_truncated=output_truncated,
        )

    def _summarize_task_context(
        self,
        _workspace: SandboxWorkspace,
        input_payload: dict[str, Any],
    ) -> dict[str, Any]:
        context_snapshot = input_payload.get("context_snapshot")
        if not isinstance(context_snapshot, dict):
            raise ValidationError("context_snapshot is required.")

        task = context_snapshot.get("task") or {}
        project = context_snapshot.get("project") or {}
        task_blocks = context_snapshot.get("task_blocks") or []
        active_gates = context_snapshot.get("active_gates") or {}
        return {
            "task_id": task.get("id"),
            "task_title": task.get("title"),
            "project_id": project.get("id"),
            "project_name": project.get("name"),
            "task_block_count": len(task_blocks) if isinstance(task_blocks, list) else 0,
            "active_continue_gates": sorted(
                gate
                for gate, decision in active_gates.items()
                if isinstance(decision, dict) and decision.get("decision") == "continue"
            ),
        }

    def _write_text_artifact(
        self,
        workspace: SandboxWorkspace,
        input_payload: dict[str, Any],
    ) -> dict[str, Any]:
        relative_path = input_payload.get("relative_path")
        content = input_payload.get("content")
        if not isinstance(relative_path, str) or not relative_path.strip():
            raise ValidationError("relative_path is required.")
        if not isinstance(content, str):
            raise ValidationError("content must be text.")
        encoded = content.encode("utf-8")
        if len(encoded) > self.max_artifact_bytes:
            raise ValidationError("artifact content exceeds safe tool limit.")

        artifact_path = self.sandbox_workspace_service.resolve_inside_workspace(
            workspace,
            relative_path,
        )
        self._ensure_artifact_path(workspace, artifact_path)
        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        artifact_path.write_bytes(encoded)
        return {
            "path": str(artifact_path),
            "size_bytes": len(encoded),
            "sha256": hashlib.sha256(encoded).hexdigest(),
        }

    def _ensure_artifact_path(self, workspace: SandboxWorkspace, path: Path) -> None:
        try:
            path.resolve().relative_to(workspace.artifacts_path.resolve())
        except ValueError as exc:
            raise ValidationError("tool artifact path must stay under artifacts/.") from exc

    def _limit_output(self, output: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        serialized = json.dumps(output, ensure_ascii=False, sort_keys=True)
        if len(serialized) <= self.max_output_chars:
            return output, False

        return {
            "truncated": True,
            "preview": serialized[: self.max_output_chars],
        }, True

    def _result(
        self,
        *,
        tool_name: str,
        status: str,
        output: dict[str, Any] | None,
        error: str | None,
        started: float,
    ) -> ToolResult:
        return ToolResult(
            tool_name=tool_name,
            status=status,
            output=output,
            error=error,
            stdout="",
            stderr=error or "",
            duration_ms=int((time.monotonic() - started) * 1000),
            output_truncated=False,
        )
