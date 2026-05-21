const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');

const appRoot = path.join(__dirname, '..');

function read(relativePath) {
  return fs.readFileSync(path.join(appRoot, relativePath), 'utf8');
}

test('home UI renders project shell and task core surface', () => {
  const page = read('src/app/page.tsx');
  const taskPanel = read('src/components/task-core-panel.tsx');

  assert.match(page, /ProjectPanel/);
  assert.match(page, /TaskCorePanel/);
  assert.match(taskPanel, /Runtime Alpha e delivery local governado/);
  assert.match(taskPanel, /Create task/);
  assert.match(taskPanel, /Qualify Task/);
  assert.match(taskPanel, /Briefing/);
  assert.match(taskPanel, /Edit briefing/);
  assert.match(taskPanel, /Validate Briefing/);
  assert.match(taskPanel, /Task Blocks/);
  assert.match(taskPanel, /planning artifacts only/);
  assert.match(taskPanel, /Save planning block/);
  assert.match(taskPanel, /Validate Decomposition/);
  assert.match(taskPanel, /disabled=\{!canPlanBlocks \|\| isSubmitting\}/);
  assert.match(taskPanel, /Coordination Strategy/);
  assert.match(taskPanel, /Planning artifact only/);
  assert.match(taskPanel, /This does not execute agents/);
  assert.match(taskPanel, /Save strategy plan/);
  assert.match(taskPanel, /Validate Strategy/);
  assert.match(taskPanel, /canPlanStrategy/);
  assert.match(taskPanel, /Gate Decisions/);
  assert.match(taskPanel, /gateDecision\.evidence/);
  assert.match(taskPanel, /Task Context/);
  assert.match(taskPanel, /Context Readiness/);
  assert.match(taskPanel, /Readiness is a read-only signal/);
  assert.match(taskPanel, /Execution readiness: candidate/);
  assert.match(taskPanel, /Execution readiness: policy clearance/);
  assert.match(taskPanel, /Active Gates/);
  assert.match(taskPanel, /Superseded gates/);
  assert.match(taskPanel, /Task Events/);
  assert.match(taskPanel, /Governed Delivery/);
  assert.match(taskPanel, /Remote actions/);
  assert.match(taskPanel, /Command surface allowed/);
  assert.match(taskPanel, /Release surface allowed/);
  assert.match(taskPanel, /Counts by kind/);
  assert.match(taskPanel, /Guided Delivery Flow/);
  assert.match(taskPanel, /Current stage/);
  assert.match(taskPanel, /Next step/);
  assert.match(taskPanel, /Autonomous agent provider/);
  assert.match(taskPanel, /Provider dry-run/);
  assert.match(taskPanel, /Provider edits applied/);
  assert.match(taskPanel, /Blockers/);
  assert.match(taskPanel, /Warnings/);
  assert.match(taskPanel, /PR URL/);
  assert.match(taskPanel, /Remote reviews/);
  assert.match(taskPanel, /Remote checks/);
  assert.match(taskPanel, /Blocked actions/);
  assert.match(taskPanel, /Refresh guided flow/);
  assert.match(taskPanel, /source_type/);
  assert.match(taskPanel, /source_name/);
  assert.match(taskPanel, /context_snapshot_hash/);
  assert.match(taskPanel, /superseded_reason/);
});

test('main frontend flow does not expose removed runtime entrypoints', () => {
  const flowFiles = [
    read('src/app/page.tsx'),
    read('src/components/task-core-panel.tsx'),
    read('src/lib/api.ts'),
    read('src/lib/types.ts'),
  ].join('\n');

  for (const removedTerm of [
    'ChatPanel',
    'AskPanel',
    'GitPanel',
    'BuildPanel',
    'safe_run',
    'SWE',
    '/executions',
    '/ask',
    '/git',
    '/chats',
    '/messages',
  ]) {
    assert.equal(flowFiles.includes(removedTerm), false, `${removedTerm} should not appear in active task core UI/API`);
  }

  assert.match(flowFiles, /const manualGates: GateName\[\] = \['qualification', 'briefing', 'risk'\]/);
});

test('governed delivery UI remains read-only', () => {
  const taskPanel = read('src/components/task-core-panel.tsx');
  const section = taskPanel.slice(
    taskPanel.indexOf('function GovernedDeliveryLineageSection'),
    taskPanel.indexOf('function GuidedDeliveryFlowSection'),
  );

  assert.match(section, /Governed Delivery/);
  assert.match(section, /read-only/);
  assert.equal(section.includes('<button'), false, 'lineage UI should not expose operational buttons');
  for (const dangerousAction of [
    'Apply patch',
    'Rollback',
    'Commit',
    'Push',
    'Open PR',
    'Create PR',
  ]) {
    assert.equal(section.includes(dangerousAction), false, `${dangerousAction} should not be exposed by lineage UI`);
  }
});

