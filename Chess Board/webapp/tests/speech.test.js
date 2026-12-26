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
  test('every set-up instruction uses only clips the board can string together', () => {
    const C = CB.Chess, T = CB.Lessons, clips = new Set(S.CLIP_WORDS);
    // like voicepack.c: the longest clip first, at most 3 words; squares have clips of their own
    const resolves = (text) => {
      const w = text.toLowerCase().replace(/[^a-z0-9 ]/g, '').split(' ');
      for (let i = 0; i < w.length;) {
        const n = [3, 2, 1].find((k) => i + k <= w.length && (clips.has(w.slice(i, i + k).join(' ')) || (k === 1 && /^[a-h][1-8]$/.test(w[i]))));
        if (!n) return false;
        i += n;
      }
      return true;
    };
    for (const piece of 'KQRBNPkqrbnpx') for (const sq of [0, 37, 63]) {
      for (const st of [{ piece, sq, from: null, off: true }, ...(piece === 'x' ? [] : [{ piece, sq, from: null }, { piece, sq, from: 12 }])]) {
        ok(resolves(T.stepText(st)), `no clips for "${T.stepText(st)}"`);
      }
    }
    eq(T.stepText({ piece: 'k', sq: C.sqIndex('a1'), from: null }), 'Black king to a1.');
    eq(T.stepText({ piece: 'K', sq: C.sqIndex('a3'), from: C.sqIndex('e1') }), 'White king from e1 to a3.');
    eq(T.stepText({ piece: 'x', sq: C.sqIndex('b2'), off: true }), 'Take the piece off b2.');
  });
  test('bleeps: segments and display', () => {
    eq(S.segments('Oh [bleep:hell] no').length, 3);
    eq(S.display('Oh [bleep:hell] no', true), 'Oh h*** no');
    eq(S.display('Oh [bleep:hell] no', false), 'Oh hell no');
    eq(S.display('plain'), 'plain');
  });
  test('picks a natural voice that fits the personality, robotic ones last', () => {
    const S = CB.Speech;
    const v = (name, lang) => ({ name, lang });
    const list = [v('Microsoft David - English (United States)', 'en-US'), v('Microsoft Zira - English (United States)', 'en-US'),
      v('Microsoft Sonia Online (Natural) - English (United Kingdom)', 'en-GB'), v('Microsoft Guy Online (Natural) - English (United States)', 'en-US'),
      v('Google Deutsch', 'de-DE'), v('Bad News', 'en-US')];
    eq(S.chooseVoice(list, { gender: 'f', accent: 'GB' }).name, list[2].name);
    eq(S.chooseVoice(list, { gender: 'm', accent: 'US' }).name, list[3].name);
    eq(S.chooseVoice(list, {}, 'Microsoft Zira - English (United States)').name, list[1].name, 'a chosen voice wins');
    ok(S.voiceScore(list[4]) < 0 && S.voiceScore(list[5]) < S.voiceScore(list[0]));
    eq(S.chooseVoice(list.slice(0, 2), { gender: 'f' }).name, list[1].name, 'basic voices still matched by gender');
    for (const p of CB.Personas.list) ok(p.voice.want && p.voice.pitch >= 0.9 && p.voice.pitch <= 1.1, p.id + ' voice');
  });
  test('natural voices: one per personality, long lines split by sentence', () => {
    const S = CB.Speech;
    const ok_ = new Set(['af_heart', 'af_bella', 'af_nicole', 'af_aoede', 'af_kore', 'af_sarah', 'bf_emma', 'bf_isabella', 'am_michael', 'am_fenrir', 'am_puck', 'bm_george', 'bm_fable']);
    for (const p of CB.Personas.list) ok(ok_.has(p.voice.kokoro), p.id + ' has a good Kokoro voice: ' + p.voice.kokoro);
    eq(S.splitSentences('Knight to g4.'), ['Knight to g4.']);
    eq(S.splitSentences('Knight to g4. Bold. That knight is going places, my friend.'), ['Knight to g4. Bold.', 'That knight is going places, my friend.']);
    eq(S.Natural.status, 'off', 'nothing downloads until switched on');
    ok(/kokoro-js@\d+\.\d+\.\d+\//.test(S.KOKORO_URL), 'library version pinned');
  });
})();
