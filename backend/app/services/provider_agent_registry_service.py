from __future__ import annotations

from app.core.config import Settings
from app.schemas.registry import AgentRoleDefinitionResponse, ProviderDefinitionResponse


FORBIDDEN_RUNTIME_ACTIONS = [
    "write_project_files",
    "run_tests",
    "run_commands",
    "git_branch",
    "git_commit",
    "git_push",
    "deploy",
]


class ProviderAgentRegistryService:
    def list_providers(self, settings: Settings) -> list[ProviderDefinitionResponse]:
        base_url_configured = bool(settings.omniroute_base_url)
        credentials_configured = bool(settings.omniroute_api_key)

        return [
            ProviderDefinitionResponse(
                id="omniroute",
                name="OmniRoute",
                kind="llm_gateway",
                base_url_configured=base_url_configured,
                credentials_configured=credentials_configured,
                supports_chat=True,
                supports_json=True,
                supports_images=False,
                enabled=base_url_configured and credentials_configured,
                current_use="qualification_only",
                notes="Used only by the official qualification flow; this registry never calls the provider.",
            )
        ]

    def list_agent_roles(self) -> list[AgentRoleDefinitionResponse]:
        return [
            AgentRoleDefinitionResponse(
                id="diagnostic_agent",
                name="Diagnostic Agent",
                category="review",
                description="Runtime Alpha agent that inspects TaskContext and produces an audit report.",
                allowed_actions=["read_only"],
                forbidden_actions=FORBIDDEN_RUNTIME_ACTIONS,
                requires_policy=True,
                enabled=True,
                status="available",
                runtime_enabled=True,
                notes="Runs only through Runtime Alpha attempts; no shell, Git, network, file writes to the real project, or patch application.",
            ),
            AgentRoleDefinitionResponse(
                id="control_agent",
                name="Control Agent",
                category="control",
                description="Future role for coordinating task lifecycle and gates.",
                allowed_actions=["read_only"],
                forbidden_actions=FORBIDDEN_RUNTIME_ACTIONS,
                requires_policy=True,
                enabled=False,
                status="planned",
                runtime_enabled=False,
                notes="Catalog entry only; current control-plane validators are services, not agents.",
            ),
            AgentRoleDefinitionResponse(
                id="coordinator_agent",
                name="Coordinator Agent",
                category="control",
                description="Sequential coordination role for ownership and decision lineage.",
                allowed_actions=["read_only"],
                forbidden_actions=FORBIDDEN_RUNTIME_ACTIONS,
                requires_policy=True,
                enabled=False,
                status="planned",
                runtime_enabled=False,
                notes="M7 coordination role only; no distributed execution, worker, scheduler, shell, Git, merge, or deploy.",
            ),
            AgentRoleDefinitionResponse(
                id="reviewer_agent",
                name="Reviewer Agent",
                category="review",
                description="Deterministic local agent that reviews PatchProposal records and emits structured decisions.",
                allowed_actions=["read_only"],
                forbidden_actions=FORBIDDEN_RUNTIME_ACTIONS,
                requires_policy=True,
                enabled=True,
                status="available",
                runtime_enabled=True,
                notes="Reviews patch proposals only; it cannot apply changes, run shell, operate Git, use network, or call providers.",
            ),
            AgentRoleDefinitionResponse(
                id="provider_runtime_agent",
                name="Provider Runtime Agent",
                category="review",
                description="Alpha provider-backed agent surface for structured analysis output that must pass through review.",
                allowed_actions=["read_only"],
                forbidden_actions=FORBIDDEN_RUNTIME_ACTIONS,
                requires_policy=True,
                enabled=False,
                status="planned",
                runtime_enabled=False,
                notes="M6 alpha endpoint is blocked without an injected provider runtime client and credential; it never applies patches, runs shell, operates Git, merges, or deploys.",
            ),
            AgentRoleDefinitionResponse(
                id="reviewer",
                name="Legacy Reviewer Placeholder",
                category="review",
                description="Compatibility placeholder for broader future review roles.",
                allowed_actions=["read_only"],
                forbidden_actions=FORBIDDEN_RUNTIME_ACTIONS,
                requires_policy=True,
                enabled=False,
                status="planned",
                runtime_enabled=False,
                notes="Catalog entry only; use reviewer_agent for the deterministic PatchProposal reviewer.",
            ),
            AgentRoleDefinitionResponse(
                id="future_execution_agent",
                name="Future Execution Agent",
                category="execution",
                description="Placeholder for future specialist execution agents.",
                allowed_actions=[],
                forbidden_actions=["read_only", *FORBIDDEN_RUNTIME_ACTIONS],
                requires_policy=True,
                enabled=False,
                status="disabled",
                runtime_enabled=False,
                notes="Execution agents are intentionally disabled until an execution plane and approvals exist.",
            ),
        ]
