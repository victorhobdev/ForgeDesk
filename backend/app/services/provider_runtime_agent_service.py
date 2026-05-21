from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID

from app.core.config import Settings


PROVIDER_RUNTIME_AGENT_POLICY_VERSION = "provider-runtime-agent-alpha-v1"
PROVIDER_RUNTIME_AGENT_ROLE = "provider_runtime_agent"


class ProviderRuntimeClient(Protocol):
    async def run_structured(self, *, provider: str, agent_role: str, input_payload: dict[str, Any]) -> dict[str, Any]:
        ...


@dataclass(frozen=True)
class ProviderRuntimeAgentRunView:
    policy_version: str
    status: str
    agent_role: str
    provider: str
    task_id: UUID | None
    output_kind: str
    summary: str | None
    findings: list[str]
    recommendations: list[str]
    blockers: list[str]
    warnings: list[str]
    requires_review: bool
    applies_changes: bool
    calls_provider: bool
    uses_shell: bool
    uses_cli: bool
    writes_project_files: bool
    applies_patch: bool
    operates_git: bool
    merge_enabled: bool
    deploy_enabled: bool
    worker_scheduler_queue_enabled: bool
    sanitized_input_summary: dict[str, Any]
    sanitized_provider_output: dict[str, Any] | None


class ProviderRuntimeAgentService:
    def __init__(self, provider_client: ProviderRuntimeClient | None = None) -> None:
        self.provider_client = provider_client

    async def run(
        self,
        *,
        settings: Settings,
        confirm_provider_runtime: bool,
        agent_role: str,
        provider: str,
        task_id: UUID | None,
        input_payload: dict[str, Any],
        source_metadata: dict[str, Any] | None = None,
    ) -> ProviderRuntimeAgentRunView:
        input_summary = self._input_summary(input_payload, source_metadata_present=source_metadata is not None)
        blockers = self._blockers(
            settings=settings,
            confirm_provider_runtime=confirm_provider_runtime,
            agent_role=agent_role,
            provider=provider,
        )
        if blockers:
            return self._view(
                status="blocked",
                agent_role=agent_role,
                provider=provider,
                task_id=task_id,
                output_kind="none",
                summary=None,
                findings=[],
                recommendations=[],
                blockers=blockers,
                warnings=[],
                calls_provider=False,
                sanitized_input_summary=input_summary,
                sanitized_provider_output=None,
            )

        output = await self.provider_client.run_structured(
            provider=provider,
            agent_role=agent_role,
            input_payload=input_payload,
        )
        sanitized_output = self._sanitize_value(output, settings.omniroute_api_key)
        return self._view(
            status="succeeded",
            agent_role=agent_role,
            provider=provider,
            task_id=task_id,
            output_kind=str(sanitized_output.get("output_kind") or "structured_review"),
            summary=self._as_optional_str(sanitized_output.get("summary")),
            findings=self._as_str_list(sanitized_output.get("findings")),
            recommendations=self._as_str_list(sanitized_output.get("recommendations")),
            blockers=[],
            warnings=self._as_str_list(sanitized_output.get("warnings")),
            calls_provider=True,
            sanitized_input_summary=input_summary,
            sanitized_provider_output=sanitized_output,
        )

    def _blockers(
        self,
        *,
        settings: Settings,
        confirm_provider_runtime: bool,
        agent_role: str,
        provider: str,
    ) -> list[str]:
        blockers: list[str] = []
        if not confirm_provider_runtime:
            blockers.append("confirm_provider_runtime_required")
        if agent_role != PROVIDER_RUNTIME_AGENT_ROLE:
            blockers.append("provider_runtime_agent_role_required")
        if provider != "omniroute":
            blockers.append("provider_unsupported")
        if not settings.omniroute_api_key:
            blockers.append("provider_runtime_credentials_missing")
        if self.provider_client is None:
            blockers.append("provider_runtime_client_unavailable")
        return sorted(set(blockers))

    def _view(
        self,
        *,
        status: str,
        agent_role: str,
        provider: str,
        task_id: UUID | None,
        output_kind: str,
        summary: str | None,
        findings: list[str],
        recommendations: list[str],
        blockers: list[str],
        warnings: list[str],
        calls_provider: bool,
        sanitized_input_summary: dict[str, Any],
        sanitized_provider_output: dict[str, Any] | None,
    ) -> ProviderRuntimeAgentRunView:
        return ProviderRuntimeAgentRunView(
            policy_version=PROVIDER_RUNTIME_AGENT_POLICY_VERSION,
            status=status,
            agent_role=agent_role,
            provider=provider,
            task_id=task_id,
            output_kind=output_kind,
            summary=summary,
            findings=findings,
            recommendations=recommendations,
            blockers=blockers,
            warnings=warnings,
            requires_review=True,
            applies_changes=False,
            calls_provider=calls_provider,
            uses_shell=False,
            uses_cli=False,
            writes_project_files=False,
            applies_patch=False,
            operates_git=False,
            merge_enabled=False,
            deploy_enabled=False,
            worker_scheduler_queue_enabled=False,
            sanitized_input_summary=sanitized_input_summary,
            sanitized_provider_output=sanitized_provider_output,
        )

    def _input_summary(self, value: dict[str, Any], *, source_metadata_present: bool) -> dict[str, Any]:
        return {
            "top_level_keys": sorted(str(key) for key in value.keys()),
            "input_bytes_estimate": len(repr(value).encode("utf-8")),
            "source_metadata_present": source_metadata_present,
        }

    def _sanitize_value(self, value: Any, credential_secret: str | None) -> Any:
        if isinstance(value, dict):
            return {str(key): self._sanitize_value(item, credential_secret) for key, item in value.items()}
        if isinstance(value, list):
            return [self._sanitize_value(item, credential_secret) for item in value]
        if isinstance(value, str):
            return self._sanitize_text(value, credential_secret)
        return value

    def _sanitize_text(self, value: str, credential_secret: str | None) -> str:
        if credential_secret:
            return value.replace(credential_secret, "<redacted>")
        return value

    def _as_str_list(self, value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(item) for item in value]

    def _as_optional_str(self, value: Any) -> str | None:
        if value is None:
            return None
        return str(value)
