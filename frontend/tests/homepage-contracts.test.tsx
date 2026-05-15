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
    metadata_json: role === 'user' ? { mode: 'ask', used_context_files: [] } : { mode: 'ask', provider: null, used_context_files: [] },
    created_at: '2026-05-14T00:00:00Z',
  };
}

function createAskResponse(prompt: string): AskResponse {
  return {
    user_message: createMessage('message-user', 'user', prompt),
    assistant_message: createMessage('message-assistant', 'assistant', 'Ask provider is not configured.'),
    provider: null,
    used_context_files: [],
  };
}

test.afterEach(() => {
  cleanup();
  mock.restoreAll();
  document.body.innerHTML = '';
});

test('homepage shell renders with aligned ask contract and no ask execution assumptions', async () => {
  const project = createProject();
  const chat = createChat(project.id);
  const askCalls: Array<{ chatId: string; prompt: string }> = [];
  const createMessageCalls: unknown[] = [];
  const listExecutionCalls: string[] = [];
  let currentMessages: Message[] = [];

  mock.method(apiClient, 'getHealth', async () => createHealth());
  mock.method(apiClient, 'listProjects', async () => [project]);
  mock.method(apiClient, 'createProject', async () => project);
  mock.method(apiClient, 'listChats', async () => [chat]);
  mock.method(apiClient, 'createChat', async () => chat);
  mock.method(apiClient, 'listMessages', async () => currentMessages);
  mock.method(apiClient, 'ask', async (chatId, input) => {
    askCalls.push({ chatId, prompt: input.prompt });
    const response = createAskResponse(input.prompt);
    currentMessages = [response.user_message, response.assistant_message];
    return response;
  });
  mock.method(apiClient, 'createMessage', async (...args) => {
    createMessageCalls.push(args);
    return {
      message: createMessage('message-build', 'user', 'unexpected build call'),
      execution: null,
    };
  });
  mock.method(apiClient, 'listChatExecutions', async (chatId): Promise<Execution[]> => {
    listExecutionCalls.push(chatId);
    return [];
  });
  mock.method(apiClient, 'refreshExecution', async () => {
    throw new Error('refresh should not run during ask contract test');
  });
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
    throw new Error('commit not used in homepage contract test');
  });
  mock.method(apiClient, 'pullRebaseGit', async () => {
    throw new Error('pull not used in homepage contract test');
  });
  mock.method(apiClient, 'pushGit', async () => {
    throw new Error('push not used in homepage contract test');
  });
  mock.method(apiClient, 'createPullRequest', async () => {
    throw new Error('pr not used in homepage contract test');
  });

  const user = userEvent.setup({ document: dom.window.document });
  const view = render(React.createElement(HomePage));

  await view.findByRole('heading', { name: 'ForgeDesk Operator Console' });
  await waitFor(() => {
    assert.ok(view.getAllByText('/host-projects/ForgeDesk/alpha').length >= 1);
    assert.ok(view.getAllByText('General').length >= 1);
    assert.ok(view.getByText('Ask (default) or Build'));
  });

  assert.ok(view.getByText(/Follow the operator flow:/i));
  assert.ok(view.getByRole('heading', { name: '1. Projects' }));
  assert.ok(view.getByRole('heading', { name: '2. Chats' }));
  assert.ok(view.getByRole('heading', { name: '3. Ask or Build' }));
  assert.ok(view.getByText('Step 2: choose the active chat'));
  assert.ok(view.getByText('Step 3: write the next message'));
  assert.ok(view.getByText('Step 4: Ask or Build'));
  assert.ok(view.getByText('Current composer mode'));
  assert.ok(view.getByText('No executions yet.'));

  const askRadio = view.getByRole('radio', { name: /Ask \/ Read-only/i }) as HTMLInputElement;
  assert.equal(askRadio.checked, true);

  await user.type(view.getByLabelText('Message'), 'What should I do next?');
  await user.click(view.getByRole('button', { name: 'Ask' }));

  await waitFor(() => {
    assert.ok(view.getByText('Ask provider is not configured.'));
  });

  assert.deepEqual(askCalls, [{ chatId: 'chat-1', prompt: 'What should I do next?' }]);
  assert.equal(createMessageCalls.length, 0);
  assert.deepEqual(listExecutionCalls, ['chat-1']);
  assert.equal(view.queryByRole('button', { name: 'Refresh execution' }), null);
});
