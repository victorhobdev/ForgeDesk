const { readFile, stat } = require('node:fs/promises');
const { execFile } = require('node:child_process');
const { promisify } = require('node:util');

/** @typedef {import('./shared_types').ValidationRecord} ValidationRecord */

/*
export interface FrontendEnvironmentProbe {
  nodeModulesPresent: boolean;
  packageResolutionAvailable: boolean;
  detail: string;
}

export interface FrontendValidator {
  probeEnvironment(): Promise<FrontendEnvironmentProbe>;
  validateRouteLiterals(): Promise<ValidationRecord>;
  runTestsIfSupported(): Promise<ValidationRecord>;
  runBuildIfSupported(): Promise<ValidationRecord>;
}
*/

/**
 * @typedef {object} FrontendEnvironmentProbe
 * @property {boolean} nodeModulesPresent
 * @property {boolean} packageResolutionAvailable
 * @property {string} detail
 */

/**
 * @typedef {object} FrontendValidator
 * @property {() => Promise<FrontendEnvironmentProbe>} probeEnvironment
 * @property {() => Promise<ValidationRecord>} validateRouteLiterals
 * @property {() => Promise<ValidationRecord>} runTestsIfSupported
 * @property {() => Promise<ValidationRecord>} runBuildIfSupported
 */

/**
 * @typedef {object} CommandResult
 * @property {readonly string[]} argv
 * @property {number | null} exitCode
 * @property {string} stdout
 * @property {string} stderr
 */

/**
 * @typedef {object} FrontendValidatorOptions
 * @property {string=} frontendRoot
 * @property {string=} apiSourcePath
 * @property {(path: string) => Promise<string>=} readTextFile
 * @property {(path: string) => Promise<boolean>=} directoryExists
 * @property {(argv: readonly string[]) => Promise<CommandResult>=} runCommand
 */

/**
 * @typedef {object} ProbeState
 * @property {FrontendEnvironmentProbe} probe
 * @property {readonly string[]} commandIds
 */

const execFileAsync = promisify(execFile);

const FRONTEND_ROOT = '/host-projects/ForgeDesk/frontend';
const FRONTEND_API_SOURCE_PATH = '/host-projects/ForgeDesk/frontend/src/lib/api.ts';
const PACKAGE_RESOLUTION_TEST_NAME = 'getApiBaseUrl trims a trailing slash and defaults to localhost backend';

const REQUIRED_FRONTEND_GIT_ROUTE_LITERALS = [
  '/projects/${projectId}/git/status',
  '/projects/${projectId}/git/diff',
  '/projects/${projectId}/git/commit',
  '/projects/${projectId}/git/pull-rebase',
  '/projects/${projectId}/git/push',
  '/projects/${projectId}/git/pr',
];

const COMMAND_IDS = {
  routeLiterals: 'frontend-route-literals-source-read',
  nodeModulesProbe: 'frontend-probe-node-modules',
  startupProbe: 'frontend-probe-package-resolution',
  startupProbeFallback: 'frontend-probe-package-resolution-fallback',
  tests: 'frontend-tests-command',
  build: 'frontend-build-command',
};

const FRONTEND_ENVIRONMENT_COMMAND_HINTS = [/tsx/i, /next/i, /npm/i, /frontend/i];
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

/** @param {unknown} error */
function isMissingFileError(error) {
  return Boolean(error && typeof error === 'object' && 'code' in error && error.code === 'ENOENT');
}

/** @param {string} path */
async function defaultReadTextFile(path) {
  return readFile(path, 'utf8');
}

/** @param {string} path */
async function defaultDirectoryExists(path) {
  try {
    return (await stat(path)).isDirectory();
  } catch (error) {
    if (isMissingFileError(error)) {
      return false;
    }

    throw error;
  }
}

/** @param {readonly string[]} argv */
async function defaultRunCommand(argv) {
  try {
    const { stdout, stderr } = await execFileAsync(argv[0], argv.slice(1), {
      encoding: 'utf8',
      maxBuffer: 10 * 1024 * 1024,
    });

    return {
      argv,
      exitCode: 0,
      stdout,
      stderr,
    };
  } catch (error) {
    return {
      argv,
      exitCode: typeof error?.code === 'number' ? error.code : null,
      stdout: error?.stdout ?? '',
      stderr: error?.stderr ?? (typeof error?.code === 'string' ? `${argv[0]}: ${error.code}` : error?.message ?? 'command failed'),
    };
  }
}

