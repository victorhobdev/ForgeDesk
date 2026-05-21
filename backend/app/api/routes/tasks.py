import hashlib
import json
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.common import ErrorResponse
from app.schemas.task import (
    BriefingValidationResponse,
    BriefingResponse,
    CreateBriefingRequest,
    CreateGateDecisionRequest,
    CreateTaskBlockRequest,
    CreateTaskExecutionPlanRequest,
    CreateTaskRequest,
    DecompositionValidationResponse,
    ExecutionStrategyValidationResponse,
    GateDecisionResponse,
    PermissionPreviewRequest,
    PermissionPreviewResponse,
    RiskValidationResponse,
    TaskBlockResponse,
    TaskContextActiveGatesResponse,
    TaskContextProjectResponse,
    TaskContextExecutionReadinessResponse,
    TaskContextReadinessResponse,
    TaskContextResponse,
    TaskContextSupersededGatesSummaryResponse,
    TaskEventResponse,
    TaskExecutionPlanResponse,
    TaskQualificationResponse,
    TaskResponse,
)
from app.services.briefing_validation_service import BriefingValidationService
from app.services.decomposition_validation_service import DecompositionValidationService
from app.services.execution_strategy_validation_service import ExecutionStrategyValidationService
from app.services.permission_policy_service import PermissionPolicyService
from app.services.risk_validation_service import RiskValidationService
from app.services.task_context_service import TaskContextService
from app.services.task_qualification_service import TaskQualificationService
from app.services.task_service import BRIEFING_RELEVANT_FIELDS, EXECUTION_PLAN_RELEVANT_FIELDS, TaskService


router = APIRouter(tags=["tasks"])

task_service = TaskService()
task_context_service = TaskContextService()
briefing_validation_service = BriefingValidationService(task_service=task_service)
decomposition_validation_service = DecompositionValidationService(task_service=task_service)
execution_strategy_validation_service = ExecutionStrategyValidationService(task_service=task_service)
risk_validation_service = RiskValidationService(task_service=task_service)
permission_policy_service = PermissionPolicyService(task_context_service=task_context_service)
task_qualification_service = TaskQualificationService(task_service=task_service)


