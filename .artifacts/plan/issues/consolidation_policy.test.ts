import assert from 'node:assert/strict';
import test from 'node:test';

import consolidationPolicy from './consolidation_policy';
import type { FileStateEvidence, ValidationRecord } from './shared_types';

function fileEvidence(overrides: Partial<FileStateEvidence> & Pick<FileStateEvidence, 'path'>): FileStateEvidence {
  return {
    path: overrides.path,
    existsOnDisk: overrides.existsOnDisk ?? true,
    ignoreTrackingState: overrides.ignoreTrackingState ?? 'present_unignored_untracked',
    gitCheckIgnoreExitCode: overrides.gitCheckIgnoreExitCode ?? 1,
    gitLsFilesExitCode: overrides.gitLsFilesExitCode ?? 1,
    detail: overrides.detail ?? '',
  };
}

function validation(overrides: Partial<ValidationRecord> & Pick<ValidationRecord, 'name'>): ValidationRecord {
  return {
    name: overrides.name,
    outcome: overrides.outcome ?? 'passed',
    blocker: overrides.blocker ?? null,
    support: overrides.support ?? 'supported',
    commandIds: overrides.commandIds ?? [overrides.name],
    summary: overrides.summary ?? `${overrides.name} summary`,
    detail: overrides.detail ?? `${overrides.name} detail`,
  };
}

test('decideBranchRemediation only proceeds on the expected branch and otherwise stops for user review', () => {
  const cases = [
    ['feature/4c8133af-continue-forgedesk', 'proceed'],
    ['feature/ede6af3b-continue-forgedesk', 'stop_for_user'],
    ['feature/some-other-branch', 'stop_for_user'],
    ['', 'stop_for_user'],
  ] as const;

  for (const [branch, expected] of cases) {
    assert.equal(consolidationPolicy.decideBranchRemediation(branch), expected);
  }
});

test('isCommandForbidden catches every architecture-defined forbidden command family', () => {
  const forbiddenCommands = [
    ['npm', 'install'],
    ['npm', 'ci'],
    ['npm', 'update'],
    ['npm', 'audit', 'fix'],
    ['npx', 'tsx', '--test'],
    ['yarn', 'test'],
    ['pnpm', 'build'],
    ['corepack', 'enable'],
    ['pip', 'install', 'pytest'],
    ['poetry', 'install'],
  ] as const;

  for (const command of forbiddenCommands) {
    assert.equal(consolidationPolicy.isCommandForbidden(command), true, command.join(' '));
  }

  assert.equal(consolidationPolicy.isCommandForbidden(['python', '-m', 'pytest']), false);
  assert.equal(consolidationPolicy.isCommandForbidden(['git', 'status', '--short']), false);
});

test('classifyBlockerFromCommandFailure separates environment, defect, and hygiene outcomes', () => {
  const cases = [
    {
      command: ['pytest', '-q'],
      stderr: 'pytest: command not found',
      stdout: '',
      expected: 'environment',
    },
    {
      command: ['python', '-m', 'pytest'],
      stderr: 'No module named pytest',
      stdout: '',
      expected: 'environment',
    },
    {
      command: ['tsx', '--test'],
      stderr: 'Cannot find module react',
      stdout: '',
      expected: 'environment',
    },
    {
      command: ['next', 'build'],
      stderr: 'Module not found: Cannot resolve next/font',
      stdout: '',
      expected: 'environment',
    },
    {
      command: ['npm', 'test'],
      stderr: '',
      stdout: 'frontend/node_modules absent',
      expected: 'environment',
    },
    {
      command: ['python', 'check_db.py'],
      stderr: 'DATABASE_URL missing or empty',
      stdout: '',
      expected: 'environment',
    },
    {
      command: ['git', 'status'],
      stderr: '',
      stdout: 'Branch mismatch remains unresolved.',
      expected: 'hygiene',
    },
    {
      command: ['git', 'diff', '--cached', '--name-only'],
      stderr: '',
      stdout: 'staged node_modules detected',
      expected: 'hygiene',
    },
    {
      command: ['pytest', '-q'],
      stderr: 'AssertionError: expected /health route',
      stdout: '1 failed',
      expected: 'defect',
    },
  ] as const;

  for (const { command, stderr, stdout, expected } of cases) {
    assert.equal(consolidationPolicy.classifyBlockerFromCommandFailure(command, stderr, stdout), expected);
  }
});

test('classifyBlockerFromCommandFailure defaults unknown failures to defect', () => {
  assert.equal(
    consolidationPolicy.classifyBlockerFromCommandFailure(['python', 'script.py'], 'unexpected runtime failure', ''),
    'defect',
  );
});

