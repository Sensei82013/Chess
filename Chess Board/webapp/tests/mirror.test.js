(function () {
  const { test, eq, ok } = CB.T, M = CB.Mirror, C = CB.Chess;
  test('masks and pieces read from the board state', () => {
    eq(M.maskSquares('0000000000000001'), [0]);
    eq(M.maskSquares('8000000000000010'), [4, 63]);
    eq(M.maskSquares(''), []);
    const sq = Array.from({ length: 64 }, (_, i) => ({ p: i === 0 ? 'R' : i === 63 ? '?' : '' }));
    const pcs = M.boardPieces({ sq });
    eq([pcs[0], pcs[1], pcs[63]], ['R', null, '?']);
  });
  test('a move on the board becomes the table move; the opponent move lands', () => {
    const t = new CB.Table();
    t.newGame({ mode: 'bot', userColor: 'w', quiet: true });
    const mv = [];
    t.userMove = (m) => { mv.push(C.uci(m)); t.game.play(m); };
    const after = C.play(t.game.pos, C.moveFromSAN(t.game.pos, 'e4'));
    M.follow(t, M.placement(after));
    eq(mv, ['e2e4']);
    M.follow(t, M.placement(t.game.pos));   // nothing changed
    eq(mv.length, 1);
  });
})();
