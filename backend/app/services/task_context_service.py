from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models.briefing import Briefing
from app.models.gate_decision import GateDecision
from app.models.gate_state import GateState
from app.models.project import Project
from app.models.task import Task
from app.models.task_block import TaskBlock
from app.models.task_execution_plan import TaskExecutionPlan


GATE_NAMES = ("qualification", "briefing", "risk", "decomposition", "execution_strategy")


def calculate_context_snapshot_hash(context_snapshot: dict[str, Any] | None) -> str | None:
    if context_snapshot is None:
        return None

    canonical_json = json.dumps(
        context_snapshot,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class TaskContextData:
    project: Project
    task: Task
    briefing: Briefing | None
    active_gates: dict[str, GateDecision | None]
    superseded_gates_summary: dict[str, int]
    task_blocks: list[TaskBlock]
    execution_plan: TaskExecutionPlan | None
    readiness: dict[str, bool]
    execution_readiness: dict[str, Any]


class TaskContextService:
    async def get_task_context(self, session: AsyncSession, task_id: UUID) -> TaskContextData:
        task = await session.get(Task, task_id)
        if task is None:
            raise NotFoundError(f"task not found: {task_id}")

        project = await session.get(Project, task.project_id)
        if project is None:
            raise NotFoundError(f"project not found: {task.project_id}")

        briefing = await self._get_optional_briefing(session, task_id)
        task_blocks = await self._list_task_blocks(session, task_id)
        execution_plan = await self._get_optional_execution_plan(session, task_id)
        gate_decisions = await self._list_gate_decisions(session, task_id)
        gate_states = await self._list_gate_states(session, task_id)

        fallback_active_gates = {gate: None for gate in GATE_NAMES}
        superseded_gates_summary = {gate: 0 for gate in GATE_NAMES}
        for gate_decision in gate_decisions:
            if gate_decision.gate not in fallback_active_gates:
                continue

            if gate_decision.status == "active":
                fallback_active_gates[gate_decision.gate] = gate_decision
                continue

            if gate_decision.status == "superseded":
                superseded_gates_summary[gate_decision.gate] += 1

        active_gates = self._active_gates_from_gate_states(
            gate_states,
            gate_decisions,
            fallback_active_gates,
        )

        readiness = {
            "has_briefing": briefing is not None,
            "has_active_briefing_continue": self._has_active_continue(active_gates["briefing"]),
            "has_task_blocks": bool(task_blocks),
            "has_active_decomposition_continue": self._has_active_continue(active_gates["decomposition"]),
            "has_execution_plan": execution_plan is not None,
            "has_active_execution_strategy_continue": self._has_active_continue(
                active_gates["execution_strategy"]
            ),
        }
        execution_readiness = self._calculate_execution_readiness(
            active_gates,
            execution_plan,
            readiness,
        )

        return TaskContextData(
            project=project,
            task=task,
            briefing=briefing,
            active_gates=active_gates,
            superseded_gates_summary=superseded_gates_summary,
            task_blocks=task_blocks,
            execution_plan=execution_plan,
            readiness=readiness,
            execution_readiness=execution_readiness,
        )

    async def get_task_context_snapshot(self, session: AsyncSession, task_id: UUID) -> dict[str, Any]:
        context = await self.get_task_context(session, task_id)
        return self.serialize_context(context)

    def serialize_context(self, context: TaskContextData) -> dict[str, Any]:
        return self._serialize_context(context)

    async def _get_optional_briefing(self, session: AsyncSession, task_id: UUID) -> Briefing | None:
        result = await session.execute(select(Briefing).where(Briefing.task_id == task_id))
        briefings = result.scalars().all()
        return briefings[0] if briefings else None

    async def _list_task_blocks(self, session: AsyncSession, task_id: UUID) -> list[TaskBlock]:
        result = await session.execute(
            select(TaskBlock)
            .where(TaskBlock.task_id == task_id)
            .order_by(TaskBlock.order_index.asc(), TaskBlock.created_at.asc(), TaskBlock.id.asc())
        )
        task_blocks = result.scalars().all()
        return sorted(
            task_blocks,
            key=lambda task_block: (
                task_block.order_index,
                task_block.created_at,
                str(task_block.id),
            ),
        )

    async def _get_optional_execution_plan(
        self,
        session: AsyncSession,
        task_id: UUID,
    ) -> TaskExecutionPlan | None:
        result = await session.execute(
            select(TaskExecutionPlan).where(TaskExecutionPlan.task_id == task_id)
        )
        execution_plans = result.scalars().all()
        return execution_plans[0] if execution_plans else None

    async def _list_gate_decisions(self, session: AsyncSession, task_id: UUID) -> list[GateDecision]:
        result = await session.execute(
            select(GateDecision)
            .where(GateDecision.task_id == task_id)
            .order_by(GateDecision.created_at.asc(), GateDecision.id.asc())
        )
        gate_decisions = result.scalars().all()
        return sorted(
            gate_decisions,
            key=lambda gate_decision: (
                gate_decision.created_at,
                str(gate_decision.id),
            ),
        )

    async def _list_gate_states(self, session: AsyncSession, task_id: UUID) -> list[GateState]:
        result = await session.execute(
            select(GateState)
            .where(GateState.task_id == task_id)
            .order_by(GateState.created_at.asc(), GateState.id.asc())
        )
        gate_states = result.scalars().all()
        return sorted(
            gate_states,
            key=lambda gate_state: (
                gate_state.created_at,
                str(gate_state.id),
            ),
        )

    def _active_gates_from_gate_states(
        self,
        gate_states: list[GateState],
        gate_decisions: list[GateDecision],
        fallback_active_gates: dict[str, GateDecision | None],
    ) -> dict[str, GateDecision | None]:
        gate_state_by_gate = {gate_state.gate: gate_state for gate_state in gate_states}
        gate_decision_by_id = {gate_decision.id: gate_decision for gate_decision in gate_decisions}
        active_gates = {gate: None for gate in GATE_NAMES}

        for gate in GATE_NAMES:
            gate_state = gate_state_by_gate.get(gate)
            if gate_state is None:
                active_gates[gate] = fallback_active_gates[gate]
                continue

            if gate_state.state != "active" or gate_state.current_decision_id is None:
                continue

            gate_decision = gate_decision_by_id.get(gate_state.current_decision_id)
            if gate_decision is not None and gate_decision.status == "active":
                active_gates[gate] = gate_decision

        return active_gates

    def _has_active_continue(self, gate_decision: GateDecision | None) -> bool:
        return gate_decision is not None and gate_decision.decision == "continue"

    def _calculate_execution_readiness(
        self,
        active_gates: dict[str, GateDecision | None],
        execution_plan: TaskExecutionPlan | None,
        readiness: dict[str, bool],
    ) -> dict[str, Any]:
        missing_requirements: list[str] = []
        blocking_reasons: list[str] = []

        required_gate_checks = {
            "briefing_gate": readiness["has_active_briefing_continue"],
            "decomposition_gate": readiness["has_active_decomposition_continue"],
            "execution_strategy_gate": readiness["has_active_execution_strategy_continue"],
            "risk_gate": self._has_active_continue(active_gates["risk"]),
        }
        if execution_plan is None:
            missing_requirements.append("execution_plan")

        for requirement, is_present in required_gate_checks.items():
            if not is_present:
                missing_requirements.append(requirement)

        requires_human_approval = bool(
            execution_plan is not None and execution_plan.human_approval_required
        )
        for gate, gate_decision in active_gates.items():
            if gate_decision is None:
                continue
            if gate_decision.decision == "blocked":
                blocking_reasons.append(f"{gate} gate is blocked")
            if gate_decision.decision == "needs_human":
                requires_human_approval = True
                blocking_reasons.append(f"{gate} gate needs human review")
            if gate_decision.decision == "ask_user":
                blocking_reasons.append(f"{gate} gate is asking the user")

        has_required_gates = all(required_gate_checks.values())
        is_candidate = (
            has_required_gates
            and execution_plan is not None
            and not missing_requirements
            and not blocking_reasons
            and not requires_human_approval
        )

        return {
            "is_candidate": is_candidate,
            "missing_requirements": missing_requirements,
            "blocking_reasons": blocking_reasons,
            "requires_human_approval": requires_human_approval,
            "has_required_gates": has_required_gates,
            "has_policy_clearance": False,
        }

    def _serialize_context(self, context: TaskContextData) -> dict[str, Any]:
        return {
            "project": self._serialize_project(context.project),
            "task": self._serialize_task(context.task),
            "briefing": self._serialize_briefing(context.briefing),
            "active_gates": {
                gate: self._serialize_gate_decision(context.active_gates[gate])
                for gate in GATE_NAMES
            },
            "superseded_gates_summary": dict(context.superseded_gates_summary),
            "task_blocks": [
                self._serialize_task_block(task_block)
                for task_block in context.task_blocks
            ],
            "execution_plan": self._serialize_execution_plan(context.execution_plan),
            "readiness": dict(context.readiness),
            "execution_readiness": dict(context.execution_readiness),
        }

    def _serialize_project(self, project: Project) -> dict[str, Any]:
        return {
            "id": str(project.id),
            "name": project.name,
            "host_path": project.host_path,
            "container_path": project.container_path,
            "description": project.description,
        }

    def _serialize_task(self, task: Task) -> dict[str, Any]:
        return {
            "id": str(task.id),
            "project_id": str(task.project_id),
            "title": task.title,
            "original_request": task.original_request,
            "status": task.status,
            "created_at": self._serialize_datetime(task.created_at),
            "updated_at": self._serialize_datetime(task.updated_at),
            "closed_at": self._serialize_datetime(task.closed_at),
        }

    def _serialize_briefing(self, briefing: Briefing | None) -> dict[str, Any] | None:
        if briefing is None:
            return None

        return {
            "id": str(briefing.id),
            "task_id": str(briefing.task_id),
            "objective": briefing.objective,
            "included_scope": briefing.included_scope,
            "excluded_scope": briefing.excluded_scope,
            "affected_users": briefing.affected_users,
            "expected_flow": briefing.expected_flow,
            "rules_and_exceptions": briefing.rules_and_exceptions,
            "integrations": briefing.integrations,
            "acceptance_criteria": briefing.acceptance_criteria,
            "open_questions": briefing.open_questions,
            "assumptions": briefing.assumptions,
            "risks": briefing.risks,
            "status": briefing.status,
            "revision": briefing.revision,
            "created_at": self._serialize_datetime(briefing.created_at),
            "updated_at": self._serialize_datetime(briefing.updated_at),
        }

    def _serialize_gate_decision(self, gate_decision: GateDecision | None) -> dict[str, Any] | None:
        if gate_decision is None:
            return None

        return {
            "id": str(gate_decision.id),
            "task_id": str(gate_decision.task_id),
            "gate": gate_decision.gate,
            "decision": gate_decision.decision,
            "reason": gate_decision.reason,
            "questions": gate_decision.questions,
            "evidence": gate_decision.evidence,
            "status": gate_decision.status,
            "superseded_at": self._serialize_datetime(gate_decision.superseded_at),
            "superseded_reason": gate_decision.superseded_reason,
            "created_at": self._serialize_datetime(gate_decision.created_at),
        }

    def _serialize_task_block(self, task_block: TaskBlock) -> dict[str, Any]:
        return {
            "id": str(task_block.id),
            "task_id": str(task_block.task_id),
            "title": task_block.title,
            "description": task_block.description,
            "area": task_block.area,
            "order_index": task_block.order_index,
            "depends_on": task_block.depends_on,
            "acceptance_criteria": task_block.acceptance_criteria,
            "status": task_block.status,
            "revision": task_block.revision,
            "created_at": self._serialize_datetime(task_block.created_at),
            "updated_at": self._serialize_datetime(task_block.updated_at),
        }

    def _serialize_execution_plan(
        self,
        execution_plan: TaskExecutionPlan | None,
    ) -> dict[str, Any] | None:
        if execution_plan is None:
            return None

        return {
            "id": str(execution_plan.id),
            "task_id": str(execution_plan.task_id),
            "strategy_summary": execution_plan.strategy_summary,
            "required_agent_roles": execution_plan.required_agent_roles,
            "block_order": execution_plan.block_order,
            "risk_notes": execution_plan.risk_notes,
            "human_approval_required": execution_plan.human_approval_required,
            "status": execution_plan.status,
            "revision": execution_plan.revision,
            "created_at": self._serialize_datetime(execution_plan.created_at),
            "updated_at": self._serialize_datetime(execution_plan.updated_at),
        }

    def _serialize_datetime(self, value: datetime | None) -> str | None:
        return value.isoformat() if value is not None else None
