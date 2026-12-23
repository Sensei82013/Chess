/* The light shows match the firmware's: the power-on ripple and the light check sweep */
(function () {
  const { test, eq, ok } = CB.T;
  const R = CB.Ripple, C = CB.Chess;
  const sq = C.sqIndex;

  test('ripple: LED positions match the tiles', () => {
    eq(R.ledMm(sq('a2'), 0), [8.75, 91.25]);           // D901 on A1-D4
    eq(R.ledMm(sq('h8'), 2), [391.25, 358.75]);
  });

  test('ripple: starts at the socket, reaches every LED in order, then goes dark', () => {
    const first = [];
    let maxLit = 0;
    for (let t = 0; t <= R.MS + 200; t += 10) {
      let lit = 0;
      for (let s = 0; s < 64; s++) for (let k = 0; k < 4; k++) {
        if (!R.level(s, k, t)) continue;
        lit++;
        if (first[s * 4 + k] == null) first[s * 4 + k] = t;
      }
      if (t >= R.MS) eq(lit, 0, 'dark at ' + t);
      maxLit = Math.max(maxLit, lit);
    }
    ok(maxLit < 128, 'never all on: ' + maxLit);
    eq(first.filter((x) => x != null).length, 256, 'every LED lights');
    ok(first[sq('a4') * 4] < 150, 'a4 NW first');
    ok(first[sq('h8') * 4 + 1] > 1300, 'h8 NE last');
    const d = (i) => { const [x, y] = R.ledMm(i >> 2, i & 3); return Math.hypot(x - R.USB[0], y - R.USB[1]); };
    let bad = 0;
    for (let a = 0; a < 256; a++) for (let b = 0; b < 256; b++) if (d(a) > d(b) + 12 && first[a] <= first[b]) bad++;
    eq(bad, 0, 'nearer LEDs light first');
  });

  test('ripple: same levels as the firmware at a few points', () => {
    // a4 NW is 33.6 mm from the socket; at 112 ms the first crest is on it. The firmware's
    // host test checks the same point (248, give or take 1 for float rounding).
    const [x, y] = R.ledMm(sq('a4'), 0), dist = Math.hypot(x - R.USB[0], y - R.USB[1]);
    ok(Math.abs(dist - 33.59) < 0.05, 'a4 NW distance ' + dist);
    ok(Math.abs(R.level(sq('a4'), 0, 112) - 248) <= 1, 'a4 NW at 112 ms: ' + R.level(sq('a4'), 0, 112));
    eq(R.level(sq('h8'), 1, 100), 0);
  });

  test('sweep: every square once, in the board\'s order, 3.6 s, then dark', () => {
    const W = CB.Sweep, first = [];
    let most = 0;
    for (let t = 0; t <= W.MS + 100; t += 10) {
      let lit = 0;
      for (let s = 0; s < 64; s++) if (W.level(s, t) > 0) { lit++; if (first[s] == null) first[s] = t; }
      most = Math.max(most, lit);
      if (t >= W.MS) eq(lit, 0, 'dark at ' + t);
    }
    ok(most <= 8, 'band ' + most);
    eq(first.filter((x) => x != null).length, 64);
    ok(first[sq('a1')] < first[sq('h1')] && first[sq('h1')] < first[sq('h2')] && first[sq('h2')] < first[sq('a2')]);
    ok(first[sq('a8')] > 3000, 'a8 last');
  });
})();
