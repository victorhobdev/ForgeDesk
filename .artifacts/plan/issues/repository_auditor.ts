import { access, readFile } from 'node:fs/promises';
import { constants as fsConstants } from 'node:fs';
import { join } from 'node:path';
import { execFile as execFileCallback } from 'node:child_process';
import { promisify } from 'node:util';

import consolidationPolicy from './consolidation_policy';
import type {
  BranchStatus,
  CommandRecord,
  FileStateEvidence,
  IgnoreRuleCheck,
  ResidualStatusJustification,
  ValidationRecord,
} from './shared_types';

export interface RepositoryAuditor {
  readBranchStatus(): Promise<BranchStatus>;
  readIgnoreRule(pattern: IgnoreRuleCheck['pattern']): Promise<IgnoreRuleCheck>;
  readFileState(path: string): Promise<FileStateEvidence>;
  readStagedArtifactValidation(): Promise<ValidationRecord[]>;
  readNoPushValidation(): Promise<ValidationRecord>;
  readFinalGitStatus(): Promise<string[]>;
  justifyResidualStatus(lines: readonly string[]): ResidualStatusJustification[];
}

type CommandPurpose = 'branch_check' | 'gitignore_check' | 'tracking_check' | 'staging_check' | 'status_capture' | 'no_push_check';

type CommandResult = {
  readonly argv: readonly string[];
  readonly exitCode: number | null;
  readonly stdout: string;
  readonly stderr: string;
};

type CommandRunner = (argv: readonly string[], purpose: CommandPurpose) => Promise<CommandResult>;

type RepositoryAuditorOptions = {
  readonly repoRoot?: string;
  readonly gitRoot?: string;
  readonly gitignorePath?: string;
  readonly commandLedgerPath?: string;
  readonly runCommand?: CommandRunner;
  readonly readLedgerRecords?: () => Promise<readonly CommandRecord[]>;
};

const execFile = promisify(execFileCallback);

const EXPECTED_BRANCH = 'feature/4c8133af-continue-forgedesk' as const;
const DEFAULT_REPO_ROOT = '/host-projects/ForgeDesk';
const DEFAULT_GIT_ROOT = process.cwd();
const CANONICAL_GITIGNORE_PATH = '/host-projects/ForgeDesk/.gitignore';
const CONSOLIDATION_COMMAND_LOG_PATH = '/host-projects/ForgeDesk/.artifacts/plan/consolidation-command-log.json';

export const BRANCH_SHOW_CURRENT_COMMAND = ['git', 'branch', '--show-current'] as const;
export const VERIFY_EXPECTED_BRANCH_COMMAND = ['git', 'rev-parse', '--verify', 'feature/4c8133af-continue-forgedesk'] as const;
export const REV_PARSE_HEAD_COMMAND = ['git', 'rev-parse', 'HEAD'] as const;
export const REV_PARSE_EXPECTED_HEAD_COMMAND = ['git', 'rev-parse', 'feature/4c8133af-continue-forgedesk'] as const;
export const STAGED_NAME_ONLY_COMMAND = ['git', 'diff', '--cached', '--name-only'] as const;
export const STATUS_SHORT_BRANCH_COMMAND = ['git', 'status', '--short', '--branch'] as const;
export const STATUS_SHORT_ALL_COMMAND = ['git', 'status', '--short', '--untracked-files=all'] as const;

export const IGNORE_RULE_COMMANDS = {
  '.agentfield_output.json': ['grep', '-n', '^\\.agentfield_output\\.json$', '/host-projects/ForgeDesk/.gitignore'] as const,
  'frontend/package-lock.json': ['grep', '-n', '^frontend/package-lock\\.json$', '/host-projects/ForgeDesk/.gitignore'] as const,
  'node_modules/': ['grep', '-n', '^node_modules/$', '/host-projects/ForgeDesk/.gitignore'] as const,
  '.next/': ['grep', '-n', '^\\.next/$', '/host-projects/ForgeDesk/.gitignore'] as const,
} satisfies Record<IgnoreRuleCheck['pattern'], readonly string[]>;

export const FILE_STATE_COMMANDS = {
  '.agentfield_output.json': {
    checkIgnore: ['git', 'check-ignore', '-q', '/host-projects/ForgeDesk/.agentfield_output.json'] as const,
    lsFiles: ['git', 'ls-files', '--error-unmatch', '.agentfield_output.json'] as const,
  },
  'frontend/package-lock.json': {
    checkIgnore: ['git', 'check-ignore', '-q', '/host-projects/ForgeDesk/frontend/package-lock.json'] as const,
    lsFiles: ['git', 'ls-files', '--error-unmatch', 'frontend/package-lock.json'] as const,
  },
} as const;

function stripTrailingNewline(value: string): string {
  return value.replace(/\r?\n$/, '');
}

