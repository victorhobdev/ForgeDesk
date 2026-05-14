const assert = require('node:assert/strict');
const { mkdir, mkdtemp, rm, writeFile } = require('node:fs/promises');
const { tmpdir } = require('node:os');
const { join } = require('node:path');
const testModule = require('node:test');

const test = testModule.default ?? testModule.test;
const frontendValidatorModule = require('./frontend_validator');
const frontendValidatorSourcePath = require.resolve('./frontend_validator.ts');

const {
  FRONTEND_API_SOURCE_PATH,
  PACKAGE_RESOLUTION_TEST_NAME,
  createFrontendValidator,
} = frontendValidatorModule;

async function makeFrontendFixture(sourceText) {
  const root = await mkdtemp(join(tmpdir(), 'frontend-validator-'));
  const sourcePath = join(root, 'src', 'lib', 'api.ts');

  await mkdir(join(root, 'src', 'lib'), { recursive: true });
  await writeFile(
    sourcePath,
    sourceText ??
      [
        'export function demo(projectId: string) {',
        '  return [',
        "    `/projects/${projectId}/git/status`,",
        "    `/projects/${projectId}/git/diff`,",
        "    `/projects/${projectId}/git/commit`,",
        "    `/projects/${projectId}/git/pull-rebase`,",
        "    `/projects/${projectId}/git/push`,",
        "    `/projects/${projectId}/git/pr`,",
        '  ];',
        '}',
      ].join('\n'),
    'utf8',
  );

  return {
    root,
    sourcePath,
    cleanup: async () => {
      await rm(root, { recursive: true, force: true });
    },
  };
}

function commandResult(overrides) {
  return {
    argv: overrides.argv,
    exitCode: overrides.exitCode ?? 0,
    stdout: overrides.stdout ?? '',
    stderr: overrides.stderr ?? '',
  };
}

function createSequencedRunner(results) {
  const calls = [];
  let index = 0;

  return {
    calls,
    runCommand: async (argv) => {
      const result = results[index++];
      assert.ok(result, `unexpected command: ${argv.join(' ')}`);
      calls.push({ ...result, argv });
      return { ...result, argv };
    },
  };
}

test('frontend_validator source declares the architecture-defined interfaces', async () => {
  const source = await require('node:fs/promises').readFile(frontendValidatorSourcePath, 'utf8');

  assert.match(source, /export interface FrontendEnvironmentProbe\s*\{[\s\S]*nodeModulesPresent: boolean;[\s\S]*packageResolutionAvailable: boolean;[\s\S]*detail: string;[\s\S]*\}/);
  assert.match(source, /export interface FrontendValidator\s*\{[\s\S]*probeEnvironment\(\): Promise<FrontendEnvironmentProbe>;[\s\S]*validateRouteLiterals\(\): Promise<ValidationRecord>;[\s\S]*runTestsIfSupported\(\): Promise<ValidationRecord>;[\s\S]*runBuildIfSupported\(\): Promise<ValidationRecord>;[\s\S]*\}/);
});

test('validateRouteLiterals passes against the real frontend api source with exact git paths', async () => {
  const validator = createFrontendValidator();

  const record = await validator.validateRouteLiterals();

  assert.equal(record.name, 'frontend-route-literals');
  assert.equal(record.outcome, 'passed');
  assert.equal(record.support, 'supported');
  assert.deepEqual(record.commandIds, ['frontend-route-literals-source-read']);
  assert.match(record.detail, /frontend\/src\/lib\/api\.ts/);
  assert.match(record.detail, /\/projects\/\$\{projectId\}\/git\/status/);
  assert.match(record.detail, /\/projects\/\$\{projectId\}\/git\/diff/);
  assert.match(record.detail, /\/projects\/\$\{projectId\}\/git\/commit/);
  assert.match(record.detail, /\/projects\/\$\{projectId\}\/git\/pull-rebase/);
  assert.match(record.detail, /\/projects\/\$\{projectId\}\/git\/push/);
  assert.match(record.detail, /\/projects\/\$\{projectId\}\/git\/pr/);
  assert.equal(FRONTEND_API_SOURCE_PATH, '/host-projects/ForgeDesk/frontend/src/lib/api.ts');
});

test('validateRouteLiterals fails when a required git route literal is missing from source text', async () => {
  const fixture = await makeFrontendFixture([
    'export const onlySomeRoutes = [',
    "  `/projects/${projectId}/git/status`,",
    "  `/projects/${projectId}/git/diff`,",
    "  `/projects/${projectId}/git/commit`,",
    '];',
  ].join('\n'));

  try {
    const validator = createFrontendValidator({ frontendRoot: fixture.root, apiSourcePath: fixture.sourcePath });
    const record = await validator.validateRouteLiterals();

    assert.equal(record.outcome, 'failed');
    assert.equal(record.blocker, 'defect');
    assert.match(record.detail, /pull-rebase/);
    assert.match(record.detail, /git\/push/);
    assert.match(record.detail, /git\/pr/);
  } finally {
    await fixture.cleanup();
  }
});

