from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.common import ErrorResponse
from app.schemas.execution import (
    AgentAssignmentResponse,
    AgentConflictResponse,
    CreateAgentAssignmentRequest,
    ResolveAgentConflictRequest,
)
from app.services.agent_coordination_service import AgentAssignmentView, AgentCoordinationService


router = APIRouter(tags=["agent-coordination"])

agent_coordination_service = AgentCoordinationService()


def _conflict_response(conflict) -> AgentConflictResponse:
    return AgentConflictResponse(
        id=conflict.id,
        task_id=conflict.task_id,
        project_id=conflict.project_id,
        assignment_id=conflict.assignment_id,
        conflicting_assignment_id=conflict.conflicting_assignment_id,
        conflict_type=conflict.conflict_type,
        paths=conflict.paths,
        status=conflict.status,
        resolution_metadata=conflict.resolution_metadata,
        created_at=conflict.created_at,
        updated_at=conflict.updated_at,
    )


def _assignment_response(view: AgentAssignmentView) -> AgentAssignmentResponse:
    assignment = view.assignment
    return AgentAssignmentResponse(
        id=assignment.id,
        task_id=assignment.task_id,
        project_id=assignment.project_id,
        context_hash=assignment.context_hash,
        current_context_hash=view.current_context_hash,
        effective_stale=view.effective_stale,
        role=assignment.role,
        capability=assignment.capability,
        ownership_kind=assignment.ownership_kind,
        owned_paths=assignment.owned_paths,
        task_block_ids=assignment.task_block_ids,
        depends_on=assignment.depends_on,
        status=assignment.status,
        metadata=assignment.assignment_metadata,
        conflicts=[_conflict_response(conflict) for conflict in view.conflicts],
        created_at=assignment.created_at,
        updated_at=assignment.updated_at,
    )


@router.post(
    "/tasks/{task_id}/agent-assignments",
    response_model=AgentAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def create_agent_assignment(
    task_id: UUID,
    payload: CreateAgentAssignmentRequest,
    session: AsyncSession = Depends(get_session),
) -> AgentAssignmentResponse:
    view = await agent_coordination_service.create_assignment(
        session,
        task_id,
        role=payload.role,
        capability=payload.capability,
        ownership_kind=payload.ownership_kind,
        owned_paths=payload.owned_paths,
        task_block_ids=payload.task_block_ids,
        depends_on=payload.depends_on,
        source_metadata=payload.source_metadata,
    )
    return _assignment_response(view)


@router.get(
    "/tasks/{task_id}/agent-assignments",
    response_model=list[AgentAssignmentResponse],
    responses={404: {"model": ErrorResponse}},
)
async def list_agent_assignments(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> list[AgentAssignmentResponse]:
    views = await agent_coordination_service.list_assignments(session, task_id)
    return [_assignment_response(view) for view in views]


@router.get(
    "/agent-conflicts/{conflict_id}",
    response_model=AgentConflictResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_agent_conflict(
    conflict_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> AgentConflictResponse:
    conflict = await agent_coordination_service.get_conflict(session, conflict_id)
    return _conflict_response(conflict)


@router.post(
    "/agent-conflicts/{conflict_id}/resolve",
    response_model=AgentConflictResponse,
    responses={404: {"model": ErrorResponse}},
)
async def resolve_agent_conflict(
    conflict_id: UUID,
    payload: ResolveAgentConflictRequest,
    session: AsyncSession = Depends(get_session),
) -> AgentConflictResponse:
    conflict = await agent_coordination_service.resolve_conflict(
        session,
        conflict_id,
        resolution_note=payload.resolution_note,
    )
    return _conflict_response(conflict)
