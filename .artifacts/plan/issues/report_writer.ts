const fsPromises = require('node:fs/promises');
const path = require('node:path');

/** @typedef {import('./shared_types').ConsolidationReportData} ConsolidationReportData */
/** @typedef {import('./shared_types').ResidualStatusJustification} ResidualStatusJustification */
/** @typedef {import('./shared_types').ValidationRecord} ValidationRecord */

/*
export interface ReportWriter {
  write(report: ConsolidationReportData): Promise<void>;
}
*/

/** @typedef {{ write(report: ConsolidationReportData): Promise<void> }} ReportWriter */

const REQUIRED_ALWAYS_PASS = new Set([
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

const REQUIRED_SUPPORTED_PASS = new Set([
  'backend-pytest',
  'frontend-tests',
  'frontend-build',
  'postgres-migration',
  'postgres-schema',
]);

const CONSOLIDATION_REPORT_PATH = '/host-projects/ForgeDesk/.artifacts/plan/consolidation-report.md';

const SECTION_TITLES = [
  '# Consolidation Report',
  '## Branch',
  '## File Dispositions',
  '## Executed Validations',
  '## Blocked Validations',
  '## Defects',
  '## Hygiene Findings',
  '## Residual Worktree Status',
  '## No-Install Compliance',
  '## No-Push Compliance',
  '## Merge Ready',
];

/**
 * @param {readonly string[]} items
 * @param {string} emptyMessage
 * @returns {string[]}
 */
function formatList(items, emptyMessage) {
  if (items.length === 0) {
    return [`- ${emptyMessage}`];
  }

  return items.map((item) => `- ${item}`);
}

/**
 * @param {ValidationRecord} validation
 * @returns {string[]}
 */
function formatValidation(validation) {
  const blocker = validation.blocker ?? 'none';
  const commandIds = validation.commandIds.length > 0 ? validation.commandIds.join(', ') : 'none';

  return [
    `- ${validation.name}: ${validation.summary}`,
    `  - outcome: ${validation.outcome}`,
    `  - support: ${validation.support}`,
    `  - blocker: ${blocker}`,
    `  - command_ids: ${commandIds}`,
    `  - detail: ${validation.detail}`,
  ];
}

/**
 * @param {ResidualStatusJustification} entry
 * @returns {string[]}
 */
function formatResidualLine(entry) {
  return [`- ${entry.gitStatusLine}`, `  - justification: ${entry.justification}`];
}

/**
 * @param {string} markdown
 * @param {readonly ResidualStatusJustification[]} residualStatus
 * @returns {boolean}
 */
function reportContainsResidualStatusEntries(markdown, residualStatus) {
  if (!markdown.includes('## Residual Worktree Status')) {
    return false;
  }

  return residualStatus.every((entry) => markdown.includes(formatResidualLine(entry).join('\n')));
}

/**
 * @param {readonly ValidationRecord[]} validations
 * @param {(validation: ValidationRecord) => boolean} predicate
 * @param {string} emptyMessage
 * @returns {string[]}
 */
function filterValidations(validations, predicate, emptyMessage) {
  const filtered = validations.filter(predicate);

  if (filtered.length === 0) {
    return [`- ${emptyMessage}`];
  }

  return filtered.flatMap(formatValidation);
}

/**
 * @param {ConsolidationReportData} report
 * @returns {string[]}
 */
function formatFileDecision(report) {
  if (report.fileDecisions.length === 0) {
    return ['- No file disposition decisions were recorded.'];
  }

  return report.fileDecisions.flatMap((decision) => {
    const rationaleFromPolicy = explainFileDispositionFromPolicy(decision);

    return [
      `- ${decision.path}: ${decision.disposition}`,
      `  - rationale: ${decision.rationale}`,
      `  - policy_basis: ${rationaleFromPolicy}`,
      `  - required_evidence: ${decision.requiredEvidence.length > 0 ? decision.requiredEvidence.join(' | ') : 'none'}`,
    ];
  });
}

/**
 * @param {{ path: string, disposition: string, rationale: string }} decision
 * @returns {string}
 */
function explainFileDispositionFromPolicy(decision) {
  try {
    const policyModule = require('./consolidation_policy');
    const policy = policyModule.default ?? policyModule.consolidationPolicy;

    if (policy && typeof policy.explainFileDisposition === 'function') {
      return policy.explainFileDisposition({
        path: decision.path,
        existsOnDisk: decision.disposition !== 'discard_noise',
        ignoreTrackingState: 'present_unignored_untracked',
        gitCheckIgnoreExitCode: null,
        gitLsFilesExitCode: null,
        detail: decision.rationale,
      });
    }
  } catch {
    // Fall back to deterministic local wording when the dependency module is not loadable in lightweight test environments.
  }

  return decision.rationale;
}

/**
 * @param {readonly ValidationRecord[]} validations
 * @returns {boolean}
 */
function mergeReadyFromPolicy(validations) {
  try {
    const policyModule = require('./consolidation_policy');
    const policy = policyModule.default ?? policyModule.consolidationPolicy;

    if (policy && typeof policy.mergeReady === 'function') {
      return policy.mergeReady(validations);
    }
  } catch {
    // Fall back to the architecture-defined merge-ready rule when the dependency module is not loadable in lightweight test environments.
  }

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
}

/**
 * @param {ConsolidationReportData} report
 * @returns {string[]}
 */
function formatBranch(report) {
  return [
    `- current: ${report.branch.current}`,
    `- expected: ${report.branch.expected}`,
    `- matches: ${report.branch.matches}`,
    `- remediation: ${report.branch.remediation}`,
    `- detail: ${report.branch.detail}`,
  ];
}

/**
 * @param {readonly ResidualStatusJustification[]} residualStatus
 * @returns {string[]}
 */
function formatResidualStatus(residualStatus) {
  if (residualStatus.length === 0) {
    return ['- No residual worktree lines were present after final status capture.'];
  }

  return residualStatus.flatMap(formatResidualLine);
}

/**
 * @param {string} label
 * @param {boolean} observed
 * @param {string} successMessage
 * @param {string} failureMessage
 * @returns {string[]}
 */
function formatCompliance(label, observed, successMessage, failureMessage) {
  return [`- ${label}: ${observed}`, `- ${observed ? successMessage : failureMessage}`];
}

/**
 * @param {ConsolidationReportData} report
 * @returns {string}
 */
function buildReportMarkdown(report) {
  const computedMergeReady = mergeReadyFromPolicy(report.validations);
  const mergeConclusion = computedMergeReady
    ? 'Branch is merge-ready based on policy-evaluated structured evidence.'
    : 'Branch is not merge-ready based on policy-evaluated structured evidence.';
  const mergeReadyConsistency = report.mergeReady === computedMergeReady
    ? 'reported_merge_ready_matches_policy: true'
    : 'reported_merge_ready_matches_policy: false';

  const sections = [
    [SECTION_TITLES[0]],
    [SECTION_TITLES[1], ...formatBranch(report)],
    [SECTION_TITLES[2], ...formatFileDecision(report)],
    [SECTION_TITLES[3], ...filterValidations(report.validations, (validation) => validation.outcome !== 'blocked', 'No validations were executed.')],
    [SECTION_TITLES[4], ...filterValidations(report.validations, (validation) => validation.outcome === 'blocked', 'No validations were blocked by the environment.')],
    [SECTION_TITLES[5], ...filterValidations(report.validations, (validation) => validation.blocker === 'defect', 'No defect findings were recorded.')],
    [SECTION_TITLES[6], ...filterValidations(report.validations, (validation) => validation.blocker === 'hygiene', 'No hygiene findings were recorded.')],
    [SECTION_TITLES[7], ...formatResidualStatus(report.residualStatus)],
    [
      SECTION_TITLES[8],
      ...formatCompliance(
        'no_forbidden_commands_observed',
        report.noForbiddenCommandsObserved,
        'No forbidden install or dependency-management commands were observed.',
        'Forbidden command execution was observed and blocks compliance.',
      ),
    ],
    [
      SECTION_TITLES[9],
      ...formatCompliance(
        'no_push_observed',
        report.noPushObserved,
        'No push or pull-request creation command was observed.',
        'Push or pull-request creation activity was observed and blocks compliance.',
      ),
    ],
    [
      SECTION_TITLES[10],
        ...formatList(
          [
            `reported_merge_ready: ${report.mergeReady}`,
            `policy_merge_ready: ${computedMergeReady}`,
            mergeReadyConsistency,
            `conclusion: ${mergeConclusion}`,
          ],
          'Merge readiness was not evaluated.',
        ),
      ],
  ];

  return `${sections.map((section) => section.join('\n')).join('\n\n')}\n`;
}

class FixedPathReportWriter {
  async write(report) {
    await fsPromises.mkdir(path.dirname(CONSOLIDATION_REPORT_PATH), { recursive: true });
    await fsPromises.writeFile(CONSOLIDATION_REPORT_PATH, buildReportMarkdown(report), 'utf8');
  }
}

/** @type {ReportWriter} */
const reportWriter = new FixedPathReportWriter();

module.exports = {
  CONSOLIDATION_REPORT_PATH,
  FixedPathReportWriter,
  buildReportMarkdown,
  reportContainsResidualStatusEntries,
  reportWriter,
  ReportWriter: undefined,
  default: reportWriter,
};
