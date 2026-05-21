from __future__ import annotations

import difflib
import asyncio
import json
import os
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import NotFoundError, ValidationError
from app.models.default_autonomous_agent import DefaultAutonomousAgentInvocation
from app.models.project import Project
from app.models.task import Task
from app.models.task_event import TaskEvent
from app.schemas.default_autonomous_agent import (
    AutonomousAgentFileEdit,
    ProviderAgentCommandAnalysis,
    ProviderAgentEditProposal,
    ProviderAgentPlan,
    ProviderAgentRetryDecision,
    ProviderAgentReviewResult,
    RunDefaultAutonomousAgentRequest,
)
from app.services.autonomous_agent_provider_service import (
    AutonomousAgentProviderClient,
    AutonomousAgentProviderError,
    AutonomousAgentProviderSelection,
    provider_payload_size,
)
from app.services.artifact_storage_service import ArtifactStorageService
from app.services.task_context_service import TaskContextService, calculate_context_snapshot_hash


DEFAULT_AUTONOMOUS_AGENT_POLICY_VERSION = "default-autonomous-agent-runtime-v1"
ALLOWED_PROJECT_COMMANDS = {
    ("npm", "test"),
    ("npm", "run", "build"),
    ("pnpm", "test"),
    ("pnpm", "run", "build"),
    ("python", "-m", "pytest"),
    ("cargo", "test"),
    ("go", "test", "./..."),
}
SECRET_KEY_RE = re.compile(r"(token|secret|api[_-]?key|authorization|password)", re.IGNORECASE)
IGNORED_DISCOVERY_DIRS = {".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__"}
DEFAULT_DISCOVERY_EXTENSIONS = {".py", ".ts", ".tsx", ".js", ".jsx", ".md", ".json", ".toml", ".yaml", ".yml"}
MAX_DISCOVERY_FILE_BYTES = 250_000
SENSITIVE_FILE_RE = re.compile(r"(^|/)(\.env|id_rsa|id_dsa|.*\.pem|.*\.key|.*\.p12|.*\.pfx)$", re.IGNORECASE)


@dataclass(frozen=True)
class DefaultAutonomousAgentInvocationView:
    invocation: DefaultAutonomousAgentInvocation


