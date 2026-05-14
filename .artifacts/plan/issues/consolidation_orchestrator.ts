const { access, mkdir, readFile, writeFile } = require('node:fs/promises');
const { constants: fsConstants } = require('node:fs');
const { dirname, join } = require('node:path');
const { execFile: execFileCallback } = require('node:child_process');
const { promisify } = require('node:util');

const ledgerModule = require('./command_ledger');
const reportWriterModule = require('./report_writer');
const repositoryAuditorModule = require('./repository_auditor');
const backendValidatorModule = require('./backend_validator');
const frontendValidatorModule = require('./frontend_validator');
const postgresValidatorModule = require('./postgres_validator');

/** @typedef {import('./shared_types').BranchStatus} BranchStatus */
/** @typedef {import('./shared_types').BlockerKind} BlockerKind */
/** @typedef {import('./shared_types').CommandRecord} CommandRecord */
/** @typedef {import('./shared_types').CommandSpec} CommandSpec */
/** @typedef {import('./shared_types').ConsolidationReportData} ConsolidationReportData */
/** @typedef {import('./shared_types').FileDispositionDecision} FileDispositionDecision */
/** @typedef {import('./shared_types').FileStateEvidence} FileStateEvidence */
/** @typedef {import('./shared_types').IgnoreRuleCheck} IgnoreRuleCheck */
/** @typedef {import('./shared_types').ResidualStatusJustification} ResidualStatusJustification */
/** @typedef {import('./shared_types').ValidationRecord} ValidationRecord */
/** @typedef {import('./consolidation_policy').ConsolidationPolicy} ConsolidationPolicy */

/*
export interface ConsolidationOrchestrator {
  run(): Promise<void>;
}
*/

const execFile = promisify(execFileCallback);

const EXPECTED_BRANCH = 'feature/4c8133af-continue-forgedesk';
const CANONICAL_REPO_ROOT = '/host-projects/ForgeDesk';
const CANONICAL_REPORT_PATH = '/host-projects/ForgeDesk/.artifacts/plan/consolidation-report.md';
const CANONICAL_LEDGER_PATH = '/host-projects/ForgeDesk/.artifacts/plan/consolidation-command-log.json';
const SAFE_CANDIDATE_PATHS = [
  '.agentfield_output.json',
  'frontend/package-lock.json',
  'frontend/next-env.d.ts',
  'backend/tests/integration/test_app_router_route_contracts.py',
  'backend/tests/integration/test_bootstrap_editable_install_contracts.py',
  'backend/tests/integration/test_main_health_app_assembly.py',
  'frontend/tests/api_git_route_contract.test.ts',
];

