/* A real board drives the app. The firmware already follows the game from its
 * NFC readers (captures in either order, castling either piece first, en
 * passant); this polls its /api/state and turns what it saw into the table's
 * moves, the lifted piece and red flashes, so the tour, the lessons and the
 * games work with real pieces. Positions the app sets up go to the board as
 * `fen <fen>`, so both agree on what should be where. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};
  const C = CB.Chess;

  const placement = (pos) => C.toFEN(pos).split(' ')[0];
  // The board's pieces from its readers: a tag it knows gives the piece, an unknown tag '?'
  function boardPieces(s) {
    if (!Array.isArray(s.sq)) return null;
    return s.sq.map((q) => (q.p && /[pnbrqkPNBRQK?]/.test(q.p) ? q.p : null));
  }
  // Bits of a 16-hex-digit mask (bit n = square n, a1 = 0)
  function maskSquares(hex) {
    const out = [];
    if (!hex || typeof hex !== 'string') return out;
    const v = BigInt('0x' + hex);
    for (let s = 0; s < 64; s++) if ((v >> BigInt(s)) & 1n) out.push(s);
    return out;
  }

  const Mirror = {
    placement, boardPieces, maskSquares,
    start(app, ms = 500) {
      this.app = app; this.link = app.link; this.lastFen = null; this.lastWrong = ''; this.lastHeld = null;
      if (!this.link || this.link.kind !== 'real') return;
      this.hook(app.table);
      clearInterval(this.timer);
      this.timer = setInterval(() => this.tick(), ms);
    },
    stop() { clearInterval(this.timer); this.timer = null; },
    // Positions the app sets up are sent to the board too
    hook(t) {
      if (t._mirrored) return;
      t._mirrored = true;
      const newGame = t.newGame.bind(t), startSetup = t.startSetup.bind(t);
      t.newGame = (opts = {}) => { newGame(opts); this.send('fen ' + C.toFEN(t.game.pos)); };
      t.startSetup = (target, onDone, opts) => {
        // "from what stands there" is what the readers see, not what the screen last showed
        const now = opts && opts.clear === false && this.link && this.link.last ? this.pieces(this.link.last, target) : null;
        if (now) t.phys = now.phys;
        this.quiet = true;                       // the position goes to the board before its first step
        startSetup(target, onDone, opts);
        this.quiet = false;
        if (now && t.setup) t.setup.gone = now.gone;
        this.sendSetup(t);
      };
      t.on('change', () => this.guide(t));
    },
    sendSetup(t) {
      if (!t.setup) return;
      this.send('fen ' + C.toFEN(this.setupPos(t)));
      this.lastGuide = null; this.astray = 0;
      this.guide(t);
    },
    setupPos: (t) => Object.assign({}, t.game.pos, { b: t.setup.target.slice() }),
    // A guided set-up: the board lights the square of the step it is on brighter than the rest
    guide(t) {
      if (this.quiet) return;
      const st = t.setupStep();
      const line = !st ? null : st.all ? 'guide 0x' + this.squaresMask(st.all) : 'guide ' + (st.from == null ? '' : C.sqName(st.from) + ' ') + C.sqName(st.sq);
      if (line && line !== this.lastGuide) this.send(line);
      this.lastGuide = line;
    },
    // maskSquares() the other way round: 16 hex digits, bit n = square n
    squaresMask(list) {
      const d = new Array(16).fill(0);
      for (const s of list) d[15 - (s >> 2)] |= 1 << (s & 3);
      return d.map((x) => x.toString(16)).join('');
    },
    // One at a time, in order: a "guide" that overtook its "fen" would be lost
    send(line) {
      const L = this.link;
      if (L && L.cmd) this.sending = (this.sending || Promise.resolve()).then(() => L.cmd(line)).catch(() => {});
    },
    // Squares of the tiles that aren't plugged in: nothing there can be read
    unplugged(s) {
      const out = [];
      for (const x of Array.isArray(s.tiles) ? s.tiles : []) {
        const m = /^([A-H])([1-8])-([A-H])([1-8])$/.exec(x.name || '');
        if (!m || x.present) continue;
        for (let r = +m[2]; r <= +m[4]; r++) for (let f = m[1].charCodeAt(0); f <= m[3].charCodeAt(0); f++) out.push((r - 1) * 8 + f - 65);
      }
      return out;
    },
    // What stands on the board during a set-up. A missing tile's pieces count as placed, so a
    // board with fewer tiles can still set up; `gone` is how many those are
    pieces(s, target) {
      const pcs = boardPieces(s);
      if (!pcs) return null;
      const phys = pcs.map((p) => (p === '?' ? 'x' : p)), away = this.unplugged(s);
      for (const i of away) phys[i] = target[i];
      return { phys, gone: away.filter((i) => target[i]).length };
    },
    async tick() {
      if (this.busy) return;
      this.busy = true;
      try {
        const s = await this.link.state();
        this.apply(s);
      } catch (e) { /* one slow answer; App.poll says when the board is gone */ }
      this.busy = false;
    },

    apply(s) {
      const t = this.app.table;
      if (!s || !s.fen) return;
      // set-up: the table's lights follow the pieces the readers see
      if (t.setup) {
        if (t.setup.own) return;   // the setup wizard reads the board itself
        const see = this.pieces(s, t.setup.target);
        if (see) {
          const news = see.gone !== t.setup.gone || see.phys.some((p, i) => p !== t.phys[i]);
          t.phys = see.phys; t.setup.gone = see.gone;
          // the board forgot the position (it restarted): send it again
          if (s.fen.split(' ')[0] === placement(this.setupPos(t))) this.astray = 0;
          else if (t.setup.guide && (this.astray = (this.astray || 0) + 1) >= 4) this.sendSetup(t);
          if (news) t.changed();
          t.checkSetup();
        }
        return;
      }
      const now = s.fen.split(' ')[0];
      if (now !== this.lastFen) {
        this.lastFen = now;
        this.follow(t, now);
      }
      // the opponent's move glows on the board; it refuses one sent while it still waits for
      // its pieces, so it's sent again once it plays
      const last = t.pending && s.phase === 1 && Array.isArray(s.hint) ? t.game.history[t.game.history.length - 1] : null;
      if (last && now === placement(last.before) && (s.hint[0] !== last.move.from || s.hint[1] !== last.move.to)) this.send('hint ' + C.uci(last.move));
      // the piece in the air (the board knows which square went empty). Only when that
      // changes: a piece lifted by a tap on the screen is none of the board's business
      const held = typeof s.lifted === 'number' && s.lifted >= 0 ? s.lifted : null;
      const moved = held !== this.lastHeld;
      this.lastHeld = held;
      if (moved && held !== t.held && !t.over) {
        const p = held == null ? null : t.phys[held];
        if (held == null || (p && t.isUser(C.colorOf(p)) && C.colorOf(p) === t.game.turn) || (t.pending && t.pending.move.from === held)) {
          t.held = held; t.changed();
        }
      }
      // a piece put where it can't go: the board flashes it red, and so does the app.
      // While the board still waits for its pieces (phase 0) nothing is a wrong move
      if (s.phase === 0) this.lastWrong = '';
      else if (s.wrong && s.wrong !== this.lastWrong) {
        const was = new Set(maskSquares(this.lastWrong));
        this.lastWrong = s.wrong;
        for (const sq of maskSquares(s.wrong)) if (!was.has(sq)) t.wrong(sq, 'board');
      } else if (!s.wrong) this.lastWrong = '';
    },
    // The board's position changed: which move was it?
    follow(t, now) {
      const here = placement(t.game.pos);
      if (now === here) {
        if (t.pending) t.executePending();   // the opponent's move, made on the board
        return;
      }
      if (t.pending) return;                  // still waiting for the opponent's move
      const m = t.game.moves().find((mv) => placement(C.play(t.game.pos, mv)) === now);
      if (m && t.isUser(t.game.turn)) { t.held = null; t.userMove(m); }
    },
  };

  CB.Mirror = Mirror;
})();
