(function () {
  const { test, ok } = CB.T;
  async function readDist() {
    if (typeof require !== 'undefined') {
      const fs = require('fs'), path = require('path');
      return { html: fs.readFileSync(path.join(CB.T.root, 'dist', 'chessboard.html'), 'utf8'), version: fs.readFileSync(path.join(CB.T.root, 'VERSION'), 'utf8').trim() };
    }
    const [html, version] = await Promise.all([fetch('../dist/chessboard.html').then((r) => r.text()), fetch('../VERSION').then((r) => r.text())]);
    return { html, version: version.trim() };
  }
  test('dist has every module, the version and no placeholders', async () => {
    const { html, version } = await readDist();
    ok(/^\d+\.\d+\.\d+$/.test(version), 'VERSION ' + version);
    ok(html.includes(`const VERSION = '${version}'`), 'version baked in');
    ok(!html.includes('__VERSION__') && !html.includes('<!-- @'), 'placeholders left');
    for (const f of ['chess', 'engine', 'speech', 'personas', 'qr', 'store', 'table', 'board-view', 'link', 'ui', 'onboarding', 'tour', 'app'])
      ok(html.includes(`/* js/${f}.js */`), f + ' missing from dist');
    ok(html.length < 1.5e6, 'small enough to serve from the board');
  });
  test('changelog has the current version on top', async () => {
    const { version } = await readDist();
    ok(CB.CHANGELOG[0][0] === version, `changelog starts at ${CB.CHANGELOG[0][0]}, VERSION is ${version}`);
  });
})();
