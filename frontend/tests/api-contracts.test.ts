import test from 'node:test';
import assert from 'node:assert/strict';

import { createAsk, createMessage } from '../src/lib/api';
import type { AskResponse, ChatRunMode, CreateAskInput, CreateMessageInput } from '../src/lib/types';

type FetchCall = {
  input: RequestInfo | URL;
  init?: RequestInit;
};

const originalFetch = globalThis.fetch;

function mockJsonResponse(body: unknown, init?: ResponseInit): Response {
  return new Response(JSON.stringify(body), {
    status: 201,
    headers: { 'Content-Type': 'application/json' },
    ...init,
  });
}

function setFetch(handler: (call: FetchCall) => Promise<Response> | Response): FetchCall[] {
  const calls: FetchCall[] = [];

  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const call = { input, init };
    calls.push(call);
    return handler(call);
  }) as typeof fetch;

  return calls;
}

test.afterEach(() => {
  globalThis.fetch = originalFetch;
});

test('ask response contract supports provider-present typing and ask mode union', async () => {
  const runMode: ChatRunMode = 'ask';
  const askInput: CreateAskInput = {
    project_id: 'project-1',
    prompt: 'Summarize the repository.',
  };
  const calls = setFetch(() =>
    mockJsonResponse({
      user_message: {
        id: 'message-1',
        chat_id: 'chat-1',
        role: 'user',
        content: 'Summarize the repository.',
        metadata_json: { mode: 'ask' },
        created_at: '2026-05-13T00:00:00Z',
      },
      assistant_message: {
        id: 'message-2',
        chat_id: 'chat-1',
        role: 'assistant',
        content: 'This repository provides a local operator console.',
        metadata_json: { mode: 'ask', provider: 'omniroute' },
        created_at: '2026-05-13T00:00:01Z',
      },
      provider: 'omniroute',
      used_context_files: ['README.md'],
    }),
  );

  const response: AskResponse = await createAsk('chat-1', askInput);

  assert.equal(runMode, 'ask');
  assert.equal(calls[0]?.input, 'http://localhost:8000/chats/chat-1/ask');
  assert.equal(calls[0]?.init?.method, 'POST');
  assert.equal(calls[0]?.init?.body, JSON.stringify(askInput));
  assert.equal(response.provider, 'omniroute');
  assert.deepEqual(response.used_context_files, ['README.md']);
  assert.equal(response.assistant_message.role, 'assistant');
});

test('ask response contract supports provider-null prompt-only responses', async () => {
  const calls = setFetch(() =>
    mockJsonResponse({
      user_message: {
        id: 'message-3',
        chat_id: 'chat-2',
        role: 'user',
        content: 'Can you answer without context files?',
        metadata_json: { mode: 'ask', used_context_files: [] },
        created_at: '2026-05-13T00:00:02Z',
      },
      assistant_message: {
        id: 'message-4',
        chat_id: 'chat-2',
        role: 'assistant',
        content: 'Ask provider is not configured.',
        metadata_json: { mode: 'ask', provider: null, used_context_files: [] },
        created_at: '2026-05-13T00:00:03Z',
      },
      provider: null,
      used_context_files: [],
    }),
  );

  const response = await createAsk('chat-2', {
    project_id: 'project-2',
    prompt: 'Can you answer without context files?',
  });

  assert.equal(calls[0]?.input, 'http://localhost:8000/chats/chat-2/ask');
  assert.equal(response.provider, null);
  assert.deepEqual(response.used_context_files, []);
  assert.equal(response.assistant_message.content, 'Ask provider is not configured.');
});

test('build message route and typing remain unchanged', async () => {
  const buildMode: ChatRunMode = 'build';
  const messageInput: CreateMessageInput = {
    role: 'user',
    content: 'Implement the feature.',
    create_execution: true,
    execution: {
      mode: 'safe_run',
      model: null,
    },
  };
  const calls = setFetch(() =>
    mockJsonResponse({
      message: {
        id: 'message-5',
        chat_id: 'chat-3',
        role: 'user',
        content: 'Implement the feature.',
        metadata_json: null,
        created_at: '2026-05-13T00:00:04Z',
      },
      execution: null,
    }),
  );

  await createMessage('chat-3', messageInput);

  assert.equal(buildMode, 'build');
  assert.equal(calls[0]?.input, 'http://localhost:8000/chats/chat-3/messages');
  assert.equal(calls[0]?.init?.body, JSON.stringify(messageInput));
});
