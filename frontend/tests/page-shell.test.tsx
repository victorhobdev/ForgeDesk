import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import { JSDOM } from 'jsdom';
import test, { mock } from 'node:test';

import React from 'react';
import { cleanup, render, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import HomePage from '../src/app/page';
import { apiClient } from '../src/lib/api';
import type {
  Chat,
  CreateMessageInput,
  Execution,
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

function createExecution(id: string, chatId: string, projectId: string, status: Execution['status']): Execution {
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

function createGitStatus(): GitStatusResponse {
  return {
    branch: 'main',
    upstream: 'origin/main',
    ahead: 0,
    behind: 0,
    is_dirty: false,
    short_text: 'clean',
    files: [],
  };
}

function createGitDiff(): GitDiffResponse {
  return {
    stat: 'No diff is available for the selected project.',
    diff: '',
  };
}

type SetupOptions = {
  projects?: Project[];
  chats?: Chat[];
  messages?: Message[];
  executions?: Execution[];
  createMessageImpl?: (chatId: string, input: CreateMessageInput) => Promise<{ message: Message; execution: Execution | null }>;
  refreshExecutionImpl?: (executionId: string) => Promise<Execution>;
  getGitStatusImpl?: (projectId: string) => Promise<GitStatusResponse>;
  getGitDiffImpl?: (projectId: string) => Promise<GitDiffResponse>;
};

async function setupPage(options: SetupOptions = {}) {
  const projects = options.projects ?? [createProject('project-1', 'Alpha')];
  const chats = options.chats ?? [createChat('chat-1', projects[0]!.id, 'General')];
  const messages = options.messages ?? [createMessage('message-1', chats[0]!.id, 'assistant', 'Ask provider is not configured.')];
  const executions = options.executions ?? [createExecution('execution-1', chats[0]!.id, projects[0]!.id, 'created')];

  mock.method(apiClient, 'getHealth', async () => createHealth());
  mock.method(apiClient, 'listProjects', async () => projects);
  mock.method(apiClient, 'createProject', async (input) => createProject('project-2', input.name));
  mock.method(apiClient, 'listChats', async () => chats);
  mock.method(apiClient, 'createChat', async (projectId, input) => createChat('chat-2', projectId, input.title));
  mock.method(apiClient, 'listMessages', async () => messages);
  mock.method(apiClient, 'ask', async (chatId, input) => ({
    user_message: createMessage('message-ask-user', chatId, 'user', input.prompt),
    assistant_message: createMessage('message-ask-assistant', chatId, 'assistant', 'Ask provider is not configured.'),
    provider: null,
    used_context_files: [],
  }));
  mock.method(
    apiClient,
    'createMessage',
    options.createMessageImpl ??
      (async (chatId, input) => ({
        message: createMessage('message-2', chatId, 'user', input.content),
        execution: input.create_execution ? createExecution('execution-2', chatId, projects[0]!.id, 'submitted') : null,
      })),
  );
  mock.method(apiClient, 'listChatExecutions', async () => executions);
  mock.method(apiClient, 'refreshExecution', options.refreshExecutionImpl ?? (async (executionId) => createExecution(executionId, chats[0]!.id, projects[0]!.id, 'running')));
  mock.method(apiClient, 'getGitStatus', options.getGitStatusImpl ?? (async () => createGitStatus()));
  mock.method(apiClient, 'getGitDiff', options.getGitDiffImpl ?? (async () => createGitDiff()));
  mock.method(apiClient, 'commitGit', async () => {
    throw new Error('commit not used in shell tests');
  });
  mock.method(apiClient, 'pullRebaseGit', async () => {
    throw new Error('pull not used in shell tests');
  });
  mock.method(apiClient, 'pushGit', async () => {
    throw new Error('push not used in shell tests');
  });
  mock.method(apiClient, 'createPullRequest', async () => {
    throw new Error('pr not used in shell tests');
  });

  const user = userEvent.setup({ document: dom.window.document });
  const view = render(React.createElement(HomePage));

  await view.findByRole('heading', { name: 'ForgeDesk Operator Console' });
  await waitFor(() => {
    assert.ok(view.getByText('Current composer mode'));
    if (chats.length > 0) {
      assert.ok(view.getAllByText(chats[0]!.title).length >= 1);
    }
  });

  return { user, view };
}

test.afterEach(() => {
  cleanup();
  mock.restoreAll();
  document.body.innerHTML = '';
});

test('layout imports globals.css', async () => {
  const layoutPath = path.join(process.cwd(), 'src/app/layout.tsx');
  const source = await fs.readFile(layoutPath, 'utf8');

  assert.match(source, /import ['"]\.\/globals\.css['"]/);
});

test('renders workflow copy and active context surfaces', async () => {
  const { view } = await setupPage();

  assert.ok(view.getByRole('heading', { name: '1. Projects' }));
  assert.ok(view.getByRole('heading', { name: '2. Chats' }));
  assert.ok(view.getByRole('heading', { name: '3. Ask or Build' }));
  assert.ok(view.getByText('Step 2: choose the active chat'));
  assert.ok(view.getByText('Step 3: write the next message'));
  assert.ok(view.getByText('Step 4: Ask or Build'));
  assert.ok(view.getByRole('heading', { name: 'Write a message' }));
  assert.ok(view.getAllByText('Executions').length >= 1);
  assert.ok(view.getAllByText('Git').length >= 1);
  assert.ok(view.getAllByText(/Observe status\/result/i).length >= 1);
  assert.ok(view.getAllByText('Ask').length >= 1);
  assert.ok(view.getAllByText('Build').length >= 1);
  assert.ok(view.getByText('Selected project'));
  assert.ok(view.getByText('Selected chat'));
  assert.ok(view.getByText('Current composer mode'));
  assert.ok(view.getAllByText('/host-projects/ForgeDesk/alpha').length >= 1);
  assert.ok(view.getAllByText(/Conversation timeline and composer stay scoped to this chat/i).length >= 1);
  assert.ok(view.getByText('Ask (default) or Build'));

  const desktopShell = view.getByLabelText('Three area desktop console shell');
  const [leftColumn, centerColumn, rightColumn] = Array.from(desktopShell.children);

  assert.ok(within(leftColumn as HTMLElement).getByRole('heading', { name: 'Projects' }));
  assert.ok(within(leftColumn as HTMLElement).getByRole('heading', { name: 'Chats' }));
  assert.ok(within(centerColumn as HTMLElement).getByRole('heading', { name: 'Write a message' }));
  assert.ok(within(rightColumn as HTMLElement).getByRole('heading', { name: 'Executions' }));
  assert.ok(within(rightColumn as HTMLElement).getByRole('heading', { name: 'Git' }));
});

test('renders shell-level empty context surfaces when no project or chat is selected', async () => {
  const { view } = await setupPage({ projects: [], chats: [], messages: [], executions: [] });

  assert.ok(view.getByText('No project selected.'));
  assert.ok(view.getByText('No chat selected.'));
  assert.ok(view.getByText(/Choose a project to load chats, executions, and Git data/i));
  assert.ok(view.getByText(/Select a chat to inspect the conversation timeline/i));
});

test('keeps chat, execution, and git action errors independently visible', async () => {
  const { user, view } = await setupPage({
    createMessageImpl: async () => {
      throw new Error('Chat action failed.');
    },
    refreshExecutionImpl: async () => {
      throw new Error('Execution refresh failed.');
    },
    getGitStatusImpl: async () => {
      throw new Error('Git load failed.');
    },
    getGitDiffImpl: async () => createGitDiff(),
  });

  await user.click(view.getByRole('radio', { name: 'Build' }));
  await user.type(view.getByLabelText('Message'), 'Please build this change');
  await user.click(view.getByRole('button', { name: 'Start Build' }));

  await waitFor(() => {
    assert.ok(view.getAllByText('Chat action failed.').length >= 1);
  });

  await user.click(view.getByRole('button', { name: 'Refresh execution' }));

  await waitFor(() => {
    assert.ok(view.getByText('Execution refresh failed.'));
  });

  assert.ok(view.getByText('Git load failed.'));
  assert.equal(view.queryByText('Request failed.'), null);
});
