from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


TaskStatus = Literal[
    "received",
    "qualifying",
    "ready_for_briefing",
    "briefing_ready",
    "blocked",
    "needs_human",
    "cancelled",
]
BriefingStatus = Literal["draft", "ready", "approved", "needs_revision"]
GateName = Literal["qualification", "briefing", "risk", "decomposition", "execution_strategy"]
GateDecisionValue = Literal["continue", "ask_user", "needs_human", "blocked"]
GateDecisionStatus = Literal["active", "superseded"]
GateDecisionSourceType = Literal["manual", "internal_validator", "provider", "system", "future_agent"]
TaskBlockStatus = Literal["planned", "blocked", "skipped"]
TaskExecutionPlanStatus = Literal["draft", "ready", "needs_revision", "blocked"]
PermissionActionClass = Literal[
    "read_only",
    "read_project_metadata",
    "read_project_files",
    "file_read",
    "write_project_files",
    "file_write",
    "run_tests",
    "run_commands",
    "run_arbitrary_command",
    "git_status",
    "git_diff",
    "git_read",
    "git_branch",
    "git_commit",
    "git_push",
    "git_write",
    "network_access",
    "network",
    "secret_access",
    "secrets_access",
    "deploy",
    "rollback",
    "external_executor",
]
PermissionDecision = Literal[
    "allowed_for_planning",
    "requires_human_approval",
    "blocked",
    "out_of_scope",
]


class CreateTaskRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    original_request: str = Field(min_length=1)


class TaskResponse(BaseModel):
    id: UUID
    project_id: UUID
    title: str
    original_request: str
    status: TaskStatus
    created_at: datetime
    updated_at: datetime
    closed_at: datetime | None


class CreateBriefingRequest(BaseModel):
    objective: str = ""
    included_scope: str = ""
    excluded_scope: str = ""
    affected_users: str = ""
    expected_flow: str = ""
    rules_and_exceptions: str = ""
    integrations: str = ""
    acceptance_criteria: str = ""
    open_questions: str = ""
    assumptions: str = ""
    risks: str = ""
    status: BriefingStatus = "draft"


class BriefingResponse(BaseModel):
    id: UUID
    task_id: UUID
    objective: str
    included_scope: str
    excluded_scope: str
    affected_users: str
    expected_flow: str
    rules_and_exceptions: str
    integrations: str
    acceptance_criteria: str
    open_questions: str
    assumptions: str
    risks: str
    status: BriefingStatus
    revision: int
    created_at: datetime
    updated_at: datetime


class CreateTaskBlockRequest(BaseModel):
    title: str = Field(default="", max_length=255)
    description: str = ""
    area: str = Field(default="", max_length=100)
    order_index: int = 0
    depends_on: str = ""
    acceptance_criteria: str = ""
    status: TaskBlockStatus = "planned"


class TaskBlockResponse(BaseModel):
    id: UUID
    task_id: UUID
    title: str
    description: str
    area: str
    order_index: int
    depends_on: str
    acceptance_criteria: str
    status: TaskBlockStatus
    revision: int
    created_at: datetime
    updated_at: datetime


class CreateTaskExecutionPlanRequest(BaseModel):
    strategy_summary: str = ""
    required_agent_roles: str = ""
    block_order: str = ""
    risk_notes: str = ""
    human_approval_required: bool = False
    status: TaskExecutionPlanStatus = "draft"


class TaskExecutionPlanResponse(BaseModel):
    id: UUID
    task_id: UUID
    strategy_summary: str
    required_agent_roles: str
    block_order: str
    risk_notes: str
    human_approval_required: bool
    status: TaskExecutionPlanStatus
    revision: int
    created_at: datetime
    updated_at: datetime


class CreateGateDecisionRequest(BaseModel):
    gate: GateName
    decision: GateDecisionValue
    reason: str = ""
    questions: str = ""
    evidence: str = ""


class GateDecisionResponse(BaseModel):
    id: UUID
    task_id: UUID
    gate: GateName
    decision: GateDecisionValue
    reason: str
    questions: str
    evidence: str
    status: GateDecisionStatus
    superseded_at: datetime | None
    superseded_reason: str | None
    context_snapshot: dict[str, Any] | None
    context_snapshot_hash: str | None
    source_type: GateDecisionSourceType
    source_name: str | None
    source_metadata: dict[str, Any] | None
    created_at: datetime


class TaskEventResponse(BaseModel):
    id: UUID
    task_id: UUID
    project_id: UUID | None
    event_type: str
    message: str
    entity_type: str | None
    entity_id: UUID | None
    metadata: dict[str, Any] | None
    source_type: GateDecisionSourceType | None
    source_name: str | None
    created_at: datetime


class TaskContextProjectResponse(BaseModel):
    id: UUID
    name: str
    host_path: str
    container_path: str
    description: str | None


class TaskContextActiveGatesResponse(BaseModel):
    qualification: GateDecisionResponse | None = None
    briefing: GateDecisionResponse | None = None
    risk: GateDecisionResponse | None = None
    decomposition: GateDecisionResponse | None = None
    execution_strategy: GateDecisionResponse | None = None


class TaskContextSupersededGatesSummaryResponse(BaseModel):
    qualification: int = 0
    briefing: int = 0
    risk: int = 0
    decomposition: int = 0
    execution_strategy: int = 0


class TaskContextReadinessResponse(BaseModel):
    has_briefing: bool
    has_active_briefing_continue: bool
    has_task_blocks: bool
    has_active_decomposition_continue: bool
    has_execution_plan: bool
    has_active_execution_strategy_continue: bool


class TaskContextExecutionReadinessResponse(BaseModel):
    is_candidate: bool
    missing_requirements: list[str]
    blocking_reasons: list[str]
    requires_human_approval: bool
    has_required_gates: bool
    has_policy_clearance: bool


class TaskContextResponse(BaseModel):
    project: TaskContextProjectResponse
    task: TaskResponse
    briefing: BriefingResponse | None
    active_gates: TaskContextActiveGatesResponse
    superseded_gates_summary: TaskContextSupersededGatesSummaryResponse
    task_blocks: list[TaskBlockResponse]
    execution_plan: TaskExecutionPlanResponse | None
    readiness: TaskContextReadinessResponse
    execution_readiness: TaskContextExecutionReadinessResponse


class TaskQualificationResponse(BaseModel):
    task: TaskResponse
    gate_decision: GateDecisionResponse


class BriefingValidationResponse(BaseModel):
    task: TaskResponse
    gate_decision: GateDecisionResponse


class DecompositionValidationResponse(BaseModel):
    task: TaskResponse
    gate_decision: GateDecisionResponse


class ExecutionStrategyValidationResponse(BaseModel):
    task: TaskResponse
    gate_decision: GateDecisionResponse


class RiskValidationResponse(BaseModel):
    task: TaskResponse
    gate_decision: GateDecisionResponse


class PermissionPreviewRequest(BaseModel):
    action_class: str = Field(min_length=1)


class PermissionPreviewResponse(BaseModel):
    task_id: UUID
    action_class: str
    decision: PermissionDecision
    reason: str
    requires_human_approval: bool
    is_destructive: bool
    execution_readiness_candidate: bool
    uses_execution_readiness_as_authority: bool
    requires_sandbox: bool
    requires_logging: bool
    requires_rollback_plan: bool
    allowed_in_dry_run: bool
    allowed_in_current_runtime: bool
    policy_version: str
