(function () {
  const { test, ok } = CB.T;
  async function readDist() {
    if (CB.T.node) {
      const { fs, path } = CB.T.node;
      return { html: fs.readFileSync(path.join(CB.T.root, 'dist', 'chessboard.html'), 'utf8'), version: fs.readFileSync(path.join(CB.T.root, 'VERSION'), 'utf8').trim() };
    }
    const [html, version] = await Promise.all([fetch('../dist/chessboard.html', { cache: 'no-store' }).then((r) => r.text()), fetch('../VERSION', { cache: 'no-store' }).then((r) => r.text())]);
    return { html, version: version.trim() };
  }
  test('dist has every module, the version and no placeholders', async () => {
    const { html, version } = await readDist();
    ok(/^\d+\.\d+\.\d+$/.test(version), 'VERSION ' + version);
    ok(html.includes(`const VERSION = '${version}'`), 'version baked in');
    ok(!html.includes('__VERSION__') && !html.includes('<!-- @'), 'placeholders left');
    for (const f of ['chess', 'engine', 'speech', 'personas', 'qr', 'pixel', 'store', 'secrets', 'mirror', 'table', 'board-view', 'link', 'ui', 'onboarding', 'tour', 'ldr-core', 'ldr', 'lessons', 'tutor', 'claude', 'app'])
      ok(html.includes(`/* js/${f}.js */`), f + ' missing from dist');
    ok(html.length < 1.5e6, 'small enough to serve from the board');
  });
  test('no emoji anywhere in the app (8-bit drawings only)', async () => {
    const { html } = await readDist();
    const m = html.match(/[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}]/u);
    ok(!m, 'emoji found: ' + (m && `${m[0]} near "${html.slice(Math.max(0, m.index - 40), m.index + 10).replace(/\s+/g, ' ')}"`));
  });
  test('every script in dist compiles (catches syntax errors in the UI modules too)', async () => {
    const { html } = await readDist();
    const blocks = html.split('<script>').slice(1).map((b) => b.split('</script>')[0]);
    ok(blocks.length >= 15, 'scripts found: ' + blocks.length);
    for (const code of blocks) {
      const name = (code.match(/\/\* (js\/[\w-]+\.js) \*\//) || [])[1] || 'inline';
      try { new Function(code); } catch (e) { throw new Error(`${name}: ${e.message}`); }
    }
  });
  test('changelog has the current version on top', async () => {
    const { version } = await readDist();
    ok(CB.CHANGELOG[0][0] === version, `changelog starts at ${CB.CHANGELOG[0][0]}, VERSION is ${version}`);
  });
})();
