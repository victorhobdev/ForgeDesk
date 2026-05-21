from __future__ import annotations

from fastapi import APIRouter, Depends, status

from app.core.config import Settings, get_settings
from app.schemas.provider_runtime_agent import ProviderRuntimeAgentRunRequest, ProviderRuntimeAgentRunResponse
from app.services.provider_runtime_agent_service import ProviderRuntimeAgentRunView, ProviderRuntimeAgentService


router = APIRouter(tags=["provider-runtime-agent"])

provider_runtime_agent_service = ProviderRuntimeAgentService()


def _run_response(view: ProviderRuntimeAgentRunView) -> ProviderRuntimeAgentRunResponse:
    return ProviderRuntimeAgentRunResponse(
        policy_version=view.policy_version,
        status=view.status,
        agent_role=view.agent_role,
        provider=view.provider,
        task_id=view.task_id,
        output_kind=view.output_kind,
        summary=view.summary,
        findings=view.findings,
        recommendations=view.recommendations,
        blockers=view.blockers,
        warnings=view.warnings,
        requires_review=view.requires_review,
        applies_changes=view.applies_changes,
        calls_provider=view.calls_provider,
        uses_shell=view.uses_shell,
        uses_cli=view.uses_cli,
        writes_project_files=view.writes_project_files,
        applies_patch=view.applies_patch,
        operates_git=view.operates_git,
        merge_enabled=view.merge_enabled,
        deploy_enabled=view.deploy_enabled,
        worker_scheduler_queue_enabled=view.worker_scheduler_queue_enabled,
        sanitized_input_summary=view.sanitized_input_summary,
        sanitized_provider_output=view.sanitized_provider_output,
    )


@router.post(
    "/provider-runtime-agent/invocations",
    response_model=ProviderRuntimeAgentRunResponse,
    status_code=status.HTTP_201_CREATED,
)
async def run_provider_runtime_agent(
    payload: ProviderRuntimeAgentRunRequest,
    settings: Settings = Depends(get_settings),
) -> ProviderRuntimeAgentRunResponse:
    view = await provider_runtime_agent_service.run(
        settings=settings,
        confirm_provider_runtime=payload.confirm_provider_runtime,
        agent_role=payload.agent_role,
        provider=payload.provider,
        task_id=payload.task_id,
        input_payload=payload.input,
        source_metadata=payload.source_metadata,
    )
    return _run_response(view)
