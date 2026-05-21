from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


ExecutionIntentStatus = Literal["draft", "requested", "approved_for_planning", "blocked", "cancelled"]
ExecutionValidityStatus = Literal["current", "stale"]
ExecutionAttemptStatus = Literal["created", "succeeded", "failed", "blocked"]
ExecutionResultStatus = Literal["succeeded", "failed", "blocked"]
ExecutionLogLevel = Literal["info", "warning", "error"]
ExecutionArtifactKind = Literal[
    "context_snapshot",
    "runtime_metadata",
    "tool_output",
    "diagnostic_report",
    "patch_proposal_diff",
    "patch_application_backup",
    "patch_application_result",
    "patch_review_report",
    "local_check_report",
    "git_delivery_rollback_report",
    "remote_pr_push_report",
    "remote_pr_creation_report",
    "remote_pr_merge_report",
]
ExecutionApprovalDecision = Literal["approved_for_planning", "not_eligible", "needs_human", "blocked"]
ExecutionApprovalScope = Literal["planning_only"]
ExecutionPermissionDecision = Literal[
    "allowed_for_planning",
    "requires_human_approval",
    "blocked",
    "out_of_scope",
]
ExecutionSourceType = Literal["manual", "internal_validator", "provider", "system", "future_agent"]
PatchProposalStatus = Literal[
    "proposed",
    "needs_review",
    "rejected",
    "accepted_for_application_later",
    "stale",
]
PatchApplicationStatus = Literal["applied", "failed", "blocked", "rolled_back", "rollback_partial", "rollback_failed"]
PatchReviewDecision = Literal["approved", "rejected", "needs_human", "blocked"]
AgentAssignmentStatus = Literal["assigned", "completed", "blocked", "conflict"]
AgentOwnershipKind = Literal["path", "task_block", "capability"]
AgentConflictStatus = Literal["open", "resolved"]
GitDeliveryStatus = Literal["committed", "blocked", "failed"]
LocalCheckRunStatus = Literal["succeeded", "failed", "blocked"]
LocalCheckTargetType = Literal["patch_application", "git_delivery"]
GitDeliveryRollbackStatus = Literal["reverted", "blocked", "failed"]
RemotePullRequestStatus = Literal[
    "draft",
    "blocked",
    "prepared",
    "remote_validated",
    "ready_for_remote_creation",
    "remote_creation_not_enabled",
    "push_ready",
    "push_blocked",
    "push_in_progress",
    "pushed",
    "push_failed",
    "push_uncertain",
    "pr_creation_blocked",
    "pr_creation_in_progress",
    "pr_created",
    "pr_already_exists",
    "pr_creation_failed",
    "pr_creation_uncertain",
    "manual_cleanup_required",
    "remote_branch_residual",
    "merge_blocked",
    "merge_in_progress",
    "merged",
    "merge_failed",
    "merge_uncertain",
    "failed",
]
RemoteValidationStatus = Literal["not_checked", "validated", "blocked", "partial", "unsupported", "failed"]
RemotePrCreationStatus = Literal[
    "not_started",
    "blocked",
    "in_progress",
    "created",
    "already_exists",
    "failed",
    "uncertain",
]
RemotePrMergeStatus = Literal[
    "merge_not_ready",
    "merge_ready",
    "merge_blocked",
    "merge_in_progress",
    "merged",
    "merge_failed",
    "merge_uncertain",
    "manual_cleanup_required",
]
RemotePrMergeMethod = Literal["squash"]


class CreateExecutionRequestIntentRequest(BaseModel):
    requested_action_class: str = Field(default="read_only", min_length=1, max_length=100)
    source_metadata: dict[str, Any] | None = None


