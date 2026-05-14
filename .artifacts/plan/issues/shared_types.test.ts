const fs = require('node:fs');
const assert = require('node:assert/strict');
const testModule = require('node:test');
const test = testModule.default ?? testModule.test;
const sharedTypesModule = require('./shared_types');
const sharedTypesSourcePath = require.resolve('./shared_types.ts');

/** @typedef {import('./shared_types').BlockerKind} BlockerKind */
/** @typedef {import('./shared_types').BranchRemediationAction} BranchRemediationAction */
/** @typedef {import('./shared_types').BranchStatus} BranchStatus */
/** @typedef {import('./shared_types').CommandRecord} CommandRecord */
/** @typedef {import('./shared_types').CommandSpec} CommandSpec */
/** @typedef {import('./shared_types').ConsolidationReportData} ConsolidationReportData */
/** @typedef {import('./shared_types').FileDisposition} FileDisposition */
/** @typedef {import('./shared_types').FileDispositionDecision} FileDispositionDecision */
/** @typedef {import('./shared_types').FileStateEvidence} FileStateEvidence */
/** @typedef {import('./shared_types').IgnoreRuleCheck} IgnoreRuleCheck */
/** @typedef {import('./shared_types').IgnoreTrackingState} IgnoreTrackingState */
/** @typedef {import('./shared_types').ResidualStatusJustification} ResidualStatusJustification */
/** @typedef {import('./shared_types').ValidationOutcome} ValidationOutcome */
/** @typedef {import('./shared_types').ValidationRecord} ValidationRecord */
/** @typedef {import('./shared_types').ValidationSupport} ValidationSupport */

test('shared types module exports representative branch and file contracts', () => {
  assert.ok(sharedTypesModule, 'module should import cleanly');

  /** @type {BranchRemediationAction} */
  const remediation = 'checkout_expected_branch';
  /** @type {IgnoreTrackingState} */
  const ignoreState = 'ignored_untracked';
  /** @type {FileDisposition} */
  const disposition = 'keep_ignored';

  /** @type {BranchStatus} */
  const branchStatus = {
    current: 'feature/ede6af3b-continue-forgedesk',
    expected: 'feature/4c8133af-continue-forgedesk',
    matches: false,
    remediation,
    detail: 'Current branch does not match the required merge branch.',
  };

  /** @type {IgnoreRuleCheck} */
  const ignoreRule = {
    pattern: '.agentfield_output.json',
    present: true,
    grepOutput: '.agentfield_output.json',
  };

  /** @type {FileStateEvidence} */
  const fileEvidence = {
    path: '.agentfield_output.json',
    existsOnDisk: false,
    ignoreTrackingState: ignoreState,
    gitCheckIgnoreExitCode: 0,
    gitLsFilesExitCode: 1,
    detail: 'Ignored file is not currently tracked.',
  };

  /** @type {FileDispositionDecision} */
  const fileDecision = {
    path: '.agentfield_output.json',
    disposition,
    rationale: 'Local artifact should remain ignored and untracked.',
    requiredEvidence: ['git status --short', 'git check-ignore .agentfield_output.json'],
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
  /** @type {ValidationOutcome} */
  const outcome = 'blocked';
  /** @type {BlockerKind | null} */
  const blocker = null;
  /** @type {ValidationSupport} */
  const support = 'unsupported_environment';

  /** @type {CommandSpec} */
  const commandSpec = {
    id: 'frontend-tests',
    argv: ['tsx', '--test', 'frontend/tests/api_git_route_contract.test.ts'],
    workingDirectory: '/host-projects/ForgeDesk/frontend',
    forbiddenByPolicy: false,
    purpose: 'frontend_test',
  };

  /** @type {CommandRecord} */
  const commandRecord = {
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

  /** @type {ValidationRecord} */
  const validation = {
    name: 'frontend-tests',
    outcome,
    blocker,
    support,
    commandIds: [commandRecord.id],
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
  /** @type {BranchStatus} */
  const branch = {
    current: 'feature/4c8133af-continue-forgedesk',
    expected: 'feature/4c8133af-continue-forgedesk',
    matches: true,
    remediation: 'proceed',
    detail: 'Branch name matches the required target.',
  };

  /** @type {readonly ValidationRecord[]} */
  const validations = [
    {
      name: 'branch-name',
      outcome: 'passed',
      blocker: 'hygiene',
      support: 'supported',
      commandIds: ['branch-check-1'],
      summary: 'Branch name validation passed.',
      detail: 'Current branch matches the required branch literal.',
    },
  ];

  /** @type {readonly ResidualStatusJustification[]} */
  const residualStatus = [
    {
      gitStatusLine: '?? frontend/tests/api_git_route_contract.test.ts',
      justification: 'Untracked contract test is intentionally preserved for consolidation review.',
    },
  ];

  /** @type {ConsolidationReportData} */
  const report = {
    branch,
    fileDecisions: [
      {
        path: 'frontend/tests/api_git_route_contract.test.ts',
        disposition: 'commit',
        rationale: 'Contract test preserves frontend-to-backend route evidence.',
        requiredEvidence: ['frontend tests'],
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

  /** @type {readonly BranchRemediationAction[]} */
  const branchRemediations = [
    'proceed',
    'checkout_expected_branch',
    'stop_for_user',
  ];
  /** @type {readonly ValidationOutcome[]} */
  const validationOutcomes = ['passed', 'failed', 'blocked', 'skipped'];
  /** @type {readonly BlockerKind[]} */
  const blockerKinds = ['environment', 'defect', 'hygiene'];
  /** @type {readonly FileDisposition[]} */
  const fileDispositions = [
    'commit',
    'keep_ignored',
    'remove_from_tracking',
    'discard_noise',
  ];
  /** @type {readonly IgnoreTrackingState[]} */
  const ignoreTrackingStates = [
    'absent',
    'ignored_untracked',
    'ignored_tracked',
    'present_unignored_untracked',
    'present_unignored_tracked',
  ];
  /** @type {readonly ValidationSupport[]} */
  const validationSupportValues = ['supported', 'unsupported_environment'];
  /** @type {readonly IgnoreRuleCheck['pattern'][]} */
  const ignorePatterns = [
    '.agentfield_output.json',
    'frontend/package-lock.json',
    'node_modules/',
    '.next/',
  ];
  /** @type {readonly CommandSpec['purpose'][]} */
  const commandPurposes = [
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
  /** @type {readonly ValidationRecord['name'][]} */
  const validationNames = [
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
  /** @type {CommandSpec} */
  const commandSpec = {
    id: 'status-capture-1',
    argv: ['git', 'status', '--short'],
    workingDirectory: '/host-projects/ForgeDesk',
    forbiddenByPolicy: false,
    purpose: 'status_capture',
  };

  /** @type {CommandRecord} */
  const commandRecord = {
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

  /** @type {ValidationRecord} */
  const validation = {
    name: 'final-git-status',
    outcome: 'skipped',
    blocker: null,
    support: 'supported',
    commandIds: [],
    summary: '',
    detail: '',
  };

  /** @type {ConsolidationReportData} */
  const report = {
    branch: {
      current: 'feature/4c8133af-continue-forgedesk',
      expected: 'feature/4c8133af-continue-forgedesk',
      matches: true,
      remediation: 'proceed',
      detail: '',
    },
    fileDecisions: [],
    validations: [validation],
    residualStatus: [],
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
