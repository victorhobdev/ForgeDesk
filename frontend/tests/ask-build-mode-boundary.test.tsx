import assert from 'node:assert/strict';
import test, { mock } from 'node:test';

import { JSDOM } from 'jsdom';
import React from 'react';
import { cleanup, render, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import HomePage from '../src/app/page';
import { apiClient } from '../src/lib/api';
import type { AskResponse, Chat, Execution, HealthResponse, Message, Project } from '../src/lib/types';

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

function createProject(): Project {
  return {
    id: 'project-1',
    name: 'Alpha',
    host_path: '/host-projects/ForgeDesk/alpha',
    container_path: '/workspace/alpha',
    repo_url: null,
    default_branch: 'main',
    default_model: null,
    description: null,
    created_at: '2026-05-14T00:00:00Z',
    updated_at: '2026-05-14T00:00:00Z',
  };
}

function createChat(projectId: string): Chat {
  return {
    id: 'chat-1',
    project_id: projectId,
    title: 'General',
    created_at: '2026-05-14T00:00:00Z',
    updated_at: '2026-05-14T00:00:00Z',
    archived_at: null,
  };
}

function createMessage(id: string, role: Message['role'], content: string): Message {
  return {
    id,
    chat_id: 'chat-1',
    role,
    content,
    metadata_json: null,
    created_at: '2026-05-14T00:00:00Z',
  };
}

function createExecution(status: Execution['status']): Execution {
  return {
    id: 'execution-1',
    chat_id: 'chat-1',
    project_id: 'project-1',
    swe_execution_id: 'remote-1',
    mode: 'safe_run',
    goal: 'Initial build',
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

function createAskResponse(prompt: string, usedContextFiles: string[]): AskResponse {
  return {
    user_message: createMessage('message-ask-user', 'user', prompt),
    assistant_message: createMessage('message-ask-assistant', 'assistant', 'Ask provider is not configured.'),
    provider: null,
    used_context_files: usedContextFiles,
  };
}

test.afterEach(() => {
  cleanup();
  mock.restoreAll();
  document.body.innerHTML = '';
});

test('build then ask keeps execution history stable and restores read-only composer state', async () => {
  const project = createProject();
  const chat = createChat(project.id);
  const messagesByLoad: Message[][] = [
    [createMessage('message-0', 'assistant', 'Initial history')],
    [createMessage('message-0', 'assistant', 'Initial history'), createMessage('message-build', 'user', 'Run deployment')],
    [
      createMessage('message-0', 'assistant', 'Initial history'),
      createMessage('message-build', 'user', 'Run deployment'),
      createMessage('message-ask-user', 'user', 'What changed?'),
      createMessage('message-ask-assistant', 'assistant', 'Ask provider is not configured.'),
    ],
  ];
  const executionLoads: Execution[][] = [[createExecution('created')], [createExecution('submitted')]];
  const askCalls: Array<{ chatId: string; prompt: string; file_paths: string[] | null | undefined }> = [];
  const createMessageCalls: Array<{ chatId: string; content: string }> = [];
  const listExecutionCalls: string[] = [];
  let messageLoadIndex = 0;
  let executionLoadIndex = 0;

  mock.method(apiClient, 'getHealth', async () => createHealth());
  mock.method(apiClient, 'listProjects', async () => [project]);
  mock.method(apiClient, 'createProject', async () => project);
  mock.method(apiClient, 'listChats', async () => [chat]);
  mock.method(apiClient, 'createChat', async () => chat);
  mock.method(apiClient, 'listMessages', async () => {
    const response = messagesByLoad[Math.min(messageLoadIndex, messagesByLoad.length - 1)]!;
    messageLoadIndex += 1;
    return response;
  });
  mock.method(apiClient, 'listChatExecutions', async (chatId): Promise<Execution[]> => {
    listExecutionCalls.push(chatId);
    const response = executionLoads[Math.min(executionLoadIndex, executionLoads.length - 1)]!;
    executionLoadIndex += 1;
    return response;
  });
  mock.method(apiClient, 'createMessage', async (chatId, input) => {
    createMessageCalls.push({ chatId, content: input.content });
    return {
      message: createMessage('message-build', 'user', input.content),
      execution: createExecution('submitted'),
    };
  });
  mock.method(apiClient, 'ask', async (chatId, input) => {
    askCalls.push({ chatId, prompt: input.prompt, file_paths: input.file_paths });
    return createAskResponse(input.prompt, input.file_paths ?? []);
  });
  mock.method(apiClient, 'refreshExecution', async () => createExecution('submitted'));
  mock.method(apiClient, 'getGitStatus', async () => ({
    branch: 'main',
    upstream: 'origin/main',
    ahead: 0,
    behind: 0,
    is_dirty: false,
    short_text: 'clean',
    files: [],
  }));
  mock.method(apiClient, 'getGitDiff', async () => ({ stat: 'No diff is available for the selected project.', diff: '' }));
  mock.method(apiClient, 'commitGit', async () => {
    throw new Error('commit not used in ask/build boundary test');
  });
  mock.method(apiClient, 'pullRebaseGit', async () => {
    throw new Error('pull not used in ask/build boundary test');
  });
  mock.method(apiClient, 'pushGit', async () => {
    throw new Error('push not used in ask/build boundary test');
  });
  mock.method(apiClient, 'createPullRequest', async () => {
    throw new Error('pr not used in ask/build boundary test');
  });

  const user = userEvent.setup({ document: dom.window.document });
  const view = render(React.createElement(HomePage));

  await view.findByRole('heading', { name: 'ForgeDesk Operator Console' });
  await waitFor(() => {
    assert.ok(view.getByText('Initial history'));
    assert.ok(view.getAllByText('created').length >= 1);
  });

  const initialExecutionLoads = listExecutionCalls.length;

  await user.click(view.getByRole('radio', { name: /Build/i }));
  await user.clear(view.getByLabelText('Message'));
  await user.type(view.getByLabelText('Message'), 'Run deployment');
  await user.click(view.getByRole('button', { name: 'Start Build' }));

  await waitFor(() => {
    assert.equal(createMessageCalls.length, 1);
    assert.ok(view.getAllByText('submitted').length >= 1);
  });

  const executionLoadsAfterBuild = listExecutionCalls.length;
  assert.equal(executionLoadsAfterBuild, initialExecutionLoads + 1);

  await user.click(view.getByRole('radio', { name: /Ask \/ Read-only/i }));
  await waitFor(() => {
    assert.equal(view.queryByLabelText('Build model (optional)'), null);
    assert.equal(view.getByRole('button', { name: 'Ask' }).hasAttribute('disabled'), false);
  });
  await user.type(view.getByLabelText('Message'), 'What changed?');
  await user.click(view.getByRole('button', { name: 'Ask' }));

  await waitFor(() => {
    assert.equal(askCalls.length, 1);
    assert.ok(view.getByText('Ask provider is not configured.'));
  });

  assert.deepEqual(createMessageCalls, [{ chatId: 'chat-1', content: 'Run deployment' }]);
  assert.deepEqual(askCalls, [
    {
      chatId: 'chat-1',
      prompt: 'What changed?',
      file_paths: ['README.md'],
    },
  ]);
  assert.equal(listExecutionCalls.length, executionLoadsAfterBuild);
  assert.ok(view.getAllByText('submitted').length >= 1);
});