class ExecutionApprovalRecordResponse(BaseModel):
    id: UUID
    task_id: UUID
    project_id: UUID
    requested_action_class: str
    decision: ExecutionApprovalDecision
    approval_scope: ExecutionApprovalScope
    permission_decision: ExecutionPermissionDecision
    permission_policy_version: str
    context_snapshot: dict[str, Any]
    context_snapshot_hash: str
    missing_requirements: list[str]
    blocking_reasons: list[str]
    validity_status: ExecutionValidityStatus
    source_type: ExecutionSourceType
    source_name: str | None
    source_metadata: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class ExecutionRequestResponse(BaseModel):
    id: UUID
    task_id: UUID
    project_id: UUID
    execution_approval_record_id: UUID
    requested_action_class: str
    approved_context_hash: str
    status: ExecutionIntentStatus
    validity_status: ExecutionValidityStatus
    source_type: ExecutionSourceType
    source_name: str | None
    source_metadata: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class ExecutionOperationResponse(BaseModel):
    id: UUID
    execution_request_id: UUID
    execution_approval_record_id: UUID
    task_id: UUID
    project_id: UUID
    requested_action_class: str
    approved_context_hash: str
    dry_run_snapshot: dict[str, Any] | None
    dry_run_snapshot_hash: str | None
    status: ExecutionIntentStatus
    validity_status: ExecutionValidityStatus
    source_type: ExecutionSourceType
    source_name: str | None
    source_metadata: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class ExecutionIntentStaleFlagsResponse(BaseModel):
    current_context_hash: str
    approved_context_hash: str
    approval_record_stale: bool
    request_stale: bool
    operation_stale: bool
    effective_stale: bool


class ExecutionIntentResponse(BaseModel):
    request: ExecutionRequestResponse
    approval_record: ExecutionApprovalRecordResponse
    planned_operation: ExecutionOperationResponse
    stale_flags: ExecutionIntentStaleFlagsResponse
    calls_runtime: bool = False
    creates_attempt: bool = False
    creates_result: bool = False
    uses_shell: bool = False
    uses_git: bool = False
    uses_agents: bool = False
    uses_queue: bool = False


class CreateExecutionAttemptRequest(BaseModel):
    source_metadata: dict[str, Any] | None = None


class ExecutionAttemptResponse(BaseModel):
    id: UUID
    execution_request_id: UUID
    execution_operation_id: UUID
    execution_approval_record_id: UUID
    task_id: UUID
    project_id: UUID
    requested_action_class: str
    approved_context_hash: str
    current_context_hash: str
    runtime_policy_version: str
    sandbox_root: str
    status: ExecutionAttemptStatus
    failure_reason: str | None
    metadata: dict[str, Any] | None
    started_at: datetime
    finished_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ExecutionResultResponse(BaseModel):
    id: UUID
    execution_attempt_id: UUID
    task_id: UUID
    project_id: UUID
    status: ExecutionResultStatus
    summary: str
    error_message: str | None
    metadata: dict[str, Any] | None
    created_at: datetime


class ExecutionLogResponse(BaseModel):
    id: UUID
    execution_attempt_id: UUID
    sequence: int
    level: ExecutionLogLevel
    message: str
    metadata: dict[str, Any] | None
    created_at: datetime


class ExecutionArtifactResponse(BaseModel):
    id: UUID
    execution_attempt_id: UUID
    task_id: UUID
    project_id: UUID
    kind: ExecutionArtifactKind
    name: str
    path: str
    content_type: str
    size_bytes: int
    sha256: str
    metadata: dict[str, Any] | None
    created_at: datetime


class RuntimeAlphaPreflightResponse(BaseModel):
    allowed: bool
    blockers: list[str]
    policy_version: str
    runtime_enabled: bool
    sandbox_required: bool
    logs_required: bool
    artifacts_required: bool
    working_tree_write_allowed: bool
    shell_allowed: bool
    git_allowed: bool
    network_allowed: bool
    secrets_allowed: bool
    queue_allowed: bool
    patch_application_allowed: bool


class ExecutionAttemptDetailResponse(BaseModel):
    attempt: ExecutionAttemptResponse
    result: ExecutionResultResponse | None
    logs: list[ExecutionLogResponse]
    artifacts: list[ExecutionArtifactResponse]
    preflight: RuntimeAlphaPreflightResponse
    calls_runtime: bool = True
    uses_shell: bool = False
    uses_git: bool = False
    uses_agents: bool = False
    uses_queue: bool = False
    writes_working_tree: bool = False
    applies_patch: bool = False


class CreatePatchProposalRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    summary: str = ""
    unified_diff: str = Field(min_length=1)
    allowed_paths: list[str] | None = None
    source_metadata: dict[str, Any] | None = None


class UpdatePatchProposalReviewStatusRequest(BaseModel):
    status: Literal["needs_review", "rejected", "accepted_for_application_later"]
    reason: str | None = None


class PatchProposalResponse(BaseModel):
    id: UUID
    task_id: UUID
    project_id: UUID
    execution_request_id: UUID
    execution_operation_id: UUID
    execution_attempt_id: UUID
    execution_result_id: UUID
    execution_artifact_id: UUID
    context_hash: str
    current_context_hash: str
    effective_stale: bool
    status: PatchProposalStatus
    title: str
    summary: str
    diff_sha256: str
    diff_size_bytes: int
    file_count: int
    changed_paths: list[str]
    allowed_paths: list[str]
    metadata: dict[str, Any] | None
    artifact: ExecutionArtifactResponse
    applies_patch: bool = False
    writes_working_tree: bool = False
    uses_git: bool = False
    created_at: datetime
    updated_at: datetime


class CreatePatchApplicationRequest(BaseModel):
    approved_for_application: bool
    approved_by: str = Field(min_length=1, max_length=255)
    source_metadata: dict[str, Any] | None = None


class RollbackPatchApplicationRequest(BaseModel):
    approved_for_rollback: bool
    approved_by: str = Field(min_length=1, max_length=255)


class PatchApplicationResponse(BaseModel):
    id: UUID
    patch_proposal_id: UUID
    task_id: UUID
    project_id: UUID
    execution_attempt_id: UUID
    execution_result_id: UUID
    patch_artifact_id: UUID
    backup_artifact_id: UUID | None
    result_artifact_id: UUID | None
    rollback_artifact_id: UUID | None
    context_hash: str
    current_context_hash: str
    effective_stale: bool
    status: PatchApplicationStatus
    approved_by: str
    changed_paths: list[str]
    rollback_available: bool
    rollback_performed: bool
    metadata: dict[str, Any] | None
    patch_artifact: ExecutionArtifactResponse
    backup_artifact: ExecutionArtifactResponse | None
    result_artifact: ExecutionArtifactResponse | None
    rollback_artifact: ExecutionArtifactResponse | None
    uses_git: bool = False
    uses_shell: bool = False
    deploys: bool = False
    created_at: datetime
    updated_at: datetime


class CreatePatchReviewRequest(BaseModel):
    reviewer_role: str = Field(default="reviewer_agent", min_length=1, max_length=100)
    source_metadata: dict[str, Any] | None = None


class PatchReviewResponse(BaseModel):
    id: UUID
    patch_proposal_id: UUID
    task_id: UUID
    project_id: UUID
    execution_attempt_id: UUID
    execution_result_id: UUID
    review_artifact_id: UUID
    context_hash: str
    current_context_hash: str
    effective_stale: bool
    reviewer_role: str
    decision: PatchReviewDecision
    recommended_proposal_status: PatchProposalStatus
    findings: list[dict[str, Any]]
    metadata: dict[str, Any] | None
    proposal_status_after_review: PatchProposalStatus
    review_artifact: ExecutionArtifactResponse
    applies_patch: bool = False
    uses_git: bool = False
    uses_provider: bool = False
    created_at: datetime


class CreateAgentAssignmentRequest(BaseModel):
    role: str = Field(min_length=1, max_length=100)
    capability: str = Field(min_length=1, max_length=100)
    ownership_kind: AgentOwnershipKind
    owned_paths: list[str] = Field(default_factory=list)
    task_block_ids: list[str] = Field(default_factory=list)
    depends_on: list[str] = Field(default_factory=list)
    source_metadata: dict[str, Any] | None = None


