from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ProviderRuntimeAgentRunRequest(BaseModel):
    confirm_provider_runtime: bool
    agent_role: str = Field(default="provider_runtime_agent", min_length=1, max_length=100)
    provider: str = Field(default="omniroute", min_length=1, max_length=100)
    task_id: UUID | None = None
    input: dict[str, Any] = Field(default_factory=dict)
    source_metadata: dict[str, Any] | None = None


class ProviderRuntimeAgentRunResponse(BaseModel):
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
    sanitized_provider_output: dict[str, Any] | None = None