test('decideFileDisposition returns canonical decisions for every named hygiene-sensitive path', () => {
  const cases = [
    [fileEvidence({ path: '.agentfield_output.json', existsOnDisk: false, ignoreTrackingState: 'ignored_untracked' }), 'keep_ignored'],
    [fileEvidence({ path: '.agentfield_output.json', ignoreTrackingState: 'ignored_tracked' }), 'remove_from_tracking'],
    [fileEvidence({ path: 'frontend/package-lock.json', existsOnDisk: false, ignoreTrackingState: 'absent' }), 'keep_ignored'],
    [fileEvidence({ path: 'frontend/package-lock.json', ignoreTrackingState: 'present_unignored_tracked' }), 'remove_from_tracking'],
    [fileEvidence({ path: 'frontend/next-env.d.ts', detail: '/// <reference types="next" />\n/// <reference types="next/image-types/global" />' }), 'commit'],
    [fileEvidence({ path: 'frontend/next-env.d.ts', detail: '// custom header' }), 'discard_noise'],
    [fileEvidence({ path: 'backend/tests/integration/test_app_router_route_contracts.py', detail: 'backend pytest passed' }), 'commit'],
    [fileEvidence({ path: 'backend/tests/integration/test_app_router_route_contracts.py', detail: 'backend pytest failed because assertions conflict with intended behavior' }), 'discard_noise'],
    [fileEvidence({ path: 'backend/tests/integration/test_main_health_app_assembly.py', detail: 'backend pytest pass' }), 'commit'],
    [fileEvidence({ path: 'backend/tests/integration/test_bootstrap_editable_install_contracts.py', detail: 'backend pytest passed' }), 'discard_noise'],
    [fileEvidence({ path: 'frontend/tests/api_git_route_contract.test.ts', detail: 'frontend tests passed' }), 'commit'],
    [fileEvidence({ path: 'frontend/tests/api_git_route_contract.test.ts', detail: 'frontend tests blocked/environment because frontend/node_modules absent' }), 'commit'],
    [fileEvidence({ path: 'frontend/tests/api_git_route_contract.test.ts', detail: 'exact equivalence with tracked coverage' }), 'discard_noise'],
  ] as const;

  for (const [evidence, expected] of cases) {
    assert.equal(consolidationPolicy.decideFileDisposition(evidence), expected, evidence.path);
  }
});

test('explainFileDisposition emits path-specific rationale text', () => {
  const explanation = consolidationPolicy.explainFileDisposition(
    fileEvidence({ path: 'frontend/next-env.d.ts', detail: '/// <reference types="next" />' }),
  );

  assert.match(explanation, /Next\.js/i);
  assert.match(
    consolidationPolicy.explainFileDisposition(
      fileEvidence({ path: 'backend/tests/integration/test_bootstrap_editable_install_contracts.py' }),
    ),
    /duplicates tracked bootstrap smoke coverage/i,
  );
});

test('decideFileDisposition discards absent or malformed next-env support files', () => {
  assert.equal(
    consolidationPolicy.decideFileDisposition(
      fileEvidence({ path: 'frontend/next-env.d.ts', existsOnDisk: false, ignoreTrackingState: 'absent' }),
    ),
    'discard_noise',
  );

  assert.equal(
    consolidationPolicy.decideFileDisposition(
      fileEvidence({
        path: 'frontend/next-env.d.ts',
        detail: 'prefix\n/// <reference types="next" />\n/// <reference types="next/image-types/global" />',
      }),
    ),
    'discard_noise',
  );
});

test('isPushObserved treats local ahead state as allowed corroborating evidence only', () => {
  assert.equal(consolidationPolicy.isPushObserved('## feature/4c8133af-continue-forgedesk...origin/feature/4c8133af-continue-forgedesk [ahead 1]'), false);
  assert.equal(consolidationPolicy.isPushObserved('Pushed to origin/feature/4c8133af-continue-forgedesk'), true);
  assert.equal(consolidationPolicy.isPushObserved('gh pr create --title "ready"'), true);
});

test('mergeReady only passes when all required validations satisfy the architecture rule', () => {
  const mergeReadySet: ValidationRecord[] = [
    validation({ name: 'branch-name' }),
    validation({ name: 'gitignore-agentfield' }),
    validation({ name: 'gitignore-package-lock' }),
    validation({ name: 'gitignore-node-modules' }),
    validation({ name: 'gitignore-next' }),
    validation({ name: 'agentfield-untracked' }),
    validation({ name: 'package-lock-ignored-untracked' }),
    validation({ name: 'staged-node-modules' }),
    validation({ name: 'staged-next' }),
    validation({ name: 'backend-router' }),
    validation({ name: 'frontend-route-literals' }),
    validation({ name: 'backend-pytest' }),
    validation({ name: 'frontend-tests', support: 'unsupported_environment', outcome: 'blocked', blocker: 'environment' }),
    validation({ name: 'frontend-build', support: 'unsupported_environment', outcome: 'blocked', blocker: 'environment' }),
    validation({ name: 'postgres-migration', support: 'unsupported_environment', outcome: 'blocked', blocker: 'environment' }),
    validation({ name: 'postgres-schema', support: 'unsupported_environment', outcome: 'blocked', blocker: 'environment' }),
    validation({ name: 'no-forbidden-commands' }),
    validation({ name: 'no-push' }),
    validation({ name: 'final-git-status' }),
  ];

  assert.equal(consolidationPolicy.mergeReady(mergeReadySet), true);

  const badSupportedValidation = mergeReadySet.map((entry) =>
    entry.name === 'backend-pytest' ? { ...entry, outcome: 'failed' as const, blocker: 'defect' as const } : entry,
  );
  assert.equal(consolidationPolicy.mergeReady(badSupportedValidation), false);

  const badUnsupportedValidation = mergeReadySet.map((entry) =>
    entry.name === 'frontend-tests' ? { ...entry, outcome: 'skipped' as const } : entry,
  );
  assert.equal(consolidationPolicy.mergeReady(badUnsupportedValidation), false);

  const missingAlwaysRequired = mergeReadySet.filter((entry) => entry.name !== 'no-push');
  assert.equal(consolidationPolicy.mergeReady(missingAlwaysRequired), false);
});