function createFallbackPolicy() {
  const forbiddenCommandPatterns = [
    /\bnpm\s+install\b/,
    /\bnpm\s+ci\b/,
    /\bnpm\s+update\b/,
    /\bnpm\s+audit\s+fix\b/,
    /\bnpx\b/,
    /\byarn\b/,
    /\bpnpm\b/,
    /\bcorepack\b/,
    /\bpip\s+install\b/,
    /\bpoetry\s+install\b/,
  ];

  const requiredAlwaysPass = new Set([
    'branch-name',
    'gitignore-agentfield',
    'gitignore-package-lock',
    'gitignore-node-modules',
    'gitignore-next',
    'agentfield-untracked',
    'package-lock-ignored-untracked',
    'staged-node-modules',
    'staged-next',
    'backend-router',
    'frontend-route-literals',
    'no-forbidden-commands',
    'no-push',
    'final-git-status',
  ]);

  const requiredSupportedPass = new Set([
    'backend-pytest',
    'frontend-tests',
    'frontend-build',
    'postgres-migration',
    'postgres-schema',
  ]);

  return {
    forbiddenCommandPatterns,
    decideBranchRemediation(currentBranch) {
      if (currentBranch === EXPECTED_BRANCH) {
        return 'proceed';
      }

      return 'stop_for_user';
    },
    classifyBlockerFromCommandFailure(command, stderr, stdout) {
      const text = `${stderr}\n${stdout}`.toLowerCase();
      const joined = command.join(' ').toLowerCase();

      if (
        text.includes('branch mismatch') ||
        text.includes('required .gitignore') ||
        text.includes('ignored artifact') ||
        text.includes('tracked ignored') ||
        text.includes('staged node_modules') ||
        text.includes('staged .next') ||
        text.includes('forbidden command') ||
        text.includes('residual worktree')
      ) {
        return 'hygiene';
      }

      if (
        text.includes('command not found') ||
        text.includes('no module named pytest') ||
        (text.includes('database_url') && (text.includes('missing') || text.includes('empty'))) ||
        text.includes('connection refused') ||
        text.includes('could not connect') ||
        text.includes('could-not-connect') ||
        text.includes('name resolution') ||
        text.includes('name-resolution') ||
        text.includes('temporary failure in name resolution') ||
        ((text.includes('cannot find module') || text.includes('module not found')) && /(tsx|next|npm|frontend)/i.test(joined)) ||
        text.includes('frontend/node_modules absent') ||
        text.includes('node_modules absent')
      ) {
        return 'environment';
      }

      return 'defect';
    },
    decideFileDisposition(file) {
      if (file.path === '.agentfield_output.json' || file.path === 'frontend/package-lock.json') {
        return file.ignoreTrackingState === 'ignored_untracked' || file.ignoreTrackingState === 'absent'
          ? 'keep_ignored'
          : 'remove_from_tracking';
      }

      if (file.path === 'frontend/next-env.d.ts') {
        if (!file.existsOnDisk) {
          return 'discard_noise';
        }

        return file.detail.split(/\r?\n/, 1)[0] === '/// <reference types="next" />' ? 'commit' : 'discard_noise';
      }

      if (file.path === 'backend/tests/integration/test_bootstrap_editable_install_contracts.py') {
        return 'discard_noise';
      }

      if (!file.existsOnDisk) {
        return 'discard_noise';
      }

      return 'commit';
    },
    explainFileDisposition(file) {
      const disposition = this.decideFileDisposition(file);
      if (file.path === '.agentfield_output.json') {
        return disposition === 'keep_ignored'
          ? 'Agent output is a local artifact and should remain ignored and untracked.'
          : 'Agent output must not remain tracked because repository policy ignores it.';
      }
      if (file.path === 'frontend/package-lock.json') {
        return disposition === 'keep_ignored'
          ? 'Frontend lockfile is intentionally ignored and should stay untracked.'
          : 'Frontend lockfile must be removed from tracking because repository policy ignores it.';
      }
      if (file.path === 'frontend/next-env.d.ts') {
        return disposition === 'commit'
          ? 'Standard Next.js type reference file belongs in source control for this frontend.'
          : 'Nonstandard or missing next-env support file should not be preserved as a consolidation artifact.';
      }
      if (file.path === 'backend/tests/integration/test_bootstrap_editable_install_contracts.py') {
        return 'This candidate test duplicates tracked bootstrap smoke coverage and should be discarded.';
      }
      return disposition === 'commit' ? 'Present source artifact should be preserved.' : 'Absent or unsupported artifact should be discarded.';
    },
    isPushObserved(statusBranchOutput) {
      return /git push|gh pr create|pushed to/i.test(statusBranchOutput);
    },
    isCommandForbidden(command) {
      const joined = command.join(' ');
      return forbiddenCommandPatterns.some((pattern) => pattern.test(joined));
    },
    mergeReady(validations) {
      const byName = new Map(validations.map((validation) => [validation.name, validation]));

      for (const name of requiredAlwaysPass) {
        const validation = byName.get(name);
        if (!validation || validation.outcome !== 'passed') {
          return false;
        }
      }

      for (const name of requiredSupportedPass) {
        const validation = byName.get(name);
        if (!validation) {
          return false;
        }

        if (validation.support === 'supported') {
          if (validation.outcome !== 'passed') {
            return false;
          }
          continue;
        }

        if (validation.support !== 'unsupported_environment' || validation.outcome !== 'blocked' || validation.blocker !== 'environment') {
          return false;
        }
      }

      return true;
    },
  };
}

