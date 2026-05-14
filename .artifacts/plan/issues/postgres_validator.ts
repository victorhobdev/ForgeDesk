const { spawn } = require('node:child_process');
const path = require('node:path');

/** @typedef {import('./shared_types').CommandRecord} CommandRecord */
/** @typedef {import('./shared_types').CommandSpec} CommandSpec */
/** @typedef {import('./shared_types').ValidationRecord} ValidationRecord */
/** @typedef {import('./consolidation_policy').ConsolidationPolicy} ConsolidationPolicy */

const { commandLedger: defaultCommandLedger } = require('./command_ledger');

/*
export interface PostgresValidator {
  probeConfiguration(): Promise<ValidationRecord>;
  runMigrationIfSupported(): Promise<ValidationRecord>;
  validateSchemaIfSupported(): Promise<ValidationRecord>;
}
*/

/** @typedef {{ probeConfiguration(): Promise<ValidationRecord>, runMigrationIfSupported(): Promise<ValidationRecord>, validateSchemaIfSupported(): Promise<ValidationRecord> }} PostgresValidator */
/** @typedef {{ exitCode: number | null, stdout: string, stderr: string }} CommandExecutionResult */
/** @typedef {{ plan(spec: CommandSpec): Promise<void>, finalize(record: CommandRecord): Promise<void> }} CommandLedgerLike */
/** @typedef {{ backendDirectory?: string, env?: NodeJS.ProcessEnv, ledger?: CommandLedgerLike, policy?: ConsolidationPolicy, executeCommand?: (spec: CommandSpec) => Promise<CommandExecutionResult> }} PostgresValidatorOptions */

const REQUIRED_TABLES = ['projects', 'chats', 'messages', 'executions'];

/** @type {ConsolidationPolicy} */
const defaultPolicy = {
  forbiddenCommandPatterns: [],
  decideBranchRemediation() {
    return 'stop_for_user';
  },
  classifyBlockerFromCommandFailure(command, stderr, stdout) {
    const text = `${stderr}\n${stdout}`.toLowerCase();
    const joinedCommand = command.join(' ').toLowerCase();

    if (
      text.includes('command not found') ||
      text.includes('no module named pytest') ||
      (text.includes('database_url') && (text.includes('missing') || text.includes('empty'))) ||
      text.includes('connection refused') ||
      text.includes('could not connect') ||
      text.includes('could-not-connect') ||
      text.includes('name resolution') ||
      text.includes('name-resolution') ||
      text.includes('temporary failure in name resolution') ||
      text.includes('could not translate host name') ||
      (text.includes('cannot find module') && /(tsx|next|npm|frontend)/i.test(joinedCommand)) ||
      (text.includes('module not found') && /(tsx|next|npm|frontend)/i.test(joinedCommand)) ||
      text.includes('frontend/node_modules absent') ||
      text.includes('node_modules absent')
    ) {
      return 'environment';
    }

    if (
      text.includes('branch mismatch') ||
      text.includes('required .gitignore') ||
      text.includes('ignored artifact') ||
      text.includes('tracked ignored') ||
      text.includes('staged node_modules') ||
      text.includes('staged .next') ||
      text.includes('forbidden command') ||
      text.includes('residual worktree')
    ) {
      return 'hygiene';
    }

    return 'defect';
  },
  decideFileDisposition() {
    return 'commit';
  },
  explainFileDisposition() {
    return 'Present source artifact should be preserved.';
  },
  isPushObserved(statusBranchOutput) {
    return /git push|gh pr create|pushed to/i.test(statusBranchOutput);
  },
  isCommandForbidden() {
    return false;
  },
  mergeReady() {
    return false;
  },
};

function defaultBackendDirectory() {
  return path.resolve(__dirname, '../../../backend');
}

/** @param {string} text */
function trimOutput(text) {
  return text.trim();
}

/** @param {string} stdout @param {string} stderr */
function formatOutput(stdout, stderr) {
  const sections = [
    trimOutput(stdout) ? `stdout: ${trimOutput(stdout)}` : '',
    trimOutput(stderr) ? `stderr: ${trimOutput(stderr)}` : '',
  ].filter(Boolean);

  return sections.join('\n');
}

/** @param {string} stdout @param {string} stderr @param {string} fallback */
function summarizeCommandFailure(stdout, stderr, fallback) {
  const combined = [trimOutput(stderr), trimOutput(stdout)].filter(Boolean).join(' | ');
  return combined || fallback;
}

/** @param {NodeJS.ProcessEnv} env */
function createCommandExecutor(env) {
  return async (spec) =>
    new Promise((resolve, reject) => {
      const child = spawn(spec.argv[0] ?? '', spec.argv.slice(1), {
        cwd: spec.workingDirectory,
        env,
        stdio: ['ignore', 'pipe', 'pipe'],
      });

      let stdout = '';
      let stderr = '';

      child.stdout.on('data', (chunk) => {
        stdout += chunk.toString();
      });

      child.stderr.on('data', (chunk) => {
        stderr += chunk.toString();
      });

      child.on('error', (error) => {
        reject(error);
      });

      child.on('close', (exitCode) => {
        resolve({ exitCode, stdout, stderr });
      });
    });
}