/** @param {readonly string[]} argv @param {string} stdout @param {string} stderr */
function summarizeCommandFailure(argv, stdout, stderr) {
  const blocker = classifyBlockerFromCommandFailure(argv, stderr, stdout);
  return blocker === 'environment' ? 'blocked/environment' : 'failed/defect';
}

/** @param {CommandResult} result */
function indicatesUnsupportedPatternArgument(result) {
  const text = `${result.stderr}\n${result.stdout}`;
  return /test-name-pattern/i.test(text) && /(unknown|unsupported|unexpected|unrecognized|invalid|bad option)/i.test(text);
}

/** @param {CommandResult} result */
function packageResolutionBlocked(result) {
  return classifyBlockerFromCommandFailure(result.argv, result.stderr, result.stdout) === 'environment';
}

/**
 * @param {readonly string[]} command
 * @param {string} stderr
 * @param {string} stdout
 * @returns {'environment' | 'defect' | 'hygiene'}
 */
function classifyBlockerFromCommandFailure(command, stderr, stdout) {
  const text = `${stderr}\n${stdout}`.toLowerCase();
  const joinedCommand = command.join(' ').toLowerCase();

  if (
    text.includes('command not found') ||
    text.includes('no module named pytest') ||
    (text.includes('cannot find module') && FRONTEND_ENVIRONMENT_COMMAND_HINTS.some((pattern) => pattern.test(joinedCommand))) ||
    (text.includes('module not found') && FRONTEND_ENVIRONMENT_COMMAND_HINTS.some((pattern) => pattern.test(joinedCommand))) ||
    text.includes('frontend/node_modules absent') ||
    text.includes('node_modules absent')
  ) {
    return 'environment';
  }

  if (
    text.includes('missing required paths') ||
    text.includes('router path') ||
    ASSERTION_FAILURE_HINTS.some((pattern) => pattern.test(stderr) || pattern.test(stdout))
  ) {
    return 'defect';
  }

  return 'defect';
}

/**
 * @param {'frontend-tests' | 'frontend-build'} name
 * @param {string} summary
 * @param {string} detail
 * @param {readonly string[]} commandIds
 * @returns {ValidationRecord}
 */
function createBlockedRecord(name, summary, detail, commandIds) {
  return {
    name,
    outcome: 'blocked',
    blocker: 'environment',
    support: 'unsupported_environment',
    commandIds,
    summary,
    detail,
  };
}

class DefaultFrontendValidator {
  /** @param {FrontendValidatorOptions=} options */
  constructor(options = {}) {
    this.frontendRoot = options.frontendRoot ?? FRONTEND_ROOT;
    this.apiSourcePath = options.apiSourcePath ?? FRONTEND_API_SOURCE_PATH;
    this.readTextFile = options.readTextFile ?? defaultReadTextFile;
    this.directoryExists = options.directoryExists ?? defaultDirectoryExists;
    this.runCommand = options.runCommand ?? defaultRunCommand;
    this.probeStatePromise = null;
  }

  /** @returns {Promise<FrontendEnvironmentProbe>} */
  async probeEnvironment() {
    const state = await this.probeEnvironmentState();
    return state.probe;
  }

  /** @returns {Promise<ValidationRecord>} */
  async validateRouteLiterals() {
    const source = await this.readTextFile(this.apiSourcePath);
    const missingLiterals = REQUIRED_FRONTEND_GIT_ROUTE_LITERALS.filter((literal) => !source.includes(literal));

    if (missingLiterals.length === 0) {
      return {
        name: 'frontend-route-literals',
        outcome: 'passed',
        blocker: null,
        support: 'supported',
        commandIds: [COMMAND_IDS.routeLiterals],
        summary: 'Frontend source preserves every required backend git route literal.',
        detail: `Validated exact route literals in frontend/src/lib/api.ts: ${REQUIRED_FRONTEND_GIT_ROUTE_LITERALS.join(', ')}`,
      };
    }

    return {
      name: 'frontend-route-literals',
      outcome: 'failed',
      blocker: 'defect',
      support: 'supported',
      commandIds: [COMMAND_IDS.routeLiterals],
      summary: 'Frontend source is missing one or more required backend git route literals.',
      detail: `Missing required route literals in frontend/src/lib/api.ts: ${missingLiterals.join(', ')}`,
    };
  }