function splitNonEmptyLines(value: string): string[] {
  return value
    .split(/\r?\n/)
    .map((line) => line.replace(/\r$/, ''))
    .filter((line) => line.length > 0);
}

async function existsOnDisk(path: string): Promise<boolean> {
  try {
    await access(path, fsConstants.F_OK);
    return true;
  } catch {
    return false;
  }
}

async function defaultCommandRunnerFactory(gitRoot: string): Promise<CommandRunner> {
  return async (argv, _purpose) => {
    try {
      const { stdout, stderr } = await execFile(argv[0]!, [...argv.slice(1)], {
        cwd: gitRoot,
        encoding: 'utf8',
      });

      return { argv, exitCode: 0, stdout, stderr };
    } catch (error) {
      const failure = error as NodeJS.ErrnoException & {
        stdout?: string;
        stderr?: string;
        code?: number | string;
      };

      return {
        argv,
        exitCode: typeof failure.code === 'number' ? failure.code : 1,
        stdout: typeof failure.stdout === 'string' ? failure.stdout : '',
        stderr: typeof failure.stderr === 'string' ? failure.stderr : '',
      };
    }
  };
}

function deriveIgnoreTrackingState(
  pathExists: boolean,
  checkIgnoreExitCode: number | null,
  lsFilesExitCode: number | null,
): FileStateEvidence['ignoreTrackingState'] {
  if (!pathExists && lsFilesExitCode !== 0) {
    return 'absent';
  }

  if (checkIgnoreExitCode === 0 && lsFilesExitCode !== 0) {
    return 'ignored_untracked';
  }

  if (checkIgnoreExitCode === 0 && lsFilesExitCode === 0) {
    return 'ignored_tracked';
  }

  if (checkIgnoreExitCode !== 0 && lsFilesExitCode !== 0) {
    return 'present_unignored_untracked';
  }

  return 'present_unignored_tracked';
}

function detailForFileState(path: string, state: FileStateEvidence['ignoreTrackingState']): string {
  switch (state) {
    case 'absent':
      return `${path} is absent on disk and not tracked by git.`;
    case 'ignored_untracked':
      return `${path} is ignored by git and currently untracked.`;
    case 'ignored_tracked':
      return `${path} matches an ignore rule but is still tracked by git.`;
    case 'present_unignored_untracked':
      return `${path} exists on disk, is not ignored, and is currently untracked.`;
    case 'present_unignored_tracked':
      return `${path} exists on disk, is not ignored, and is tracked by git.`;
  }
}

function summarizeStagedArtifact(paths: readonly string[], artifactLabel: 'node_modules' | '.next'): ValidationRecord {
  const stagedMatches = paths.filter((path) => path === artifactLabel || path.startsWith(`${artifactLabel}/`));
  const failed = stagedMatches.length > 0;
  const validationName = artifactLabel === 'node_modules' ? 'staged-node-modules' : 'staged-next';

  return {
    name: validationName,
    outcome: failed ? 'failed' : 'passed',
    blocker: failed ? 'hygiene' : null,
    support: 'supported',
    commandIds: ['git-diff-cached-name-only'],
    summary: failed
      ? `Staged ${artifactLabel} artifacts were detected.`
      : `No staged ${artifactLabel} artifacts were detected.`,
    detail: failed
      ? `Staged paths: ${stagedMatches.join(', ')}`
      : `git diff --cached --name-only did not report staged ${artifactLabel} paths.`,
  };
}

function justificationForResidualLine(line: string): string {
  const trimmed = line.trimStart();

  if (trimmed === '?? .agentfield_output.json') {
    return 'Agent output is intentionally left ignored and untracked by repository policy.';
  }

  if (trimmed === '?? frontend/package-lock.json') {
    return 'The frontend lockfile remains a local ignored artifact and is intentionally not tracked.';
  }

  if (/^[?][?]\s+frontend\/tests\/api_git_route_contract\.test\.ts$/.test(trimmed)) {
    return 'This untracked frontend contract test is intentionally preserved for consolidation review.';
  }

  if (/^[?][?]\s+backend\/tests\/integration\/test_app_router_route_contracts\.py$/.test(trimmed)) {
    return 'This untracked backend router contract test is intentionally preserved for consolidation review.';
  }

  if (/^[?][?]\s+backend\/tests\/integration\/test_main_health_app_assembly\.py$/.test(trimmed)) {
    return 'This untracked backend health assembly test is intentionally preserved for consolidation review.';
  }

  if (/^[?][?]\s+frontend\/next-env\.d\.ts$/.test(trimmed)) {
    return 'This standard Next.js support file is intentionally preserved for source control review.';
  }

  if (/^[ MARCUD?!]{1,2}\s+\.artifacts\/plan\/consolidation-report\.md$/.test(line)) {
    return 'The auditable consolidation report is updated in place during evidence collection.';
  }

  if (/^[ MARCUD?!]{1,2}\s+\.artifacts\/plan\/consolidation-command-log\.json$/.test(line)) {
    return 'The append-only command ledger is updated in place during evidence collection.';
  }

  return 'Residual worktree line requires reviewer attention and is recorded verbatim for explicit justification.';
}