def _normalize_idempotency_key(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip()
    return normalized or None


def _request_hash(payload: dict[str, Any] | None = None) -> str:
    canonical_json = json.dumps(
        payload or {},
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()


TASK_BLOCK_IDEMPOTENCY_FIELDS = (
    "title",
    "description",
    "area",
    "order_index",
    "depends_on",
    "acceptance_criteria",
    "status",
)


def _artifact_fingerprint(artifact, fields: tuple[str, ...]) -> dict[str, Any] | None:
    if artifact is None:
        return None

    return {
        "id": str(artifact.id),
        "revision": artifact.revision,
        **{field: getattr(artifact, field) for field in fields},
    }


def _gate_decision_fingerprint(gate_decision) -> dict[str, Any] | None:
    if gate_decision is None:
        return None

    return {
        "id": str(gate_decision.id),
        "gate": gate_decision.gate,
        "decision": gate_decision.decision,
        "status": gate_decision.status,
        "context_snapshot_hash": gate_decision.context_snapshot_hash,
    }


def _task_block_fingerprints(task_blocks) -> list[dict[str, Any]]:
    return [
        _artifact_fingerprint(task_block, TASK_BLOCK_IDEMPOTENCY_FIELDS)
        for task_block in task_blocks
    ]


async def _briefing_validation_request_hash(session: AsyncSession, task_id: UUID) -> str:
    context = await task_context_service.get_task_context(session, task_id)
    return _request_hash(
        {
            "task_id": str(task_id),
            "operation": "briefing_validate",
            "briefing": _artifact_fingerprint(context.briefing, BRIEFING_RELEVANT_FIELDS),
        }
    )


async def _decomposition_validation_request_hash(session: AsyncSession, task_id: UUID) -> str:
    context = await task_context_service.get_task_context(session, task_id)
    return _request_hash(
        {
            "task_id": str(task_id),
            "operation": "decomposition_validate",
            "briefing": _artifact_fingerprint(context.briefing, BRIEFING_RELEVANT_FIELDS),
            "briefing_gate": _gate_decision_fingerprint(context.active_gates["briefing"]),
            "task_blocks": _task_block_fingerprints(context.task_blocks),
        }
    )


async def _execution_strategy_validation_request_hash(session: AsyncSession, task_id: UUID) -> str:
    context = await task_context_service.get_task_context(session, task_id)
    return _request_hash(
        {
            "task_id": str(task_id),
            "operation": "execution_strategy_validate",
            "decomposition_gate": _gate_decision_fingerprint(context.active_gates["decomposition"]),
            "task_blocks": _task_block_fingerprints(context.task_blocks),
            "execution_plan": _artifact_fingerprint(
                context.execution_plan,
                EXECUTION_PLAN_RELEVANT_FIELDS,
            ),
        }
    )


async def _risk_validation_request_hash(session: AsyncSession, task_id: UUID) -> str:
    context = await task_context_service.get_task_context(session, task_id)
    return _request_hash(
        {
            "task_id": str(task_id),
            "operation": "risk_validate",
            "briefing": _artifact_fingerprint(context.briefing, BRIEFING_RELEVANT_FIELDS),
            "execution_plan": _artifact_fingerprint(
                context.execution_plan,
                EXECUTION_PLAN_RELEVANT_FIELDS,
            ),
        }
    )


def _gate_decision_response(gate_decision) -> GateDecisionResponse | None:
    if gate_decision is None:
        return None
    return GateDecisionResponse.model_validate(gate_decision, from_attributes=True)


def _task_context_response(context) -> TaskContextResponse:
    return TaskContextResponse(
        project=TaskContextProjectResponse.model_validate(context.project, from_attributes=True),
        task=TaskResponse.model_validate(context.task, from_attributes=True),
        briefing=(
            BriefingResponse.model_validate(context.briefing, from_attributes=True)
            if context.briefing is not None
            else None
        ),
        active_gates=TaskContextActiveGatesResponse(
            qualification=_gate_decision_response(context.active_gates["qualification"]),
            briefing=_gate_decision_response(context.active_gates["briefing"]),
            risk=_gate_decision_response(context.active_gates["risk"]),
            decomposition=_gate_decision_response(context.active_gates["decomposition"]),
            execution_strategy=_gate_decision_response(context.active_gates["execution_strategy"]),
        ),
        superseded_gates_summary=TaskContextSupersededGatesSummaryResponse(
            **context.superseded_gates_summary
        ),
        task_blocks=[
            TaskBlockResponse.model_validate(task_block, from_attributes=True)
            for task_block in context.task_blocks
        ],
        execution_plan=(
            TaskExecutionPlanResponse.model_validate(context.execution_plan, from_attributes=True)
            if context.execution_plan is not None
            else None
        ),
        readiness=TaskContextReadinessResponse(**context.readiness),
        execution_readiness=TaskContextExecutionReadinessResponse(**context.execution_readiness),
    )


def _task_event_response(task_event) -> TaskEventResponse:
    return TaskEventResponse(
        id=task_event.id,
        task_id=task_event.task_id,
        project_id=task_event.project_id,
        event_type=task_event.event_type,
        message=task_event.message,
        entity_type=task_event.entity_type,
        entity_id=task_event.entity_id,
        metadata=task_event.event_metadata,
        source_type=task_event.source_type,
        source_name=task_event.source_name,
        created_at=task_event.created_at,
    )


def _permission_preview_response(preview) -> PermissionPreviewResponse:
    return PermissionPreviewResponse(
        task_id=preview.task_id,
        action_class=preview.action_class,
        decision=preview.decision,
        reason=preview.reason,
        requires_human_approval=preview.requires_human_approval,
        is_destructive=preview.is_destructive,
        execution_readiness_candidate=preview.execution_readiness_candidate,
        uses_execution_readiness_as_authority=preview.uses_execution_readiness_as_authority,
        requires_sandbox=preview.requires_sandbox,
        requires_logging=preview.requires_logging,
        requires_rollback_plan=preview.requires_rollback_plan,
        allowed_in_dry_run=preview.allowed_in_dry_run,
        allowed_in_current_runtime=preview.allowed_in_current_runtime,
        policy_version=preview.policy_version,
    )


@router.post(
    "/projects/{project_id}/tasks",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}},
)
async def create_task(
    project_id: UUID,
    payload: CreateTaskRequest,
    session: AsyncSession = Depends(get_session),
) -> TaskResponse:
    task = await task_service.create_task(session, project_id, payload)
    return TaskResponse.model_validate(task, from_attributes=True)


@router.get(
    "/projects/{project_id}/tasks",
    response_model=list[TaskResponse],
    responses={404: {"model": ErrorResponse}},
)
async def list_tasks(project_id: UUID, session: AsyncSession = Depends(get_session)) -> list[TaskResponse]:
    tasks = await task_service.list_tasks(session, project_id)
    return [TaskResponse.model_validate(task, from_attributes=True) for task in tasks]


