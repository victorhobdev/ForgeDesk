const assert = require('node:assert/strict');
const { mkdtemp, mkdir, readFile, rm, writeFile } = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const testModule = require('node:test');

const test = testModule.default ?? testModule.test;
const commandLedgerModule = require('./command_ledger');
const repositoryAuditorModule = require('./repository_auditor');
const backendValidatorModule = require('./backend_validator');
const frontendValidatorModule = require('./frontend_validator');
const postgresValidatorModule = require('./postgres_validator');
const reportWriterModule = require('./report_writer');

const sharedTypesSourcePath = require.resolve('./shared_types.ts');
const consolidationPolicySourcePath = require.resolve('./consolidation_policy.ts');

const EXPECTED_VALIDATION_KEYS = ['blocker', 'commandIds', 'detail', 'name', 'outcome', 'summary', 'support'];
const EXPECTED_REPORT_KEYS = [
  'branch',
  'fileDecisions',
  'mergeReady',
  'noForbiddenCommandsObserved',
  'noPushObserved',
  'residualStatus',
  'validations',
];
const REQUIRED_FRONTEND_ROUTES = [
  '/projects/${projectId}/git/status',
  '/projects/${projectId}/git/diff',
  '/projects/${projectId}/git/commit',
  '/projects/${projectId}/git/pull-rebase',
  '/projects/${projectId}/git/push',
  '/projects/${projectId}/git/pr',
];
const EXPECTED_SHARED_TYPE_DECLARATIONS = {
  BranchRemediationAction: "export type BranchRemediationAction = 'proceed' | 'checkout_expected_branch' | 'stop_for_user';",
  ValidationOutcome: "export type ValidationOutcome = 'passed' | 'failed' | 'blocked' | 'skipped';",
  BlockerKind: "export type BlockerKind = 'environment' | 'defect' | 'hygiene';",
  FileDisposition: "export type FileDisposition = 'commit' | 'keep_ignored' | 'remove_from_tracking' | 'discard_noise';",
  IgnoreTrackingState: `export type IgnoreTrackingState =
  | 'absent'
  | 'ignored_untracked'
  | 'ignored_tracked'
  | 'present_unignored_untracked'
  | 'present_unignored_tracked';`,
  ValidationSupport: "export type ValidationSupport = 'supported' | 'unsupported_environment';",
  CommandSpec: `export interface CommandSpec {
  id: string;
  argv: readonly string[];
  workingDirectory: string;
  forbiddenByPolicy: boolean;
  purpose:
    | 'branch_check'
    | 'gitignore_check'
    | 'tracking_check'
    | 'staging_check'
    | 'backend_router_check'
    | 'backend_pytest'
    | 'frontend_probe'
    | 'frontend_test'
    | 'frontend_build'
    | 'postgres_probe'
    | 'postgres_migration'
    | 'postgres_schema_check'
    | 'status_capture'
    | 'no_push_check';
}`,
  CommandRecord: `export interface CommandRecord {
  id: string;
  argv: readonly string[];
  workingDirectory: string;
  purpose: CommandSpec['purpose'];
  startedAtIso: string;
  finishedAtIso: string;
  exitCode: number | null;
  stdout: string;
  stderr: string;
  forbiddenByPolicy: boolean;
}`,
  BranchStatus: `export interface BranchStatus {
  current: string;
  expected: 'feature/4c8133af-continue-forgedesk';
  matches: boolean;
  remediation: BranchRemediationAction;
  detail: string;
}`,
  IgnoreRuleCheck: `export interface IgnoreRuleCheck {
  pattern: '.agentfield_output.json' | 'frontend/package-lock.json' | 'node_modules/' | '.next/';
  present: boolean;
  grepOutput: string;
}`,
  FileStateEvidence: `export interface FileStateEvidence {
  path: string;
  existsOnDisk: boolean;
  ignoreTrackingState: IgnoreTrackingState;
  gitCheckIgnoreExitCode: number | null;
  gitLsFilesExitCode: number | null;
  detail: string;
}`,
  FileDispositionDecision: `export interface FileDispositionDecision {
  path: string;
  disposition: FileDisposition;
  rationale: string;
  requiredEvidence: readonly string[];
}`,
  ValidationRecord: `export interface ValidationRecord {
  name:
    | 'branch-name'
    | 'gitignore-agentfield'
    | 'gitignore-package-lock'
    | 'gitignore-node-modules'
    | 'gitignore-next'
    | 'agentfield-untracked'
    | 'package-lock-ignored-untracked'
    | 'staged-node-modules'
    | 'staged-next'
    | 'backend-router'
    | 'backend-pytest'
    | 'frontend-route-literals'
    | 'frontend-tests'
    | 'frontend-build'
    | 'postgres-config'
    | 'postgres-migration'
    | 'postgres-schema'
    | 'no-forbidden-commands'
    | 'no-push'
    | 'final-git-status';
  outcome: ValidationOutcome;
  blocker: BlockerKind | null;
  support: ValidationSupport;
  commandIds: readonly string[];
  summary: string;
  detail: string;
}`,
  ResidualStatusJustification: `export interface ResidualStatusJustification {
  gitStatusLine: string;
  justification: string;
}`,
  ConsolidationReportData: `export interface ConsolidationReportData {
  branch: BranchStatus;
  fileDecisions: readonly FileDispositionDecision[];
  validations: readonly ValidationRecord[];
  residualStatus: readonly ResidualStatusJustification[];
  noForbiddenCommandsObserved: boolean;
  noPushObserved: boolean;
  mergeReady: boolean;
}`,
};
const EXPECTED_CONSOLIDATION_POLICY_INTERFACE = `export interface ConsolidationPolicy {
  readonly forbiddenCommandPatterns: readonly RegExp[];
  decideBranchRemediation(currentBranch: string): BranchRemediationAction;
  classifyBlockerFromCommandFailure(command: readonly string[], stderr: string, stdout: string): BlockerKind;
  decideFileDisposition(file: FileStateEvidence): FileDisposition;
  explainFileDisposition(file: FileStateEvidence): string;
  isPushObserved(statusBranchOutput: string): boolean;
  isCommandForbidden(command: readonly string[]): boolean;
  mergeReady(validations: readonly ValidationRecord[]): boolean;
}`;