test('planning controls use current task context rather than raw gate history', () => {
  const taskPanel = read('src/components/task-core-panel.tsx');

  assert.match(taskPanel, /taskContext\?\.readiness\.has_active_decomposition_continue/);
  assert.match(taskPanel, /taskContext\?\.active_gates\.decomposition\?\.decision === 'continue'/);
  assert.doesNotMatch(
    taskPanel,
    /gateDecisions\.some\([\s\S]*gateDecision\.gate === 'decomposition'[\s\S]*gateDecision\.decision === 'continue'/,
  );
  assert.match(
    taskPanel,
    /form\.gate === 'qualification' \|\| form\.gate === 'risk'[\s\S]*gateDecisionValues\.filter\(\(decision\) => decision !== 'continue'\)/,
  );
});

test('frontend API client exposes task core calls', () => {
  const api = read('src/lib/api.ts');

  assert.match(api, /listTasks/);
  assert.match(api, /createTask/);
  assert.match(api, /qualifyTask/);
  assert.match(api, /getBriefing/);
  assert.match(api, /createBriefing/);
  assert.match(api, /updateBriefing/);
  assert.match(api, /validateBriefing/);
  assert.match(api, /createTaskBlock/);
  assert.match(api, /listTaskBlocks/);
  assert.match(api, /validateDecomposition/);
  assert.match(api, /createExecutionPlan/);
  assert.match(api, /updateExecutionPlan/);
  assert.match(api, /getExecutionPlan/);
  assert.match(api, /validateExecutionStrategy/);
  assert.match(api, /previewPermission/);
  assert.match(api, /listGateDecisions/);
  assert.match(api, /createGateDecision/);
  assert.match(api, /getTaskContext/);
  assert.match(api, /listTaskEvents/);
  assert.match(api, /getGovernedDeliveryLineage/);
  assert.match(api, /getGuidedDeliveryFlow/);
  assert.match(api, /refreshRemotePullRequestStatus/);
  assert.match(api, /\/tasks\/\$\{taskId\}\/context/);
  assert.match(api, /\/tasks\/\$\{taskId\}\/events/);
  assert.match(api, /\/tasks\/\$\{taskId\}\/governed-delivery-lineage/);
  assert.match(api, /\/tasks\/\$\{taskId\}\/guided-delivery-flow/);
  assert.match(api, /\/remote-prs\/\$\{remotePrId\}\/refresh-status/);
});

test('frontend types include control plane visibility contracts', () => {
  const types = read('src/lib/types.ts');

  assert.match(types, /revision: number/);
  assert.match(types, /source_type: GateDecisionSourceType/);
  assert.match(types, /source_name: string \| null/);
  assert.match(types, /source_metadata: Record<string, unknown> \| null/);
  assert.match(types, /context_snapshot: Record<string, unknown> \| null/);
  assert.match(types, /context_snapshot_hash: string \| null/);
  assert.match(types, /export interface TaskContext/);
  assert.match(types, /export interface TaskContextExecutionReadiness/);
  assert.match(types, /export interface PermissionPreview/);
  assert.match(types, /export interface TaskEvent/);
  assert.match(types, /export interface GovernedDeliveryLineage/);
  assert.match(types, /export interface GovernedDeliveryNode/);
  assert.match(types, /export interface GuidedDeliveryFlow/);
  assert.match(types, /export interface GuidedDeliveryFlowAction/);
  assert.match(types, /autonomous_agent_provider: Record<string, unknown> \| null/);
  assert.match(types, /autonomous_agent_provider_dry_run: boolean \| null/);
  assert.match(types, /autonomous_agent_provider_edits_applied: boolean \| null/);
  assert.match(types, /autonomous_agent_provider_generated_edits: Record<string, unknown>\[\]/);
  assert.match(types, /autonomous_agent_provider_retry_decisions: Record<string, unknown>\[\]/);
  assert.match(types, /merge_enabled: boolean/);
  assert.match(types, /deploy_enabled: boolean/);
  assert.match(types, /shell_enabled: boolean/);
  assert.match(types, /worker_scheduler_enabled: boolean/);
  assert.match(types, /superseded_gates_summary/);
  assert.match(types, /execution_readiness: TaskContextExecutionReadiness/);
  assert.match(types, /has_active_execution_strategy_continue/);
  assert.match(types, /allowed_in_current_runtime: boolean/);
});

test('guided delivery UI exposes only safe guided controls', () => {
  const page = read('src/app/page.tsx');
  const taskPanel = read('src/components/task-core-panel.tsx');
  const section = taskPanel.slice(taskPanel.indexOf('function GuidedDeliveryFlowSection'));

  assert.match(page, /loadGuidedDeliveryFlow/);
  assert.match(page, /handleRefreshRemotePrStatus/);
  assert.match(section, /Guided Delivery Flow/);
  assert.match(section, /Current stage/);
  assert.match(section, /Next step/);
  assert.match(section, /Autonomous agent provider/);
  assert.match(section, /Provider dry-run/);
  assert.match(section, /Provider edits applied/);
  assert.match(section, /Provider generated edits/);
  assert.match(section, /Provider retry decisions/);
  assert.match(section, /Blockers/);
  assert.match(section, /Warnings/);
  assert.match(section, /PR URL/);
  assert.match(section, /RemotePullRequest status/);
  assert.match(section, /Refresh remote PR status/);
  assert.match(section, /refresh_remote_pr_status/);
  assert.match(section, /isVisibleGuidedAction/);
  assert.doesNotMatch(section, />Merge</);
  assert.doesNotMatch(section, />Deploy</);
  assert.doesNotMatch(section, />Shell</);
  assert.doesNotMatch(section, /token/i);
  assert.doesNotMatch(section, /secret/i);
});