class ResolveAgentConflictRequest(BaseModel):
    resolution_note: str = Field(min_length=1)


class AgentConflictResponse(BaseModel):
    id: UUID
    task_id: UUID
    project_id: UUID
    assignment_id: UUID
    conflicting_assignment_id: UUID
    conflict_type: str
    paths: list[str]
    status: AgentConflictStatus
    resolution_metadata: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class AgentAssignmentResponse(BaseModel):
    id: UUID
    task_id: UUID
    project_id: UUID
    context_hash: str
    current_context_hash: str
    effective_stale: bool
    role: str
    capability: str
    ownership_kind: AgentOwnershipKind
    owned_paths: list[str]
    task_block_ids: list[str]
    depends_on: list[str]
    status: AgentAssignmentStatus
    metadata: dict[str, Any] | None
    conflicts: list[AgentConflictResponse]
    uses_scheduler: bool = False
    uses_git: bool = False
    applies_patch: bool = False
    created_at: datetime
    updated_at: datetime


class CreateGitDeliveryRequest(BaseModel):
    approved_for_git: bool
    branch_name: str | None = Field(default=None, max_length=255)
    commit_message: str = Field(min_length=1)
    run_local_tests: bool = False


class GitDeliveryResponse(BaseModel):
    id: UUID
    patch_application_id: UUID
    patch_proposal_id: UUID
    task_id: UUID
    project_id: UUID
    context_hash: str
    current_context_hash: str
    effective_stale: bool
    status: GitDeliveryStatus
    branch_name: str
    commit_sha: str | None
    commit_message: str
    changed_paths: list[str]
    metadata: dict[str, Any] | None
    pushes: bool = False
    creates_remote_pr: bool = False
    deploys: bool = False
    created_at: datetime
    updated_at: datetime


class GovernedDeliveryNodeResponse(BaseModel):
    id: UUID
    kind: str
    status: str
    parent_ids: list[UUID]
    context_hash: str | None = None
    effective_stale: bool | None = None
    summary: str | None = None
    metadata: dict[str, Any] | None = None
    created_at: datetime | None = None


class GovernedDeliveryLineageResponse(BaseModel):
    task_id: UUID
    project_id: UUID
    milestone_name: str
    current_context_hash: str
    nodes: list[GovernedDeliveryNodeResponse]
    links: list[dict[str, Any]]
    remote_actions_enabled: bool = False
    shell_allowed: bool = False
    deploy_allowed: bool = False


class GuidedDeliveryFlowResponse(BaseModel):
    task_id: UUID
    project_id: UUID
    current_context_hash: str
    flow_stage: str
    current_stage: str
    next_action: str
    next_action_label: str
    recommended_step: str
    task: dict[str, Any]
    available_actions: list[dict[str, Any]]
    blocked_actions: list[dict[str, Any]]
    blockers: list[str]
    warnings: list[str]
    references: dict[str, Any]
    lineage_summary: dict[str, Any]
    artifact_refs: list[dict[str, Any]]
    log_refs: list[dict[str, Any]]
    patch_proposal_status: str | None = None
    patch_review_status: str | None = None
    patch_application_status: str | None = None
    local_check_status: str | None = None
    git_delivery_status: str | None = None
    remote_pr_status: str | None = None
    push_status: str | None = None
    pr_creation_status: str | None = None
    pr_url: str | None = None
    pr_number: int | None = None
    pr_remote_state: str | None = None
    pr_review_status: str | None = None
    pr_checks_status: str | None = None
    remote_status_snapshot: dict[str, Any] | None = None
    autonomous_agent_status: str | None = None
    autonomous_agent_provider: dict[str, Any] | None = None
    autonomous_agent_provider_dry_run: bool | None = None
    autonomous_agent_provider_edits_applied: bool | None = None
    autonomous_agent_plan: dict[str, Any] | None = None
    autonomous_agent_file_candidates: list[dict[str, Any]] = Field(default_factory=list)
    autonomous_agent_files_read: list[dict[str, Any]] = Field(default_factory=list)
    autonomous_agent_files_changed: list[dict[str, Any]] = Field(default_factory=list)
    autonomous_agent_command_runs: list[dict[str, Any]] = Field(default_factory=list)
    autonomous_agent_iterations_detail: list[dict[str, Any]] = Field(default_factory=list)
    autonomous_agent_retry_decisions: list[dict[str, Any]] = Field(default_factory=list)
    autonomous_agent_provider_generated_edits: list[dict[str, Any]] = Field(default_factory=list)
    autonomous_agent_provider_retry_decisions: list[dict[str, Any]] = Field(default_factory=list)
    autonomous_agent_review: dict[str, Any] | None = None
    autonomous_agent_final_result: dict[str, Any] | None = None
    autonomous_agent_iterations: int | None = None
    autonomous_agent_diff_summary: str | None = None
    remote_actions_enabled: bool = False
    shell_allowed: bool = False
    deploy_allowed: bool = False
    merge_enabled: bool = False
    deploy_enabled: bool = False
    shell_enabled: bool = False
    worker_scheduler_enabled: bool = False


