declare function require(moduleName: string): any;

type AssertApi = {
  ok(value: unknown, message?: string): void;
  equal<T>(actual: T, expected: T, message?: string): void;
  deepEqual(actual: unknown, expected: unknown, message?: string): void;
};

type TestFn = (name: string, fn: () => void | Promise<void>) => void;

const assert = require('node:assert/strict') as AssertApi;
const testModule = require('node:test') as { default?: TestFn; test?: TestFn };
const test = testModule.default ?? testModule.test;
const sharedTypesModule = require('./shared_types') as Record<string, unknown>;

import type {
  BranchStatus,
  CommandSpec,
  CommandRecord,
  ConsolidationReportData,
  FileDispositionDecision,
  FileStateEvidence,
  IgnoreRuleCheck,
  ResidualStatusJustification,
  ValidationRecord,
} from './shared_types';

import {
  type BlockerKind,
  type BranchRemediationAction,
  type FileDisposition,
  type IgnoreTrackingState,
  type ValidationOutcome,
  type ValidationSupport,
} from './shared_types';

test('shared types module exports representative branch and file contracts', () => {
  assert.ok(sharedTypesModule, 'module should import cleanly');

  const remediation: BranchRemediationAction = 'checkout_expected_branch';
  const ignoreState: IgnoreTrackingState = 'ignored_untracked';
  const disposition: FileDisposition = 'keep_ignored';

  const branchStatus: BranchStatus = {
    current: 'feature/ede6af3b-continue-forgedesk',
    expected: 'feature/4c8133af-continue-forgedesk',
    matches: false,
    remediation,
    detail: 'Current branch does not match the required merge branch.',
  };

  const ignoreRule: IgnoreRuleCheck = {
    pattern: '.agentfield_output.json',
    present: true,
    grepOutput: '.agentfield_output.json',
  };

  const fileEvidence: FileStateEvidence = {
    path: '.agentfield_output.json',
    existsOnDisk: false,
    ignoreTrackingState: ignoreState,
    gitCheckIgnoreExitCode: 0,
    gitLsFilesExitCode: 1,
    detail: 'Ignored file is not currently tracked.',
  };

  const fileDecision: FileDispositionDecision = {
    path: '.agentfield_output.json',
    disposition,
    rationale: 'Local artifact should remain ignored and untracked.',
    requiredEvidence: ['git status --short', 'git check-ignore .agentfield_output.json'] as const,
  };

  assert.equal(branchStatus.expected, 'feature/4c8133af-continue-forgedesk');
  assert.equal(ignoreRule.present, true);
  assert.equal(fileEvidence.ignoreTrackingState, 'ignored_untracked');
  assert.deepEqual(fileDecision.requiredEvidence, [
    'git status --short',
    'git check-ignore .agentfield_output.json',
  ]);
});

test('shared types cover command and validation records including blocked cases', () => {
  const outcome: ValidationOutcome = 'blocked';
  const blocker: BlockerKind | null = null;
  const support: ValidationSupport = 'unsupported_environment';

  const commandSpec: CommandSpec = {
    id: 'frontend-tests',
    argv: ['tsx', '--test', 'frontend/tests/api_git_route_contract.test.ts'] as const,
    workingDirectory: '/host-projects/ForgeDesk/frontend',
    forbiddenByPolicy: false,
    purpose: 'frontend_test',
  };

  const commandRecord: CommandRecord = {
    id: commandSpec.id,
    argv: commandSpec.argv,
    workingDirectory: commandSpec.workingDirectory,
    purpose: commandSpec.purpose,
    startedAtIso: '2025-01-01T00:00:00.000Z',
    finishedAtIso: '2025-01-01T00:00:01.000Z',
    exitCode: null,
    stdout: '',
    stderr: 'Missing runtime dependencies',
    forbiddenByPolicy: false,
  };

  const validation: ValidationRecord = {
    name: 'frontend-tests',
    outcome,
    blocker,
    support,
    commandIds: [commandRecord.id] as const,
    summary: 'Frontend tests could not run in this environment.',
    detail: 'The existing toolchain was unavailable, so validation was blocked without installation.',
  };

  assert.equal(commandRecord.exitCode, null);
  assert.equal(validation.outcome, 'blocked');
  assert.equal(validation.blocker, null);
  assert.equal(validation.support, 'unsupported_environment');
  assert.deepEqual(validation.commandIds, ['frontend-tests']);
});

