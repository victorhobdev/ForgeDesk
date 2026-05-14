import assert from 'node:assert/strict';
import test from 'node:test';

import type {
  BranchStatus,
  CommandRecord,
  CommandSpec,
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

test('shared types module exports representative branch and file contracts', async () => {
  const sharedTypesModule = await import('./shared_types');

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
