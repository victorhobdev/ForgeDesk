from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models.change_control import GitDelivery, LocalCheckRun, PatchApplication, PatchProposal, PatchReview, RemotePullRequest
from app.models.default_autonomous_agent import DefaultAutonomousAgentInvocation
from app.models.execution_runtime import ExecutionArtifact, ExecutionAttempt, ExecutionLog
from app.models.task import Task
from app.services.task_context_service import TaskContextService, calculate_context_snapshot_hash


@dataclass(frozen=True)
class GuidedDeliveryFlowView:
    task_id: UUID
    project_id: UUID
    current_context_hash: str
    flow_stage: str
    next_action: str
    next_action_label: str
    blockers: list[str]
    references: dict
    task: dict[str, Any]
    current_stage: str
    recommended_step: str
    available_actions: list[dict[str, Any]]
    blocked_actions: list[dict[str, Any]]
    warnings: list[str]
    lineage_summary: dict[str, Any]
    artifact_refs: list[dict[str, Any]]
    log_refs: list[dict[str, Any]]
    patch_proposal_status: str | None
    patch_review_status: str | None
    patch_application_status: str | None
    local_check_status: str | None
    git_delivery_status: str | None
    remote_pr_status: str | None
    push_status: str | None
    pr_creation_status: str | None
    pr_url: str | None
    pr_number: int | None
    pr_remote_state: str | None
    pr_review_status: str | None
    pr_checks_status: str | None
    remote_status_snapshot: dict[str, Any] | None
    autonomous_agent_status: str | None
    autonomous_agent_provider: dict[str, Any] | None
    autonomous_agent_provider_dry_run: bool | None
    autonomous_agent_provider_edits_applied: bool | None
    autonomous_agent_plan: dict[str, Any] | None
    autonomous_agent_file_candidates: list[dict[str, Any]]
    autonomous_agent_files_read: list[dict[str, Any]]
    autonomous_agent_files_changed: list[dict[str, Any]]
    autonomous_agent_command_runs: list[dict[str, Any]]
    autonomous_agent_iterations_detail: list[dict[str, Any]]
    autonomous_agent_retry_decisions: list[dict[str, Any]]
    autonomous_agent_provider_generated_edits: list[dict[str, Any]]
    autonomous_agent_provider_retry_decisions: list[dict[str, Any]]
    autonomous_agent_review: dict[str, Any] | None
    autonomous_agent_final_result: dict[str, Any] | None
    autonomous_agent_iterations: int | None
    autonomous_agent_diff_summary: str | None


