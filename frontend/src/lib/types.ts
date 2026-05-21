export interface HealthDependencyStatus {
  status: 'ok' | 'error' | 'disabled' | string;
  detail: string | null;
}

export interface HealthResponse {
  status: 'ok' | 'degraded';
  database: HealthDependencyStatus;
}

export interface Project {
  id: string;
  name: string;
  host_path: string;
  container_path: string;
  repo_url: string | null;
  default_branch: string | null;
  description: string | null;
  created_at: string;
  updated_at: string;
}

export type TaskStatus =
  | 'received'
  | 'qualifying'
  | 'ready_for_briefing'
  | 'briefing_ready'
  | 'blocked'
  | 'needs_human'
  | 'cancelled';
export type BriefingStatus = 'draft' | 'ready' | 'approved' | 'needs_revision';
export type GateName = 'qualification' | 'briefing' | 'risk' | 'decomposition' | 'execution_strategy';
export type GateDecisionValue = 'continue' | 'ask_user' | 'needs_human' | 'blocked';
export type GateDecisionStatus = 'active' | 'superseded';
export type GateDecisionSourceType = 'manual' | 'internal_validator' | 'provider' | 'system' | 'future_agent';
export type TaskBlockStatus = 'planned' | 'blocked' | 'skipped';
export type TaskExecutionPlanStatus = 'draft' | 'ready' | 'needs_revision' | 'blocked';
export type PermissionDecision = 'allowed_for_planning' | 'requires_human_approval' | 'blocked' | 'out_of_scope';

export interface CreateProjectInput {
  name: string;
  host_path: string;
  container_path: string;
  repo_url?: string | null;
  default_branch?: string | null;
  description?: string | null;
}

export interface Task {
  id: string;
  project_id: string;
  title: string;
  original_request: string;
  status: TaskStatus;
  created_at: string;
  updated_at: string;
  closed_at: string | null;
}

export interface CreateTaskInput {
  title: string;
  original_request: string;
}

export interface Briefing {
  id: string;
  task_id: string;
  objective: string;
  included_scope: string;
  excluded_scope: string;
  affected_users: string;
  expected_flow: string;
  rules_and_exceptions: string;
  integrations: string;
  acceptance_criteria: string;
  open_questions: string;
  assumptions: string;
  risks: string;
  status: BriefingStatus;
  revision: number;
  created_at: string;
  updated_at: string;
}

export interface CreateBriefingInput {
  objective: string;
  included_scope: string;
  excluded_scope: string;
  affected_users: string;
  expected_flow: string;
  rules_and_exceptions: string;
  integrations: string;
  acceptance_criteria: string;
  open_questions: string;
  assumptions: string;
  risks: string;
  status: BriefingStatus;
}

export interface TaskBlock {
  id: string;
  task_id: string;
  title: string;
  description: string;
  area: string;
  order_index: number;
  depends_on: string;
  acceptance_criteria: string;
  status: TaskBlockStatus;
  revision: number;
  created_at: string;
  updated_at: string;
}

export interface CreateTaskBlockInput {
  title: string;
  description: string;
  area: string;
  order_index: number;
  depends_on: string;
  acceptance_criteria: string;
  status: TaskBlockStatus;
}

export interface TaskExecutionPlan {
  id: string;
  task_id: string;
  strategy_summary: string;
  required_agent_roles: string;
  block_order: string;
  risk_notes: string;
  human_approval_required: boolean;
  status: TaskExecutionPlanStatus;
  revision: number;
  created_at: string;
  updated_at: string;
}

export interface CreateTaskExecutionPlanInput {
  strategy_summary: string;
  required_agent_roles: string;
  block_order: string;
  risk_notes: string;
  human_approval_required: boolean;
  status: TaskExecutionPlanStatus;
}

export interface GateDecision {
  id: string;
  task_id: string;
  gate: GateName;
  decision: GateDecisionValue;
  reason: string;
  questions: string;
  evidence: string;
  status: GateDecisionStatus;
  superseded_at: string | null;
  superseded_reason: string | null;
  context_snapshot: Record<string, unknown> | null;
  context_snapshot_hash: string | null;
  source_type: GateDecisionSourceType;
  source_name: string | null;
  source_metadata: Record<string, unknown> | null;
  created_at: string;
}

export interface TaskEvent {
  id: string;
  task_id: string;
  project_id: string | null;
  event_type: string;
  message: string;
  entity_type: string | null;
  entity_id: string | null;
  metadata: Record<string, unknown> | null;
  source_type: GateDecisionSourceType | null;
  source_name: string | null;
  created_at: string;
}

export interface GovernedDeliveryNode {
  id: string;
  kind: string;
  status: string;
  parent_ids: string[];
  context_hash: string | null;
  effective_stale: boolean | null;
  summary: string | null;
  metadata: Record<string, unknown> | null;
  created_at: string | null;
}

export interface GovernedDeliveryLineage {
  task_id: string;
  project_id: string;
  milestone_name: string;
  current_context_hash: string;
  nodes: GovernedDeliveryNode[];
  links: Record<string, unknown>[];
  remote_actions_enabled: boolean;
  shell_allowed: boolean;
  deploy_allowed: boolean;
}

export interface GuidedDeliveryFlowAction {
  id: string;
  label: string;
  kind: string;
  enabled: boolean;
  requires_confirmation: boolean;
  method: string | null;
  endpoint: string | null;
  blocked_reasons: string[];
}