function loadDefaultPolicy() {
  try {
    const loaded = require('./consolidation_policy.ts');
    return loaded.default ?? loaded.consolidationPolicy ?? createFallbackPolicy();
  } catch {
    return createFallbackPolicy();
  }
}

function createInitialBranchStatus() {
  return {
    current: '',
    expected: EXPECTED_BRANCH,
    matches: false,
    remediation: 'stop_for_user',
    detail: 'Branch status has not been read yet.',
  };
}

/** @param {string} path */
async function pathExists(path) {
  try {
    await access(path, fsConstants.F_OK);
    return true;
  } catch {
    return false;
  }
}

/** @param {string} text */
function trimOutput(text) {
  return typeof text === 'string' ? text.trim() : '';
}

/** @param {readonly string[]} argv */
function joinedCommand(argv) {
  return argv.join(' ');
}

/** @param {readonly string[]} argv */
function inferFrontendPurpose(argv) {
  if (argv.includes('build')) {
    return 'frontend_build';
  }

  if (argv.some((part) => part.includes('--test-name-pattern='))) {
    return 'frontend_probe';
  }

  if (argv.includes('test')) {
    return 'frontend_test';
  }

  return 'frontend_probe';
}

/** @param {readonly string[]} argv @param {CommandSpec['purpose']} purpose */
function defaultWorkingDirectory(argv, purpose) {
  if (purpose === 'backend_router_check' || purpose === 'backend_pytest' || purpose === 'postgres_probe' || purpose === 'postgres_migration' || purpose === 'postgres_schema_check') {
    return join(CANONICAL_REPO_ROOT, 'backend');
  }

  if (purpose === 'frontend_probe' || purpose === 'frontend_test' || purpose === 'frontend_build') {
    return join(CANONICAL_REPO_ROOT, 'frontend');
  }

  if (argv[0] === 'npm') {
    const prefixIndex = argv.indexOf('--prefix');
    if (prefixIndex >= 0 && typeof argv[prefixIndex + 1] === 'string') {
      return argv[prefixIndex + 1];
    }
  }

  return CANONICAL_REPO_ROOT;
}

/** @param {readonly string[]} lines */
function summarizeResidualLines(lines) {
  return lines.length === 0
    ? 'Final git status is clean.'
    : `Final git status reported ${lines.length} residual line(s), each with explicit report justification.`;
}

/** @param {readonly string[]} lines @param {readonly ResidualStatusJustification[]} residualStatus */
function finalStatusValidation(lines, residualStatus) {
  const justificationLines = new Set(residualStatus.map((entry) => entry.gitStatusLine));
  const missingJustifications = lines.filter((line) => !justificationLines.has(line));

  if (missingJustifications.length > 0) {
    return {
      name: 'final-git-status',
      outcome: 'failed',
      blocker: 'hygiene',
      support: 'supported',
      commandIds: ['final-git-status-capture'],
      summary: 'Final git status contains residual lines without explicit report justification.',
      detail: `Missing residual justifications for: ${missingJustifications.join(' | ')}`,
    };
  }

  return {
    name: 'final-git-status',
    outcome: 'passed',
    blocker: null,
    support: 'supported',
    commandIds: ['final-git-status-capture'],
    summary: summarizeResidualLines(lines),
    detail: lines.length === 0
      ? 'git status --short --untracked-files=all produced no residual lines.'
      : `Residual lines were recorded and justified: ${lines.join(' | ')}`,
  };
}

/**
 * @param {{ write(report: ConsolidationReportData): Promise<void> }} writer
 * @param {ConsolidationReportData} report
 */
async function persistReportAndVerifyResidualCoverage(writer, report) {
  await writer.write(report);

  const markdown = await readFile(CANONICAL_REPORT_PATH, 'utf8');
  const containsResidualStatusEntries = typeof reportWriterModule.reportContainsResidualStatusEntries === 'function'
    ? reportWriterModule.reportContainsResidualStatusEntries(markdown, report.residualStatus)
    : report.residualStatus.every((entry) => markdown.includes(`- ${entry.gitStatusLine}\n  - justification: ${entry.justification}`));

  if (!containsResidualStatusEntries) {
    throw new Error('Persisted consolidation report is missing one or more verbatim residual status entries or justifications.');
  }
}