  /** @returns {Promise<ValidationRecord>} */
  async runTestsIfSupported() {
    const probeState = await this.probeEnvironmentState();
    const commandIds = [...probeState.commandIds];

    if (!probeState.probe.nodeModulesPresent) {
      return createBlockedRecord(
        'frontend-tests',
        'Frontend tests were blocked because frontend/node_modules is absent.',
        probeState.probe.detail,
        commandIds,
      );
    }

    if (!probeState.probe.packageResolutionAvailable) {
      return createBlockedRecord(
        'frontend-tests',
        'Frontend tests were blocked because package resolution is unusable in the current environment.',
        probeState.probe.detail,
        commandIds,
      );
    }

    const testCommand = ['npm', '--prefix', this.frontendRoot, 'test', '--', '--runInBand'];
    const testResult = await this.runCommand(testCommand);
    commandIds.push(COMMAND_IDS.tests);

    if (testResult.exitCode === 0) {
      return {
        name: 'frontend-tests',
        outcome: 'passed',
        blocker: null,
        support: 'supported',
        commandIds,
        summary: 'Frontend tests passed in the existing dependency environment.',
        detail: 'npm test completed successfully without requiring dependency installation.',
      };
    }

    if (packageResolutionBlocked(testResult)) {
      return createBlockedRecord(
        'frontend-tests',
        'Frontend tests were blocked by an environment startup failure.',
        `npm test could not start because package resolution failed (${summarizeCommandFailure(testResult.argv, testResult.stdout, testResult.stderr)}). stderr: ${testResult.stderr || '(empty)'} stdout: ${testResult.stdout || '(empty)'}`,
        commandIds,
      );
    }

    return {
      name: 'frontend-tests',
      outcome: 'failed',
      blocker: 'defect',
      support: 'supported',
      commandIds,
      summary: 'Frontend tests executed but reported a product defect.',
      detail: `npm test started successfully and then failed (${summarizeCommandFailure(testResult.argv, testResult.stdout, testResult.stderr)}). stderr: ${testResult.stderr || '(empty)'} stdout: ${testResult.stdout || '(empty)'}`,
    };
  }

  /** @returns {Promise<ValidationRecord>} */
  async runBuildIfSupported() {
    const probeState = await this.probeEnvironmentState();
    const commandIds = [...probeState.commandIds];

    if (!probeState.probe.nodeModulesPresent) {
      return createBlockedRecord(
        'frontend-build',
        'Frontend build was blocked because frontend/node_modules is absent.',
        probeState.probe.detail,
        commandIds,
      );
    }

    if (!probeState.probe.packageResolutionAvailable) {
      return createBlockedRecord(
        'frontend-build',
        'Frontend build was blocked because package resolution is unusable in the current environment.',
        probeState.probe.detail,
        commandIds,
      );
    }

    const buildCommand = ['npm', '--prefix', this.frontendRoot, 'run', 'build'];
    const buildResult = await this.runCommand(buildCommand);
    commandIds.push(COMMAND_IDS.build);

    if (buildResult.exitCode === 0) {
      return {
        name: 'frontend-build',
        outcome: 'passed',
        blocker: null,
        support: 'supported',
        commandIds,
        summary: 'Frontend build passed in the existing dependency environment.',
        detail: 'npm run build completed successfully without requiring dependency installation.',
      };
    }

    if (packageResolutionBlocked(buildResult)) {
      return createBlockedRecord(
        'frontend-build',
        'Frontend build was blocked by an environment startup failure.',
        `npm run build could not start because package resolution failed (${summarizeCommandFailure(buildResult.argv, buildResult.stdout, buildResult.stderr)}). stderr: ${buildResult.stderr || '(empty)'} stdout: ${buildResult.stdout || '(empty)'}`,
        commandIds,
      );
    }

    return {
      name: 'frontend-build',
      outcome: 'failed',
      blocker: 'defect',
      support: 'supported',
      commandIds,
      summary: 'Frontend build executed but reported a product defect.',
      detail: `npm run build started successfully and then failed (${summarizeCommandFailure(buildResult.argv, buildResult.stdout, buildResult.stderr)}). stderr: ${buildResult.stderr || '(empty)'} stdout: ${buildResult.stdout || '(empty)'}`,
    };
  }

