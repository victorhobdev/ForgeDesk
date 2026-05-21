from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.models.execution_runtime import ExecutionArtifact, ExecutionAttempt, ExecutionLog, ExecutionResult
from app.services.diagnostic_agent_service import DiagnosticAgentService
from app.services.execution_intent_service import ExecutionIntentService
from app.services.runtime_alpha_policy_service import RuntimeAlphaPolicyService, RuntimeAlphaPreflight
from app.services.sandbox_workspace_service import SandboxWorkspaceService
from app.services.tool_runner_service import ToolResult, ToolRunnerService


RUNTIME_ALPHA_SOURCE_NAME = "execution_runtime_service"


@dataclass(frozen=True)
class ExecutionAttemptView:
    attempt: ExecutionAttempt
    result: ExecutionResult | None
    logs: list[ExecutionLog]
    artifacts: list[ExecutionArtifact]
    preflight: RuntimeAlphaPreflight


class ExecutionRuntimeService:
    def __init__(
        self,
        execution_intent_service: ExecutionIntentService | None = None,
        runtime_alpha_policy_service: RuntimeAlphaPolicyService | None = None,
        sandbox_workspace_service: SandboxWorkspaceService | None = None,
        tool_runner_service: ToolRunnerService | None = None,
        diagnostic_agent_service: DiagnosticAgentService | None = None,
    ):
        self.execution_intent_service = execution_intent_service or ExecutionIntentService()
        self.runtime_alpha_policy_service = runtime_alpha_policy_service or RuntimeAlphaPolicyService()
        self.sandbox_workspace_service = sandbox_workspace_service or SandboxWorkspaceService()
        self.tool_runner_service = tool_runner_service or ToolRunnerService(
            sandbox_workspace_service=self.sandbox_workspace_service
        )
        self.diagnostic_agent_service = diagnostic_agent_service or DiagnosticAgentService()

    async def create_runtime_alpha_attempt(
        self,
        session: AsyncSession,
        request_id: UUID,
        *,
        source_metadata: dict | None = None,
    ) -> ExecutionAttemptView:
        intent_view = await self.execution_intent_service.get_execution_request(session, request_id)
        preflight = self.runtime_alpha_policy_service.evaluate_intent(intent_view)
        if not preflight.allowed:
            raise ConflictError(
                "runtime alpha preflight blocked: " + ", ".join(sorted(preflight.blockers))
            )

        attempt_id = uuid4()
        workspace = self.sandbox_workspace_service.prepare_workspace(
            task_id=intent_view.request.task_id,
            attempt_id=attempt_id,
            context_hash=intent_view.stale_flags.current_context_hash,
        )
        created_at = datetime.now(timezone.utc)
        artifact_path = self.sandbox_workspace_service.resolve_inside_workspace(
            workspace,
            "artifacts/context_snapshot.json",
        )
        context_artifact_error = None
        artifact_digest: dict[str, int | str] | None = None
        try:
            artifact_digest = self._write_json_artifact(
                artifact_path,
                intent_view.approval_record.context_snapshot,
            )
        except Exception as exc:
            context_artifact_error = type(exc).__name__
        context_artifact_result = ToolResult(
            tool_name="write_context_snapshot_artifact",
            status="failed" if context_artifact_error is not None else "succeeded",
            output=(
                {
                    "path": str(artifact_path),
                    "size_bytes": artifact_digest["size_bytes"],
                    "sha256": artifact_digest["sha256"],
                }
                if artifact_digest is not None
                else None
            ),
            error=context_artifact_error,
            stdout="",
            stderr=context_artifact_error or "",
            duration_ms=0,
            output_truncated=False,
        )
        summary_tool_result: ToolResult | None = None
        if context_artifact_error is None:
            summary_tool_result = self.tool_runner_service.run_tool(
                workspace=workspace,
                tool_name="summarize_task_context",
                input_payload={"context_snapshot": intent_view.approval_record.context_snapshot},
            )
        metadata_tool_result: ToolResult | None = None
        metadata_artifact_digest: dict[str, int | str] | None = None
        metadata_artifact_path = self.sandbox_workspace_service.resolve_inside_workspace(
            workspace,
            "artifacts/runtime_metadata.json",
        )
        if summary_tool_result is not None and summary_tool_result.status == "succeeded":
            metadata_content = json.dumps(
                {
                    "runtime": "alpha",
                    "context_summary": summary_tool_result.output,
                    "dangerous_capabilities": {
                        "uses_shell": False,
                        "uses_git": False,
                        "uses_network": False,
                        "writes_working_tree": False,
                        "applies_patch": False,
                    },
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            metadata_tool_result = self.tool_runner_service.run_tool(
                workspace=workspace,
                tool_name="write_text_artifact",
                input_payload={
                    "relative_path": "artifacts/runtime_metadata.json",
                    "content": metadata_content,
                },
            )
            if metadata_tool_result.output is not None:
                metadata_artifact_digest = {
                    "size_bytes": metadata_tool_result.output["size_bytes"],
                    "sha256": metadata_tool_result.output["sha256"],
                }

        agent_output = None
        diagnostic_tool_result: ToolResult | None = None
        diagnostic_artifact_digest: dict[str, int | str] | None = None
        diagnostic_artifact_path = self.sandbox_workspace_service.resolve_inside_workspace(
            workspace,
            "artifacts/diagnostic_report.json",
        )
        if (
            summary_tool_result is not None
            and summary_tool_result.status == "succeeded"
            and summary_tool_result.output is not None
            and metadata_tool_result is not None
            and metadata_tool_result.status == "succeeded"
        ):
            agent_output = self.diagnostic_agent_service.run(
                context_snapshot=intent_view.approval_record.context_snapshot,
                context_hash=intent_view.stale_flags.current_context_hash,
                context_summary=summary_tool_result.output,
            )
            diagnostic_content = json.dumps(
                asdict(agent_output),
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            diagnostic_tool_result = self.tool_runner_service.run_tool(
                workspace=workspace,
                tool_name="write_text_artifact",
                input_payload={
                    "relative_path": "artifacts/diagnostic_report.json",
                    "content": diagnostic_content,
                },
            )
            if diagnostic_tool_result.output is not None:
                diagnostic_artifact_digest = {
                    "size_bytes": diagnostic_tool_result.output["size_bytes"],
                    "sha256": diagnostic_tool_result.output["sha256"],
                }

        tool_results = [
            context_artifact_result,
            *([summary_tool_result] if summary_tool_result is not None else []),
            *([metadata_tool_result] if metadata_tool_result is not None else []),
            *([diagnostic_tool_result] if diagnostic_tool_result is not None else []),
        ]
        tool_failure = next(
            (tool_result for tool_result in tool_results if tool_result.status != "succeeded"),
            None,
        )
        attempt_status = "failed" if tool_failure is not None else "succeeded"

        attempt = ExecutionAttempt(
            id=attempt_id,
            execution_request_id=intent_view.request.id,
            execution_operation_id=intent_view.operation.id,
            execution_approval_record_id=intent_view.approval_record.id,
            task_id=intent_view.request.task_id,
            project_id=intent_view.request.project_id,
            requested_action_class=intent_view.request.requested_action_class,
            approved_context_hash=intent_view.request.approved_context_hash,
            current_context_hash=intent_view.stale_flags.current_context_hash,
            runtime_policy_version=preflight.policy_version,
            sandbox_root=str(workspace.root_path),
            status=attempt_status,
            failure_reason=tool_failure.error if tool_failure is not None else None,
            attempt_metadata={
                "runtime": "alpha",
                "source_name": RUNTIME_ALPHA_SOURCE_NAME,
                "source_metadata_present": source_metadata is not None,
                "sandbox_cleanup_policy": workspace.cleanup_policy,
                "preflight": asdict(preflight),
                "tool_results": [asdict(tool_result) for tool_result in tool_results],
                "agent_output": asdict(agent_output) if agent_output is not None else None,
            },
            started_at=created_at,
            finished_at=created_at,
        )
        result = ExecutionResult(
            execution_attempt_id=attempt_id,
            task_id=attempt.task_id,
            project_id=attempt.project_id,
            status=attempt_status,
            summary=(
                "Runtime Alpha diagnostic agent completed and produced audit artifacts."
                if tool_failure is None
                else "Runtime Alpha preflight passed, but a safe internal tool failed."
            ),
            error_message=tool_failure.error if tool_failure is not None else None,
            result_metadata={
                "runtime": "alpha",
                "tool_calls": len(tool_results),
                "agent_invocations": 1 if agent_output is not None else 0,
                "agent_status": agent_output.status if agent_output is not None else None,
                "writes_working_tree": False,
                "uses_shell": False,
                "uses_git": False,
                "uses_network": False,
                "applies_patch": False,
            },
        )
        logs = [
            ExecutionLog(
                execution_attempt_id=attempt_id,
                sequence=1,
                level="info",
                message="runtime_alpha_attempt_started",
                log_metadata={"request_id": str(intent_view.request.id)},
            ),
            ExecutionLog(
                execution_attempt_id=attempt_id,
                sequence=2,
                level="info",
                message="context_snapshot_artifact_finished",
                log_metadata=asdict(context_artifact_result),
            ),
            ExecutionLog(
                execution_attempt_id=attempt_id,
                sequence=3,
                level="info" if summary_tool_result is not None and summary_tool_result.status == "succeeded" else "error",
                message="tool_call_summarize_task_context_finished",
                log_metadata=asdict(summary_tool_result) if summary_tool_result is not None else None,
            ),
            ExecutionLog(
                execution_attempt_id=attempt_id,
                sequence=4,
                level="info" if metadata_tool_result is not None and metadata_tool_result.status == "succeeded" else "error",
                message="tool_call_write_text_artifact_finished",
                log_metadata=asdict(metadata_tool_result) if metadata_tool_result is not None else None,
            ),
            ExecutionLog(
                execution_attempt_id=attempt_id,
                sequence=5,
                level="info" if agent_output is not None else "error",
                message="diagnostic_agent_invocation_finished",
                log_metadata=asdict(agent_output) if agent_output is not None else None,
            ),
            ExecutionLog(
                execution_attempt_id=attempt_id,
                sequence=6,
                level="info" if diagnostic_tool_result is not None and diagnostic_tool_result.status == "succeeded" else "error",
                message="tool_call_write_diagnostic_report_finished",
                log_metadata=asdict(diagnostic_tool_result) if diagnostic_tool_result is not None else None,
            ),
            ExecutionLog(
                execution_attempt_id=attempt_id,
                sequence=7,
                level="info" if attempt_status == "succeeded" else "error",
                message="runtime_alpha_attempt_finished",
                log_metadata={"status": attempt_status},
            ),
        ]
        artifacts = []
        if artifact_digest is not None:
            artifacts.append(
                ExecutionArtifact(
                    execution_attempt_id=attempt_id,
                    task_id=attempt.task_id,
                    project_id=attempt.project_id,
                    kind="context_snapshot",
                    name="context_snapshot.json",
                    path=str(artifact_path),
                    content_type="application/json",
                    size_bytes=int(artifact_digest["size_bytes"]),
                    sha256=str(artifact_digest["sha256"]),
                    artifact_metadata={
                        "artifact_type": "context_snapshot",
                        "context_hash": intent_view.stale_flags.current_context_hash,
                        "retention_policy": "sandbox_workspace_cleanup",
                        "cleanup_eligible": True,
                        "size_bytes": int(artifact_digest["size_bytes"]),
                        "content_hash": str(artifact_digest["sha256"]),
                        "contains_secrets": False,
                    },
                )
            )
        if metadata_artifact_digest is not None and metadata_tool_result is not None:
            artifacts.append(
                ExecutionArtifact(
                    execution_attempt_id=attempt_id,
                    task_id=attempt.task_id,
                    project_id=attempt.project_id,
                    kind="runtime_metadata",
                    name="runtime_metadata.json",
                    path=str(metadata_artifact_path),
                    content_type="application/json",
                    size_bytes=int(metadata_artifact_digest["size_bytes"]),
                    sha256=str(metadata_artifact_digest["sha256"]),
                    artifact_metadata={
                        "artifact_type": "runtime_metadata",
                        "tool_name": metadata_tool_result.tool_name,
                        "retention_policy": "sandbox_workspace_cleanup",
                        "cleanup_eligible": True,
                        "size_bytes": int(metadata_artifact_digest["size_bytes"]),
                        "content_hash": str(metadata_artifact_digest["sha256"]),
                        "contains_secrets": False,
                    },
                )
            )
        if diagnostic_artifact_digest is not None and diagnostic_tool_result is not None:
            artifacts.append(
                ExecutionArtifact(
                    execution_attempt_id=attempt_id,
                    task_id=attempt.task_id,
                    project_id=attempt.project_id,
                    kind="diagnostic_report",
                    name="diagnostic_report.json",
                    path=str(diagnostic_artifact_path),
                    content_type="application/json",
                    size_bytes=int(diagnostic_artifact_digest["size_bytes"]),
                    sha256=str(diagnostic_artifact_digest["sha256"]),
                    artifact_metadata={
                        "artifact_type": "diagnostic_report",
                        "agent_id": agent_output.agent_id if agent_output is not None else None,
                        "agent_version": agent_output.agent_version if agent_output is not None else None,
                        "retention_policy": "sandbox_workspace_cleanup",
                        "cleanup_eligible": True,
                        "size_bytes": int(diagnostic_artifact_digest["size_bytes"]),
                        "content_hash": str(diagnostic_artifact_digest["sha256"]),
                        "contains_secrets": False,
                    },
                )
            )

        session.add(attempt)
        session.add(result)
        for log in logs:
            session.add(log)
        for artifact in artifacts:
            session.add(artifact)

        try:
            await session.commit()
        except Exception:
            await session.rollback()
            raise

        await session.refresh(attempt)
        await session.refresh(result)
        for log in logs:
            await session.refresh(log)
        for artifact in artifacts:
            await session.refresh(artifact)

        return ExecutionAttemptView(
            attempt=attempt,
            result=result,
            logs=logs,
            artifacts=artifacts,
            preflight=preflight,
        )

    async def get_attempt(self, session: AsyncSession, attempt_id: UUID) -> ExecutionAttemptView:
        attempt = await session.get(ExecutionAttempt, attempt_id)
        if attempt is None:
            raise NotFoundError(f"execution attempt not found: {attempt_id}")

        result = await self._get_result(session, attempt_id)
        logs = await self._list_logs(session, attempt_id)
        artifacts = await self._list_artifacts(session, attempt_id)
        return ExecutionAttemptView(
            attempt=attempt,
            result=result,
            logs=logs,
            artifacts=artifacts,
            preflight=self._preflight_from_attempt(attempt),
        )

    async def _get_result(self, session: AsyncSession, attempt_id: UUID) -> ExecutionResult | None:
        result = await session.execute(
            select(ExecutionResult).where(ExecutionResult.execution_attempt_id == attempt_id)
        )
        results = result.scalars().all()
        if len(results) > 1:
            raise ConflictError("execution attempt has multiple results.")
        return results[0] if results else None

    async def _list_logs(self, session: AsyncSession, attempt_id: UUID) -> list[ExecutionLog]:
        result = await session.execute(
            select(ExecutionLog).where(ExecutionLog.execution_attempt_id == attempt_id)
        )
        logs = result.scalars().all()
        return sorted(logs, key=lambda log: (log.sequence, log.created_at, str(log.id)))

    async def _list_artifacts(self, session: AsyncSession, attempt_id: UUID) -> list[ExecutionArtifact]:
        result = await session.execute(
            select(ExecutionArtifact).where(ExecutionArtifact.execution_attempt_id == attempt_id)
        )
        artifacts = result.scalars().all()
        return sorted(artifacts, key=lambda artifact: (artifact.created_at, str(artifact.id)))

    def _write_json_artifact(self, path: Path, payload: dict) -> dict[str, int | str]:
        encoded = json.dumps(
            payload,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ).encode("utf-8")
        path.write_bytes(encoded)
        return {
            "size_bytes": len(encoded),
            "sha256": hashlib.sha256(encoded).hexdigest(),
        }

    def _preflight_from_attempt(self, attempt: ExecutionAttempt) -> RuntimeAlphaPreflight:
        metadata = attempt.attempt_metadata or {}
        preflight_metadata = metadata.get("preflight")
        if isinstance(preflight_metadata, dict):
            return RuntimeAlphaPreflight(**preflight_metadata)

        return RuntimeAlphaPreflight(
            allowed=attempt.status == "succeeded",
            blockers=[] if attempt.status == "succeeded" else ["attempt_not_succeeded"],
            policy_version=attempt.runtime_policy_version,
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
