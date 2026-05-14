const assert = require('node:assert/strict');
const fs = require('node:fs');
const testModule = require('node:test');

const test = testModule.default ?? testModule.test;
const backendValidatorModule = require('./backend_validator');
const backendValidatorSourcePath = require.resolve('./backend_validator.ts');

/** @typedef {import('./shared_types').CommandSpec} CommandSpec */
/** @typedef {import('./shared_types').ValidationRecord} ValidationRecord */
/** @typedef {import('./backend_validator').CommandExecutionResult} CommandExecutionResult */

const {
  BACKEND_PYTEST_ARGV,
  BACKEND_PYTEST_COMMAND,
  BACKEND_ROUTER_ARGV,
  BACKEND_ROUTER_COMMAND,
  createBackendValidator,
} = backendValidatorModule;

/**
 * @param {CommandSpec} command
 * @param {Partial<CommandExecutionResult>=} overrides
 * @returns {CommandExecutionResult}
 */
function buildResult(command, overrides = {}) {
  return {
    command,
    exitCode: overrides.exitCode ?? 0,
    stdout: overrides.stdout ?? '',
    stderr: overrides.stderr ?? '',
    spawnError: overrides.spawnError ?? null,
  };
}

test('backend_validator source exports the architecture-defined BackendValidator interface', () => {
  const source = fs.readFileSync(backendValidatorSourcePath, 'utf8');

  assert.match(source, /export interface BackendValidator\s*\{\s*validateRouterExposure\(\): Promise<ValidationRecord>;\s*runPytestIfSupported\(\): Promise<ValidationRecord>;\s*\}/s);
});

test('validateRouterExposure passes when backend router exposes all required paths', async () => {
  /** @type {CommandSpec[]} */
  const seenCommands = [];
  const validator = createBackendValidator({
    executor: async (command) => {
      seenCommands.push(command);
      return buildResult(command, { stdout: 'router ok\n' });
    },
  });

  const validation = await validator.validateRouterExposure();

  assert.equal(seenCommands.length, 1);
  assert.deepEqual(seenCommands[0]?.argv, BACKEND_ROUTER_ARGV);
  assert.equal(BACKEND_ROUTER_COMMAND, 'cd /host-projects/ForgeDesk/backend && python -c "from app.api.router import api_router; paths = {route.path for route in api_router.routes}; required = {\'/health\',\'/projects/{project_id}/git/status\',\'/projects/{project_id}/git/diff\',\'/projects/{project_id}/git/commit\',\'/projects/{project_id}/git/pull-rebase\',\'/projects/{project_id}/git/push\',\'/projects/{project_id}/git/pr\'}; missing = required - paths; assert not missing, missing; print(\'router ok\')"');
  assert.equal(validation.name, 'backend-router');
  assert.equal(validation.outcome, 'passed');
  assert.equal(validation.blocker, null);
  assert.equal(validation.support, 'supported');
  assert.deepEqual(validation.commandIds, ['backend-router-1']);
  assert.equal(validation.summary, 'Backend router exposes /health and all git routes.');
  assert.equal(validation.detail, 'router ok');
});

test('validateRouterExposure reports a defect only when required backend paths are missing', async () => {
  const validator = createBackendValidator({
    executor: async (command) =>
      buildResult(command, {
        exitCode: 1,
        stderr: "AssertionError: {'/health', '/projects/{project_id}/git/push'}",
      }),
  });

  const validation = await validator.validateRouterExposure();

  assert.equal(validation.outcome, 'failed');
  assert.equal(validation.blocker, 'defect');
  assert.equal(validation.support, 'supported');
  assert.deepEqual(validation.commandIds, ['backend-router-1']);
  assert.match(validation.summary, /\/health/);
  assert.match(validation.summary, /\/projects\/\{project_id\}\/git\/push/);
  assert.match(validation.detail, /AssertionError/);
});

test('runPytestIfSupported classifies missing pytest executable as blocked environment', async () => {
  /** @type {string[]} */
  const seenCommands = [];
  const validator = createBackendValidator({
    executor: async (command) => {
      const commandText = `cd ${command.workingDirectory} && ${command.argv.join(' ')}`;
      seenCommands.push(commandText);
      return buildResult(command, { exitCode: 127, stderr: '/bin/sh: pytest: command not found' });
    },
  });

  const validation = await validator.runPytestIfSupported();

  assert.deepEqual(seenCommands, [BACKEND_PYTEST_COMMAND]);
  assert.deepEqual(BACKEND_PYTEST_ARGV, ['pytest', '-q', 'tests/unit', 'tests/integration']);
  assert.equal(validation.outcome, 'blocked');
  assert.equal(validation.blocker, 'environment');
  assert.equal(validation.support, 'unsupported_environment');
  assert.deepEqual(validation.commandIds, ['backend-pytest-1']);
  assert.match(validation.summary, /required environment support is unavailable/);
  assert.match(validation.detail, /command not found/);
});

test('runPytestIfSupported classifies missing pytest module imports as blocked environment', async () => {
  const validator = createBackendValidator({
    executor: async (command) =>
      buildResult(command, {
        exitCode: 1,
        stderr: 'Traceback (most recent call last):\nModuleNotFoundError: No module named pytest\n',
      }),
  });

  const validation = await validator.runPytestIfSupported();

  assert.equal(validation.outcome, 'blocked');
  assert.equal(validation.blocker, 'environment');
  assert.equal(validation.support, 'unsupported_environment');
  assert.deepEqual(validation.commandIds, ['backend-pytest-1']);
  assert.match(validation.detail, /No module named pytest/);
});

test('runPytestIfSupported classifies executed pytest assertion failures as defects', async () => {
  const validator = createBackendValidator({
    executor: async (command) =>
      buildResult(command, {
        exitCode: 1,
        stdout: 'F..\n=================================== FAILURES ===================================\n',
        stderr: 'E   AssertionError: expected ok to equal degraded\n',
      }),
  });

  const validation = await validator.runPytestIfSupported();

  assert.equal(validation.outcome, 'failed');
  assert.equal(validation.blocker, 'defect');
  assert.equal(validation.support, 'supported');
  assert.deepEqual(validation.commandIds, ['backend-pytest-1']);
  assert.equal(validation.summary, 'Backend pytest reported failing tests or application behavior defects.');
  assert.match(validation.detail, /AssertionError/);
});
