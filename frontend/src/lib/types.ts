export type MessageRole = 'user' | 'assistant' | 'system' | 'execution_event' | 'error';

export type ChatRunMode = 'ask' | 'build';

export type ExecutionMode = 'safe_run';

export type ExecutionStatus =
  | 'created'
  | 'submitted'
  | 'queued'
  | 'running'
  | 'completed'
  | 'succeeded'
  | 'failed'
  | 'cancelled'
  | 'unknown';

export interface HealthDependencyStatus {
  status: 'ok' | 'error' | 'disabled' | string;
  detail: string | null;
}

export interface HealthResponse {
  status: 'ok' | 'degraded';
  database: HealthDependencyStatus;
  swe_af: {
    status: 'ok' | 'error' | 'disabled' | string;
    detail: string | null;
    control_plane: HealthDependencyStatus;
    planner: HealthDependencyStatus;
    fast: HealthDependencyStatus;
  };
}

export interface Project {
  id: string;
  name: string;
  host_path: string;
  container_path: string;
  repo_url: string | null;
  default_branch: string | null;
  default_model: string | null;
  description: string | null;
  created_at: string;
  updated_at: string;
}

export interface Chat {
  id: string;
  project_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
}

export interface Message {
  id: string;
  chat_id: string;
  role: MessageRole;
  content: string;
  metadata_json: Record<string, unknown> | null;
  created_at: string;
}

export interface Execution {
  id: string;
  chat_id: string;
  project_id: string;
  swe_execution_id: string | null;
  mode: ExecutionMode;
  goal: string;
  status: ExecutionStatus;
  model: string;
  config_json: Record<string, unknown>;
  remote_payload_json: Record<string, unknown> | null;
  remote_status_json: Record<string, unknown> | null;
  started_at: string | null;
  finished_at: string | null;
  final_summary: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface GitStatusFile {
  path: string;
  index_status: string;
  worktree_status: string;
}

export interface GitStatusResponse {
  branch: string | null;
  upstream: string | null;
  ahead: number;
  behind: number;
  is_dirty: boolean;
  short_text: string;
  files: GitStatusFile[];
}

export interface GitDiffResponse {
  stat: string;
  diff: string;
}

export interface GitCommandResponse {
  operation: 'commit' | 'pull_rebase' | 'push' | 'pr_create';
  command: string[];
  stdout: string;
  stderr: string;
  returncode: number;
  commit_hash: string | null;
  pr_url: string | null;
  executed_at: string;
}

export interface CreateProjectInput {
  name: string;
  host_path: string;
  container_path: string;
  repo_url?: string | null;
  default_branch?: string | null;
  default_model?: string | null;
  description?: string | null;
}

export interface CreateChatInput {
  title: string;
}

export interface CreateAskInput {
  project_id: string;
  prompt: string;
  file_paths?: string[] | null;
  model?: string | null;
}

export interface CreateExecutionInput {
  chat_id: string;
  project_id: string;
  mode: 'safe_run';
  goal: string;
  model?: string | null;
}

export interface AskResponse {
  user_message: Message;
  assistant_message: Message;
  provider: string | null;
  used_context_files: string[];
}

export interface CreateMessageInput {
  role: 'user';
  content: string;
  create_execution: boolean;
  execution?: {
    mode: 'safe_run';
    model?: string | null;
  } | null;
}

export interface CreateMessageResponse {
  message: Message;
  execution: Execution | null;
}

export interface GitCommitInput {
  message: string;
  confirm: boolean;
}

export interface GitPullRebaseInput {
  confirm: boolean;
}

export interface GitPushInput {
  confirm: boolean;
}

export interface GitCreatePrInput {
  title: string;
  body: string;
  base?: string | null;
  confirm: boolean;
}

export interface ApiErrorResponse {
  code: 'validation_error' | 'not_found' | 'conflict' | 'external_service_error';
  detail: string;
}
