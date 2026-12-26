(function () {
  const { test, eq, ok } = CB.T, C = CB.Chess, sq = C.sqIndex;
  const tick = (ms = 80) => new Promise((r) => setTimeout(r, ms));

  test('tap to lift, tap to place, illegal is refused', () => {
    const t = new CB.Table();
    let wrong = 0; t.on('wrong', () => wrong++);
    t.newGame({ mode: 'face', quiet: true });
    t.tap(sq('e2'));
    eq(t.held, sq('e2'));
    const L = t.leds();
    eq(L[sq('e4')].color, 'target');
    t.tap(sq('e5'));
    eq(wrong, 1); eq(t.game.history.length, 0);
    t.tap(sq('e4'));
    eq(t.game.history.map((e) => e.san), ['e4']);
    eq(t.phys[sq('e4')], 'P');
    t.tap(sq('e4'));   // white piece, black to move
    eq(wrong, 2);
  });
  test('bot move is pending until made on the board', async () => {
    const t = new CB.Table();
    let yours = 0; t.on('yourMove', () => yours++);
    t.newGame({ mode: 'bot', userColor: 'w', quiet: true, opponent: async () => ({ move: 'e5' }) });
    t.tap(sq('e2')); t.tap(sq('e4'));
    await tick();
    ok(t.pending && t.pending.san === 'e5', 'pending e5');
    eq(t.leds()[sq('e7')].color, 'bot');
    eq(t.phys[sq('e7')], 'p');
    t.tap(sq('d7'));   // wrong piece
    eq(t.held, null);
    t.tap(sq('e7')); t.tap(sq('e5'));
    eq(t.pending, null); eq(yours, 1); eq(t.phys[sq('e5')], 'p');
  });
  test('capture by lifting the victim first', () => {
    const t = new CB.Table();
    t.newGame({ mode: 'face', quiet: true, fen: 'rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2' });
    t.tap(sq('d5'));
    ok(t.removed && t.removed.sq === sq('d5'), 'victim off');
    t.tap(sq('e4')); t.tap(sq('d5'));
    eq(t.game.lastMove().san, 'exd5');
  });
  test('set-up mode lights missing squares and finishes', () => {
    const t = new CB.Table();
    let done = false;
    const target = new Array(64).fill(null); target[sq('e1')] = 'K'; target[sq('e8')] = 'k';
    t.startSetup(target, () => { done = true; });
    eq(t.setupMissing(), 2);
    eq(t.leds()[sq('e1')].color, 'place');
    t.tap(sq('e1')); t.tap(sq('e8'));
    ok(done, 'setup done');
  });
  // ---- guided set-up ----
  const put = (o) => { const b = new Array(64).fill(null); for (const k in o) b[sq(k)] = o[k]; return b; };
  const say = (st) => st && [st.off ? 'off' : 'to', C.sqName(st.sq), st.piece, st.from == null ? '' : C.sqName(st.from)].join(' ').trim();
  test('guided set-up: one square at a time, kings first, and it stays on a step until it is done', () => {
    const t = new CB.Table();
    let done = false;
    t.startSetup(put({ a1: 'k', a3: 'K', h2: 'R', c2: 'p' }), () => { done = true; }, { guide: true });
    eq(say(t.setupStep()), 'to a1 k');
    const L = t.leds();
    eq([L[sq('a1')].effect, L[sq('h2')].effect, L[sq('h2')].level], ['spin', undefined, 0.15], 'the step is bright, the rest faint');
    t.tap(sq('h2'));                                  // the player does another one first
    eq(say(t.setupStep()), 'to a1 k', 'still the same step');
    t.tap(sq('a1')); eq(say(t.setupStep()), 'to a3 K');
    t.tap(sq('a3')); eq(say(t.setupStep()), 'to c2 p');
    t.tap(sq('c2')); ok(done, 'set up'); eq(t.setupStep(), null);
  });
  test('guided set-up: leftovers come off, a piece already on the board is moved, a wrong piece on the square goes home', () => {
    const t = new CB.Table();
    t.phys = put({ e1: 'k', d4: 'Q', f6: 'x' });
    t.startSetup(put({ a1: 'k', b3: 'R', c3: 'R' }), null, { clear: false, guide: true });
    eq(say(t.setupStep()), 'off d4 Q');
    eq([t.leds()[sq('d4')].effect, t.leds()[sq('f6')].level], ['breathe', 0.2]);
    t.phys[sq('d4')] = null; eq(say(t.setupStep()), 'off f6 x', 'an unknown piece comes off too');
    t.phys[sq('f6')] = null; eq(say(t.setupStep()), 'to a1 k e1');
    ok(t.leds()[sq('e1')].color === 'wrong' && t.leds()[sq('a1')].effect === 'spin', 'both squares light');
    t.phys[sq('e1')] = null; eq(say(t.setupStep()), 'to a1 k', 'in the hand');
    t.phys[sq('a1')] = 'R'; eq(say(t.setupStep()), 'to b3 R a1', 'the rook was put there: it goes to its own square');
    t.phys[sq('a1')] = null; t.phys[sq('b3')] = 'R'; eq(say(t.setupStep()), 'to a1 k');
  });
  test('guided set-up: from a full board, one instruction clears the pieces it has no use for', () => {
    const t = new CB.Table();
    t.phys = C.parseFEN(C.START).b.slice();
    t.startSetup(put({ a1: 'k', a3: 'K', h7: 'Q', e8: 'r' }), null, { clear: false, guide: true });
    let st = t.setupStep();
    eq([st.all.length, st.off], [28, true], '32 pieces, 4 of them used');
    eq(CB.Lessons.stepText(st), 'Take the pieces off the red squares.');
    ok(st.all.every((s) => t.leds()[s].effect === 'breathe'), 'all of them bright red');
    while (st.all) { t.phys[st.all[0]] = null; st = t.setupStep(); }
    eq(t.phys.filter(Boolean).length, 4, 'down to the four it needs');
    eq(say(st), 'to a1 k e8');
  });
  test('guided set-up: two pieces in each other\'s place get sorted out, every position ends', () => {
    const t = new CB.Table();
    t.phys = put({ a1: 'Q', b1: 'K' });
    t.startSetup(put({ a1: 'K', b1: 'Q' }), null, { clear: false, guide: true });
    eq(say(t.setupStep()), 'off a1 Q');
    t.phys[sq('a1')] = null; eq(say(t.setupStep()), 'to a1 K b1');
    // follow the steps from random messes: always finishes, never asks for something impossible
    let seed = 7; const rnd = (n) => (seed = (seed * 1103515245 + 12345) & 0x7fffffff) % n;
    for (let g = 0; g < 200; g++) {
      const all = 'kKqQrRbBnNpP', mk = (n) => { const b = new Array(64).fill(null); for (let i = 0; i < n; i++) b[rnd(20)] = all[rnd(12)]; return b; };
      const u = new CB.Table(); let end = false;
      u.phys = mk(rnd(14));
      u.startSetup(mk(1 + rnd(12)), () => { end = true; }, { clear: false, guide: true });
      let n = 0;
      for (let st; (st = u.setupStep()) && n < 100; n++) {
        if (st.off) { ok(u.phys[st.sq] && (st.all || u.phys[st.sq] === st.piece)); u.phys[st.sq] = null; }
        else {
          eq(u.phys[st.sq], null, 'the square is free');
          if (st.from != null) { eq(u.phys[st.from], st.piece); u.phys[st.from] = null; }
          u.phys[st.sq] = st.piece;
        }
        u.checkSetup();
      }
      ok(end && n < 60, `ends (game ${g}, ${n} steps)`);
    }
  });
  test('check and game over light the kings', () => {
    const t = new CB.Table();
    t.newGame({ mode: 'face', quiet: true });
    for (const [a, b] of [['f2', 'f3'], ['e7', 'e5'], ['g2', 'g4'], ['d8', 'h4']]) { t.tap(sq(a)); t.tap(sq(b)); }
    ok(t.over, 'fool mate over');
    eq(t.leds()[sq('h4')] && t.leds()[sq('e1')].color, 'check');
    eq(t.leds()[sq('e8')].effect, 'chase');
  });
  test('undo in bot mode goes back to your move', async () => {
    const t = new CB.Table();
    t.newGame({ mode: 'bot', userColor: 'w', quiet: true, opponent: async () => ({ move: 'e5' }) });
    t.tap(sq('e2')); t.tap(sq('e4'));
    await tick();
    t.executePending();
    eq(t.game.history.length, 2);
    t.undo();
    eq(t.game.history.length, 0); eq(t.game.turn, 'w');
  });
  test('danger shows an undefended attacked piece', () => {
    const t = new CB.Table();
    t.newGame({ mode: 'bot', userColor: 'w', quiet: true, fen: 'rnbqkb1r/pppp1ppp/5n2/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3' });
    ok(t.danger('w').includes(sq('e4')), 'e4 hangs');
  });
})();
