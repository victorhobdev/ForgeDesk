import assert from 'node:assert/strict';
import { JSDOM } from 'jsdom';
import test, { mock } from 'node:test';

import React from 'react';
import { cleanup, render, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import HomePage from '../src/app/page';
import { ChatPanel } from '../src/components/chat-panel';
import { ProjectPanel } from '../src/components/project-panel';
import { apiClient } from '../src/lib/api';
import type { AskResponse, Chat, CreateAskInput, CreateMessageInput, Execution, HealthResponse, Message, Project } from '../src/lib/types';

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

function createProject(id = 'project-1', name = 'Alpha'): Project {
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

function createMessage(id: string, chatId: string, content: string, role: Message['role'] = 'user'): Message {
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

test.afterEach(() => {
  cleanup();
  mock.restoreAll();
  document.body.innerHTML = '';
});

test('project panel shows Compose-safe registration guidance', async () => {
  const view = render(
    React.createElement(ProjectPanel, {
      projects: [],
      selectedProjectId: null,
      isLoading: false,
      error: null,
      onSelectProject: () => undefined,
      onCreateProject: async () => undefined,
    }),
  );

  /* In the refactored compact panel, the empty state says 'No projects yet.' */
  assert.ok(view.getByText('No projects yet.'));
  assert.equal(view.queryByLabelText('Project name'), null);
  await userEvent.click(view.getByRole('button', { name: 'Add project' }));
  /* The create form is revealed through the compact add control. */
  assert.ok(view.getByLabelText('Project name'));
  assert.ok(view.getByLabelText('Host path'));
  assert.ok(view.getByLabelText('Container path'));
});

test('chat panel defaults to Ask and resets draft state when selected chat changes', async () => {
  const askCalls: Array<{ chatId: string; input: CreateAskInput }> = [];
  const createMessageCalls: Array<{ chatId: string; input: CreateMessageInput }> = [];
  const user = userEvent.setup({ document: dom.window.document });

  const baseProps = {
    projectId: 'project-1',
    projectName: 'Alpha',
    chats: [createChat('chat-1', 'project-1', 'General'), createChat('chat-2', 'project-1', 'Planning')],
    messages: [],
    isLoadingChats: false,
    isLoadingMessages: false,
    error: null,
    onSelectChat: () => undefined,
    onCreateChat: async () => undefined,
    onCreateMessage: async (chatId: string, input: CreateMessageInput) => {
      createMessageCalls.push({ chatId, input });
    },
    onAsk: async (chatId: string, input: CreateAskInput): Promise<AskResponse> => {
      askCalls.push({ chatId, input });
      return {
        user_message: createMessage('message-user', chatId, input.prompt),
        assistant_message: createMessage('message-assistant', chatId, 'Read-only answer', 'assistant'),
        provider: null,
        used_context_files: [],
      };
    },
    showChatManagement: false,
    showConversation: true,
  };

  const view = render(
    React.createElement(ChatPanel, {
      ...baseProps,
      selectedChatId: 'chat-1',
      selectedChatTitle: 'General',
    }),
  );

  const askRadio = view.getByRole('radio', { name: /Ask \/ Read-only/i }) as HTMLInputElement;
  const buildRadio = view.getByRole('radio', { name: /Build/i }) as HTMLInputElement;
  assert.equal(askRadio.getAttribute('aria-checked'), 'true');
  assert.equal(view.queryByLabelText('Build model (optional)'), null);

  await user.click(buildRadio);
  await user.type(view.getByLabelText('Message'), 'Please implement this change');
  await user.type(view.getByLabelText('Build model (optional)'), 'gpt-5.4');

  view.rerender(
    React.createElement(ChatPanel, {
      ...baseProps,
      selectedChatId: 'chat-2',
      selectedChatTitle: 'Planning',
    }),
  );

  await waitFor(() => {
    assert.equal(view.getByRole('radio', { name: /Ask \/ Read-only/i }).getAttribute('aria-checked'), 'true');
  });
  assert.equal((view.getByLabelText('Message') as HTMLTextAreaElement).value, '');
  assert.equal(view.queryByLabelText('Build model (optional)'), null);

  await user.type(view.getByLabelText('Message'), 'What should we do next?');
  await user.click(view.getByRole('button', { name: 'Ask' }));

  await waitFor(() => {
    assert.equal(askCalls.length, 1);
  });

  assert.deepEqual(askCalls[0], {
    chatId: 'chat-2',
    input: {
      project_id: 'project-1',
      prompt: 'What should we do next?',
    },
  });
  assert.equal(createMessageCalls.length, 0);
});

test('chat panel lets Ask context files be added and removed', async () => {
  const askCalls: Array<{ chatId: string; input: CreateAskInput }> = [];
  const user = userEvent.setup({ document: dom.window.document });

  const view = render(
    React.createElement(ChatPanel, {
      projectId: 'project-1',
      projectName: 'Alpha',
      chats: [createChat('chat-1', 'project-1', 'General')],
      selectedChatId: 'chat-1',
      selectedChatTitle: 'General',
      messages: [],
      isLoadingChats: false,
      isLoadingMessages: false,
      error: null,
      onSelectChat: () => undefined,
      onCreateChat: async () => undefined,
      onCreateMessage: async () => undefined,
      onAsk: async (chatId: string, input: CreateAskInput): Promise<AskResponse> => {
        askCalls.push({ chatId, input });
        return {
          user_message: createMessage('message-user', chatId, input.prompt),
          assistant_message: createMessage('message-assistant', chatId, 'Read-only answer', 'assistant'),
          provider: null,
          used_context_files: input.file_paths ?? [],
        };
      },
      showChatManagement: false,
      showConversation: true,
    }),
  );

  assert.equal(view.queryByText('README.md'), null);

  await user.type(view.getByLabelText('Context files'), 'README.md{enter}');
  assert.ok(view.getByText('README.md'));
  await user.click(view.getByRole('button', { name: 'Remove context file README.md' }));
  assert.equal(view.queryByText('README.md'), null);

  await user.type(view.getByLabelText('Context files'), 'docs/WORKFLOW_CONTRACT.md{enter}');
  await user.type(view.getByLabelText('Message'), 'Use explicit context');
  await user.click(view.getByRole('button', { name: 'Ask' }));

  await waitFor(() => {
    assert.equal(askCalls.length, 1);
  });
  assert.deepEqual(askCalls[0]?.input.file_paths, ['docs/WORKFLOW_CONTRACT.md']);
});

test('homepage ask flow stays read-only and does not reload executions', async () => {
  const project = createProject();
  const chat = createChat('chat-1', project.id, 'General');
  const askCalls: Array<{ chatId: string; input: CreateAskInput }> = [];
  const createMessageCalls: Array<{ chatId: string; input: CreateMessageInput }> = [];
  const listExecutionCalls: string[] = [];
  let currentMessages: Message[] = [];

  mock.method(apiClient, 'getHealth', async () => createHealth());
  mock.method(apiClient, 'listProjects', async () => [project]);
  mock.method(apiClient, 'createProject', async () => project);
  mock.method(apiClient, 'listChats', async () => [chat]);
  mock.method(apiClient, 'createChat', async () => chat);
  mock.method(apiClient, 'listMessages', async () => currentMessages);
  mock.method(apiClient, 'ask', async (chatId: string, input: CreateAskInput): Promise<AskResponse> => {
    askCalls.push({ chatId, input });
    const response = {
      user_message: createMessage('message-user', chatId, input.prompt),
      assistant_message: createMessage('message-assistant', chatId, 'Ask provider is not configured.', 'assistant'),
      provider: null,
      used_context_files: [],
    };
    currentMessages = [response.user_message, response.assistant_message];
    return response;
  });
  mock.method(apiClient, 'createMessage', async (chatId: string, input: CreateMessageInput) => {
    createMessageCalls.push({ chatId, input });
    return { message: createMessage('unexpected', chatId, input.content), execution: null };
  });
  mock.method(apiClient, 'listChatExecutions', async (chatId: string) => {
    listExecutionCalls.push(chatId);
    return [];
  });
  mock.method(apiClient, 'refreshExecution', async () => createExecution('execution-1', chat.id, project.id, 'running'));
  mock.method(apiClient, 'getGitStatus', async () => ({ branch: 'main', upstream: 'origin/main', ahead: 0, behind: 0, is_dirty: false, short_text: 'clean', files: [] }));
  mock.method(apiClient, 'getGitDiff', async () => ({ stat: 'No diff is available for the selected project.', diff: '' }));
  mock.method(apiClient, 'commitGit', async () => {
    throw new Error('not used');
  });
  mock.method(apiClient, 'pullRebaseGit', async () => {
    throw new Error('not used');
  });
  mock.method(apiClient, 'pushGit', async () => {
    throw new Error('not used');
  });
  mock.method(apiClient, 'createPullRequest', async () => {
    throw new Error('not used');
  });

  const user = userEvent.setup({ document: dom.window.document });
  const view = render(React.createElement(HomePage));

  await view.findByRole('heading', { name: 'ForgeDesk Operator Console' });

  await waitFor(() => {
    assert.ok(listExecutionCalls.length >= 1);
  });

  const initialExecutionLoads = listExecutionCalls.length;

  await user.type(view.getByLabelText('Message'), 'Can you explain the repo layout?');
  await user.click(view.getByRole('button', { name: 'Ask' }));

  await waitFor(() => {
    assert.equal(askCalls.length, 1);
    assert.ok(view.getByText('Ask provider is not configured.'));
  });

  assert.deepEqual(askCalls[0], {
    chatId: 'chat-1',
    input: {
      project_id: 'project-1',
      prompt: 'Can you explain the repo layout?',
    },
  });
  assert.equal(createMessageCalls.length, 0);
  assert.equal(listExecutionCalls.length, initialExecutionLoads);
});

test('homepage build flow sends safe_run payload with optional model', async () => {
  const project = createProject();
  const chat = createChat('chat-1', project.id, 'General');
  const createMessageCalls: Array<{ chatId: string; input: CreateMessageInput }> = [];
  let messageListCalls = 0;
  let executionListCalls = 0;

  mock.method(apiClient, 'getHealth', async () => createHealth());
  mock.method(apiClient, 'listProjects', async () => [project]);
  mock.method(apiClient, 'createProject', async () => project);
  mock.method(apiClient, 'listChats', async () => [chat]);
  mock.method(apiClient, 'createChat', async () => chat);
  mock.method(apiClient, 'listMessages', async () => {
    messageListCalls += 1;
    return messageListCalls > 1 ? [createMessage('message-1', chat.id, 'Run the build')] : [];
  });
  mock.method(apiClient, 'ask', async () => {
    throw new Error('ask should not be used in build test');
  });
  mock.method(apiClient, 'createMessage', async (chatId: string, input: CreateMessageInput) => {
    createMessageCalls.push({ chatId, input });
    return {
      message: createMessage('message-1', chatId, input.content),
      execution: createExecution('execution-2', chatId, project.id, 'submitted'),
    };
  });
  mock.method(apiClient, 'listChatExecutions', async () => {
    executionListCalls += 1;
    return executionListCalls > 1 ? [createExecution('execution-2', chat.id, project.id, 'submitted')] : [];
  });
  mock.method(apiClient, 'refreshExecution', async () => createExecution('execution-2', chat.id, project.id, 'running'));
  mock.method(apiClient, 'getGitStatus', async () => ({ branch: 'main', upstream: 'origin/main', ahead: 0, behind: 0, is_dirty: false, short_text: 'clean', files: [] }));
  mock.method(apiClient, 'getGitDiff', async () => ({ stat: 'No diff is available for the selected project.', diff: '' }));
  mock.method(apiClient, 'commitGit', async () => {
    throw new Error('not used');
  });
  mock.method(apiClient, 'pullRebaseGit', async () => {
    throw new Error('not used');
  });
  mock.method(apiClient, 'pushGit', async () => {
    throw new Error('not used');
  });
  mock.method(apiClient, 'createPullRequest', async () => {
    throw new Error('not used');
  });

  const user = userEvent.setup({ document: dom.window.document });
  const view = render(React.createElement(HomePage));

  await view.findByRole('heading', { name: 'ForgeDesk Operator Console' });
  await waitFor(() => {
    assert.ok(view.getByRole('radio', { name: /Build/i }));
  });

  await user.click(view.getByRole('radio', { name: /Build/i }));

  await user.type(view.getByLabelText('Message'), 'Run the build');
  await user.type(view.getByLabelText('Build model (optional)'), 'gpt-5.4');
  await user.click(view.getByRole('button', { name: 'Start Build' }));

  await waitFor(() => {
    assert.equal(createMessageCalls.length, 1);
  });

  assert.deepEqual(createMessageCalls[0], {
    chatId: 'chat-1',
    input: {
      role: 'user',
      content: 'Run the build',
      create_execution: true,
      execution: {
        mode: 'safe_run',
        model: 'gpt-5.4',
      },
    },
  });

  await waitFor(() => {
    assert.ok(view.getAllByText('submitted').length >= 1);
  });
});

test('chat panel build submission sends null model when optional field is left blank', async () => {
  const createMessageCalls: Array<{ chatId: string; input: CreateMessageInput }> = [];
  const user = userEvent.setup({ document: dom.window.document });

  const view = render(
    React.createElement(ChatPanel, {
      projectId: 'project-1',
      projectName: 'Alpha',
      chats: [createChat('chat-1', 'project-1', 'General')],
      selectedChatId: 'chat-1',
      selectedChatTitle: 'General',
      messages: [],
      isLoadingChats: false,
      isLoadingMessages: false,
      error: null,
      onSelectChat: () => undefined,
      onCreateChat: async () => undefined,
      onCreateMessage: async (chatId: string, input: CreateMessageInput) => {
        createMessageCalls.push({ chatId, input });
      },
      onAsk: async () => {
        throw new Error('ask should not be used in build submission test');
      },
      showChatManagement: false,
      showConversation: true,
    }),
  );

  await user.click(view.getByRole('radio', { name: /Build/i }));
  await user.type(view.getByLabelText('Message'), 'Apply the requested change');
  await user.click(view.getByRole('button', { name: 'Start Build' }));

  await waitFor(() => {
    assert.equal(createMessageCalls.length, 1);
  });

  assert.deepEqual(createMessageCalls[0], {
    chatId: 'chat-1',
    input: {
      role: 'user',
      content: 'Apply the requested change',
      create_execution: true,
      execution: {
        mode: 'safe_run',
        model: null,
      },
    },
  });
});

test('operator empty states guide no-project no-chat and no-message workflow states', async () => {
  mock.method(apiClient, 'getHealth', async () => createHealth());
  mock.method(apiClient, 'listProjects', async () => []);
  mock.method(apiClient, 'createProject', async () => createProject('project-2', 'Beta'));
  mock.method(apiClient, 'listChats', async () => []);
  mock.method(apiClient, 'createChat', async () => createChat('chat-2', 'project-2', 'Planning'));
  mock.method(apiClient, 'listMessages', async () => []);
  mock.method(apiClient, 'ask', async () => ({
    user_message: createMessage('message-user', 'chat-1', 'ignored'),
    assistant_message: createMessage('message-assistant', 'chat-1', 'ignored', 'assistant'),
    provider: null,
    used_context_files: [],
  }));
  mock.method(apiClient, 'createMessage', async () => ({ message: createMessage('message-1', 'chat-1', 'ignored'), execution: null }));
  mock.method(apiClient, 'listChatExecutions', async () => []);
  mock.method(apiClient, 'refreshExecution', async () => createExecution('execution-1', 'chat-1', 'project-1', 'running'));
  mock.method(apiClient, 'getGitStatus', async () => ({ branch: null, upstream: null, ahead: 0, behind: 0, is_dirty: false, short_text: 'clean', files: [] }));
  mock.method(apiClient, 'getGitDiff', async () => ({ stat: 'No diff is available for the selected project.', diff: '' }));
  mock.method(apiClient, 'commitGit', async () => {
    throw new Error('not used');
  });
  mock.method(apiClient, 'pullRebaseGit', async () => {
    throw new Error('not used');
  });
  mock.method(apiClient, 'pushGit', async () => {
    throw new Error('not used');
  });
  mock.method(apiClient, 'createPullRequest', async () => {
    throw new Error('not used');
  });

  const view = render(React.createElement(HomePage));

  await view.findByRole('heading', { name: 'ForgeDesk Operator Console' });

  assert.ok(view.getByText('No projects yet.'));
  assert.ok(view.getAllByText(/Select a project and chat to begin/i).length >= 1);
});

test('selected chat with no messages shows step-3 empty state guidance', () => {
  const view = render(
    React.createElement(ChatPanel, {
      projectId: 'project-1',
      projectName: 'Alpha',
      chats: [createChat('chat-1', 'project-1', 'General')],
      selectedChatId: 'chat-1',
      selectedChatTitle: 'General',
      messages: [],
      isLoadingChats: false,
      isLoadingMessages: false,
      error: null,
      onSelectChat: () => undefined,
      onCreateChat: async () => undefined,
      onCreateMessage: async () => undefined,
      onAsk: async () => ({
        user_message: createMessage('message-user', 'chat-1', 'ignored'),
        assistant_message: createMessage('message-assistant', 'chat-1', 'ignored', 'assistant'),
        provider: null,
        used_context_files: [],
      }),
      showChatManagement: false,
      showConversation: true,
    }),
  );

  /* The refactored conversation area says "No messages yet" */
  assert.ok(view.getByText(/No messages yet/i));
});
