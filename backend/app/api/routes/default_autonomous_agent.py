from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.core.config import Settings, get_settings
from app.schemas.common import ErrorResponse
from app.schemas.default_autonomous_agent import (
    DefaultAutonomousAgentInvocationResponse,
    RunDefaultAutonomousAgentRequest,
)
from app.services.default_autonomous_agent_service import (
    DefaultAutonomousAgentInvocationView,
    DefaultAutonomousAgentService,
)


router = APIRouter(tags=["default-autonomous-agent"])

default_autonomous_agent_service = DefaultAutonomousAgentService()


def _invocation_response(view: DefaultAutonomousAgentInvocationView) -> DefaultAutonomousAgentInvocationResponse:
    invocation = view.invocation
    return DefaultAutonomousAgentInvocationResponse(
        id=invocation.id,
        task_id=invocation.task_id,
        project_id=invocation.project_id,
        policy_version=invocation.policy_version,
        provider_mode=invocation.provider_mode,
        provider=invocation.plan.get("provider") if isinstance(invocation.plan, dict) else None,
        provider_dry_run=any(
            detail.get("provider_dry_run") is True for detail in invocation.iterations_detail if isinstance(detail, dict)
        )
        if any(isinstance(detail, dict) and detail.get("provider_edit_proposal") for detail in invocation.iterations_detail)
        else None,
        provider_edits_applied=any(
            detail.get("provider_edits_applied") is True
            for detail in invocation.iterations_detail
            if isinstance(detail, dict)
        )
        if any(isinstance(detail, dict) and detail.get("provider_edit_proposal") for detail in invocation.iterations_detail)
        else None,
        status=invocation.status,
        context_hash=invocation.context_hash,
        plan=invocation.plan,
        permissions=invocation.permissions,
        files_read=invocation.files_read,
        file_candidates=invocation.file_candidates,
        files_changed=invocation.files_changed,
        command_runs=invocation.command_runs,
        iterations_detail=invocation.iterations_detail,
        retry_decisions=invocation.retry_decisions,
        provider_generated_edits=[
            detail["provider_edit_proposal"]
            for detail in invocation.iterations_detail
            if isinstance(detail, dict) and detail.get("provider_edit_proposal")
        ],
        provider_retry_decisions=[
            decision
            for decision in invocation.retry_decisions
            if isinstance(decision, dict) and decision.get("source") == "provider"
        ],
        review=invocation.review,
        final_result=invocation.final_result,
        iterations=invocation.iterations,
        max_iterations=invocation.max_iterations,
        diff_summary=invocation.diff_summary,
        logs=invocation.logs,
        artifacts=invocation.artifacts,
        blockers=invocation.blockers,
        warnings=invocation.warnings,
        started_at=invocation.started_at,
        finished_at=invocation.finished_at,
        created_at=invocation.created_at,
        updated_at=invocation.updated_at,
    )


@router.post(
    "/tasks/{task_id}/autonomous-agent/invocations",
    response_model=DefaultAutonomousAgentInvocationResponse,
    status_code=status.HTTP_201_CREATED,
    responses={404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def run_default_autonomous_agent(
    task_id: UUID,
    payload: RunDefaultAutonomousAgentRequest,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> DefaultAutonomousAgentInvocationResponse:
    view = await default_autonomous_agent_service.run(
        session,
        task_id=task_id,
        payload=payload,
        settings=settings,
    )
    return _invocation_response(view)
