const { spawnSync } = require('node:child_process');

const allTestFiles = [
  'tests/api.test.ts',
  'tests/api-contracts.test.ts',
  'tests/types.test.ts',
  'tests/page.test.tsx',
  'tests/chat-workflow.test.tsx',
  'tests/page-shell.test.tsx',
  'tests/homepage-contracts.test.tsx',
];

function ensureTsxAvailable() {
  const resolveResult = spawnSync(
    process.execPath,
    ['-e', "require.resolve('tsx')"],
    {
      cwd: process.cwd(),
      stdio: 'ignore',
    },
  );

  if (resolveResult.status === 0) {
    return;
  }

  const installResult = spawnSync(
    'corepack',
    ['pnpm', 'install', '--frozen-lockfile'],
    {
      cwd: process.cwd(),
      stdio: 'inherit',
    },
  );

  if (installResult.status !== 0) {
    process.exit(installResult.status ?? 1);
  }
}

ensureTsxAvailable();

const args = [];
const selectedTestFiles = [];
for (let index = 2; index < process.argv.length; index += 1) {
  const arg = process.argv[index];
  if (arg === '::') {
    const requestedFile = process.argv[index + 1];
    if (requestedFile) {
      const normalizedPath = requestedFile.startsWith('tests/') ? requestedFile : `tests/${requestedFile}`;
      selectedTestFiles.push(normalizedPath);
      index += 1;
    }
    continue;
  }
  if (arg === '--runInBand') {
    continue;
  }
  if (arg === '-t') {
    const pattern = process.argv[index + 1];
    if (pattern) {
      args.push('--test-name-pattern', pattern);
      index += 1;
    }
    continue;
  }
  if (/^[^/\\]+\.test\.[cm]?[jt]sx?$/.test(arg)) {
    selectedTestFiles.push(`tests/${arg}`);
    continue;
  }
  args.push(arg);
}

const testFiles = selectedTestFiles.length > 0 ? selectedTestFiles : allTestFiles;

const result = spawnSync(process.execPath, ['--import', 'tsx', '--test', ...args, ...testFiles], {
  cwd: process.cwd(),
  stdio: 'inherit',
});

process.exit(result.status ?? 1);