export interface GuidedDeliveryFlowRef {
  id: string;
  kind?: string;
  name?: string;
  path?: string;
  level?: string;
  message?: string;
  created_at: string;
  metadata?: Record<string, unknown> | null;
}

export interface GuidedDeliveryFlow {
  task_id: string;
  project_id: string;
  current_context_hash: string;
  flow_stage: string;
  current_stage: string;
  next_action: string;
  next_action_label: string;
  recommended_step: string;
  task: Record<string, unknown>;
  available_actions: GuidedDeliveryFlowAction[];
  blocked_actions: GuidedDeliveryFlowAction[];
  blockers: string[];
  warnings: string[];
  references: Record<string, unknown>;
  lineage_summary: Record<string, unknown>;
  artifact_refs: GuidedDeliveryFlowRef[];
  log_refs: GuidedDeliveryFlowRef[];
  patch_proposal_status: string | null;
  patch_review_status: string | null;
  patch_application_status: string | null;
  local_check_status: string | null;
  git_delivery_status: string | null;
  remote_pr_status: string | null;
  push_status: string | null;
  pr_creation_status: string | null;
  pr_url: string | null;
  pr_number: number | null;
  pr_remote_state: string | null;
  pr_review_status: string | null;
  pr_checks_status: string | null;
  remote_status_snapshot: Record<string, unknown> | null;
  autonomous_agent_status: string | null;
  autonomous_agent_provider: Record<string, unknown> | null;
  autonomous_agent_provider_dry_run: boolean | null;
  autonomous_agent_provider_edits_applied: boolean | null;
  autonomous_agent_plan: Record<string, unknown> | null;
  autonomous_agent_file_candidates: Record<string, unknown>[];
  autonomous_agent_files_read: Record<string, unknown>[];
  autonomous_agent_files_changed: Record<string, unknown>[];
  autonomous_agent_command_runs: Record<string, unknown>[];
  autonomous_agent_iterations_detail: Record<string, unknown>[];
  autonomous_agent_retry_decisions: Record<string, unknown>[];
  autonomous_agent_provider_generated_edits: Record<string, unknown>[];
  autonomous_agent_provider_retry_decisions: Record<string, unknown>[];
  autonomous_agent_review: Record<string, unknown> | null;
  autonomous_agent_final_result: Record<string, unknown> | null;
  autonomous_agent_iterations: number | null;
  autonomous_agent_diff_summary: string | null;
  remote_actions_enabled: boolean;
  shell_allowed: boolean;
  deploy_allowed: boolean;
  merge_enabled: boolean;
  deploy_enabled: boolean;
  shell_enabled: boolean;
  worker_scheduler_enabled: boolean;
}

export interface TaskContextProject {
  id: string;
  name: string;
  host_path: string;
  container_path: string;
  description: string | null;
}

export interface TaskContextActiveGates {
  qualification: GateDecision | null;
  briefing: GateDecision | null;
  risk: GateDecision | null;
  decomposition: GateDecision | null;
  execution_strategy: GateDecision | null;
}

export interface TaskContextSupersededGatesSummary {
  qualification: number;
  briefing: number;
  risk: number;
  decomposition: number;
  execution_strategy: number;
}

export interface TaskContextReadiness {
  has_briefing: boolean;
  has_active_briefing_continue: boolean;
  has_task_blocks: boolean;
  has_active_decomposition_continue: boolean;
  has_execution_plan: boolean;
  has_active_execution_strategy_continue: boolean;
}

export interface TaskContextExecutionReadiness {
  is_candidate: boolean;
  missing_requirements: string[];
  blocking_reasons: string[];
  requires_human_approval: boolean;
  has_required_gates: boolean;
  has_policy_clearance: boolean;
}

export interface TaskContext {
  project: TaskContextProject;
  task: Task;
  briefing: Briefing | null;
  active_gates: TaskContextActiveGates;
  superseded_gates_summary: TaskContextSupersededGatesSummary;
  task_blocks: TaskBlock[];
  execution_plan: TaskExecutionPlan | null;
  readiness: TaskContextReadiness;
  execution_readiness: TaskContextExecutionReadiness;
}

export interface TaskQualificationResult {
  task: Task;
  gate_decision: GateDecision;
}

export interface BriefingValidationResult {
  task: Task;
  gate_decision: GateDecision;
}

export interface DecompositionValidationResult {
  task: Task;
  gate_decision: GateDecision;
}

export interface ExecutionStrategyValidationResult {
  task: Task;
  gate_decision: GateDecision;
}

export interface PermissionPreview {
  task_id: string;
  action_class: string;
  decision: PermissionDecision;
  reason: string;
  requires_human_approval: boolean;
  is_destructive: boolean;
  execution_readiness_candidate: boolean;
  uses_execution_readiness_as_authority: boolean;
  requires_sandbox: boolean;
  requires_logging: boolean;
  requires_rollback_plan: boolean;
  allowed_in_dry_run: boolean;
  allowed_in_current_runtime: boolean;
  policy_version: string;
}

export interface CreateGateDecisionInput {
  gate: GateName;
  decision: GateDecisionValue;
  reason: string;
  questions: string;
  evidence: string;
}

export interface ApiErrorResponse {
  code: 'validation_error' | 'not_found' | 'conflict' | 'external_service_error';
  detail: string;
}