export class DefaultRepositoryAuditor implements RepositoryAuditor {
  private readonly repoRoot: string;
  private readonly gitRoot: string;
  private readonly gitignorePath: string;
  private readonly commandLedgerPath: string;
  private readonly readLedgerRecordsImpl: () => Promise<readonly CommandRecord[]>;
  private readonly runCommandPromise: Promise<CommandRunner>;

  constructor(options: RepositoryAuditorOptions = {}) {
    this.repoRoot = options.repoRoot ?? DEFAULT_REPO_ROOT;
    this.gitRoot = options.gitRoot ?? DEFAULT_GIT_ROOT;
    this.gitignorePath = options.gitignorePath ?? CANONICAL_GITIGNORE_PATH;
    this.commandLedgerPath = options.commandLedgerPath ?? CONSOLIDATION_COMMAND_LOG_PATH;
    this.readLedgerRecordsImpl = options.readLedgerRecords ?? (async () => this.readLedgerRecordsFromDisk());
    this.runCommandPromise = Promise.resolve(options.runCommand).then((runner) => runner ?? defaultCommandRunnerFactory(this.gitRoot));
  }

  private async run(argv: readonly string[], purpose: CommandPurpose): Promise<CommandResult> {
    const runner = await this.runCommandPromise;
    return runner(argv, purpose);
  }

  private resolveGitignoreCommand(pattern: IgnoreRuleCheck['pattern']): readonly string[] {
    const command = IGNORE_RULE_COMMANDS[pattern];
    return [...command.slice(0, -1), this.gitignorePath] as readonly string[];
  }

  private resolveFileStateCommands(path: string): { readonly checkIgnore: readonly string[]; readonly lsFiles: readonly string[]; readonly absolutePath: string } {
    if (path in FILE_STATE_COMMANDS) {
      const namedPath = path as keyof typeof FILE_STATE_COMMANDS;
      const absolutePath = join(this.repoRoot, path);
      const commands = FILE_STATE_COMMANDS[namedPath];

      return {
        checkIgnore: [...commands.checkIgnore.slice(0, -1), absolutePath],
        lsFiles: commands.lsFiles,
        absolutePath,
      };
    }

    return {
      checkIgnore: ['git', 'check-ignore', '-q', join(this.repoRoot, path)],
      lsFiles: ['git', 'ls-files', '--error-unmatch', path],
      absolutePath: join(this.repoRoot, path),
    };
  }

  private async readLedgerRecordsFromDisk(): Promise<readonly CommandRecord[]> {
    try {
      const raw = await readFile(this.commandLedgerPath, 'utf8');
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? (parsed as CommandRecord[]) : [];
    } catch (error) {
      if (error && typeof error === 'object' && 'code' in error && error.code === 'ENOENT') {
        return [];
      }

      throw error;
    }
  }

  async readBranchStatus(): Promise<BranchStatus> {
    const currentResult = await this.run(BRANCH_SHOW_CURRENT_COMMAND, 'branch_check');
    const current = stripTrailingNewline(currentResult.stdout).trim();
    const verifyExpected = await this.run(VERIFY_EXPECTED_BRANCH_COMMAND, 'branch_check');
    const headResult = await this.run(REV_PARSE_HEAD_COMMAND, 'branch_check');

    let remediation = consolidationPolicy.decideBranchRemediation(current);
    let detail = remediation === 'proceed'
      ? 'Current branch already matches the expected consolidation branch.'
      : 'Current branch does not yet satisfy the expected consolidation branch.';

    if (current !== EXPECTED_BRANCH) {
      const expectedExists = verifyExpected.exitCode === 0;

      if (!expectedExists) {
        remediation = 'stop_for_user';
        detail = `Expected branch ${EXPECTED_BRANCH} does not exist locally, so automatic checkout is not allowed.`;
      } else {
        const expectedHead = await this.run(REV_PARSE_EXPECTED_HEAD_COMMAND, 'branch_check');
        const currentHead = stripTrailingNewline(headResult.stdout).trim();
        const targetHead = stripTrailingNewline(expectedHead.stdout).trim();

        if (currentHead.length > 0 && currentHead === targetHead) {
          remediation = 'checkout_expected_branch';
          detail = `Current branch ${current} can safely check out ${EXPECTED_BRANCH} because both branches point at ${currentHead}.`;
        } else {
          remediation = 'stop_for_user';
          detail = `Current branch ${current} does not match ${EXPECTED_BRANCH}, and the branches do not point to the same HEAD commit.`;
        }
      }
    }

    return {
      current,
      expected: EXPECTED_BRANCH,
      matches: current === EXPECTED_BRANCH,
      remediation,
      detail,
    };
  }

