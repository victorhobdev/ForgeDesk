import type {
  ApiErrorResponse,
  Briefing,
  BriefingValidationResult,
  CreateBriefingInput,
  CreateGateDecisionInput,
  CreateProjectInput,
  CreateTaskBlockInput,
  CreateTaskExecutionPlanInput,
  CreateTaskInput,
  DecompositionValidationResult,
  ExecutionStrategyValidationResult,
  GateDecision,
  GuidedDeliveryFlow,
  GovernedDeliveryLineage,
  HealthResponse,
  PermissionPreview,
  Project,
  Task,
  TaskBlock,
  TaskContext,
  TaskEvent,
  TaskExecutionPlan,
  TaskQualificationResult,
} from './types';

const DEFAULT_API_BASE_URL = '/backend-api';

export interface ApiError extends Error {
  code: ApiErrorResponse['code'] | 'unknown_error';
  detail: string;
  status: number;
}

export function getApiBaseUrl(): string {
  return (process.env.NEXT_PUBLIC_API_BASE_URL || DEFAULT_API_BASE_URL).replace(/\/$/, '');
}

function isApiErrorResponse(value: unknown): value is ApiErrorResponse {
  if (!value || typeof value !== 'object') {
    return false;
  }

  const candidate = value as Record<string, unknown>;
  return typeof candidate.code === 'string' && typeof candidate.detail === 'string';
}

function createApiError(params: {
  code: ApiError['code'];
  detail: string;
  status: number;
}): ApiError {
  const error = new Error(params.detail) as ApiError;
  error.name = 'ApiError';
  error.code = params.code;
  error.detail = params.detail;
  error.status = params.status;
  return error;
}

async function parseError(response: Response): Promise<ApiError> {
  const fallbackDetail = response.statusText || `Request failed with status ${response.status}`;

  try {
    const payload = (await response.json()) as unknown;
    if (isApiErrorResponse(payload)) {
      return createApiError({
        code: payload.code,
        detail: payload.detail,
        status: response.status,
      });
    }
  } catch {
    // Fall back to status-derived detail when the backend does not return JSON.
  }

  return createApiError({
    code: 'unknown_error',
    detail: fallbackDetail,
    status: response.status,
  });
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (init?.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const response = await fetch(`${getApiBaseUrl()}${path}`, {
    ...init,
    headers,
  });

  if (!response.ok) {
    throw await parseError(response);
  }

  return (await response.json()) as T;
}

export async function getHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/health');
}

export async function listProjects(): Promise<Project[]> {
  return requestJson<Project[]>('/projects');
}