test('probeEnvironment and dependent validations block when frontend/node_modules is absent', async () => {
  const fixture = await makeFrontendFixture();

  try {
    const validator = createFrontendValidator({ frontendRoot: fixture.root, apiSourcePath: fixture.sourcePath });
    const probe = await validator.probeEnvironment();
    const testsRecord = await validator.runTestsIfSupported();
    const buildRecord = await validator.runBuildIfSupported();

    assert.deepEqual(probe, {
      nodeModulesPresent: false,
      packageResolutionAvailable: false,
      detail: 'frontend/node_modules absent; test and build validation are blocked/environment without installation.',
    });
    assert.equal(testsRecord.outcome, 'blocked');
    assert.equal(testsRecord.blocker, 'environment');
    assert.equal(testsRecord.support, 'unsupported_environment');
    assert.deepEqual(testsRecord.commandIds, ['frontend-probe-node-modules']);
    assert.equal(buildRecord.outcome, 'blocked');
    assert.equal(buildRecord.blocker, 'environment');
    assert.deepEqual(buildRecord.commandIds, ['frontend-probe-node-modules']);
  } finally {
    await fixture.cleanup();
  }
});

test('probeEnvironment distinguishes present node_modules from unresolved package startup failures', async () => {
  const fixture = await makeFrontendFixture();
  await mkdir(join(fixture.root, 'node_modules'), { recursive: true });

  const runner = createSequencedRunner([
    commandResult({
      argv: [],
      exitCode: 1,
      stderr: 'Cannot find module react\nRequire stack:\n- frontend/tests/api_git_route_contract.test.ts',
    }),
  ]);

  try {
    const validator = createFrontendValidator({
      frontendRoot: fixture.root,
      apiSourcePath: fixture.sourcePath,
      runCommand: runner.runCommand,
    });

    const probe = await validator.probeEnvironment();
    const testsRecord = await validator.runTestsIfSupported();

    assert.equal(probe.nodeModulesPresent, true);
    assert.equal(probe.packageResolutionAvailable, false);
    assert.match(probe.detail, /package resolution failed/i);
    assert.equal(testsRecord.outcome, 'blocked');
    assert.equal(testsRecord.blocker, 'environment');
    assert.equal(testsRecord.support, 'unsupported_environment');
    assert.deepEqual(testsRecord.commandIds, ['frontend-probe-node-modules', 'frontend-probe-package-resolution']);
    assert.equal(runner.calls.length, 1);
    assert.deepEqual(runner.calls[0].argv, [
      'npm',
      '--prefix',
      fixture.root,
      'test',
      '--',
      '--runInBand',
      `--test-name-pattern=${PACKAGE_RESOLUTION_TEST_NAME}`,
    ]);
  } finally {
    await fixture.cleanup();
  }
});

test('runBuildIfSupported blocks without invoking the build command when startup package resolution is unavailable', async () => {
  const fixture = await makeFrontendFixture();
  await mkdir(join(fixture.root, 'node_modules'), { recursive: true });

  const runner = createSequencedRunner([
    commandResult({
      argv: [],
      exitCode: 1,
      stderr: 'Cannot find module next/dist/bin/next',
    }),
  ]);

  try {
    const validator = createFrontendValidator({
      frontendRoot: fixture.root,
      apiSourcePath: fixture.sourcePath,
      runCommand: runner.runCommand,
    });

    const buildRecord = await validator.runBuildIfSupported();

    assert.equal(buildRecord.outcome, 'blocked');
    assert.equal(buildRecord.blocker, 'environment');
    assert.equal(buildRecord.support, 'unsupported_environment');
    assert.deepEqual(buildRecord.commandIds, ['frontend-probe-node-modules', 'frontend-probe-package-resolution']);
    assert.match(buildRecord.summary, /package resolution is unusable/i);
    assert.equal(runner.calls.length, 1);
    assert.deepEqual(runner.calls[0].argv, [
      'npm',
      '--prefix',
      fixture.root,
      'test',
      '--',
      '--runInBand',
      `--test-name-pattern=${PACKAGE_RESOLUTION_TEST_NAME}`,
    ]);
  } finally {
    await fixture.cleanup();
  }
});

