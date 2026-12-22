(function () {
  const { test, eq, ok } = CB.T, C = CB.Chess;
  const KIWI = 'r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1';
  const POS3 = '8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1';
  const POS4 = 'r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1';
  const POS5 = 'rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8';
  const perft = (fen, d) => C.perft(C.parseFEN(fen), d);

  test('perft start position 1-3', () => { eq(perft(C.START, 1), 20); eq(perft(C.START, 2), 400); eq(perft(C.START, 3), 8902); });
  test('perft kiwipete 1-2 (castling, pins, en passant)', () => { eq(perft(KIWI, 1), 48); eq(perft(KIWI, 2), 2039); });
  test('perft position 3 1-3 (en passant pins)', () => { eq(perft(POS3, 1), 14); eq(perft(POS3, 2), 191); eq(perft(POS3, 3), 2812); });
  test('perft position 4 1-2 (promotions)', () => { eq(perft(POS4, 1), 6); eq(perft(POS4, 2), 264); });
  test('perft position 5 1-2', () => { eq(perft(POS5, 1), 44); eq(perft(POS5, 2), 1486); });
  test('perft deep (slow)', () => { eq(perft(KIWI, 3), 97862); eq(perft(POS3, 4), 43238); eq(perft(POS4, 3), 9467); eq(perft(POS5, 3), 62379); eq(perft(C.START, 4), 197281); }, { slow: true });

  test('FEN round trip', () => { for (const f of [C.START, KIWI, POS3, POS4, POS5]) eq(C.toFEN(C.parseFEN(f)), f); });
  test('bad FEN is rejected', () => {
    for (const f of ['', 'rnbqkbnr/pppppppp/8/8 w - - 0 1', 'rnbqkbnr/ppppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1']) {
      let threw = false; try { C.parseFEN(f); } catch (e) { threw = true; }
      ok(threw, 'accepted ' + f);
    }
  });
  test('SAN round trip on every legal move', () => {
    for (const f of [C.START, KIWI, POS3, POS4, POS5]) {
      const pos = C.parseFEN(f);
      for (const m of C.legalMoves(pos)) {
        const s = C.san(pos, m), back = C.moveFromSAN(pos, s);
        ok(back && C.uci(back) === C.uci(m), `${f}: ${s} came back as ${back && C.uci(back)}`);
      }
    }
  });
  test('SAN details: castling, disambiguation, promotion, mate', () => {
    const k = C.parseFEN(KIWI);
    const sans = C.legalMoves(k).map((m) => C.san(k, m));
    ok(sans.includes('O-O') && sans.includes('O-O-O'), 'castles');
    ok(sans.includes('Nxf7') || sans.includes('Nexf7'), 'knight capture');
    const p4 = C.parseFEN(POS4), s4 = C.legalMoves(p4).map((m) => C.san(p4, m));
    ok(s4.includes('O-O') || s4.includes('Kh1'), 'pos4 king moves');
    const promo = C.parseFEN('8/P7/8/8/8/8/8/k6K w - - 0 1');
    ok(C.legalMoves(promo).map((m) => C.san(promo, m)).includes('a8=Q+'), 'promotion with check');
    const fool = new C.Game();
    ['f3', 'e5', 'g4'].forEach((m) => fool.play(m));
    eq(fool.play('Qh4').san, 'Qh4#');
  });
  test('status: mate, stalemate, insufficient, fifty', () => {
    eq(C.status(C.parseFEN('rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3')), 'mate');
    eq(C.status(C.parseFEN('7k/5Q2/6K1/8/8/8/8/8 b - - 0 1')), 'stalemate');
    eq(C.status(C.parseFEN('8/8/4k3/8/8/4K3/8/8 w - - 0 1')), 'insufficient');
    eq(C.status(C.parseFEN('8/8/4k3/8/8/4KN2/8/8 w - - 0 1')), 'insufficient');
    eq(C.status(C.parseFEN('8/8/4k3/8/8/4K3/4R3/8 w - - 100 80')), 'fifty');
    eq(C.status(C.parseFEN('4k3/8/8/8/8/8/8/4K2R w K - 0 1')), 'play');
  });
  test('game: en passant, castling rights, undo, PGN, repetition', () => {
    const g = new C.Game();
    for (const m of ['e4', 'a6', 'e5', 'd5']) ok(g.play(m), m);
    eq(g.play('exd6').move.flag, 'ep');
    ok(!g.pos.b[C.sqIndex('d5')], 'ep victim gone');
    g.undo();
    ok(g.pos.b[C.sqIndex('d5')] === 'p', 'undo restores');
    eq(g.play('Ke2') && g.pos.castle, 'kq');
    ok(g.pgn().includes('1. e4 a6 2. e5 d5 3. Ke2'), g.pgn());
    const r = new C.Game();
    for (let i = 0; i < 2; i++) for (const m of ['Nf3', 'Nf6', 'Ng1', 'Ng8']) r.play(m);
    eq(r.status(), 'repetition');
    eq(r.result(), '1/2-1/2');
    ok(!new C.Game().play('e5'), 'illegal move refused');
  });
  test('rook capture removes castling right', () => {
    const g = new C.Game('r3k2r/8/8/8/8/8/6B1/R3K2R w KQkq - 0 1');
    g.play('Bxa8');
    eq(g.pos.castle, 'KQk');
  });
})();