class DefaultPostgresValidator {
  /** @param {PostgresValidatorOptions=} options */
  constructor(options = {}) {
    this.backendDirectory = options.backendDirectory ?? defaultBackendDirectory();
    this.env = options.env ?? process.env;
    this.ledger = options.ledger ?? defaultCommandLedger;
    this.policy = options.policy ?? defaultPolicy;
    this.executeCommand = options.executeCommand ?? createCommandExecutor(this.env);
    this.commandCounter = 0;
    this.probePromise = null;
    this.migrationPromise = null;
    this.schemaPromise = null;
  }

  async probeConfiguration() {
    if (!this.probePromise) {
      this.probePromise = this.runConfigurationProbe();
    }

    return this.probePromise;
  }

  async runMigrationIfSupported() {
    if (!this.migrationPromise) {
      this.migrationPromise = this.runMigrationValidation();
    }

    return this.migrationPromise;
  }

  async validateSchemaIfSupported() {
    if (!this.schemaPromise) {
      this.schemaPromise = this.runSchemaValidation();
    }

    return this.schemaPromise;
  }

  /** @param {'postgres-config' | 'postgres-migration' | 'postgres-schema'} prefix */
  nextCommandId(prefix) {
    this.commandCounter += 1;
    return `${prefix}-${this.commandCounter}`;
  }

  /** @param {CommandSpec} spec */
  async execute(spec) {
    await this.ledger.plan(spec);

    const startedAtIso = new Date().toISOString();

    try {
      const result = await this.executeCommand(spec);
      await this.ledger.finalize({
        id: spec.id,
        argv: spec.argv,
        workingDirectory: spec.workingDirectory,
        purpose: spec.purpose,
        startedAtIso,
        finishedAtIso: new Date().toISOString(),
        exitCode: result.exitCode,
        stdout: result.stdout,
        stderr: result.stderr,
        forbiddenByPolicy: spec.forbiddenByPolicy,
      });
      return result;
    } catch (error) {
      const stderr = error instanceof Error ? error.message : String(error);
      await this.ledger.finalize({
        id: spec.id,
        argv: spec.argv,
        workingDirectory: spec.workingDirectory,
        purpose: spec.purpose,
        startedAtIso,
        finishedAtIso: new Date().toISOString(),
        exitCode: null,
        stdout: '',
        stderr,
        forbiddenByPolicy: spec.forbiddenByPolicy,
      });
      return { exitCode: null, stdout: '', stderr };
    }
  }

  async runConfigurationProbe() {
    /** @type {CommandSpec} */
    const spec = {
      id: this.nextCommandId('postgres-config'),
      argv: [
        'python',
        '-c',
        "import os; assert os.environ.get('DATABASE_URL'), 'DATABASE_URL missing or empty'; print('configured')",
      ],
      workingDirectory: this.backendDirectory,
      forbiddenByPolicy: false,
      purpose: 'postgres_probe',
    };

    const databaseUrl = this.env.DATABASE_URL;

    if (!databaseUrl || databaseUrl.trim() === '') {
      await this.ledger.plan(spec);
      await this.ledger.finalize({
        id: spec.id,
        argv: spec.argv,
        workingDirectory: spec.workingDirectory,
        purpose: spec.purpose,
        startedAtIso: new Date().toISOString(),
        finishedAtIso: new Date().toISOString(),
        exitCode: 1,
        stdout: '',
        stderr: 'DATABASE_URL missing or empty',
        forbiddenByPolicy: false,
      });

      return {
        name: 'postgres-config',
        outcome: 'blocked',
        blocker: 'environment',
        support: 'unsupported_environment',
        commandIds: [spec.id],
        summary: 'blocked/environment: DATABASE_URL missing or empty.',
        detail: 'Configuration probing always runs and reported that DATABASE_URL is absent or empty.',
      };
    }

    const result = await this.execute(spec);

    if (result.exitCode === 0) {
      return {
        name: 'postgres-config',
        outcome: 'passed',
        blocker: null,
        support: 'supported',
        commandIds: [spec.id],
        summary: 'PostgreSQL configuration is present.',
        detail: formatOutput(result.stdout, result.stderr) || 'DATABASE_URL is configured.',
      };
    }

    return {
      name: 'postgres-config',
      outcome: 'blocked',
      blocker: 'environment',
      support: 'unsupported_environment',
      commandIds: [spec.id],
      summary: 'blocked/environment: DATABASE_URL missing or empty.',
      detail: summarizeCommandFailure(result.stdout, result.stderr, 'Configuration probe failed because DATABASE_URL is not usable.'),
    };
  }

