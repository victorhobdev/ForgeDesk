const { spawn } = require('node:child_process');

/** @typedef {import('./consolidation_policy').ConsolidationPolicy} ConsolidationPolicy */
/** @typedef {import('./shared_types').BlockerKind} BlockerKind */
/** @typedef {import('./shared_types').CommandSpec} CommandSpec */
/** @typedef {import('./shared_types').ValidationRecord} ValidationRecord */

/*
export interface BackendValidator {
  validateRouterExposure(): Promise<ValidationRecord>;
  runPytestIfSupported(): Promise<ValidationRecord>;
}

export interface CommandExecutionResult {
  readonly command: CommandSpec;
  readonly exitCode: number | null;
  readonly stdout: string;
  readonly stderr: string;
  readonly spawnError: NodeJS.ErrnoException | null;
}

export type CommandExecutor = (command: CommandSpec) => Promise<CommandExecutionResult>;
*/

/** @typedef {{ validateRouterExposure(): Promise<ValidationRecord>; runPytestIfSupported(): Promise<ValidationRecord> }} BackendValidator */
/** @typedef {{ readonly command: CommandSpec; readonly exitCode: number | null; readonly stdout: string; readonly stderr: string; readonly spawnError: NodeJS.ErrnoException | null }} CommandExecutionResult */
/** @typedef {(command: CommandSpec) => Promise<CommandExecutionResult>} CommandExecutor */

