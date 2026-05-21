from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models.change_control import (
    AgentAssignment,
    AgentConflict,
    GitDelivery,
    GitDeliveryRollback,
    LocalCheckRun,
    PatchApplication,
    PatchProposal,
    PatchReview,
)
from app.models.execution_runtime import ExecutionArtifact, ExecutionAttempt, ExecutionLog, ExecutionResult
from app.models.task import Task
from app.services.task_context_service import TaskContextService, calculate_context_snapshot_hash


GOVERNED_LOCAL_DELIVERY_ALPHA = "Governed Local Delivery Alpha"


@dataclass(frozen=True)
class LineageNode:
    id: UUID
    kind: str
    status: str
    parent_ids: list[UUID]
    context_hash: str | None = None
    effective_stale: bool | None = None
    summary: str | None = None
    metadata: dict | None = None
    created_at: object | None = None


@dataclass(frozen=True)
class GovernedDeliveryLineageView:
    task_id: UUID
    project_id: UUID
    current_context_hash: str
    nodes: list[LineageNode]
    links: list[dict]


class GovernedDeliveryLineageService:
    def __init__(self, *, task_context_service: TaskContextService | None = None):
        self.task_context_service = task_context_service or TaskContextService()

    async def get_lineage(self, session: AsyncSession, task_id: UUID) -> GovernedDeliveryLineageView:
        task = await session.get(Task, task_id)
        if task is None:
            raise NotFoundError(f"task not found: {task_id}")
        current_context_hash = await self._current_context_hash(session, task_id)

        attempts = await self._list_by_task(session, ExecutionAttempt, task_id)
        results = await self._list_by_task(session, ExecutionResult, task_id)
        logs = await self._list_logs_for_attempts(session, {attempt.id for attempt in attempts})
        artifacts = await self._list_by_task(session, ExecutionArtifact, task_id)
        proposals = await self._list_by_task(session, PatchProposal, task_id)
        applications = await self._list_by_task(session, PatchApplication, task_id)
        reviews = await self._list_by_task(session, PatchReview, task_id)
        assignments = await self._list_by_task(session, AgentAssignment, task_id)
        conflicts = await self._list_by_task(session, AgentConflict, task_id)
        git_deliveries = await self._list_by_task(session, GitDelivery, task_id)
        local_checks = await self._list_by_task(session, LocalCheckRun, task_id)
        git_rollbacks = await self._list_by_task(session, GitDeliveryRollback, task_id)

        result_by_attempt = {result.execution_attempt_id: result for result in results}
        logs_by_attempt: dict[UUID, int] = {}
        artifacts_by_attempt: dict[UUID, int] = {}
        for log in logs:
            logs_by_attempt[log.execution_attempt_id] = logs_by_attempt.get(log.execution_attempt_id, 0) + 1
        for artifact in artifacts:
            artifacts_by_attempt[artifact.execution_attempt_id] = artifacts_by_attempt.get(artifact.execution_attempt_id, 0) + 1

        nodes: list[LineageNode] = []
        links: list[dict] = []

        for attempt in attempts:
            result = result_by_attempt.get(attempt.id)
            self._add_node(
                nodes,
                links,
                LineageNode(
                    id=attempt.id,
                    kind="execution_attempt",
                    status=attempt.status,
                    parent_ids=[attempt.execution_request_id, attempt.execution_operation_id],
                    context_hash=attempt.current_context_hash,
                    effective_stale=attempt.current_context_hash != current_context_hash,
                    summary=result.summary if result is not None else None,
                    metadata={
                        "log_count": logs_by_attempt.get(attempt.id, 0),
                        "artifact_count": artifacts_by_attempt.get(attempt.id, 0),
                        "result_id": str(result.id) if result is not None else None,
                    },
                    created_at=attempt.created_at,
                )
            )

        for result in results:
            self._add_node(
                nodes,
                links,
                LineageNode(
                    id=result.id,
                    kind="execution_result",
                    status=result.status,
                    parent_ids=[result.execution_attempt_id],
                    summary=result.summary,
                    metadata={"error_message": result.error_message},
                    created_at=result.created_at,
                ),
            )

        for artifact in artifacts:
            self._add_node(
                nodes,
                links,
                LineageNode(
                    id=artifact.id,
                    kind="execution_artifact",
                    status=artifact.kind,
                    parent_ids=[artifact.execution_attempt_id],
                    summary=artifact.name,
                    metadata={
                        "kind": artifact.kind,
                        "size_bytes": artifact.size_bytes,
                        "sha256": artifact.sha256,
                    },
                    created_at=artifact.created_at,
                ),
            )

        for proposal in proposals:
            self._add_node(
                nodes,
                links,
                LineageNode(
                    id=proposal.id,
                    kind="patch_proposal",
                    status=proposal.status,
                    parent_ids=[proposal.execution_attempt_id, proposal.execution_result_id, proposal.execution_artifact_id],
                    context_hash=proposal.context_hash,
                    effective_stale=proposal.context_hash != current_context_hash or proposal.status == "stale",
                    summary=proposal.title,
                    metadata={"changed_paths": proposal.changed_paths, "file_count": proposal.file_count},
                    created_at=proposal.created_at,
                ),
            )

        for review in reviews:
            self._add_node(
                nodes,
                links,
                LineageNode(
                    id=review.id,
                    kind="patch_review",
                    status=review.decision,
                    parent_ids=[review.patch_proposal_id, review.review_artifact_id],
                    context_hash=review.context_hash,
                    effective_stale=review.context_hash != current_context_hash,
                    summary=review.recommended_proposal_status,
                    metadata={"reviewer_role": review.reviewer_role},
                    created_at=review.created_at,
                ),
            )

        for application in applications:
            self._add_node(
                nodes,
                links,
                LineageNode(
                    id=application.id,
                    kind="patch_application",
                    status=application.status,
                    parent_ids=[
                        application.patch_proposal_id,
                        application.patch_artifact_id,
                        *[artifact_id for artifact_id in (application.backup_artifact_id, application.result_artifact_id, application.rollback_artifact_id) if artifact_id],
                    ],
                    context_hash=application.context_hash,
                    effective_stale=application.context_hash != current_context_hash,
                    summary=", ".join(application.changed_paths),
                    metadata={"rollback_available": application.rollback_available},
                    created_at=application.created_at,
                ),
            )

        for assignment in assignments:
            self._add_node(
                nodes,
                links,
                LineageNode(
                    id=assignment.id,
                    kind="agent_assignment",
                    status=assignment.status,
                    parent_ids=[],
                    context_hash=assignment.context_hash,
                    effective_stale=assignment.context_hash != current_context_hash,
                    summary=f"{assignment.role}:{assignment.capability}",
                    metadata={"owned_paths": assignment.owned_paths, "ownership_kind": assignment.ownership_kind},
                    created_at=assignment.created_at,
                ),
            )

        for conflict in conflicts:
            self._add_node(
                nodes,
                links,
                LineageNode(
                    id=conflict.id,
                    kind="agent_conflict",
                    status=conflict.status,
                    parent_ids=[conflict.assignment_id, conflict.conflicting_assignment_id],
                    summary=conflict.conflict_type,
                    metadata={"paths": conflict.paths},
                    created_at=conflict.created_at,
                ),
            )

        for delivery in git_deliveries:
            self._add_node(
                nodes,
                links,
                LineageNode(
                    id=delivery.id,
                    kind="git_delivery",
                    status=delivery.status,
                    parent_ids=[delivery.patch_application_id, delivery.patch_proposal_id],
                    context_hash=delivery.context_hash,
                    effective_stale=delivery.context_hash != current_context_hash,
                    summary=delivery.branch_name,
                    metadata={"commit_sha": delivery.commit_sha, "changed_paths": delivery.changed_paths},
                    created_at=delivery.created_at,
                ),
            )

        for check in local_checks:
            self._add_node(
                nodes,
                links,
                LineageNode(
                    id=check.id,
                    kind="local_check_run",
                    status=check.status,
                    parent_ids=[parent_id for parent_id in (check.patch_application_id, check.git_delivery_id, check.check_artifact_id) if parent_id],
                    context_hash=check.context_hash,
                    effective_stale=check.context_hash != current_context_hash,
                    summary=check.check_name,
                    metadata={"target_type": check.target_type},
                    created_at=check.created_at,
                ),
            )

        for rollback in git_rollbacks:
            self._add_node(
                nodes,
                links,
                LineageNode(
                    id=rollback.id,
                    kind="git_delivery_rollback",
                    status=rollback.status,
                    parent_ids=[rollback.git_delivery_id, *([rollback.rollback_artifact_id] if rollback.rollback_artifact_id else [])],
                    context_hash=rollback.context_hash,
                    effective_stale=rollback.context_hash != current_context_hash,
                    summary=rollback.branch_name,
                    metadata={"original_commit_sha": rollback.original_commit_sha, "revert_commit_sha": rollback.revert_commit_sha},
                    created_at=rollback.created_at,
                ),
            )

        return GovernedDeliveryLineageView(
            task_id=task.id,
            project_id=task.project_id,
            current_context_hash=current_context_hash,
            nodes=sorted(nodes, key=lambda node: (node.created_at is None, node.created_at, str(node.id))),
            links=links,
        )

    async def _current_context_hash(self, session: AsyncSession, task_id: UUID) -> str:
        context_snapshot = await self.task_context_service.get_task_context_snapshot(session, task_id)
        context_hash = calculate_context_snapshot_hash(context_snapshot)
        if context_hash is None:
            raise NotFoundError(f"task context snapshot not found for task: {task_id}")
        return context_hash

    async def _list_by_task(self, session: AsyncSession, model, task_id: UUID):
        result = await session.execute(select(model).where(model.task_id == task_id))
        return result.scalars().all()

    async def _list_logs_for_attempts(self, session: AsyncSession, attempt_ids: set[UUID]):
        if not attempt_ids:
            return []
        result = await session.execute(select(ExecutionLog))
        return [log for log in result.scalars().all() if log.execution_attempt_id in attempt_ids]

    def _add_node(self, nodes: list[LineageNode], links: list[dict], node: LineageNode) -> None:
        nodes.append(node)
        for parent_id in node.parent_ids:
            links.append({"from_id": str(parent_id), "to_id": str(node.id), "relationship": f"parent_of:{node.kind}"})