@router.get(
    "/tasks/{task_id}",
    response_model=TaskResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_task(task_id: UUID, session: AsyncSession = Depends(get_session)) -> TaskResponse:
    task = await task_service.get_task(session, task_id)
    return TaskResponse.model_validate(task, from_attributes=True)


@router.get(
    "/tasks/{task_id}/context",
    response_model=TaskContextResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_task_context(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> TaskContextResponse:
    context = await task_context_service.get_task_context(session, task_id)
    return _task_context_response(context)


@router.post(
    "/tasks/{task_id}/qualify",
    response_model=TaskQualificationResponse,
    responses={404: {"model": ErrorResponse}},
)
async def qualify_task(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> TaskQualificationResponse:
    normalized_idempotency_key = _normalize_idempotency_key(idempotency_key)
    task, gate_decision = await task_qualification_service.qualify_task(
        session,
        task_id,
        idempotency_key=normalized_idempotency_key,
        request_hash=_request_hash(),
    )
    return TaskQualificationResponse(
        task=TaskResponse.model_validate(task, from_attributes=True),
        gate_decision=GateDecisionResponse.model_validate(gate_decision, from_attributes=True),
    )


@router.post(
    "/tasks/{task_id}/briefing",
    response_model=BriefingResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
async def create_briefing(
    task_id: UUID,
    payload: CreateBriefingRequest,
    session: AsyncSession = Depends(get_session),
) -> BriefingResponse:
    briefing = await task_service.create_briefing(session, task_id, payload)
    return BriefingResponse.model_validate(briefing, from_attributes=True)


@router.put(
    "/tasks/{task_id}/briefing",
    response_model=BriefingResponse,
    responses={404: {"model": ErrorResponse}},
)
async def update_briefing(
    task_id: UUID,
    payload: CreateBriefingRequest,
    session: AsyncSession = Depends(get_session),
) -> BriefingResponse:
    briefing = await task_service.update_briefing(session, task_id, payload)
    return BriefingResponse.model_validate(briefing, from_attributes=True)


@router.get(
    "/tasks/{task_id}/briefing",
    response_model=BriefingResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_briefing(task_id: UUID, session: AsyncSession = Depends(get_session)) -> BriefingResponse:
    briefing = await task_service.get_briefing(session, task_id)
    return BriefingResponse.model_validate(briefing, from_attributes=True)


@router.post(
    "/tasks/{task_id}/briefing/validate",
    response_model=BriefingValidationResponse,
    responses={404: {"model": ErrorResponse}},
)
async def validate_briefing(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> BriefingValidationResponse:
    normalized_idempotency_key = _normalize_idempotency_key(idempotency_key)
    task, gate_decision = await briefing_validation_service.validate_briefing(
        session,
        task_id,
        idempotency_key=normalized_idempotency_key,
        request_hash=await _briefing_validation_request_hash(session, task_id),
    )
    return BriefingValidationResponse(
        task=TaskResponse.model_validate(task, from_attributes=True),
        gate_decision=GateDecisionResponse.model_validate(gate_decision, from_attributes=True),
    )


@router.post(
    "/tasks/{task_id}/blocks",
    response_model=TaskBlockResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def create_task_block(
    task_id: UUID,
    payload: CreateTaskBlockRequest,
    session: AsyncSession = Depends(get_session),
) -> TaskBlockResponse:
    task_block = await task_service.create_task_block(session, task_id, payload)
    return TaskBlockResponse.model_validate(task_block, from_attributes=True)


@router.get(
    "/tasks/{task_id}/blocks",
    response_model=list[TaskBlockResponse],
    responses={404: {"model": ErrorResponse}},
)
async def list_task_blocks(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> list[TaskBlockResponse]:
    task_blocks = await task_service.list_task_blocks(session, task_id)
    return [TaskBlockResponse.model_validate(task_block, from_attributes=True) for task_block in task_blocks]


@router.post(
    "/tasks/{task_id}/decomposition/validate",
    response_model=DecompositionValidationResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def validate_decomposition(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> DecompositionValidationResponse:
    normalized_idempotency_key = _normalize_idempotency_key(idempotency_key)
    task, gate_decision = await decomposition_validation_service.validate_decomposition(
        session,
        task_id,
        idempotency_key=normalized_idempotency_key,
        request_hash=await _decomposition_validation_request_hash(session, task_id),
    )
    return DecompositionValidationResponse(
        task=TaskResponse.model_validate(task, from_attributes=True),
        gate_decision=GateDecisionResponse.model_validate(gate_decision, from_attributes=True),
    )


@router.post(
    "/tasks/{task_id}/execution-plan",
    response_model=TaskExecutionPlanResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def create_execution_plan(
    task_id: UUID,
    payload: CreateTaskExecutionPlanRequest,
    session: AsyncSession = Depends(get_session),
) -> TaskExecutionPlanResponse:
    execution_plan = await task_service.create_execution_plan(session, task_id, payload)
    return TaskExecutionPlanResponse.model_validate(execution_plan, from_attributes=True)


@router.put(
    "/tasks/{task_id}/execution-plan",
    response_model=TaskExecutionPlanResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def update_execution_plan(
    task_id: UUID,
    payload: CreateTaskExecutionPlanRequest,
    session: AsyncSession = Depends(get_session),
) -> TaskExecutionPlanResponse:
    execution_plan = await task_service.update_execution_plan(session, task_id, payload)
    return TaskExecutionPlanResponse.model_validate(execution_plan, from_attributes=True)


@router.get(
    "/tasks/{task_id}/execution-plan",
    response_model=TaskExecutionPlanResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_execution_plan(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> TaskExecutionPlanResponse:
    execution_plan = await task_service.get_execution_plan(session, task_id)
    return TaskExecutionPlanResponse.model_validate(execution_plan, from_attributes=True)


@router.post(
    "/tasks/{task_id}/execution-strategy/validate",
    response_model=ExecutionStrategyValidationResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def validate_execution_strategy(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> ExecutionStrategyValidationResponse:
    normalized_idempotency_key = _normalize_idempotency_key(idempotency_key)
    task, gate_decision = await execution_strategy_validation_service.validate_execution_strategy(
        session,
        task_id,
        idempotency_key=normalized_idempotency_key,
        request_hash=await _execution_strategy_validation_request_hash(session, task_id),
    )
    return ExecutionStrategyValidationResponse(
        task=TaskResponse.model_validate(task, from_attributes=True),
        gate_decision=GateDecisionResponse.model_validate(gate_decision, from_attributes=True),
    )


@router.post(
    "/tasks/{task_id}/risk/validate",
    response_model=RiskValidationResponse,
    responses={404: {"model": ErrorResponse}},
)
async def validate_risk(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> RiskValidationResponse:
    normalized_idempotency_key = _normalize_idempotency_key(idempotency_key)
    task, gate_decision = await risk_validation_service.validate_risk(
        session,
        task_id,
        idempotency_key=normalized_idempotency_key,
        request_hash=await _risk_validation_request_hash(session, task_id),
    )
    return RiskValidationResponse(
        task=TaskResponse.model_validate(task, from_attributes=True),
        gate_decision=GateDecisionResponse.model_validate(gate_decision, from_attributes=True),
    )


@router.post(
    "/tasks/{task_id}/permission/preview",
    response_model=PermissionPreviewResponse,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def preview_permission(
    task_id: UUID,
    payload: PermissionPreviewRequest,
    session: AsyncSession = Depends(get_session),
) -> PermissionPreviewResponse:
    preview = await permission_policy_service.preview_permission(
        session,
        task_id,
        payload.action_class,
    )
    return _permission_preview_response(preview)


@router.post(
    "/tasks/{task_id}/gate-decisions",
    response_model=GateDecisionResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}},
)
async def create_gate_decision(
    task_id: UUID,
    payload: CreateGateDecisionRequest,
    session: AsyncSession = Depends(get_session),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> GateDecisionResponse:
    normalized_idempotency_key = _normalize_idempotency_key(idempotency_key)
    gate_decision = await task_service.create_gate_decision(
        session,
        task_id,
        payload,
        idempotency_key=normalized_idempotency_key,
        operation="manual_gate_decision",
        request_hash=_request_hash(payload.model_dump(mode="json")),
    )
    return GateDecisionResponse.model_validate(gate_decision, from_attributes=True)


@router.get(
    "/tasks/{task_id}/gate-decisions",
    response_model=list[GateDecisionResponse],
    responses={404: {"model": ErrorResponse}},
)
async def list_gate_decisions(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> list[GateDecisionResponse]:
    gate_decisions = await task_service.list_gate_decisions(session, task_id)
    return [
        GateDecisionResponse.model_validate(gate_decision, from_attributes=True)
        for gate_decision in gate_decisions
    ]


@router.get(
    "/tasks/{task_id}/events",
    response_model=list[TaskEventResponse],
    responses={404: {"model": ErrorResponse}},
)
async def list_task_events(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> list[TaskEventResponse]:
    task_events = await task_service.list_task_events(session, task_id)
    return [_task_event_response(task_event) for task_event in task_events]