/** @param {IgnoreRuleCheck} rule */
function validationFromIgnoreRule(rule) {
  const names = {
    '.agentfield_output.json': 'gitignore-agentfield',
    'frontend/package-lock.json': 'gitignore-package-lock',
    'node_modules/': 'gitignore-node-modules',
    '.next/': 'gitignore-next',
  };

  return {
    name: names[rule.pattern],
    outcome: rule.present ? 'passed' : 'failed',
    blocker: rule.present ? null : 'hygiene',
    support: 'supported',
    commandIds: [`gitignore-${rule.pattern}`],
    summary: rule.present
      ? `Required .gitignore rule ${rule.pattern} is present.`
      : `Required .gitignore rule ${rule.pattern} is missing.`,
    detail: rule.present
      ? (rule.grepOutput || `${rule.pattern} was found in .gitignore.`)
      : `${rule.pattern} was not found in .gitignore.`,
  };
}

/** @param {FileStateEvidence} fileState */
function validationFromFileState(fileState) {
  if (fileState.path === '.agentfield_output.json') {
    const passed = fileState.ignoreTrackingState === 'ignored_untracked' || fileState.ignoreTrackingState === 'absent';
    return {
      name: 'agentfield-untracked',
      outcome: passed ? 'passed' : 'failed',
      blocker: passed ? null : 'hygiene',
      support: 'supported',
      commandIds: ['tracking-.agentfield_output.json'],
      summary: passed
        ? '.agentfield_output.json is not tracked by git.'
        : '.agentfield_output.json is still tracked or otherwise violates ignore policy.',
      detail: fileState.detail,
    };
  }

  const passed = fileState.ignoreTrackingState === 'ignored_untracked' || fileState.ignoreTrackingState === 'absent';
  return {
    name: 'package-lock-ignored-untracked',
    outcome: passed ? 'passed' : 'failed',
    blocker: passed ? null : 'hygiene',
    support: 'supported',
    commandIds: ['tracking-frontend-package-lock.json'],
    summary: passed
      ? 'frontend/package-lock.json remains ignored and untracked.'
      : 'frontend/package-lock.json is tracked or otherwise violates ignore policy.',
    detail: fileState.detail,
  };
}

/** @param {ValidationRecord[]} validations @param {ValidationRecord} validation */
function pushValidation(validations, validation) {
  validations.push(validation);
  return validation;
}

/** @param {ConsolidationPolicy} policy @param {string} repoRoot @param {string} relativePath @param {string} detail */
async function readCandidateFileEvidence(policy, repoRoot, relativePath, detail) {
  const absolutePath = join(repoRoot, relativePath);
  const existsOnDisk = await pathExists(absolutePath);
  let fileDetail = detail;

  if (existsOnDisk && relativePath === 'frontend/next-env.d.ts') {
    fileDetail = await readFile(absolutePath, 'utf8');
  }

  /** @type {FileStateEvidence} */
  const evidence = {
    path: relativePath,
    existsOnDisk,
    ignoreTrackingState: existsOnDisk ? 'present_unignored_untracked' : 'absent',
    gitCheckIgnoreExitCode: null,
    gitLsFilesExitCode: null,
    detail: fileDetail,
  };

  return {
    path: relativePath,
    disposition: policy.decideFileDisposition(evidence),
    rationale: policy.explainFileDisposition(evidence),
    requiredEvidence: [detail],
  };
}

class ForbiddenCommandError extends Error {
  /** @param {CommandSpec} command */
  constructor(command) {
    super(`Forbidden command blocked by consolidation policy: ${joinedCommand(command.argv)}`);
    this.name = 'ForbiddenCommandError';
    this.command = command;
  }
}

