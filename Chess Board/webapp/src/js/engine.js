/* A small chess engine for the offline bot, hints, commentary and lesson checks.
 * Alpha-beta with quiescence, piece-square tables, iterative deepening with a
 * time limit, and a forced-mate search. No DOM. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};
  const C = CB.Chess;

  const VAL = { p: 100, n: 320, b: 330, r: 500, q: 900, k: 0 };
  const MATE = 100000;
  // Simplified Evaluation Function tables, white's view, rank 8 first
  const T = {
    p: [0,0,0,0,0,0,0,0, 50,50,50,50,50,50,50,50, 10,10,20,30,30,20,10,10, 5,5,10,25,25,10,5,5,
        0,0,0,20,20,0,0,0, 5,-5,-10,0,0,-10,-5,5, 5,10,10,-20,-20,10,10,5, 0,0,0,0,0,0,0,0],
    n: [-50,-40,-30,-30,-30,-30,-40,-50, -40,-20,0,0,0,0,-20,-40, -30,0,10,15,15,10,0,-30, -30,5,15,20,20,15,5,-30,
        -30,0,15,20,20,15,0,-30, -30,5,10,15,15,10,5,-30, -40,-20,0,5,5,0,-20,-40, -50,-40,-30,-30,-30,-30,-40,-50],
    b: [-20,-10,-10,-10,-10,-10,-10,-20, -10,0,0,0,0,0,0,-10, -10,0,5,10,10,5,0,-10, -10,5,5,10,10,5,5,-10,
        -10,0,10,10,10,10,0,-10, -10,10,10,10,10,10,10,-10, -10,5,0,0,0,0,5,-10, -20,-10,-10,-10,-10,-10,-10,-20],
    r: [0,0,0,0,0,0,0,0, 5,10,10,10,10,10,10,5, -5,0,0,0,0,0,0,-5, -5,0,0,0,0,0,0,-5,
        -5,0,0,0,0,0,0,-5, -5,0,0,0,0,0,0,-5, -5,0,0,0,0,0,0,-5, 0,0,0,5,5,0,0,0],
    q: [-20,-10,-10,-5,-5,-10,-10,-20, -10,0,0,0,0,0,0,-10, -10,0,5,5,5,5,0,-10, -5,0,5,5,5,5,0,-5,
        0,0,5,5,5,5,0,-5, -10,5,5,5,5,5,0,-10, -10,0,5,0,0,0,0,-10, -20,-10,-10,-5,-5,-10,-10,-20],
    k: [-30,-40,-40,-50,-50,-40,-40,-30, -30,-40,-40,-50,-50,-40,-40,-30, -30,-40,-40,-50,-50,-40,-40,-30, -30,-40,-40,-50,-50,-40,-40,-30,
        -20,-30,-30,-40,-40,-30,-30,-20, -10,-20,-20,-20,-20,-20,-20,-10, 20,20,0,0,0,0,20,20, 20,30,10,0,0,10,30,20],
    ke: [-50,-40,-30,-20,-20,-30,-40,-50, -30,-20,-10,0,0,-10,-20,-30, -30,-10,20,30,30,20,-10,-30, -30,-10,30,40,40,30,-10,-30,
         -30,-10,30,40,40,30,-10,-30, -30,-10,20,30,30,20,-10,-30, -30,-30,0,0,0,0,-30,-30, -50,-30,-30,-30,-30,-30,-30,-50],
  };
  const centerDist = (s) => Math.max(3 - (s & 7), (s & 7) - 4, 0) + Math.max(3 - (s >> 3), (s >> 3) - 4, 0);
  const kingDist = (a, b) => Math.max(Math.abs((a & 7) - (b & 7)), Math.abs((a >> 3) - (b >> 3)));

  // Score from white's point of view
  function evaluate(pos) {
    const b = pos.b;
    let score = 0, heavy = 0;
    const count = { w: 0, b: 0 };
    for (let s = 0; s < 64; s++) {
      const p = b[s]; if (!p) continue;
      const t = p.toLowerCase();
      if (t !== 'p' && t !== 'k') { heavy += VAL[t]; count[C.colorOf(p)] += VAL[t]; }
      else if (t === 'p') count[C.colorOf(p)] += VAL.p;
    }
    const endgame = heavy <= 2600;
    for (let s = 0; s < 64; s++) {
      const p = b[s]; if (!p) continue;
      const t = p.toLowerCase(), white = p !== t;
      const idx = white ? (7 - (s >> 3)) * 8 + (s & 7) : s;
      const table = t === 'k' && endgame ? T.ke : T[t];
      const v = VAL[t] + table[idx];
      score += white ? v : -v;
    }
    // Mop-up: drive a bare king to the edge and bring the other king close
    for (const side of ['w', 'b']) {
      const foe = C.other(side);
      if (count[foe] === 0 && count[side] >= VAL.r) {
        const ks = C.kingSq(b, side), kf = C.kingSq(b, foe);
        const bonus = 10 * centerDist(kf) + 4 * (14 - kingDist(ks, kf));
        score += side === 'w' ? bonus : -bonus;
      }
    }
    return score;
  }

  function order(moves) {
    return moves.sort((a, b) => score(b) - score(a));
    function score(m) {
      let s = 0;
      if (m.capture) s += 10 * VAL[m.capture.toLowerCase()] - VAL[m.piece.toLowerCase()] + 1000;
      if (m.promo) s += 900;
      return s;
    }
  }

  class Search {
    constructor(deadline) { this.deadline = deadline; this.nodes = 0; this.stop = false; }
    tick() {
      if ((++this.nodes & 1023) === 0 && Date.now() > this.deadline) this.stop = true;
      return this.stop;
    }
    quiesce(pos, alpha, beta, qd) {
      if (this.tick()) return 0;
      const stand = (pos.turn === 'w' ? 1 : -1) * evaluate(pos);
      if (stand >= beta) return beta;
      if (stand > alpha) alpha = stand;
      if (qd >= 6) return alpha;
      for (const m of order(C.legalMoves(pos, true))) {
        const v = -this.quiesce(C.play(pos, m), -beta, -alpha, qd + 1);
        if (this.stop) return 0;
        if (v >= beta) return beta;
        if (v > alpha) alpha = v;
      }
      return alpha;
    }
    negamax(pos, depth, alpha, beta, ply) {
      if (this.tick()) return 0;
      const moves = C.legalMoves(pos);
      if (!moves.length) return C.inCheck(pos) ? -(MATE - ply) : 0;
      if (pos.half >= 100 || C.insufficient(pos.b)) return 0;
      if (depth <= 0) return this.quiesce(pos, alpha, beta, 0);
      for (const m of order(moves)) {
        const v = -this.negamax(C.play(pos, m), depth - 1, -beta, -alpha, ply + 1);
        if (this.stop) return 0;
        if (v >= beta) return beta;
        if (v > alpha) alpha = v;
      }
      return alpha;
    }
  }

  // All root moves scored for the side to move, best first.
  function analyze(pos, { depth = 3, ms = 1500 } = {}) {
    const deadline = Date.now() + ms;
    let moves = order(C.legalMoves(pos)).map((move) => ({ move, score: 0 }));
    if (!moves.length) return [];
    let done = moves.map((x) => ({ ...x }));
    for (let d = 1; d <= depth; d++) {
      const s = new Search(deadline);
      for (const x of moves) {
        x.score = -s.negamax(C.play(pos, x.move), d - 1, -MATE - 1, MATE + 1, 1);
        if (s.stop) break;
      }
      if (s.stop) break;
      moves.sort((a, b) => b.score - a.score);
      done = moves.map((x) => ({ ...x }));
      if (done[0].score > MATE - 100) break;   // found a mate
    }
    return done;
  }

  // Strength levels. depth, noise (centipawns) and ms are the built-in engine's, which
  // plays up to level 8. `fish` is the same idea with Stockfish (stockfish.js): every
  // move (or the `top` best) scored by a search of that depth, plus that much noise,
  // so a beginner makes a beginner's mistakes; levels 9 and 10 are Stockfish with no
  // noise, given ms per move. Stockfish's own rating limit (UCI_Elo) isn't used: at a
  // board's pace (under a second a move) it plays well below its rating, below level 5
  // here. The ratings are rough.
  const LEVELS = [
    null,
    { depth: 1, noise: 350, ms: 300, elo: 400, name: 'Toddler', fish: { depth: 1, noise: 500 } },
    { depth: 1, noise: 180, ms: 400, elo: 600, name: 'Weekend warrior', fish: { depth: 1, noise: 300 } },
    { depth: 2, noise: 90, ms: 600, elo: 800, name: 'Club rookie', fish: { depth: 2, noise: 180 } },
    { depth: 2, noise: 35, ms: 800, elo: 1000, name: 'Café regular', fish: { depth: 3, noise: 110 } },
    { depth: 3, noise: 15, ms: 1000, elo: 1200, name: 'Park shark', fish: { depth: 4, noise: 70 } },
    { depth: 3, noise: 0, ms: 1200, elo: 1400, name: 'Club captain', fish: { depth: 5, noise: 45, top: 10 } },
    { depth: 4, noise: 0, ms: 1800, elo: 1600, name: 'Tournament grinder', fish: { depth: 6, noise: 30, top: 8 } },
    { depth: 5, noise: 0, ms: 3000, elo: 1800, name: 'Silicon menace', fish: { depth: 8, noise: 20, top: 6 } },
    // Stockfish only: without it these play like level 8
    { depth: 5, noise: 0, ms: 3000, elo: 2500, name: 'Grandmaster', fish: { ms: 400 }, fishOnly: true },
    { depth: 5, noise: 0, ms: 3000, elo: 3000, name: 'Full Stockfish', fish: { ms: 2000 }, fishOnly: true },
  ];
  const BUILTIN_MAX = 8;

  function bestMove(pos, level = 5, rand = Math.random) {
    const L = LEVELS[Math.max(1, Math.min(BUILTIN_MAX, level))];
    const scored = analyze(pos, L);
    if (!scored.length) return null;
    if (!L.noise) return scored[0].move;
    let best = null, bestV = -Infinity;
    for (const x of scored) {
      const v = x.score + (rand() * 2 - 1) * L.noise;
      if (v > bestV) { bestV = v; best = x.move; }
    }
    return best;
  }

  // Move that forces mate in at most n moves for the side to move, or null.
  function findMate(pos, n) {
    const moves = C.legalMoves(pos);
    const checks = [], quiet = [];
    for (const m of moves) {
      const next = C.play(pos, m);
      if (C.inCheck(next)) { if (!C.legalMoves(next).length) return m; checks.push(m); } else quiet.push(m);
    }
    if (n <= 1) return null;
    for (const m of checks.concat(quiet)) {
      const next = C.play(pos, m);
      const replies = C.legalMoves(next);
      if (!replies.length) continue;   // stalemate
      if (replies.every((r) => findMate(C.play(next, r), n - 1))) return m;
    }
    return null;
  }

  // Defender's reply that holds out longest against a mate in n.
  function defend(pos, n) {
    const replies = C.legalMoves(pos);
    if (!replies.length) return null;
    let best = replies[0], bestN = -1;
    for (const r of replies) {
      const next = C.play(pos, r);
      let k = 1;
      while (k <= n && !findMate(next, k)) k++;
      if (k > n) return r;        // escapes the mate entirely
      if (k > bestN) { bestN = k; best = r; }
    }
    return best;
  }

  const formatScore = (cp) => (Math.abs(cp) > MATE - 200 ? (cp > 0 ? '#' : '-#') + Math.ceil((MATE - Math.abs(cp)) / 2) : (cp / 100).toFixed(1));

  CB.Engine = { evaluate, analyze, bestMove, findMate, defend, LEVELS, BUILTIN_MAX, MATE, formatScore };
})();
