import assert from 'node:assert/strict';
import { JSDOM } from 'jsdom';
import test, { mock } from 'node:test';

import React from 'react';
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import HomePage from '../src/app/page';
import { ExecutionPanel, getExecutionDisplayState } from '../src/components/execution-panel';
import { GitPanel } from '../src/components/git-panel';
import { apiClient } from '../src/lib/api';
import type {
  Chat,
  CreateMessageInput,
  Execution,
  GitCommandResponse,
  GitDiffResponse,
  GitStatusResponse,
  HealthResponse,
  Message,
  Project,
} from '../src/lib/types';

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
    host_path: `/host-projects/ForgeDesk/${name.toLowerCase()}`,
    container_path: `/workspace/${name.toLowerCase()}`,
    repo_url: null,
    default_branch: 'main',
    default_model: null,
    description: null,
    created_at: '2026-05-14T00:00:00Z',
    updated_at: '2026-05-14T00:00:00Z',
  };
}

function createChat(id: string, projectId: string, title: string): Chat {
  return {
    id,
    project_id: projectId,
    title,
    created_at: '2026-05-14T00:00:00Z',
    updated_at: '2026-05-14T00:00:00Z',
    archived_at: null,
  };
}

function createMessage(id: string, chatId: string, role: Message['role'], content: string): Message {
  return {
    id,
    chat_id: chatId,
    role,
    content,
    metadata_json: null,
    created_at: '2026-05-14T00:00:00Z',
  };
}

function createExecution(id: string, status: Execution['status']): Execution {
  return {
    id,
    chat_id: 'chat-1',
    project_id: 'project-1',
    swe_execution_id: 'swe-1',
    mode: 'safe_run',
    goal: 'Run safe task',
    status,
    model: 'gpt-5.4',
    config_json: {},
    remote_payload_json: null,
    remote_status_json: null,
    started_at: '2026-05-14T00:00:00Z',
    finished_at: status === 'completed' || status === 'failed' ? '2026-05-14T00:10:00Z' : null,
    final_summary: status === 'completed' ? 'Completed work.' : null,
    error_message: status === 'failed' ? 'Build crashed.' : null,
    created_at: '2026-05-14T00:00:00Z',
    updated_at: '2026-05-14T00:00:00Z',
  };
}

function createGitStatus(summary = 'M README.md', files: GitStatusResponse['files'] = [{ path: 'README.md', index_status: 'M', worktree_status: ' ' }]): GitStatusResponse {
  return {
    branch: 'main',
    upstream: 'origin/main',
    ahead: 0,
    behind: 0,
    is_dirty: files.length > 0,
    short_text: summary,
    files,
  };
}

function createGitDiff(diff = '', stat = 'No diff is available for the selected project.'): GitDiffResponse {
  return { stat, diff };
}

function createCommandResult(operation: GitCommandResponse['operation']): GitCommandResponse {
  return {
    operation,
    command: operation === 'pr_create' ? ['gh', 'pr', 'create'] : ['git', operation === 'pull_rebase' ? 'pull --rebase' : operation],
    stdout: `${operation} stdout`,
    stderr: operation === 'push' ? 'push stderr' : '',
    returncode: 0,
    commit_hash: operation === 'commit' ? 'abc123' : null,
    pr_url: operation === 'pr_create' ? 'https://example.test/pr/1' : null,
    executed_at: '2026-05-14T00:00:00Z',
  };
}

type SetupOptions = {
  createMessageImpl?: (chatId: string, input: CreateMessageInput) => Promise<{ message: Message; execution: Execution | null }>;
  refreshExecutionImpl?: (executionId: string) => Promise<Execution>;
  getGitStatusImpl?: (projectId: string) => Promise<GitStatusResponse>;
  getGitDiffImpl?: (projectId: string) => Promise<GitDiffResponse>;
};

