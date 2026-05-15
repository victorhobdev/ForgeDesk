import assert from 'node:assert/strict';
import test, { mock } from 'node:test';

import { JSDOM } from 'jsdom';
import React from 'react';
import { cleanup, render, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import HomePage from '../src/app/page';
import { apiClient } from '../src/lib/api';
import type {
  Chat,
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

function createExecution(id: string, chatId: string, projectId: string, status: Execution['status'], goal: string): Execution {
  return {
    id,
    chat_id: chatId,
    project_id: projectId,
    swe_execution_id: `remote-${id}`,
    mode: 'safe_run',
    goal,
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

function createGitStatus(branch: string, summary: string, files: GitStatusResponse['files']): GitStatusResponse {
  return {
    branch,
    upstream: `origin/${branch}`,
    ahead: 0,
    behind: 0,
    is_dirty: files.length > 0,
    short_text: summary,
    files,
  };
}

function createGitDiff(stat: string, diff: string): GitDiffResponse {
  return { stat, diff };
}

function createCommandResult(): GitCommandResponse {
  return {
    operation: 'commit',
    command: ['git', 'commit', '-m', 'Alpha commit'],
    stdout: 'commit stdout',
    stderr: '',
    returncode: 0,
    commit_hash: 'abc123',
    pr_url: null,
    executed_at: '2026-05-14T00:00:00Z',
  };
}

test.afterEach(() => {
  cleanup();
  mock.restoreAll();
  document.body.innerHTML = '';
});

test('switching projects replaces chat and git context and clears stale command results', async () => {
  const alpha = createProject('project-1', 'Alpha');
  const beta = createProject('project-2', 'Beta');
  const alphaChat = createChat('chat-1', alpha.id, 'Alpha chat');
  const betaChat = createChat('chat-2', beta.id, 'Beta chat');
  const commitCalls: string[] = [];

  mock.method(apiClient, 'getHealth', async () => createHealth());
  mock.method(apiClient, 'listProjects', async () => [alpha, beta]);
  mock.method(apiClient, 'createProject', async () => alpha);
  mock.method(apiClient, 'listChats', async (projectId: string) => (projectId === alpha.id ? [alphaChat] : [betaChat]));
  mock.method(apiClient, 'createChat', async (projectId: string, input) => createChat(`chat-${projectId}`, projectId, input.title));
  mock.method(apiClient, 'listMessages', async (chatId: string) => {
    if (chatId === alphaChat.id) {
      return [createMessage('message-1', chatId, 'assistant', 'Alpha history')];
    }

    return [];
  });
  mock.method(apiClient, 'ask', async () => ({
    user_message: createMessage('message-user', alphaChat.id, 'user', 'ignored'),
    assistant_message: createMessage('message-assistant', alphaChat.id, 'assistant', 'ignored'),
    provider: null,
    used_context_files: [],
  }));
  mock.method(apiClient, 'createMessage', async () => ({
    message: createMessage('message-build', alphaChat.id, 'user', 'ignored'),
    execution: null,
  }));
  mock.method(apiClient, 'listChatExecutions', async (chatId: string) => {
    if (chatId === alphaChat.id) {
      return [createExecution('execution-1', chatId, alpha.id, 'submitted', 'Alpha build')];
    }

    return [];
  });
  mock.method(apiClient, 'refreshExecution', async (executionId: string) => createExecution(executionId, alphaChat.id, alpha.id, 'running', 'Alpha build'));
  mock.method(apiClient, 'getGitStatus', async (projectId: string) => {
    if (projectId === alpha.id) {
      return createGitStatus('alpha-main', 'M README.md', [{ path: 'README.md', index_status: 'M', worktree_status: ' ' }]);
    }

    return createGitStatus('beta-main', 'clean', []);
  });
  mock.method(apiClient, 'getGitDiff', async (projectId: string) => {
    if (projectId === alpha.id) {
      return createGitDiff('1 file changed', '+alpha change');
    }

    return createGitDiff('No diff is available for the selected project.', '');
  });
  mock.method(apiClient, 'commitGit', async (projectId: string) => {
    commitCalls.push(projectId);
    return createCommandResult();
  });
  mock.method(apiClient, 'pullRebaseGit', async () => {
    throw new Error('pull not used in project switch test');
  });
  mock.method(apiClient, 'pushGit', async () => {
    throw new Error('push not used in project switch test');
  });
  mock.method(apiClient, 'createPullRequest', async () => {
    throw new Error('pr not used in project switch test');
  });

  const user = userEvent.setup({ document: dom.window.document });
  const view = render(React.createElement(HomePage));

  await view.findByRole('heading', { name: 'ForgeDesk Operator Console' });
  await waitFor(() => {
    assert.ok(view.getAllByText('Alpha chat').length >= 1);
    assert.ok(view.getByText('alpha-main'));
    assert.ok(view.getAllByText('submitted').length >= 1);
  });

  await user.type(view.getByLabelText('Commit message'), 'Alpha commit');
  const commitForm = view.getByRole('heading', { name: 'Commit' }).parentElement;
  assert.ok(commitForm);
  await user.click(within(commitForm as HTMLElement).getByRole('checkbox'));
  await user.click(view.getByRole('button', { name: 'Run commit' }));

  await waitFor(() => {
    assert.equal(commitCalls.length, 1);
    assert.ok(view.getByText('abc123'));
  });

  await user.click(view.getByRole('button', { name: /Beta \/host-projects\/ForgeDesk\/beta/i }));

  await waitFor(() => {
    assert.ok(view.getAllByText('Beta chat').length >= 1);
    assert.ok(view.getByText('beta-main'));
  });

  assert.equal(commitCalls[0], alpha.id);
  assert.equal(view.queryByText(/Commit:\s*abc123/i), null);
  assert.ok(view.getByText('No Git command has been run in this session.'));
  assert.ok(view.getAllByText('No executions yet. Ask replies appear in the conversation, not here.').length >= 1);
  assert.ok(view.getByText('Working tree is clean.'));
  assert.ok(view.getAllByText('No diff is available for the selected project.').length >= 1);
  assert.ok(view.getByText('No messages yet. Step 3 starts here: write the first Ask or Build request for this chat.'));
});
