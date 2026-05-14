const assert = require('node:assert/strict');
const fs = require('node:fs');
const fsPromises = require('node:fs/promises');
const path = require('node:path');
const testModule = require('node:test');

const test = testModule.default ?? testModule.test;
const reportWriterModule = require('./report_writer');
const reportWriterSourcePath = require.resolve('./report_writer.ts');

/** @typedef {import('./shared_types').ConsolidationReportData} ConsolidationReportData */
/** @typedef {import('./shared_types').ValidationRecord} ValidationRecord */

const {
  buildReportMarkdown,
  CONSOLIDATION_REPORT_PATH,
  FixedPathReportWriter,
  reportContainsResidualStatusEntries,
} = reportWriterModule;

/**
 * @param {Partial<ValidationRecord> & Pick<ValidationRecord, 'name'>} overrides
 * @returns {ValidationRecord}
 */
function validation(overrides) {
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

/** @returns {ConsolidationReportData} */
function sampleReport() {
  return {
    branch: {
      current: 'feature/ede6af3b-continue-forgedesk',
      expected: 'feature/4c8133af-continue-forgedesk',
      matches: false,
      remediation: 'checkout_expected_branch',
      detail: 'Current branch can safely check out the expected branch name.',
    },
    fileDecisions: [
      {
        path: 'frontend/next-env.d.ts',
        disposition: 'commit',
        rationale: 'Standard Next.js support file should be preserved.',
        requiredEvidence: ['frontend build', 'source header check'],
      },
      {
        path: '.agentfield_output.json',
        disposition: 'keep_ignored',
        rationale: 'Agent output must stay ignored and untracked.',
        requiredEvidence: ['git check-ignore .agentfield_output.json'],
      },
    ],
    validations: [
      validation({
        name: 'branch-name',
        outcome: 'failed',
        blocker: 'hygiene',
        summary: 'Branch name does not yet match the expected merge branch.',
        detail: 'The current worktree branch still needs the architecture-approved checkout.',
      }),
      validation({ name: 'backend-router', summary: 'Backend router exposes all required health and git endpoints.' }),
      validation({ name: 'backend-pytest', summary: 'Backend pytest suite passed.' }),
      validation({
        name: 'frontend-tests',
        outcome: 'blocked',
        blocker: 'environment',
        support: 'unsupported_environment',
        summary: 'Frontend tests were blocked because node_modules is absent.',
        detail: 'The project forbids installing dependencies during consolidation.',
      }),
      validation({
        name: 'frontend-build',
        outcome: 'blocked',
        blocker: 'environment',
        support: 'unsupported_environment',
        summary: 'Frontend build was blocked because runtime packages are unavailable.',
      }),
      validation({
        name: 'postgres-schema',
        outcome: 'failed',
        blocker: 'defect',
        summary: 'Schema validation found a missing table.',
        detail: 'The reachable database is missing the executions table.',
      }),
      validation({ name: 'no-forbidden-commands', summary: 'No forbidden commands were executed.' }),
      validation({
        name: 'final-git-status',
        outcome: 'failed',
        blocker: 'hygiene',
        summary: 'Residual worktree lines remain and must be justified.',
        detail: 'Each git status line is listed with one explicit justification in the report.',
      }),
      validation({ name: 'no-push', summary: 'No push activity was observed.' }),
    ],
    residualStatus: [
      {
        gitStatusLine: '?? frontend/tests/api_git_route_contract.test.ts',
        justification: 'This untracked contract test is intentionally preserved for consolidation review.',
      },
      {
        gitStatusLine: ' M .artifacts/plan/consolidation-report.md',
        justification: 'The auditable report artifact is updated in place during consolidation.',
      },
    ],
    noForbiddenCommandsObserved: true,
    noPushObserved: true,
    mergeReady: false,
  };
}

test('buildReportMarkdown renders required sections in exact architecture order', () => {
  const markdown = buildReportMarkdown(sampleReport());
  const sectionOrder = [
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

  let previousIndex = -1;
  for (const section of sectionOrder) {
    const index = markdown.indexOf(section);
    assert.notEqual(index, -1, `missing section ${section}`);
    assert.ok(index > previousIndex, `${section} must appear after previous section`);
    previousIndex = index;
  }
});

test('buildReportMarkdown includes required evidence sections from structured input', () => {
  const markdown = buildReportMarkdown(sampleReport());

  assert.match(markdown, /current: feature\/ede6af3b-continue-forgedesk/);
  assert.match(markdown, /frontend\/next-env\.d\.ts: commit/);
  assert.match(markdown, /Backend router exposes all required health and git endpoints/);
  assert.match(markdown, /Frontend tests were blocked because node_modules is absent/);
  assert.match(markdown, /Schema validation found a missing table/);
  assert.match(markdown, /Residual worktree lines remain and must be justified/);
  assert.match(markdown, /no_forbidden_commands_observed: true/);
  assert.match(markdown, /no_push_observed: true/);
  assert.match(markdown, /reported_merge_ready: false/);
  assert.match(markdown, /policy_merge_ready: false/);
   assert.match(markdown, /reported_merge_ready_matches_policy: true/);
   assert.match(markdown, /Branch is not merge-ready based on policy-evaluated structured evidence/);
});

test('report_writer source exports the architecture-defined ReportWriter interface', () => {
  const source = fs.readFileSync(reportWriterSourcePath, 'utf8');

  assert.match(source, /export interface ReportWriter\s*\{\s*write\(report: ConsolidationReportData\): Promise<void>;\s*\}/s);
});

test('buildReportMarkdown conclusion follows policy merge gate even when reported mergeReady disagrees', () => {
  const report = sampleReport();
  report.mergeReady = true;

  const markdown = buildReportMarkdown(report);

  assert.match(markdown, /reported_merge_ready: true/);
  assert.match(markdown, /policy_merge_ready: false/);
  assert.match(markdown, /reported_merge_ready_matches_policy: false/);
  assert.match(markdown, /conclusion: Branch is not merge-ready based on policy-evaluated structured evidence\./);
  assert.doesNotMatch(markdown, /conclusion: Branch is merge-ready based on policy-evaluated structured evidence\./);
});

test('buildReportMarkdown renders each residual git status line verbatim with one justification line', () => {
  const markdown = buildReportMarkdown(sampleReport());

  assert.match(markdown, /- \?\? frontend\/tests\/api_git_route_contract\.test\.ts\n  - justification: This untracked contract test is intentionally preserved for consolidation review\./);
  assert.match(markdown, /-  M \.artifacts\/plan\/consolidation-report\.md\n  - justification: The auditable report artifact is updated in place during consolidation\./);
});

test('reportContainsResidualStatusEntries requires verbatim residual lines including frontend next-env preservation', () => {
  const report = sampleReport();
  report.residualStatus = [
    {
      gitStatusLine: '?? frontend/next-env.d.ts',
      justification: 'This standard Next.js support file is intentionally preserved for source control review.',
    },
  ];

  const markdown = buildReportMarkdown(report);

  assert.equal(reportContainsResidualStatusEntries(markdown, report.residualStatus), true);
  assert.equal(
    reportContainsResidualStatusEntries(markdown.replace('?? frontend/next-env.d.ts', '?? frontend/next-env.ts'), report.residualStatus),
    false,
  );
  assert.equal(
    reportContainsResidualStatusEntries(markdown.replace('source control review.', 'source control check.'), report.residualStatus),
    false,
  );
});

test('FixedPathReportWriter writes the report to the fixed on-disk artifact path', async () => {
  const writer = new FixedPathReportWriter();
  const report = sampleReport();
  const reportDirectory = path.dirname(CONSOLIDATION_REPORT_PATH);
  const backupPath = `${CONSOLIDATION_REPORT_PATH}.report-writer-test-backup`;
  const hadOriginal = fs.existsSync(CONSOLIDATION_REPORT_PATH);

  await fsPromises.mkdir(reportDirectory, { recursive: true });

  if (hadOriginal) {
    await fsPromises.writeFile(backupPath, fs.readFileSync(CONSOLIDATION_REPORT_PATH, 'utf8'), 'utf8');
  }

  try {
    await writer.write(report);

    const written = fs.readFileSync(CONSOLIDATION_REPORT_PATH, 'utf8');
    assert.equal(written, buildReportMarkdown(report));
  } finally {
    if (hadOriginal) {
      await fsPromises.writeFile(CONSOLIDATION_REPORT_PATH, fs.readFileSync(backupPath, 'utf8'), 'utf8');
      await fsPromises.rm(backupPath, { force: true });
    } else {
      await fsPromises.rm(CONSOLIDATION_REPORT_PATH, { force: true });
    }
  }
});
