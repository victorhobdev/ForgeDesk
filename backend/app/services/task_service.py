import hashlib
import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.models.briefing import Briefing
from app.models.gate_decision import GateDecision
from app.models.gate_state import GateState
from app.models.idempotency_record import IdempotencyRecord
from app.models.project import Project
from app.models.task import Task
from app.models.task_block import TaskBlock
from app.models.task_event import TaskEvent
from app.models.task_execution_plan import TaskExecutionPlan
from app.schemas.task import (
    CreateBriefingRequest,
    CreateGateDecisionRequest,
    CreateTaskBlockRequest,
    CreateTaskExecutionPlanRequest,
    CreateTaskRequest,
)
from app.services.gate_decision_factory import (
    BRIEFING_VALIDATION_SOURCE_NAME,
    DECOMPOSITION_VALIDATION_SOURCE_NAME,
    EXECUTION_STRATEGY_VALIDATION_SOURCE_NAME,
    GateDecisionFactory,
    RISK_VALIDATION_SOURCE_NAME,
)
from app.services.execution_intent_service import mark_execution_intent_records_stale
from app.services.task_context_service import TaskContextService

logger = logging.getLogger(__name__)


def _idempotency_key_hash(idempotency_key: str) -> str:
    return hashlib.sha256(idempotency_key.encode("utf-8")).hexdigest()[:12]


GATE_3_BRIEFING_READY_REQUIRED_DETAIL = (
    "Task must have a validated briefing before Gate 3 decomposition."
)
GATE_3_ACTIVE_BRIEFING_GATE_REQUIRED_DETAIL = (
    "Task must have active briefing + continue before Gate 3 decomposition."
)
GATE_2_MANUAL_CONTINUE_DETAIL = (
    "Manual briefing continue gate decisions are not allowed; use briefing validation."
)
GATE_1_MANUAL_CONTINUE_DETAIL = (
    "Manual qualification continue gate decisions are not allowed; use task qualification."
)
GATE_RISK_MANUAL_CONTINUE_DETAIL = (
    "Manual risk continue gate decisions are not allowed; use risk validation."
)
BRIEFING_GATE_SUPERSEDED_REASON = "Briefing was updated after this gate decision."
BRIEFING_CASCADE_SUPERSEDED_REASONS = {
    "briefing": BRIEFING_GATE_SUPERSEDED_REASON,
    "risk": "Briefing was updated after this risk decision.",
    "decomposition": "Briefing was updated after this decomposition decision.",
    "execution_strategy": "Briefing was updated after this execution strategy decision.",
}
TASK_BLOCK_GATE_SUPERSEDED_REASONS = {
    "decomposition": "Task blocks were changed after this decomposition decision.",
    "execution_strategy": "Task blocks were changed after this execution strategy decision.",
}
EXECUTION_PLAN_GATE_SUPERSEDED_REASONS = {
    "risk": "Execution plan was changed after this risk decision.",
    "execution_strategy": "Execution plan was changed after this execution strategy decision.",
}
BRIEFING_RELEVANT_FIELDS = (
    "objective",
    "included_scope",
    "excluded_scope",
    "affected_users",
    "expected_flow",
    "rules_and_exceptions",
    "integrations",
    "acceptance_criteria",
    "open_questions",
    "assumptions",
    "risks",
    "status",
)
EXECUTION_PLAN_RELEVANT_FIELDS = (
    "strategy_summary",
    "required_agent_roles",
    "block_order",
    "risk_notes",
    "human_approval_required",
    "status",
)
GATE_3_MANUAL_DECISION_DETAIL = (
    "Manual decomposition gate decisions are not allowed; use decomposition validation."
)
GATE_4_BRIEFING_READY_REQUIRED_DETAIL = (
    "Task must have a validated briefing before Gate 4 execution strategy planning."
)
GATE_4_DECOMPOSITION_REQUIRED_DETAIL = (
    "Task must have decomposition + continue before execution strategy planning."
)
GATE_4_BLOCKS_REQUIRED_DETAIL = (
    "Task must have at least one complete planning block before execution strategy planning."
)
GATE_4_MANUAL_DECISION_DETAIL = (
    "Manual execution strategy gate decisions are not allowed; use execution strategy validation."
)


