import type {
  BlockerKind,
  BranchRemediationAction,
  FileDisposition,
  FileStateEvidence,
  ValidationRecord,
} from './shared_types';

export interface ConsolidationPolicy {
  readonly forbiddenCommandPatterns: readonly RegExp[];
  decideBranchRemediation(currentBranch: string): BranchRemediationAction;
  classifyBlockerFromCommandFailure(command: readonly string[], stderr: string, stdout: string): BlockerKind;
  decideFileDisposition(file: FileStateEvidence): FileDisposition;
  explainFileDisposition(file: FileStateEvidence): string;
  isPushObserved(statusBranchOutput: string): boolean;
  isCommandForbidden(command: readonly string[]): boolean;
  mergeReady(validations: readonly ValidationRecord[]): boolean;
}

const EXPECTED_BRANCH = 'feature/4c8133af-continue-forgedesk';
const SAFE_CHECKOUT_BRANCH = 'feature/ede6af3b-continue-forgedesk';

const FRONTEND_ENVIRONMENT_COMMAND_HINTS = [/tsx/i, /next/i, /npm/i, /frontend/i];
const ASSERTION_FAILURE_HINTS = [
  /assert/i,
  /expect\(/i,
  /AssertionError/i,
  /failed/i,
  /FAIL\s/i,
  /failing/i,
  /Traceback/i,
  /E\s+AssertionError/i,
];

const HYGIENE_HINTS = [
  /branch mismatch/i,
  /required \.gitignore/i,
  /ignored artifacts? (?:are )?tracked/i,
  /tracked ignored/i,
  /staged ignored artifacts?/i,
  /staged .*node_modules/i,
  /staged .*\.next/i,
  /forbidden command/i,
  /residual worktree/i,
];

const NEXT_ENV_STANDARD_HEADER = '/// <reference types="next" />';

const REQUIRED_ALWAYS_PASS = new Set<ValidationRecord['name']>([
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
]);

const REQUIRED_SUPPORTED_PASS = new Set<ValidationRecord['name']>([
  'backend-pytest',
  'frontend-tests',
  'frontend-build',
  'postgres-migration',
  'postgres-schema',
]);

function normalizeText(stderr: string, stdout: string): string {
  return `${stderr}\n${stdout}`.toLowerCase();
}

function commandText(command: readonly string[]): string {
  return command.join(' ');
}

function detailText(file: FileStateEvidence): string {
  return file.detail.toLowerCase();
}

function nextEnvHasStandardHeader(file: FileStateEvidence): boolean {
  if (!file.existsOnDisk) {
    return false;
  }

  const [firstLine = ''] = file.detail.split(/\r?\n/, 1);
  return firstLine === NEXT_ENV_STANDARD_HEADER;
}

function detailIndicatesPassingValidation(file: FileStateEvidence, validationName: 'backend pytest' | 'frontend tests'): boolean {
  const detail = detailText(file);
  return detail.includes(`${validationName} pass`) || detail.includes(`${validationName} passed`);
}

function detailIndicatesEnvironmentBlock(file: FileStateEvidence, validationName: 'frontend tests' | 'backend pytest'): boolean {
  const detail = detailText(file);
  return detail.includes(`${validationName} blocked`) || detail.includes('blocked/environment');
}

export const consolidationPolicy: ConsolidationPolicy = {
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

  decideBranchRemediation(currentBranch: string): BranchRemediationAction {
    if (currentBranch === EXPECTED_BRANCH) {
      return 'proceed';
    }

    if (currentBranch === SAFE_CHECKOUT_BRANCH) {
      return 'checkout_expected_branch';
    }

    return 'stop_for_user';
  },

  classifyBlockerFromCommandFailure(command: readonly string[], stderr: string, stdout: string): BlockerKind {
    const text = normalizeText(stderr, stdout);
    const joinedCommand = commandText(command).toLowerCase();

    if (HYGIENE_HINTS.some((pattern) => pattern.test(text))) {
      return 'hygiene';
    }

    if (
      text.includes('command not found') ||
      text.includes('no module named pytest') ||
      text.includes('database_url') && (text.includes('missing') || text.includes('empty')) ||
      text.includes('connection refused') ||
      text.includes('could not connect') ||
      text.includes('could-not-connect') ||
      text.includes('name resolution') ||
      text.includes('name-resolution') ||
      text.includes('temporary failure in name resolution') ||
      (text.includes('cannot find module') && FRONTEND_ENVIRONMENT_COMMAND_HINTS.some((pattern) => pattern.test(joinedCommand))) ||
      (text.includes('module not found') && FRONTEND_ENVIRONMENT_COMMAND_HINTS.some((pattern) => pattern.test(joinedCommand))) ||
      text.includes('frontend/node_modules absent') ||
      text.includes('node_modules absent')
    ) {
      return 'environment';
    }

    if (
      text.includes('missing required paths') ||
      text.includes('router path') ||
      text.includes('migration mismatch') ||
      text.includes('schema mismatch') ||
      text.includes('missing table') ||
      ASSERTION_FAILURE_HINTS.some((pattern) => pattern.test(stderr) || pattern.test(stdout))
    ) {
      return 'defect';
    }

    return 'defect';
  },

  decideFileDisposition(file: FileStateEvidence): FileDisposition {
    switch (file.path) {
      case '.agentfield_output.json':
      case 'frontend/package-lock.json':
        if (file.ignoreTrackingState === 'ignored_untracked' || file.ignoreTrackingState === 'absent') {
          return 'keep_ignored';
        }

        return 'remove_from_tracking';

      case 'frontend/next-env.d.ts':
        if (!file.existsOnDisk) {
          return 'discard_noise';
        }

        return nextEnvHasStandardHeader(file) ? 'commit' : 'discard_noise';

      case 'backend/tests/integration/test_app_router_route_contracts.py':
      case 'backend/tests/integration/test_main_health_app_assembly.py':
        if (!file.existsOnDisk) {
          return 'discard_noise';
        }

        return detailIndicatesPassingValidation(file, 'backend pytest') ? 'commit' : 'discard_noise';

      case 'backend/tests/integration/test_bootstrap_editable_install_contracts.py':
        return 'discard_noise';

      case 'frontend/tests/api_git_route_contract.test.ts':
        if (!file.existsOnDisk) {
          return 'discard_noise';
        }

        if (detailIndicatesPassingValidation(file, 'frontend tests')) {
          return 'commit';
        }

        if (detailIndicatesEnvironmentBlock(file, 'frontend tests')) {
          return 'commit';
        }

        if (detailText(file).includes('exact equivalence with tracked coverage')) {
          return 'discard_noise';
        }

        return 'commit';

      default:
        return file.existsOnDisk ? 'commit' : 'discard_noise';
    }
  },

  explainFileDisposition(file: FileStateEvidence): string {
    const disposition = this.decideFileDisposition(file);

    switch (file.path) {
      case '.agentfield_output.json':
        return disposition === 'keep_ignored'
          ? 'Agent output is a local artifact and should remain ignored and untracked.'
          : 'Agent output must not remain tracked because repository policy ignores it.';
      case 'frontend/package-lock.json':
        return disposition === 'keep_ignored'
          ? 'Frontend lockfile is intentionally ignored and should stay untracked.'
          : 'Frontend lockfile must be removed from tracking because repository policy ignores it.';
      case 'frontend/next-env.d.ts':
        return disposition === 'commit'
          ? 'Standard Next.js type reference file belongs in source control for this frontend.'
          : 'Nonstandard or missing next-env support file should not be preserved as a consolidation artifact.';
      case 'backend/tests/integration/test_app_router_route_contracts.py':
        return disposition === 'commit'
          ? 'This integration test adds distinct app-router contract coverage and should be preserved.'
          : 'Without passing backend validation evidence, this candidate integration test is treated as noise.';
      case 'backend/tests/integration/test_main_health_app_assembly.py':
        return disposition === 'commit'
          ? 'This integration test preserves distinct main-app health assembly coverage.'
          : 'Without passing backend validation evidence, this candidate health assembly test is treated as noise.';
      case 'backend/tests/integration/test_bootstrap_editable_install_contracts.py':
        return 'This candidate test duplicates tracked bootstrap smoke coverage and should be discarded.';
      case 'frontend/tests/api_git_route_contract.test.ts':
        return disposition === 'commit'
          ? 'Frontend git route contract coverage is distinct and should be preserved when present.'
          : 'This frontend contract test should only be discarded when exact tracked equivalence is proven.';
      default:
        return disposition === 'commit'
          ? 'Present source artifact should be preserved.'
          : 'Absent or unsupported artifact should be discarded.';
    }
  },

  isPushObserved(statusBranchOutput: string): boolean {
    const text = statusBranchOutput.toLowerCase();

    if (text.includes('git push') || text.includes('gh pr create') || text.includes('pushed to')) {
      return true;
    }

    return false;
  },

  isCommandForbidden(command: readonly string[]): boolean {
    const joined = commandText(command);
    return this.forbiddenCommandPatterns.some((pattern) => pattern.test(joined));
  },

  mergeReady(validations: readonly ValidationRecord[]): boolean {
    const byName = new Map(validations.map((validation) => [validation.name, validation]));

    for (const name of REQUIRED_ALWAYS_PASS) {
      const validation = byName.get(name);
      if (!validation || validation.outcome !== 'passed') {
        return false;
      }
    }

    for (const name of REQUIRED_SUPPORTED_PASS) {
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

export default consolidationPolicy;
