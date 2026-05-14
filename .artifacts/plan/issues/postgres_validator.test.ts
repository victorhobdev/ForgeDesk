const assert = require('node:assert/strict');
const testModule = require('node:test');
const test = testModule.default ?? testModule.test;

/** @typedef {import('./shared_types').CommandRecord} CommandRecord */
/** @typedef {import('./shared_types').CommandSpec} CommandSpec */
/** @typedef {import('./shared_types').ValidationRecord} ValidationRecord */

const { createPostgresValidator } = require('./postgres_validator');

/** @typedef {{ exitCode: number | null, stdout: string, stderr: string }} CommandExecutionResult */

function createLedger() {
  /** @type {CommandSpec[]} */
  const planned = [];
  /** @type {CommandRecord[]} */
  const finalized = [];

  return {
    planned,
    finalized,
    ledger: {
      /** @param {CommandSpec} spec */
      async plan(spec) {
        planned.push(spec);
      },
      /** @param {CommandRecord} record */
      async finalize(record) {
        finalized.push(record);
      },
    },
  };
}

/** @param {Partial<CommandExecutionResult>=} overrides */
function executionResult(overrides = {}) {
  return {
    exitCode: overrides.exitCode ?? 0,
    stdout: overrides.stdout ?? '',
    stderr: overrides.stderr ?? '',
  };
}

/** @param {Partial<Record<CommandSpec['purpose'], CommandExecutionResult>>} resultsByPurpose */
function createExecutor(resultsByPurpose) {
  /** @type {CommandSpec[]} */
  const executed = [];

  return {
    executed,
    /** @param {CommandSpec} spec */
    executeCommand: async (spec) => {
      executed.push(spec);
      return resultsByPurpose[spec.purpose] ?? executionResult();
    },
  };
}

/** @param {ValidationRecord} record @param {ValidationRecord['name']} expectedName */
function assertValidationShape(record, expectedName) {
  assert.equal(record.name, expectedName);
  assert.equal(typeof record.summary, 'string');
  assert.equal(typeof record.detail, 'string');
  assert.equal(Array.isArray(record.commandIds), true);
}

test('probeConfiguration always runs and blocks on missing DATABASE_URL', async () => {
  const { ledger, planned, finalized } = createLedger();
  const { executed, executeCommand } = createExecutor({});
  const validator = createPostgresValidator({ env: {}, ledger, executeCommand });

  const config = await validator.probeConfiguration();
  const migration = await validator.runMigrationIfSupported();
  const schema = await validator.validateSchemaIfSupported();

  assertValidationShape(config, 'postgres-config');
  assert.equal(config.outcome, 'blocked');
  assert.equal(config.blocker, 'environment');
  assert.equal(config.support, 'unsupported_environment');
  assert.match(config.summary, /blocked\/environment/i);
  assert.match(config.detail, /DATABASE_URL/i);

  assert.equal(migration.outcome, 'blocked');
  assert.equal(migration.blocker, 'environment');
  assert.equal(migration.support, 'unsupported_environment');
  assert.deepEqual(migration.commandIds, config.commandIds);

  assert.equal(schema.outcome, 'blocked');
  assert.equal(schema.blocker, 'environment');
  assert.equal(schema.support, 'unsupported_environment');
  assert.deepEqual(schema.commandIds, migration.commandIds);

  assert.equal(executed.length, 0);
  assert.equal(planned.length, 1);
  assert.equal(finalized.length, 1);
  assert.equal(planned[0]?.purpose, 'postgres_probe');
});

test('runMigrationIfSupported classifies unreachable database failures as environment blockers', async () => {
  const { ledger, planned, finalized } = createLedger();
  const { executed, executeCommand } = createExecutor({
    postgres_probe: executionResult({ stdout: 'configured\n' }),
    postgres_migration: executionResult({ exitCode: 1, stderr: 'connection refused for host postgres' }),
  });
  const validator = createPostgresValidator({ env: { DATABASE_URL: 'postgres://example/db' }, ledger, executeCommand });

  const migration = await validator.runMigrationIfSupported();
  const schema = await validator.validateSchemaIfSupported();

  assertValidationShape(migration, 'postgres-migration');
  assert.equal(migration.outcome, 'blocked');
  assert.equal(migration.blocker, 'environment');
  assert.equal(migration.support, 'unsupported_environment');
  assert.match(migration.detail, /connection refused/i);

  assert.equal(schema.outcome, 'blocked');
  assert.equal(schema.blocker, 'environment');
  assert.equal(schema.support, 'unsupported_environment');
  assert.equal(executed.map((spec) => spec.purpose).includes('postgres_schema_check'), false);
  assert.deepEqual(
    executed.map((spec) => spec.purpose),
    ['postgres_probe', 'postgres_migration'],
  );
  assert.equal(planned.length, 2);
  assert.equal(finalized.length, 2);
});