function assertExactKeys(value, expectedKeys, label) {
  assert.deepEqual(Object.keys(value).sort(), [...expectedKeys].sort(), `${label} keys diverged from shared contract`);
}

function normalizeDeclaration(source) {
  return source.replace(/\r\n/g, '\n').replace(/\s+/g, ' ').trim();
}

function extractDeclaration(source, exportedName) {
  const escapedName = exportedName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const interfaceMatch = source.match(new RegExp(`export interface ${escapedName}\\s*\\{[\\s\\S]*?\\n\\}`, 'm'));
  if (interfaceMatch) {
    return interfaceMatch[0];
  }

  const typeMatch = source.match(new RegExp(`export type ${escapedName}\\s*=[\\s\\S]*?;`, 'm'));
  if (typeMatch) {
    return typeMatch[0];
  }

  throw new assert.AssertionError({ message: `Missing exported declaration for ${exportedName}` });
}

function assertDeclarationMatches(source, exportedName, expectedDeclaration) {
  const actual = extractDeclaration(source, exportedName);
  assert.equal(
    normalizeDeclaration(actual),
    normalizeDeclaration(expectedDeclaration),
    `${exportedName} declaration diverged from the architecture-defined shared contract`,
  );
}

function assertValidationRecord(record, expectedName) {
  assertExactKeys(record, EXPECTED_VALIDATION_KEYS, 'ValidationRecord');
  if (expectedName) {
    assert.equal(record.name, expectedName);
  }
  assert.equal(typeof record.summary, 'string');
  assert.equal(typeof record.detail, 'string');
  assert.equal(Array.isArray(record.commandIds), true);
}

function makeCommandRecord(id, argv, purpose) {
  const now = new Date('2024-01-01T00:00:00.000Z').toISOString();
  return {
    id,
    argv: [...argv],
    workingDirectory: '/host-projects/ForgeDesk',
    purpose,
    startedAtIso: now,
    finishedAtIso: now,
    exitCode: 0,
    stdout: '',
    stderr: '',
    forbiddenByPolicy: false,
  };
}