  /** @returns {Promise<ProbeState>} */
  async probeEnvironmentState() {
    if (!this.probeStatePromise) {
      this.probeStatePromise = this.createProbeState();
    }

    return this.probeStatePromise;
  }

  /** @returns {Promise<ProbeState>} */
  async createProbeState() {
    const nodeModulesPath = `${this.frontendRoot}/node_modules`;
    const nodeModulesPresent = await this.directoryExists(nodeModulesPath);
    const commandIds = [COMMAND_IDS.nodeModulesProbe];

    if (!nodeModulesPresent) {
      return {
        probe: {
          nodeModulesPresent: false,
          packageResolutionAvailable: false,
          detail: 'frontend/node_modules absent; test and build validation are blocked/environment without installation.',
        },
        commandIds,
      };
    }

    const startupProbe = [
      'npm',
      '--prefix',
      this.frontendRoot,
      'test',
      '--',
      '--runInBand',
      `--test-name-pattern=${PACKAGE_RESOLUTION_TEST_NAME}`,
    ];
    const startupResult = await this.runCommand(startupProbe);
    commandIds.push(COMMAND_IDS.startupProbe);

    if (startupResult.exitCode === 0) {
      return {
        probe: {
          nodeModulesPresent: true,
          packageResolutionAvailable: true,
          detail: 'frontend/node_modules is present and the targeted npm test startup probe resolved packages successfully.',
        },
        commandIds,
      };
    }

    if (indicatesUnsupportedPatternArgument(startupResult)) {
      const fallbackProbe = ['npm', '--prefix', this.frontendRoot, 'test', '--', '--runInBand'];
      const fallbackResult = await this.runCommand(fallbackProbe);
      commandIds.push(COMMAND_IDS.startupProbeFallback);

      if (packageResolutionBlocked(fallbackResult)) {
        return {
          probe: {
            nodeModulesPresent: true,
            packageResolutionAvailable: false,
            detail:
              'frontend/node_modules is present, but npm test fallback startup still failed with blocked/environment package resolution. The targeted test-name-pattern probe was unsupported by the local runner.',
          },
          commandIds,
        };
      }

      return {
        probe: {
          nodeModulesPresent: true,
          packageResolutionAvailable: true,
          detail:
            'frontend/node_modules is present and package resolution is available. The targeted test-name-pattern probe was unsupported, so the first full npm test execution was used as the startup probe instead.',
        },
        commandIds,
      };
    }

    if (packageResolutionBlocked(startupResult)) {
      return {
        probe: {
          nodeModulesPresent: true,
          packageResolutionAvailable: false,
          detail:
            'frontend/node_modules is present, but npm test could not start because package resolution failed in the current environment.',
        },
        commandIds,
      };
    }

    return {
      probe: {
        nodeModulesPresent: true,
        packageResolutionAvailable: true,
        detail:
          'frontend/node_modules is present and npm test reached executable test logic, so package resolution is considered available even though the startup probe exited non-zero.',
      },
      commandIds,
    };
  }
}

/** @param {FrontendValidatorOptions=} options @returns {FrontendValidator} */
function createFrontendValidator(options = {}) {
  return new DefaultFrontendValidator(options);
}

const frontendValidator = createFrontendValidator();

module.exports = {
  FRONTEND_ROOT,
  FRONTEND_API_SOURCE_PATH,
  PACKAGE_RESOLUTION_TEST_NAME,
  REQUIRED_FRONTEND_GIT_ROUTE_LITERALS,
  DefaultFrontendValidator,
  createFrontendValidator,
  frontendValidator,
  default: frontendValidator,
};
