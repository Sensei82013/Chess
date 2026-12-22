/* Chess rules: positions, legal moves, SAN, FEN, game status. No DOM.
 * Squares are 0..63, a1 = 0, h1 = 7, a8 = 56. Pieces are FEN letters
 * (white upper case), empty squares null. Positions are never mutated:
 * play() returns a new one. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};

  const FILES = 'abcdefgh';
  const START = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
  const NAMES = { p: 'pawn', n: 'knight', b: 'bishop', r: 'rook', q: 'queen', k: 'king' };

  const sqName = (i) => FILES[i & 7] + ((i >> 3) + 1);
  const sqIndex = (s) => (s.charCodeAt(1) - 49) * 8 + (s.charCodeAt(0) - 97);
  const colorOf = (p) => (p ? (p === p.toUpperCase() ? 'w' : 'b') : null);
  const typeOf = (p) => (p ? p.toLowerCase() : null);
  const other = (c) => (c === 'w' ? 'b' : 'w');
  const isDark = (i) => ((i & 7) + (i >> 3)) % 2 === 0;   // a1 is dark

  // Precomputed targets and rays
  const KN = [[1, 2], [2, 1], [2, -1], [1, -2], [-1, -2], [-2, -1], [-2, 1], [-1, 2]];
  const KG = [[1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1], [1, -1]];
  const DIRS = { r: [[1, 0], [-1, 0], [0, 1], [0, -1]], b: [[1, 1], [1, -1], [-1, 1], [-1, -1]] };
  const step = (i, df, dr) => {
    const f = (i & 7) + df, r = (i >> 3) + dr;
    return f >= 0 && f < 8 && r >= 0 && r < 8 ? r * 8 + f : -1;
  };
  const KNIGHT = [], KING = [], RAYS = { r: [], b: [] };
  for (let i = 0; i < 64; i++) {
    KNIGHT[i] = KN.map(([f, r]) => step(i, f, r)).filter((s) => s >= 0);
    KING[i] = KG.map(([f, r]) => step(i, f, r)).filter((s) => s >= 0);
    for (const t of ['r', 'b']) {
      RAYS[t][i] = DIRS[t].map(([f, r]) => {
        const ray = []; let s = i;
        while ((s = step(s, f, r)) >= 0) ray.push(s);
        return ray;
      }).filter((ray) => ray.length);
    }
  }

  function parseFEN(fen) {
    const parts = fen.trim().split(/\s+/);
    if (parts.length < 4) throw new Error('bad FEN: ' + fen);
    const b = new Array(64).fill(null);
    const rows = parts[0].split('/');
    if (rows.length !== 8) throw new Error('bad FEN rows: ' + fen);
    rows.forEach((row, k) => {
      let f = 0; const r = 7 - k;
      for (const ch of row) {
        if (/[1-8]/.test(ch)) f += +ch;
        else if (/[pnbrqkPNBRQK]/.test(ch)) { if (f > 7) throw new Error('bad FEN row: ' + fen); b[r * 8 + f++] = ch; }
        else throw new Error('bad FEN char: ' + ch);
      }
      if (f !== 8) throw new Error('bad FEN row length: ' + fen);
    });
    return {
      b, turn: parts[1] === 'b' ? 'b' : 'w',
      castle: parts[2] === '-' ? '' : parts[2],
      ep: parts[3] === '-' ? -1 : sqIndex(parts[3]),
      half: +(parts[4] || 0), full: +(parts[5] || 1),
    };
  }

  function toFEN(pos) {
    const rows = [];
    for (let r = 7; r >= 0; r--) {
      let row = '', n = 0;
      for (let f = 0; f < 8; f++) {
        const p = pos.b[r * 8 + f];
        if (p) { if (n) row += n; n = 0; row += p; } else n++;
      }
      rows.push(row + (n || ''));
    }
    return [rows.join('/'), pos.turn, pos.castle || '-', pos.ep >= 0 ? sqName(pos.ep) : '-', pos.half, pos.full].join(' ');
  }

  // Is square s attacked by colour c?
  function attacked(b, s, c) {
    const P = c === 'w' ? 'P' : 'p', N = c === 'w' ? 'N' : 'n', K = c === 'w' ? 'K' : 'k';
    const B = c === 'w' ? 'B' : 'b', R = c === 'w' ? 'R' : 'r', Q = c === 'w' ? 'Q' : 'q';
    const dr = c === 'w' ? -1 : 1;   // a white pawn attacks from one rank below
    for (const df of [-1, 1]) { const t = step(s, df, dr); if (t >= 0 && b[t] === P) return true; }
    for (const t of KNIGHT[s]) if (b[t] === N) return true;
    for (const t of KING[s]) if (b[t] === K) return true;
    for (const ray of RAYS.b[s]) for (const t of ray) { const p = b[t]; if (p) { if (p === B || p === Q) return true; break; } }
    for (const ray of RAYS.r[s]) for (const t of ray) { const p = b[t]; if (p) { if (p === R || p === Q) return true; break; } }
    return false;
  }

  const kingSq = (b, c) => b.indexOf(c === 'w' ? 'K' : 'k');
  const inCheck = (pos, c = pos.turn) => { const k = kingSq(pos.b, c); return k >= 0 && attacked(pos.b, k, other(c)); };

  function pseudo(pos, capturesOnly = false) {
    const { b, turn } = pos, out = [];
    const mine = (p) => p && colorOf(p) === turn;
    const add = (from, to, flag, promo) => {
      const cap = flag === 'ep' ? (turn === 'w' ? 'p' : 'P') : b[to];
      if (capturesOnly && !cap && !promo) return;
      out.push({ from, to, piece: b[from], capture: cap || null, promo: promo || null, flag: flag || null });
    };
    for (let s = 0; s < 64; s++) {
      const p = b[s];
      if (!mine(p)) continue;
      const t = typeOf(p);
      if (t === 'p') {
        const dir = turn === 'w' ? 1 : -1, startRank = turn === 'w' ? 1 : 6, lastRank = turn === 'w' ? 7 : 0;
        const one = step(s, 0, dir);
        const pushPromo = (to, flag) => {
          if ((to >> 3) === lastRank) for (const q of ['q', 'r', 'b', 'n']) add(s, to, flag, q);
          else add(s, to, flag);
        };
        if (one >= 0 && !b[one]) {
          pushPromo(one);
          const two = step(s, 0, 2 * dir);
          if ((s >> 3) === startRank && !b[two] && !capturesOnly) add(s, two, 'double');
        }
        for (const df of [-1, 1]) {
          const to = step(s, df, dir);
          if (to < 0) continue;
          if (b[to] && colorOf(b[to]) !== turn) pushPromo(to);
          else if (to === pos.ep) add(s, to, 'ep');
        }
      } else if (t === 'n' || t === 'k') {
        for (const to of (t === 'n' ? KNIGHT : KING)[s]) if (!mine(b[to])) add(s, to);
        if (t === 'k' && !capturesOnly) {
          const home = turn === 'w' ? 4 : 60, c = pos.castle;
          if (s === home && !attacked(b, s, other(turn))) {
            const K = turn === 'w' ? 'K' : 'k', Q = turn === 'w' ? 'Q' : 'q', R = turn === 'w' ? 'R' : 'r';
            if (c.includes(K) && b[s + 3] === R && !b[s + 1] && !b[s + 2] &&
                !attacked(b, s + 1, other(turn)) && !attacked(b, s + 2, other(turn))) add(s, s + 2, 'castleK');
            if (c.includes(Q) && b[s - 4] === R && !b[s - 1] && !b[s - 2] && !b[s - 3] &&
                !attacked(b, s - 1, other(turn)) && !attacked(b, s - 2, other(turn))) add(s, s - 2, 'castleQ');
          }
        }
      } else {
        const rays = t === 'b' ? RAYS.b[s] : t === 'r' ? RAYS.r[s] : RAYS.b[s].concat(RAYS.r[s]);
        for (const ray of rays) for (const to of ray) {
          if (!b[to]) { add(s, to); continue; }
          if (colorOf(b[to]) !== turn) add(s, to);
          break;
        }
      }
    }
    return out;
  }

  function play(pos, m) {
    const b = pos.b.slice(), turn = pos.turn;
    b[m.to] = m.promo ? (turn === 'w' ? m.promo.toUpperCase() : m.promo) : b[m.from];
    b[m.from] = null;
    if (m.flag === 'ep') b[m.to + (turn === 'w' ? -8 : 8)] = null;
    if (m.flag === 'castleK') { b[m.from + 1] = b[m.from + 3]; b[m.from + 3] = null; }
    if (m.flag === 'castleQ') { b[m.from - 1] = b[m.from - 4]; b[m.from - 4] = null; }
    let castle = pos.castle;
    const drop = (chars) => { for (const ch of chars) castle = castle.replace(ch, ''); };
    if (m.piece === 'K') drop('KQ');
    if (m.piece === 'k') drop('kq');
    for (const s of [m.from, m.to]) {
      if (s === 0) drop('Q'); if (s === 7) drop('K'); if (s === 56) drop('q'); if (s === 63) drop('k');
    }
    return {
      b, turn: other(turn), castle,
      ep: m.flag === 'double' ? (m.from + m.to) / 2 : -1,
      half: typeOf(m.piece) === 'p' || m.capture ? 0 : pos.half + 1,
      full: pos.full + (turn === 'b' ? 1 : 0),
    };
  }

  function legalMoves(pos, capturesOnly = false) {
    return pseudo(pos, capturesOnly).filter((m) => !inCheck(play(pos, m), pos.turn));
  }

  function insufficient(b) {
    const rest = b.filter((p) => p && typeOf(p) !== 'k');
    if (rest.length === 0) return true;
    if (rest.length === 1 && /[nbNB]/.test(rest[0])) return true;
    if (rest.every((p) => typeOf(p) === 'b')) {
      const shades = new Set();
      b.forEach((p, i) => { if (p && typeOf(p) === 'b') shades.add(isDark(i)); });
      return shades.size === 1;
    }
    return false;
  }

  // 'mate' | 'stalemate' | 'check' | 'insufficient' | 'fifty' | 'play'
  function status(pos) {
    const moves = legalMoves(pos);
    const check = inCheck(pos);
    if (!moves.length) return check ? 'mate' : 'stalemate';
    if (insufficient(pos.b)) return 'insufficient';
    if (pos.half >= 100) return 'fifty';
    return check ? 'check' : 'play';
  }

  function san(pos, m) {
    let s;
    if (m.flag === 'castleK') s = 'O-O';
    else if (m.flag === 'castleQ') s = 'O-O-O';
    else {
      const t = typeOf(m.piece);
      if (t === 'p') {
        s = m.capture ? FILES[m.from & 7] + 'x' + sqName(m.to) : sqName(m.to);
        if (m.promo) s += '=' + m.promo.toUpperCase();
      } else {
        const rivals = legalMoves(pos).filter((o) => o.piece === m.piece && o.to === m.to && o.from !== m.from);
        let dis = '';
        if (rivals.length) {
          const sameFile = rivals.some((o) => (o.from & 7) === (m.from & 7));
          const sameRank = rivals.some((o) => (o.from >> 3) === (m.from >> 3));
          if (!sameFile) dis = FILES[m.from & 7];
          else if (!sameRank) dis = String((m.from >> 3) + 1);
          else dis = sqName(m.from);
        }
        s = t.toUpperCase() + dis + (m.capture ? 'x' : '') + sqName(m.to);
      }
    }
    const next = play(pos, m);
    if (inCheck(next)) s += legalMoves(next).length ? '+' : '#';
    return s;
  }

  const clean = (s) => s.replace(/[+#!?]/g, '').replace(/0/g, 'O').replace(/e\.p\./, '').trim();
  function moveFromSAN(pos, text) {
    const want = clean(text);
    return legalMoves(pos).find((m) => clean(san(pos, m)) === want) || null;
  }
  const uci = (m) => sqName(m.from) + sqName(m.to) + (m.promo || '');
  function moveFromUCI(pos, text) {
    return legalMoves(pos).find((m) => uci(m) === text.toLowerCase()) || null;
  }

  function perft(pos, depth) {
    if (depth === 0) return 1;
    const moves = legalMoves(pos);
    if (depth === 1) return moves.length;
    let n = 0;
    for (const m of moves) n += perft(play(pos, m), depth - 1);
    return n;
  }

  // A game: positions, moves, repetition, undo, PGN.
  class Game {
    constructor(fen = START) { this.reset(fen); }
    reset(fen = START) {
      this.startFEN = fen;
      this.pos = parseFEN(fen);
      this.history = [];   // {move, san, fen (after), before}
    }
    get turn() { return this.pos.turn; }
    moves() { return legalMoves(this.pos); }
    play(m) {
      if (typeof m === 'string') m = moveFromSAN(this.pos, m) || moveFromUCI(this.pos, m);
      if (!m) return null;
      const legal = this.moves().find((o) => o.from === m.from && o.to === m.to && (o.promo || null) === (m.promo || null));
      if (!legal) return null;
      const entry = { move: legal, san: san(this.pos, legal), before: this.pos };
      this.pos = play(this.pos, legal);
      entry.fen = toFEN(this.pos);
      this.history.push(entry);
      return entry;
    }
    undo() {
      const e = this.history.pop();
      if (e) this.pos = e.before;
      return e || null;
    }
    repetitions() {
      const key = (fen) => fen.split(' ').slice(0, 4).join(' ');
      const now = key(toFEN(this.pos));
      let n = key(this.startFEN) === now ? 1 : 0;
      for (const e of this.history) if (key(e.fen) === now) n++;
      return n;
    }
    status() {
      const s = status(this.pos);
      if ((s === 'play' || s === 'check') && this.repetitions() >= 3) return 'repetition';
      return s;
    }
    over() { return ['mate', 'stalemate', 'insufficient', 'fifty', 'repetition'].includes(this.status()); }
    result() {
      const s = this.status();
      if (s === 'mate') return this.pos.turn === 'w' ? '0-1' : '1-0';
      if (this.over()) return '1/2-1/2';
      return '*';
    }
    lastMove() { return this.history.length ? this.history[this.history.length - 1] : null; }
    pgn(tags = {}) {
      const head = Object.assign({ Event: 'Casual game', Site: 'Chess Board', Date: new Date().toISOString().slice(0, 10).replace(/-/g, '.'), White: 'White', Black: 'Black', Result: this.result() }, tags);
      if (this.startFEN !== START) { head.SetUp = '1'; head.FEN = this.startFEN; }
      let body = '', p = parseFEN(this.startFEN);
      this.history.forEach((e, i) => {
        if (p.turn === 'w') body += p.full + '. ';
        else if (i === 0) body += p.full + '... ';
        body += e.san + ' ';
        p = play(p, e.move);
      });
      return Object.entries(head).map(([k, v]) => `[${k} "${v}"]`).join('\n') + '\n\n' + body + this.result();
    }
  }

  CB.Chess = {
    START, FILES, NAMES, sqName, sqIndex, colorOf, typeOf, other, isDark,
    parseFEN, toFEN, attacked, inCheck, legalMoves, play, status, san, moveFromSAN,
    moveFromUCI, uci, perft, insufficient, kingSq, Game,
  };
})();