class CreateLocalCheckRunRequest(BaseModel):
    check_name: str = Field(min_length=1, max_length=100)
    source_metadata: dict[str, Any] | None = None


class LocalCheckRunResponse(BaseModel):
    id: UUID
    task_id: UUID
    project_id: UUID
    patch_application_id: UUID | None
    git_delivery_id: UUID | None
    execution_attempt_id: UUID
    execution_result_id: UUID
    check_artifact_id: UUID
    context_hash: str
    current_context_hash: str
    effective_stale: bool
    target_type: LocalCheckTargetType
    check_name: str
    status: LocalCheckRunStatus
    summary: str
    metadata: dict[str, Any] | None
    artifact: ExecutionArtifactResponse
    uses_shell: bool = False
    uses_git: bool = False
    created_at: datetime


class CreateGitDeliveryRollbackRequest(BaseModel):
    approved_for_rollback: bool
    approved_by: str = Field(min_length=1, max_length=255)
    source_metadata: dict[str, Any] | None = None


class PrepareRemotePullRequest(BaseModel):
    remote_name: str = Field(default="origin", min_length=1, max_length=100)
    target_branch: str = Field(min_length=1, max_length=255)
    source_metadata: dict[str, Any] | None = None


class ValidateRemotePullRequest(BaseModel):
    remote_name: str = Field(default="origin", min_length=1, max_length=100)
    target_branch: str = Field(min_length=1, max_length=255)
    source_metadata: dict[str, Any] | None = None


class PushRemotePullRequest(BaseModel):
    confirm_remote_mutation: bool
    remote_pr_id: UUID
    git_delivery_id: UUID
    expected_commit_sha: str = Field(min_length=40, max_length=64)
    expected_source_branch: str = Field(min_length=1, max_length=255)
    expected_target_branch: str = Field(min_length=1, max_length=255)
    expected_remote_name: str = Field(min_length=1, max_length=100)
    confirmation_phrase: str = Field(min_length=1, max_length=255)
    source_metadata: dict[str, Any] | None = None


class CreateRemotePullRequestPr(BaseModel):
    confirm_remote_pr_creation: bool
    remote_pr_id: UUID
    git_delivery_id: UUID
    expected_remote_branch: str = Field(min_length=1, max_length=255)
    expected_remote_commit_sha: str = Field(min_length=40, max_length=64)
    expected_target_branch: str = Field(min_length=1, max_length=255)
    expected_provider: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1, max_length=20000)
    confirmation_phrase: str = Field(min_length=1, max_length=255)
    source_metadata: dict[str, Any] | None = None


class RefreshRemotePullRequestStatus(BaseModel):
    source_metadata: dict[str, Any] | None = None