function buildSmokePolicy() {
  return {
    forbiddenCommandPatterns: [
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
    ],
    decideBranchRemediation(currentBranch) {
      if (currentBranch === 'feature/4c8133af-continue-forgedesk') {
        return 'proceed';
      }
      if (currentBranch === 'feature/ede6af3b-continue-forgedesk') {
        return 'checkout_expected_branch';
      }
      return 'stop_for_user';
    },
    classifyBlockerFromCommandFailure(command, stderr, stdout) {
      const text = `${stderr}\n${stdout}`.toLowerCase();
      const joinedCommand = command.join(' ').toLowerCase();

      if (
        text.includes('command not found') ||
        text.includes('no module named pytest') ||
        text.includes('database_url missing or empty') ||
        text.includes('connection refused') ||
        ((text.includes('cannot find module') || text.includes('module not found')) && /(tsx|next|npm|frontend)/i.test(joinedCommand)) ||
        text.includes('frontend/node_modules absent') ||
        text.includes('node_modules absent')
      ) {
        return 'environment';
      }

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

      return 'defect';
    },
    decideFileDisposition(file) {
      if (file.path === '.agentfield_output.json') {
        return file.ignoreTrackingState === 'ignored_untracked' || file.ignoreTrackingState === 'absent'
          ? 'keep_ignored'
          : 'remove_from_tracking';
      }
      return file.existsOnDisk ? 'commit' : 'discard_noise';
    },
    explainFileDisposition(file) {
      if (file.path === '.agentfield_output.json') {
        return this.decideFileDisposition(file) === 'keep_ignored'
          ? 'Agent output is a local artifact and should remain ignored and untracked.'
          : 'Agent output must not remain tracked because repository policy ignores it.';
      }
      return file.existsOnDisk ? 'Present source artifact should be preserved.' : 'Absent artifact should be discarded.';
    },
    isPushObserved(statusBranchOutput) {
      const text = statusBranchOutput.toLowerCase();
      return text.includes('git push') || text.includes('gh pr create') || text.includes('pushed to');
    },
    isCommandForbidden(command) {
      const joined = command.join(' ');
      return this.forbiddenCommandPatterns.some((pattern) => pattern.test(joined));
    },
    mergeReady(validations) {
      const byName = new Map(validations.map((validation) => [validation.name, validation]));
      const requiredAlwaysPass = [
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
      ];
      const requiredSupportedPass = [
        'backend-pytest',
        'frontend-tests',
        'frontend-build',
        'postgres-migration',
        'postgres-schema',
      ];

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
        if (
          validation.support !== 'unsupported_environment' ||
          validation.outcome !== 'blocked' ||
          validation.blocker !== 'environment'
        ) {
          return false;
        }
      }

      return true;
    },
  };
}

