/* Tutoring: the lessons and the rules that score them. No DOM.
 *
 * Built like Duolingo's chess course: a path of units, each a few short lessons of
 * 4-6 puzzles; hearts for mistakes, XP, a daily streak, stars per lesson, and the
 * puzzles you missed come back in a review. Every puzzle is a forced mate in n,
 * checked by the engine (tests/tutor.test.js), so any move that keeps the mate on
 * counts, not one fixed answer.
 *
 * The endgame puzzles were found by a seeded search over random positions with the
 * engine's mate prover (exact depth); the patterns are the classics.
 */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};
  const C = CB.Chess, E = CB.Engine;

  const P = (fen, name = '') => ({ fen, name });
  const UNITS = [
    {
      id: 'u1', title: 'First mates', blurb: 'Checkmate in one move with the big pieces.', n: 1,
      lessons: [
        { id: 'u1-queen', title: 'Queen and king', icon: 'Q',
          tip: 'The queen gives check; your king guards the squares next to her so the enemy king can’t take her or slip out.',
          puzzles: [P('8/4Q3/8/8/8/8/2K5/k7 w - - 0 1'), P('k7/8/K5Q1/8/8/8/8/8 w - - 0 1'), P('8/8/8/1Q6/8/4K3/8/3k4 w - - 0 1'), P('6k1/8/5QK1/8/8/8/8/8 w - - 0 1'), P('8/8/8/8/1Q6/6K1/8/6k1 w - - 0 1')] },
        { id: 'u1-rook', title: 'Rook and king', icon: 'R',
          tip: 'Pin the king to the edge: the rook checks along the edge, your king stands in front to cover the escape row.',
          puzzles: [P('8/6R1/8/8/k1K5/8/8/8 w - - 0 1'), P('8/5K1k/8/8/6R1/8/8/8 w - - 0 1'), P('8/8/8/8/8/6K1/4R3/7k w - - 0 1'), P('4R3/8/8/8/8/1K6/8/1k6 w - - 0 1'), P('k7/2R5/K7/8/8/8/8/8 w - - 0 1')] },
        { id: 'u1-rooks', title: 'Two rooks', icon: 'R',
          tip: 'One rook holds a row, the other checks on the next one. No king needed.',
          puzzles: [P('2R5/8/8/8/8/2K4R/8/2k5 w - - 0 1'), P('8/1R6/8/8/k7/8/1R6/2K5 w - - 0 1'), P('1k6/8/1K2RR2/8/8/8/8/8 w - - 0 1'), P('3k4/1R4R1/8/2K5/8/8/8/8 w - - 0 1'), P('3K4/2R5/8/8/8/6R1/8/7k w - - 0 1')] },
        { id: 'u1-back', title: 'The back rank', icon: 'door',
          tip: 'A king behind its own pawns has no way out. A rook or queen on that last row is mate.',
          puzzles: [P('6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1'), P('3r2k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1'), P('1k6/ppp5/8/8/8/8/5PPP/4R1K1 w - - 0 1'), P('6k1/5ppp/8/8/8/8/1q3PPP/3R2K1 w - - 0 1'), P('r5k1/5ppp/8/8/8/8/5PPP/6K1 b - - 0 1', 'Now as Black')] },
      ],
    },
    {
      id: 'u2', title: 'Famous patterns', blurb: 'Mates with names. Learn the picture, spot it in your games.', n: 1,
      lessons: [
        { id: 'u2-smother', title: 'Smothered mate', icon: 'N',
          tip: 'The king is walled in by its own pieces. A knight check can’t be blocked.',
          puzzles: [P('6rk/6pp/8/6N1/8/8/8/6K1 w - - 0 1'), P('kr6/pp6/8/1N6/8/8/8/1K6 w - - 0 1'), P('6rk/6pp/8/4N3/8/8/8/6K1 w - - 0 1'), P('6k1/8/8/8/6n1/8/6PP/6RK b - - 0 1', 'Now as Black'), P('1k6/8/8/8/1n6/8/PP6/KR6 b - - 0 1', 'Now as Black')] },
        { id: 'u2-arabian', title: 'Arabian mate', icon: 'camel',
          tip: 'Rook next to the cornered king, knight guarding the rook and the last square. One of the oldest mates on record.',
          puzzles: [P('7k/R7/5N2/8/8/8/8/6K1 w - - 0 1'), P('k7/7R/2N5/8/8/8/8/1K6 w - - 0 1'), P('7k/8/5N2/8/8/8/8/6RK w - - 0 1'), P('6k1/8/8/8/8/5n2/r7/7K b - - 0 1', 'Now as Black')] },
        { id: 'u2-boden', title: 'Boden’s mate', icon: 'xcross',
          tip: 'Two bishops on crossing diagonals: one checks, the other covers the escape squares.',
          puzzles: [P('2kr4/3p4/8/8/5B2/8/8/5BK1 w - - 0 1', 'Boden, 1853'), P('4rk2/4p3/8/8/2B5/8/8/1KB5 w - - 0 1'), P('5bk1/8/8/5b2/8/8/3P4/2KR4 b - - 0 1', 'Now as Black'), P('1kb5/8/8/2b5/8/8/4P3/4RK2 b - - 0 1', 'Now as Black')] },
        { id: 'u2-traps', title: 'Early traps', icon: 'trap',
          tip: 'f7 and h7 are guarded only by the king. Queen plus a helper on them is mate.',
          puzzles: [P('r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4', 'Scholar’s mate'), P('rnbqkbnr/pppp1ppp/8/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 2 3'), P('r1bq1rk1/pppp1ppp/2n5/8/8/3B3Q/PPPP1PPP/RNB1K2R w KQ - 0 1', 'The h7 square'), P('rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2', 'Fool’s mate, as Black')] },
      ],
    },
    {
      id: 'u3', title: 'Mate in two', blurb: 'One quiet or sharp move first, then the mate. The defence fights back.', n: 2,
      lessons: [
        { id: 'u3-queen', title: 'Queen, two moves', icon: 'Q',
          tip: 'Take squares away first. Watch out for stalemate: the king must always have a move until the mate.',
          puzzles: [P('8/8/8/4Q3/8/5K2/8/6k1 w - - 0 1'), P('8/k7/3K4/8/8/8/1Q6/8 w - - 0 1'), P('8/8/8/8/6K1/8/Q7/6k1 w - - 0 1'), P('4k3/8/8/3K4/8/8/7Q/8 w - - 0 1'), P('8/4K2k/8/8/8/8/8/4Q3 w - - 0 1')] },
        { id: 'u3-ladder', title: 'The ladder', icon: 'ladder',
          tip: 'Rooks take turns: check, step up, check. Keep them away from the king so it can’t take one.',
          puzzles: [P('8/2k5/5R2/8/8/7R/2K5/8 w - - 0 1'), P('2k5/3R4/1K3R2/8/8/8/8/8 w - - 0 1'), P('6k1/8/5K2/8/8/8/1R6/5R2 w - - 0 1'), P('2R5/8/8/5K2/8/k7/1R6/8 w - - 0 1'), P('8/7k/8/7K/4R3/8/1R6/8 w - - 0 1')] },
        { id: 'u3-sac', title: 'Sacrifice first', icon: 'boom',
          tip: 'Give up the queen to drag a defender away, then mate with what is left.',
          puzzles: [P('r6k/6pp/7N/8/8/1Q6/6PP/6K1 w - - 0 1', 'Philidor’s smothered mate'), P('4kb1r/p2n1ppp/4q3/4p1B1/4P3/1Q6/PPP2PPP/2KR4 w k - 1 16', 'Morphy, the Opera Game, 1858'), P('2kr4/ppp2ppp/1q6/4p3/4P1b1/4Q3/P2N1PPP/4KB1R b K - 0 1', 'The Opera Game, as Black'),P('6k1/6pp/1q6/8/8/7n/6PP/R6K b - - 0 1', 'Philidor, as Black')] },
      ],
    },
  ];

  // ---- judging a move: any move that keeps a forced mate on is right ----
  // left = moves the solver still has, counting this one. Returns 'mate', 'good' or 'wrong'.
  function judge(before, move, left) {
    const after = C.play(before, move);
    const st = C.status(after);
    if (st === 'mate') return 'mate';
    if (left <= 1) return 'wrong';
    const replies = C.legalMoves(after);
    if (!replies.length) return 'wrong';                 // stalemate
    return replies.every((r) => E.findMate(C.play(after, r), left - 1)) ? 'good' : 'wrong';
  }
  // the exact mate depth (1..max) or 0
  function mateDepth(pos, max = 3) { for (let n = 1; n <= max; n++) if (E.findMate(pos, n)) return n; return 0; }

  // ---- hearts, XP, stars, streak ----
  const HEART_MS = 20 * 60 * 1000, HEARTS = 5;
  function refill(pr, now = Date.now()) {
    if (pr.hearts >= HEARTS) { pr.hearts = HEARTS; pr.heartsAt = now; return pr; }
    if (!pr.heartsAt) pr.heartsAt = now;
    while (pr.hearts < HEARTS && now - pr.heartsAt >= HEART_MS) { pr.hearts++; pr.heartsAt += HEART_MS; }
    if (pr.hearts >= HEARTS) pr.heartsAt = now;
    return pr;
  }
  function loseHeart(pr, now = Date.now()) {
    refill(pr, now);
    if (pr.hearts >= HEARTS) pr.heartsAt = now;
    pr.hearts = Math.max(0, pr.hearts - 1);
    return pr.hearts;
  }
  const nextHeartIn = (pr, now = Date.now()) => (pr.hearts >= HEARTS ? 0 : Math.max(0, pr.heartsAt + HEART_MS - now));
  function stars(mistakes, hints) { const slips = mistakes + hints; return slips === 0 ? 3 : slips <= 2 ? 2 : 1; }
  function puzzleXP({ misses, hintLevel, shown }) { return shown ? 0 : misses === 0 && hintLevel === 0 ? 10 : 5; }
  const dayKey = (t = Date.now()) => { const d = new Date(t); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
  function bumpStreak(pr, now = Date.now()) {
    const today = dayKey(now), yesterday = dayKey(now - 86400000);
    if (pr.lastDay === today) return pr.streak;
    pr.streak = pr.lastDay === yesterday ? (pr.streak || 0) + 1 : 1;
    pr.lastDay = today;
    return pr.streak;
  }
  // a streak that was not kept up shows as 0 (it isn't stored until the next lesson)
  const liveStreak = (pr, now = Date.now()) => (pr.lastDay === dayKey(now) || pr.lastDay === dayKey(now - 86400000) ? pr.streak || 0 : 0);

  // ---- the path ----
  const all = () => UNITS.flatMap((u) => u.lessons.map((l) => Object.assign({ unit: u }, l)));
  const find = (id) => all().find((l) => l.id === id);
  // a lesson opens when the one before it has at least one star
  function unlocked(id, lessons) {
    const list = all(), i = list.findIndex((l) => l.id === id);
    return i <= 0 || !!(lessons[list[i - 1].id] && lessons[list[i - 1].id].stars > 0);
  }
  const nFor = (lesson) => lesson.unit.n;

  // A set-up step (Table.setupStep) in words the board has clips for:
  // "Black king to a1.", "White king from e1 to a3.", "Take the white queen off d4."
  function stepText(st) {
    const C = CB.Chess;
    if (st.all) return CB.Speech.SETUP_CLEAR;
    const name = st.piece === 'x' ? 'piece' : `${C.colorOf(st.piece) === 'w' ? 'white' : 'black'} ${C.NAMES[st.piece.toLowerCase()]}`;
    if (st.off) return `Take the ${name} off ${C.sqName(st.sq)}.`;
    return `${name[0].toUpperCase()}${name.slice(1)} ${st.from == null ? '' : `from ${C.sqName(st.from)} `}to ${C.sqName(st.sq)}.`;
  }

  CB.Lessons = { stepText, UNITS, judge, mateDepth, refill, loseHeart, nextHeartIn, stars, puzzleXP, bumpStreak, liveStreak, dayKey, all, find, unlocked, nFor, HEARTS, HEART_MS };
})();
