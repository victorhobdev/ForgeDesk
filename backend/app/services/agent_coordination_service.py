from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError, ValidationError
from app.models.change_control import AgentAssignment, AgentConflict
from app.models.project import Project
from app.models.task import Task
from app.services.patch_diff_service import ProjectPathGuard
from app.services.task_context_service import TaskContextService, calculate_context_snapshot_hash


AGENT_COORDINATION_POLICY_VERSION = "agent-coordination-policy-v1"
AGENT_ROLE_CAPABILITIES = {
    "coordinator_agent": {"coordinate"},
    "diagnostic_agent": {"diagnose"},
    "provider_runtime_agent": {"structured_review"},
    "reviewer_agent": {"review"},
}


@dataclass(frozen=True)
class AgentAssignmentView:
    assignment: AgentAssignment
    conflicts: list[AgentConflict]
    current_context_hash: str
    effective_stale: bool


class AgentCoordinationService:
    def __init__(
        self,
        *,
        task_context_service: TaskContextService | None = None,
        path_guard: ProjectPathGuard | None = None,
    ):
        self.task_context_service = task_context_service or TaskContextService()
        self.path_guard = path_guard or ProjectPathGuard()

    async def create_assignment(
        self,
        session: AsyncSession,
        task_id: UUID,
        *,
        role: str,
        capability: str,
        ownership_kind: str,
        owned_paths: list[str] | None = None,
        task_block_ids: list[str] | None = None,
        depends_on: list[str] | None = None,
        source_metadata: dict | None = None,
    ) -> AgentAssignmentView:
        self._validate_role_capability(role, capability)
        if ownership_kind not in {"path", "task_block", "capability"}:
            raise ValidationError("ownership_kind is not allowed.")
        task = await self._get_task(session, task_id)
        project = await self._get_project(session, task.project_id)
        normalized_paths = self._normalize_owned_paths(project, owned_paths or [])
        context_hash = await self._current_context_hash(session, task_id)
        existing_assignments = await self._list_assignments(session, task_id)
        conflicting_assignments = self._find_conflicts(
            ownership_kind=ownership_kind,
            owned_paths=normalized_paths,
            task_block_ids=task_block_ids or [],
            capability=capability,
            existing_assignments=existing_assignments,
            current_context_hash=context_hash,
        )

        status = "conflict" if conflicting_assignments else "assigned"
        assignment = AgentAssignment(
            task_id=task.id,
            project_id=task.project_id,
            context_hash=context_hash,
            role=role,
            capability=capability,
            ownership_kind=ownership_kind,
            owned_paths=normalized_paths,
            task_block_ids=task_block_ids or [],
            depends_on=depends_on or [],
            status=status,
            assignment_metadata={
                "policy_version": AGENT_COORDINATION_POLICY_VERSION,
                "role_policy": "runtime-alpha-agent-role-capabilities-v1",
                "source_metadata_present": source_metadata is not None,
                "sequential_only": True,
                "distributed_execution": False,
                "uses_scheduler": False,
                "uses_worker": False,
                "uses_queue": False,
                "uses_git": False,
                "applies_patch": False,
                "decision_lineage": {
                    "current_context_hash": context_hash,
                    "depends_on": depends_on or [],
                    "ownership_kind": ownership_kind,
                    "requested_capability": capability,
                    "conflict_count": len(conflicting_assignments),
                },
            },
        )
        session.add(assignment)
        await session.flush()

        conflicts = []
        for conflicting_assignment, conflict_keys, conflict_type in conflicting_assignments:
            conflict = AgentConflict(
                task_id=task.id,
                project_id=task.project_id,
                assignment_id=assignment.id,
                conflicting_assignment_id=conflicting_assignment.id,
                conflict_type=conflict_type,
                paths=conflict_keys,
                status="open",
                resolution_metadata={
                    "policy_version": AGENT_COORDINATION_POLICY_VERSION,
                    "blocked_assignment_role": role,
                    "existing_assignment_role": conflicting_assignment.role,
                    "conflict_keys": conflict_keys,
                    "decision_lineage": {
                        "blocked_assignment_context_hash": context_hash,
                        "existing_assignment_context_hash": conflicting_assignment.context_hash,
                        "blocked_assignment_depends_on": depends_on or [],
                    },
                },
            )
            session.add(conflict)
            conflicts.append(conflict)

        await session.commit()
        await session.refresh(assignment)
        for conflict in conflicts:
            await session.refresh(conflict)
        return AgentAssignmentView(
            assignment=assignment,
            conflicts=conflicts,
            current_context_hash=context_hash,
            effective_stale=False,
        )

    async def list_assignments(self, session: AsyncSession, task_id: UUID) -> list[AgentAssignmentView]:
        assignments = await self._list_assignments(session, task_id)
        current_context_hash = await self._current_context_hash(session, task_id)
        views = []
        for assignment in assignments:
            views.append(
                AgentAssignmentView(
                    assignment=assignment,
                    conflicts=await self._list_conflicts_for_assignment(session, assignment.id),
                    current_context_hash=current_context_hash,
                    effective_stale=assignment.context_hash != current_context_hash,
                )
            )
        return views

    async def get_conflict(self, session: AsyncSession, conflict_id: UUID) -> AgentConflict:
        conflict = await session.get(AgentConflict, conflict_id)
        if conflict is None:
            raise NotFoundError(f"agent conflict not found: {conflict_id}")
        return conflict

    async def resolve_conflict(
        self,
        session: AsyncSession,
        conflict_id: UUID,
        *,
        resolution_note: str,
    ) -> AgentConflict:
        conflict = await self.get_conflict(session, conflict_id)
        conflict.status = "resolved"
        conflict.updated_at = datetime.now(timezone.utc)
        metadata = dict(conflict.resolution_metadata or {})
        metadata["resolution_note"] = resolution_note
        conflict.resolution_metadata = metadata
        await session.commit()
        await session.refresh(conflict)
        return conflict

    async def _current_context_hash(self, session: AsyncSession, task_id: UUID) -> str:
        context_snapshot = await self.task_context_service.get_task_context_snapshot(session, task_id)
        context_hash = calculate_context_snapshot_hash(context_snapshot)
        if context_hash is None:
            raise NotFoundError(f"task context snapshot not found for task: {task_id}")
        return context_hash

    def _validate_role_capability(self, role: str, capability: str) -> None:
        allowed_capabilities = AGENT_ROLE_CAPABILITIES.get(role)
        if allowed_capabilities is None:
            raise ValidationError("agent role is not allowed.")
        if capability not in allowed_capabilities:
            raise ValidationError("agent capability is not allowed for role.")

    async def _get_task(self, session: AsyncSession, task_id: UUID) -> Task:
        task = await session.get(Task, task_id)
        if task is None:
            raise NotFoundError(f"task not found: {task_id}")
        return task

    async def _get_project(self, session: AsyncSession, project_id: UUID) -> Project:
        project = await session.get(Project, project_id)
        if project is None:
            raise NotFoundError(f"project not found: {project_id}")
        return project

    async def _list_assignments(self, session: AsyncSession, task_id: UUID) -> list[AgentAssignment]:
        result = await session.execute(select(AgentAssignment).where(AgentAssignment.task_id == task_id))
        assignments = result.scalars().all()
        return sorted(assignments, key=lambda assignment: (assignment.created_at, str(assignment.id)))

    async def _list_conflicts_for_assignment(
        self,
        session: AsyncSession,
        assignment_id: UUID,
    ) -> list[AgentConflict]:
        result = await session.execute(select(AgentConflict).where(AgentConflict.assignment_id == assignment_id))
        conflicts = result.scalars().all()
        return sorted(conflicts, key=lambda conflict: (conflict.created_at, str(conflict.id)))

    def _normalize_owned_paths(self, project: Project, paths: list[str]) -> list[str]:
        normalized = []
        for path in paths:
            self.path_guard.resolve_project_path(project.host_path, path)
            normalized.append(self.path_guard.validate_relative_path(path).as_posix())
        return sorted(set(normalized))

    def _find_conflicts(
        self,
        *,
        ownership_kind: str,
        owned_paths: list[str],
        task_block_ids: list[str],
        capability: str,
        existing_assignments: list[AgentAssignment],
        current_context_hash: str,
    ) -> list[tuple[AgentAssignment, list[str], str]]:
        conflicts = []
        for assignment in existing_assignments:
            if assignment.context_hash != current_context_hash:
                continue
            if assignment.status not in {"assigned", "completed"}:
                continue
            conflict = self._assignment_conflict(
                ownership_kind=ownership_kind,
                owned_paths=owned_paths,
                task_block_ids=task_block_ids,
                capability=capability,
                existing_assignment=assignment,
            )
            if conflict is not None:
                conflicts.append((assignment, conflict[0], conflict[1]))
        return conflicts

    def _assignment_conflict(
        self,
        *,
        ownership_kind: str,
        owned_paths: list[str],
        task_block_ids: list[str],
        capability: str,
        existing_assignment: AgentAssignment,
    ) -> tuple[list[str], str] | None:
        if ownership_kind == "path" and owned_paths and existing_assignment.ownership_kind == "path":
            requested = set(owned_paths)
            existing_paths = set(existing_assignment.owned_paths or [])
            overlap = sorted(
                requested_path
                for requested_path in requested
                if any(self._paths_overlap(requested_path, existing_path) for existing_path in existing_paths)
            )
            if overlap:
                return overlap, "path_ownership_overlap"
        if ownership_kind == "task_block" and existing_assignment.ownership_kind == "task_block":
            overlap = sorted(set(task_block_ids).intersection(existing_assignment.task_block_ids or []))
            if overlap:
                return [f"task_block:{task_block_id}" for task_block_id in overlap], "task_block_ownership_overlap"
        if ownership_kind == "capability" and existing_assignment.ownership_kind == "capability":
            if capability == existing_assignment.capability:
                return [f"capability:{capability}"], "capability_ownership_overlap"
        return None

    def _paths_overlap(self, left: str, right: str) -> bool:
        return left == right or left.startswith(f"{right}/") or right.startswith(f"{left}/")
