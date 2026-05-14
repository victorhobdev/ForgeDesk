import assert from 'node:assert/strict';
import { mkdtemp, mkdir, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

import { DefaultRepositoryAuditor } from './repository_auditor';
import type { CommandRecord } from './shared_types';

const repositoryAuditorSourcePath = fileURLToPath(new URL('./repository_auditor.ts', import.meta.url));

type StubResult = {
  readonly exitCode?: number | null;
  readonly stdout?: string;
  readonly stderr?: string;
};

function createRunner(results: Record<string, StubResult>) {
  return async (argv: readonly string[]) => {
    const key = argv.join(' ');
    const match = results[key];

    if (!match) {
      throw new Error(`Unexpected command: ${key}`);
    }

    return {
      argv,
      exitCode: match.exitCode ?? 0,
      stdout: match.stdout ?? '',
      stderr: match.stderr ?? '',
    };
  };
}

function record(overrides: Partial<CommandRecord> & Pick<CommandRecord, 'id' | 'argv'>): CommandRecord {
  return {
    id: overrides.id,
    argv: overrides.argv,
    workingDirectory: overrides.workingDirectory ?? '/tmp/repo',
    purpose: overrides.purpose ?? 'no_push_check',
    startedAtIso: overrides.startedAtIso ?? '2025-01-01T00:00:00.000Z',
    finishedAtIso: overrides.finishedAtIso ?? '2025-01-01T00:00:01.000Z',
    exitCode: overrides.exitCode ?? 0,
    stdout: overrides.stdout ?? '',
    stderr: overrides.stderr ?? '',
    forbiddenByPolicy: overrides.forbiddenByPolicy ?? false,
  };
}

test('repository auditor source exports the architecture-defined interface and owned command literals', async () => {
  const { readFile } = await import('node:fs/promises');
  const source = await readFile(repositoryAuditorSourcePath, 'utf8');

  assert.match(source, /export interface RepositoryAuditor\s*\{[\s\S]*readBranchStatus\(\): Promise<BranchStatus>;[\s\S]*readIgnoreRule\(pattern: IgnoreRuleCheck\['pattern'\]\): Promise<IgnoreRuleCheck>;[\s\S]*readFileState\(path: string\): Promise<FileStateEvidence>;[\s\S]*readStagedArtifactValidation\(\): Promise<ValidationRecord\[]>;[\s\S]*readNoPushValidation\(\): Promise<ValidationRecord>;[\s\S]*readFinalGitStatus\(\): Promise<string\[]>;[\s\S]*justifyResidualStatus\(lines: readonly string\[]\): ResidualStatusJustification\[];[\s\S]*\}/);
  assert.match(source, /\['git', 'branch', '--show-current'\]/);
  assert.match(source, /\['git', 'rev-parse', '--verify', 'feature\/4c8133af-continue-forgedesk'\]/);
  assert.match(source, /\['git', 'rev-parse', 'HEAD'\]/);
  assert.match(source, /\['git', 'rev-parse', 'feature\/4c8133af-continue-forgedesk'\]/);
  assert.match(source, /grep', '-n', '\^\\\\\.agentfield_output\\\\\.json\$'/);
  assert.match(source, /grep', '-n', '\^frontend\/package-lock\\\\\.json\$'/);
  assert.match(source, /grep', '-n', '\^node_modules\/\$'/);
  assert.match(source, /grep', '-n', '\^\\\\\.next\/\$'/);
  assert.match(source, /\['git', 'check-ignore', '-q', '\/host-projects\/ForgeDesk\/.agentfield_output\.json'\]/);
  assert.match(source, /\['git', 'ls-files', '--error-unmatch', '.agentfield_output\.json'\]/);
  assert.match(source, /\['git', 'check-ignore', '-q', '\/host-projects\/ForgeDesk\/frontend\/package-lock\.json'\]/);
  assert.match(source, /\['git', 'ls-files', '--error-unmatch', 'frontend\/package-lock\.json'\]/);
  assert.match(source, /\['git', 'diff', '--cached', '--name-only'\]/);
  assert.match(source, /\['git', 'status', '--short', '--branch'\]/);
  assert.match(source, /\['git', 'status', '--short', '--untracked-files=all'\]/);
});

test('readBranchStatus distinguishes exact match, safe checkout, and stop-for-user outcomes', async () => {
  const proceedAuditor = new DefaultRepositoryAuditor({
    runCommand: createRunner({
      'git branch --show-current': { stdout: 'feature/4c8133af-continue-forgedesk\n' },
      'git rev-parse --verify feature/4c8133af-continue-forgedesk': { stdout: 'abc123\n' },
      'git rev-parse HEAD': { stdout: 'abc123\n' },
    }),
  });
  assert.deepEqual(await proceedAuditor.readBranchStatus(), {
    current: 'feature/4c8133af-continue-forgedesk',
    expected: 'feature/4c8133af-continue-forgedesk',
    matches: true,
    remediation: 'proceed',
    detail: 'Current branch already matches the expected consolidation branch.',
  });

  const safeCheckoutAuditor = new DefaultRepositoryAuditor({
    runCommand: createRunner({
      'git branch --show-current': { stdout: 'feature/ede6af3b-continue-forgedesk\n' },
      'git rev-parse --verify feature/4c8133af-continue-forgedesk': { stdout: 'abc123\n' },
      'git rev-parse HEAD': { stdout: 'abc123\n' },
      'git rev-parse feature/4c8133af-continue-forgedesk': { stdout: 'abc123\n' },
    }),
  });

  assert.equal((await safeCheckoutAuditor.readBranchStatus()).remediation, 'checkout_expected_branch');

  const stopAuditor = new DefaultRepositoryAuditor({
    runCommand: createRunner({
      'git branch --show-current': { stdout: 'feature/ede6af3b-continue-forgedesk\n' },
      'git rev-parse --verify feature/4c8133af-continue-forgedesk': { stdout: 'expected-branch\n' },
      'git rev-parse HEAD': { stdout: 'abc123\n' },
      'git rev-parse feature/4c8133af-continue-forgedesk': { stdout: 'def456\n' },
    }),
  });

  const stop = await stopAuditor.readBranchStatus();
  assert.equal(stop.remediation, 'stop_for_user');
  assert.match(stop.detail, /do not point to the same HEAD commit/i);
});

test('readIgnoreRule returns structured evidence for every required ignore pattern', async () => {
  const auditor = new DefaultRepositoryAuditor({
    gitignorePath: '/tmp/repo/.gitignore',
    runCommand: createRunner({
      'grep -n ^\\.agentfield_output\\.json$ /tmp/repo/.gitignore': { stdout: '1:.agentfield_output.json\n' },
      'grep -n ^frontend/package-lock\\.json$ /tmp/repo/.gitignore': { stdout: '2:frontend/package-lock.json\n' },
      'grep -n ^node_modules/$ /tmp/repo/.gitignore': { stdout: '3:node_modules/\n' },
      'grep -n ^\\.next/$ /tmp/repo/.gitignore': { stdout: '4:.next/\n' },
    }),
  });

  assert.deepEqual(await auditor.readIgnoreRule('.agentfield_output.json'), {
    pattern: '.agentfield_output.json',
    present: true,
    grepOutput: '1:.agentfield_output.json',
  });
  assert.equal((await auditor.readIgnoreRule('frontend/package-lock.json')).present, true);
  assert.equal((await auditor.readIgnoreRule('node_modules/')).grepOutput, '3:node_modules/');
  assert.equal((await auditor.readIgnoreRule('.next/')).grepOutput, '4:.next/');
});

test('readFileState derives absent, ignored, and tracked combinations for hygiene-sensitive files', async () => {
  const repoRoot = await mkdtemp(join(tmpdir(), 'repository-auditor-'));
  await mkdir(join(repoRoot, 'frontend'), { recursive: true });
  await writeFile(join(repoRoot, '.agentfield_output.json'), '{}\n', 'utf8');
  await writeFile(join(repoRoot, 'frontend', 'package-lock.json'), '{}\n', 'utf8');
  await writeFile(join(repoRoot, 'notes.txt'), 'notes\n', 'utf8');
  await writeFile(join(repoRoot, 'tracked.txt'), 'tracked\n', 'utf8');

  const auditor = new DefaultRepositoryAuditor({
    repoRoot,
    runCommand: createRunner({
      [`git check-ignore -q ${join(repoRoot, '.agentfield_output.json')}`]: { exitCode: 0 },
      'git ls-files --error-unmatch .agentfield_output.json': { exitCode: 1 },
      [`git check-ignore -q ${join(repoRoot, 'frontend', 'package-lock.json')}`]: { exitCode: 0 },
      'git ls-files --error-unmatch frontend/package-lock.json': { exitCode: 0 },
      [`git check-ignore -q ${join(repoRoot, 'absent.txt')}`]: { exitCode: 1 },
      'git ls-files --error-unmatch absent.txt': { exitCode: 1 },
      [`git check-ignore -q ${join(repoRoot, 'notes.txt')}`]: { exitCode: 1 },
      'git ls-files --error-unmatch notes.txt': { exitCode: 1 },
      [`git check-ignore -q ${join(repoRoot, 'tracked.txt')}`]: { exitCode: 1 },
      'git ls-files --error-unmatch tracked.txt': { exitCode: 0 },
    }),
  });

  const ignoredUntracked = await auditor.readFileState('.agentfield_output.json');
  assert.equal(ignoredUntracked.ignoreTrackingState, 'ignored_untracked');

  const ignoredTracked = await auditor.readFileState('frontend/package-lock.json');
  assert.equal(ignoredTracked.ignoreTrackingState, 'ignored_tracked');

  const absent = await auditor.readFileState('absent.txt');
  assert.equal(absent.ignoreTrackingState, 'absent');

  const presentUnignoredUntracked = await auditor.readFileState('notes.txt');
  assert.equal(presentUnignoredUntracked.ignoreTrackingState, 'present_unignored_untracked');

  const presentUnignoredTracked = await auditor.readFileState('tracked.txt');
  assert.equal(presentUnignoredTracked.ignoreTrackingState, 'present_unignored_tracked');
});

test('readStagedArtifactValidation detects staged node_modules and .next paths without mutation', async () => {
  const auditor = new DefaultRepositoryAuditor({
    runCommand: createRunner({
      'git diff --cached --name-only': {
        stdout: 'node_modules/react/index.js\n.next/server/app.js\nfrontend/src/lib/api.ts\n',
      },
    }),
  });

  const validations = await auditor.readStagedArtifactValidation();
  assert.equal(validations[0]?.name, 'staged-node-modules');
  assert.equal(validations[0]?.outcome, 'failed');
  assert.equal(validations[1]?.name, 'staged-next');
  assert.equal(validations[1]?.outcome, 'failed');
});

test('readNoPushValidation uses ledger evidence first and does not fail on branch status text alone', async () => {
  const cleanAuditor = new DefaultRepositoryAuditor({
    readLedgerRecords: async () => [record({ id: 'status-1', argv: ['git', 'status', '--short', '--branch'] })],
    runCommand: createRunner({
      'git status --short --branch': {
        stdout: '## feature/4c8133af-continue-forgedesk...origin/feature/4c8133af-continue-forgedesk [ahead 1]\n',
      },
    }),
  });

  const clean = await cleanAuditor.readNoPushValidation();
  assert.equal(clean.outcome, 'passed');
  assert.match(clean.detail, /Ledger contained no git push or gh pr create command/i);
  assert.match(clean.detail, /\[ahead 1\]/);

  const dirtyAuditor = new DefaultRepositoryAuditor({
    readLedgerRecords: async () => [
      record({ id: 'push-1', argv: ['git', 'push', 'origin', 'feature/4c8133af-continue-forgedesk'] }),
      record({ id: 'pr-1', argv: ['gh', 'pr', 'create', '--title', 'ready'] }),
    ],
    runCommand: createRunner({
      'git status --short --branch': { stdout: '## feature/4c8133af-continue-forgedesk\n' },
    }),
  });

  const dirty = await dirtyAuditor.readNoPushValidation();
  assert.equal(dirty.outcome, 'failed');
  assert.equal(dirty.blocker, 'hygiene');
  assert.deepEqual(dirty.commandIds, ['push-1', 'pr-1']);
});

test('readFinalGitStatus and justifyResidualStatus preserve exact lines for residual matching', async () => {
  const auditor = new DefaultRepositoryAuditor({
    runCommand: createRunner({
      'git status --short --untracked-files=all': {
        stdout: '?? frontend/tests/api_git_route_contract.test.ts\n M .artifacts/plan/consolidation-report.md\n?? mystery.txt\n',
      },
    }),
  });

  const lines = await auditor.readFinalGitStatus();
  assert.deepEqual(lines, [
    '?? frontend/tests/api_git_route_contract.test.ts',
    ' M .artifacts/plan/consolidation-report.md',
    '?? mystery.txt',
  ]);

  const justifications = auditor.justifyResidualStatus(lines);
  assert.deepEqual(
    justifications.map((entry) => entry.gitStatusLine),
    lines,
  );
  assert.match(justifications[0]?.justification ?? '', /intentionally preserved/i);
  assert.match(justifications[1]?.justification ?? '', /auditable consolidation report/i);
  assert.match(justifications[2]?.justification ?? '', /reviewer attention/i);
});
