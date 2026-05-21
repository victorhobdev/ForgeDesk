import assert from 'node:assert/strict';
import { JSDOM } from 'jsdom';
import test, { mock } from 'node:test';

import React from 'react';
import { cleanup, render, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { apiClient } from '../src/lib/api';
import type {
  AskResponse,
  Chat,
  CreateAskInput,
  CreateChatInput,
  CreateMessageInput,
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
} from '../src/lib/types';
import HomePage from '../src/app/page';

type Fixtures = {
  health?: HealthResponse;
  projects?: Project[][];
  chats?: Chat[][];
  messages?: Message[][];
  executions?: Execution[][];
  gitStatuses?: GitStatusResponse[];
  gitDiffs?: GitDiffResponse[];
};

const dom = new JSDOM('<!doctype html><html><body></body></html>', {
  url: 'http://localhost/',
});

Object.assign(globalThis, {
  window: dom.window,
  document: dom.window.document,
  Node: dom.window.Node,
  Document: dom.window.Document,
  HTMLElement: dom.window.HTMLElement,
  HTMLInputElement: dom.window.HTMLInputElement,
  HTMLTextAreaElement: dom.window.HTMLTextAreaElement,
  Event: dom.window.Event,
  MouseEvent: dom.window.MouseEvent,
  getComputedStyle: dom.window.getComputedStyle.bind(dom.window),
});

Object.defineProperty(globalThis, 'navigator', {
  value: dom.window.navigator,
  configurable: true,
});

Object.defineProperty(dom.window.HTMLElement.prototype, 'attachEvent', {
  value: () => undefined,
  configurable: true,
});

Object.defineProperty(dom.window.HTMLElement.prototype, 'detachEvent', {
  value: () => undefined,
  configurable: true,
});

function createHealth(): HealthResponse {
  return {
    status: 'ok',
    database: { status: 'ok', detail: null },
    swe_af: {
      status: 'disabled',
      detail: null,
      control_plane: { status: 'disabled', detail: null },
      planner: { status: 'disabled', detail: null },
      fast: { status: 'disabled', detail: null },
    },
  };
}

function createProject(id: string, name: string): Project {
  return {
    id,
    name,
    host_path: `/repos/${name.toLowerCase()}`,
    container_path: `/workspace/${name.toLowerCase()}`,
    repo_url: null,
    default_branch: 'main',
    default_model: null,
    description: null,
    created_at: '2026-05-14T00:00:00Z',
    updated_at: '2026-05-14T00:00:00Z',
  };
}

function createChatFixture(id: string, projectId: string, title: string): Chat {
  return {
    id,
    project_id: projectId,
    title,
    created_at: '2026-05-14T00:00:00Z',
    updated_at: '2026-05-14T00:00:00Z',
    archived_at: null,
  };
}

function createMessageFixture(id: string, chatId: string, content: string, role: Message['role'] = 'user'): Message {
  return {
    id,
    chat_id: chatId,
    role,
    content,
    metadata_json: null,
    created_at: '2026-05-14T00:00:00Z',
  };
}

function createExecutionFixture(id: string, chatId: string, projectId: string, status: Execution['status']): Execution {
  return {
    id,
    chat_id: chatId,
    project_id: projectId,
    swe_execution_id: 'swe-1',
    mode: 'safe_run',
    goal: 'Run safe task',
    status,
    model: 'gpt-5.4',
    config_json: {},
    remote_payload_json: null,
    remote_status_json: null,
    started_at: '2026-05-14T00:00:00Z',
    finished_at: null,
    final_summary: null,
    error_message: null,
    created_at: '2026-05-14T00:00:00Z',
    updated_at: '2026-05-14T00:00:00Z',
  };
}

function createGitStatus(summary: string): GitStatusResponse {
  return {
    branch: 'main',
    upstream: 'origin/main',
    ahead: 0,
    behind: 0,
    is_dirty: true,
    short_text: summary,
    files: [{ path: 'README.md', index_status: 'M', worktree_status: ' ' }],
  };
}

function createGitDiff(stat: string, diff: string): GitDiffResponse {
  return { stat, diff };
}

function createCommandResult(operation: GitCommandResponse['operation']): GitCommandResponse {
  return {
    operation,
    command: ['git', operation],
    stdout: `${operation} ok`,
    stderr: '',
    returncode: 0,
    commit_hash: operation === 'commit' ? 'abc123' : null,
    pr_url: operation === 'pr_create' ? 'https://example.test/pr/1' : null,
    executed_at: '2026-05-14T00:00:00Z',
  };
}

function sequence<T>(values: T[]): () => Promise<T> {
  let index = 0;

  return async () => {
    const value = values[Math.min(index, values.length - 1)];
    index += 1;
    return value;
  };
}

async function setupPage(fixtures: Fixtures = {}) {
  const calls = {
    listProjects: 0,
    createProject: [] as CreateProjectInput[],
    listChats: [] as string[],
    createChat: [] as Array<{ projectId: string; input: CreateChatInput }>,
    listMessages: [] as string[],
    ask: [] as Array<{ chatId: string; input: CreateAskInput }>,
    createMessage: [] as Array<{ chatId: string; input: CreateMessageInput }>,
    listChatExecutions: [] as string[],
    refreshExecution: [] as string[],
    getGitStatus: [] as string[],
    getGitDiff: [] as string[],
    commitGit: [] as Array<{ projectId: string; input: GitCommitInput }>,
    pullRebaseGit: [] as Array<{ projectId: string; input: GitPullRebaseInput }>,
    pushGit: [] as Array<{ projectId: string; input: GitPushInput }>,
    createPullRequest: [] as Array<{ projectId: string; input: GitCreatePrInput }>,
  };

  const listProjects = sequence(fixtures.projects ?? [[createProject('project-1', 'Alpha')]]);
  const listChats = sequence(fixtures.chats ?? [[createChatFixture('chat-1', 'project-1', 'General')]]);
  const listMessages = sequence(fixtures.messages ?? [[createMessageFixture('message-1', 'chat-1', 'Hello')]]);
  const listExecutions = sequence(fixtures.executions ?? [[createExecutionFixture('execution-1', 'chat-1', 'project-1', 'created')]]);
  const gitStatuses = sequence(fixtures.gitStatuses ?? [createGitStatus('M README.md')]);
  const gitDiffs = sequence(fixtures.gitDiffs ?? [createGitDiff('1 file changed', '+change')]);

  mock.method(apiClient, 'getHealth', async () => fixtures.health ?? createHealth());
  mock.method(apiClient, 'listProjects', async () => {
    calls.listProjects += 1;
    return listProjects();
  });
  mock.method(apiClient, 'createProject', async (input: CreateProjectInput) => {
    calls.createProject.push(input);
    return createProject('project-2', input.name);
  });
  mock.method(apiClient, 'listChats', async (projectId: string) => {
    calls.listChats.push(projectId);
    return listChats();
  });
  mock.method(apiClient, 'createChat', async (projectId: string, input: CreateChatInput) => {
    calls.createChat.push({ projectId, input });
    return createChatFixture('chat-2', projectId, input.title);
  });
  mock.method(apiClient, 'listMessages', async (chatId: string) => {
    calls.listMessages.push(chatId);
    return listMessages();
  });
  mock.method(apiClient, 'createMessage', async (chatId: string, input: CreateMessageInput) => {
    calls.createMessage.push({ chatId, input });
    return {
      message: createMessageFixture('message-2', chatId, input.content),
      execution: input.create_execution ? createExecutionFixture('execution-2', chatId, 'project-1', 'submitted') : null,
    };
  });
  mock.method(apiClient, 'ask', async (chatId: string, input: CreateAskInput): Promise<AskResponse> => {
    calls.ask.push({ chatId, input });
    return {
      user_message: createMessageFixture('message-2', chatId, input.prompt),
      assistant_message: createMessageFixture('message-3', chatId, 'Suggestion', 'assistant'),
      provider: 'omniroute',
      used_context_files: input.file_paths ?? [],
    };
  });
  mock.method(apiClient, 'listChatExecutions', async (chatId: string) => {
    calls.listChatExecutions.push(chatId);
    return listExecutions();
  });
  mock.method(apiClient, 'refreshExecution', async (executionId: string) => {
    calls.refreshExecution.push(executionId);
    return createExecutionFixture(executionId, 'chat-1', 'project-1', 'running');
  });
  mock.method(apiClient, 'getGitStatus', async (projectId: string) => {
    calls.getGitStatus.push(projectId);
    return gitStatuses();
  });
  mock.method(apiClient, 'getGitDiff', async (projectId: string) => {
    calls.getGitDiff.push(projectId);
    return gitDiffs();
  });
  mock.method(apiClient, 'commitGit', async (projectId: string, input: GitCommitInput) => {
    calls.commitGit.push({ projectId, input });
    return createCommandResult('commit');
  });
  mock.method(apiClient, 'pullRebaseGit', async (projectId: string, input: GitPullRebaseInput) => {
    calls.pullRebaseGit.push({ projectId, input });
    return createCommandResult('pull_rebase');
  });
  mock.method(apiClient, 'pushGit', async (projectId: string, input: GitPushInput) => {
    calls.pushGit.push({ projectId, input });
    return createCommandResult('push');
  });
  mock.method(apiClient, 'createPullRequest', async (projectId: string, input: GitCreatePrInput) => {
    calls.createPullRequest.push({ projectId, input });
    return createCommandResult('pr_create');
  });

  const user = userEvent.setup({ document: dom.window.document });
  const view = render(React.createElement(HomePage));

  await view.findByRole('heading', { name: 'Projects' });
  await waitFor(() => {
    assert.ok(calls.listProjects >= 1);
  });

  return { user, calls, view };
}

test.afterEach(() => {
  cleanup();
  mock.restoreAll();
  document.body.innerHTML = '';
});

test('renders main panels', async () => {
  const { view } = await setupPage();

  assert.ok(view.getByRole('heading', { name: 'Projects' }));
  assert.ok(view.getByRole('heading', { name: 'Chats' }));
  assert.ok(view.getByRole('heading', { name: 'Executions' }));
  assert.ok(view.getByRole('heading', { name: 'Git' }));
});

test('creates project', async () => {
  const { user, calls, view } = await setupPage({
    projects: [[createProject('project-1', 'Alpha')], [createProject('project-1', 'Alpha'), createProject('project-2', 'Beta')]],
  });

  await user.click(view.getByRole('button', { name: 'Add project' }));
  await user.type(view.getByLabelText('Project name'), 'Beta');
  await user.type(view.getByLabelText('Host path'), '/repos/beta');
  await user.type(view.getByLabelText('Container path'), '/workspace/beta');
  await user.click(view.getByRole('button', { name: 'Create project' }));

  await waitFor(() => {
    assert.equal(calls.createProject.length, 1);
    assert.equal(calls.listProjects, 2);
  });

  assert.deepEqual(calls.createProject[0], {
    name: 'Beta',
    host_path: '/repos/beta',
    container_path: '/workspace/beta',
    description: null,
  });
  assert.ok(view.getByRole('button', { name: /Beta/ }));
});

test('creates chat', async () => {
  const { user, calls, view } = await setupPage({
    chats: [[createChatFixture('chat-1', 'project-1', 'General')], [createChatFixture('chat-1', 'project-1', 'General'), createChatFixture('chat-2', 'project-1', 'Planning')]],
  });

  await user.click(view.getByRole('button', { name: 'Add chat' }));
  await user.type(view.getByLabelText('Chat title'), 'Planning');
  await user.click(view.getByRole('button', { name: 'Create chat' }));

  await waitFor(() => {
    assert.equal(calls.createChat.length, 1);
    assert.equal(calls.listChats.length >= 2, true);
  });

  assert.equal(calls.createChat[0]?.projectId, 'project-1');
  assert.deepEqual(calls.createChat[0]?.input, { title: 'Planning' });
  assert.ok(view.getByRole('button', { name: /Planning/ }));
});

test('asks by default without creating a SWE-AF execution', async () => {
  const { user, calls, view } = await setupPage({
    messages: [
      [createMessageFixture('message-1', 'chat-1', 'Hello')],
      [
        createMessageFixture('message-1', 'chat-1', 'Hello'),
        createMessageFixture('message-2', 'chat-1', 'Read README.md'),
        createMessageFixture('message-3', 'chat-1', 'Suggestion', 'assistant'),
      ],
    ],
  });

  await waitFor(() => {
    assert.equal(view.getByLabelText('Message').hasAttribute('disabled'), false);
  });

  const initialExecutionLoads = calls.listChatExecutions.length;
  assert.equal(view.getByRole('radio', { name: /Ask \/ Read-only/i }).getAttribute('aria-checked'), 'true');

  await user.type(view.getByLabelText('Message'), 'Read README.md');
  await user.click(view.getByRole('button', { name: 'Ask' }));

  await waitFor(() => {
    assert.equal(calls.ask.length, 1);
  });

  await waitFor(() => {
    assert.equal(calls.listMessages.length >= 2, true);
  });

  assert.equal(calls.createMessage.length, 0);
  assert.equal(calls.listChatExecutions.length, initialExecutionLoads);
  assert.deepEqual(calls.ask[0], {
    chatId: 'chat-1',
    input: {
      project_id: 'project-1',
      prompt: 'Read README.md',
    },
  });
  assert.ok(view.getByText('Suggestion'));
});

test('creates execution from chat message in Build mode', async () => {
  const { user, calls, view } = await setupPage({
    executions: [[createExecutionFixture('execution-1', 'chat-1', 'project-1', 'created')], [createExecutionFixture('execution-2', 'chat-1', 'project-1', 'submitted')]],
    messages: [[createMessageFixture('message-1', 'chat-1', 'Hello')], [createMessageFixture('message-1', 'chat-1', 'Hello'), createMessageFixture('message-2', 'chat-1', 'Run deployment')]],
  });

  await waitFor(() => {
    assert.equal(view.getByLabelText('Message').hasAttribute('disabled'), false);
  });

  await user.click(view.getByRole('radio', { name: /Build/i }));
  await user.type(view.getByLabelText('Message'), 'Run deployment');
  await user.type(view.getByLabelText('Build model (optional)'), 'gpt-5.4');
  await user.click(view.getByRole('button', { name: 'Start Build' }));

  await waitFor(() => {
    assert.equal(calls.createMessage.length, 1);
  });

  await waitFor(() => {
    assert.equal(calls.listMessages.length >= 2, true);
    assert.equal(calls.listChatExecutions.length >= 2, true);
  });

  assert.equal(calls.ask.length, 0);
  assert.deepEqual(calls.createMessage[0], {
    chatId: 'chat-1',
    input: {
      role: 'user',
      content: 'Run deployment',
      create_execution: true,
      execution: {
        mode: 'safe_run',
        model: 'gpt-5.4',
      },
    },
  });

  assert.ok(view.getAllByText('submitted').length >= 1);
});

test('refreshes execution from backend', async () => {
  const { user, calls, view } = await setupPage({
    executions: [
      [createExecutionFixture('execution-1', 'chat-1', 'project-1', 'created')],
      [createExecutionFixture('execution-1', 'chat-1', 'project-1', 'running')],
    ],
  });

  await waitFor(() => {
    assert.ok(view.getAllByText('created').length >= 1);
  });

  await user.click(view.getByRole('button', { name: /Refresh execution/i }));

  await waitFor(() => {
    assert.deepEqual(calls.refreshExecution, ['execution-1']);
    assert.equal(calls.listChatExecutions.length >= 2, true);
  });

  assert.ok(view.getAllByText(/running/i).length >= 1);
});

test('loads git status and diff', async () => {
  const { user, calls, view } = await setupPage({
    gitStatuses: [createGitStatus('M README.md'), createGitStatus('M README.md\nA src/app/page.tsx')],
    gitDiffs: [createGitDiff('1 file changed', '+hello'), createGitDiff('2 files changed', '+updated diff')],
  });

  await waitFor(() => {
    assert.equal(calls.getGitStatus.length >= 1, true);
    assert.equal(calls.getGitDiff.length >= 1, true);
  });

  await user.click(view.getByRole('button', { name: 'View Diff' }));
  assert.ok(view.getByText('+hello'));

  await user.click(view.getByRole('button', { name: /Refresh Git/i }));

  await waitFor(() => {
    assert.equal(calls.getGitStatus.length >= 2, true);
    assert.equal(calls.getGitDiff.length >= 2, true);
  });
});

test('requires confirmation for git write actions', async () => {
  const { user, calls, view } = await setupPage({
    gitStatuses: [createGitStatus('dirty'), createGitStatus('dirty after commit'), createGitStatus('after pull'), createGitStatus('after push'), createGitStatus('after pr')],
    gitDiffs: [createGitDiff('1 file changed', '+a'), createGitDiff('1 file changed', '+b'), createGitDiff('1 file changed', '+c'), createGitDiff('1 file changed', '+d'), createGitDiff('1 file changed', '+e')],
  });

  await user.click(view.getByRole('button', { name: 'Commit' }));
  await user.type(view.getByLabelText('Commit message'), 'Ship it');
  assert.equal(view.getByRole('button', { name: 'Run commit' }).hasAttribute('disabled'), true);

  await user.click(view.getByText('I confirm this will run git commit in the selected repository').closest('label')!.querySelector('input[type="checkbox"]') as HTMLInputElement);
  await user.click(view.getByRole('button', { name: 'Run commit' }));
  await waitFor(() => {
    assert.equal(calls.commitGit.length, 1);
  });
  assert.equal(calls.commitGit[0]?.input.confirm, true);

  await user.click(view.getByRole('button', { name: 'Pull' }));
  assert.equal(view.getByRole('button', { name: 'Run pull --rebase' }).hasAttribute('disabled'), true);
  await user.click(view.getByText('I confirm this will run git pull --rebase').closest('label')!.querySelector('input[type="checkbox"]') as HTMLInputElement);
  await user.click(view.getByRole('button', { name: 'Run pull --rebase' }));
  await waitFor(() => {
    assert.equal(calls.pullRebaseGit.length, 1);
  });
  assert.equal(calls.pullRebaseGit[0]?.input.confirm, true);

  await user.click(view.getByRole('button', { name: 'Push' }));
  assert.equal(view.getByRole('button', { name: 'Run push' }).hasAttribute('disabled'), true);
  await user.click(view.getByText('I confirm this will run git push').closest('label')!.querySelector('input[type="checkbox"]') as HTMLInputElement);
  await user.click(view.getByRole('button', { name: 'Run push' }));
  await waitFor(() => {
    assert.equal(calls.pushGit.length, 1);
  });
  assert.equal(calls.pushGit[0]?.input.confirm, true);

  await user.click(view.getByRole('button', { name: 'PR' }));
  await user.type(view.getByLabelText('PR title'), 'Open PR');
  await user.type(view.getByLabelText('PR body'), 'Body text');
  assert.equal(view.getByRole('button', { name: 'Run PR create' }).hasAttribute('disabled'), true);
  await user.click(view.getByText('I confirm this will run gh pr create').closest('label')!.querySelector('input[type="checkbox"]') as HTMLInputElement);
  await user.click(view.getByRole('button', { name: 'Run PR create' }));
  await waitFor(() => {
    assert.equal(calls.createPullRequest.length, 1);
  });
  assert.equal(calls.createPullRequest[0]?.input.confirm, true);
  assert.equal(calls.createPullRequest[0]?.input.title, 'Open PR');
  assert.equal(calls.createPullRequest[0]?.input.body, 'Body text');

  await waitFor(() => {
    assert.equal(calls.getGitStatus.length >= 5, true);
    assert.equal(calls.getGitDiff.length >= 5, true);
  });
});