class DefaultConsolidationOrchestrator {
  /** @param {object=} options */
  constructor(options = {}) {
    this.repoRoot = options.repoRoot ?? CANONICAL_REPO_ROOT;
    this.policy = options.policy ?? loadDefaultPolicy();
    this.ledger = options.ledger ?? ledgerModule.createCommandLedger({ path: CANONICAL_LEDGER_PATH, policy: this.policy });
    this.reportWriter = options.reportWriter ?? (reportWriterModule.default ?? reportWriterModule.reportWriter);
    this.execFile = options.execFile ?? execFile;
    this.commandSequence = 0;

    this.repositoryAuditor = options.repositoryAuditor ?? this.createDefaultRepositoryAuditor();
    this.backendValidator = options.backendValidator ?? this.createDefaultBackendValidator();
    this.frontendValidator = options.frontendValidator ?? this.createDefaultFrontendValidator();
    this.postgresValidator = options.postgresValidator ?? this.createDefaultPostgresValidator();
  }

  nextCommandId(purpose) {
    this.commandSequence += 1;
    return `${purpose}-${this.commandSequence}`;
  }

  /** @param {CommandSpec} spec */
  async executeSpec(spec) {
    await this.ledger.plan(spec);

    if (spec.forbiddenByPolicy || this.policy.isCommandForbidden(spec.argv)) {
      throw new ForbiddenCommandError({ ...spec, forbiddenByPolicy: true });
    }

    const startedAtIso = new Date().toISOString();

    try {
      const { stdout, stderr } = await this.execFile(spec.argv[0], [...spec.argv.slice(1)], {
        cwd: spec.workingDirectory,
        encoding: 'utf8',
        maxBuffer: 10 * 1024 * 1024,
      });

      await this.ledger.finalize({
        id: spec.id,
        argv: [...spec.argv],
        workingDirectory: spec.workingDirectory,
        purpose: spec.purpose,
        startedAtIso,
        finishedAtIso: new Date().toISOString(),
        exitCode: 0,
        stdout,
        stderr,
        forbiddenByPolicy: false,
      });

      return { command: spec, exitCode: 0, stdout, stderr, spawnError: null };
    } catch (error) {
      const exitCode = typeof error?.code === 'number' ? error.code : null;
      const stdout = typeof error?.stdout === 'string' ? error.stdout : '';
      const stderr = typeof error?.stderr === 'string'
        ? error.stderr
        : (error instanceof Error ? error.message : String(error));

      await this.ledger.finalize({
        id: spec.id,
        argv: [...spec.argv],
        workingDirectory: spec.workingDirectory,
        purpose: spec.purpose,
        startedAtIso,
        finishedAtIso: new Date().toISOString(),
        exitCode,
        stdout,
        stderr,
        forbiddenByPolicy: false,
      });

      return {
        command: spec,
        exitCode,
        stdout,
        stderr,
        spawnError: error instanceof Error ? error : null,
      };
    }
  }

  createDefaultRepositoryAuditor() {
    const { DefaultRepositoryAuditor } = repositoryAuditorModule;
    return new DefaultRepositoryAuditor({
      repoRoot: this.repoRoot,
      gitRoot: this.repoRoot,
      commandLedgerPath: CANONICAL_LEDGER_PATH,
      runCommand: async (argv, purpose = 'status_capture') => {
        const spec = {
          id: this.nextCommandId(purpose),
          argv: [...argv],
          workingDirectory: defaultWorkingDirectory(argv, purpose),
          forbiddenByPolicy: this.policy.isCommandForbidden(argv),
          purpose,
        };
        const result = await this.executeSpec(spec);
        return { argv: result.command.argv, exitCode: result.exitCode, stdout: result.stdout, stderr: result.stderr };
      },
    });
  }

  createDefaultBackendValidator() {
    const { createBackendValidator } = backendValidatorModule;
    return createBackendValidator({
      policy: this.policy,
      executor: async (spec) => this.executeSpec({
        ...spec,
        argv: [...spec.argv],
        forbiddenByPolicy: this.policy.isCommandForbidden(spec.argv),
      }),
    });
  }

