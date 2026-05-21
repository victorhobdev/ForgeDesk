from typing import Literal

from pydantic import BaseModel


ProviderKind = Literal["llm_gateway"]
ProviderCurrentUse = Literal["qualification_only", "future_agent_support"]
AgentRoleCategory = Literal["control", "execution", "review", "support"]
AgentRoleStatus = Literal["planned", "available", "disabled"]


class ProviderDefinitionResponse(BaseModel):
    id: str
    name: str
    kind: ProviderKind
    base_url_configured: bool
    credentials_configured: bool
    supports_chat: bool
    supports_json: bool
    supports_images: bool
    enabled: bool
    current_use: ProviderCurrentUse
    notes: str


class AgentRoleDefinitionResponse(BaseModel):
    id: str
    name: str
    category: AgentRoleCategory
    description: str
    allowed_actions: list[str]
    forbidden_actions: list[str]
    requires_policy: bool
    enabled: bool
    status: AgentRoleStatus
    runtime_enabled: bool
    notes: str