async function setupPage(options: SetupOptions = {}) {
  const project = createProject('project-1', 'Alpha');
  const chat = createChat('chat-1', project.id, 'General');
  const execution = createExecution('execution-1', 'created');

  mock.method(apiClient, 'getHealth', async () => createHealth());
  mock.method(apiClient, 'listProjects', async () => [project]);
  mock.method(apiClient, 'createProject', async (input) => createProject('project-2', input.name));
  mock.method(apiClient, 'listChats', async () => [chat]);
  mock.method(apiClient, 'createChat', async (projectId, input) => createChat('chat-2', projectId, input.title));
  mock.method(apiClient, 'listMessages', async () => [createMessage('message-1', chat.id, 'assistant', 'Ask reply')]);
  mock.method(apiClient, 'ask', async () => ({
    user_message: createMessage('message-user', chat.id, 'user', 'Question'),
    assistant_message: createMessage('message-assistant', chat.id, 'assistant', 'Ask reply'),
    provider: 'omniroute',
    used_context_files: [],
  }));
  mock.method(
    apiClient,
    'createMessage',
    options.createMessageImpl ??
      (async (chatId, input) => ({
        message: createMessage('message-2', chatId, 'user', input.content),
        execution: input.create_execution ? createExecution('execution-2', 'submitted') : null,
      })),
  );
  mock.method(apiClient, 'listChatExecutions', async () => [execution]);
  mock.method(apiClient, 'refreshExecution', options.refreshExecutionImpl ?? (async (executionId) => createExecution(executionId, 'running')));
  mock.method(apiClient, 'getGitStatus', options.getGitStatusImpl ?? (async () => createGitStatus()));
  mock.method(apiClient, 'getGitDiff', options.getGitDiffImpl ?? (async () => createGitDiff()));
  mock.method(apiClient, 'commitGit', async () => createCommandResult('commit'));
  mock.method(apiClient, 'pullRebaseGit', async () => createCommandResult('pull_rebase'));
  mock.method(apiClient, 'pushGit', async () => createCommandResult('push'));
  mock.method(apiClient, 'createPullRequest', async () => createCommandResult('pr_create'));

  const user = userEvent.setup({ document: dom.window.document });
  const view = render(React.createElement(HomePage));

  await view.findByRole('heading', { name: 'Executions' });

  return { user, view };
}

test.afterEach(() => {
  cleanup();
  mock.restoreAll();
  document.body.innerHTML = '';
});

test('test_execution_panel_status_mapping_and_build_only_copy', () => {
  assert.equal(getExecutionDisplayState(null), 'empty');
  assert.equal(getExecutionDisplayState('created'), 'active');
  assert.equal(getExecutionDisplayState('running'), 'active');
  assert.equal(getExecutionDisplayState('completed'), 'success');
  assert.equal(getExecutionDisplayState('succeeded'), 'success');
  assert.equal(getExecutionDisplayState('failed'), 'failure');
  assert.equal(getExecutionDisplayState('cancelled'), 'failure');
  assert.equal(getExecutionDisplayState('unknown'), 'failure');

  const view = render(
    React.createElement(ExecutionPanel, {
      executions: [createExecution('execution-1', 'running')],
      selectedExecutionId: 'execution-1',
      isLoading: false,
      error: null,
      onSelectExecution: () => undefined,
      onRefreshExecution: async () => undefined,
    }),
  );

  /* The new compact panel shows status via tags */
  assert.ok(view.getAllByText('Running').length >= 1);
  assert.ok(view.getByText('gpt-5.4'));
  assert.ok(view.getByText('Run safe task'));
});

test('test_execution_panel_empty_and_failure_states_render_operator_copy', () => {
  const emptyView = render(
    React.createElement(ExecutionPanel, {
      executions: [],
      selectedExecutionId: null,
      isLoading: false,
      error: null,
      onSelectExecution: () => undefined,
      onRefreshExecution: async () => undefined,
    }),
  );

  assert.ok(emptyView.getByText('No executions yet.'));
  cleanup();

  const failureView = render(
    React.createElement(ExecutionPanel, {
      executions: [createExecution('execution-2', 'failed')],
      selectedExecutionId: 'execution-2',
      isLoading: false,
      error: 'Execution owned error.',
      onSelectExecution: () => undefined,
      onRefreshExecution: async () => undefined,
    }),
  );

  assert.ok(failureView.getByText('Execution owned error.'));
  assert.ok(failureView.getByText('Build crashed.'));
});

test('test_git_panel_empty_states_and_command_result_rendering', () => {
  const emptyView = render(
    React.createElement(GitPanel, {
      projectId: null,
      status: null,
      diff: null,
      commandResult: null,
      isLoading: false,
      error: 'Git owned error.',
      onRefresh: async () => undefined,
      onCommit: async () => undefined,
      onPullRebase: async () => undefined,
      onPush: async () => undefined,
      onCreatePullRequest: async () => undefined,
    }),
  );

  assert.ok(emptyView.getByText('Select a project to inspect Git state.'));
  assert.ok(emptyView.getByRole('alert'));
  cleanup();

  const resultView = render(
    React.createElement(GitPanel, {
      projectId: 'project-1',
      status: createGitStatus('M README.md'),
      diff: createGitDiff('+added line', '1 file changed'),
      commandResult: createCommandResult('commit'),
      isLoading: false,
      error: null,
      onRefresh: async () => undefined,
      onCommit: async () => undefined,
      onPullRebase: async () => undefined,
      onPush: async () => undefined,
      onCreatePullRequest: async () => undefined,
    }),
  );

  assert.ok(resultView.getByText('1 file changed'));
  assert.ok(resultView.getAllByText(/commit/i).length >= 1);
});