class TaskService:
    def __init__(
        self,
        task_context_service: TaskContextService | None = None,
        gate_decision_factory: GateDecisionFactory | None = None,
    ):
        self.task_context_service = task_context_service or TaskContextService()
        self.gate_decision_factory = gate_decision_factory or GateDecisionFactory()

    async def list_tasks(self, session: AsyncSession, project_id: UUID) -> list[Task]:
        await self._get_project(session, project_id)
        result = await session.execute(
            select(Task)
            .where(Task.project_id == project_id)
            .order_by(Task.created_at.asc(), Task.id.asc())
        )
        return list(result.scalars().all())

    async def get_task(self, session: AsyncSession, task_id: UUID) -> Task:
        task = await session.get(Task, task_id)
        if task is None:
            raise NotFoundError(f"task not found: {task_id}")
        return task

    async def _get_task_for_update(self, session: AsyncSession, task_id: UUID) -> Task:
        result = await session.execute(select(Task).where(Task.id == task_id).with_for_update())
        tasks = result.scalars().all()
        if not tasks:
            raise NotFoundError(f"task not found: {task_id}")
        return tasks[0]

    async def create_task(self, session: AsyncSession, project_id: UUID, data: CreateTaskRequest) -> Task:
        await self._get_project(session, project_id)
        task = Task(
            project_id=project_id,
            title=data.title,
            original_request=data.original_request,
            status="received",
        )

        session.add(task)
        await session.flush()
        self._add_task_event(
            session,
            task=task,
            event_type="task_created",
            message="Task created.",
            entity_type="task",
            entity_id=task.id,
            source_type="system",
            source_name="task_service.create_task",
        )
        await session.commit()
        await session.refresh(task)
        return task

    async def get_briefing(self, session: AsyncSession, task_id: UUID) -> Briefing:
        await self.get_task(session, task_id)
        result = await session.execute(select(Briefing).where(Briefing.task_id == task_id))
        briefing = result.scalars().all()
        if not briefing:
            raise NotFoundError(f"briefing not found for task: {task_id}")
        return briefing[0]

    async def create_briefing(self, session: AsyncSession, task_id: UUID, data: CreateBriefingRequest) -> Briefing:
        task = await self.get_task(session, task_id)
        briefing = Briefing(
            task_id=task_id,
            objective=data.objective,
            included_scope=data.included_scope,
            excluded_scope=data.excluded_scope,
            affected_users=data.affected_users,
            expected_flow=data.expected_flow,
            rules_and_exceptions=data.rules_and_exceptions,
            integrations=data.integrations,
            acceptance_criteria=data.acceptance_criteria,
            open_questions=data.open_questions,
            assumptions=data.assumptions,
            risks=data.risks,
            status=data.status,
            revision=1,
        )

        session.add(briefing)
        try:
            await session.flush()
            self._add_task_event(
                session,
                task=task,
                event_type="briefing_created",
                message="Briefing created.",
                entity_type="briefing",
                entity_id=briefing.id,
                metadata={"artifact_revision": briefing.revision},
                source_type="system",
                source_name="task_service.create_briefing",
            )
            await mark_execution_intent_records_stale(session, task_id)
            await session.commit()
        except IntegrityError as exc:
            await session.rollback()
            raise ConflictError(f"briefing already exists for task: {task_id}") from exc

        await session.refresh(briefing)
        return briefing

    async def update_briefing(self, session: AsyncSession, task_id: UUID, data: CreateBriefingRequest) -> Briefing:
        task = await self.get_task(session, task_id)
        briefing = await self.get_briefing(session, task_id)
        has_relevant_changes = self._briefing_has_relevant_changes(briefing, data)
        old_revision = briefing.revision
        updated_at = datetime.now(timezone.utc)

        briefing.objective = data.objective
        briefing.included_scope = data.included_scope
        briefing.excluded_scope = data.excluded_scope
        briefing.affected_users = data.affected_users
        briefing.expected_flow = data.expected_flow
        briefing.rules_and_exceptions = data.rules_and_exceptions
        briefing.integrations = data.integrations
        briefing.acceptance_criteria = data.acceptance_criteria
        briefing.open_questions = data.open_questions
        briefing.assumptions = data.assumptions
        briefing.risks = data.risks
        briefing.status = data.status
        briefing.updated_at = updated_at

        if has_relevant_changes:
            briefing.revision = (briefing.revision or 1) + 1
            superseded_counts = await self._supersede_active_briefing_dependent_gate_decisions(
                session,
                task_id,
                updated_at,
            )
            if superseded_counts["briefing"] > 0 and task.status == "briefing_ready":
                task.status = "ready_for_briefing"
                task.updated_at = updated_at
                self._add_task_status_changed_event(
                    session,
                    task=task,
                    old_status="briefing_ready",
                    new_status=task.status,
                    source_name="task_service.update_briefing",
                    metadata={"reason": BRIEFING_GATE_SUPERSEDED_REASON},
                )
            self._add_task_event(
                session,
                task=task,
                event_type="briefing_updated",
                message="Briefing updated.",
                entity_type="briefing",
                entity_id=briefing.id,
                metadata={
                    "old_revision": old_revision,
                    "new_revision": briefing.revision,
                    "artifact_revision": briefing.revision,
                },
                source_type="system",
                source_name="task_service.update_briefing",
            )
            await mark_execution_intent_records_stale(session, task_id)

        await session.commit()
        await session.refresh(briefing)
        return briefing

    async def list_task_blocks(self, session: AsyncSession, task_id: UUID) -> list[TaskBlock]:
        await self.get_task(session, task_id)
        result = await session.execute(
            select(TaskBlock)
            .where(TaskBlock.task_id == task_id)
            .order_by(TaskBlock.order_index.asc(), TaskBlock.created_at.asc(), TaskBlock.id.asc())
        )
        return list(result.scalars().all())

    async def create_task_block(
        self,
        session: AsyncSession,
        task_id: UUID,
        data: CreateTaskBlockRequest,
    ) -> TaskBlock:
        task = await self.get_task(session, task_id)
        await self.ensure_decomposition_allowed(session, task)

        task_block = TaskBlock(
            task_id=task_id,
            title=data.title,
            description=data.description,
            area=data.area,
            order_index=data.order_index,
            depends_on=data.depends_on,
            acceptance_criteria=data.acceptance_criteria,
            status=data.status,
            revision=1,
        )

        session.add(task_block)
        await session.flush()
        self._add_task_event(
            session,
            task=task,
            event_type="task_block_created",
            message="TaskBlock created.",
            entity_type="task_block",
            entity_id=task_block.id,
            metadata={"artifact_revision": task_block.revision},
            source_type="system",
            source_name="task_service.create_task_block",
        )
        await self._supersede_active_task_block_dependent_gate_decisions(
            session,
            task_id,
            datetime.now(timezone.utc),
        )
        await mark_execution_intent_records_stale(session, task_id)
        await session.commit()
        await session.refresh(task_block)
        return task_block

    async def get_execution_plan(self, session: AsyncSession, task_id: UUID) -> TaskExecutionPlan:
        await self.get_task(session, task_id)
        result = await session.execute(select(TaskExecutionPlan).where(TaskExecutionPlan.task_id == task_id))
        execution_plans = result.scalars().all()
        if not execution_plans:
            raise NotFoundError(f"execution strategy plan not found for task: {task_id}")
        return execution_plans[0]

    async def create_execution_plan(
        self,
        session: AsyncSession,
        task_id: UUID,
        data: CreateTaskExecutionPlanRequest,
    ) -> TaskExecutionPlan:
        task = await self.get_task(session, task_id)
        await self.ensure_execution_strategy_allowed(session, task)

        execution_plan = TaskExecutionPlan(
            task_id=task_id,
            strategy_summary=data.strategy_summary,
            required_agent_roles=data.required_agent_roles,
            block_order=data.block_order,
            risk_notes=data.risk_notes,
            human_approval_required=data.human_approval_required,
            status=data.status,
            revision=1,
        )

        session.add(execution_plan)
        try:
            await session.flush()
            self._add_task_event(
                session,
                task=task,
                event_type="execution_plan_created",
                message="Execution plan created.",
                entity_type="task_execution_plan",
                entity_id=execution_plan.id,
                metadata={"artifact_revision": execution_plan.revision},
                source_type="system",
                source_name="task_service.create_execution_plan",
            )
            await self._supersede_active_execution_plan_dependent_gate_decisions(
                session,
                task_id,
                datetime.now(timezone.utc),
            )
            await mark_execution_intent_records_stale(session, task_id)
            await session.commit()
        except IntegrityError as exc:
            await session.rollback()
            raise ConflictError(f"execution strategy plan already exists for task: {task_id}") from exc
        except Exception:
            await session.rollback()
            raise

        await session.refresh(execution_plan)
        return execution_plan

    async def update_execution_plan(
        self,
        session: AsyncSession,
        task_id: UUID,
        data: CreateTaskExecutionPlanRequest,
    ) -> TaskExecutionPlan:
        task = await self.get_task(session, task_id)
        await self.ensure_execution_strategy_allowed(session, task)
        execution_plan = await self.get_execution_plan(session, task_id)
        has_relevant_changes = self._execution_plan_has_relevant_changes(execution_plan, data)
        old_revision = execution_plan.revision
        execution_plan.strategy_summary = data.strategy_summary
        execution_plan.required_agent_roles = data.required_agent_roles
        execution_plan.block_order = data.block_order
        execution_plan.risk_notes = data.risk_notes
        execution_plan.human_approval_required = data.human_approval_required
        execution_plan.status = data.status
        updated_at = datetime.now(timezone.utc)
        execution_plan.updated_at = updated_at
        if has_relevant_changes:
            execution_plan.revision = (execution_plan.revision or 1) + 1
            await self._supersede_active_execution_plan_dependent_gate_decisions(
                session,
                task_id,
                updated_at,
            )
            self._add_task_event(
                session,
                task=task,
                event_type="execution_plan_updated",
                message="Execution plan updated.",
                entity_type="task_execution_plan",
                entity_id=execution_plan.id,
                metadata={
                    "old_revision": old_revision,
                    "new_revision": execution_plan.revision,
                    "artifact_revision": execution_plan.revision,
                },
                source_type="system",
                source_name="task_service.update_execution_plan",
            )
            await mark_execution_intent_records_stale(session, task_id)

        await session.commit()
        await session.refresh(execution_plan)
        return execution_plan

    async def list_gate_decisions(self, session: AsyncSession, task_id: UUID) -> list[GateDecision]:
        await self.get_task(session, task_id)
        result = await session.execute(
            select(GateDecision)
            .where(GateDecision.task_id == task_id)
            .order_by(GateDecision.created_at.asc(), GateDecision.id.asc())
        )
        return list(result.scalars().all())

    async def list_task_events(self, session: AsyncSession, task_id: UUID) -> list[TaskEvent]:
        await self.get_task(session, task_id)
        result = await session.execute(
            select(TaskEvent)
            .where(TaskEvent.task_id == task_id)
            .order_by(TaskEvent.created_at.asc(), TaskEvent.id.asc())
        )
        task_events = result.scalars().all()
        return sorted(
            task_events,
            key=lambda task_event: (
                task_event.created_at,
                str(task_event.id),
            ),
        )

    async def get_idempotent_gate_decision(
        self,
        session: AsyncSession,
        task_id: UUID,
        *,
        operation: str,
        idempotency_key: str | None,
        request_hash: str | None,
    ) -> GateDecision | None:
        if idempotency_key is None:
            return None

        await self.get_task(session, task_id)
        return await self._get_existing_idempotent_gate_decision(
            session,
            task_id,
            operation=operation,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
        )

    async def create_gate_decision(
        self,
        session: AsyncSession,
        task_id: UUID,
        data: CreateGateDecisionRequest,
        *,
        idempotency_key: str | None = None,
        operation: str = "manual_gate_decision",
        request_hash: str | None = None,
    ) -> GateDecision:
        task = await self._get_task_for_update(session, task_id)
        existing_gate_decision = await self._get_existing_idempotent_gate_decision(
            session,
            task_id,
            operation=operation,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
        )
        if existing_gate_decision is not None:
            return existing_gate_decision

        old_status = task.status
        self._validate_gate_decision(
            data,
            allow_qualification_continue=False,
            allow_risk_continue=False,
            allow_briefing_continue=False,
            allow_decomposition=False,
            allow_execution_strategy=False,
        )

        gate_decision = self.gate_decision_factory.create_manual(
            task_id=task_id,
            data=data,
        )
        self._apply_gate_decision_to_task(task, data)

        session.add(gate_decision)
        await session.flush()
        await self._activate_gate_state(session, task_id, gate_decision)
        self._add_gate_decision_created_event(session, task=task, gate_decision=gate_decision)
        self._add_task_status_changed_event_for_gate(
            session,
            task=task,
            old_status=old_status,
            gate_decision=gate_decision,
        )
        self._add_idempotency_record(
            session,
            task_id=task_id,
            operation=operation,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            gate_decision=gate_decision,
        )
        await session.commit()
        await session.refresh(gate_decision)
        return gate_decision

    async def create_provider_gate_decision(
        self,
        session: AsyncSession,
        task_id: UUID,
        data: CreateGateDecisionRequest,
        *,
        source_name: str,
        idempotency_key: str | None = None,
        operation: str = "qualify",
        request_hash: str | None = None,
    ) -> GateDecision:
        task = await self._get_task_for_update(session, task_id)
        existing_gate_decision = await self._get_existing_idempotent_gate_decision(
            session,
            task_id,
            operation=operation,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
        )
        if existing_gate_decision is not None:
            return existing_gate_decision

        old_status = task.status
        self._validate_gate_decision(
            data,
            allow_qualification_continue=True,
            allow_risk_continue=False,
            allow_briefing_continue=False,
            allow_decomposition=False,
            allow_execution_strategy=False,
        )

        gate_decision = self.gate_decision_factory.create_provider(
            task_id=task_id,
            data=data,
            source_name=source_name,
        )
        self._apply_gate_decision_to_task(task, data)

        session.add(gate_decision)
        await session.flush()
        await self._activate_gate_state(session, task_id, gate_decision)
        self._add_gate_decision_created_event(session, task=task, gate_decision=gate_decision)
        self._add_task_status_changed_event_for_gate(
            session,
            task=task,
            old_status=old_status,
            gate_decision=gate_decision,
        )
        self._add_idempotency_record(
            session,
            task_id=task_id,
            operation=operation,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            gate_decision=gate_decision,
        )
        await session.commit()
        await session.refresh(gate_decision)
        return gate_decision

    async def create_system_gate_decision(
        self,
        session: AsyncSession,
        task_id: UUID,
        data: CreateGateDecisionRequest,
        *,
        source_name: str,
        idempotency_key: str | None = None,
        operation: str = "qualify",
        request_hash: str | None = None,
    ) -> GateDecision:
        task = await self._get_task_for_update(session, task_id)
        existing_gate_decision = await self._get_existing_idempotent_gate_decision(
            session,
            task_id,
            operation=operation,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
        )
        if existing_gate_decision is not None:
            return existing_gate_decision

        old_status = task.status
        self._validate_gate_decision(
            data,
            allow_qualification_continue=True,
            allow_risk_continue=False,
            allow_briefing_continue=False,
            allow_decomposition=False,
            allow_execution_strategy=False,
        )

        gate_decision = self.gate_decision_factory.create_system(
            task_id=task_id,
            data=data,
            source_name=source_name,
        )
        self._apply_gate_decision_to_task(task, data)

        session.add(gate_decision)
        await session.flush()
        await self._activate_gate_state(session, task_id, gate_decision)
        self._add_gate_decision_created_event(session, task=task, gate_decision=gate_decision)
        self._add_task_status_changed_event_for_gate(
            session,
            task=task,
            old_status=old_status,
            gate_decision=gate_decision,
        )
        self._add_idempotency_record(
            session,
            task_id=task_id,
            operation=operation,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            gate_decision=gate_decision,
        )
        await session.commit()
        await session.refresh(gate_decision)
        return gate_decision

    async def create_internal_briefing_gate_decision(
        self,
        session: AsyncSession,
        task_id: UUID,
        data: CreateGateDecisionRequest,
        *,
        idempotency_key: str | None = None,
        operation: str = "briefing_validate",
        request_hash: str | None = None,
    ) -> GateDecision:
        task = await self._get_task_for_update(session, task_id)
        existing_gate_decision = await self._get_existing_idempotent_gate_decision(
            session,
            task_id,
            operation=operation,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
        )
        if existing_gate_decision is not None:
            return existing_gate_decision

        old_status = task.status
        self._validate_gate_decision(
            data,
            allow_qualification_continue=False,
            allow_risk_continue=False,
            allow_briefing_continue=True,
            allow_decomposition=False,
            allow_execution_strategy=False,
        )

        if data.gate != "briefing":
            raise ValidationError("internal briefing decision must use briefing gate.")

        context_snapshot = await self.task_context_service.get_task_context_snapshot(session, task_id)
        gate_decision = self.gate_decision_factory.create_internal_validator(
            task_id=task_id,
            data=data,
            context_snapshot=context_snapshot,
            source_name=BRIEFING_VALIDATION_SOURCE_NAME,
        )
        self._apply_gate_decision_to_task(task, data)

        session.add(gate_decision)
        await session.flush()
        await self._activate_gate_state(session, task_id, gate_decision)
        self._add_gate_decision_created_event(session, task=task, gate_decision=gate_decision)
        self._add_task_status_changed_event_for_gate(
            session,
            task=task,
            old_status=old_status,
            gate_decision=gate_decision,
        )
        self._add_idempotency_record(
            session,
            task_id=task_id,
            operation=operation,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            gate_decision=gate_decision,
        )
        await session.commit()
        await session.refresh(gate_decision)
        return gate_decision

    async def create_internal_risk_gate_decision(
        self,
        session: AsyncSession,
        task_id: UUID,
        data: CreateGateDecisionRequest,
        *,
        idempotency_key: str | None = None,
        operation: str = "risk_validate",
        request_hash: str | None = None,
    ) -> GateDecision:
        task = await self._get_task_for_update(session, task_id)
        existing_gate_decision = await self._get_existing_idempotent_gate_decision(
            session,
            task_id,
            operation=operation,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
        )
        if existing_gate_decision is not None:
            return existing_gate_decision

        old_status = task.status
        self._validate_gate_decision(
            data,
            allow_qualification_continue=False,
            allow_risk_continue=True,
            allow_briefing_continue=False,
            allow_decomposition=False,
            allow_execution_strategy=False,
        )

        if data.gate != "risk":
            raise ValidationError("internal risk decision must use risk gate.")

        context_snapshot = await self.task_context_service.get_task_context_snapshot(session, task_id)
        gate_decision = self.gate_decision_factory.create_internal_validator(
            task_id=task_id,
            data=data,
            context_snapshot=context_snapshot,
            source_name=RISK_VALIDATION_SOURCE_NAME,
        )
        self._apply_gate_decision_to_task(task, data)

        session.add(gate_decision)
        await session.flush()
        await self._activate_gate_state(session, task_id, gate_decision)
        self._add_gate_decision_created_event(session, task=task, gate_decision=gate_decision)
        self._add_task_status_changed_event_for_gate(
            session,
            task=task,
            old_status=old_status,
            gate_decision=gate_decision,
        )
        self._add_idempotency_record(
            session,
            task_id=task_id,
            operation=operation,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            gate_decision=gate_decision,
        )
        await session.commit()
        await session.refresh(gate_decision)
        return gate_decision

    async def create_internal_decomposition_gate_decision(
        self,
        session: AsyncSession,
        task_id: UUID,
        data: CreateGateDecisionRequest,
        *,
        idempotency_key: str | None = None,
        operation: str = "decomposition_validate",
        request_hash: str | None = None,
    ) -> GateDecision:
        task = await self._get_task_for_update(session, task_id)
        existing_gate_decision = await self._get_existing_idempotent_gate_decision(
            session,
            task_id,
            operation=operation,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
        )
        if existing_gate_decision is not None:
            return existing_gate_decision

        old_status = task.status
        await self.ensure_decomposition_allowed(session, task)
        self._validate_gate_decision(
            data,
            allow_qualification_continue=False,
            allow_risk_continue=False,
            allow_briefing_continue=False,
            allow_decomposition=True,
            allow_execution_strategy=False,
        )

        if data.gate != "decomposition":
            raise ValidationError("internal decomposition decision must use decomposition gate.")

        context_snapshot = await self.task_context_service.get_task_context_snapshot(session, task_id)
        gate_decision = self.gate_decision_factory.create_internal_validator(
            task_id=task_id,
            data=data,
            context_snapshot=context_snapshot,
            source_name=DECOMPOSITION_VALIDATION_SOURCE_NAME,
        )
        self._apply_gate_decision_to_task(task, data)

        session.add(gate_decision)
        await session.flush()
        await self._activate_gate_state(session, task_id, gate_decision)
        self._add_gate_decision_created_event(session, task=task, gate_decision=gate_decision)
        self._add_task_status_changed_event_for_gate(
            session,
            task=task,
            old_status=old_status,
            gate_decision=gate_decision,
        )
        self._add_idempotency_record(
            session,
            task_id=task_id,
            operation=operation,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            gate_decision=gate_decision,
        )
        await session.commit()
        await session.refresh(gate_decision)
        return gate_decision

    async def create_internal_execution_strategy_gate_decision(
        self,
        session: AsyncSession,
        task_id: UUID,
        data: CreateGateDecisionRequest,
        *,
        idempotency_key: str | None = None,
        operation: str = "execution_strategy_validate",
        request_hash: str | None = None,
    ) -> GateDecision:
        task = await self._get_task_for_update(session, task_id)
        existing_gate_decision = await self._get_existing_idempotent_gate_decision(
            session,
            task_id,
            operation=operation,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
        )
        if existing_gate_decision is not None:
            return existing_gate_decision

        old_status = task.status
        await self.ensure_execution_strategy_allowed(session, task)
        self._validate_gate_decision(
            data,
            allow_qualification_continue=False,
            allow_risk_continue=False,
            allow_briefing_continue=False,
            allow_decomposition=False,
            allow_execution_strategy=True,
        )

        if data.gate != "execution_strategy":
            raise ValidationError("internal execution strategy decision must use execution_strategy gate.")

        context_snapshot = await self.task_context_service.get_task_context_snapshot(session, task_id)
        gate_decision = self.gate_decision_factory.create_internal_validator(
            task_id=task_id,
            data=data,
            context_snapshot=context_snapshot,
            source_name=EXECUTION_STRATEGY_VALIDATION_SOURCE_NAME,
        )
        self._apply_gate_decision_to_task(task, data)

        session.add(gate_decision)
        await session.flush()
        await self._activate_gate_state(session, task_id, gate_decision)
        self._add_gate_decision_created_event(session, task=task, gate_decision=gate_decision)
        self._add_task_status_changed_event_for_gate(
            session,
            task=task,
            old_status=old_status,
            gate_decision=gate_decision,
        )
        self._add_idempotency_record(
            session,
            task_id=task_id,
            operation=operation,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            gate_decision=gate_decision,
        )
        await session.commit()
        await session.refresh(gate_decision)
        return gate_decision

    async def ensure_decomposition_allowed(self, session: AsyncSession, task: Task) -> None:
        if task.status != "briefing_ready":
            raise ValidationError(GATE_3_BRIEFING_READY_REQUIRED_DETAIL)

        has_active_briefing_continue = await self._has_current_gate_state_decision(
            session,
            task.id,
            gate="briefing",
            decision="continue",
        )
        if not has_active_briefing_continue:
            raise ValidationError(GATE_3_ACTIVE_BRIEFING_GATE_REQUIRED_DETAIL)

    async def ensure_execution_strategy_allowed(self, session: AsyncSession, task: Task) -> None:
        if task.status != "briefing_ready":
            raise ValidationError(GATE_4_BRIEFING_READY_REQUIRED_DETAIL)

        has_decomposition_continue = await self._has_current_gate_state_decision(
            session,
            task.id,
            gate="decomposition",
            decision="continue",
        )
        if not has_decomposition_continue:
            raise ValidationError(GATE_4_DECOMPOSITION_REQUIRED_DETAIL)

        task_blocks = await self.list_task_blocks(session, task.id)
        has_complete_planned_block = any(
            task_block.status == "planned"
            and task_block.title.strip()
            and task_block.description.strip()
            and task_block.acceptance_criteria.strip()
            for task_block in task_blocks
        )
        if not has_complete_planned_block:
            raise ValidationError(GATE_4_BLOCKS_REQUIRED_DETAIL)

    async def _get_project(self, session: AsyncSession, project_id: UUID) -> Project:
        project = await session.get(Project, project_id)
        if project is None:
            raise NotFoundError(f"project not found: {project_id}")
        return project

    async def _get_gate_state(
        self,
        session: AsyncSession,
        task_id: UUID,
        gate: str,
    ) -> GateState | None:
        result = await session.execute(
            select(GateState).where(
                GateState.task_id == task_id,
                GateState.gate == gate,
            )
        )
        gate_states = result.scalars().all()
        return gate_states[0] if gate_states else None

    async def _has_current_gate_state_decision(
        self,
        session: AsyncSession,
        task_id: UUID,
        *,
        gate: str,
        decision: str,
    ) -> bool:
        gate_state = await self._get_gate_state(session, task_id, gate)
        if (
            gate_state is None
            or gate_state.state != "active"
            or gate_state.current_decision_id is None
            or gate_state.current_decision != decision
        ):
            return False

        gate_decision = await session.get(GateDecision, gate_state.current_decision_id)
        return (
            gate_decision is not None
            and gate_decision.task_id == task_id
            and gate_decision.gate == gate
            and gate_decision.decision == decision
            and gate_decision.status == "active"
        )

    async def _activate_gate_state(
        self,
        session: AsyncSession,
        task_id: UUID,
        gate_decision: GateDecision,
    ) -> None:
        updated_at = datetime.now(timezone.utc)
        gate_state = await self._get_gate_state(session, task_id, gate_decision.gate)
        if gate_state is None:
            session.add(
                GateState(
                    task_id=task_id,
                    gate=gate_decision.gate,
                    current_decision_id=gate_decision.id,
                    current_decision=gate_decision.decision,
                    state="active",
                    updated_at=updated_at,
                )
            )
            await mark_execution_intent_records_stale(session, task_id)
            return

        gate_state.current_decision_id = gate_decision.id
        gate_state.current_decision = gate_decision.decision
        gate_state.state = "active"
        gate_state.updated_at = updated_at
        await mark_execution_intent_records_stale(session, task_id)

    async def _clear_gate_state(
        self,
        session: AsyncSession,
        task_id: UUID,
        gate: str,
        updated_at: datetime,
    ) -> None:
        gate_state = await self._get_gate_state(session, task_id, gate)
        if gate_state is None:
            session.add(
                GateState(
                    task_id=task_id,
                    gate=gate,
                    current_decision_id=None,
                    current_decision=None,
                    state="missing",
                    updated_at=updated_at,
                )
            )
            return

        gate_state.current_decision_id = None
        gate_state.current_decision = None
        gate_state.state = "missing"
        gate_state.updated_at = updated_at

    def _add_task_event(
        self,
        session: AsyncSession,
        *,
        task: Task,
        event_type: str,
        message: str,
        entity_type: str | None = None,
        entity_id: UUID | None = None,
        metadata: dict[str, Any] | None = None,
        source_type: str | None = None,
        source_name: str | None = None,
    ) -> None:
        session.add(
            TaskEvent(
                task_id=task.id,
                project_id=task.project_id,
                event_type=event_type,
                message=message,
                entity_type=entity_type,
                entity_id=entity_id,
                event_metadata=metadata,
                source_type=source_type,
                source_name=source_name,
            )
        )

    def _add_gate_decision_created_event(
        self,
        session: AsyncSession,
        *,
        task: Task,
        gate_decision: GateDecision,
    ) -> None:
        self._add_task_event(
            session,
            task=task,
            event_type="gate_decision_created",
            message="GateDecision created.",
            entity_type="gate_decision",
            entity_id=gate_decision.id,
            metadata={
                "gate": gate_decision.gate,
                "decision": gate_decision.decision,
                "decision_id": str(gate_decision.id),
            },
            source_type=gate_decision.source_type,
            source_name=gate_decision.source_name,
        )
        logger.info(
            "gate_decision_created task_id=%s gate=%s decision=%s decision_id=%s source_type=%s source_name=%s",
            task.id,
            gate_decision.gate,
            gate_decision.decision,
            gate_decision.id,
            gate_decision.source_type,
            gate_decision.source_name,
        )

    def _add_task_status_changed_event(
        self,
        session: AsyncSession,
        *,
        task: Task,
        old_status: str,
        new_status: str,
        source_name: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        if old_status == new_status:
            return

        event_metadata = {
            "old_status": old_status,
            "new_status": new_status,
        }
        if metadata is not None:
            event_metadata.update(metadata)

        self._add_task_event(
            session,
            task=task,
            event_type="task_status_changed",
            message="Task status changed.",
            entity_type="task",
            entity_id=task.id,
            metadata=event_metadata,
            source_type="system",
            source_name=source_name,
        )

    def _add_task_status_changed_event_for_gate(
        self,
        session: AsyncSession,
        *,
        task: Task,
        old_status: str,
        gate_decision: GateDecision,
    ) -> None:
        self._add_task_status_changed_event(
            session,
            task=task,
            old_status=old_status,
            new_status=task.status,
            source_name="task_service.apply_gate_decision",
            metadata={
                "gate": gate_decision.gate,
                "decision": gate_decision.decision,
                "decision_id": str(gate_decision.id),
            },
        )

    async def _get_existing_idempotent_gate_decision(
        self,
        session: AsyncSession,
        task_id: UUID,
        *,
        operation: str,
        idempotency_key: str | None,
        request_hash: str | None,
    ) -> GateDecision | None:
        if idempotency_key is None:
            return None

        result = await session.execute(
            select(IdempotencyRecord).where(
                IdempotencyRecord.task_id == task_id,
                IdempotencyRecord.operation == operation,
                IdempotencyRecord.key == idempotency_key,
            )
        )
        records = result.scalars().all()
        if not records:
            return None

        record = records[0]
        if record.request_hash != request_hash:
            logger.warning(
                "idempotency_conflict task_id=%s operation=%s key_hash=%s reason=request_hash_mismatch",
                task_id,
                operation,
                _idempotency_key_hash(idempotency_key),
            )
            raise ConflictError("idempotency key was already used with a different request payload.")

        if record.response_ref_type != "gate_decision" or record.response_ref_id is None:
            logger.warning(
                "idempotency_conflict task_id=%s operation=%s key_hash=%s reason=invalid_response_reference",
                task_id,
                operation,
                _idempotency_key_hash(idempotency_key),
            )
            raise ConflictError("idempotency record does not reference a replayable gate decision.")

        gate_decision = await session.get(GateDecision, record.response_ref_id)
        if gate_decision is None:
            logger.warning(
                "idempotency_conflict task_id=%s operation=%s key_hash=%s reason=missing_gate_decision",
                task_id,
                operation,
                _idempotency_key_hash(idempotency_key),
            )
            raise ConflictError("idempotency record references a missing gate decision.")

        if not await self._is_replayable_idempotent_gate_decision(session, task_id, gate_decision):
            logger.warning(
                "idempotency_conflict task_id=%s operation=%s key_hash=%s reason=stale_gate_decision gate=%s decision_id=%s",
                task_id,
                operation,
                _idempotency_key_hash(idempotency_key),
                gate_decision.gate,
                gate_decision.id,
            )
            raise ConflictError(
                "Idempotency key refers to a stale gate decision for the current task context."
            )

        return gate_decision

    async def _is_replayable_idempotent_gate_decision(
        self,
        session: AsyncSession,
        task_id: UUID,
        gate_decision: GateDecision,
    ) -> bool:
        if gate_decision.status != "active":
            return False

        gate_state = await self._get_gate_state(session, task_id, gate_decision.gate)
        if gate_state is None:
            return True

        return (
            gate_state.state == "active"
            and gate_state.current_decision_id == gate_decision.id
            and gate_state.current_decision == gate_decision.decision
        )

    def _add_idempotency_record(
        self,
        session: AsyncSession,
        *,
        task_id: UUID,
        operation: str,
        idempotency_key: str | None,
        request_hash: str | None,
        gate_decision: GateDecision,
    ) -> None:
        if idempotency_key is None:
            return

        session.add(
            IdempotencyRecord(
                task_id=task_id,
                key=idempotency_key,
                operation=operation,
                request_hash=request_hash,
                response_ref_type="gate_decision",
                response_ref_id=gate_decision.id,
            )
        )

    def _briefing_has_relevant_changes(self, briefing: Briefing, data: CreateBriefingRequest) -> bool:
        return any(getattr(briefing, field) != getattr(data, field) for field in BRIEFING_RELEVANT_FIELDS)

    def _execution_plan_has_relevant_changes(
        self,
        execution_plan: TaskExecutionPlan,
        data: CreateTaskExecutionPlanRequest,
    ) -> bool:
        return any(
            getattr(execution_plan, field) != getattr(data, field)
            for field in EXECUTION_PLAN_RELEVANT_FIELDS
        )

    async def _supersede_active_briefing_dependent_gate_decisions(
        self,
        session: AsyncSession,
        task_id: UUID,
        superseded_at: datetime,
    ) -> dict[str, int]:
        return await self._supersede_active_gate_decisions(
            session,
            task_id,
            BRIEFING_CASCADE_SUPERSEDED_REASONS,
            superseded_at,
        )

    async def _supersede_active_task_block_dependent_gate_decisions(
        self,
        session: AsyncSession,
        task_id: UUID,
        superseded_at: datetime,
    ) -> dict[str, int]:
        return await self._supersede_active_gate_decisions(
            session,
            task_id,
            TASK_BLOCK_GATE_SUPERSEDED_REASONS,
            superseded_at,
        )

    async def _supersede_active_execution_plan_dependent_gate_decisions(
        self,
        session: AsyncSession,
        task_id: UUID,
        superseded_at: datetime,
    ) -> dict[str, int]:
        return await self._supersede_active_gate_decisions(
            session,
            task_id,
            EXECUTION_PLAN_GATE_SUPERSEDED_REASONS,
            superseded_at,
        )

    async def _supersede_active_gate_decisions(
        self,
        session: AsyncSession,
        task_id: UUID,
        superseded_reasons: dict[str, str],
        superseded_at: datetime,
    ) -> dict[str, int]:
        task = await self.get_task(session, task_id)
        result = await session.execute(
            select(GateDecision).where(
                GateDecision.task_id == task_id,
                GateDecision.gate.in_(tuple(superseded_reasons)),
                GateDecision.status == "active",
            )
        )
        superseded_counts = {gate: 0 for gate in superseded_reasons}
        gate_decisions = result.scalars().all()
        for gate_decision in gate_decisions:
            gate_decision.status = "superseded"
            gate_decision.superseded_at = superseded_at
            gate_decision.superseded_reason = superseded_reasons[gate_decision.gate]
            superseded_counts[gate_decision.gate] += 1
            self._add_task_event(
                session,
                task=task,
                event_type="gate_decision_superseded",
                message="GateDecision superseded.",
                entity_type="gate_decision",
                entity_id=gate_decision.id,
                metadata={
                    "gate": gate_decision.gate,
                    "decision_id": str(gate_decision.id),
                    "superseded_reason": gate_decision.superseded_reason,
                },
                source_type="system",
                source_name="task_service.supersede_gate_decisions",
            )
        for gate, count in superseded_counts.items():
            if count > 0:
                await self._clear_gate_state(session, task_id, gate, superseded_at)
        if any(count > 0 for count in superseded_counts.values()):
            await mark_execution_intent_records_stale(session, task_id)
        return superseded_counts

    def _apply_gate_decision_to_task(self, task: Task, data: CreateGateDecisionRequest) -> None:
        task.updated_at = datetime.now(timezone.utc)

        if data.gate == "qualification" and data.decision == "continue":
            task.status = "ready_for_briefing"
            return

        if data.gate == "briefing" and data.decision == "continue":
            task.status = "briefing_ready"
            return

        if data.gate in {"decomposition", "execution_strategy"} and data.decision in {"continue", "ask_user"}:
            return

        if data.decision == "blocked":
            task.status = "blocked"
            task.closed_at = task.updated_at
            return

        if data.decision == "needs_human":
            task.status = "needs_human"
            return

        if data.decision == "ask_user":
            task.status = "qualifying"
            return

    def _validate_gate_decision(
        self,
        data: CreateGateDecisionRequest,
        *,
        allow_qualification_continue: bool,
        allow_risk_continue: bool,
        allow_briefing_continue: bool,
        allow_decomposition: bool,
        allow_execution_strategy: bool,
    ) -> None:
        has_reason = bool(data.reason.strip())
        has_questions = bool(data.questions.strip())
        has_evidence = bool(data.evidence.strip())

        if data.gate == "qualification" and data.decision == "continue" and not allow_qualification_continue:
            raise ValidationError(GATE_1_MANUAL_CONTINUE_DETAIL)

        if data.gate == "risk" and data.decision == "continue" and not allow_risk_continue:
            raise ValidationError(GATE_RISK_MANUAL_CONTINUE_DETAIL)

        if data.gate == "briefing" and data.decision == "continue" and not allow_briefing_continue:
            raise ValidationError(GATE_2_MANUAL_CONTINUE_DETAIL)

        if data.gate == "decomposition" and not allow_decomposition:
            raise ValidationError(GATE_3_MANUAL_DECISION_DETAIL)

        if data.gate == "execution_strategy" and not allow_execution_strategy:
            raise ValidationError(GATE_4_MANUAL_DECISION_DETAIL)

        if data.decision == "ask_user" and not has_questions:
            raise ValidationError("ask_user gate decision requires questions.")

        if data.decision == "blocked" and not has_reason:
            raise ValidationError("blocked gate decision requires reason.")

        if data.decision == "needs_human" and not (has_reason or has_questions):
            raise ValidationError("needs_human gate decision requires reason or questions.")

        if data.decision == "continue" and not (has_reason or has_evidence):
            raise ValidationError("continue gate decision requires reason or evidence.")