const ASSERTION_FAILURE_HINTS = [
  /assert/i,
  /expect\(/i,
  /AssertionError/i,
  /failed/i,
  /FAIL\s/i,
  /failing/i,
  /Traceback/i,
  /E\s+AssertionError/i,
];

/** @type {ConsolidationPolicy} */
const consolidationPolicy = {
  forbiddenCommandPatterns: [],
  decideBranchRemediation() {
    return 'stop_for_user';
  },
  classifyBlockerFromCommandFailure(command, stderr, stdout) {
    const text = `${stderr}\n${stdout}`.toLowerCase();
    const joinedCommand = command.join(' ').toLowerCase();

    if (
      text.includes('command not found') ||
      text.includes('no module named pytest') ||
      (joinedCommand.includes('pytest') && text.includes('modulenotfounderror: no module named pytest'))
    ) {
      return 'environment';
    }

    if (ASSERTION_FAILURE_HINTS.some((pattern) => pattern.test(stderr) || pattern.test(stdout))) {
      return 'defect';
    }

    return 'defect';
  },
  decideFileDisposition() {
    return 'commit';
  },
  explainFileDisposition() {
    return 'Present source artifact should be preserved.';
  },
  isPushObserved() {
    return false;
  },
  isCommandForbidden() {
    return false;
  },
  mergeReady() {
    return false;
  },
};

const BACKEND_WORKING_DIRECTORY = '/host-projects/ForgeDesk/backend';

const REQUIRED_BACKEND_PATHS = [
  '/health',
  '/projects/{project_id}/git/status',
  '/projects/{project_id}/git/diff',
  '/projects/{project_id}/git/commit',
  '/projects/{project_id}/git/pull-rebase',
  '/projects/{project_id}/git/push',
  '/projects/{project_id}/git/pr',
];

const ROUTER_PYTHON_SNIPPET =
  "from app.api.router import api_router; paths = {route.path for route in api_router.routes}; required = {'/health','/projects/{project_id}/git/status','/projects/{project_id}/git/diff','/projects/{project_id}/git/commit','/projects/{project_id}/git/pull-rebase','/projects/{project_id}/git/push','/projects/{project_id}/git/pr'}; missing = required - paths; assert not missing, missing; print('router ok')";

const BACKEND_ROUTER_COMMAND = `cd ${BACKEND_WORKING_DIRECTORY} && python -c \"${ROUTER_PYTHON_SNIPPET}\"`;
const BACKEND_PYTEST_COMMAND = `cd ${BACKEND_WORKING_DIRECTORY} && pytest -q tests/unit tests/integration`;
const BACKEND_ROUTER_ARGV = ['python', '-c', ROUTER_PYTHON_SNIPPET];
const BACKEND_PYTEST_ARGV = ['pytest', '-q', 'tests/unit', 'tests/integration'];

/** @param {string} text */
function trimOutput(text) {
  return text.trim();
}

/** @param {CommandExecutionResult} result */
function summarizeOutput(result) {
  return [result.stdout, result.stderr].map(trimOutput).filter(Boolean).join('\n');
}

/** @param {CommandSpec} command */
function defaultCommandExecutor(command) {
  return new Promise((resolve) => {
    const child = spawn(command.argv[0] ?? '', [...command.argv.slice(1)], {
      cwd: command.workingDirectory,
      stdio: ['ignore', 'pipe', 'pipe'],
    });

    let stdout = '';
    let stderr = '';
    /** @type {NodeJS.ErrnoException | null} */
    let spawnError = null;

    child.stdout?.setEncoding('utf8');
    child.stderr?.setEncoding('utf8');
    child.stdout?.on('data', (chunk) => {
      stdout += chunk;
    });
    child.stderr?.on('data', (chunk) => {
      stderr += chunk;
    });
    child.on('error', (error) => {
      spawnError = error;
    });
    child.on('close', (exitCode) => {
      resolve({
        command,
        exitCode,
        stdout,
        stderr,
        spawnError,
      });
    });
  });
}

/**
 * @param {string} id
 * @param {readonly string[]} argv
 * @param {CommandSpec['purpose']} purpose
 * @returns {CommandSpec}
 */
function createCommandSpec(id, argv, purpose) {
  return {
    id,
    argv: [...argv],
    workingDirectory: BACKEND_WORKING_DIRECTORY,
    forbiddenByPolicy: false,
    purpose,
  };
}

/** @param {string} detail */
function parseMissingPaths(detail) {
  return REQUIRED_BACKEND_PATHS.filter((path) => detail.includes(path));
}

/** @param {readonly string[]} missingPaths */
function routerValidationSummary(missingPaths) {
  if (missingPaths.length === 0) {
    return 'Backend router exposes /health and all git routes.';
  }

  return `Backend router is missing required paths: ${missingPaths.join(', ')}.`;
}

/**
 * @param {ValidationRecord['name']} name
 * @param {string} commandId
 * @param {string} summary
 * @param {string} detail
 * @returns {ValidationRecord}
 */
function blockedValidation(name, commandId, summary, detail) {
  return {
    name,
    outcome: 'blocked',
    blocker: 'environment',
    support: 'unsupported_environment',
    commandIds: [commandId],
    summary,
    detail,
  };
}

/**
 * @param {ValidationRecord['name']} name
 * @param {string} commandId
 * @param {string} summary
 * @param {string} detail
 * @param {BlockerKind} blocker
 * @returns {ValidationRecord}
 */
function failedValidation(name, commandId, summary, detail, blocker) {
  return {
    name,
    outcome: 'failed',
    blocker,
    support: 'supported',
    commandIds: [commandId],
    summary,
    detail,
  };
}

class DefaultBackendValidator {
  /** @param {{ executor?: CommandExecutor, policy?: ConsolidationPolicy }=} options */
  constructor(options = {}) {
    this.execute = options.executor ?? defaultCommandExecutor;
    this.policy = options.policy ?? consolidationPolicy;
  }

  /** @returns {Promise<ValidationRecord>} */
  async validateRouterExposure() {
    const command = createCommandSpec('backend-router-1', BACKEND_ROUTER_ARGV, 'backend_router_check');
    const result = await this.execute(command);
    const detail = trimOutput(summarizeOutput(result)) || (result.spawnError?.message ?? 'No output captured.');

    if (result.exitCode === 0) {
      return {
        name: 'backend-router',
        outcome: 'passed',
        blocker: null,
        support: 'supported',
        commandIds: [command.id],
        summary: 'Backend router exposes /health and all git routes.',
        detail,
      };
    }

    const missingPaths = parseMissingPaths(detail);
    if (missingPaths.length > 0) {
      return failedValidation('backend-router', command.id, routerValidationSummary(missingPaths), detail, 'defect');
    }

    return blockedValidation(
      'backend-router',
      command.id,
      'Backend router validation was blocked by the environment.',
      detail,
    );
  }

  /** @returns {Promise<ValidationRecord>} */
  async runPytestIfSupported() {
    const command = createCommandSpec('backend-pytest-1', BACKEND_PYTEST_ARGV, 'backend_pytest');
    const result = await this.execute(command);
    const detail = trimOutput(summarizeOutput(result)) || (result.spawnError?.message ?? 'No output captured.');

    if (result.exitCode === 0) {
      return {
        name: 'backend-pytest',
        outcome: 'passed',
        blocker: null,
        support: 'supported',
        commandIds: [command.id],
        summary: 'Backend pytest suite passed.',
        detail,
      };
    }

    const blocker = this.policy.classifyBlockerFromCommandFailure(command.argv, result.stderr, result.stdout);
    if (blocker === 'environment') {
      return blockedValidation(
        'backend-pytest',
        command.id,
        'Backend pytest could not run because required environment support is unavailable.',
        detail,
      );
    }

    return failedValidation(
      'backend-pytest',
      command.id,
      'Backend pytest reported failing tests or application behavior defects.',
      detail,
      'defect',
    );
  }
}

/** @param {{ executor?: CommandExecutor, policy?: ConsolidationPolicy }=} options */
function createBackendValidator(options = {}) {
  return new DefaultBackendValidator(options);
}

const backendValidator = createBackendValidator();

module.exports = {
  BACKEND_PYTEST_ARGV,
  BACKEND_PYTEST_COMMAND,
  BACKEND_ROUTER_ARGV,
  BACKEND_ROUTER_COMMAND,
  BACKEND_WORKING_DIRECTORY,
  DefaultBackendValidator,
  REQUIRED_BACKEND_PATHS,
  ROUTER_PYTHON_SNIPPET,
  backendValidator,
  createBackendValidator,
  default: backendValidator,
};
