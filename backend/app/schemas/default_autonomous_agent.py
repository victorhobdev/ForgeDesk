from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


AutonomousAgentProviderMode = Literal["fake", "real"]
AutonomousAgentStatus = Literal["succeeded", "failed", "blocked", "needs_human"]
AutonomousAgentFinalStatus = Literal["success", "failed", "blocked", "needs_human"]
AutonomousAgentRetryAction = Literal["none", "retry_modified", "block", "needs_human"]


class AutonomousAgentPermissionsRequest(BaseModel):
    autonomous_agent_enabled: bool | None = None
    allow_file_write: bool | None = None
    allow_project_commands: bool | None = None
    allow_git_commit: bool | None = None
    allow_remote_pr: bool | None = None
    allow_merge: bool | None = None
    allow_deploy: bool | None = None
    max_iterations: int | None = Field(default=None, ge=1, le=10)
    command_timeout_seconds: int | None = Field(default=None, ge=1, le=600)
    max_files_read: int | None = Field(default=None, ge=1, le=100)
    max_files_changed: int | None = Field(default=None, ge=1, le=50)
    max_output_bytes: int | None = Field(default=None, ge=1000, le=200_000)


class AutonomousAgentFileEdit(BaseModel):
    path: str = Field(min_length=1, max_length=500)
    content: str = Field(max_length=2_000_000)


class AutonomousAgentFileCandidate(BaseModel):
    path: str
    reason: str
    score: int = 0
    size_bytes: int | None = None


class AutonomousAgentStep(BaseModel):
    id: str
    title: str
    kind: str
    status: str = "planned"
    summary: str = ""


class AutonomousAgentPlan(BaseModel):
    objective: str
    summary: str
    steps: list[AutonomousAgentStep] = Field(default_factory=list)
    file_candidates: list[AutonomousAgentFileCandidate] = Field(default_factory=list)
    validation_command: list[str] | None = None
    risks: list[str] = Field(default_factory=list)
    success_criteria: list[str] = Field(default_factory=list)


class ProviderAgentPlan(BaseModel):
    provider: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=200)
    is_fake: bool = False
    objective: str = Field(min_length=1, max_length=20_000)
    summary: str = Field(default="", max_length=4_000)
    steps: list[AutonomousAgentStep] = Field(default_factory=list, max_length=20)
    file_candidates: list[AutonomousAgentFileCandidate] = Field(default_factory=list, max_length=50)
    validation_command: list[str] | None = Field(default=None, min_length=1, max_length=10)
    risks: list[str] = Field(default_factory=list, max_length=20)
    success_criteria: list[str] = Field(default_factory=list, max_length=20)


class ProviderAgentEditProposal(BaseModel):
    provider: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=200)
    is_fake: bool = False
    summary: str = Field(default="", max_length=4_000)
    edits: list[AutonomousAgentFileEdit] = Field(default_factory=list, max_length=25)
    warnings: list[str] = Field(default_factory=list, max_length=20)


class AutonomousAgentEdit(BaseModel):
    path: str
    action: str
    summary: str
    diff: str = ""


class AutonomousAgentCommandResult(BaseModel):
    command: list[str]
    status: str
    returncode: int | None = None
    stdout: str = ""
    stderr: str = ""
    truncated: bool = False
    uses_shell: bool = False


class AutonomousAgentRetryDecision(BaseModel):
    iteration: int
    action: AutonomousAgentRetryAction
    reason: str
    next_action: str


class ProviderAgentCommandAnalysis(BaseModel):
    provider: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=200)
    is_fake: bool = False
    iteration: int
    summary: str = Field(default="", max_length=4_000)
    retryable: bool = False
    findings: list[str] = Field(default_factory=list, max_length=20)


class ProviderAgentRetryDecision(BaseModel):
    provider: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=200)
    is_fake: bool = False
    iteration: int
    action: AutonomousAgentRetryAction
    reason: str = Field(min_length=1, max_length=2_000)
    next_action: str = Field(min_length=1, max_length=500)
    edits: list[AutonomousAgentFileEdit] = Field(default_factory=list, max_length=25)
    warnings: list[str] = Field(default_factory=list, max_length=20)


class AutonomousAgentReview(BaseModel):
    related_to_task: bool
    files_make_sense: bool
    command_passed: bool | None = None
    blockers: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    next_action: str


class AutonomousAgentFinalResult(BaseModel):
    status: AutonomousAgentFinalStatus
    complete: bool
    summary: str
    files_changed: list[str] = Field(default_factory=list)
    tests_passed: bool | None = None
    test_summary: str = ""
    blockers: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    learnings: list[str] = Field(default_factory=list)
    next_action: str


class ProviderAgentReviewResult(BaseModel):
    provider: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=200)
    is_fake: bool = False
    review: AutonomousAgentReview
    final_result: AutonomousAgentFinalResult


class AutonomousAgentIteration(BaseModel):
    iteration: int
    phase: str
    status: str
    applied_edits: list[AutonomousAgentEdit] = Field(default_factory=list)
    command_result: AutonomousAgentCommandResult | None = None
    retry_decision: AutonomousAgentRetryDecision | None = None
    summary: str = ""


class RunDefaultAutonomousAgentRequest(BaseModel):
    provider_mode: AutonomousAgentProviderMode = "real"
    prompt: str | None = Field(default=None, max_length=20_000)
    read_paths: list[str] = Field(default_factory=list, max_length=50)
    discovery_terms: list[str] = Field(default_factory=list, max_length=20)
    discovery_extensions: list[str] = Field(default_factory=list, max_length=20)
    file_edits: list[AutonomousAgentFileEdit] = Field(default_factory=list, max_length=25)
    fallback_file_edits: list[AutonomousAgentFileEdit] = Field(default_factory=list, max_length=25)
    command: list[str] | None = Field(default=None, min_length=1, max_length=10)
    max_iterations: int | None = Field(default=None, ge=1, le=10)
    apply_provider_edits: bool = False
    permissions: AutonomousAgentPermissionsRequest = Field(default_factory=AutonomousAgentPermissionsRequest)
    source_metadata: dict[str, Any] | None = None


class DefaultAutonomousAgentInvocationResponse(BaseModel):
    id: UUID
    task_id: UUID
    project_id: UUID
    policy_version: str
    provider_mode: str
    provider: dict[str, Any] | None = None
    provider_dry_run: bool | None = None
    provider_edits_applied: bool | None = None
    status: AutonomousAgentStatus
    context_hash: str
    plan: dict[str, Any]
    permissions: dict[str, Any]
    files_read: list[dict[str, Any]]
    file_candidates: list[dict[str, Any]]
    files_changed: list[dict[str, Any]]
    command_runs: list[dict[str, Any]]
    iterations_detail: list[dict[str, Any]]
    retry_decisions: list[dict[str, Any]]
    provider_generated_edits: list[dict[str, Any]] = Field(default_factory=list)
    provider_retry_decisions: list[dict[str, Any]] = Field(default_factory=list)
    review: dict[str, Any]
    final_result: dict[str, Any]
    iterations: int
    max_iterations: int
    diff_summary: str
    logs: list[dict[str, Any]]
    artifacts: list[dict[str, Any]]
    blockers: list[str]
    warnings: list[str]
    started_at: datetime
    finished_at: datetime
    created_at: datetime
    updated_at: datetime
