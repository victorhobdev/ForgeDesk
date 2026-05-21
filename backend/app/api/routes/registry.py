from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.registry import AgentRoleDefinitionResponse, ProviderDefinitionResponse
from app.services.provider_agent_registry_service import ProviderAgentRegistryService


router = APIRouter(tags=["registry"])

registry_service = ProviderAgentRegistryService()


@router.get("/registry/providers", response_model=list[ProviderDefinitionResponse])
async def list_provider_definitions(
    settings: Settings = Depends(get_settings),
) -> list[ProviderDefinitionResponse]:
    return registry_service.list_providers(settings)


@router.get("/registry/agent-roles", response_model=list[AgentRoleDefinitionResponse])
async def list_agent_role_definitions() -> list[AgentRoleDefinitionResponse]:
    return registry_service.list_agent_roles()