  createDefaultFrontendValidator() {
    const { createFrontendValidator } = frontendValidatorModule;
    return createFrontendValidator({
      runCommand: async (argv) => {
        const purpose = inferFrontendPurpose(argv);
        const spec = {
          id: this.nextCommandId(purpose),
          argv: [...argv],
          workingDirectory: defaultWorkingDirectory(argv, purpose),
          forbiddenByPolicy: this.policy.isCommandForbidden(argv),
          purpose,
        };
        const result = await this.executeSpec(spec);
        return { argv: result.command.argv, exitCode: result.exitCode, stdout: result.stdout, stderr: result.stderr };
      },
    });
  }

  createDefaultPostgresValidator() {
    const { createPostgresValidator } = postgresValidatorModule;
    return createPostgresValidator({
      policy: this.policy,
      ledger: this.ledger,
      backendDirectory: join(this.repoRoot, 'backend'),
      executeCommand: async (spec) => {
        const result = await this.execFile(spec.argv[0], [...spec.argv.slice(1)], {
          cwd: spec.workingDirectory,
          env: process.env,
          encoding: 'utf8',
          maxBuffer: 10 * 1024 * 1024,
        }).then(
          ({ stdout, stderr }) => ({ exitCode: 0, stdout, stderr }),
          (error) => ({
            exitCode: typeof error?.code === 'number' ? error.code : null,
            stdout: typeof error?.stdout === 'string' ? error.stdout : '',
            stderr: typeof error?.stderr === 'string'
              ? error.stderr
              : (error instanceof Error ? error.message : String(error)),
          }),
        );

        return result;
      },
    });
  }

  /** @param {ConsolidationReportData} report */
  async writeReport(report) {
    await persistReportAndVerifyResidualCoverage(this.reportWriter, report);
  }

  async initializeArtifacts() {
    await mkdir(dirname(CANONICAL_LEDGER_PATH), { recursive: true });
    await writeFile(CANONICAL_LEDGER_PATH, '[]\n', 'utf8');

    /** @type {ConsolidationReportData} */
    const emptyReport = {
      branch: createInitialBranchStatus(),
      fileDecisions: [],
      validations: [],
      residualStatus: [],
      noForbiddenCommandsObserved: true,
      noPushObserved: true,
      mergeReady: false,
    };

    await this.writeReport(emptyReport);
    return emptyReport;
  }

  async createFileDispositions(agentfieldState, packageLockState) {
    const decisions = [];

    decisions.push({
      path: agentfieldState.path,
      disposition: this.policy.decideFileDisposition(agentfieldState),
      rationale: this.policy.explainFileDisposition(agentfieldState),
      requiredEvidence: [agentfieldState.detail],
    });

    decisions.push({
      path: packageLockState.path,
      disposition: this.policy.decideFileDisposition(packageLockState),
      rationale: this.policy.explainFileDisposition(packageLockState),
      requiredEvidence: [packageLockState.detail],
    });

    decisions.push(await readCandidateFileEvidence(
      this.policy,
      this.repoRoot,
      'frontend/next-env.d.ts',
      'Standard Next.js header is required for commit disposition.',
    ));
    decisions.push(await readCandidateFileEvidence(
      this.policy,
      this.repoRoot,
      'backend/tests/integration/test_app_router_route_contracts.py',
      'backend pytest passed expectation preserves distinct router contract coverage.',
    ));
    decisions.push(await readCandidateFileEvidence(
      this.policy,
      this.repoRoot,
      'backend/tests/integration/test_bootstrap_editable_install_contracts.py',
      'bootstrap editable install coverage duplicates tracked smoke coverage.',
    ));
    decisions.push(await readCandidateFileEvidence(
      this.policy,
      this.repoRoot,
      'backend/tests/integration/test_main_health_app_assembly.py',
      'backend pytest passed expectation preserves distinct main-app health coverage.',
    ));
    decisions.push(await readCandidateFileEvidence(
      this.policy,
      this.repoRoot,
      'frontend/tests/api_git_route_contract.test.ts',
      'frontend tests passed expectation preserves distinct route contract coverage.',
    ));

    return decisions;
  }