test('test_git_panel_confirmation_gated_write_actions_preserve_confirm_strings', async () => {
  const calls = {
    commit: 0,
    pull: 0,
    push: 0,
    pr: 0,
  };

  const user = userEvent.setup({ document: dom.window.document });
  const view = render(
    React.createElement(GitPanel, {
      projectId: 'project-1',
      status: createGitStatus('clean', []),
      diff: createGitDiff(),
      commandResult: null,
      isLoading: false,
      error: null,
      onRefresh: async () => undefined,
      onCommit: async () => {
        calls.commit += 1;
      },
      onPullRebase: async () => {
        calls.pull += 1;
      },
      onPush: async () => {
        calls.push += 1;
      },
      onCreatePullRequest: async () => {
        calls.pr += 1;
      },
    }),
  );

  assert.equal(view.queryByText('I confirm this will run git commit in the selected repository'), null);
  await user.click(view.getByRole('button', { name: 'Commit' }));
  assert.ok(view.getByText('I confirm this will run git commit in the selected repository'));
  await user.type(view.getByLabelText('Commit message'), 'ship it');
  await user.click(view.getByRole('button', { name: 'Run commit' }).closest('form')?.querySelector('input[type="checkbox"]') as HTMLInputElement);
  await user.click(view.getByRole('button', { name: 'Run commit' }));

  await user.click(view.getByRole('button', { name: 'Push' }));
  assert.ok(view.getByText('I confirm this will run git push'));
  await user.click(view.getByRole('button', { name: 'Run push' }).closest('form')?.querySelector('input[type="checkbox"]') as HTMLInputElement);
  await user.click(view.getByRole('button', { name: 'Run push' }));

  await user.click(view.getByRole('button', { name: 'Pull' }));
  await user.click(view.getByRole('button', { name: 'Run pull --rebase' }).closest('form')?.querySelector('input[type="checkbox"]') as HTMLInputElement);
  await user.click(view.getByRole('button', { name: 'Run pull --rebase' }));

  await user.click(view.getByRole('button', { name: 'PR' }));
  assert.ok(view.getByText('I confirm this will run gh pr create'));
  await user.type(view.getByLabelText('PR title'), 'Ship changes');
  await user.type(view.getByLabelText('PR body'), 'Please review');
  await user.click(view.getByRole('button', { name: 'Run PR create' }).closest('form')?.querySelector('input[type="checkbox"]') as HTMLInputElement);
  await user.click(view.getByRole('button', { name: 'Run PR create' }));

  await waitFor(() => {
    assert.equal(calls.commit, 1);
    assert.equal(calls.pull, 1);
    assert.equal(calls.push, 1);
    assert.equal(calls.pr, 1);
  });
});

test('test_page_routes_build_failures_to_execution_state_and_git_failures_to_git_state', async () => {
  const { user, view } = await setupPage({
    createMessageImpl: async () => {
      throw new Error('Build request failed.');
    },
    getGitStatusImpl: async () => {
      throw new Error('Git load failed.');
    },
    getGitDiffImpl: async () => createGitDiff(),
  });

  const messageInput = view.getByLabelText('Message') as HTMLTextAreaElement;
  await waitFor(() => {
    assert.equal(messageInput.hasAttribute('disabled'), false);
  });
  await user.type(messageInput, 'Run the build');
  const buildModeRadio = view.getByRole('radio', { name: /Build/i }) as HTMLInputElement;
  await user.click(buildModeRadio);
  await waitFor(() => {
    assert.equal(buildModeRadio.getAttribute('aria-checked'), 'true');
  });
  await waitFor(() => {
    assert.ok(view.getByRole('button', { name: 'Start Build' }));
  });
  await user.click(view.getByRole('button', { name: 'Start Build' }));

  await waitFor(() => {
    assert.ok(view.getByText('Build request failed.'));
  });

  assert.equal(view.queryAllByText('Build request failed.').length, 1);
  assert.ok(view.getByText('Git load failed.'));
});
