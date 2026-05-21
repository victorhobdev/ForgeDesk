const { spawnSync } = require('node:child_process');

const allTestFiles = [
  'tests/all.test.cjs',
];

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
