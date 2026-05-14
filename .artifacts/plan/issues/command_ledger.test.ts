const assert = require('node:assert/strict');
const { mkdtemp, readFile } = require('node:fs/promises');
const { tmpdir } = require('node:os');
const { join } = require('node:path');
const testModule = require('node:test');
const test = testModule.default ?? testModule.test;
const { createCommandLedger } = require('./command_ledger');

/** @typedef {import('./shared_types').CommandRecord} CommandRecord */
/** @typedef {import('./shared_types').CommandSpec} CommandSpec */

/** @param {Partial<CommandSpec>=} overrides */
function spec(overrides = {}) {
  return {
    id: overrides.id ?? 'cmd-1',
    argv: overrides.argv ?? ['git', 'status', '--short'],
    workingDirectory: overrides.workingDirectory ?? '/host-projects/ForgeDesk',
    forbiddenByPolicy: overrides.forbiddenByPolicy ?? false,
    purpose: overrides.purpose ?? 'status_capture',
  };
}

/** @param {Partial<CommandRecord>=} overrides */
function record(overrides = {}) {
  return {
    id: overrides.id ?? 'cmd-1',
    argv: overrides.argv ?? ['git', 'status', '--short'],
    workingDirectory: overrides.workingDirectory ?? '/host-projects/ForgeDesk',
    purpose: overrides.purpose ?? 'status_capture',
    startedAtIso: overrides.startedAtIso ?? '2025-01-01T00:00:00.000Z',
    finishedAtIso: overrides.finishedAtIso ?? '2025-01-01T00:00:01.000Z',
    exitCode: overrides.exitCode ?? 0,
    stdout: overrides.stdout ?? 'clean',
    stderr: overrides.stderr ?? '',
    forbiddenByPolicy: overrides.forbiddenByPolicy ?? false,
  };
}

async function createLedger() {
  const dir = await mkdtemp(join(tmpdir(), 'command-ledger-'));
  const path = join(dir, 'consolidation-command-log.json');

  return {
    path,
    ledger: createCommandLedger({ path }),
  };
}

/** @param {string} path */
async function parseLedger(path) {
  return JSON.parse(await readFile(path, 'utf8'));
}

test('readAll returns an empty array when the ledger file is missing', async () => {
  const { ledger } = await createLedger();

  await assert.doesNotReject(async () => {
    assert.deepEqual(await ledger.readAll(), []);
  });
});

test('plan initializes the ledger with a parseable JSON array and preserves intent metadata', async () => {
  const { path, ledger } = await createLedger();

  const plannedSpec = spec({
    id: 'branch-check-1',
    argv: ['git', 'rev-parse', '--abbrev-ref', 'HEAD'],
    purpose: 'branch_check',
  });

  await ledger.plan(plannedSpec);

  const persisted = await parseLedger(path);
  assert.equal(Array.isArray(persisted), true);
  assert.equal(/** @type {CommandRecord[]} */ (persisted).length, 1);

  const [plannedRecord] = /** @type {CommandRecord[]} */ (persisted);
  assert.equal(plannedRecord?.id, plannedSpec.id);
  assert.deepEqual(plannedRecord?.argv, plannedSpec.argv);
  assert.equal(plannedRecord?.workingDirectory, plannedSpec.workingDirectory);
  assert.equal(plannedRecord?.purpose, plannedSpec.purpose);
  assert.equal(plannedRecord?.exitCode, null);
  assert.equal(plannedRecord?.stdout, '');
  assert.equal(plannedRecord?.stderr, '');
  assert.equal(plannedRecord?.forbiddenByPolicy, false);
  assert.match(plannedRecord?.startedAtIso ?? '', /^\d{4}-\d{2}-\d{2}T/);
  assert.match(plannedRecord?.finishedAtIso ?? '', /^\d{4}-\d{2}-\d{2}T/);
});

