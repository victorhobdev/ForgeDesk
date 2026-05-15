const { spawnSync } = require('node:child_process');

const args = [];
for (let index = 2; index < process.argv.length; index += 1) {
  const arg = process.argv[index];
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
    args.push(`tests/${arg}`);
    continue;
  }
  args.push(arg);
}

const testFiles = [
  'tests/api.test.ts',
  'tests/types.test.ts',
  'tests/page.test.tsx',
  'tests/page-shell.test.tsx',
];

const result = spawnSync(process.execPath, ['--import', 'tsx', '--test', ...args, ...testFiles], {
  cwd: process.cwd(),
  stdio: 'inherit',
});

process.exit(result.status ?? 1);
