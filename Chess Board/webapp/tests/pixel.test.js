(function () {
  const { test, eq, ok } = CB.T, X = CB.Pix;
  test('every sprite is a rectangle of known characters', () => {
    for (const [name, rows] of Object.entries(X.S)) {
      ok(rows.length >= 3, name + ' too short');
      for (const r of rows) ok(/^[.#o]+$/.test(r), `${name} has a bad row: ${r}`);
      const w = Math.max(...rows.map((r) => r.length));
      ok(rows.every((r) => r.length === w), name + ' rows differ in width');
    }
    for (const p of 'PNBRQK') ok(X.S[p], 'piece ' + p);
  });
  test('svg renders in currentColor, crisp, sized by height', () => {
    const s = X.svg('heart', { px: 16 });
    ok(s.includes('fill="currentColor"') && s.includes('crispEdges') && s.includes('height="16"'));
    eq(X.svg('no-such-icon'), '');
    ok(X.bars(-50).split('opacity="1"').length - 1 === 4 && X.bars(-80).split('opacity="1"').length - 1 === 1);
  });
  test('path covers exactly the marked pixels', () => {
    const d = X.path(['#.#', '###'], '#');
    eq(d, 'M0 0h1v1h-1zM2 0h1v1h-1zM0 1h3v1h-3z');
  });
})();
