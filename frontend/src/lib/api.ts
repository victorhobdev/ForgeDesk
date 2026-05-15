import type {
  ApiErrorResponse,
  AskResponse,
  Chat,
  CreateAskInput,
  CreateChatInput,
  CreateExecutionInput,
  CreateMessageInput,
  CreateMessageResponse,
  CreateProjectInput,
  Execution,
  GitCommandResponse,
  GitCommitInput,
  GitCreatePrInput,
  GitDiffResponse,
  GitPullRebaseInput,
  GitPushInput,
  GitStatusResponse,
  HealthResponse,
  Message,
  Project,
} from './types';

const DEFAULT_API_BASE_URL = 'http://localhost:8000';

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

export async function listChats(projectId: string): Promise<Chat[]> {
  return requestJson<Chat[]>(`/projects/${projectId}/chats`);
}

export async function createChat(projectId: string, input: CreateChatInput): Promise<Chat> {
  return requestJson<Chat>(`/projects/${projectId}/chats`, {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export async function getChat(chatId: string): Promise<Chat> {
  return requestJson<Chat>(`/chats/${chatId}`);
}

export async function listMessages(chatId: string): Promise<Message[]> {
  return requestJson<Message[]>(`/chats/${chatId}/messages`);
}

export async function createMessage(chatId: string, input: CreateMessageInput): Promise<CreateMessageResponse> {
  return requestJson<CreateMessageResponse>(`/chats/${chatId}/messages`, {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export async function ask(chatId: string, input: CreateAskInput): Promise<AskResponse> {
  return requestJson<AskResponse>(`/chats/${chatId}/ask`, {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export const createAsk = ask;

export async function listChatExecutions(chatId: string): Promise<Execution[]> {
  return requestJson<Execution[]>(`/chats/${chatId}/executions`);
}

export async function createExecution(input: CreateExecutionInput): Promise<Execution> {
  return requestJson<Execution>('/executions', {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export async function getExecution(executionId: string): Promise<Execution> {
  return requestJson<Execution>(`/executions/${executionId}`);
}

export async function refreshExecution(executionId: string): Promise<Execution> {
  return requestJson<Execution>(`/executions/${executionId}/refresh`, {
    method: 'POST',
  });
}

export async function getGitStatus(projectId: string): Promise<GitStatusResponse> {
  return requestJson<GitStatusResponse>(`/projects/${projectId}/git/status`);
}

export async function getGitDiff(projectId: string): Promise<GitDiffResponse> {
  return requestJson<GitDiffResponse>(`/projects/${projectId}/git/diff`);
}

export async function commitGit(projectId: string, input: GitCommitInput): Promise<GitCommandResponse> {
  return requestJson<GitCommandResponse>(`/projects/${projectId}/git/commit`, {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export async function pullRebaseGit(projectId: string, input: GitPullRebaseInput): Promise<GitCommandResponse> {
  return requestJson<GitCommandResponse>(`/projects/${projectId}/git/pull-rebase`, {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export async function pushGit(projectId: string, input: GitPushInput): Promise<GitCommandResponse> {
  return requestJson<GitCommandResponse>(`/projects/${projectId}/git/push`, {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export async function createPullRequest(projectId: string, input: GitCreatePrInput): Promise<GitCommandResponse> {
  return requestJson<GitCommandResponse>(`/projects/${projectId}/git/pr`, {
    method: 'POST',
    body: JSON.stringify(input),
  });
}

export const apiClient = {
  getHealth,
  listProjects,
  createProject,
  getProject,
  listChats,
  createChat,
  getChat,
  listMessages,
  createMessage,
  ask,
  createAsk,
  listChatExecutions,
  createExecution,
  getExecution,
  refreshExecution,
  getGitStatus,
  getGitDiff,
  commitGit,
  pullRebaseGit,
  pushGit,
  createPullRequest,
};
