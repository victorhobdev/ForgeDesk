const assert = require('node:assert/strict');
const os = require('node:os');
const path = require('node:path');
const { mkdtemp, mkdir, readFile, writeFile } = require('node:fs/promises');
const testModule = require('node:test');

const test = testModule.default ?? testModule.test;
const repositoryAuditorSourcePath = require.resolve('./repository_auditor.ts');
const { DefaultRepositoryAuditor } = require('./repository_auditor.ts');

async function readSource() {
  return readFile(repositoryAuditorSourcePath, 'utf8');
}

test('repository auditor exports the architecture-defined interface and owned command literals', async () => {
  const source = await readSource();

  assert.match(source, /export interface RepositoryAuditor\s*\{/);
  assert.match(source, /readBranchStatus\(\): Promise<BranchStatus>;/);
  assert.match(source, /readIgnoreRule\(pattern: IgnoreRuleCheck\['pattern'\]\): Promise<IgnoreRuleCheck>;/);
  assert.match(source, /readFileState\(path: string\): Promise<FileStateEvidence>;/);
  assert.match(source, /readStagedArtifactValidation\(\): Promise<ValidationRecord\[]>;/);
  assert.match(source, /readNoPushValidation\(\): Promise<ValidationRecord>;/);
  assert.match(source, /readFinalGitStatus\(\): Promise<string\[]>;/);
  assert.match(source, /justifyResidualStatus\(lines: readonly string\[]\): ResidualStatusJustification\[];/);

  assert.match(source, /\['git', 'branch', '--show-current'\]/);
  assert.match(source, /\['git', 'rev-parse', '--verify', 'feature\/4c8133af-continue-forgedesk'\]/);
  assert.match(source, /\['git', 'rev-parse', 'HEAD'\]/);
  assert.match(source, /\['git', 'rev-parse', 'feature\/4c8133af-continue-forgedesk'\]/);
  assert.match(source, /\['git', 'diff', '--cached', '--name-only'\]/);
  assert.match(source, /\['git', 'status', '--short', '--branch'\]/);
  assert.match(source, /\['git', 'status', '--short', '--untracked-files=all'\]/);
});

test('branch status logic distinguishes exact match, safe checkout, and stop-for-user using branch existence and HEAD evidence', async () => {
  const source = await readSource();

  assert.match(source, /const expectedExists = verifyExpected\.exitCode === 0;/);
  assert.match(source, /if \(!expectedExists\) \{[\s\S]*?remediation = 'stop_for_user';/);
  assert.match(source, /const expectedHead = await this\.run\(REV_PARSE_EXPECTED_HEAD_COMMAND, 'branch_check'\);/);
  assert.match(source, /const currentHead = stripTrailingNewline\(headResult\.stdout\)\.trim\(\);/);
  assert.match(source, /const targetHead = stripTrailingNewline\(expectedHead\.stdout\)\.trim\(\);/);
  assert.match(source, /if \(currentHead\.length > 0 && currentHead === targetHead\) \{[\s\S]*?remediation = 'checkout_expected_branch';/);
  assert.match(source, /remediation = 'stop_for_user';[\s\S]*?do not point to the same HEAD commit/);
  assert.match(source, /matches: current === EXPECTED_BRANCH/);
});

test('ignore rule checks cover every required repository hygiene pattern with structured grep evidence', async () => {
  const source = await readSource();

  assert.match(source, /'\.agentfield_output\.json': \['grep', '-n', '\^\\\\\.agentfield_output\\\\\.json\$', '\/host-projects\/ForgeDesk\/.gitignore'\]/);
  assert.match(source, /'frontend\/package-lock\.json': \['grep', '-n', '\^frontend\/package-lock\\\\\.json\$', '\/host-projects\/ForgeDesk\/.gitignore'\]/);
  assert.match(source, /'node_modules\/'\s*:\s*\['grep', '-n', '\^node_modules\/\$', '\/host-projects\/ForgeDesk\/.gitignore'\]/);
  assert.match(source, /'\.next\/'\s*:\s*\['grep', '-n', '\^\\\\\.next\/\$', '\/host-projects\/ForgeDesk\/.gitignore'\]/);
  assert.match(source, /return \{[\s\S]*?pattern,[\s\S]*?present: result\.exitCode === 0,[\s\S]*?grepOutput,/);
});

test('file-state derivation encodes all five tracked and ignored states for local artifacts', async () => {
  const source = await readSource();

  assert.match(source, /return 'absent';/);
  assert.match(source, /return 'ignored_untracked';/);
  assert.match(source, /return 'ignored_tracked';/);
  assert.match(source, /return 'present_unignored_untracked';/);
  assert.match(source, /return 'present_unignored_tracked';/);
  assert.match(source, /'\.agentfield_output\.json':[\s\S]*?checkIgnore: \['git', 'check-ignore', '-q', '\/host-projects\/ForgeDesk\/.agentfield_output\.json'\]/);
  assert.match(source, /'frontend\/package-lock\.json':[\s\S]*?checkIgnore: \['git', 'check-ignore', '-q', '\/host-projects\/ForgeDesk\/frontend\/package-lock\.json'\]/);
  assert.match(source, /const ignoreTrackingState = deriveIgnoreTrackingState\(pathExists, checkIgnore\.exitCode, lsFiles\.exitCode\);/);
});

test('staged artifact validation detects staged node_modules and next paths without repository mutation', async () => {
  const source = await readSource();

  assert.match(source, /const stagedResult = await this\.run\(STAGED_NAME_ONLY_COMMAND, 'staging_check'\);/);
  assert.match(source, /summarizeStagedArtifact\(paths, 'node_modules'\)/);
  assert.match(source, /summarizeStagedArtifact\(paths, '\.next'\)/);
  assert.match(source, /const stagedMatches = paths\.filter\(\(path\) => path === artifactLabel \|\| path\.startsWith\(`\$\{artifactLabel\}\/`\)\);/);
  assert.doesNotMatch(source, /git add|git rm|git checkout|git clean/);
});

test('no-push validation scans the ledger and does not rely only on branch status text', async () => {
  const source = await readSource();

  assert.match(source, /const \[ledgerRecords, statusResult\] = await Promise\.all\(/);
  assert.match(source, /return \(command === 'git' && subcommand === 'push'\) \|\| \(command === 'gh' && subcommand === 'pr' && record\.argv\[2\] === 'create'\);/);
  assert.match(source, /const statusImpliesPush = consolidationPolicy\.isPushObserved\(corroboratingStatus\);/);
  assert.match(source, /status text alone is not treated as failure evidence/i);
  assert.match(source, /Ledger contained no git push or gh pr create command/);
});

test('final status capture and residual justifications preserve exact lines for acceptance criterion 24 matching', async () => {
  const source = await readSource();

  assert.match(source, /const result = await this\.run\(STATUS_SHORT_ALL_COMMAND, 'status_capture'\);/);
  assert.match(source, /return splitNonEmptyLines\(result\.stdout\);/);
  assert.match(source, /gitStatusLine: line/);
  assert.match(source, /if \(trimmed === '\?\? \.agentfield_output\.json'\)/);
  assert.match(source, /if \(trimmed === '\?\? frontend\/package-lock\.json'\)/);
  assert.match(source, /if \(\/\^\[\?\]\[\?\]\\s\+frontend\\\/tests\\\/api_git_route_contract\\\.test\\\.ts\$\/\.test\(trimmed\)\)/);
  assert.match(source, /if \(\/\^\[ MARCUD\?!\]\{1,2\}\\s\+\\\.artifacts\\\/plan\\\/consolidation-report\\\.md\$\/\.test\(line\)\)/);
  assert.match(source, /Residual worktree line requires reviewer attention and is recorded verbatim for explicit justification\./);
});

test('readBranchStatus returns checkout_expected_branch only when expected branch exists at the same HEAD', async () => {
  const commands = [];
  const results = new Map([
    ['git branch --show-current', { exitCode: 0, stdout: 'feature/ede6af3b-continue-forgedesk\n', stderr: '' }],
    ['git rev-parse --verify feature/4c8133af-continue-forgedesk', { exitCode: 0, stdout: 'feature/4c8133af-continue-forgedesk\n', stderr: '' }],
    ['git rev-parse HEAD', { exitCode: 0, stdout: 'abc123\n', stderr: '' }],
    ['git rev-parse feature/4c8133af-continue-forgedesk', { exitCode: 0, stdout: 'abc123\n', stderr: '' }],
  ]);
  const auditor = new DefaultRepositoryAuditor({
    runCommand: async (argv, purpose) => {
      const key = argv.join(' ');
      commands.push({ key, purpose });
      const result = results.get(key);
      assert.ok(result, `Unexpected command: ${key}`);
      return { argv, ...result };
    },
  });

  const branchStatus = await auditor.readBranchStatus();

  assert.equal(branchStatus.matches, false);
  assert.equal(branchStatus.remediation, 'checkout_expected_branch');
  assert.match(branchStatus.detail, /can safely check out/);
  assert.deepEqual(commands.map(({ key }) => key), [
    'git branch --show-current',
    'git rev-parse --verify feature/4c8133af-continue-forgedesk',
    'git rev-parse HEAD',
    'git rev-parse feature/4c8133af-continue-forgedesk',
  ]);
});

test('readFileState distinguishes absent, ignored_untracked, and present_unignored_tracked states', async () => {
  const repoRoot = await mkdtemp(path.join(os.tmpdir(), 'repository-auditor-'));
  await mkdir(path.join(repoRoot, 'frontend'), { recursive: true });
  await writeFile(path.join(repoRoot, 'frontend', 'package-lock.json'), '{"lockfileVersion":3}\n', 'utf8');
  await writeFile(path.join(repoRoot, 'notes.txt'), 'remember me\n', 'utf8');

  const results = new Map([
    ['git check-ignore -q ' + path.join(repoRoot, '.agentfield_output.json'), { exitCode: 0, stdout: '', stderr: '' }],
    ['git ls-files --error-unmatch .agentfield_output.json', { exitCode: 1, stdout: '', stderr: '' }],
    ['git check-ignore -q ' + path.join(repoRoot, 'frontend/package-lock.json'), { exitCode: 1, stdout: '', stderr: '' }],
    ['git ls-files --error-unmatch frontend/package-lock.json', { exitCode: 0, stdout: 'frontend/package-lock.json\n', stderr: '' }],
    ['git check-ignore -q ' + path.join(repoRoot, 'notes.txt'), { exitCode: 1, stdout: '', stderr: '' }],
    ['git ls-files --error-unmatch notes.txt', { exitCode: 1, stdout: '', stderr: '' }],
  ]);
  const auditor = new DefaultRepositoryAuditor({
    repoRoot,
    runCommand: async (argv, purpose) => {
      assert.equal(purpose, 'tracking_check');
      const key = argv.join(' ');
      const result = results.get(key);
      assert.ok(result, `Unexpected command: ${key}`);
      return { argv, ...result };
    },
  });

  const [absentState, trackedState, untrackedState] = await Promise.all([
    auditor.readFileState('.agentfield_output.json'),
    auditor.readFileState('frontend/package-lock.json'),
    auditor.readFileState('notes.txt'),
  ]);

  assert.equal(absentState.ignoreTrackingState, 'absent');
  assert.equal(trackedState.ignoreTrackingState, 'present_unignored_tracked');
  assert.equal(untrackedState.ignoreTrackingState, 'present_unignored_untracked');
});

test('readNoPushValidation fails only on ledger push evidence and not ahead-status text alone', async () => {
  const auditor = new DefaultRepositoryAuditor({
    readLedgerRecords: async () => [],
    runCommand: async (argv, purpose) => {
      assert.deepEqual(argv, ['git', 'status', '--short', '--branch']);
      assert.equal(purpose, 'no_push_check');
      return { argv, exitCode: 0, stdout: '## feature/4c8133af-continue-forgedesk...origin/feature/4c8133af-continue-forgedesk [ahead 1]\n', stderr: '' };
    },
  });

  const validation = await auditor.readNoPushValidation();

  assert.equal(validation.outcome, 'passed');
  assert.match(validation.detail, /Ledger contained no git push or gh pr create command/i);
  assert.doesNotMatch(validation.detail, /Push or pull-request creation activity was observed/i);
});

test('justifyResidualStatus preserves exact lines and maps known justifications', () => {
  const auditor = new DefaultRepositoryAuditor();
  const lines = [
    '?? .agentfield_output.json',
    ' M .artifacts/plan/consolidation-report.md',
    '?? unexpected-file.txt',
  ];

  const justifications = auditor.justifyResidualStatus(lines);

  assert.deepEqual(
    justifications.map((entry) => entry.gitStatusLine),
    lines,
  );
  assert.match(justifications[0].justification, /intentionally left ignored and untracked/);
  assert.match(justifications[1].justification, /auditable consolidation report/i);
  assert.match(justifications[2].justification, /requires reviewer attention/);
});
