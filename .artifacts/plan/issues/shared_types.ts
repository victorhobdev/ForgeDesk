export type BranchRemediationAction = 'proceed' | 'checkout_expected_branch' | 'stop_for_user';

export type ValidationOutcome = 'passed' | 'failed' | 'blocked' | 'skipped';

export type BlockerKind = 'environment' | 'defect' | 'hygiene';

export type FileDisposition = 'commit' | 'keep_ignored' | 'remove_from_tracking' | 'discard_noise';

export type IgnoreTrackingState =
  | 'absent'
  | 'ignored_untracked'
  | 'ignored_tracked'
  | 'present_unignored_untracked'
  | 'present_unignored_tracked';

export type ValidationSupport = 'supported' | 'unsupported_environment';

export interface CommandSpec {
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
}

export interface CommandRecord {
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
}

export interface BranchStatus {
  current: string;
  expected: 'feature/4c8133af-continue-forgedesk';
  matches: boolean;
  remediation: BranchRemediationAction;
  detail: string;
}

export interface IgnoreRuleCheck {
  pattern: '.agentfield_output.json' | 'frontend/package-lock.json' | 'node_modules/' | '.next/';
  present: boolean;
  grepOutput: string;
}

export interface FileStateEvidence {
  path: string;
  existsOnDisk: boolean;
  ignoreTrackingState: IgnoreTrackingState;
  gitCheckIgnoreExitCode: number | null;
  gitLsFilesExitCode: number | null;
  detail: string;
}

export interface FileDispositionDecision {
  path: string;
  disposition: FileDisposition;
  rationale: string;
  requiredEvidence: readonly string[];
}

export interface ValidationRecord {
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
}

export interface ResidualStatusJustification {
  gitStatusLine: string;
  justification: string;
}

export interface ConsolidationReportData {
  branch: BranchStatus;
  fileDecisions: readonly FileDispositionDecision[];
  validations: readonly ValidationRecord[];
  residualStatus: readonly ResidualStatusJustification[];
  noForbiddenCommandsObserved: boolean;
  noPushObserved: boolean;
  mergeReady: boolean;
}