test('successful migration flow runs schema validation and reports required tables', async () => {
  const { ledger } = createLedger();
  const { executed, executeCommand } = createExecutor({
    postgres_probe: executionResult({ stdout: 'configured\n' }),
    postgres_migration: executionResult({ stdout: 'upgrade complete\n' }),
    postgres_schema_check: executionResult({ stdout: "['chats', 'executions', 'messages', 'projects']\n" }),
  });
  const validator = createPostgresValidator({ env: { DATABASE_URL: 'postgres://example/db' }, ledger, executeCommand });

  const config = await validator.probeConfiguration();
  const migration = await validator.runMigrationIfSupported();
  const schema = await validator.validateSchemaIfSupported();

  assert.equal(config.outcome, 'passed');
  assert.equal(migration.outcome, 'passed');
  assert.equal(schema.outcome, 'passed');
  assert.equal(schema.support, 'supported');
  assert.equal(schema.blocker, null);
  assert.match(schema.summary, /projects, chats, messages, executions/i);
  assert.deepEqual(
    executed.map((spec) => spec.purpose),
    ['postgres_probe', 'postgres_migration', 'postgres_schema_check'],
  );
  assert.deepEqual(config.commandIds, ['postgres-config-1']);
  assert.deepEqual(migration.commandIds, ['postgres-migration-2']);
  assert.deepEqual(schema.commandIds, ['postgres-schema-3']);
});

test('migration failures on a reachable database are classified as defects and skip schema execution', async () => {
  const { ledger } = createLedger();
  const { executed, executeCommand } = createExecutor({
    postgres_probe: executionResult({ stdout: 'configured\n' }),
    postgres_migration: executionResult({ exitCode: 1, stderr: 'FAILED: multiple heads present in migration history' }),
  });
  const validator = createPostgresValidator({ env: { DATABASE_URL: 'postgres://example/db' }, ledger, executeCommand });

  const migration = await validator.runMigrationIfSupported();
  const schema = await validator.validateSchemaIfSupported();

  assert.equal(migration.outcome, 'failed');
  assert.equal(migration.blocker, 'defect');
  assert.equal(migration.support, 'supported');
  assert.match(migration.summary, /reachable database/i);

  assert.equal(schema.outcome, 'skipped');
  assert.equal(schema.blocker, 'defect');
  assert.equal(schema.support, 'supported');
  assert.match(schema.detail, /only runs after a successful migration/i);
  assert.deepEqual(
    executed.map((spec) => spec.purpose),
    ['postgres_probe', 'postgres_migration'],
  );
});

test('schema validation classifies missing required tables as a defect from command results', async () => {
  const { ledger } = createLedger();
  const { executed, executeCommand } = createExecutor({
    postgres_probe: executionResult({ stdout: 'configured\n' }),
    postgres_migration: executionResult({ stdout: 'upgrade complete\n' }),
    postgres_schema_check: executionResult({ exitCode: 1, stderr: "AssertionError: {'executions', 'messages'}" }),
  });
  const validator = createPostgresValidator({ env: { DATABASE_URL: 'postgres://example/db' }, ledger, executeCommand });

  const schema = await validator.validateSchemaIfSupported();

  assertValidationShape(schema, 'postgres-schema');
  assert.equal(schema.outcome, 'failed');
  assert.equal(schema.blocker, 'defect');
  assert.equal(schema.support, 'supported');
  assert.match(schema.summary, /table mismatch/i);
  assert.match(schema.detail, /executions/);
  assert.match(schema.detail, /messages/);
  assert.deepEqual(
    executed.map((spec) => spec.purpose),
    ['postgres_probe', 'postgres_migration', 'postgres_schema_check'],
  );
});