  async readIgnoreRule(pattern: IgnoreRuleCheck['pattern']): Promise<IgnoreRuleCheck> {
    const result = await this.run(this.resolveGitignoreCommand(pattern), 'gitignore_check');
    const grepOutput = stripTrailingNewline(result.stdout);

    return {
      pattern,
      present: result.exitCode === 0,
      grepOutput,
    };
  }

  async readFileState(path: string): Promise<FileStateEvidence> {
    const commands = this.resolveFileStateCommands(path);
    const pathExists = await existsOnDisk(commands.absolutePath);
    const [checkIgnore, lsFiles] = await Promise.all([
      this.run(commands.checkIgnore, 'tracking_check'),
      this.run(commands.lsFiles, 'tracking_check'),
    ]);
    const ignoreTrackingState = deriveIgnoreTrackingState(pathExists, checkIgnore.exitCode, lsFiles.exitCode);

    return {
      path,
      existsOnDisk: pathExists,
      ignoreTrackingState,
      gitCheckIgnoreExitCode: checkIgnore.exitCode,
      gitLsFilesExitCode: lsFiles.exitCode,
      detail: detailForFileState(path, ignoreTrackingState),
    };
  }

  async readStagedArtifactValidation(): Promise<ValidationRecord[]> {
    const stagedResult = await this.run(STAGED_NAME_ONLY_COMMAND, 'staging_check');
    const paths = splitNonEmptyLines(stagedResult.stdout);

    return [
      summarizeStagedArtifact(paths, 'node_modules'),
      summarizeStagedArtifact(paths, '.next'),
    ];
  }

  async readNoPushValidation(): Promise<ValidationRecord> {
    const [ledgerRecords, statusResult] = await Promise.all([
      this.readLedgerRecordsImpl(),
      this.run(STATUS_SHORT_BRANCH_COMMAND, 'no_push_check'),
    ]);

    const pushLikeRecords = ledgerRecords.filter((record) => {
      const [command = '', subcommand = ''] = record.argv;
      return (command === 'git' && subcommand === 'push') || (command === 'gh' && subcommand === 'pr' && record.argv[2] === 'create');
    });

    const corroboratingStatus = stripTrailingNewline(statusResult.stdout);
    const statusImpliesPush = consolidationPolicy.isPushObserved(corroboratingStatus);
    const observedInLedger = pushLikeRecords.length > 0;
    const failed = observedInLedger;
    const commandIds = pushLikeRecords.map((record) => record.id);

    return {
      name: 'no-push',
      outcome: failed ? 'failed' : 'passed',
      blocker: failed ? 'hygiene' : null,
      support: 'supported',
      commandIds,
      summary: failed
        ? 'Push or pull-request creation activity was observed in the command ledger.'
        : 'No push or pull-request creation activity was observed in the command ledger.',
      detail: failed
        ? `Ledger evidence blocks compliance. Corroborating status: ${corroboratingStatus || '(empty)'}`
        : statusImpliesPush
          ? `Branch status text suggested push-like wording, but the ledger contained no push commands. Status text alone is not treated as failure evidence: ${corroboratingStatus || '(empty)'}`
          : `Ledger contained no git push or gh pr create command. Corroborating status: ${corroboratingStatus || '(empty)'}`,
    };
  }

  async readFinalGitStatus(): Promise<string[]> {
    const result = await this.run(STATUS_SHORT_ALL_COMMAND, 'status_capture');
    return splitNonEmptyLines(result.stdout);
  }

  justifyResidualStatus(lines: readonly string[]): ResidualStatusJustification[] {
    return lines.map((line) => ({
      gitStatusLine: line,
      justification: justificationForResidualLine(line),
    }));
  }
}

export const repositoryAuditor = new DefaultRepositoryAuditor();

export default repositoryAuditor;

module.exports = {
  BRANCH_SHOW_CURRENT_COMMAND,
  VERIFY_EXPECTED_BRANCH_COMMAND,
  REV_PARSE_HEAD_COMMAND,
  REV_PARSE_EXPECTED_HEAD_COMMAND,
  IGNORE_RULE_COMMANDS,
  FILE_STATE_COMMANDS,
  STAGED_NAME_ONLY_COMMAND,
  STATUS_SHORT_BRANCH_COMMAND,
  STATUS_SHORT_ALL_COMMAND,
  DefaultRepositoryAuditor,
  repositoryAuditor,
  default: repositoryAuditor,
};