export async function createProject(input: CreateProjectInput): Promise<Project> {
  return requestJson<Project>('/projects', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export async function getProject(projectId: string): Promise<Project> {
  return requestJson<Project>(`/projects/${projectId}`);
}

export async function listTasks(projectId: string): Promise<Task[]> {
  return requestJson<Task[]>(`/projects/${projectId}/tasks`);
}

export async function createTask(projectId: string, input: CreateTaskInput): Promise<Task> {
  return requestJson<Task>(`/projects/${projectId}/tasks`, {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export async function getTask(taskId: string): Promise<Task> {
  return requestJson<Task>(`/tasks/${taskId}`);
}

export async function getTaskContext(taskId: string): Promise<TaskContext> {
  return requestJson<TaskContext>(`/tasks/${taskId}/context`);
}

export async function listTaskEvents(taskId: string): Promise<TaskEvent[]> {
  return requestJson<TaskEvent[]>(`/tasks/${taskId}/events`);
}

export async function getGovernedDeliveryLineage(taskId: string): Promise<GovernedDeliveryLineage> {
  return requestJson<GovernedDeliveryLineage>(`/tasks/${taskId}/governed-delivery-lineage`);
}

export async function getGuidedDeliveryFlow(taskId: string): Promise<GuidedDeliveryFlow> {
  return requestJson<GuidedDeliveryFlow>(`/tasks/${taskId}/guided-delivery-flow`);
}

export async function refreshRemotePullRequestStatus(remotePrId: string): Promise<unknown> {
  return requestJson<unknown>(`/remote-prs/${remotePrId}/refresh-status`, {
    method: 'POST',
    body: JSON.stringify({}),
  });
}

export async function qualifyTask(taskId: string): Promise<TaskQualificationResult> {
  return requestJson<TaskQualificationResult>(`/tasks/${taskId}/qualify`, {
    method: 'POST',
  });
}

export async function createBriefing(taskId: string, input: CreateBriefingInput): Promise<Briefing> {
  return requestJson<Briefing>(`/tasks/${taskId}/briefing`, {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export async function updateBriefing(taskId: string, input: CreateBriefingInput): Promise<Briefing> {
  return requestJson<Briefing>(`/tasks/${taskId}/briefing`, {
    method: 'PUT',
    body: JSON.stringify(input),
  });
}

export async function getBriefing(taskId: string): Promise<Briefing> {
  return requestJson<Briefing>(`/tasks/${taskId}/briefing`);
}

export async function validateBriefing(taskId: string): Promise<BriefingValidationResult> {
  return requestJson<BriefingValidationResult>(`/tasks/${taskId}/briefing/validate`, {
    method: 'POST',
  });
}

export async function createTaskBlock(taskId: string, input: CreateTaskBlockInput): Promise<TaskBlock> {
  return requestJson<TaskBlock>(`/tasks/${taskId}/blocks`, {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export async function listTaskBlocks(taskId: string): Promise<TaskBlock[]> {
  return requestJson<TaskBlock[]>(`/tasks/${taskId}/blocks`);
}

export async function validateDecomposition(taskId: string): Promise<DecompositionValidationResult> {
  return requestJson<DecompositionValidationResult>(`/tasks/${taskId}/decomposition/validate`, {
    method: 'POST',
  });
}

export async function createExecutionPlan(
  taskId: string,
  input: CreateTaskExecutionPlanInput,
): Promise<TaskExecutionPlan> {
  return requestJson<TaskExecutionPlan>(`/tasks/${taskId}/execution-plan`, {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export async function updateExecutionPlan(
  taskId: string,
  input: CreateTaskExecutionPlanInput,
): Promise<TaskExecutionPlan> {
  return requestJson<TaskExecutionPlan>(`/tasks/${taskId}/execution-plan`, {
    method: 'PUT',
    body: JSON.stringify(input),
  });
}

export async function getExecutionPlan(taskId: string): Promise<TaskExecutionPlan> {
  return requestJson<TaskExecutionPlan>(`/tasks/${taskId}/execution-plan`);
}

export async function validateExecutionStrategy(taskId: string): Promise<ExecutionStrategyValidationResult> {
  return requestJson<ExecutionStrategyValidationResult>(`/tasks/${taskId}/execution-strategy/validate`, {
    method: 'POST',
  });
}

export async function previewPermission(taskId: string, actionClass: string): Promise<PermissionPreview> {
  return requestJson<PermissionPreview>(`/tasks/${taskId}/permission/preview`, {
    method: 'POST',
    body: JSON.stringify({ action_class: actionClass }),
  });
}

export async function createGateDecision(taskId: string, input: CreateGateDecisionInput): Promise<GateDecision> {
  return requestJson<GateDecision>(`/tasks/${taskId}/gate-decisions`, {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export async function listGateDecisions(taskId: string): Promise<GateDecision[]> {
  return requestJson<GateDecision[]>(`/tasks/${taskId}/gate-decisions`);
}

export const apiClient = {
  getHealth,
  listProjects,
  createProject,
  getProject,
  listTasks,
  createTask,
  getTask,
  getTaskContext,
  listTaskEvents,
  getGovernedDeliveryLineage,
  getGuidedDeliveryFlow,
  refreshRemotePullRequestStatus,
  qualifyTask,
  createBriefing,
  updateBriefing,
  getBriefing,
  validateBriefing,
  createTaskBlock,
  listTaskBlocks,
  validateDecomposition,
  createExecutionPlan,
  updateExecutionPlan,
  getExecutionPlan,
  validateExecutionStrategy,
  previewPermission,
  createGateDecision,
  listGateDecisions,
};
