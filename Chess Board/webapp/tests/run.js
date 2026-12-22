// Runs the web app's tests in Node: node tests/run.js [--full]
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const M = require('./manifest.js');

const load = (file) => vm.runInThisContext(fs.readFileSync(file, 'utf8'), { filename: file });
for (const f of M.src) load(path.join(__dirname, '..', 'src', 'js', f + '.js'));
load(path.join(__dirname, 'harness.js'));
globalThis.CB.T.root = path.join(__dirname, '..');
globalThis.CB.T.node = { fs, path };   // scripts run by vm can't call require themselves
for (const f of M.tests) load(path.join(__dirname, f + '.test.js'));

globalThis.CB.T.run({ full: process.argv.includes('--full') }).then((r) => process.exit(r.failed ? 1 : 0));