test('finalize appends a completed command record with full fidelity including null exit codes', async () => {
  const { path, ledger } = await createLedger();

  const finishedRecord = record({
    id: 'frontend-tests-1',
    argv: ['tsx', '--test', 'frontend/tests/api_git_route_contract.test.ts'],
    purpose: 'frontend_test',
    startedAtIso: '2025-01-02T03:04:05.000Z',
    finishedAtIso: '2025-01-02T03:04:06.000Z',
    exitCode: null,
    stdout: 'blocked: node_modules absent',
    stderr: '',
  });

  await ledger.finalize(finishedRecord);

  assert.deepEqual(await ledger.readAll(), [finishedRecord]);
  assert.deepEqual(await parseLedger(path), [finishedRecord]);
});

test('repeated plan and finalize appends keep the ledger parseable after every write', async () => {
  const { path, ledger } = await createLedger();

  /** @type {Array<() => Promise<void>>} */
  const writes = [
    () => ledger.plan(spec({ id: 'plan-1', purpose: 'status_capture' })),
    () => ledger.finalize(record({ id: 'final-1', purpose: 'backend_pytest', argv: ['python', '-m', 'pytest'], stdout: '2 passed' })),
    () => ledger.plan(spec({ id: 'plan-2', argv: ['npm', 'install'], forbiddenByPolicy: false, purpose: 'frontend_probe' })),
    () => ledger.finalize(record({ id: 'final-2', argv: ['npm', 'install'], forbiddenByPolicy: false, purpose: 'frontend_probe', exitCode: 1, stderr: 'install blocked', stdout: '' })),
  ];

  for (const write of writes) {
    await write();

    const persisted = await parseLedger(path);
    assert.equal(Array.isArray(persisted), true);
  }

  const persisted = /** @type {CommandRecord[]} */ (await parseLedger(path));
  assert.deepEqual(
    persisted.map((entry) => entry.id),
    ['plan-1', 'final-1', 'plan-2', 'final-2'],
  );
  assert.equal(persisted[2]?.forbiddenByPolicy, true);
  assert.equal(persisted[3]?.forbiddenByPolicy, true);
});

test('overlapping plan and finalize calls do not drop records and keep JSON parseable', async () => {
  const { path, ledger } = await createLedger();

  const operations = [
    ledger.plan(spec({ id: 'plan-concurrent-1', purpose: 'branch_check', argv: ['git', 'branch', '--show-current'] })),
    ledger.finalize(record({ id: 'final-concurrent-1', purpose: 'backend_pytest', argv: ['python', '-m', 'pytest'], stdout: '3 passed' })),
    ledger.plan(spec({ id: 'plan-concurrent-2', purpose: 'frontend_probe', argv: ['npm', 'install'] })),
    ledger.finalize(record({ id: 'final-concurrent-2', purpose: 'no_push_check', argv: ['git', 'status', '--branch'], stdout: '## feature/ede6af3b-continue-forgedesk' })),
  ];

  await Promise.all(operations);

  const persisted = /** @type {CommandRecord[]} */ (await parseLedger(path));
  assert.equal(Array.isArray(persisted), true);
  assert.equal(persisted.length, 4);
  assert.deepEqual(
    persisted.map((entry) => entry.id).sort(),
    ['final-concurrent-1', 'final-concurrent-2', 'plan-concurrent-1', 'plan-concurrent-2'],
  );

  const plannedForbidden = persisted.find((entry) => entry.id === 'plan-concurrent-2');
  assert.equal(plannedForbidden?.forbiddenByPolicy, true);

  assert.deepEqual(await ledger.readAll(), persisted);
});

test('readAll returns deterministic ordered records from a multi-record ledger', async () => {
  const { ledger } = await createLedger();

  const entries = [
    record({ id: 'command-1', purpose: 'backend_router_check', argv: ['python', 'check_router.py'], stdout: 'router ok' }),
    record({ id: 'command-2', purpose: 'postgres_schema_check', argv: ['python', 'check_schema.py'], stdout: '', stderr: 'schema mismatch', exitCode: 1, forbiddenByPolicy: false }),
  ];

  for (const entry of entries) {
    await ledger.finalize(entry);
  }

  assert.deepEqual(await ledger.readAll(), entries);
});