class MergeRemotePullRequest(BaseModel):
    confirm_remote_merge: bool
    expected_remote_pr_id: UUID
    expected_pr_number: int
    expected_source_branch: str = Field(min_length=1, max_length=255)
    expected_target_branch: str = Field(min_length=1, max_length=255)
    expected_head_sha: str = Field(min_length=40, max_length=64)
    expected_merge_method: RemotePrMergeMethod = "squash"
    confirmation_phrase: str = Field(min_length=1, max_length=255)
    source_metadata: dict[str, Any] | None = None


class ReconcileRemotePullRequest(BaseModel):
    source_metadata: dict[str, Any] | None = None


class ResolveRemotePrManualCleanup(BaseModel):
    confirm_manual_resolution: bool
    remote_pr_id: UUID
    resolution_note: str = Field(min_length=1, max_length=2000)
    resolved_by: str = Field(min_length=1, max_length=255)
    confirmation_phrase: str = Field(min_length=1, max_length=255)
    source_metadata: dict[str, Any] | None = None


class GitDeliveryRollbackResponse(BaseModel):
    id: UUID
    git_delivery_id: UUID
    patch_application_id: UUID
    patch_proposal_id: UUID
    task_id: UUID
    project_id: UUID
    rollback_artifact_id: UUID | None
    context_hash: str
    current_context_hash: str
    effective_stale: bool
    status: GitDeliveryRollbackStatus
    branch_name: str
    original_commit_sha: str
    revert_commit_sha: str | None
    approved_by: str
    changed_paths: list[str]
    metadata: dict[str, Any] | None
    rollback_artifact: ExecutionArtifactResponse | None
    pushes: bool = False
    creates_remote_pr: bool = False
    deploys: bool = False
    created_at: datetime
    updated_at: datetime


class RemotePrReadinessResponse(BaseModel):
    git_delivery_id: UUID
    task_id: UUID
    project_id: UUID
    branch_name: str
    commit_sha: str | None
    current_context_hash: str
    delivery_context_hash: str
    effective_stale: bool
    credential_present: bool
    credential_configured: bool
    credential_validated_remotely: bool = False
    remote_permission_validated: bool = False
    credential_provider_name: str | None
    credential_masked_identifier: str | None
    readiness_scope: str
    warning: str
    remote_name: str
    remote_url_sanitized: str | None
    source_branch: str
    target_branch: str | None
    target_branch_validated_remotely: bool = False
    source_branch_conflict_checked: bool = False
    remote_validation_scope: str | None = None
    remote_validation_status: RemoteValidationStatus = "not_checked"
    remote_validation_checked_at: datetime | None = None
    remote_validation_warnings: list[str] = Field(default_factory=list)
    remote_validation_blockers: list[str] = Field(default_factory=list)
    calls_remote: bool = False
    mutates_remote: bool = False
    uses_shell: bool = False
    ready: bool
    blockers: list[str]
    checks: dict[str, Any]
    pushes: bool = False
    creates_remote_pr: bool = False
    deploys: bool = False