test('runTestsIfSupported classifies successful and defect test executions separately from environment support', async () => {
  const fixture = await makeFrontendFixture();
  await mkdir(join(fixture.root, 'node_modules'), { recursive: true });

  const successRunner = createSequencedRunner([
    commandResult({ argv: [], exitCode: 0, stdout: '1 test passed' }),
    commandResult({ argv: [], exitCode: 0, stdout: '12 passed' }),
  ]);

  const defectRunner = createSequencedRunner([
    commandResult({ argv: [], exitCode: 0, stdout: '1 test passed' }),
    commandResult({ argv: [], exitCode: 1, stdout: '1 failed', stderr: 'AssertionError: expected status route' }),
  ]);

  try {
    const successValidator = createFrontendValidator({
      frontendRoot: fixture.root,
      apiSourcePath: fixture.sourcePath,
      runCommand: successRunner.runCommand,
    });
    const defectValidator = createFrontendValidator({
      frontendRoot: fixture.root,
      apiSourcePath: fixture.sourcePath,
      runCommand: defectRunner.runCommand,
    });

    const successRecord = await successValidator.runTestsIfSupported();
    const defectRecord = await defectValidator.runTestsIfSupported();

    assert.equal(successRecord.outcome, 'passed');
    assert.equal(successRecord.blocker, null);
    assert.equal(successRecord.support, 'supported');
    assert.deepEqual(successRecord.commandIds, [
      'frontend-probe-node-modules',
      'frontend-probe-package-resolution',
      'frontend-tests-command',
    ]);

    assert.equal(defectRecord.outcome, 'failed');
    assert.equal(defectRecord.blocker, 'defect');
    assert.equal(defectRecord.support, 'supported');
    assert.match(defectRecord.detail, /failed\/defect/);
  } finally {
    await fixture.cleanup();
  }
});

test('runBuildIfSupported classifies successful, startup-blocked, and defect build executions', async () => {
  const fixture = await makeFrontendFixture();
  await mkdir(join(fixture.root, 'node_modules'), { recursive: true });

  const successRunner = createSequencedRunner([
    commandResult({ argv: [], exitCode: 0, stdout: 'probe ok' }),
    commandResult({ argv: [], exitCode: 0, stdout: 'compiled successfully' }),
  ]);
  const blockedRunner = createSequencedRunner([
    commandResult({ argv: [], exitCode: 0, stdout: 'probe ok' }),
    commandResult({ argv: [], exitCode: 1, stderr: 'Module not found: Cannot resolve next/font' }),
  ]);
  const defectRunner = createSequencedRunner([
    commandResult({ argv: [], exitCode: 0, stdout: 'probe ok' }),
    commandResult({ argv: [], exitCode: 1, stderr: 'Failed to compile', stdout: 'Type error in app/page.tsx' }),
  ]);

  try {
    const successRecord = await createFrontendValidator({
      frontendRoot: fixture.root,
      apiSourcePath: fixture.sourcePath,
      runCommand: successRunner.runCommand,
    }).runBuildIfSupported();
    const blockedRecord = await createFrontendValidator({
      frontendRoot: fixture.root,
      apiSourcePath: fixture.sourcePath,
      runCommand: blockedRunner.runCommand,
    }).runBuildIfSupported();
    const defectRecord = await createFrontendValidator({
      frontendRoot: fixture.root,
      apiSourcePath: fixture.sourcePath,
      runCommand: defectRunner.runCommand,
    }).runBuildIfSupported();

    assert.equal(successRecord.outcome, 'passed');
    assert.equal(successRecord.support, 'supported');
    assert.deepEqual(successRecord.commandIds, [
      'frontend-probe-node-modules',
      'frontend-probe-package-resolution',
      'frontend-build-command',
    ]);

    assert.equal(blockedRecord.outcome, 'blocked');
    assert.equal(blockedRecord.blocker, 'environment');
    assert.equal(blockedRecord.support, 'unsupported_environment');
    assert.match(blockedRecord.detail, /blocked\/environment/);

    assert.equal(defectRecord.outcome, 'failed');
    assert.equal(defectRecord.blocker, 'defect');
    assert.equal(defectRecord.support, 'supported');
    assert.match(defectRecord.detail, /failed\/defect/);
  } finally {
    await fixture.cleanup();
  }
});

test('probeEnvironment falls back to a full npm test execution when the runner rejects test-name-pattern arguments', async () => {
  const fixture = await makeFrontendFixture();
  await mkdir(join(fixture.root, 'node_modules'), { recursive: true });

  const runner = createSequencedRunner([
    commandResult({
      argv: [],
      exitCode: 1,
      stderr: 'Unknown option: --test-name-pattern',
    }),
    commandResult({
      argv: [],
      exitCode: 1,
      stdout: '1 failed',
      stderr: 'AssertionError: expected localhost backend',
    }),
  ]);

  try {
    const validator = createFrontendValidator({
      frontendRoot: fixture.root,
      apiSourcePath: fixture.sourcePath,
      runCommand: runner.runCommand,
    });

    const probe = await validator.probeEnvironment();

    assert.equal(probe.nodeModulesPresent, true);
    assert.equal(probe.packageResolutionAvailable, true);
    assert.match(probe.detail, /first full npm test execution was used as the startup probe/i);
    assert.equal(runner.calls.length, 2);
    assert.deepEqual(runner.calls[1].argv, ['npm', '--prefix', fixture.root, 'test', '--', '--runInBand']);
  } finally {
    await fixture.cleanup();
  }
});