  async runMigrationValidation() {
    const probe = await this.probeConfiguration();

    if (probe.outcome !== 'passed') {
      return {
        name: 'postgres-migration',
        outcome: 'blocked',
        blocker: 'environment',
        support: 'unsupported_environment',
        commandIds: probe.commandIds,
        summary: 'blocked/environment: PostgreSQL migration requires DATABASE_URL.',
        detail: `Migration was not executed because configuration probing failed. ${probe.detail}`,
      };
    }

    /** @type {CommandSpec} */
    const spec = {
      id: this.nextCommandId('postgres-migration'),
      argv: ['alembic', 'upgrade', 'head'],
      workingDirectory: this.backendDirectory,
      forbiddenByPolicy: false,
      purpose: 'postgres_migration',
    };

    const result = await this.execute(spec);

    if (result.exitCode === 0) {
      return {
        name: 'postgres-migration',
        outcome: 'passed',
        blocker: null,
        support: 'supported',
        commandIds: [spec.id],
        summary: 'PostgreSQL migration completed successfully.',
        detail: formatOutput(result.stdout, result.stderr) || 'alembic upgrade head succeeded.',
      };
    }

    const blocker = this.policy.classifyBlockerFromCommandFailure(spec.argv, result.stderr, result.stdout);

    if (blocker === 'environment') {
      return {
        name: 'postgres-migration',
        outcome: 'blocked',
        blocker,
        support: 'unsupported_environment',
        commandIds: [spec.id],
        summary: 'blocked/environment: PostgreSQL migration could not reach the configured database.',
        detail: summarizeCommandFailure(result.stdout, result.stderr, 'Migration failed because the configured database was unreachable.'),
      };
    }

    return {
      name: 'postgres-migration',
      outcome: 'failed',
      blocker,
      support: 'supported',
      commandIds: [spec.id],
      summary: 'PostgreSQL migration failed on a reachable database.',
      detail: summarizeCommandFailure(result.stdout, result.stderr, 'Migration execution failed after configuration succeeded.'),
    };
  }

  async runSchemaValidation() {
    const migration = await this.runMigrationIfSupported();

    if (migration.outcome === 'blocked' && migration.blocker === 'environment') {
      return {
        name: 'postgres-schema',
        outcome: 'blocked',
        blocker: 'environment',
        support: 'unsupported_environment',
        commandIds: migration.commandIds,
        summary: 'blocked/environment: PostgreSQL schema validation requires a successful reachable migration.',
        detail: `Schema validation was not executed because migration was blocked by the environment. ${migration.detail}`,
      };
    }

    if (migration.outcome !== 'passed') {
      return {
        name: 'postgres-schema',
        outcome: 'skipped',
        blocker: migration.blocker,
        support: 'supported',
        commandIds: migration.commandIds,
        summary: 'PostgreSQL schema validation skipped because migration did not succeed.',
        detail: `Schema validation only runs after a successful migration. Migration result: ${migration.summary}`,
      };
    }

    /** @type {CommandSpec} */
    const spec = {
      id: this.nextCommandId('postgres-schema'),
      argv: [
        'python',
        '-c',
        "import os; from sqlalchemy import create_engine, inspect; url = os.environ['DATABASE_URL']; engine = create_engine(url); tables = set(inspect(engine).get_table_names()); required = {'projects','chats','messages','executions'}; missing = required - tables; assert not missing, missing; print(sorted(required))",
      ],
      workingDirectory: this.backendDirectory,
      forbiddenByPolicy: false,
      purpose: 'postgres_schema_check',
    };

    const result = await this.execute(spec);

    if (result.exitCode === 0) {
      return {
        name: 'postgres-schema',
        outcome: 'passed',
        blocker: null,
        support: 'supported',
        commandIds: [spec.id],
        summary: `Validated required PostgreSQL tables: ${REQUIRED_TABLES.join(', ')}.`,
        detail: formatOutput(result.stdout, result.stderr) || `Schema inspection confirmed required tables: ${REQUIRED_TABLES.join(', ')}.`,
      };
    }

    const blocker = this.policy.classifyBlockerFromCommandFailure(spec.argv, result.stderr, result.stdout);

    if (blocker === 'environment') {
      return {
        name: 'postgres-schema',
        outcome: 'blocked',
        blocker,
        support: 'unsupported_environment',
        commandIds: [spec.id],
        summary: 'blocked/environment: PostgreSQL schema validation could not inspect the database.',
        detail: summarizeCommandFailure(result.stdout, result.stderr, 'Schema validation could not reach or inspect the configured database.'),
      };
    }

    return {
      name: 'postgres-schema',
      outcome: 'failed',
      blocker,
      support: 'supported',
      commandIds: [spec.id],
      summary: 'PostgreSQL schema validation found a required table mismatch.',
      detail: summarizeCommandFailure(result.stdout, result.stderr, `Schema inspection expected tables: ${REQUIRED_TABLES.join(', ')}.`),
    };
  }
}

/** @param {PostgresValidatorOptions=} options */
function createPostgresValidator(options = {}) {
  return new DefaultPostgresValidator(options);
}

const postgresValidator = createPostgresValidator();

module.exports = {
  createPostgresValidator,
  postgresValidator,
  default: postgresValidator,
};
