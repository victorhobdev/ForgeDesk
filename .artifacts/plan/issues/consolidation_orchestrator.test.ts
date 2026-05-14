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
const policy = require('./consolidation_policy').default;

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
      await writeFile(CANONICAL_REPORT_PATH, JSON.stringify(report, null, 2), 'utf8');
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

  const reportFile = JSON.parse(await readFile(CANONICAL_REPORT_PATH, 'utf8'));
  assert.equal(reportFile.branch.remediation, 'stop_for_user');
  assert.equal(reportFile.validations.length, 1);

  const ledgerFile = JSON.parse(await readFile(CANONICAL_LEDGER_PATH, 'utf8'));
  assert.deepEqual(ledgerFile, []);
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
    'probeEnvironment',
    'validateRouteLiterals',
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

  const reportFile = JSON.parse(await readFile(CANONICAL_REPORT_PATH, 'utf8'));
  assert.equal(Array.isArray(reportFile.validations), true);
  assert.equal(reportFile.residualStatus.length, 1);

  const ledgerFile = JSON.parse(await readFile(CANONICAL_LEDGER_PATH, 'utf8'));
  assert.deepEqual(ledgerFile, []);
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
