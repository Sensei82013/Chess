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

  // A made-up board: what it is told, and the state it reports
  function board(tiles = ['A1-D4', 'E1-H4', 'A5-D8', 'E5-H8'], here = tiles) {
    const m = Object.create(M), sent = [], t = new CB.Table();
    Object.assign(m, { app: { table: t }, sending: null, lastGuide: null, quiet: false, astray: 0,
      link: { kind: 'real', cmd: async (l) => { await new Promise((r) => setTimeout(r, l.startsWith('fen') ? 15 : 1)); sent.push(l); } } });
    m.hook(t);
    const state = (pieces, fen) => ({ fen, tiles: tiles.map((name) => ({ name, present: here.includes(name) ? 1 : 0 })), sq: Array.from({ length: 64 }, (_, i) => ({ p: pieces[C.sqName(i)] || '' })) });
    return { m, t, sent, state, sync: async () => { await m.sending; await m.sending; } };
  }
  const target = (o) => { const b = new Array(64).fill(null); for (const k in o) b[C.sqIndex(k)] = o[k]; return b; };

  test('guided set-up: the board gets the position, then each step once, in that order', async () => {
    const { m, t, sent, state, sync } = board();
    let done = false;
    t.startSetup(target({ a1: 'k', a3: 'K' }), () => { done = true; }, { clear: false, guide: true });
    t.phys = new Array(64).fill(null); t.changed();
    const fen = C.toFEN(m.setupPos(t));
    m.apply(state({}, fen)); m.apply(state({}, fen));
    m.apply(state({ a1: 'k' }, fen));
    m.apply(state({ a1: 'k', c4: 'K' }, fen));
    await sync();
    ok(sent[0].startsWith('fen 8/8/8/8/8/K7/8/k7 '), 'the position first: ' + sent[0]);
    eq(sent.slice(-3), ['guide a1', 'guide a3', 'guide c4 a3']);
    m.apply(state({ a1: 'k', a3: 'K' }, fen));
    ok(done, 'set up on the board');
  });
  test('guided set-up: many squares go to the board as one mask', async () => {
    eq(M.squaresMask([0]), '0000000000000001'); eq(M.squaresMask([4, 63]), '8000000000000010');
    const all = Array.from({ length: 64 }, (_, i) => i).filter((i) => i % 3 === 0);
    eq(M.maskSquares(M.squaresMask(all)), all);
    const { t, sent, sync } = board();
    t.phys = C.parseFEN(C.START).b.slice();
    t.startSetup(target({ a4: 'k' }), null, { clear: false, guide: true });
    await sync();
    ok(/^guide 0x[0-9a-f]{16}$/.test(sent[1]), sent[1]);
  });
  test('guided set-up: a board that restarted gets the position and the step again', async () => {
    const { m, t, sent, state, sync } = board();
    t.startSetup(target({ a1: 'k' }), null, { guide: true });
    await sync();
    const n = sent.length;
    for (let i = 0; i < 4; i++) m.apply(state({}, C.START));
    await sync();
    eq(sent.slice(n).map((x) => x.split(' ')[0]), ['fen', 'guide']);
  });
  test('set-up with a tile missing: its pieces count as placed', () => {
    const { m, t, state } = board(undefined, ['A1-D4']);
    let done = false;
    t.startSetup(target({ a1: 'k', g8: 'K', h1: 'R' }), () => { done = true; }, { guide: true });
    const fen = C.toFEN(m.setupPos(t));
    m.apply(state({}, fen));
    eq([t.setupMissing(), t.setup.gone, C.sqName(t.setupStep().sq)], [1, 2, 'a1']);
    m.apply(state({ a1: 'k' }, fen));
    ok(done, 'one tile is enough for the squares it has');
  });
})();
