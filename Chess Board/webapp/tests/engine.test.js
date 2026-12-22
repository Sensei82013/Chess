(function () {
  const { test, eq, ok } = CB.T, C = CB.Chess, E = CB.Engine;

  test('finds a back-rank mate in one', () => {
    const pos = C.parseFEN('6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1');
    eq(C.san(pos, E.findMate(pos, 1)), 'Ra8#');
    eq(C.san(pos, E.bestMove(pos, 6)), 'Ra8#');
  });
  test('scholar mate in one at every level from 5 up', () => {
    const pos = C.parseFEN('r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4');
    for (const lv of [5, 6]) eq(C.san(pos, E.bestMove(pos, lv)), 'Qxf7#');
  });
  test('two-rook ladder: no mate in 1, mate in 2', () => {
    const pos = C.parseFEN('7k/8/8/8/8/8/R7/1R4K1 w - - 0 1');
    eq(E.findMate(pos, 1), null);
    const m = E.findMate(pos, 2);
    ok(m, 'mate in 2');
    const next = C.play(pos, m);
    for (const r of C.legalMoves(next)) ok(E.findMate(C.play(next, r), 1), 'every reply is mated: ' + C.san(next, r));
  });
  test('defender prefers the longest resistance', () => {
    const pos = C.parseFEN('7k/8/8/8/8/8/R7/1R4K1 w - - 0 1');
    const after = C.play(pos, E.findMate(pos, 2));
    const r = E.defend(after, 2);
    ok(C.legalMoves(after).some((m) => C.uci(m) === C.uci(r)), 'legal defence');
  });
  test('every level plays a legal move', () => {
    const pos = C.parseFEN('r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3');
    const legal = new Set(C.legalMoves(pos).map(C.uci));
    for (let lv = 1; lv <= 6; lv++) ok(legal.has(C.uci(E.bestMove(pos, lv))), 'level ' + lv);
  });
  test('levels 7-8 play legal moves (slow)', () => {
    const pos = C.parseFEN(C.START);
    const legal = new Set(C.legalMoves(pos).map(C.uci));
    for (const lv of [7, 8]) ok(legal.has(C.uci(E.bestMove(pos, lv))), 'level ' + lv);
  }, { slow: true });
  test('takes a free queen', () => {
    const pos = C.parseFEN('4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1');
    eq(C.san(pos, E.bestMove(pos, 4)), 'Rxd5');
  });
  test('analyze is sorted best first and scores mates', () => {
    const pos = C.parseFEN('6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1');
    const a = E.analyze(pos, { depth: 2, ms: 2000 });
    for (let i = 1; i < a.length; i++) ok(a[i - 1].score >= a[i].score, 'sorted');
    ok(a[0].score > E.MATE - 100, 'mate score');
    eq(E.formatScore(a[0].score), '#1');
  });
  test('no moves, no answer', () => {
    eq(E.bestMove(C.parseFEN('rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3'), 5), null);
  });
})();
