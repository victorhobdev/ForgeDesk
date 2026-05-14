const test = require('node:test');
const path = require('node:path');
const fs = require('node:fs');

const nodeModulesPath = path.join(__dirname, '..', 'node_modules');

if (!fs.existsSync(nodeModulesPath)) {
  test('frontend tests are skipped when node_modules is absent', { skip: 'frontend/node_modules is absent in this environment' }, () => {});
} else {
  test('frontend TypeScript test suite requires the project toolchain', { skip: 'Use the project TypeScript test runner when dependencies are available' }, () => {});
}