class DefaultAutonomousAgentService:
    def __init__(
        self,
        *,
        task_context_service: TaskContextService | None = None,
        artifact_storage_service: ArtifactStorageService | None = None,
        autonomous_agent_provider_client: AutonomousAgentProviderClient | None = None,
    ) -> None:
        self.task_context_service = task_context_service or TaskContextService()
        self.artifact_storage_service = artifact_storage_service or ArtifactStorageService()
        self.autonomous_agent_provider_client = autonomous_agent_provider_client or AutonomousAgentProviderClient()

    async def run(
        self,
        session: AsyncSession,
        *,
        task_id: UUID,
        payload: RunDefaultAutonomousAgentRequest,
        settings: Settings,
    ) -> DefaultAutonomousAgentInvocationView:
        started_at = self._utcnow()
        task = await session.get(Task, task_id)
        if task is None:
            raise NotFoundError(f"task not found: {task_id}")
        project = await session.get(Project, task.project_id)
        if project is None:
            raise NotFoundError(f"project not found: {task.project_id}")

        context_snapshot = await self.task_context_service.get_task_context_snapshot(session, task_id)
        context_hash = calculate_context_snapshot_hash(context_snapshot)
        if context_hash is None:
            raise NotFoundError(f"task context snapshot not found for task: {task_id}")

        project_root = self._project_root(project)
        permissions = self._effective_permissions(payload, settings)
        provider_selection = self.autonomous_agent_provider_client.select(settings=settings, provider_mode=payload.provider_mode)
        provider_required = not payload.file_edits
        provider_driven = provider_required and provider_selection.provider is not None
        logs: list[dict[str, Any]] = []
        warnings: list[str] = []
        blockers = self._preflight_blockers(payload, settings, permissions)
        blockers.extend(self._prompt_blockers(payload, settings))
        if provider_required:
            blockers.extend(provider_selection.blockers)
        file_candidates = self._discover_file_candidates(project_root, task, payload, permissions, logs)
        plan = self._plan(task, payload, permissions, context_hash, file_candidates, provider_selection.metadata, settings)
        files_read: list[dict[str, Any]] = []
        files_changed: list[dict[str, Any]] = []
        command_runs: list[dict[str, Any]] = []
        iterations_detail: list[dict[str, Any]] = []
        retry_decisions: list[dict[str, Any]] = []
        review: dict[str, Any] = {}
        final_result: dict[str, Any] = {}
        diff_summary = ""
        iterations = 0

        if blockers:
            logs.append(self._log("warning", "Autonomous agent blocked before mutation.", {"blockers": blockers}))
            final_result = self._final_result(
                status="blocked",
                files_changed=[],
                command_runs=[],
                blockers=blockers,
                warnings=warnings,
                next_action="resolve_blockers",
            )
            review = self._review(
                files_changed=[],
                command_runs=[],
                blockers=blockers,
                warnings=warnings,
                next_action="resolve_blockers",
            )
            artifacts = self._store_artifacts(
                task_id=task.id,
                plan=plan,
                file_candidates=file_candidates,
                files_read=files_read,
                files_changed=files_changed,
                command_runs=command_runs,
                iterations_detail=iterations_detail,
                retry_decisions=retry_decisions,
                review=review,
                final_result=final_result,
                diff_summary=diff_summary,
                logs=logs,
            )
            invocation = self._invocation(
                task=task,
                provider_mode=payload.provider_mode,
                status="blocked",
                context_hash=context_hash,
                plan=plan,
                permissions=permissions,
                files_read=files_read,
                file_candidates=file_candidates,
                files_changed=files_changed,
                command_runs=command_runs,
                iterations_detail=iterations_detail,
                retry_decisions=retry_decisions,
                review=review,
                final_result=final_result,
                iterations=iterations,
                diff_summary=diff_summary,
                logs=logs,
                artifacts=artifacts,
                blockers=blockers,
                warnings=warnings,
                started_at=started_at,
            )
            session.add(invocation)
            await session.flush()
            session.add(self._event(task, invocation, "default_autonomous_agent_blocked", "Default autonomous agent blocked."))
            await session.commit()
            await session.refresh(invocation)
            return DefaultAutonomousAgentInvocationView(invocation=invocation)

        logs.append(self._log("info", "Loaded TaskContext for autonomous run.", {"context_hash": context_hash}))
        files_read = self._read_files(project_root, payload.read_paths, file_candidates, permissions, logs, settings)

        effective_command = payload.command
        provider_edit_proposal: ProviderAgentEditProposal | None = None
        if provider_driven:
            provider_plan = await self._call_provider_plan(
                provider_selection=provider_selection,
                task_context=context_snapshot,
                prompt=payload.prompt or task.original_request or task.title,
                files_read=files_read,
                file_candidates=file_candidates,
                command=payload.command,
                settings=settings,
                logs=logs,
                blockers=blockers,
            )
            if provider_plan is not None:
                plan = self._provider_plan_payload(
                    provider_plan,
                    payload,
                    permissions,
                    context_hash,
                    provider_selection.metadata,
                    settings,
                )
                file_candidates = self._merge_provider_candidates(
                    project_root,
                    file_candidates,
                    provider_plan.file_candidates,
                    permissions,
                    logs,
                    blockers,
                )
                provider_command = provider_plan.validation_command
                if provider_command:
                    if tuple(provider_command) not in ALLOWED_PROJECT_COMMANDS:
                        blockers.append("provider_command_not_allowlisted")
                    elif effective_command is None:
                        effective_command = list(provider_command)

        manual_edit_override = bool(payload.file_edits)
        pending_edits = list(payload.file_edits)
        if manual_edit_override:
            logs.append(self._log("info", "Using manual file_edits override for autonomous agent.", {"edit_count": len(pending_edits)}))
        elif not blockers:
            provider_edit_proposal = await self._call_provider_edit_proposal(
                provider_selection=provider_selection,
                plan=plan,
                files_read=files_read,
                settings=settings,
                logs=logs,
                blockers=blockers,
            )
            if provider_edit_proposal is not None:
                validated_provider_edits = self._validated_provider_edits(
                    project_root=project_root,
                    proposal=provider_edit_proposal,
                    permissions=permissions,
                    logs=logs,
                    blockers=blockers,
                    current_changed_count=len(files_changed),
                    settings=settings,
                    reason="provider_generated_initial_edits",
                )
                if payload.apply_provider_edits:
                    pending_edits = validated_provider_edits
                else:
                    pending_edits = []
                    effective_command = None
                    warnings.append("provider_edits_dry_run_not_applied")
                    logs.append(
                        self._log(
                            "info",
                            "Provider generated edits in dry-run mode; edits were not applied.",
                            {"edit_count": len(validated_provider_edits)},
                        )
                    )

        previous_failure_signature: str | None = None
        max_iterations = int(permissions["max_iterations"])
        while iterations < max_iterations:
            iterations += 1
            iteration_status = "succeeded"
            applied_edits: list[dict[str, Any]] = []
            command_result: dict[str, Any] | None = None
            provider_command_analysis: dict[str, Any] | None = None

            if pending_edits:
                if not permissions["allow_file_write"]:
                    blockers.append("file_write_not_allowed")
                    iteration_status = "blocked"
                elif len(files_changed) + len(pending_edits) > permissions["max_files_changed"]:
                    blockers.append("max_files_changed_exceeded")
                    iteration_status = "blocked"
                else:
                    iteration_changes, iteration_diff = self._apply_edits(project_root, pending_edits, logs, settings)
                    files_changed.extend(iteration_changes)
                    applied_edits = [
                        {
                            "path": change["path"],
                            "action": "write",
                            "summary": change["status"],
                            "diff": change.get("diff", ""),
                            "source": "manual_override" if manual_edit_override else "provider",
                        }
                        for change in iteration_changes
                    ]
                    diff_summary = "\n".join(part for part in (diff_summary, iteration_diff) if part)

            if blockers:
                retry_decision = self._retry_decision(
                    iteration=iterations,
                    action="block",
                    reason=";".join(sorted(set(blockers))),
                    next_action="resolve_blockers",
                )
                retry_decisions.append(retry_decision)
                iterations_detail.append(
                    self._iteration_detail(
                        iteration=iterations,
                        status="blocked",
                        applied_edits=applied_edits,
                        command_result=command_result,
                        retry_decision=retry_decision,
                        provider_edit_proposal=provider_edit_proposal,
                        provider_command_analysis=provider_command_analysis,
                        settings=settings,
                    )
                )
                break

            if effective_command:
                if not permissions["allow_project_commands"]:
                    blockers.append("project_commands_not_allowed")
                    iteration_status = "blocked"
                else:
                    command_result = self._run_project_command(project_root, effective_command, settings, permissions)
                    command_runs.append(command_result)
                    if command_result["status"] == "failed":
                        iteration_status = "failed"

            if iteration_status == "succeeded":
                retry_decision = self._retry_decision(
                    iteration=iterations,
                    action="none",
                    reason="validation_succeeded" if effective_command else "no_validation_command_configured",
                    next_action="review_autonomous_agent_output",
                )
                retry_decisions.append(retry_decision)
                iterations_detail.append(
                    self._iteration_detail(
                        iteration=iterations,
                        status="succeeded",
                        applied_edits=applied_edits,
                        command_result=command_result,
                        retry_decision=retry_decision,
                        provider_edit_proposal=provider_edit_proposal,
                        provider_command_analysis=provider_command_analysis,
                        settings=settings,
                    )
                )
                break

            if iteration_status == "blocked":
                retry_decision = self._retry_decision(
                    iteration=iterations,
                    action="block",
                    reason=";".join(sorted(set(blockers))),
                    next_action="resolve_blockers",
                )
                retry_decisions.append(retry_decision)
                iterations_detail.append(
                    self._iteration_detail(
                        iteration=iterations,
                        status="blocked",
                        applied_edits=applied_edits,
                        command_result=command_result,
                        retry_decision=retry_decision,
                        provider_edit_proposal=provider_edit_proposal,
                        provider_command_analysis=provider_command_analysis,
                        settings=settings,
                    )
                )
                break

            if command_result is not None and provider_driven:
                provider_command_analysis_model = await self._call_provider_command_analysis(
                    provider_selection=provider_selection,
                    iteration=iterations,
                    command_result=command_result,
                    settings=settings,
                    logs=logs,
                    blockers=blockers,
                )
                provider_command_analysis = (
                    self._provider_output_payload(provider_command_analysis_model, settings)
                    if provider_command_analysis_model is not None
                    else None
                )
                if blockers:
                    retry_decision = self._retry_decision(
                        iteration=iterations,
                        action="block",
                        reason=";".join(sorted(set(blockers))),
                        next_action="resolve_blockers",
                    )
                    retry_decisions.append(retry_decision)
                    iterations_detail.append(
                        self._iteration_detail(
                            iteration=iterations,
                            status="blocked",
                            applied_edits=applied_edits,
                            command_result=command_result,
                            retry_decision=retry_decision,
                            provider_edit_proposal=provider_edit_proposal,
                            provider_command_analysis=provider_command_analysis,
                            settings=settings,
                        )
                    )
                    break

            failure_signature = self._failure_signature(command_result)
            has_repeated_failure = previous_failure_signature is not None and previous_failure_signature == failure_signature
            previous_failure_signature = failure_signature
            has_retry_capacity = iterations < max_iterations
            if has_repeated_failure:
                retry_decision = self._retry_decision(
                    iteration=iterations,
                    action="needs_human",
                    reason="repeated_command_failure",
                    next_action="review_repeated_failure",
                )
                retry_decisions.append(retry_decision)
                iterations_detail.append(
                    self._iteration_detail(
                        iteration=iterations,
                        status="needs_human",
                        applied_edits=applied_edits,
                        command_result=command_result,
                        retry_decision=retry_decision,
                        provider_edit_proposal=provider_edit_proposal,
                        provider_command_analysis=provider_command_analysis,
                        settings=settings,
                    )
                )
                break

            if payload.fallback_file_edits and has_retry_capacity:
                retry_decision = self._retry_decision(
                    iteration=iterations,
                    action="retry_modified",
                    reason="command_failed_and_fallback_edits_available",
                    next_action="apply_fallback_edits_and_rerun_validation",
                )
                retry_decision["source"] = "manual_fallback"
                retry_decisions.append(retry_decision)
                iterations_detail.append(
                    self._iteration_detail(
                        iteration=iterations,
                        status="failed_retryable",
                        applied_edits=applied_edits,
                        command_result=command_result,
                        retry_decision=retry_decision,
                        provider_edit_proposal=provider_edit_proposal,
                        provider_command_analysis=provider_command_analysis,
                        settings=settings,
                    )
                )
                logs.append(self._log("warning", "Command failed; retry advisor selected fallback edits.", {"iteration": iterations}))
                pending_edits = list(payload.fallback_file_edits)
                manual_edit_override = True
                provider_edit_proposal = None
                continue

            if provider_driven and has_retry_capacity:
                provider_retry_decision = await self._call_provider_retry_decision(
                    provider_selection=provider_selection,
                    error_context={
                        "iteration": iterations,
                        "command_result": command_result,
                        "analysis": provider_command_analysis,
                        "failure_signature": failure_signature,
                    },
                    files_read=files_read,
                    settings=settings,
                    logs=logs,
                    blockers=blockers,
                )
                if provider_retry_decision is not None:
                    if provider_retry_decision.action == "retry_modified" and not provider_retry_decision.edits:
                        blockers.append("provider_retry_edits_missing")
                        provider_retry_decision = ProviderAgentRetryDecision(
                            provider=provider_retry_decision.provider,
                            model=provider_retry_decision.model,
                            is_fake=provider_retry_decision.is_fake,
                            iteration=provider_retry_decision.iteration,
                            action="block",
                            reason="provider_retry_edits_missing",
                            next_action="resolve_blockers",
                            edits=[],
                            warnings=provider_retry_decision.warnings,
                        )
                    retry_decision = self._provider_retry_decision_payload(provider_retry_decision, settings)
                    retry_decisions.append(retry_decision)
                    iterations_detail.append(
                        self._iteration_detail(
                            iteration=iterations,
                            status="failed_retryable" if provider_retry_decision.action == "retry_modified" else provider_retry_decision.action,
                            applied_edits=applied_edits,
                            command_result=command_result,
                            retry_decision=retry_decision,
                            provider_edit_proposal=provider_edit_proposal,
                            provider_command_analysis=provider_command_analysis,
                            settings=settings,
                        )
                    )
                    if provider_retry_decision.action == "retry_modified":
                        provider_edit_proposal = ProviderAgentEditProposal(
                            provider=provider_retry_decision.provider,
                            model=provider_retry_decision.model,
                            is_fake=provider_retry_decision.is_fake,
                            summary=provider_retry_decision.reason,
                            edits=provider_retry_decision.edits,
                            warnings=provider_retry_decision.warnings,
                        )
                        pending_edits = self._validated_provider_edits(
                            project_root=project_root,
                            proposal=provider_edit_proposal,
                            permissions=permissions,
                            logs=logs,
                            blockers=blockers,
                            current_changed_count=len(files_changed),
                            settings=settings,
                            reason="provider_generated_retry_edits",
                        )
                        if blockers:
                            break
                        manual_edit_override = False
                        continue
                    if provider_retry_decision.action == "block":
                        blockers.append(provider_retry_decision.reason)
                    break

            retry_decision = self._retry_decision(
                iteration=iterations,
                action="needs_human" if has_retry_capacity else "none",
                reason="command_failed_without_safe_retry" if has_retry_capacity else "max_iterations_reached",
                next_action="review_autonomous_agent_failure",
            )
            retry_decisions.append(retry_decision)
            iterations_detail.append(
                self._iteration_detail(
                    iteration=iterations,
                    status="failed",
                    applied_edits=applied_edits,
                    command_result=command_result,
                    retry_decision=retry_decision,
                    provider_edit_proposal=provider_edit_proposal,
                    provider_command_analysis=provider_command_analysis,
                    settings=settings,
                )
            )
            break

        if not iterations_detail and not blockers:
            iterations = 1
            retry_decision = self._retry_decision(
                iteration=iterations,
                action="none",
                reason="no_edits_or_commands_requested",
                next_action="review_autonomous_agent_output",
            )
            retry_decisions.append(retry_decision)
            iterations_detail.append(
                self._iteration_detail(
                    iteration=iterations,
                    status="succeeded",
                    applied_edits=[],
                    command_result=None,
                    retry_decision=retry_decision,
                    provider_edit_proposal=provider_edit_proposal,
                    provider_command_analysis=None,
                    settings=settings,
                )
            )

        status = self._status_from_loop(blockers, command_runs, iterations_detail)
        if status == "needs_human":
            blockers.append("autonomous_agent_needs_human_review")
        provider_review_result = None
        if provider_driven:
            provider_review_result = await self._call_provider_review_result(
                provider_selection=provider_selection,
                invocation_context={
                    "status": status,
                    "files_changed": files_changed,
                    "command_runs": command_runs,
                    "blockers": sorted(set(blockers)),
                    "warnings": warnings,
                    "iterations_detail": iterations_detail,
                    "retry_decisions": retry_decisions,
                },
                settings=settings,
                logs=logs,
                blockers=blockers,
            )
        if blockers and status != "needs_human":
            status = self._status_from_loop(blockers, command_runs, iterations_detail)
        if provider_review_result is not None:
            review = self._provider_review_payload(provider_review_result, settings)
            final_result = self._provider_final_result_payload(provider_review_result, settings)
        else:
            review = self._review(
                files_changed=files_changed,
                command_runs=command_runs,
                blockers=sorted(set(blockers)),
                warnings=warnings,
                next_action="review_autonomous_agent_output" if status == "succeeded" else "review_autonomous_agent_failure",
            )
            final_result = self._final_result(
                status="success" if status == "succeeded" else status,
                files_changed=files_changed,
                command_runs=command_runs,
                blockers=sorted(set(blockers)),
                warnings=warnings,
                next_action=review["next_action"],
            )

        artifacts = self._store_artifacts(
            task_id=task.id,
            plan=plan,
            file_candidates=file_candidates,
            files_read=files_read,
            files_changed=files_changed,
            command_runs=command_runs,
            iterations_detail=iterations_detail,
            retry_decisions=retry_decisions,
            review=review,
            final_result=final_result,
            diff_summary=diff_summary,
            logs=logs,
        )
        invocation = self._invocation(
            task=task,
            provider_mode=payload.provider_mode,
            status=status,
            context_hash=context_hash,
            plan=plan,
            permissions=permissions,
            files_read=files_read,
            file_candidates=file_candidates,
            files_changed=files_changed,
            command_runs=command_runs,
            iterations_detail=iterations_detail,
            retry_decisions=retry_decisions,
            review=review,
            final_result=final_result,
            iterations=iterations,
            diff_summary=diff_summary,
            logs=logs,
            artifacts=artifacts,
            blockers=sorted(set(blockers)),
            warnings=warnings,
            started_at=started_at,
        )
        session.add(invocation)
        await session.flush()
        session.add(self._event(task, invocation, "default_autonomous_agent_invoked", "Default autonomous agent invocation recorded."))
        await session.commit()
        await session.refresh(invocation)
        return DefaultAutonomousAgentInvocationView(invocation=invocation)

    async def latest_for_task(self, session: AsyncSession, task_id: UUID) -> DefaultAutonomousAgentInvocation | None:
        result = await session.execute(
            select(DefaultAutonomousAgentInvocation).where(DefaultAutonomousAgentInvocation.task_id == task_id)
        )
        invocations = list(result.scalars().all())
        if not invocations:
            return None
        return sorted(invocations, key=lambda item: (item.created_at, str(item.id)))[-1]

    def _effective_permissions(self, payload: RunDefaultAutonomousAgentRequest, settings: Settings) -> dict[str, Any]:
        requested = payload.permissions
        return {
            "autonomous_agent_enabled": self._coalesce(requested.autonomous_agent_enabled, settings.autonomous_agent_enabled),
            "allow_file_write": self._coalesce(requested.allow_file_write, settings.autonomous_agent_allow_file_write),
            "allow_project_commands": self._coalesce(
                requested.allow_project_commands,
                settings.autonomous_agent_allow_project_commands,
            ),
            "allow_git_commit": self._coalesce(requested.allow_git_commit, settings.autonomous_agent_allow_git_commit),
            "allow_remote_pr": self._coalesce(requested.allow_remote_pr, settings.autonomous_agent_allow_remote_pr),
            "allow_merge": self._coalesce(requested.allow_merge, settings.autonomous_agent_allow_merge),
            "allow_deploy": self._coalesce(requested.allow_deploy, settings.autonomous_agent_allow_deploy),
            "max_iterations": payload.max_iterations or requested.max_iterations or settings.autonomous_agent_max_iterations,
            "command_timeout_seconds": requested.command_timeout_seconds
            or settings.autonomous_agent_command_timeout_seconds,
            "max_files_read": requested.max_files_read or settings.autonomous_agent_max_files_read,
            "max_files_changed": requested.max_files_changed or settings.autonomous_agent_max_files_changed,
            "max_output_bytes": requested.max_output_bytes or settings.autonomous_agent_output_limit_bytes,
            "apply_provider_edits": payload.apply_provider_edits,
        }

    def _preflight_blockers(
        self,
        payload: RunDefaultAutonomousAgentRequest,
        settings: Settings,
        permissions: dict[str, Any],
    ) -> list[str]:
        blockers: list[str] = []
        if not permissions["autonomous_agent_enabled"]:
            blockers.append("autonomous_agent_disabled")
        if permissions["allow_deploy"]:
            blockers.append("deploy_not_supported_by_default_autonomous_agent")
        if payload.command and tuple(payload.command) not in ALLOWED_PROJECT_COMMANDS:
            blockers.append("project_command_not_allowlisted")
        return sorted(set(blockers))

    def _prompt_blockers(self, payload: RunDefaultAutonomousAgentRequest, settings: Settings) -> list[str]:
        if payload.prompt is None:
            return []
        if len(payload.prompt.encode("utf-8")) > settings.autonomous_agent_max_prompt_bytes:
            return ["autonomous_agent_prompt_too_large"]
        return []

    async def _call_provider_plan(
        self,
        *,
        provider_selection: AutonomousAgentProviderSelection,
        task_context: dict[str, Any],
        prompt: str,
        files_read: list[dict[str, Any]],
        file_candidates: list[dict[str, Any]],
        command: list[str] | None,
        settings: Settings,
        logs: list[dict[str, Any]],
        blockers: list[str],
    ) -> ProviderAgentPlan | None:
        provider = provider_selection.provider
        if provider is None:
            return None
        try:
            raw = await asyncio.wait_for(
                provider.plan(
                    task_context=self._sanitize_value(task_context, settings),
                    prompt=self._limit_text(self._sanitize_text(prompt, settings), settings.autonomous_agent_max_prompt_bytes),
                    file_summaries=files_read,
                    file_candidates=file_candidates,
                    command=command,
                ),
                timeout=settings.autonomous_agent_provider_timeout_seconds,
            )
        except TimeoutError:
            blockers.append("provider_plan_timeout")
            logs.append(self._log("warning", "Provider plan timed out.", {"provider": provider_selection.metadata}))
            return None
        except AutonomousAgentProviderError as exc:
            blockers.append(exc.blocker)
            logs.append(self._log("warning", "Provider plan failed.", {"blocker": exc.blocker}))
            return None
        except Exception as exc:
            blockers.append("provider_plan_failed")
            logs.append(self._log("warning", "Provider plan failed.", {"error_type": type(exc).__name__}))
            return None
        output = self._validate_provider_model(raw, ProviderAgentPlan, "provider_plan", settings, logs, blockers)
        if output is not None:
            logs.append(self._log("info", "Provider generated autonomous agent plan.", {"provider": provider_selection.metadata}))
        return output

    async def _call_provider_edit_proposal(
        self,
        *,
        provider_selection: AutonomousAgentProviderSelection,
        plan: dict[str, Any],
        files_read: list[dict[str, Any]],
        settings: Settings,
        logs: list[dict[str, Any]],
        blockers: list[str],
    ) -> ProviderAgentEditProposal | None:
        provider = provider_selection.provider
        if provider is None:
            blockers.append("autonomous_agent_provider_unavailable")
            return None
        try:
            raw = await asyncio.wait_for(
                provider.propose_edits(
                    plan=ProviderAgentPlan.model_validate(self._provider_plan_for_model(plan, provider_selection)),
                    files=files_read,
                ),
                timeout=settings.autonomous_agent_provider_timeout_seconds,
            )
        except TimeoutError:
            blockers.append("provider_edit_proposal_timeout")
            logs.append(self._log("warning", "Provider edit proposal timed out.", {"provider": provider_selection.metadata}))
            return None
        except AutonomousAgentProviderError as exc:
            blockers.append(exc.blocker)
            logs.append(self._log("warning", "Provider edit proposal failed.", {"blocker": exc.blocker}))
            return None
        except (Exception, PydanticValidationError) as exc:
            blockers.append("provider_edit_proposal_failed")
            logs.append(self._log("warning", "Provider edit proposal failed.", {"error_type": type(exc).__name__}))
            return None
        output = self._validate_provider_model(
            raw,
            ProviderAgentEditProposal,
            "provider_edit_proposal",
            settings,
            logs,
            blockers,
        )
        if output is not None:
            logs.append(
                self._log(
                    "info",
                    "Provider generated autonomous agent edits.",
                    {"provider": provider_selection.metadata, "edit_count": len(output.edits)},
                )
            )
        return output

    async def _call_provider_command_analysis(
        self,
        *,
        provider_selection: AutonomousAgentProviderSelection,
        iteration: int,
        command_result: dict[str, Any],
        settings: Settings,
        logs: list[dict[str, Any]],
        blockers: list[str],
    ) -> ProviderAgentCommandAnalysis | None:
        provider = provider_selection.provider
        if provider is None:
            return None
        try:
            raw = await asyncio.wait_for(
                provider.analyze_command_result(iteration=iteration, command_result=command_result),
                timeout=settings.autonomous_agent_provider_timeout_seconds,
            )
        except TimeoutError:
            blockers.append("provider_command_analysis_timeout")
            logs.append(self._log("warning", "Provider command analysis timed out.", {"provider": provider_selection.metadata}))
            return None
        except AutonomousAgentProviderError as exc:
            blockers.append(exc.blocker)
            logs.append(self._log("warning", "Provider command analysis failed.", {"blocker": exc.blocker}))
            return None
        except Exception as exc:
            blockers.append("provider_command_analysis_failed")
            logs.append(self._log("warning", "Provider command analysis failed.", {"error_type": type(exc).__name__}))
            return None
        return self._validate_provider_model(raw, ProviderAgentCommandAnalysis, "provider_command_analysis", settings, logs, blockers)

    async def _call_provider_retry_decision(
        self,
        *,
        provider_selection: AutonomousAgentProviderSelection,
        error_context: dict[str, Any],
        files_read: list[dict[str, Any]],
        settings: Settings,
        logs: list[dict[str, Any]],
        blockers: list[str],
    ) -> ProviderAgentRetryDecision | None:
        provider = provider_selection.provider
        if provider is None:
            return None
        try:
            raw = await asyncio.wait_for(
                provider.propose_retry_edits(
                    error_context=self._sanitize_value(error_context, settings),
                    files=files_read,
                ),
                timeout=settings.autonomous_agent_provider_timeout_seconds,
            )
        except TimeoutError:
            blockers.append("provider_retry_decision_timeout")
            logs.append(self._log("warning", "Provider retry decision timed out.", {"provider": provider_selection.metadata}))
            return None
        except AutonomousAgentProviderError as exc:
            blockers.append(exc.blocker)
            logs.append(self._log("warning", "Provider retry decision failed.", {"blocker": exc.blocker}))
            return None
        except Exception as exc:
            blockers.append("provider_retry_decision_failed")
            logs.append(self._log("warning", "Provider retry decision failed.", {"error_type": type(exc).__name__}))
            return None
        return self._validate_provider_model(raw, ProviderAgentRetryDecision, "provider_retry_decision", settings, logs, blockers)

    async def _call_provider_review_result(
        self,
        *,
        provider_selection: AutonomousAgentProviderSelection,
        invocation_context: dict[str, Any],
        settings: Settings,
        logs: list[dict[str, Any]],
        blockers: list[str],
    ) -> ProviderAgentReviewResult | None:
        provider = provider_selection.provider
        if provider is None:
            return None
        try:
            raw = await asyncio.wait_for(
                provider.review_final_result(invocation_context=self._sanitize_value(invocation_context, settings)),
                timeout=settings.autonomous_agent_provider_timeout_seconds,
            )
        except TimeoutError:
            logs.append(self._log("warning", "Provider final review timed out.", {"provider": provider_selection.metadata}))
            return None
        except AutonomousAgentProviderError as exc:
            blockers.append(exc.blocker)
            logs.append(self._log("warning", "Provider final review failed.", {"blocker": exc.blocker}))
            return None
        except Exception as exc:
            logs.append(self._log("warning", "Provider final review failed.", {"error_type": type(exc).__name__}))
            return None
        return self._validate_provider_model(raw, ProviderAgentReviewResult, "provider_review_result", settings, logs, blockers)

    def _validate_provider_model(
        self,
        raw: Any,
        model_class,
        stage: str,
        settings: Settings,
        logs: list[dict[str, Any]],
        blockers: list[str],
    ):
        try:
            output = model_class.model_validate(raw)
        except PydanticValidationError:
            blockers.append(f"{stage}_invalid_output")
            logs.append(self._log("warning", "Provider returned invalid structured output.", {"stage": stage}))
            return None
        payload = output.model_dump()
        if provider_payload_size(payload) > settings.autonomous_agent_max_provider_output_bytes:
            blockers.append(f"{stage}_output_too_large")
            logs.append(self._log("warning", "Provider output exceeded size limit.", {"stage": stage}))
            return None
        return output

    def _provider_plan_payload(
        self,
        provider_plan: ProviderAgentPlan,
        payload: RunDefaultAutonomousAgentRequest,
        permissions: dict[str, Any],
        context_hash: str,
        provider_metadata: dict[str, Any],
        settings: Settings,
    ) -> dict[str, Any]:
        return {
            "provider": {
                **provider_metadata,
                "provider": provider_plan.provider,
                "model": provider_plan.model,
                "is_fake": provider_plan.is_fake,
            },
            "objective": self._sanitize_text(provider_plan.objective, settings),
            "summary": self._sanitize_text(provider_plan.summary, settings),
            "prompt_present": payload.prompt is not None,
            "steps": self._sanitize_value([step.model_dump() for step in provider_plan.steps], settings),
            "file_candidates": [candidate.model_dump() for candidate in provider_plan.file_candidates],
            "read_paths": payload.read_paths,
            "edit_paths": [edit.path for edit in payload.file_edits],
            "validation_command": provider_plan.validation_command,
            "risks": [self._sanitize_text(risk, settings) for risk in provider_plan.risks],
            "success_criteria": [self._sanitize_text(item, settings) for item in provider_plan.success_criteria],
            "permissions": permissions,
            "context_hash": context_hash,
        }

    def _provider_plan_for_model(
        self,
        plan: dict[str, Any],
        provider_selection: AutonomousAgentProviderSelection,
    ) -> dict[str, Any]:
        provider = plan.get("provider") if isinstance(plan.get("provider"), dict) else provider_selection.metadata
        return {
            "provider": str(provider.get("provider") or provider_selection.metadata.get("provider") or "unknown"),
            "model": str(provider.get("model") or provider_selection.metadata.get("model") or "unknown"),
            "is_fake": bool(provider.get("is_fake")),
            "objective": str(plan.get("objective") or "Run autonomous task"),
            "summary": str(plan.get("summary") or ""),
            "steps": plan.get("steps") if isinstance(plan.get("steps"), list) else [],
            "file_candidates": plan.get("file_candidates") if isinstance(plan.get("file_candidates"), list) else [],
            "validation_command": plan.get("validation_command"),
            "risks": plan.get("risks") if isinstance(plan.get("risks"), list) else [],
            "success_criteria": plan.get("success_criteria") if isinstance(plan.get("success_criteria"), list) else [],
        }

    def _merge_provider_candidates(
        self,
        project_root: Path,
        existing: list[dict[str, Any]],
        provider_candidates: list[Any],
        permissions: dict[str, Any],
        logs: list[dict[str, Any]],
        blockers: list[str],
    ) -> list[dict[str, Any]]:
        merged: list[dict[str, Any]] = []
        seen: set[str] = set()
        for candidate in [*existing, *[item.model_dump() for item in provider_candidates]]:
            path = str(candidate.get("path") or "")
            if not path or path in seen:
                continue
            try:
                resolved = self._resolve_project_path(project_root, path)
                relative = self._relative_path(project_root, resolved)
            except ValidationError:
                blockers.append("provider_file_candidate_path_invalid")
                logs.append(self._log("warning", "Provider file candidate failed path guard.", {"path": path}))
                continue
            if self._is_sensitive_path(relative):
                blockers.append("provider_file_candidate_path_sensitive")
                logs.append(self._log("warning", "Provider file candidate is sensitive by policy.", {"path": path}))
                continue
            seen.add(relative)
            merged.append(
                {
                    "path": relative,
                    "reason": str(candidate.get("reason") or "provider_candidate"),
                    "score": int(candidate.get("score") or 0),
                    "size_bytes": candidate.get("size_bytes"),
                }
            )
            if len(merged) >= permissions["max_files_read"]:
                break
        return merged

    def _validated_provider_edits(
        self,
        *,
        project_root: Path,
        proposal: ProviderAgentEditProposal,
        permissions: dict[str, Any],
        logs: list[dict[str, Any]],
        blockers: list[str],
        current_changed_count: int,
        settings: Settings,
        reason: str,
    ) -> list[AutonomousAgentFileEdit]:
        if current_changed_count + len(proposal.edits) > permissions["max_files_changed"]:
            blockers.append("max_files_changed_exceeded")
            return []
        validated: list[AutonomousAgentFileEdit] = []
        for edit in proposal.edits:
            try:
                resolved = self._resolve_project_path(project_root, edit.path)
                relative = self._relative_path(project_root, resolved)
            except ValidationError:
                blockers.append("provider_edit_path_invalid")
                logs.append(self._log("warning", "Provider edit failed path guard.", {"path": edit.path, "reason": reason}))
                continue
            if self._is_sensitive_path(relative):
                blockers.append("provider_edit_path_sensitive")
                logs.append(self._log("warning", "Provider edit targets sensitive path.", {"path": edit.path, "reason": reason}))
                continue
            if provider_payload_size({"path": relative, "content": edit.content}) > settings.autonomous_agent_max_provider_output_bytes:
                blockers.append("provider_edit_output_too_large")
                continue
            validated.append(AutonomousAgentFileEdit(path=relative, content=edit.content))
        return validated

    def _provider_edit_proposal_payload(self, proposal: ProviderAgentEditProposal, settings: Settings) -> dict[str, Any]:
        return {
            "provider": proposal.provider,
            "model": proposal.model,
            "is_fake": proposal.is_fake,
            "summary": self._limit_text(self._sanitize_text(proposal.summary, settings), 4000),
            "edits": [
                {
                    "path": edit.path,
                    "content_size_bytes": len(edit.content.encode("utf-8")),
                }
                for edit in proposal.edits
            ],
            "warnings": [self._sanitize_text(warning, settings) for warning in proposal.warnings],
        }

    def _provider_retry_decision_payload(self, decision: ProviderAgentRetryDecision, settings: Settings) -> dict[str, Any]:
        return {
            "iteration": decision.iteration,
            "action": decision.action,
            "reason": self._sanitize_text(decision.reason, settings),
            "next_action": decision.next_action,
            "source": "provider",
            "provider": {
                "provider": decision.provider,
                "model": decision.model,
                "is_fake": decision.is_fake,
            },
            "edit_paths": [edit.path for edit in decision.edits],
            "edit_count": len(decision.edits),
            "warnings": [self._sanitize_text(warning, settings) for warning in decision.warnings],
        }

    def _provider_review_payload(self, result: ProviderAgentReviewResult, settings: Settings) -> dict[str, Any]:
        payload = self._sanitize_value(result.review.model_dump(), settings)
        payload["source"] = "provider"
        payload["provider"] = {"provider": result.provider, "model": result.model, "is_fake": result.is_fake}
        return payload

    def _provider_final_result_payload(self, result: ProviderAgentReviewResult, settings: Settings) -> dict[str, Any]:
        payload = self._sanitize_value(result.final_result.model_dump(), settings)
        payload["source"] = "provider"
        payload["provider"] = {"provider": result.provider, "model": result.model, "is_fake": result.is_fake}
        return payload

    def _provider_output_payload(self, output: Any, settings: Settings) -> dict[str, Any]:
        if hasattr(output, "model_dump"):
            return self._sanitize_value(output.model_dump(), settings)
        if isinstance(output, dict):
            return self._sanitize_value(output, settings)
        return {"value": self._sanitize_text(str(output), settings)}

    def _project_root(self, project: Project) -> Path:
        root = Path(project.host_path).expanduser().resolve()
        if not root.exists():
            raise ValidationError(f"project host_path does not exist: {project.host_path}")
        if not root.is_dir():
            raise ValidationError(f"project host_path is not a directory: {project.host_path}")
        return root

    def _resolve_project_path(self, project_root: Path, relative_path: str) -> Path:
        candidate = Path(relative_path)
        if candidate.is_absolute():
            raise ValidationError("agent file path must be relative to the project.")
        resolved = (project_root / candidate).resolve()
        try:
            resolved.relative_to(project_root)
        except ValueError as exc:
            raise ValidationError(f"agent file path escapes project: {relative_path}") from exc
        return resolved

    def _discover_file_candidates(
        self,
        project_root: Path,
        task: Task,
        payload: RunDefaultAutonomousAgentRequest,
        permissions: dict[str, Any],
        logs: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        explicit: list[dict[str, Any]] = []
        for path in payload.read_paths:
            resolved = self._resolve_project_path(project_root, path)
            explicit.append(
                {
                    "path": self._relative_path(project_root, resolved),
                    "reason": "explicit_read_path",
                    "score": 100,
                    "size_bytes": resolved.stat().st_size if resolved.exists() and resolved.is_file() else None,
                }
            )

        terms = self._discovery_terms(task, payload)
        extensions = self._discovery_extensions(payload)
        candidates: list[dict[str, Any]] = []
        for path in project_root.rglob("*"):
            if len(explicit) + len(candidates) >= permissions["max_files_read"] * 3:
                break
            if not path.is_file():
                continue
            relative = self._relative_path(project_root, path)
            if self._is_ignored_path(relative):
                continue
            if self._is_sensitive_path(relative):
                continue
            if path.suffix.lower() not in extensions:
                continue
            try:
                size_bytes = path.stat().st_size
            except OSError:
                continue
            if size_bytes > MAX_DISCOVERY_FILE_BYTES:
                continue
            score = self._candidate_score(relative, terms)
            if score <= 0:
                continue
            candidates.append(
                {
                    "path": relative,
                    "reason": "term_or_extension_match",
                    "score": score,
                    "size_bytes": size_bytes,
                }
            )

        seen: set[str] = set()
        merged: list[dict[str, Any]] = []
        for candidate in [*explicit, *sorted(candidates, key=lambda item: (-item["score"], item["path"]))]:
            if candidate["path"] in seen:
                continue
            seen.add(candidate["path"])
            merged.append(candidate)
        logs.append(self._log("info", "Discovered project file candidates.", {"count": len(merged)}))
        return merged[: permissions["max_files_read"]]

    def _read_files(
        self,
        project_root: Path,
        explicit_paths: list[str],
        file_candidates: list[dict[str, Any]],
        permissions: dict[str, Any],
        logs: list[dict[str, Any]],
        settings: Settings,
    ) -> list[dict[str, Any]]:
        files: list[dict[str, Any]] = []
        paths = explicit_paths or [candidate["path"] for candidate in file_candidates]
        for path in paths[: permissions["max_files_read"]]:
            resolved = self._resolve_project_path(project_root, path)
            relative = self._relative_path(project_root, resolved)
            if self._is_sensitive_path(relative):
                raise ValidationError(f"agent file path is sensitive by policy: {path}")
            if not resolved.exists() or not resolved.is_file():
                files.append({"path": path, "status": "missing"})
                logs.append(self._log("warning", "Requested file is missing.", {"path": path}))
                continue
            size_bytes = resolved.stat().st_size
            if size_bytes > MAX_DISCOVERY_FILE_BYTES:
                files.append({"path": path, "status": "skipped_large_file", "size_bytes": size_bytes})
                logs.append(self._log("warning", "Requested file is too large to read.", {"path": path}))
                continue
            content = resolved.read_text(encoding="utf-8", errors="replace")
            files.append(
                {
                    "path": path,
                    "status": "read",
                    "size_bytes": len(content.encode("utf-8")),
                    "content_preview": self._limit_text(self._sanitize_text(content, settings), 2000),
                }
            )
        return files

    def _apply_edits(
        self,
        project_root: Path,
        edits: list[AutonomousAgentFileEdit],
        logs: list[dict[str, Any]],
        settings: Settings,
    ) -> tuple[list[dict[str, Any]], str]:
        changes: list[dict[str, Any]] = []
        diffs: list[str] = []
        for edit in edits:
            resolved = self._resolve_project_path(project_root, edit.path)
            relative = self._relative_path(project_root, resolved)
            if self._is_sensitive_path(relative):
                raise ValidationError(f"agent file path is sensitive by policy: {edit.path}")
            old_content = resolved.read_text(encoding="utf-8", errors="replace") if resolved.exists() else ""
            resolved.parent.mkdir(parents=True, exist_ok=True)
            resolved.write_text(edit.content, encoding="utf-8")
            raw_diff = "".join(
                difflib.unified_diff(
                    old_content.splitlines(keepends=True),
                    edit.content.splitlines(keepends=True),
                    fromfile=f"a/{edit.path}",
                    tofile=f"b/{edit.path}",
                )
            )
            diff = self._sanitize_text(raw_diff, settings)
            diffs.append(diff)
            changes.append(
                {
                    "path": edit.path,
                    "status": "written",
                    "old_size_bytes": len(old_content.encode("utf-8")),
                    "new_size_bytes": len(edit.content.encode("utf-8")),
                    "rollback_available": True,
                    "old_content_preview": self._limit_text(self._sanitize_text(old_content, settings), 2000),
                    "diff": self._limit_text(diff, 8000),
                }
            )
            logs.append(self._log("info", "Autonomous agent wrote project file.", {"path": edit.path}))
        return changes, "\n".join(diffs)

    def _run_project_command(
        self,
        project_root: Path,
        command: list[str],
        settings: Settings,
        permissions: dict[str, Any],
    ) -> dict[str, Any]:
        started_at = self._utcnow()
        try:
            result = subprocess.run(
                command,
                cwd=project_root,
                capture_output=True,
                text=True,
                timeout=permissions["command_timeout_seconds"],
                shell=False,
                env=self._command_env(),
            )
            stdout = self._sanitize_text(result.stdout, settings)
            stderr = self._sanitize_text(result.stderr, settings)
            stdout_limited = self._limit_text(stdout, permissions["max_output_bytes"])
            stderr_limited = self._limit_text(stderr, permissions["max_output_bytes"])
            return {
                "command": command,
                "cwd": str(project_root),
                "status": "succeeded" if result.returncode == 0 else "failed",
                "returncode": result.returncode,
                "stdout": stdout_limited,
                "stderr": stderr_limited,
                "truncated": stdout_limited != stdout or stderr_limited != stderr,
                "started_at": started_at.isoformat(),
                "finished_at": self._utcnow().isoformat(),
                "timeout_seconds": permissions["command_timeout_seconds"],
                "uses_shell": False,
            }
        except subprocess.TimeoutExpired as exc:
            stdout = self._sanitize_text(str(exc.stdout or ""), settings)
            stdout_limited = self._limit_text(stdout, permissions["max_output_bytes"])
            return {
                "command": command,
                "cwd": str(project_root),
                "status": "failed",
                "returncode": None,
                "stdout": stdout_limited,
                "stderr": "command_timeout",
                "truncated": stdout_limited != stdout,
                "started_at": started_at.isoformat(),
                "finished_at": self._utcnow().isoformat(),
                "timeout_seconds": permissions["command_timeout_seconds"],
                "uses_shell": False,
            }

    def _store_artifacts(
        self,
        *,
        task_id: UUID,
        plan: dict[str, Any],
        file_candidates: list[dict[str, Any]],
        files_read: list[dict[str, Any]],
        files_changed: list[dict[str, Any]],
        command_runs: list[dict[str, Any]],
        iterations_detail: list[dict[str, Any]],
        retry_decisions: list[dict[str, Any]],
        review: dict[str, Any],
        final_result: dict[str, Any],
        diff_summary: str,
        logs: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        payload = {
            "plan": plan,
            "file_candidates": file_candidates,
            "files_read": files_read,
            "files_changed": files_changed,
            "command_runs": command_runs,
            "iterations_detail": iterations_detail,
            "retry_decisions": retry_decisions,
            "review": review,
            "final_result": final_result,
            "diff_summary": diff_summary,
            "logs": logs,
        }
        stored = self.artifact_storage_service.store_text(
            namespace="default_autonomous_agent",
            owner_id=task_id,
            filename="invocation_report.json",
            content=json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True, default=str),
        )
        return [
            {
                "kind": "default_autonomous_agent_report",
                "path": str(stored.path),
                **self.artifact_storage_service.lifecycle_metadata(
                    stored,
                    artifact_type="default_autonomous_agent_report",
                    cleanup_eligible=False,
                ),
            }
        ]

    def _plan(
        self,
        task: Task,
        payload: RunDefaultAutonomousAgentRequest,
        permissions: dict[str, Any],
        context_hash: str,
        file_candidates: list[dict[str, Any]],
        provider_metadata: dict[str, Any],
        settings: Settings,
    ) -> dict[str, Any]:
        objective = self._limit_text(
            self._sanitize_text(payload.prompt or task.original_request or task.title, settings),
            settings.autonomous_agent_max_prompt_bytes,
        )
        validation_command = payload.command
        return {
            "provider": provider_metadata,
            "objective": objective,
            "summary": "Plan, edit, validate, retry, and review within the selected project.",
            "task_title": task.title,
            "prompt_present": payload.prompt is not None,
            "steps": [
                {"id": "plan", "title": "Understand task and choose files", "kind": "planning", "status": "planned"},
                {"id": "read", "title": "Read relevant project files", "kind": "file_discovery", "status": "planned"},
                {"id": "code", "title": "Apply controlled file edits", "kind": "coding", "status": "planned"},
                {"id": "validate", "title": "Run allowlisted validation command", "kind": "validation", "status": "planned"},
                {"id": "review", "title": "Review final result", "kind": "review", "status": "planned"},
            ],
            "file_candidates": file_candidates,
            "read_paths": payload.read_paths,
            "edit_paths": [edit.path for edit in payload.file_edits],
            "validation_command": validation_command,
            "risks": self._plan_risks(payload, permissions),
            "success_criteria": [
                "changes stay inside the selected project",
                "configured validation command succeeds when provided",
                "diff and artifacts are recorded",
            ],
            "permissions": permissions,
            "context_hash": context_hash,
        }

    def _invocation(
        self,
        *,
        task: Task,
        provider_mode: str,
        status: str,
        context_hash: str,
        plan: dict[str, Any],
        permissions: dict[str, Any],
        files_read: list[dict[str, Any]],
        file_candidates: list[dict[str, Any]],
        files_changed: list[dict[str, Any]],
        command_runs: list[dict[str, Any]],
        iterations_detail: list[dict[str, Any]],
        retry_decisions: list[dict[str, Any]],
        review: dict[str, Any],
        final_result: dict[str, Any],
        iterations: int,
        diff_summary: str,
        logs: list[dict[str, Any]],
        artifacts: list[dict[str, Any]],
        blockers: list[str],
        warnings: list[str],
        started_at: datetime,
    ) -> DefaultAutonomousAgentInvocation:
        finished_at = self._utcnow()
        return DefaultAutonomousAgentInvocation(
            task_id=task.id,
            project_id=task.project_id,
            policy_version=DEFAULT_AUTONOMOUS_AGENT_POLICY_VERSION,
            provider_mode=provider_mode,
            status=status,
            context_hash=context_hash,
            plan=plan,
            permissions=permissions,
            files_read=files_read,
            file_candidates=file_candidates,
            files_changed=files_changed,
            command_runs=command_runs,
            iterations_detail=iterations_detail,
            retry_decisions=retry_decisions,
            review=review,
            final_result=final_result,
            iterations=iterations,
            max_iterations=permissions["max_iterations"],
            diff_summary=diff_summary,
            logs=logs,
            artifacts=artifacts,
            blockers=blockers,
            warnings=warnings,
            started_at=started_at,
            finished_at=finished_at,
            created_at=finished_at,
            updated_at=finished_at,
        )

    def _event(
        self,
        task: Task,
        invocation: DefaultAutonomousAgentInvocation,
        event_type: str,
        message: str,
    ) -> TaskEvent:
        return TaskEvent(
            task_id=task.id,
            project_id=task.project_id,
            event_type=event_type,
            message=message,
            entity_type="DefaultAutonomousAgentInvocation",
            entity_id=invocation.id,
            event_metadata={"policy_version": DEFAULT_AUTONOMOUS_AGENT_POLICY_VERSION},
            source_type="default_autonomous_agent",
            source_name="default_autonomous_agent",
        )

    def _status_from_loop(
        self,
        blockers: list[str],
        command_runs: list[dict[str, Any]],
        iterations_detail: list[dict[str, Any]],
    ) -> str:
        if blockers:
            return "blocked"
        if iterations_detail and iterations_detail[-1]["status"] == "needs_human":
            return "needs_human"
        if command_runs and command_runs[-1]["status"] == "failed":
            return "failed"
        return "succeeded"

    def _iteration_detail(
        self,
        *,
        iteration: int,
        status: str,
        applied_edits: list[dict[str, Any]],
        command_result: dict[str, Any] | None,
        retry_decision: dict[str, Any],
        provider_edit_proposal: ProviderAgentEditProposal | None,
        provider_command_analysis: dict[str, Any] | None,
        settings: Settings,
    ) -> dict[str, Any]:
        return {
            "iteration": iteration,
            "phase": "coder_loop",
            "status": status,
            "applied_edits": applied_edits,
            "command_result": command_result,
            "retry_decision": retry_decision,
            "provider_edit_proposal": self._provider_edit_proposal_payload(provider_edit_proposal, settings)
            if provider_edit_proposal is not None
            else None,
            "provider_edits_applied": any(edit.get("source") == "provider" for edit in applied_edits),
            "provider_dry_run": provider_edit_proposal is not None
            and not any(edit.get("source") == "provider" for edit in applied_edits),
            "provider_command_analysis": provider_command_analysis,
            "summary": self._iteration_summary(status, command_result),
        }

    def _retry_decision(self, *, iteration: int, action: str, reason: str, next_action: str) -> dict[str, Any]:
        return {
            "iteration": iteration,
            "action": action,
            "reason": reason,
            "next_action": next_action,
            "source": "system",
        }

    def _review(
        self,
        *,
        files_changed: list[dict[str, Any]],
        command_runs: list[dict[str, Any]],
        blockers: list[str],
        warnings: list[str],
        next_action: str,
    ) -> dict[str, Any]:
        command_passed = None if not command_runs else command_runs[-1]["status"] == "succeeded"
        return {
            "related_to_task": True,
            "files_make_sense": bool(files_changed) or command_passed is True,
            "command_passed": command_passed,
            "blockers": blockers,
            "warnings": warnings,
            "next_action": next_action,
        }

    def _final_result(
        self,
        *,
        status: str,
        files_changed: list[dict[str, Any]],
        command_runs: list[dict[str, Any]],
        blockers: list[str],
        warnings: list[str],
        next_action: str,
    ) -> dict[str, Any]:
        latest_command = command_runs[-1] if command_runs else None
        tests_passed = None if latest_command is None else latest_command["status"] == "succeeded"
        return {
            "status": status,
            "complete": status == "success",
            "summary": self._final_summary(status, files_changed, latest_command),
            "files_changed": [change["path"] for change in files_changed],
            "tests_passed": tests_passed,
            "test_summary": self._test_summary(latest_command),
            "blockers": blockers,
            "warnings": warnings,
            "learnings": self._learnings(command_runs),
            "next_action": next_action,
        }

    def _failure_signature(self, command_result: dict[str, Any] | None) -> str | None:
        if command_result is None:
            return None
        if command_result["status"] != "failed":
            return None
        combined = f"{command_result.get('returncode')}:{command_result.get('stderr', '')}:{command_result.get('stdout', '')}"
        normalized = re.sub(r"\d+\.\d+s", "<time>", combined)
        normalized = re.sub(r"\d+\.\d+", "<number>", normalized)
        return self._limit_text(normalized, 500)

    def _command_env(self) -> dict[str, str]:
        safe_env: dict[str, str] = {}
        for key, value in os.environ.items():
            if SECRET_KEY_RE.search(key):
                continue
            safe_env[key] = value
        return safe_env

    def _sanitize_text(self, value: str, settings: Settings) -> str:
        redacted = value
        for secret in self._secret_values(settings):
            if secret:
                redacted = redacted.replace(secret, "<redacted>")
        return redacted

    def _sanitize_value(self, value: Any, settings: Settings) -> Any:
        if isinstance(value, dict):
            return {str(key): self._sanitize_value(item, settings) for key, item in value.items()}
        if isinstance(value, list):
            return [self._sanitize_value(item, settings) for item in value]
        if isinstance(value, str):
            return self._sanitize_text(value, settings)
        return value

    def _secret_values(self, settings: Settings) -> list[str]:
        values = [settings.omniroute_api_key, os.environ.get("GITHUB_TOKEN"), os.environ.get("GH_TOKEN")]
        for key, value in os.environ.items():
            if value and SECRET_KEY_RE.search(key):
                values.append(value)
        return [value for value in values if value]

    def _limit_text(self, value: str, limit: int) -> str:
        encoded = value.encode("utf-8")
        if len(encoded) <= limit:
            return value
        return encoded[:limit].decode("utf-8", errors="ignore") + "\n<truncated>"

    def _log(self, level: str, message: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        return {
            "level": level,
            "message": message,
            "metadata": metadata or {},
            "created_at": self._utcnow().isoformat(),
        }

    def _coalesce(self, value: bool | None, default: bool) -> bool:
        return default if value is None else value

    def _utcnow(self) -> datetime:
        return datetime.now(timezone.utc)

    def _relative_path(self, project_root: Path, path: Path) -> str:
        return path.resolve().relative_to(project_root).as_posix()

    def _is_ignored_path(self, relative_path: str) -> bool:
        return any(part in IGNORED_DISCOVERY_DIRS for part in Path(relative_path).parts)

    def _is_sensitive_path(self, relative_path: str) -> bool:
        return bool(SENSITIVE_FILE_RE.search(relative_path.replace("\\", "/")))

    def _discovery_terms(self, task: Task, payload: RunDefaultAutonomousAgentRequest) -> list[str]:
        raw = " ".join([task.title, task.original_request, payload.prompt or "", *payload.discovery_terms])
        tokens = re.findall(r"[A-Za-z0-9_]{3,}", raw.lower())
        ignored = {"the", "and", "para", "com", "uma", "feature", "task", "add", "make", "tests", "pass"}
        return [token for token in dict.fromkeys(tokens) if token not in ignored][:20]

    def _discovery_extensions(self, payload: RunDefaultAutonomousAgentRequest) -> set[str]:
        if not payload.discovery_extensions:
            return set(DEFAULT_DISCOVERY_EXTENSIONS)
        extensions = set()
        for extension in payload.discovery_extensions:
            normalized = extension.lower()
            if not normalized.startswith("."):
                normalized = f".{normalized}"
            extensions.add(normalized)
        return extensions

    def _candidate_score(self, relative_path: str, terms: list[str]) -> int:
        lowered = relative_path.lower()
        score = 1 if Path(relative_path).suffix.lower() in DEFAULT_DISCOVERY_EXTENSIONS else 0
        for term in terms:
            if term in lowered:
                score += 10
        return score

    def _plan_risks(self, payload: RunDefaultAutonomousAgentRequest, permissions: dict[str, Any]) -> list[str]:
        risks: list[str] = []
        if payload.provider_mode == "real":
            risks.append("provider real requires configured provider credentials")
        if payload.provider_mode == "real" and not payload.apply_provider_edits and not payload.file_edits:
            risks.append("provider edits run in dry-run mode unless explicitly applied")
        if not permissions["allow_file_write"]:
            risks.append("file writes are disabled")
        if not payload.command:
            risks.append("no validation command configured")
        return risks

    def _iteration_summary(self, status: str, command_result: dict[str, Any] | None) -> str:
        if command_result is None:
            return f"Iteration finished with status {status} without validation command."
        return f"Iteration finished with status {status}; command status {command_result['status']}."

    def _final_summary(
        self,
        status: str,
        files_changed: list[dict[str, Any]],
        latest_command: dict[str, Any] | None,
    ) -> str:
        changed = len(files_changed)
        command_status = latest_command["status"] if latest_command else "not_run"
        return f"Autonomous agent finished as {status}; changed_files={changed}; validation={command_status}."

    def _test_summary(self, latest_command: dict[str, Any] | None) -> str:
        if latest_command is None:
            return "No validation command was configured."
        if latest_command["status"] == "succeeded":
            return "Validation command succeeded."
        return "Validation command failed."

    def _learnings(self, command_runs: list[dict[str, Any]]) -> list[str]:
        if not command_runs:
            return []
        latest = command_runs[-1]
        if latest["status"] == "succeeded":
            return ["configured validation command is green"]
        return ["configured validation command still fails"]
