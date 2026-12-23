(function () {
  const { test, eq, ok } = CB.T, C = CB.Chess, E = CB.Engine, B = CB.Brain, F = CB.Fish;

  test('Stockfish: info lines become scores in the built-in engine\'s units', () => {
    const x = B.parseInfo('info depth 12 seldepth 18 multipv 2 score cp -35 nodes 9100 nps 300000 hashfull 3 tbhits 0 time 30 pv e7e5 g1f3 b8c6');
    eq([x.multipv, x.depth, x.uci, x.score, x.pv.length], [2, 12, 'e7e5', -35, 3]);
    const win = B.parseInfo('info depth 20 multipv 1 score mate 3 nodes 1 pv d1h5 g7g6 h5f7');
    eq(win.score, E.MATE - 5, 'mate in 3 is five plies away');
    eq(E.formatScore(win.score), '#3');
    const loss = B.parseInfo('info depth 20 score mate -2 nodes 1 pv e8f8 d1d8');
    eq(loss.score, -(E.MATE - 4), 'mated in 2 is four plies away');
    eq(E.formatScore(loss.score), '-#2');
    eq(loss.multipv, 1, 'no multipv means line 1');
  });
  test('Stockfish: guesses and chatter are not results', () => {
    eq(B.parseInfo('info depth 9 multipv 1 score cp 40 lowerbound nodes 10 pv e2e4'), null);
    eq(B.parseInfo('info depth 9 multipv 1 score cp 40 upperbound nodes 10 pv e2e4'), null);
    eq(B.parseInfo('info string NNUE evaluation using nn-37f18f62d772.nnue'), null);
    eq(B.parseInfo('info depth 1 currmove e2e4 currmovenumber 1'), null);
    eq(B.parseInfo('uciok'), null);
    eq(B.parseBest('bestmove e2e4 ponder e7e5'), 'e2e4');
    eq(B.parseBest('bestmove a7a8q'), 'a7a8q');
    eq(B.parseBest('bestmove (none)'), null);
  });
  test('Stockfish: ten strength levels, 9 and 10 only with Stockfish', () => {
    eq(E.LEVELS.length - 1, 10);
    for (let i = 2; i <= 10; i++) ok(E.LEVELS[i].elo > E.LEVELS[i - 1].elo, 'stronger at level ' + i);
    for (let i = 1; i <= 8; i++) {
      const F = E.LEVELS[i].fish;
      ok(F && F.depth >= 1 && F.noise > 0, 'level ' + i + ' adds noise to a short Stockfish search');
      if (i > 1) ok(F.depth >= E.LEVELS[i - 1].fish.depth && F.noise < E.LEVELS[i - 1].fish.noise, 'level ' + i + ' searches deeper or as deep, with less noise');
    }
    for (const lv of [9, 10]) ok(!E.LEVELS[lv].fish.depth && !E.LEVELS[lv].fish.noise && E.LEVELS[lv].fish.ms > 0, 'level ' + lv + ' is Stockfish with only a time limit');
    ok(E.LEVELS[10].fish.ms > E.LEVELS[9].fish.ms, 'level 10 thinks longer');
    ok(E.LEVELS[9].fishOnly && E.LEVELS[10].fishOnly && !E.LEVELS[8].fishOnly, 'only 9 and 10 need Stockfish');
    eq(E.BUILTIN_MAX, 8);
  });
  test('Stockfish: the built-in engine plays when Stockfish isn\'t wanted', async () => {
    const pos = C.parseFEN('4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1');
    eq(B.force, 'builtin', 'the tests run on the built-in engine');
    ok(!B.active(), 'not Stockfish');
    eq(B.name(), 'the built-in engine');
    eq(B.label(), 'Bot');
    eq(C.san(pos, await B.pick(pos, 4)), 'Rxd5', 'it takes the free queen');
    eq(C.san(pos, await B.best(pos)), 'Rxd5', 'and hints it');
    eq(await B.candidates(pos, 4), null, 'Claude gets the built-in list instead');
    const start = C.parseFEN(C.START), legal = new Set(C.legalMoves(start).map(C.uci));
    ok(legal.has(C.uci(await B.pick(start, 10))), 'level 10 without Stockfish plays a legal move (like level 8)');
  });
  test('Stockfish: where it can\'t run, it says so and the built-in engine plays', async () => {
    const was = B.force;
    B.force = 'stockfish';
    try {
      if (!F.supported()) {          // Node: no workers
        ok(!B.active(), 'not active without workers');
        eq(await F.load(), false, 'load gives up at once');
        eq(F.status, 'failed');
        const pos = C.parseFEN('4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1');
        eq(C.san(pos, await B.pick(pos, 4)), 'Rxd5', 'the built-in engine played');
      } else ok(B.wanted(), 'a browser: wanted, and the UI tests try the real engine');
    } finally { B.force = was; }
  });
})();
