const { mkdir, readFile, rename, writeFile } = require('node:fs/promises');
const { dirname } = require('node:path');

/** @typedef {import('./shared_types').CommandRecord} CommandRecord */
/** @typedef {import('./shared_types').CommandSpec} CommandSpec */
/** @typedef {import('./consolidation_policy').ConsolidationPolicy} ConsolidationPolicy */

/**
 * @typedef {object} CommandLedger
 * @property {(spec: CommandSpec) => Promise<void>} plan
 * @property {(record: CommandRecord) => Promise<void>} finalize
 * @property {() => Promise<readonly CommandRecord[]>} readAll
 */

/** @type {string} */
const CONSOLIDATION_COMMAND_LOG_PATH = '/host-projects/ForgeDesk/.artifacts/plan/consolidation-command-log.json';

const FORBIDDEN_COMMAND_PATTERNS = [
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
];

/** @type {Map<string, Promise<void>>} */
const ledgerWriteQueues = new Map();

/** @type {ConsolidationPolicy} */
const fallbackPolicy = {
  forbiddenCommandPatterns: FORBIDDEN_COMMAND_PATTERNS,
  decideBranchRemediation() {
    return 'stop_for_user';
  },
  classifyBlockerFromCommandFailure() {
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
  isCommandForbidden(command) {
    const joined = command.join(' ');
    return this.forbiddenCommandPatterns.some((pattern) => pattern.test(joined));
  },
  mergeReady() {
    return false;
  },
};

/**
 * @param {readonly string[]} command
 * @param {boolean} forbiddenByPolicy
 * @param {ConsolidationPolicy} policy
 */
function normalizeForbiddenByPolicy(command, forbiddenByPolicy, policy) {
  return forbiddenByPolicy || policy.isCommandForbidden(command);
}

/**
 * @param {CommandSpec} spec
 * @param {ConsolidationPolicy} policy
 * @returns {CommandRecord}
 */
function createPlannedRecord(spec, policy) {
  const now = new Date().toISOString();

  return {
    id: spec.id,
    argv: [...spec.argv],
    workingDirectory: spec.workingDirectory,
    purpose: spec.purpose,
    startedAtIso: now,
    finishedAtIso: now,
    exitCode: null,
    stdout: '',
    stderr: '',
    forbiddenByPolicy: normalizeForbiddenByPolicy(spec.argv, spec.forbiddenByPolicy, policy),
  };
}

/** @param {string} path */
async function readRecords(path) {
  try {
    const raw = await readFile(path, 'utf8');
    const parsed = JSON.parse(raw);

    if (!Array.isArray(parsed)) {
      throw new Error(`Command ledger at ${path} must contain a JSON array.`);
    }

    return /** @type {CommandRecord[]} */ (parsed);
  } catch (error) {
    if (error && typeof error === 'object' && error.code === 'ENOENT') {
      return [];
    }

    throw error;
  }
}

/**
 * @param {string} path
 * @param {readonly CommandRecord[]} records
 */
async function writeRecords(path, records) {
  await mkdir(dirname(path), { recursive: true });

  const tempPath = `${path}.tmp`;
  const serialized = JSON.stringify(records, null, 2);

  await writeFile(tempPath, `${serialized}\n`, 'utf8');
  await rename(tempPath, path);
}

/**
 * @template T
 * @param {string} path
 * @param {() => Promise<T>} operation
 * @returns {Promise<T>}
 */
async function withLedgerWriteLock(path, operation) {
  const previous = ledgerWriteQueues.get(path) ?? Promise.resolve();

  /** @type {() => void} */
  let releaseCurrent;
  const current = new Promise((resolve) => {
    releaseCurrent = resolve;
  });

  const tail = previous.then(() => current);

  ledgerWriteQueues.set(path, tail);

  await previous;

  try {
    return await operation();
  } finally {
    releaseCurrent();

    if (ledgerWriteQueues.get(path) === tail) {
      ledgerWriteQueues.delete(path);
    }
  }
}

class FileCommandLedger {
  /**
   * @param {{ path?: string, policy?: ConsolidationPolicy }=} options
   */
  constructor(options = {}) {
    this.path = options.path ?? CONSOLIDATION_COMMAND_LOG_PATH;
    this.policy = options.policy ?? fallbackPolicy;
  }

  /** @param {CommandSpec} spec */
  async plan(spec) {
    await withLedgerWriteLock(this.path, async () => {
      const records = await readRecords(this.path);
      records.push(createPlannedRecord(spec, this.policy));
      await writeRecords(this.path, records);
    });
  }

  /** @param {CommandRecord} record */
  async finalize(record) {
    await withLedgerWriteLock(this.path, async () => {
      const records = await readRecords(this.path);
      records.push({
        ...record,
        argv: [...record.argv],
        forbiddenByPolicy: normalizeForbiddenByPolicy(record.argv, record.forbiddenByPolicy, this.policy),
      });
      await writeRecords(this.path, records);
    });
  }

  /** @returns {Promise<readonly CommandRecord[]>} */
  async readAll() {
    return readRecords(this.path);
  }
}

/**
 * @param {{ path?: string, policy?: ConsolidationPolicy }=} options
 * @returns {CommandLedger}
 */
function createCommandLedger(options) {
  return new FileCommandLedger(options);
}

const commandLedger = createCommandLedger();

module.exports = {
  CONSOLIDATION_COMMAND_LOG_PATH,
  commandLedger,
  createCommandLedger,
  default: commandLedger,
};