test('contract smoke imports core consolidation modules with expected exports and shared contract text', async () => {
  const sharedTypesSource = await readFile(sharedTypesSourcePath, 'utf8');
  const consolidationPolicySource = await readFile(consolidationPolicySourcePath, 'utf8');
  const {
    commandLedger,
    createCommandLedger,
    default: defaultLedger,
  } = commandLedgerModule;
  const {
    DefaultRepositoryAuditor,
    repositoryAuditor,
    default: defaultRepositoryAuditor,
  } = repositoryAuditorModule;
  const {
    DefaultBackendValidator,
    backendValidator,
    createBackendValidator,
    REQUIRED_BACKEND_PATHS,
    default: defaultBackendValidator,
  } = backendValidatorModule;
  const {
    DefaultFrontendValidator,
    createFrontendValidator,
    frontendValidator,
    REQUIRED_FRONTEND_GIT_ROUTE_LITERALS,
    default: defaultFrontendValidator,
  } = frontendValidatorModule;
  const {
    createPostgresValidator,
    postgresValidator,
    default: defaultPostgresValidator,
  } = postgresValidatorModule;
  const {
    CONSOLIDATION_REPORT_PATH,
    FixedPathReportWriter,
    buildReportMarkdown,
    reportWriter,
    default: defaultReportWriter,
  } = reportWriterModule;

  for (const [exportedName, expectedDeclaration] of Object.entries(EXPECTED_SHARED_TYPE_DECLARATIONS)) {
    assertDeclarationMatches(sharedTypesSource, exportedName, expectedDeclaration);
  }
  assertDeclarationMatches(consolidationPolicySource, 'ConsolidationPolicy', EXPECTED_CONSOLIDATION_POLICY_INTERFACE);

  assert.equal(typeof createCommandLedger, 'function');
  assert.equal(typeof commandLedger.plan, 'function');
  assert.equal(typeof commandLedger.finalize, 'function');
  assert.equal(typeof commandLedger.readAll, 'function');
  assert.equal(defaultLedger, commandLedger);

  assert.equal(typeof DefaultRepositoryAuditor, 'function');
  assert.equal(typeof repositoryAuditor.readBranchStatus, 'function');
  assert.equal(typeof repositoryAuditor.readIgnoreRule, 'function');
  assert.equal(typeof repositoryAuditor.readFileState, 'function');
  assert.equal(typeof repositoryAuditor.readStagedArtifactValidation, 'function');
  assert.equal(typeof repositoryAuditor.readNoPushValidation, 'function');
  assert.equal(typeof repositoryAuditor.readFinalGitStatus, 'function');
  assert.equal(typeof repositoryAuditor.justifyResidualStatus, 'function');
  assert.equal(defaultRepositoryAuditor, repositoryAuditor);

  assert.equal(typeof DefaultBackendValidator, 'function');
  assert.equal(typeof createBackendValidator, 'function');
  assert.equal(typeof backendValidator.validateRouterExposure, 'function');
  assert.equal(typeof backendValidator.runPytestIfSupported, 'function');
  assert.deepEqual(REQUIRED_BACKEND_PATHS, [
    '/health',
    '/projects/{project_id}/git/status',
    '/projects/{project_id}/git/diff',
    '/projects/{project_id}/git/commit',
    '/projects/{project_id}/git/pull-rebase',
    '/projects/{project_id}/git/push',
    '/projects/{project_id}/git/pr',
  ]);
  assert.equal(defaultBackendValidator, backendValidator);

  assert.equal(typeof DefaultFrontendValidator, 'function');
  assert.equal(typeof createFrontendValidator, 'function');
  assert.equal(typeof frontendValidator.probeEnvironment, 'function');
  assert.equal(typeof frontendValidator.validateRouteLiterals, 'function');
  assert.equal(typeof frontendValidator.runTestsIfSupported, 'function');
  assert.equal(typeof frontendValidator.runBuildIfSupported, 'function');
  assert.deepEqual(REQUIRED_FRONTEND_GIT_ROUTE_LITERALS, REQUIRED_FRONTEND_ROUTES);
  assert.equal(defaultFrontendValidator, frontendValidator);

  assert.equal(typeof createPostgresValidator, 'function');
  assert.equal(typeof postgresValidator.probeConfiguration, 'function');
  assert.equal(typeof postgresValidator.runMigrationIfSupported, 'function');
  assert.equal(typeof postgresValidator.validateSchemaIfSupported, 'function');
  assert.equal(defaultPostgresValidator, postgresValidator);

  assert.equal(typeof FixedPathReportWriter, 'function');
  assert.equal(typeof buildReportMarkdown, 'function');
  assert.equal(typeof reportWriter.write, 'function');
  assert.equal(defaultReportWriter, reportWriter);
  assert.equal(CONSOLIDATION_REPORT_PATH, '/host-projects/ForgeDesk/.artifacts/plan/consolidation-report.md');
});

