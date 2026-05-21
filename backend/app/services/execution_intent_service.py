from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.models.execution_intent import ExecutionApprovalRecord, ExecutionOperation, ExecutionRequest
from app.models.task import Task
from app.services.dry_run_execution_planner_service import DryRunExecutionPlannerService
from app.services.execution_approval_policy_service import ExecutionApprovalPolicyService
from app.services.permission_policy_service import PermissionPolicyService
from app.services.task_context_service import TaskContextService, calculate_context_snapshot_hash


EXECUTION_INTENT_SOURCE_NAME = "execution_intent_service"


@dataclass(frozen=True)
class ExecutionIntentStaleFlags:
    current_context_hash: str
    approved_context_hash: str
    approval_record_stale: bool
    request_stale: bool
    operation_stale: bool
    effective_stale: bool


@dataclass(frozen=True)
class ExecutionIntentView:
    approval_record: ExecutionApprovalRecord
    request: ExecutionRequest
    operation: ExecutionOperation
    stale_flags: ExecutionIntentStaleFlags


class ExecutionIntentService:
    def __init__(
        self,
        task_context_service: TaskContextService | None = None,
        permission_policy_service: PermissionPolicyService | None = None,
        approval_policy_service: ExecutionApprovalPolicyService | None = None,
        dry_run_planner_service: DryRunExecutionPlannerService | None = None,
    ):
        self.task_context_service = task_context_service or TaskContextService()
        self.permission_policy_service = permission_policy_service or PermissionPolicyService(
            task_context_service=self.task_context_service
        )
        self.approval_policy_service = approval_policy_service or ExecutionApprovalPolicyService(
            task_context_service=self.task_context_service,
            permission_policy_service=self.permission_policy_service,
        )
        self.dry_run_planner_service = dry_run_planner_service or DryRunExecutionPlannerService(
            task_context_service=self.task_context_service,
            approval_policy_service=self.approval_policy_service,
            permission_policy_service=self.permission_policy_service,
        )

    async def create_execution_request(
        self,
        session: AsyncSession,
        task_id: UUID,
        *,
        requested_action_class: str = "read_only",
        source_metadata: dict | None = None,
    ) -> ExecutionIntentView:
        context = await self.task_context_service.get_task_context(session, task_id)
        context_snapshot = self.task_context_service.serialize_context(context)
        context_snapshot_hash = calculate_context_snapshot_hash(context_snapshot)
        if context_snapshot_hash is None:
            raise NotFoundError(f"task context snapshot not found for task: {task_id}")

        permission_preview = self.permission_policy_service.preview_for_context(
            task_id=task_id,
            execution_readiness=context.execution_readiness,
            action_class=requested_action_class,
        )
        approval = self.approval_policy_service.evaluate_context(context, permission_preview)
        dry_run = self.dry_run_planner_service.build_plan(context, approval)
        dry_run_snapshot = self._json_safe(asdict(dry_run))
        dry_run_snapshot_hash = calculate_context_snapshot_hash(dry_run_snapshot)
        intent_status = self._intent_status(approval.decision)

        try:
            approval_record = ExecutionApprovalRecord(
                task_id=context.task.id,
                project_id=context.project.id,
                requested_action_class=requested_action_class,
                decision=approval.decision,
                approval_scope="planning_only",
                permission_decision=approval.permission_decision,
                permission_policy_version=approval.permission_policy_version,
                context_snapshot=context_snapshot,
                context_snapshot_hash=context_snapshot_hash,
                missing_requirements=approval.missing_requirements,
                blocking_reasons=approval.blocking_reasons,
                validity_status="current",
                source_type="system",
                source_name=EXECUTION_INTENT_SOURCE_NAME,
                source_metadata=source_metadata,
            )
            session.add(approval_record)
            await session.flush()

            execution_request = ExecutionRequest(
                task_id=context.task.id,
                project_id=context.project.id,
                execution_approval_record_id=approval_record.id,
                requested_action_class=requested_action_class,
                approved_context_hash=context_snapshot_hash,
                status=intent_status,
                validity_status="current",
                source_type="system",
                source_name=EXECUTION_INTENT_SOURCE_NAME,
                source_metadata=source_metadata,
            )
            session.add(execution_request)
            await session.flush()

            operation = self._build_operation(
                execution_request=execution_request,
                approval_record=approval_record,
                requested_action_class=requested_action_class,
                approved_context_hash=context_snapshot_hash,
                dry_run_snapshot=dry_run_snapshot,
                dry_run_snapshot_hash=dry_run_snapshot_hash,
                intent_status=intent_status,
                source_metadata=source_metadata,
            )
            session.add(operation)
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        await session.refresh(approval_record)
        await session.refresh(execution_request)
        await session.refresh(operation)

        return self._view(
            approval_record,
            execution_request,
            operation,
            current_context_hash=context_snapshot_hash,
        )

    async def list_execution_requests(
        self,
        session: AsyncSession,
        task_id: UUID,
    ) -> list[ExecutionIntentView]:
        current_context_hash = await self._current_context_hash(session, task_id)
        result = await session.execute(
            select(ExecutionRequest)
            .where(ExecutionRequest.task_id == task_id)
            .order_by(ExecutionRequest.created_at.asc(), ExecutionRequest.id.asc())
        )
        requests = result.scalars().all()
        views: list[ExecutionIntentView] = []
        for execution_request in requests:
            views.append(
                self._view(
                    await self._get_approval_record(session, execution_request.execution_approval_record_id),
                    execution_request,
                    await self._get_operation_for_request(session, execution_request.id),
                    current_context_hash=current_context_hash,
                )
            )
        return views

    async def get_execution_request(
        self,
        session: AsyncSession,
        request_id: UUID,
    ) -> ExecutionIntentView:
        execution_request = await session.get(ExecutionRequest, request_id)
        if execution_request is None:
            raise NotFoundError(f"execution request not found: {request_id}")

        current_context_hash = await self._current_context_hash(session, execution_request.task_id)
        return self._view(
            await self._get_approval_record(session, execution_request.execution_approval_record_id),
            execution_request,
            await self._get_operation_for_request(session, execution_request.id),
            current_context_hash=current_context_hash,
        )

    async def _current_context_hash(self, session: AsyncSession, task_id: UUID) -> str:
        context_snapshot = await self.task_context_service.get_task_context_snapshot(session, task_id)
        context_snapshot_hash = calculate_context_snapshot_hash(context_snapshot)
        if context_snapshot_hash is None:
            raise NotFoundError(f"task context snapshot not found for task: {task_id}")
        return context_snapshot_hash

    async def _get_approval_record(
        self,
        session: AsyncSession,
        approval_record_id: UUID,
    ) -> ExecutionApprovalRecord:
        approval_record = await session.get(ExecutionApprovalRecord, approval_record_id)
        if approval_record is None:
            raise NotFoundError(f"execution approval record not found: {approval_record_id}")
        return approval_record

    async def _get_operation_for_request(
        self,
        session: AsyncSession,
        request_id: UUID,
    ) -> ExecutionOperation:
        result = await session.execute(
            select(ExecutionOperation)
            .where(ExecutionOperation.execution_request_id == request_id)
            .order_by(ExecutionOperation.created_at.asc(), ExecutionOperation.id.asc())
        )
        operations = result.scalars().all()
        if not operations:
            raise NotFoundError(f"execution operation not found for request: {request_id}")
        if len(operations) > 1:
            raise ConflictError("execution intent records are internally inconsistent.")
        return operations[0]

    def _build_operation(
        self,
        *,
        execution_request: ExecutionRequest,
        approval_record: ExecutionApprovalRecord,
        requested_action_class: str,
        approved_context_hash: str,
        dry_run_snapshot: dict[str, Any],
        dry_run_snapshot_hash: str | None,
        intent_status: str,
        source_metadata: dict | None,
    ) -> ExecutionOperation:
        return ExecutionOperation(
            execution_request_id=execution_request.id,
            execution_approval_record_id=approval_record.id,
            task_id=execution_request.task_id,
            project_id=execution_request.project_id,
            requested_action_class=requested_action_class,
            approved_context_hash=approved_context_hash,
            dry_run_snapshot=dry_run_snapshot,
            dry_run_snapshot_hash=dry_run_snapshot_hash,
            status=intent_status,
            validity_status="current",
            source_type="system",
            source_name=EXECUTION_INTENT_SOURCE_NAME,
            source_metadata=source_metadata,
        )

    def _intent_status(self, approval_decision: str) -> str:
        if approval_decision == "approved_for_planning":
            return "approved_for_planning"
        return "blocked"

    def _json_safe(self, value: Any) -> Any:
        if isinstance(value, UUID):
            return str(value)
        if isinstance(value, dict):
            return {key: self._json_safe(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self._json_safe(item) for item in value]
        return value

    def _view(
        self,
        approval_record: ExecutionApprovalRecord,
        execution_request: ExecutionRequest,
        operation: ExecutionOperation,
        *,
        current_context_hash: str,
    ) -> ExecutionIntentView:
        self._validate_record_links(approval_record, execution_request, operation)
        approval_stale = (
            approval_record.validity_status == "stale"
            or approval_record.context_snapshot_hash != current_context_hash
        )
        request_stale = (
            execution_request.validity_status == "stale"
            or execution_request.approved_context_hash != current_context_hash
        )
        operation_stale = (
            operation.validity_status == "stale"
            or operation.approved_context_hash != current_context_hash
        )
        return ExecutionIntentView(
            approval_record=approval_record,
            request=execution_request,
            operation=operation,
            stale_flags=ExecutionIntentStaleFlags(
                current_context_hash=current_context_hash,
                approved_context_hash=execution_request.approved_context_hash,
                approval_record_stale=approval_stale,
                request_stale=request_stale,
                operation_stale=operation_stale,
                effective_stale=approval_stale or request_stale or operation_stale,
            ),
        )

    def _validate_record_links(
        self,
        approval_record: ExecutionApprovalRecord,
        execution_request: ExecutionRequest,
        operation: ExecutionOperation,
    ) -> None:
        if (
            execution_request.execution_approval_record_id != approval_record.id
            or execution_request.task_id != approval_record.task_id
            or execution_request.project_id != approval_record.project_id
            or execution_request.requested_action_class != approval_record.requested_action_class
            or execution_request.approved_context_hash != approval_record.context_snapshot_hash
            or operation.execution_request_id != execution_request.id
            or operation.execution_approval_record_id != approval_record.id
            or operation.task_id != execution_request.task_id
            or operation.project_id != execution_request.project_id
            or operation.requested_action_class != execution_request.requested_action_class
            or operation.approved_context_hash != execution_request.approved_context_hash
        ):
            raise ConflictError("execution intent records are internally inconsistent.")


async def mark_execution_intent_records_stale(session: AsyncSession, task_id: UUID) -> None:
    task = await session.get(Task, task_id)
    if task is None:
        return

    updated_at = datetime.now(timezone.utc)
    for model in (ExecutionApprovalRecord, ExecutionRequest, ExecutionOperation):
        result = await session.execute(select(model).where(model.task_id == task_id))
        records = result.scalars().all()
        for record in records:
            if record.validity_status == "current":
                record.validity_status = "stale"
                record.updated_at = updated_at