test('shared types support final consolidation report payload structure', () => {
  const branch: BranchStatus = {
    current: 'feature/4c8133af-continue-forgedesk',
    expected: 'feature/4c8133af-continue-forgedesk',
    matches: true,
    remediation: 'proceed',
    detail: 'Branch name matches the required target.',
  };

  const validations: readonly ValidationRecord[] = [
    {
      name: 'branch-name',
      outcome: 'passed',
      blocker: 'hygiene',
      support: 'supported',
      commandIds: ['branch-check-1'] as const,
      summary: 'Branch name validation passed.',
      detail: 'Current branch matches the required branch literal.',
    },
  ];

  const residualStatus: readonly ResidualStatusJustification[] = [
    {
      gitStatusLine: '?? frontend/tests/api_git_route_contract.test.ts',
      justification: 'Untracked contract test is intentionally preserved for consolidation review.',
    },
  ];

  const report: ConsolidationReportData = {
    branch,
    fileDecisions: [
      {
        path: 'frontend/tests/api_git_route_contract.test.ts',
        disposition: 'commit',
        rationale: 'Contract test preserves frontend-to-backend route evidence.',
        requiredEvidence: ['frontend tests'] as const,
      },
    ],
    validations,
    residualStatus,
    noForbiddenCommandsObserved: true,
    noPushObserved: true,
    mergeReady: false,
  };

  assert.equal(report.branch.matches, true);
  assert.equal(report.fileDecisions[0]?.disposition, 'commit');
  assert.equal(report.validations[0]?.name, 'branch-name');
  assert.equal(report.residualStatus[0]?.gitStatusLine.includes('frontend/tests'), true);
  assert.equal(report.noForbiddenCommandsObserved, true);
  assert.equal(report.noPushObserved, true);
  assert.equal(report.mergeReady, false);
});

test('shared types expose exhaustive architecture-defined union literals', () => {
  assert.ok(sharedTypesModule, 'module should load without local runtime dependencies');

  const branchRemediations: readonly BranchRemediationAction[] = [
    'proceed',
    'checkout_expected_branch',
    'stop_for_user',
  ];
  const validationOutcomes: readonly ValidationOutcome[] = ['passed', 'failed', 'blocked', 'skipped'];
  const blockerKinds: readonly BlockerKind[] = ['environment', 'defect', 'hygiene'];
  const fileDispositions: readonly FileDisposition[] = [
    'commit',
    'keep_ignored',
    'remove_from_tracking',
    'discard_noise',
  ];
  const ignoreTrackingStates: readonly IgnoreTrackingState[] = [
    'absent',
    'ignored_untracked',
    'ignored_tracked',
    'present_unignored_untracked',
    'present_unignored_tracked',
  ];
  const validationSupportValues: readonly ValidationSupport[] = ['supported', 'unsupported_environment'];
  const ignorePatterns: readonly IgnoreRuleCheck['pattern'][] = [
    '.agentfield_output.json',
    'frontend/package-lock.json',
    'node_modules/',
    '.next/',
  ];
  const commandPurposes: readonly CommandSpec['purpose'][] = [
    'branch_check',
    'gitignore_check',
    'tracking_check',
    'staging_check',
    'backend_router_check',
    'backend_pytest',
    'frontend_probe',
    'frontend_test',
    'frontend_build',
    'postgres_probe',
    'postgres_migration',
    'postgres_schema_check',
    'status_capture',
    'no_push_check',
  ];
  const validationNames: readonly ValidationRecord['name'][] = [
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
    'backend-pytest',
    'frontend-route-literals',
    'frontend-tests',
    'frontend-build',
    'postgres-config',
    'postgres-migration',
    'postgres-schema',
    'no-forbidden-commands',
    'no-push',
    'final-git-status',
  ];

  assert.equal(branchRemediations.length, 3);
  assert.equal(validationOutcomes.length, 4);
  assert.equal(blockerKinds.length, 3);
  assert.equal(fileDispositions.length, 4);
  assert.equal(ignoreTrackingStates.length, 5);
  assert.equal(validationSupportValues.length, 2);
  assert.equal(ignorePatterns.length, 4);
  assert.equal(commandPurposes.length, 14);
  assert.equal(validationNames.length, 20);
});

test('shared types allow minimal empty and null edge-case report data', () => {
  const commandSpec: CommandSpec = {
    id: 'status-capture-1',
    argv: ['git', 'status', '--short'] as const,
    workingDirectory: '/host-projects/ForgeDesk',
    forbiddenByPolicy: false,
    purpose: 'status_capture',
  };

  const commandRecord: CommandRecord = {
    id: commandSpec.id,
    argv: commandSpec.argv,
    workingDirectory: commandSpec.workingDirectory,
    purpose: commandSpec.purpose,
    startedAtIso: '',
    finishedAtIso: '',
    exitCode: 0,
    stdout: '',
    stderr: '',
    forbiddenByPolicy: false,
  };

  const validation: ValidationRecord = {
    name: 'final-git-status',
    outcome: 'skipped',
    blocker: null,
    support: 'supported',
    commandIds: [] as const,
    summary: '',
    detail: '',
  };

  const report: ConsolidationReportData = {
    branch: {
      current: 'feature/4c8133af-continue-forgedesk',
      expected: 'feature/4c8133af-continue-forgedesk',
      matches: true,
      remediation: 'proceed',
      detail: '',
    },
    fileDecisions: [] as const,
    validations: [validation],
    residualStatus: [] as const,
    noForbiddenCommandsObserved: true,
    noPushObserved: true,
    mergeReady: true,
  };

  assert.equal(commandRecord.exitCode, 0);
  assert.equal(validation.blocker, null);
  assert.deepEqual(report.fileDecisions, []);
  assert.deepEqual(report.residualStatus, []);
  assert.equal(report.validations[0]?.name, 'final-git-status');
  assert.equal(report.mergeReady, true);
});
