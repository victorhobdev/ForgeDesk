import test from 'node:test';
import assert from 'node:assert/strict';

import type {
  CreateExecutionInput,
  CreateMessageInput,
  ExecutionMode,
  HealthResponse,
} from '../src/lib/types';

test('health response contract expects nested swe_af dependency fields', () => {
  const health: HealthResponse = {
    status: 'ok',
    database: {
      status: 'ok',
      detail: null,
    },
    swe_af: {
      status: 'ok',
      detail: null,
      control_plane: {
        status: 'ok',
        detail: null,
      },
      planner: {
        status: 'ok',
        detail: null,
      },
      fast: {
        status: 'ok',
        detail: null,
      },
    },
  };

  assert.deepEqual(Object.keys(health.swe_af).sort(), [
    'control_plane',
    'detail',
    'fast',
    'planner',
    'status',
  ]);
  assert.deepEqual(Object.keys(health.swe_af.control_plane).sort(), ['detail', 'status']);
  assert.deepEqual(Object.keys(health.swe_af.planner).sort(), ['detail', 'status']);
  assert.deepEqual(Object.keys(health.swe_af.fast).sort(), ['detail', 'status']);
});

test('public execution mode contract is safe_run only', () => {
  const mode: ExecutionMode = 'safe_run';
  const executionInput: CreateExecutionInput = {
    chat_id: 'chat-1',
    project_id: 'project-1',
    mode,
    goal: 'Run safely',
  };
  const messageInput: CreateMessageInput = {
    role: 'user',
    content: 'Run safely',
    create_execution: true,
    execution: {
      mode,
      model: null,
    },
  };

  assert.equal(mode, 'safe_run');
  assert.equal(executionInput.mode, 'safe_run');
  assert.equal(messageInput.execution?.mode, 'safe_run');
});