  async buildNoForbiddenValidation() {
    const records = await this.ledger.readAll();
    const forbidden = records.filter((record) => record.forbiddenByPolicy);

    if (forbidden.length > 0) {
      return {
        validation: {
          name: 'no-forbidden-commands',
          outcome: 'failed',
          blocker: 'hygiene',
          support: 'supported',
          commandIds: forbidden.map((record) => record.id),
          summary: 'Forbidden command activity was observed in the command ledger.',
          detail: forbidden.map((record) => `${record.id}: ${joinedCommand(record.argv)}`).join(' | '),
        },
        compliant: false,
      };
    }

    return {
      validation: {
        name: 'no-forbidden-commands',
        outcome: 'passed',
        blocker: null,
        support: 'supported',
        commandIds: [],
        summary: 'No forbidden install or dependency-management command was observed.',
        detail: 'The command ledger contains no records flagged as forbidden by consolidation policy.',
      },
      compliant: true,
    };
  }

  /** @returns {Promise<void>} */
  async run() {
    /** @type {ValidationRecord[]} */
    const validations = [];
    /** @type {FileDispositionDecision[]} */
    let fileDecisions = [];
    /** @type {ResidualStatusJustification[]} */
    let residualStatus = [];
    /** @type {BranchStatus} */
    let branch = createInitialBranchStatus();
    let noForbiddenCommandsObserved = true;
    let noPushObserved = true;

    await this.initializeArtifacts();

    try {
      try {
        branch = await this.repositoryAuditor.readBranchStatus();
      } catch (error) {
        branch = {
          current: '',
          expected: EXPECTED_BRANCH,
          matches: false,
          remediation: 'stop_for_user',
          detail: error instanceof Error ? error.message : String(error),
        };
      }

      if (branch.matches) {
        pushValidation(validations, {
          name: 'branch-name',
          outcome: 'passed',
          blocker: null,
          support: 'supported',
          commandIds: ['branch-name-check'],
          summary: 'Branch name satisfies the consolidation target.',
          detail: branch.detail,
        });
      } else if (branch.remediation === 'checkout_expected_branch') {
        const checkoutSpec = {
          id: this.nextCommandId('branch_check'),
          argv: ['git', 'checkout', EXPECTED_BRANCH],
          workingDirectory: this.repoRoot,
          forbiddenByPolicy: this.policy.isCommandForbidden(['git', 'checkout', EXPECTED_BRANCH]),
          purpose: 'branch_check',
        };
        const checkoutResult = await this.executeSpec(checkoutSpec);
        const passed = checkoutResult.exitCode === 0;
        pushValidation(validations, {
          name: 'branch-name',
          outcome: passed ? 'passed' : 'failed',
          blocker: passed ? null : 'hygiene',
          support: 'supported',
          commandIds: [checkoutSpec.id],
          summary: passed
            ? 'Branch mismatch was remediated by checking out the expected branch.'
            : 'Branch mismatch could not be remediated by checking out the expected branch.',
          detail: passed
            ? `Checked out ${EXPECTED_BRANCH} after confirming branch HEAD equivalence.`
            : trimOutput(`${checkoutResult.stderr}\n${checkoutResult.stdout}`) || branch.detail,
        });
        branch = { ...branch, current: EXPECTED_BRANCH, matches: passed, remediation: passed ? 'proceed' : branch.remediation };
      } else {
        pushValidation(validations, {
          name: 'branch-name',
          outcome: 'failed',
          blocker: 'hygiene',
          support: 'supported',
          commandIds: ['branch-name-check'],
          summary: 'Branch name does not satisfy consolidation target.',
          detail: branch.detail,
        });

        const stopReport = {
          branch,
          fileDecisions,
          validations,
          residualStatus,
          noForbiddenCommandsObserved,
          noPushObserved,
          mergeReady: this.policy.mergeReady(validations),
        };
        await this.writeReport(stopReport);
        return;
      }

      const ignoreChecks = await Promise.all([
        this.repositoryAuditor.readIgnoreRule('.agentfield_output.json'),
        this.repositoryAuditor.readIgnoreRule('frontend/package-lock.json'),
        this.repositoryAuditor.readIgnoreRule('node_modules/'),
        this.repositoryAuditor.readIgnoreRule('.next/'),
      ]);
      for (const check of ignoreChecks) {
        pushValidation(validations, validationFromIgnoreRule(check));
      }

      const [agentfieldState, packageLockState] = await Promise.all([
        this.repositoryAuditor.readFileState('.agentfield_output.json'),
        this.repositoryAuditor.readFileState('frontend/package-lock.json'),
      ]);
      pushValidation(validations, validationFromFileState(agentfieldState));
      pushValidation(validations, validationFromFileState(packageLockState));

      const stagedArtifactValidations = await this.repositoryAuditor.readStagedArtifactValidation();
      validations.push(...stagedArtifactValidations);

      fileDecisions = await this.createFileDispositions(agentfieldState, packageLockState);
      await this.writeReport({
        branch,
        fileDecisions,
        validations,
        residualStatus,
        noForbiddenCommandsObserved,
        noPushObserved,
        mergeReady: false,
      });

      validations.push(await this.backendValidator.validateRouterExposure());
      validations.push(await this.backendValidator.runPytestIfSupported());
      await this.writeReport({
        branch,
        fileDecisions,
        validations,
        residualStatus,
        noForbiddenCommandsObserved,
        noPushObserved,
        mergeReady: false,
      });

      validations.push(await this.frontendValidator.validateRouteLiterals());
      if (typeof this.frontendValidator.probeEnvironment === 'function') {
        await this.frontendValidator.probeEnvironment();
      }
      validations.push(await this.frontendValidator.runTestsIfSupported());
      validations.push(await this.frontendValidator.runBuildIfSupported());
      await this.writeReport({
        branch,
        fileDecisions,
        validations,
        residualStatus,
        noForbiddenCommandsObserved,
        noPushObserved,
        mergeReady: false,
      });

      validations.push(await this.postgresValidator.probeConfiguration());
      validations.push(await this.postgresValidator.runMigrationIfSupported());
      validations.push(await this.postgresValidator.validateSchemaIfSupported());

      const forbiddenSummary = await this.buildNoForbiddenValidation();
      noForbiddenCommandsObserved = forbiddenSummary.compliant;
      validations.push(forbiddenSummary.validation);

      const noPushValidation = await this.repositoryAuditor.readNoPushValidation();
      noPushObserved = noPushValidation.outcome === 'passed';
      validations.push(noPushValidation);

      const finalStatusLines = await this.repositoryAuditor.readFinalGitStatus();
      residualStatus = this.repositoryAuditor.justifyResidualStatus(finalStatusLines);
      validations.push(finalStatusValidation(finalStatusLines, residualStatus));

      const mergeReady = this.policy.mergeReady(validations);

      await this.writeReport({
        branch,
        fileDecisions,
        validations,
        residualStatus,
        noForbiddenCommandsObserved,
        noPushObserved,
        mergeReady,
      });
    } catch (error) {
      if (!(error instanceof ForbiddenCommandError)) {
        throw error;
      }

      noForbiddenCommandsObserved = false;
      validations.push({
        name: 'no-forbidden-commands',
        outcome: 'failed',
        blocker: 'hygiene',
        support: 'supported',
        commandIds: [error.command.id],
        summary: 'Attempted forbidden command execution was blocked immediately.',
        detail: `Blocked command: ${joinedCommand(error.command.argv)}`,
      });

      await this.writeReport({
        branch,
        fileDecisions,
        validations,
        residualStatus,
        noForbiddenCommandsObserved,
        noPushObserved,
        mergeReady: false,
      });
    }
  }
}

/** @param {object=} options */
function createConsolidationOrchestrator(options = {}) {
  return new DefaultConsolidationOrchestrator(options);
}

const consolidationOrchestrator = createConsolidationOrchestrator();

module.exports = {
  CANONICAL_LEDGER_PATH,
  CANONICAL_REPORT_PATH,
  SAFE_CANDIDATE_PATHS,
  DefaultConsolidationOrchestrator,
  ForbiddenCommandError,
  createConsolidationOrchestrator,
  consolidationOrchestrator,
  default: consolidationOrchestrator,
};