class RemotePullRequestResponse(BaseModel):
    id: UUID
    git_delivery_id: UUID
    task_id: UUID
    project_id: UUID
    status: RemotePullRequestStatus
    readiness_snapshot: dict[str, Any]
    context_hash: str
    current_context_hash: str
    effective_stale: bool
    remote_name: str
    remote_url_sanitized: str | None
    source_branch: str
    target_branch: str | None
    commit_sha: str | None
    credential_provider_name: str | None
    credential_masked_identifier: str | None
    credential_configured: bool
    credential_validated_remotely: bool = False
    remote_permission_validated: bool = False
    target_branch_validated_remotely: bool = False
    source_branch_conflict_checked: bool = False
    remote_validation_scope: str | None = None
    remote_validation_status: RemoteValidationStatus = "not_checked"
    remote_validation_snapshot: dict[str, Any] | None = None
    remote_validation_checked_at: datetime | None
    push_performed: bool = False
    pushed_at: datetime | None = None
    remote_branch: str | None = None
    remote_commit_sha: str | None = None
    push_status: str = "not_pushed"
    remote_branch_residual: bool = False
    push_artifact_id: UUID | None = None
    push_artifact: ExecutionArtifactResponse | None = None
    provider: str | None = None
    pr_created: bool = False
    pr_created_at: datetime | None = None
    pr_url: str | None
    pr_number: int | None
    remote_pr_id: str | None
    pr_title: str | None = None
    pr_body_artifact_id: UUID | None = None
    pr_body_artifact: ExecutionArtifactResponse | None = None
    pr_creation_status: RemotePrCreationStatus = "not_started"
    pr_remote_state: str | None = None
    pr_merged: bool = False
    pr_review_status: str | None = None
    pr_checks_status: str | None = None
    pr_status_snapshot: dict[str, Any] | None = None
    pr_status_checked_at: datetime | None = None
    reconciliation_status: str = "not_checked"
    reconciliation_snapshot: dict[str, Any] | None = None
    reconciliation_checked_at: datetime | None = None
    reconciliation_remote_branch_exists: bool | None = None
    manual_resolution_note: str | None = None
    manual_resolved_at: datetime | None = None
    manual_resolved_by: str | None = None
    merge_status: RemotePrMergeStatus = "merge_not_ready"
    merge_method: str | None = None
    merge_commit_sha: str | None = None
    merged_at: datetime | None = None
    merge_snapshot: dict[str, Any] | None = None
    merge_checked_at: datetime | None = None
    merge_artifact_id: UUID | None = None
    merge_artifact: ExecutionArtifactResponse | None = None
    failure_stage: str | None
    failure_reason: str | None
    manual_cleanup_required: bool
    metadata: dict[str, Any] | None
    calls_remote: bool = False
    mutates_remote: bool = False
    uses_shell: bool = False
    pushes: bool = False
    creates_remote_pr: bool = False
    deploys: bool = False
    remote_creation_enabled: bool = False
    created_at: datetime
    updated_at: datetime


class RemotePrMergeReadinessResponse(BaseModel):
    remote_pr_id: UUID
    git_delivery_id: UUID
    task_id: UUID
    project_id: UUID
    policy_version: str
    status: str
    merge_enabled: bool = False
    merge_action_available: bool = False
    deploy_enabled: bool = False
    blockers: list[str]
    warnings: list[str]
    checks: dict[str, Any]
    required_checks: list[str] = Field(default_factory=list)
    required_reviews: list[str] = Field(default_factory=list)
    latest_remote_status_snapshot: dict[str, Any] | None = None
    expected_head_sha: str | None = None
    source_branch: str | None = None
    target_branch: str | None = None
    allowed_merge_methods: list[RemotePrMergeMethod] = Field(default_factory=list)
    default_merge_method: RemotePrMergeMethod = "squash"
    confirmation_required: bool = True
    confirmation_phrase: str | None = None
    pr_url: str | None = None
    pr_number: int | None = None
    pr_remote_state: str | None = None
    pr_merged: bool = False
    pr_review_status: str | None = None
    pr_checks_status: str | None = None
    pr_status_checked_at: datetime | None = None
    calls_remote: bool = False
    mutates_remote: bool = False
    uses_shell: bool = False
    uses_cli: bool = False
    pushes: bool = False
    creates_remote_pr: bool = False
    deploys: bool = False


class RemotePrMergeResponse(BaseModel):
    remote_pr_id: UUID
    git_delivery_id: UUID
    task_id: UUID
    project_id: UUID
    policy_version: str
    status: str
    merge_status: RemotePrMergeStatus
    merge_method: str | None = None
    merge_commit_sha: str | None = None
    merged_at: datetime | None = None
    merge_snapshot: dict[str, Any] | None = None
    merge_checked_at: datetime | None = None
    merge_artifact: ExecutionArtifactResponse | None = None
    blockers: list[str]
    warnings: list[str]
    calls_remote: bool = False
    mutates_remote: bool = False
    uses_shell: bool = False
    uses_cli: bool = False
    pushes: bool = False
    creates_remote_pr: bool = False
    deploys: bool = False
