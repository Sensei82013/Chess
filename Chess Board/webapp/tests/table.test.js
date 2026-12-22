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