class GuidedDeliveryFlowService:
    def __init__(self, *, task_context_service: TaskContextService | None = None):
        self.task_context_service = task_context_service or TaskContextService()

    async def get_flow(self, session: AsyncSession, task_id: UUID) -> GuidedDeliveryFlowView:
        task = await session.get(Task, task_id)
        if task is None:
            raise NotFoundError(f"task not found: {task_id}")
        current_context_hash = await self._current_context_hash(session, task_id)

        autonomous_invocations = await self._list_by_task(session, DefaultAutonomousAgentInvocation, task_id)
        attempts = await self._list_by_task(session, ExecutionAttempt, task_id)
        proposals = await self._list_by_task(session, PatchProposal, task_id)
        reviews = await self._list_by_task(session, PatchReview, task_id)
        applications = await self._list_by_task(session, PatchApplication, task_id)
        deliveries = await self._list_by_task(session, GitDelivery, task_id)
        checks = await self._list_by_task(session, LocalCheckRun, task_id)
        remote_prs = await self._list_by_task(session, RemotePullRequest, task_id)
        artifacts = await self._list_by_task(session, ExecutionArtifact, task_id)
        logs = await self._list_logs(session, attempts)

        latest_proposal = proposals[-1] if proposals else None
        latest_autonomous_invocation = autonomous_invocations[-1] if autonomous_invocations else None
        proposal_reviews = [review for review in reviews if latest_proposal and review.patch_proposal_id == latest_proposal.id]
        latest_review = proposal_reviews[-1] if proposal_reviews else None
        latest_application = applications[-1] if applications else None
        latest_delivery = deliveries[-1] if deliveries else None
        latest_remote_pr = remote_prs[-1] if remote_prs else None
        delivery_checks = [check for check in checks if latest_delivery and check.git_delivery_id == latest_delivery.id]
        latest_delivery_check = delivery_checks[-1] if delivery_checks else None

        references = {
            "execution_attempt_count": len(attempts),
            "patch_proposal_id": str(latest_proposal.id) if latest_proposal else None,
            "patch_review_id": str(latest_review.id) if latest_review else None,
            "patch_application_id": str(latest_application.id) if latest_application else None,
            "local_check_run_id": str(latest_delivery_check.id) if latest_delivery_check else None,
            "git_delivery_id": str(latest_delivery.id) if latest_delivery else None,
            "remote_pr_id": str(latest_remote_pr.id) if latest_remote_pr else None,
        }
        context = self._view_context(
            task=task,
            latest_autonomous_invocation=latest_autonomous_invocation,
            attempts=attempts,
            proposals=proposals,
            latest_proposal=latest_proposal,
            latest_review=latest_review,
            latest_application=latest_application,
            latest_delivery=latest_delivery,
            latest_delivery_check=latest_delivery_check,
            latest_remote_pr=latest_remote_pr,
            artifacts=artifacts,
            logs=logs,
        )

        if latest_autonomous_invocation is None and not attempts:
            return self._view(
                task,
                current_context_hash,
                "default_autonomous_agent",
                "run_default_autonomous_agent",
                "Run default autonomous agent",
                [],
                references,
                context,
            )
        if latest_autonomous_invocation and latest_autonomous_invocation.status == "failed":
            return self._view(
                task,
                current_context_hash,
                "default_autonomous_agent",
                "review_autonomous_agent_failure",
                "Review autonomous agent failure",
                ["autonomous_agent_last_run_failed"],
                references,
                context,
            )
        if latest_autonomous_invocation and latest_autonomous_invocation.status == "blocked":
            return self._view(
                task,
                current_context_hash,
                "default_autonomous_agent",
                "resolve_autonomous_agent_blocker",
                "Resolve autonomous agent blocker",
                latest_autonomous_invocation.blockers,
                references,
                context,
            )
        if latest_autonomous_invocation and latest_autonomous_invocation.status == "needs_human":
            return self._view(
                task,
                current_context_hash,
                "default_autonomous_agent",
                "review_autonomous_agent_failure",
                "Review autonomous agent needs human",
                latest_autonomous_invocation.blockers or ["autonomous_agent_needs_human_review"],
                references,
                context,
            )
        if latest_autonomous_invocation and latest_autonomous_invocation.status == "succeeded":
            return self._view(
                task,
                current_context_hash,
                "default_autonomous_agent",
                "review_autonomous_agent_output",
                "Review autonomous agent output",
                [],
                references,
                context,
            )
        if not attempts:
            return self._view(task, current_context_hash, "runtime", "start_runtime_diagnostic_attempt", "Start diagnostic attempt", [], references, context)
        if latest_proposal is None:
            return self._view(task, current_context_hash, "patch_proposal", "create_patch_proposal", "Create patch proposal", [], references, context)

        approved_reviews = [review for review in reviews if review.patch_proposal_id == latest_proposal.id and review.decision == "approved"]
        if not approved_reviews:
            return self._view(task, current_context_hash, "patch_review", "review_patch_proposal", "Review patch proposal", [], references, context)
        if not any(review.context_hash == current_context_hash for review in approved_reviews):
            return self._view(task, current_context_hash, "blocked", "resolve_stale_review", "Resolve stale review", ["approved_review_stale"], references, context)

        if latest_application is None or latest_application.status != "applied":
            return self._view(task, current_context_hash, "patch_application", "apply_patch", "Apply approved patch", [], references, context)
        if latest_application.context_hash != current_context_hash:
            return self._view(task, current_context_hash, "blocked", "resolve_stale_application", "Resolve stale application", ["patch_application_stale"], references, context)

        if latest_delivery is None or latest_delivery.status != "committed":
            return self._view(task, current_context_hash, "git_delivery", "create_git_delivery", "Create Git delivery", [], references, context)

        current_successful_checks = [
            check for check in delivery_checks if check.status == "succeeded" and check.context_hash == current_context_hash
        ]
        if not current_successful_checks:
            blockers = ["local_checks_missing"] if not delivery_checks else ["local_checks_stale_or_failed"]
            return self._view(task, current_context_hash, "local_checks", "run_local_check", "Run local check", blockers, references, context)

        if latest_remote_pr is None:
            return self._view(task, current_context_hash, "remote_pr_prepare", "prepare_remote_pr", "Prepare remote PR", [], references, context)
        if latest_remote_pr.manual_cleanup_required:
            return self._view(task, current_context_hash, "blocked", "resolve_manual_cleanup", "Resolve manual cleanup", ["manual_cleanup_required"], references, context)
        if latest_remote_pr.remote_validation_status != "validated":
            return self._view(task, current_context_hash, "remote_validation", "validate_remote_pr", "Validate remote", [], references, context)
        if latest_remote_pr.push_status != "pushed" or not latest_remote_pr.push_performed:
            return self._view(task, current_context_hash, "remote_push", "push_remote_pr", "Push remote branch", [], references, context)
        if not latest_remote_pr.pr_created:
            return self._view(task, current_context_hash, "remote_pr_creation", "create_remote_pr", "Create remote PR", [], references, context)
        if latest_remote_pr.pr_status_checked_at is None:
            return self._view(task, current_context_hash, "remote_pr_status", "refresh_remote_pr_status", "Refresh remote PR status", [], references, context)
        return self._view(task, current_context_hash, "remote_pr_monitoring", "monitor_remote_pr", "Monitor remote PR", [], references, context)

    def _view(
        self,
        task: Task,
        current_context_hash: str,
        flow_stage: str,
        next_action: str,
        next_action_label: str,
        blockers: list[str],
        references: dict,
        context: dict[str, Any],
    ) -> GuidedDeliveryFlowView:
        sorted_blockers = sorted(set(blockers))
        available_actions, blocked_actions = self._actions(next_action, next_action_label, sorted_blockers, references)
        warnings = list(context["warnings"])
        if next_action in {"push_remote_pr", "create_remote_pr"}:
            warnings.append("remote_mutation_requires_explicit_confirmation")

        return GuidedDeliveryFlowView(
            task_id=task.id,
            project_id=task.project_id,
            current_context_hash=current_context_hash,
            flow_stage=flow_stage,
            next_action=next_action,
            next_action_label=next_action_label,
            blockers=sorted_blockers,
            references=references,
            task=context["task"],
            current_stage=flow_stage,
            recommended_step=next_action_label,
            available_actions=available_actions,
            blocked_actions=blocked_actions,
            warnings=sorted(set(warnings)),
            lineage_summary=context["lineage_summary"],
            artifact_refs=context["artifact_refs"],
            log_refs=context["log_refs"],
            patch_proposal_status=context["patch_proposal_status"],
            patch_review_status=context["patch_review_status"],
            patch_application_status=context["patch_application_status"],
            local_check_status=context["local_check_status"],
            git_delivery_status=context["git_delivery_status"],
            remote_pr_status=context["remote_pr_status"],
            push_status=context["push_status"],
            pr_creation_status=context["pr_creation_status"],
            pr_url=context["pr_url"],
            pr_number=context["pr_number"],
            pr_remote_state=context["pr_remote_state"],
            pr_review_status=context["pr_review_status"],
            pr_checks_status=context["pr_checks_status"],
            remote_status_snapshot=context["remote_status_snapshot"],
            autonomous_agent_status=context["autonomous_agent_status"],
            autonomous_agent_provider=context["autonomous_agent_provider"],
            autonomous_agent_provider_dry_run=context["autonomous_agent_provider_dry_run"],
            autonomous_agent_provider_edits_applied=context["autonomous_agent_provider_edits_applied"],
            autonomous_agent_plan=context["autonomous_agent_plan"],
            autonomous_agent_file_candidates=context["autonomous_agent_file_candidates"],
            autonomous_agent_files_read=context["autonomous_agent_files_read"],
            autonomous_agent_files_changed=context["autonomous_agent_files_changed"],
            autonomous_agent_command_runs=context["autonomous_agent_command_runs"],
            autonomous_agent_iterations_detail=context["autonomous_agent_iterations_detail"],
            autonomous_agent_retry_decisions=context["autonomous_agent_retry_decisions"],
            autonomous_agent_provider_generated_edits=context["autonomous_agent_provider_generated_edits"],
            autonomous_agent_provider_retry_decisions=context["autonomous_agent_provider_retry_decisions"],
            autonomous_agent_review=context["autonomous_agent_review"],
            autonomous_agent_final_result=context["autonomous_agent_final_result"],
            autonomous_agent_iterations=context["autonomous_agent_iterations"],
            autonomous_agent_diff_summary=context["autonomous_agent_diff_summary"],
        )

    def _view_context(
        self,
        *,
        task: Task,
        latest_autonomous_invocation: DefaultAutonomousAgentInvocation | None,
        attempts: list[ExecutionAttempt],
        proposals: list[PatchProposal],
        latest_proposal: PatchProposal | None,
        latest_review: PatchReview | None,
        latest_application: PatchApplication | None,
        latest_delivery: GitDelivery | None,
        latest_delivery_check: LocalCheckRun | None,
        latest_remote_pr: RemotePullRequest | None,
        artifacts: list[ExecutionArtifact],
        logs: list[ExecutionLog],
    ) -> dict[str, Any]:
        warnings: list[str] = []
        if latest_remote_pr and latest_remote_pr.manual_cleanup_required:
            warnings.append("manual_cleanup_required")
        if latest_remote_pr and latest_remote_pr.pr_created and latest_remote_pr.pr_status_checked_at is None:
            warnings.append("remote_pr_status_not_refreshed")

        return {
            "task": {
                "id": str(task.id),
                "project_id": str(task.project_id),
                "title": task.title,
                "status": task.status,
                "created_at": task.created_at,
                "updated_at": task.updated_at,
            },
            "warnings": warnings,
            "lineage_summary": {
                "autonomous_agent_invocation_count": 1 if latest_autonomous_invocation else 0,
                "execution_attempts": len(attempts),
                "patch_proposals": len(proposals),
                "artifacts": len(artifacts),
                "logs": len(logs),
                "latest_execution_attempt_id": str(attempts[-1].id) if attempts else None,
                "latest_autonomous_agent_invocation_id": str(latest_autonomous_invocation.id)
                if latest_autonomous_invocation
                else None,
                "latest_patch_proposal_id": str(latest_proposal.id) if latest_proposal else None,
                "latest_patch_review_id": str(latest_review.id) if latest_review else None,
                "latest_patch_application_id": str(latest_application.id) if latest_application else None,
                "latest_git_delivery_id": str(latest_delivery.id) if latest_delivery else None,
                "latest_remote_pr_id": str(latest_remote_pr.id) if latest_remote_pr else None,
            },
            "artifact_refs": [self._artifact_ref(artifact) for artifact in artifacts[-8:]][::-1],
            "log_refs": [self._log_ref(log) for log in logs[-8:]][::-1],
            "patch_proposal_status": latest_proposal.status if latest_proposal else None,
            "patch_review_status": latest_review.decision if latest_review else None,
            "patch_application_status": latest_application.status if latest_application else None,
            "local_check_status": latest_delivery_check.status if latest_delivery_check else None,
            "git_delivery_status": latest_delivery.status if latest_delivery else None,
            "remote_pr_status": latest_remote_pr.status if latest_remote_pr else None,
            "push_status": latest_remote_pr.push_status if latest_remote_pr else None,
            "pr_creation_status": latest_remote_pr.pr_creation_status if latest_remote_pr else None,
            "pr_url": latest_remote_pr.pr_url if latest_remote_pr else None,
            "pr_number": latest_remote_pr.pr_number if latest_remote_pr else None,
            "pr_remote_state": latest_remote_pr.pr_remote_state if latest_remote_pr else None,
            "pr_review_status": latest_remote_pr.pr_review_status if latest_remote_pr else None,
            "pr_checks_status": latest_remote_pr.pr_checks_status if latest_remote_pr else None,
            "remote_status_snapshot": latest_remote_pr.pr_status_snapshot if latest_remote_pr else None,
            "autonomous_agent_status": latest_autonomous_invocation.status if latest_autonomous_invocation else None,
            "autonomous_agent_provider": self._autonomous_agent_provider(latest_autonomous_invocation),
            "autonomous_agent_provider_dry_run": self._autonomous_agent_provider_dry_run(latest_autonomous_invocation),
            "autonomous_agent_provider_edits_applied": self._autonomous_agent_provider_edits_applied(
                latest_autonomous_invocation
            ),
            "autonomous_agent_plan": latest_autonomous_invocation.plan if latest_autonomous_invocation else None,
            "autonomous_agent_file_candidates": latest_autonomous_invocation.file_candidates
            if latest_autonomous_invocation
            else [],
            "autonomous_agent_files_read": latest_autonomous_invocation.files_read if latest_autonomous_invocation else [],
            "autonomous_agent_files_changed": latest_autonomous_invocation.files_changed if latest_autonomous_invocation else [],
            "autonomous_agent_command_runs": latest_autonomous_invocation.command_runs if latest_autonomous_invocation else [],
            "autonomous_agent_iterations_detail": latest_autonomous_invocation.iterations_detail
            if latest_autonomous_invocation
            else [],
            "autonomous_agent_retry_decisions": latest_autonomous_invocation.retry_decisions
            if latest_autonomous_invocation
            else [],
            "autonomous_agent_provider_generated_edits": self._autonomous_agent_provider_generated_edits(
                latest_autonomous_invocation
            ),
            "autonomous_agent_provider_retry_decisions": self._autonomous_agent_provider_retry_decisions(
                latest_autonomous_invocation
            ),
            "autonomous_agent_review": latest_autonomous_invocation.review if latest_autonomous_invocation else None,
            "autonomous_agent_final_result": latest_autonomous_invocation.final_result
            if latest_autonomous_invocation
            else None,
            "autonomous_agent_iterations": latest_autonomous_invocation.iterations if latest_autonomous_invocation else None,
            "autonomous_agent_diff_summary": latest_autonomous_invocation.diff_summary if latest_autonomous_invocation else None,
        }

    def _autonomous_agent_provider(
        self,
        invocation: DefaultAutonomousAgentInvocation | None,
    ) -> dict[str, Any] | None:
        if invocation is None:
            return None
        if isinstance(invocation.plan, dict) and isinstance(invocation.plan.get("provider"), dict):
            return invocation.plan["provider"]
        return {"mode": invocation.provider_mode, "provider": invocation.provider_mode, "is_fake": invocation.provider_mode == "fake"}

    def _autonomous_agent_provider_generated_edits(
        self,
        invocation: DefaultAutonomousAgentInvocation | None,
    ) -> list[dict[str, Any]]:
        if invocation is None:
            return []
        edits: list[dict[str, Any]] = []
        for detail in invocation.iterations_detail:
            if isinstance(detail, dict) and isinstance(detail.get("provider_edit_proposal"), dict):
                edits.append(detail["provider_edit_proposal"])
        return edits

    def _autonomous_agent_provider_dry_run(
        self,
        invocation: DefaultAutonomousAgentInvocation | None,
    ) -> bool | None:
        if invocation is None:
            return None
        details = [detail for detail in invocation.iterations_detail if isinstance(detail, dict)]
        if not any(detail.get("provider_edit_proposal") for detail in details):
            return None
        return any(detail.get("provider_dry_run") is True for detail in details)

    def _autonomous_agent_provider_edits_applied(
        self,
        invocation: DefaultAutonomousAgentInvocation | None,
    ) -> bool | None:
        if invocation is None:
            return None
        details = [detail for detail in invocation.iterations_detail if isinstance(detail, dict)]
        if not any(detail.get("provider_edit_proposal") for detail in details):
            return None
        return any(detail.get("provider_edits_applied") is True for detail in details)

    def _autonomous_agent_provider_retry_decisions(
        self,
        invocation: DefaultAutonomousAgentInvocation | None,
    ) -> list[dict[str, Any]]:
        if invocation is None:
            return []
        return [
            decision
            for decision in invocation.retry_decisions
            if isinstance(decision, dict) and decision.get("source") == "provider"
        ]

    def _actions(
        self,
        next_action: str,
        next_action_label: str,
        blockers: list[str],
        references: dict[str, Any],
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        available_actions: list[dict[str, Any]] = []
        blocked_actions = [
            self._blocked_action("merge_remote_pr", "Merge remote PR", "remote_mutation", "merge_governance_not_enabled"),
            self._blocked_action("deploy", "Deploy", "remote_mutation", "deploy_governance_not_enabled"),
            self._blocked_action("free_shell", "Free shell", "shell", "shell_not_enabled"),
            self._blocked_action("worker_scheduler", "Worker/scheduler", "background_runtime", "worker_scheduler_not_enabled"),
        ]

        if blockers:
            blocked_actions.append(self._blocked_action(next_action, next_action_label, "guided", ",".join(blockers)))
            return available_actions, blocked_actions

        if next_action == "run_default_autonomous_agent":
            available_actions.append(
                {
                    "id": next_action,
                    "label": next_action_label,
                    "kind": "local_mutation",
                    "enabled": True,
                    "requires_confirmation": False,
                    "method": "POST",
                    "endpoint": "/tasks/{task_id}/autonomous-agent/invocations",
                    "blocked_reasons": [],
                }
            )
            return available_actions, blocked_actions

        if next_action == "refresh_remote_pr_status" and references.get("remote_pr_id"):
            available_actions.append(
                {
                    "id": next_action,
                    "label": next_action_label,
                    "kind": "read_only_remote",
                    "enabled": True,
                    "requires_confirmation": False,
                    "method": "POST",
                    "endpoint": f"/remote-prs/{references['remote_pr_id']}/refresh-status",
                    "blocked_reasons": [],
                }
            )
            return available_actions, blocked_actions

        if next_action in {"push_remote_pr", "create_remote_pr"}:
            blocked_actions.append(
                self._blocked_action(next_action, next_action_label, "remote_mutation", "ui_confirmation_flow_not_enabled")
            )
        elif next_action != "monitor_remote_pr":
            blocked_actions.append(
                self._blocked_action(next_action, next_action_label, "guided", "action_not_exposed_by_guided_ui")
            )
        return available_actions, blocked_actions

    def _blocked_action(self, action_id: str, label: str, kind: str, reason: str) -> dict[str, Any]:
        return {
            "id": action_id,
            "label": label,
            "kind": kind,
            "enabled": False,
            "requires_confirmation": kind == "remote_mutation",
            "method": None,
            "endpoint": None,
            "blocked_reasons": [reason],
        }

    def _artifact_ref(self, artifact: ExecutionArtifact) -> dict[str, Any]:
        return {
            "id": str(artifact.id),
            "kind": artifact.kind,
            "name": artifact.name,
            "path": artifact.path,
            "created_at": artifact.created_at,
            "metadata": artifact.artifact_metadata,
        }

    def _log_ref(self, log: ExecutionLog) -> dict[str, Any]:
        return {
            "id": str(log.id),
            "execution_attempt_id": str(log.execution_attempt_id),
            "level": log.level,
            "message": log.message,
            "created_at": log.created_at,
        }

    async def _current_context_hash(self, session: AsyncSession, task_id: UUID) -> str:
        context_snapshot = await self.task_context_service.get_task_context_snapshot(session, task_id)
        context_hash = calculate_context_snapshot_hash(context_snapshot)
        if context_hash is None:
            raise NotFoundError(f"task context snapshot not found for task: {task_id}")
        return context_hash

    async def _list_by_task(self, session: AsyncSession, model, task_id: UUID):
        result = await session.execute(select(model).where(model.task_id == task_id))
        items = result.scalars().all()
        return sorted(items, key=lambda item: (getattr(item, "created_at", None), str(getattr(item, "id", ""))))

    async def _list_logs(self, session: AsyncSession, attempts: list[ExecutionAttempt]) -> list[ExecutionLog]:
        attempt_ids = [attempt.id for attempt in attempts]
        if not attempt_ids:
            return []
        result = await session.execute(select(ExecutionLog).where(ExecutionLog.execution_attempt_id.in_(attempt_ids)))
        items = result.scalars().all()
        return sorted(items, key=lambda item: (item.created_at, item.sequence, str(item.id)))
