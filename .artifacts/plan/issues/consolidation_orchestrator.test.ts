const assert = require('node:assert/strict');
const { mkdir, readFile, rm, writeFile } = require('node:fs/promises');
const testModule = require('node:test');

const test = testModule.default ?? testModule.test;

const {
  CANONICAL_LEDGER_PATH,
  CANONICAL_REPORT_PATH,
  createConsolidationOrchestrator,
} = require('./consolidation_orchestrator');
const { createCommandLedger } = require('./command_ledger');
const { buildReportMarkdown } = require('./report_writer');

function createTestPolicy() {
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
      if (currentBranch === 'feature/4c8133af-continue-forgedesk') {
        return 'proceed';
      }
      return 'stop_for_user';
    },
    classifyBlockerFromCommandFailure(command, stderr, stdout) {
      const text = `${stderr}\n${stdout}`.toLowerCase();
      const joined = command.join(' ').toLowerCase();
      if (
        text.includes('command not found') ||
        text.includes('no module named pytest') ||
        (text.includes('database_url') && (text.includes('missing') || text.includes('empty'))) ||
        ((text.includes('cannot find module') || text.includes('module not found')) && /(tsx|next|npm|frontend)/i.test(joined)) ||
        text.includes('frontend/node_modules absent') ||
        text.includes('node_modules absent')
      ) {
        return 'environment';
      }
      if (text.includes('branch mismatch') || text.includes('forbidden command') || text.includes('residual worktree')) {
        return 'hygiene';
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
        return file.existsOnDisk && file.detail.startsWith('/// <reference types="next" />') ? 'commit' : 'discard_noise';
      }
      if (file.path === 'backend/tests/integration/test_bootstrap_editable_install_contracts.py') {
        return 'discard_noise';
      }
      return file.existsOnDisk ? 'commit' : 'discard_noise';
    },
    explainFileDisposition(file) {
      return `${file.path} -> ${this.decideFileDisposition(file)}`;
    },
    isPushObserved(statusBranchOutput) {
      return /git push|gh pr create|pushed to/i.test(statusBranchOutput);
    },
    isCommandForbidden(command) {
      return forbiddenCommandPatterns.some((pattern) => pattern.test(command.join(' ')));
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

const policy = createTestPolicy();

function makeBranchStatus(overrides = {}) {
  return {
    current: 'feature/4c8133af-continue-forgedesk',
    expected: 'feature/4c8133af-continue-forgedesk',
    matches: true,
    remediation: 'proceed',
    detail: 'Current branch already matches the expected consolidation branch.',
    ...overrides,
  };
}

function makeValidation(name, overrides = {}) {
  return {
    name,
    outcome: 'passed',
    blocker: null,
    support: 'supported',
    commandIds: [`${name}-cmd`],
    summary: `${name} passed`,
    detail: `${name} detail`,
    ...overrides,
  };
}

function createHarness(overrides = {}) {
  const calls = [];
  const reportSnapshots = [];
  const reportWriter = {
    async write(report) {
      reportSnapshots.push(JSON.parse(JSON.stringify(report)));
      await mkdir('/host-projects/ForgeDesk/.artifacts/plan', { recursive: true });
      await writeFile(CANONICAL_REPORT_PATH, buildReportMarkdown(report), 'utf8');
    },
  };

  const repositoryAuditor = {
    async readBranchStatus() {
      calls.push('readBranchStatus');
      return overrides.branchStatus ?? makeBranchStatus();
    },
    async readIgnoreRule(pattern) {
      calls.push(`readIgnoreRule:${pattern}`);
      return { pattern, present: true, grepOutput: pattern };
    },
    async readFileState(path) {
      calls.push(`readFileState:${path}`);
      return {
        path,
        existsOnDisk: path !== '.agentfield_output.json',
        ignoreTrackingState: path === '.agentfield_output.json' ? 'absent' : 'ignored_untracked',
        gitCheckIgnoreExitCode: 0,
        gitLsFilesExitCode: 1,
        detail: `${path} detail`,
      };
    },
    async readStagedArtifactValidation() {
      calls.push('readStagedArtifactValidation');
      return [makeValidation('staged-node-modules'), makeValidation('staged-next')];
    },
    async readNoPushValidation() {
      calls.push('readNoPushValidation');
      return overrides.noPushValidation ?? makeValidation('no-push');
    },
    async readFinalGitStatus() {
      calls.push('readFinalGitStatus');
      return overrides.finalStatusLines ?? [];
    },
    justifyResidualStatus(lines) {
      calls.push('justifyResidualStatus');
      return lines.map((line) => ({ gitStatusLine: line, justification: `because ${line}` }));
    },
  };

  const backendValidator = {
    async validateRouterExposure() {
      calls.push('validateRouterExposure');
      return overrides.backendRouterValidation ?? makeValidation('backend-router');
    },
    async runPytestIfSupported() {
      calls.push('runPytestIfSupported');
      return overrides.backendPytestValidation ?? makeValidation('backend-pytest');
    },
  };

  const frontendValidator = {
    async probeEnvironment() {
      calls.push('probeEnvironment');
      return overrides.frontendProbe ?? {
        nodeModulesPresent: true,
        packageResolutionAvailable: true,
        detail: 'frontend ready',
      };
    },
    async validateRouteLiterals() {
      calls.push('validateRouteLiterals');
      return overrides.frontendRouteValidation ?? makeValidation('frontend-route-literals');
    },
    async runTestsIfSupported() {
      calls.push('runFrontendTests');
      return overrides.frontendTestsValidation ?? makeValidation('frontend-tests');
    },
    async runBuildIfSupported() {
      calls.push('runFrontendBuild');
      return overrides.frontendBuildValidation ?? makeValidation('frontend-build');
    },
  };

  const postgresValidator = {
    async probeConfiguration() {
      calls.push('probePostgresConfiguration');
      return overrides.postgresConfigValidation ?? makeValidation('postgres-config');
    },
    async runMigrationIfSupported() {
      calls.push('runPostgresMigration');
      return overrides.postgresMigrationValidation ?? makeValidation('postgres-migration');
    },
    async validateSchemaIfSupported() {
      calls.push('validatePostgresSchema');
      return overrides.postgresSchemaValidation ?? makeValidation('postgres-schema');
    },
  };

  const ledger = overrides.ledger ?? createCommandLedger({ path: CANONICAL_LEDGER_PATH, policy });
  const orchestrator = createConsolidationOrchestrator({
    policy,
    ledger,
    reportWriter,
    repositoryAuditor,
    backendValidator,
    frontendValidator,
    postgresValidator,
  });

  return { orchestrator, calls, reportSnapshots, ledger };
}

async function resetArtifacts() {
  await rm(CANONICAL_REPORT_PATH, { force: true });
  await rm(CANONICAL_LEDGER_PATH, { force: true });
}

test.beforeEach(async () => {
  await resetArtifacts();
});

test.after(async () => {
  await resetArtifacts();
});

test('branch stop flow writes canonical artifacts and stops before validations', async () => {
  const { orchestrator, calls, reportSnapshots } = createHarness({
    branchStatus: makeBranchStatus({
      current: 'feature/ede6af3b-continue-forgedesk',
      matches: false,
      remediation: 'stop_for_user',
      detail: 'Current branch feature/ede6af3b-continue-forgedesk does not match feature/4c8133af-continue-forgedesk, and the branches do not point to the same HEAD commit.',
    }),
  });

  await orchestrator.run();

  assert.deepEqual(calls, ['readBranchStatus']);
  assert.equal(reportSnapshots.at(-1).validations[0].name, 'branch-name');
  assert.equal(reportSnapshots.at(-1).validations[0].outcome, 'failed');
  assert.equal(reportSnapshots.at(-1).validations[0].blocker, 'hygiene');
  assert.equal(reportSnapshots.at(-1).mergeReady, false);

  const reportFile = await readFile(CANONICAL_REPORT_PATH, 'utf8');
  assert.match(reportFile, /remediation: stop_for_user/);
  assert.match(reportFile, /branch-name: Branch name does not satisfy consolidation target\./);

  const ledgerFile = JSON.parse(await readFile(CANONICAL_LEDGER_PATH, 'utf8'));
  assert.deepEqual(ledgerFile, []);
});

test('same-HEAD checkout remediation is driven by repository auditor evidence rather than branch name alone', async () => {
  const { orchestrator, calls, reportSnapshots } = createHarness({
    branchStatus: makeBranchStatus({
      current: 'feature/ede6af3b-continue-forgedesk',
      matches: false,
      remediation: 'checkout_expected_branch',
      detail: 'Current branch feature/ede6af3b-continue-forgedesk can safely check out feature/4c8133af-continue-forgedesk because both branches point at abc123.',
    }),
  });

  orchestrator.execFile = async (file, args) => {
    assert.equal(file, 'git');
    assert.deepEqual(args, ['checkout', 'feature/4c8133af-continue-forgedesk']);
    return { stdout: 'Switched to branch feature/4c8133af-continue-forgedesk\n', stderr: '' };
  };

  await orchestrator.run();

  assert.equal(calls[0], 'readBranchStatus');
  const finalReport = reportSnapshots.at(-1);
  assert.equal(finalReport.branch.current, 'feature/4c8133af-continue-forgedesk');
  assert.equal(finalReport.branch.matches, true);
  assert.equal(finalReport.validations[0].name, 'branch-name');
  assert.equal(finalReport.validations[0].outcome, 'passed');
  assert.match(finalReport.validations[0].detail, /HEAD equivalence/i);
});

test('proceed flow executes collaborators in required order and writes both evidence artifacts', async () => {
  await mkdir('/host-projects/ForgeDesk/frontend/tests', { recursive: true });
  await mkdir('/host-projects/ForgeDesk/backend/tests/integration', { recursive: true });
  await writeFile('/host-projects/ForgeDesk/frontend/next-env.d.ts', '/// <reference types="next" />\n/// <reference types="next/image-types/global" />\n', 'utf8');
  await writeFile('/host-projects/ForgeDesk/frontend/tests/api_git_route_contract.test.ts', 'test file\n', 'utf8');
  await writeFile('/host-projects/ForgeDesk/backend/tests/integration/test_app_router_route_contracts.py', 'pass\n', 'utf8');
  await writeFile('/host-projects/ForgeDesk/backend/tests/integration/test_main_health_app_assembly.py', 'pass\n', 'utf8');

  const { orchestrator, calls, reportSnapshots } = createHarness({
    backendPytestValidation: makeValidation('backend-pytest', {
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
      summary: 'backend blocked',
    }),
    frontendTestsValidation: makeValidation('frontend-tests', {
      outcome: 'failed',
      blocker: 'defect',
      summary: 'frontend defect',
    }),
    frontendBuildValidation: makeValidation('frontend-build', {
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
      summary: 'frontend build blocked',
    }),
    postgresMigrationValidation: makeValidation('postgres-migration', {
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
      summary: 'postgres migration blocked',
    }),
    postgresSchemaValidation: makeValidation('postgres-schema', {
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
      summary: 'postgres schema blocked',
    }),
    finalStatusLines: ['?? frontend/tests/api_git_route_contract.test.ts'],
  });

  await orchestrator.run();

  assert.deepEqual(calls, [
    'readBranchStatus',
    'readIgnoreRule:.agentfield_output.json',
    'readIgnoreRule:frontend/package-lock.json',
    'readIgnoreRule:node_modules/',
    'readIgnoreRule:.next/',
    'readFileState:.agentfield_output.json',
    'readFileState:frontend/package-lock.json',
    'readStagedArtifactValidation',
    'validateRouterExposure',
    'runPytestIfSupported',
    'validateRouteLiterals',
    'probeEnvironment',
    'runFrontendTests',
    'runFrontendBuild',
    'probePostgresConfiguration',
    'runPostgresMigration',
    'validatePostgresSchema',
    'readNoPushValidation',
    'readFinalGitStatus',
    'justifyResidualStatus',
  ]);

  const finalReport = reportSnapshots.at(-1);
  assert.equal(finalReport.fileDecisions.length, 7);
  assert.equal(finalReport.validations.some((record) => record.name === 'no-forbidden-commands'), true);
  assert.equal(finalReport.validations.some((record) => record.name === 'final-git-status'), true);
  assert.equal(finalReport.noForbiddenCommandsObserved, true);
  assert.equal(finalReport.noPushObserved, true);
  assert.equal(finalReport.mergeReady, false);

  const reportFile = await readFile(CANONICAL_REPORT_PATH, 'utf8');
  assert.match(reportFile, /## Executed Validations/);
  assert.match(reportFile, /- \?\? frontend\/tests\/api_git_route_contract\.test\.ts\n  - justification: because \?\? frontend\/tests\/api_git_route_contract\.test\.ts/);

  const ledgerFile = JSON.parse(await readFile(CANONICAL_LEDGER_PATH, 'utf8'));
  assert.deepEqual(ledgerFile, []);
});

test('final status inspection only completes after canonical persisted report contains verbatim residual entries and justifications', async () => {
  const { orchestrator } = createHarness({
    finalStatusLines: ['?? frontend/next-env.d.ts', ' M .artifacts/plan/consolidation-report.md'],
  });

  await orchestrator.run();

  const reportText = await readFile(CANONICAL_REPORT_PATH, 'utf8');
  assert.match(reportText, /## Residual Worktree Status/);
  assert.match(reportText, /- \?\? frontend\/next-env\.d\.ts\n  - justification: because \?\? frontend\/next-env\.d\.ts/);
  assert.match(reportText, /-  M \.artifacts\/plan\/consolidation-report\.md\n  - justification: because  M \.artifacts\/plan\/consolidation-report\.md/);
});

test('run fails when persisted canonical report omits a final residual status justification line', async () => {
  const { orchestrator } = createHarness({
    finalStatusLines: ['?? frontend/next-env.d.ts'],
  });

  orchestrator.reportWriter = {
    async write(report) {
      await mkdir('/host-projects/ForgeDesk/.artifacts/plan', { recursive: true });
      const corrupted = JSON.stringify({ ...report, residualStatus: [] }, null, 2);
      await writeFile(CANONICAL_REPORT_PATH, corrupted, 'utf8');
    },
  };

  await assert.rejects(
    () => orchestrator.run(),
    /Persisted consolidation report is missing one or more verbatim residual status entries or justifications\./,
  );
});

test('blocked environment validations and supported passes can still compute merge-ready true from structured evidence', async () => {
  const { orchestrator, reportSnapshots } = createHarness({
    backendPytestValidation: makeValidation('backend-pytest', {
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
    }),
    frontendTestsValidation: makeValidation('frontend-tests', {
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
    }),
    frontendBuildValidation: makeValidation('frontend-build', {
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
    }),
    postgresConfigValidation: makeValidation('postgres-config', {
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
    }),
    postgresMigrationValidation: makeValidation('postgres-migration', {
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
    }),
    postgresSchemaValidation: makeValidation('postgres-schema', {
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
    }),
  });

  await orchestrator.run();

  const finalReport = reportSnapshots.at(-1);
  assert.equal(finalReport.mergeReady, true);
  assert.equal(finalReport.validations.find((record) => record.name === 'backend-pytest').outcome, 'blocked');
  assert.equal(finalReport.validations.find((record) => record.name === 'frontend-tests').support, 'unsupported_environment');
  assert.equal(finalReport.validations.find((record) => record.name === 'postgres-schema').blocker, 'environment');
});

test('final merge-ready becomes false when no-push or residual-status validations fail', async () => {
  const { orchestrator, reportSnapshots } = createHarness({
    noPushValidation: makeValidation('no-push', {
      outcome: 'failed',
      blocker: 'hygiene',
      summary: 'push observed',
    }),
    finalStatusLines: [' M unexpected.txt'],
  });

  await orchestrator.run();

  const finalReport = reportSnapshots.at(-1);
  assert.equal(finalReport.mergeReady, false);
  assert.equal(finalReport.validations.find((record) => record.name === 'no-push').outcome, 'failed');
  assert.equal(finalReport.validations.find((record) => record.name === 'final-git-status').outcome, 'passed');
  assert.deepEqual(finalReport.residualStatus, [{ gitStatusLine: ' M unexpected.txt', justification: 'because  M unexpected.txt' }]);
});

test('attempted forbidden command execution stops immediately and records hygiene failure', async () => {
  const forbiddenLedger = createCommandLedger({ path: CANONICAL_LEDGER_PATH, policy });
  const { orchestrator, reportSnapshots } = createHarness({
    branchStatus: makeBranchStatus({
      current: 'feature/ede6af3b-continue-forgedesk',
      matches: false,
      remediation: 'checkout_expected_branch',
      detail: 'Safe checkout is allowed because heads match.',
    }),
    ledger: forbiddenLedger,
  });

  orchestrator.executeSpec = async function executeSpec(spec) {
    await forbiddenLedger.plan({ ...spec, forbiddenByPolicy: true, argv: ['npx', '--no-install', 'tsx'] });
    const { ForbiddenCommandError } = require('./consolidation_orchestrator');
    throw new ForbiddenCommandError({ ...spec, forbiddenByPolicy: true, argv: ['npx', '--no-install', 'tsx'] });
  };

  await orchestrator.run();

  const finalReport = reportSnapshots.at(-1);
  assert.equal(finalReport.noForbiddenCommandsObserved, false);
  assert.equal(finalReport.validations.at(-1).name, 'no-forbidden-commands');
  assert.equal(finalReport.validations.at(-1).outcome, 'failed');
  assert.equal(finalReport.validations.at(-1).blocker, 'hygiene');
});

test('checkout remediation records executed command to canonical ledger before proceeding', async () => {
  const checkoutLedger = createCommandLedger({ path: CANONICAL_LEDGER_PATH, policy });
  let execCalls = 0;
  const { orchestrator, reportSnapshots } = createHarness({
    branchStatus: makeBranchStatus({
      current: 'feature/ede6af3b-continue-forgedesk',
      matches: false,
      remediation: 'checkout_expected_branch',
      detail: 'Safe checkout is allowed because heads match.',
    }),
    ledger: checkoutLedger,
  });

  orchestrator.execFile = async (file, args) => {
    execCalls += 1;
    assert.equal(file, 'git');
    assert.deepEqual(args, ['checkout', 'feature/4c8133af-continue-forgedesk']);
    return { stdout: 'Switched to branch feature/4c8133af-continue-forgedesk\n', stderr: '' };
  };

  await orchestrator.run();

  assert.equal(execCalls, 1);
  const finalReport = reportSnapshots.at(-1);
  assert.equal(finalReport.branch.current, 'feature/4c8133af-continue-forgedesk');
  assert.equal(finalReport.branch.matches, true);
  assert.equal(finalReport.validations[0].name, 'branch-name');
  assert.equal(finalReport.validations[0].outcome, 'passed');

  const ledgerFile = JSON.parse(await readFile(CANONICAL_LEDGER_PATH, 'utf8'));
  assert.equal(ledgerFile.length, 2);
  assert.deepEqual(ledgerFile.map((record) => record.argv), [
    ['git', 'checkout', 'feature/4c8133af-continue-forgedesk'],
    ['git', 'checkout', 'feature/4c8133af-continue-forgedesk'],
  ]);
  assert.deepEqual(ledgerFile.map((record) => record.forbiddenByPolicy), [false, false]);
  assert.equal(ledgerFile[0].exitCode, null);
  assert.equal(ledgerFile[1].exitCode, 0);
});

test('executeSpec logs but never executes forbidden commands', async () => {
  const ledger = createCommandLedger({ path: CANONICAL_LEDGER_PATH, policy });
  let execCalls = 0;
  const { orchestrator } = createHarness({ ledger });

  orchestrator.execFile = async () => {
    execCalls += 1;
    return { stdout: '', stderr: '' };
  };

  await assert.rejects(
    () => orchestrator.executeSpec({
      id: 'frontend-probe-1',
      argv: ['npx', '--no-install', 'tsx', '--test'],
      workingDirectory: '/host-projects/ForgeDesk/frontend',
      forbiddenByPolicy: false,
      purpose: 'frontend_probe',
    }),
    (error) => {
      assert.equal(error.name, 'ForbiddenCommandError');
      assert.match(error.message, /Forbidden command blocked by consolidation policy/);
      return true;
    },
  );

  assert.equal(execCalls, 0);
  const ledgerFile = JSON.parse(await readFile(CANONICAL_LEDGER_PATH, 'utf8'));
  assert.equal(ledgerFile.length, 1);
  assert.deepEqual(ledgerFile[0].argv, ['npx', '--no-install', 'tsx', '--test']);
  assert.equal(ledgerFile[0].forbiddenByPolicy, true);
  assert.equal(ledgerFile[0].exitCode, null);
});

test('supported route-contract failure keeps merge-ready false from structured validations alone', async () => {
  const { orchestrator, reportSnapshots } = createHarness({
    frontendRouteValidation: makeValidation('frontend-route-literals', {
      outcome: 'failed',
      blocker: 'defect',
      summary: 'frontend route literals drifted from backend contract',
    }),
    backendPytestValidation: makeValidation('backend-pytest', {
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
    }),
    frontendTestsValidation: makeValidation('frontend-tests', {
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
    }),
    frontendBuildValidation: makeValidation('frontend-build', {
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
    }),
    postgresConfigValidation: makeValidation('postgres-config', {
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
    }),
    postgresMigrationValidation: makeValidation('postgres-migration', {
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
    }),
    postgresSchemaValidation: makeValidation('postgres-schema', {
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
    }),
  });

  await orchestrator.run();

  const finalReport = reportSnapshots.at(-1);
  assert.equal(finalReport.mergeReady, false);
  assert.equal(finalReport.validations.find((record) => record.name === 'frontend-route-literals').outcome, 'failed');
  assert.equal(finalReport.validations.find((record) => record.name === 'no-forbidden-commands').outcome, 'passed');
});
