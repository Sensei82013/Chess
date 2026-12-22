(function () {
  const { test, eq, ok } = CB.T, S = CB.Speech;
  test('SAN to spoken words', () => {
    const cases = {
      Nf3: 'Knight to f3', e4: 'Pawn to e4', exd5: 'e pawn takes d5', 'O-O': 'Castles kingside', 'O-O-O+': 'Castles queenside, check',
      'Qxe7#': 'Queen takes e7, checkmate', 'e8=Q+': 'Pawn to e8, promotes to queen, check', Nbd7: 'Knight from b to d7',
      R1e2: 'Rook from 1 to e2', 'Kxf2?': 'King takes f2', 'bxa8=N': 'b pawn takes a8, promotes to knight',
    };
    for (const [san, words] of Object.entries(cases)) eq(S.sanToWords(san), words, san);
  });
  test('every spoken move uses only clip words', () => {
    const C = CB.Chess, words = new Set(S.CLIP_WORDS.flatMap((w) => w.split(' ')));
    const pos = C.parseFEN('r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1');
    for (const m of C.legalMoves(pos)) {
      for (const w of S.sanToWords(C.san(pos, m)).toLowerCase().replace(/,/g, '').split(/\s+/)) {
        const parts = /^[a-h][1-8]$/.test(w) ? [w[0], w[1]] : [w];
        for (const p of parts) ok(words.has(p), `"${p}" in ${C.san(pos, m)} has no clip`);
      }
    }
  });
  test('bleeps: segments and display', () => {
    eq(S.segments('Oh [bleep:hell] no').length, 3);
    eq(S.display('Oh [bleep:hell] no', true), 'Oh h*** no');
    eq(S.display('Oh [bleep:hell] no', false), 'Oh hell no');
    eq(S.display('plain'), 'plain');
  });
})();
