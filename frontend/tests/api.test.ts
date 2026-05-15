import test from 'node:test';
import assert from 'node:assert/strict';

import {
  ask,
  createMessage,
  getApiBaseUrl,
  getHealth,
  getGitDiff,
} from '../src/lib/api';

type FetchCall = {
  input: RequestInfo | URL;
  init?: RequestInit;
};

const originalFetch = globalThis.fetch;
const originalApiBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL;

function mockJsonResponse(body: unknown, init?: ResponseInit): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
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

  if (originalApiBaseUrl === undefined) {
    delete process.env.NEXT_PUBLIC_API_BASE_URL;
  } else {
    process.env.NEXT_PUBLIC_API_BASE_URL = originalApiBaseUrl;
  }
});

test('ask sends a read-only request to the chat ask endpoint', async () => {
  const calls = setFetch(() =>
    mockJsonResponse({
      user_message: {
        id: 'message-1',
        chat_id: 'chat-1',
        role: 'user',
        content: 'Read README.md',
        metadata_json: { mode: 'ask' },
        created_at: '2026-05-13T00:00:00Z',
      },
      assistant_message: {
        id: 'message-2',
        chat_id: 'chat-1',
        role: 'assistant',
        content: 'Suggestion',
        metadata_json: { mode: 'ask' },
        created_at: '2026-05-13T00:00:00Z',
      },
      model: 'cx/gpt-5.4',
      file_paths: ['README.md'],
    }),
  );

  await ask('chat-1', {
    project_id: 'project-1',
    prompt: 'Read README.md',
    file_paths: ['README.md'],
    model: null,
  });

  assert.equal(calls[0]?.input, 'http://127.0.0.1:9000/chats/chat-1/ask');
  assert.equal(calls[0]?.init?.method, 'POST');
  assert.equal(calls[0]?.init?.body, JSON.stringify({
    project_id: 'project-1',
    prompt: 'Read README.md',
    file_paths: ['README.md'],
    model: null,
  }));
});

test('getApiBaseUrl trims a trailing slash and defaults to localhost backend', () => {
  delete process.env.NEXT_PUBLIC_API_BASE_URL;
  assert.equal(getApiBaseUrl(), 'http://127.0.0.1:9000');

  process.env.NEXT_PUBLIC_API_BASE_URL = 'http://localhost:9000/';
  assert.equal(getApiBaseUrl(), 'http://localhost:9000');
});

test('getHealth builds the expected URL and parses JSON', async () => {
  process.env.NEXT_PUBLIC_API_BASE_URL = 'http://api.example.test/';
  const calls = setFetch(() =>
    mockJsonResponse({
      status: 'ok',
      database: { status: 'ok', detail: null },
      swe_af: {
        status: 'disabled',
        detail: null,
        control_plane: { status: 'disabled', detail: null },
        planner: { status: 'disabled', detail: null },
        fast: { status: 'disabled', detail: null },
      },
    }),
  );

  const response = await getHealth();

  assert.equal(calls.length, 1);
  assert.equal(calls[0]?.input, 'http://api.example.test/health');
  assert.equal(response.status, 'ok');
  assert.equal(response.swe_af.status, 'disabled');
});

test('createMessage sends JSON with a content type header', async () => {
  const calls = setFetch(() =>
    mockJsonResponse({
      message: {
        id: 'message-1',
        chat_id: 'chat-1',
        role: 'user',
        content: 'Run it',
        metadata_json: null,
        created_at: '2026-05-13T00:00:00Z',
      },
      execution: null,
    }),
  );

  await createMessage('chat-1', {
    role: 'user',
    content: 'Run it',
    create_execution: false,
    execution: null,
  });

  assert.equal(calls[0]?.input, 'http://127.0.0.1:9000/chats/chat-1/messages');
  assert.equal(calls[0]?.init?.method, 'POST');
  assert.equal(calls[0]?.init?.body, JSON.stringify({
    role: 'user',
    content: 'Run it',
    create_execution: false,
    execution: null,
  }));

  const headers = new Headers(calls[0]?.init?.headers);
  assert.equal(headers.get('Content-Type'), 'application/json');
});

test('backend error payloads preserve code and detail', async () => {
  setFetch(() =>
    mockJsonResponse(
      {
        code: 'conflict',
        detail: 'project already exists',
      },
      { status: 409, statusText: 'Conflict' },
    ),
  );

  await assert.rejects(
    () => getGitDiff('project-1'),
    (error: unknown) => {
      assert.equal(error instanceof Error, true);
      assert.equal((error as { code: string }).code, 'conflict');
      assert.equal((error as { detail: string }).detail, 'project already exists');
      assert.equal((error as { status: number }).status, 409);
      return true;
    },
  );
});

test('non-json failures fall back to unknown_error details', async () => {
  setFetch(
    () =>
      new Response('gateway timeout', {
        status: 504,
        statusText: 'Gateway Timeout',
        headers: { 'Content-Type': 'text/plain' },
      }),
  );

  await assert.rejects(
    () => getGitDiff('project-2'),
    (error: unknown) => {
      assert.equal((error as { code: string }).code, 'unknown_error');
      assert.equal((error as { detail: string }).detail, 'Gateway Timeout');
      assert.equal((error as { status: number }).status, 504);
      return true;
    },
  );
});
