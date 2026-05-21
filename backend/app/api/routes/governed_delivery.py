from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session
from app.schemas.common import ErrorResponse
from app.schemas.execution import GuidedDeliveryFlowResponse, GovernedDeliveryLineageResponse, GovernedDeliveryNodeResponse
from app.services.governed_delivery_lineage_service import (
    GOVERNED_LOCAL_DELIVERY_ALPHA,
    GovernedDeliveryLineageService,
)
from app.services.guided_delivery_flow_service import GuidedDeliveryFlowService


router = APIRouter(tags=["governed-delivery"])

governed_delivery_lineage_service = GovernedDeliveryLineageService()
guided_delivery_flow_service = GuidedDeliveryFlowService()


@router.get(
    "/tasks/{task_id}/governed-delivery-lineage",
    response_model=GovernedDeliveryLineageResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_governed_delivery_lineage(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> GovernedDeliveryLineageResponse:
    view = await governed_delivery_lineage_service.get_lineage(session, task_id)
    return GovernedDeliveryLineageResponse(
        task_id=view.task_id,
        project_id=view.project_id,
        milestone_name=GOVERNED_LOCAL_DELIVERY_ALPHA,
        current_context_hash=view.current_context_hash,
        nodes=[
            GovernedDeliveryNodeResponse(
                id=node.id,
                kind=node.kind,
                status=node.status,
                parent_ids=node.parent_ids,
                context_hash=node.context_hash,
                effective_stale=node.effective_stale,
                summary=node.summary,
                metadata=node.metadata,
                created_at=node.created_at,
            )
            for node in view.nodes
        ],
        links=view.links,
    )


@router.get(
    "/tasks/{task_id}/guided-delivery-flow",
    response_model=GuidedDeliveryFlowResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_guided_delivery_flow(
    task_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> GuidedDeliveryFlowResponse:
    view = await guided_delivery_flow_service.get_flow(session, task_id)
    return GuidedDeliveryFlowResponse(
        task_id=view.task_id,
        project_id=view.project_id,
        current_context_hash=view.current_context_hash,
        flow_stage=view.flow_stage,
        current_stage=view.current_stage,
        next_action=view.next_action,
        next_action_label=view.next_action_label,
        recommended_step=view.recommended_step,
        task=view.task,
        available_actions=view.available_actions,
        blocked_actions=view.blocked_actions,
        blockers=view.blockers,
        warnings=view.warnings,
        references=view.references,
        lineage_summary=view.lineage_summary,
        artifact_refs=view.artifact_refs,
        log_refs=view.log_refs,
        patch_proposal_status=view.patch_proposal_status,
        patch_review_status=view.patch_review_status,
        patch_application_status=view.patch_application_status,
        local_check_status=view.local_check_status,
        git_delivery_status=view.git_delivery_status,
        remote_pr_status=view.remote_pr_status,
        push_status=view.push_status,
        pr_creation_status=view.pr_creation_status,
        pr_url=view.pr_url,
        pr_number=view.pr_number,
        pr_remote_state=view.pr_remote_state,
        pr_review_status=view.pr_review_status,
        pr_checks_status=view.pr_checks_status,
        remote_status_snapshot=view.remote_status_snapshot,
        autonomous_agent_status=view.autonomous_agent_status,
        autonomous_agent_provider=view.autonomous_agent_provider,
        autonomous_agent_provider_dry_run=view.autonomous_agent_provider_dry_run,
        autonomous_agent_provider_edits_applied=view.autonomous_agent_provider_edits_applied,
        autonomous_agent_plan=view.autonomous_agent_plan,
        autonomous_agent_file_candidates=view.autonomous_agent_file_candidates,
        autonomous_agent_files_read=view.autonomous_agent_files_read,
        autonomous_agent_files_changed=view.autonomous_agent_files_changed,
        autonomous_agent_command_runs=view.autonomous_agent_command_runs,
        autonomous_agent_iterations_detail=view.autonomous_agent_iterations_detail,
        autonomous_agent_retry_decisions=view.autonomous_agent_retry_decisions,
        autonomous_agent_provider_generated_edits=view.autonomous_agent_provider_generated_edits,
        autonomous_agent_provider_retry_decisions=view.autonomous_agent_provider_retry_decisions,
        autonomous_agent_review=view.autonomous_agent_review,
        autonomous_agent_final_result=view.autonomous_agent_final_result,
        autonomous_agent_iterations=view.autonomous_agent_iterations,
        autonomous_agent_diff_summary=view.autonomous_agent_diff_summary,
    )
