(function () {
  const { test, eq, ok } = CB.T, C = CB.Chess, E = CB.Engine, L = CB.Lessons;

  test('lessons are well formed: unique ids, 4-6 puzzles, tips', () => {
    const ids = new Set(), fens = new Set();
    for (const u of L.UNITS) {
      ok(u.lessons.length >= 3, u.id + ' lessons');
      for (const l of u.lessons) {
        ok(!ids.has(l.id), 'duplicate ' + l.id); ids.add(l.id);
        ok(l.puzzles.length >= 4 && l.puzzles.length <= 6, `${l.id}: ${l.puzzles.length} puzzles`);
        ok(l.tip && CB.Pix.S[l.icon] && l.title, l.id + ' needs a title, a pixel icon and a tip');
        for (const p of l.puzzles) { ok(!fens.has(p.fen), 'puzzle used twice: ' + p.fen); fens.add(p.fen); }
      }
    }
    ok(fens.size >= 45, 'puzzles: ' + fens.size);
  });
  test('every puzzle is a legal position with a forced mate of exactly its depth', () => {
    for (const l of L.all()) for (const p of l.puzzles) {
      const pos = C.parseFEN(p.fen), n = l.unit.n;
      ok(!C.inCheck(Object.assign({}, pos, { turn: C.other(pos.turn) })), `${l.id}: side not to move is in check: ${p.fen}`);
      eq(C.status(pos), C.inCheck(pos) ? 'check' : 'play', `${l.id}: ${p.fen}`);
      ok(E.findMate(pos, n), `${l.id}: no mate in ${n}: ${p.fen}`);
      if (n > 1) ok(!E.findMate(pos, n - 1), `${l.id}: already a mate in ${n - 1}: ${p.fen}`);
    }
  });
  test('judge: the mate, a move that keeps it on, a wrong move, stalemate', () => {
    const back = C.parseFEN('6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1');
    eq(L.judge(back, C.moveFromSAN(back, 'Ra8'), 1), 'mate');
    eq(L.judge(back, C.moveFromSAN(back, 'Ra7'), 1), 'wrong');
    const ladder = C.parseFEN('6k1/8/5K2/8/8/8/1R6/5R2 w - - 0 1');
    const key = E.findMate(ladder, 2);
    eq(L.judge(ladder, key, 2), 'good');
    // every reply to the key move still loses to a mate in one
    const after = C.play(ladder, key);
    for (const r of C.legalMoves(after)) eq(L.judge(C.play(after, r), E.findMate(C.play(after, r), 1), 1), 'mate');
    const stale = C.parseFEN('7k/8/6K1/8/8/8/8/5Q2 w - - 0 1');
    eq(L.judge(stale, C.moveFromSAN(stale, 'Qf7'), 2), 'wrong');
  });
  test('hearts: lose one, come back every 20 minutes, never above 5', () => {
    const t0 = 1e12, pr = { hearts: 5, heartsAt: 0 };
    eq(L.loseHeart(pr, t0), 4);
    eq(L.loseHeart(pr, t0 + 1000), 3);
    L.refill(pr, t0 + L.HEART_MS - 1); eq(pr.hearts, 3);
    L.refill(pr, t0 + L.HEART_MS); eq(pr.hearts, 4);
    L.refill(pr, t0 + 10 * L.HEART_MS); eq(pr.hearts, 5);
    eq(L.nextHeartIn(pr, t0), 0);
    for (let i = 0; i < 7; i++) L.loseHeart(pr, t0 + 11 * L.HEART_MS);
    eq(pr.hearts, 0);
  });
  test('stars, XP and the daily streak', () => {
    eq([L.stars(0, 0), L.stars(1, 1), L.stars(2, 1)], [3, 2, 1]);
    eq([L.puzzleXP({ misses: 0, hintLevel: 0 }), L.puzzleXP({ misses: 1, hintLevel: 0 }), L.puzzleXP({ misses: 3, hintLevel: 0, shown: true })], [10, 5, 0]);
    const day = 86400000, t0 = new Date(2026, 11, 20, 12).getTime(), pr = { streak: 0, lastDay: '' };
    eq(L.bumpStreak(pr, t0), 1);
    eq(L.bumpStreak(pr, t0 + 3600000), 1);
    eq(L.bumpStreak(pr, t0 + day), 2);
    eq(L.liveStreak(pr, t0 + 2 * day), 2);
    eq(L.liveStreak(pr, t0 + 3 * day), 0);
    eq(L.bumpStreak(pr, t0 + 3 * day), 1);
  });
  test('the path opens one lesson at a time', () => {
    const list = L.all();
    ok(L.unlocked(list[0].id, {}), 'first is open');
    ok(!L.unlocked(list[1].id, {}), 'second waits');
    ok(L.unlocked(list[1].id, { [list[0].id]: { stars: 1 } }), 'one star opens the next');
    eq(L.find(list[3].id).unit.id, 'u1');
  });
})();