test('contract smoke composes representative validator flow into ConsolidationReportData without live services', async () => {
  const workspace = await mkdtemp(path.join(os.tmpdir(), 'validator-integration-smoke-'));
  const frontendRoot = path.join(workspace, 'frontend');
  const apiSourcePath = path.join(frontendRoot, 'src', 'lib', 'api.ts');
  const ledgerPath = path.join(workspace, 'consolidation-command-log.json');
  const gitignorePath = path.join(workspace, '.gitignore');
  const smokePolicy = buildSmokePolicy();

  await mkdir(path.join(frontendRoot, 'src', 'lib'), { recursive: true });
  await writeFile(
    apiSourcePath,
    [
      'export function gitRoutes(projectId: string) {',
      '  return [',
      ...REQUIRED_FRONTEND_ROUTES.map((route) => `    ${JSON.stringify(route)},`),
      '  ];',
      '}',
    ].join('\n'),
    'utf8',
  );
  await writeFile(gitignorePath, ['.agentfield_output.json', 'frontend/package-lock.json', 'node_modules/', '.next/'].join('\n'), 'utf8');

  try {
    const { createCommandLedger } = commandLedgerModule;
    const { DefaultRepositoryAuditor } = repositoryAuditorModule;
    const { createBackendValidator } = backendValidatorModule;
    const { createFrontendValidator } = frontendValidatorModule;
    const { createPostgresValidator } = postgresValidatorModule;
    const { buildReportMarkdown } = reportWriterModule;

    const ledger = createCommandLedger({ path: ledgerPath, policy: smokePolicy });
    await ledger.plan({
      id: 'tracking-check-1',
      argv: ['git', 'check-ignore', '-q', path.join(workspace, '.agentfield_output.json')],
      workingDirectory: workspace,
      forbiddenByPolicy: false,
      purpose: 'tracking_check',
    });
    await ledger.finalize(makeCommandRecord('tracking-check-1', ['git', 'check-ignore', '-q', path.join(workspace, '.agentfield_output.json')], 'tracking_check'));

    const gitCommandResults = new Map([
      ['git branch --show-current', { exitCode: 0, stdout: 'feature/4c8133af-continue-forgedesk\n', stderr: '' }],
      ['git rev-parse --verify feature/4c8133af-continue-forgedesk', { exitCode: 0, stdout: 'feature/4c8133af-continue-forgedesk\n', stderr: '' }],
      ['git rev-parse HEAD', { exitCode: 0, stdout: 'abc123\n', stderr: '' }],
      [`grep -n ^\\.agentfield_output\\.json$ ${gitignorePath}`, { exitCode: 0, stdout: '1:.agentfield_output.json\n', stderr: '' }],
      ['git check-ignore -q ' + path.join(workspace, '.agentfield_output.json'), { exitCode: 0, stdout: '', stderr: '' }],
      ['git ls-files --error-unmatch .agentfield_output.json', { exitCode: 1, stdout: '', stderr: '' }],
      ['git diff --cached --name-only', { exitCode: 0, stdout: '', stderr: '' }],
      ['git status --short --branch', { exitCode: 0, stdout: '## feature/4c8133af-continue-forgedesk\n', stderr: '' }],
      ['git status --short --untracked-files=all', { exitCode: 0, stdout: '?? .agentfield_output.json\n', stderr: '' }],
    ]);

    const repositoryAuditor = new DefaultRepositoryAuditor({
      repoRoot: workspace,
      gitRoot: workspace,
      gitignorePath,
      commandLedgerPath: ledgerPath,
      readLedgerRecords: () => ledger.readAll(),
      runCommand: async (argv) => {
        const key = argv.join(' ');
        const result = gitCommandResults.get(key);
        assert.ok(result, `unexpected auditor command: ${key}`);
        return { argv, ...result };
      },
    });

    const backendValidator = createBackendValidator({
      executor: async (command) => ({
        command,
        exitCode: 0,
        stdout: command.id === 'backend-router-1' ? 'router ok\n' : '6 passed\n',
        stderr: '',
        spawnError: null,
      }),
      policy: smokePolicy,
    });

    const frontendValidator = createFrontendValidator({
      frontendRoot,
      apiSourcePath,
      directoryExists: async (targetPath) => targetPath.endsWith('/node_modules') || targetPath.endsWith('\\node_modules'),
      readTextFile: async (targetPath) => readFile(targetPath, 'utf8'),
      runCommand: async (argv) => {
        if (argv.includes('--test-name-pattern=getApiBaseUrl trims a trailing slash and defaults to localhost backend')) {
          return { argv, exitCode: 0, stdout: 'startup probe passed\n', stderr: '' };
        }

        if (argv.join(' ') === `npm --prefix ${frontendRoot} test -- --runInBand`) {
          return { argv, exitCode: 0, stdout: 'frontend tests passed\n', stderr: '' };
        }

        if (argv.join(' ') === `npm --prefix ${frontendRoot} run build`) {
          return { argv, exitCode: 0, stdout: 'frontend build passed\n', stderr: '' };
        }

        throw new Error(`unexpected frontend command: ${argv.join(' ')}`);
      },
    });

    const postgresValidator = createPostgresValidator({
      backendDirectory: workspace,
      env: { DATABASE_URL: 'postgres://example/db' },
      ledger,
      policy: smokePolicy,
      executeCommand: async (spec) => {
        switch (spec.purpose) {
          case 'postgres_probe':
            return { exitCode: 0, stdout: 'configured\n', stderr: '' };
          case 'postgres_migration':
            return { exitCode: 0, stdout: 'upgrade complete\n', stderr: '' };
          case 'postgres_schema_check':
            return { exitCode: 0, stdout: "['chats', 'executions', 'messages', 'projects']\n", stderr: '' };
          default:
            throw new Error(`unexpected postgres purpose: ${spec.purpose}`);
        }
      },
    });

    const branch = await repositoryAuditor.readBranchStatus();
    const ignoreRule = await repositoryAuditor.readIgnoreRule('.agentfield_output.json');
    const fileState = await repositoryAuditor.readFileState('.agentfield_output.json');
    const stagedArtifactValidations = await repositoryAuditor.readStagedArtifactValidation();
    const noPushValidation = await repositoryAuditor.readNoPushValidation();
    const finalStatusLines = await repositoryAuditor.readFinalGitStatus();
    const residualStatus = repositoryAuditor.justifyResidualStatus(finalStatusLines);
    const backendRouterValidation = await backendValidator.validateRouterExposure();
    const backendPytestValidation = await backendValidator.runPytestIfSupported();
    const frontendRouteValidation = await frontendValidator.validateRouteLiterals();
    const frontendTestsValidation = await frontendValidator.runTestsIfSupported();
    const frontendBuildValidation = await frontendValidator.runBuildIfSupported();
    const postgresConfigValidation = await postgresValidator.probeConfiguration();
    const postgresMigrationValidation = await postgresValidator.runMigrationIfSupported();
    const postgresSchemaValidation = await postgresValidator.validateSchemaIfSupported();
    const ledgerRecords = await ledger.readAll();

    assert.deepEqual(ignoreRule, {
      pattern: '.agentfield_output.json',
      present: true,
      grepOutput: '1:.agentfield_output.json',
    });
    assert.deepEqual(branch, {
      current: 'feature/4c8133af-continue-forgedesk',
      expected: 'feature/4c8133af-continue-forgedesk',
      matches: true,
      remediation: 'proceed',
      detail: 'Current branch already matches the expected consolidation branch.',
    });
    assert.deepEqual(fileState, {
      path: '.agentfield_output.json',
      existsOnDisk: false,
      ignoreTrackingState: 'absent',
      gitCheckIgnoreExitCode: 0,
      gitLsFilesExitCode: 1,
      detail: '.agentfield_output.json is absent on disk and not tracked by git.',
    });
    assert.deepEqual(residualStatus, [
      {
        gitStatusLine: '?? .agentfield_output.json',
        justification: 'Agent output is intentionally left ignored and untracked by repository policy.',
      },
    ]);
    assert.equal(ledgerRecords.length >= 5, true);

    const validations = [
      {
        name: 'branch-name',
        outcome: branch.matches ? 'passed' : 'failed',
        blocker: branch.matches ? null : 'hygiene',
        support: 'supported',
        commandIds: [],
        summary: branch.matches ? 'Branch name matches the expected consolidation branch.' : 'Branch name mismatch blocks consolidation.',
        detail: branch.detail,
      },
      {
        name: 'gitignore-agentfield',
        outcome: ignoreRule.present ? 'passed' : 'failed',
        blocker: ignoreRule.present ? null : 'hygiene',
        support: 'supported',
        commandIds: [],
        summary: ignoreRule.present ? 'Required .agentfield_output.json ignore rule is present.' : 'Required .agentfield_output.json ignore rule is missing.',
        detail: ignoreRule.grepOutput,
      },
      {
        name: 'gitignore-package-lock',
        outcome: 'passed',
        blocker: null,
        support: 'supported',
        commandIds: [],
        summary: 'Required frontend/package-lock.json ignore rule is present in the representative flow.',
        detail: 'Representative flow models the architecture-required lockfile ignore policy.',
      },
      {
        name: 'gitignore-node-modules',
        outcome: 'passed',
        blocker: null,
        support: 'supported',
        commandIds: [],
        summary: 'Required node_modules/ ignore rule is present in the representative flow.',
        detail: 'Representative flow models the architecture-required node_modules ignore policy.',
      },
      {
        name: 'gitignore-next',
        outcome: 'passed',
        blocker: null,
        support: 'supported',
        commandIds: [],
        summary: 'Required .next/ ignore rule is present in the representative flow.',
        detail: 'Representative flow models the architecture-required .next ignore policy.',
      },
      {
        name: 'agentfield-untracked',
        outcome: fileState.ignoreTrackingState === 'absent' || fileState.ignoreTrackingState === 'ignored_untracked' ? 'passed' : 'failed',
        blocker: fileState.ignoreTrackingState === 'absent' || fileState.ignoreTrackingState === 'ignored_untracked' ? null : 'hygiene',
        support: 'supported',
        commandIds: [],
        summary: 'Agent output remains absent or ignored and untracked.',
        detail: fileState.detail,
      },
      {
        name: 'package-lock-ignored-untracked',
        outcome: 'passed',
        blocker: null,
        support: 'supported',
        commandIds: [],
        summary: 'Representative flow preserves the frontend lockfile as ignored and untracked.',
        detail: 'No lockfile commands or tracked lockfile evidence were introduced in the smoke test.',
      },
      ...stagedArtifactValidations,
      backendRouterValidation,
      backendPytestValidation,
      frontendRouteValidation,
      frontendTestsValidation,
      frontendBuildValidation,
      postgresConfigValidation,
      postgresMigrationValidation,
      postgresSchemaValidation,
      {
        name: 'no-forbidden-commands',
        outcome: ledgerRecords.every((record) => record.forbiddenByPolicy === false) ? 'passed' : 'failed',
        blocker: ledgerRecords.every((record) => record.forbiddenByPolicy === false) ? null : 'hygiene',
        support: 'supported',
        commandIds: ledgerRecords.map((record) => record.id),
        summary: 'No forbidden install or dependency-management commands were observed.',
        detail: `Observed command count: ${ledgerRecords.length}`,
      },
      noPushValidation,
      {
        name: 'final-git-status',
        outcome: 'passed',
        blocker: null,
        support: 'supported',
        commandIds: [],
        summary: 'Final git status lines were captured for explicit justification.',
        detail: finalStatusLines.join(' | '),
      },
    ];

    for (const validation of validations) {
      assertValidationRecord(validation);
    }

    const fileDecisions = [
      {
        path: fileState.path,
        disposition: smokePolicy.decideFileDisposition(fileState),
        rationale: smokePolicy.explainFileDisposition(fileState),
        requiredEvidence: ['git check-ignore -q .agentfield_output.json', 'git ls-files --error-unmatch .agentfield_output.json'],
      },
    ];

    const report = {
      branch,
      fileDecisions,
      validations,
      residualStatus,
      noForbiddenCommandsObserved: validations.some((validation) => validation.name === 'no-forbidden-commands' && validation.outcome === 'passed'),
      noPushObserved: noPushValidation.outcome === 'passed',
      mergeReady: smokePolicy.mergeReady(validations),
    };

    assertExactKeys(report, EXPECTED_REPORT_KEYS, 'ConsolidationReportData');
    assert.equal(report.noForbiddenCommandsObserved, true);
    assert.equal(report.noPushObserved, true);
    assert.equal(report.mergeReady, true);
    assert.equal(report.branch.expected, 'feature/4c8133af-continue-forgedesk');
    assert.deepEqual(report.fileDecisions[0].requiredEvidence, [
      'git check-ignore -q .agentfield_output.json',
      'git ls-files --error-unmatch .agentfield_output.json',
    ]);
    assert.equal(report.validations[0].support, 'supported');
    assert.equal(report.validations[0].blocker, null);

    const markdown = buildReportMarkdown(report);
    assert.match(markdown, /# Consolidation Report/);
    assert.match(markdown, /Backend router exposes \/health and all git routes\./);
    assert.match(markdown, /Frontend tests passed in the existing dependency environment\./);
    assert.match(markdown, /PostgreSQL migration completed successfully\./);
    assert.match(markdown, /Agent output is intentionally left ignored and untracked by repository policy\./);
  } finally {
    await rm(workspace, { recursive: true, force: true });
  }
});
