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
      this.app = app; this.link = app.link; this.lastFen = null; this.lastWrong = '';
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
        startSetup(target, onDone, opts);
        if (t.setup) this.send('fen ' + C.toFEN(Object.assign({}, t.game.pos, { b: target.slice() })));
      };
    },
    send(line) { if (this.link && this.link.cmd) this.link.cmd(line).catch(() => {}); },
    async tick() {
      if (this.busy) return;
      this.busy = true;
      try {
        const s = await this.link.state();
        this.app.online = true;
        this.apply(s);
      } catch (e) { this.app.online = false; }
      this.busy = false;
      if (this.app.updateConn) this.app.updateConn();
    },

    apply(s) {
      const t = this.app.table;
      if (!s || !s.fen) return;
      // set-up: the table's lights follow the pieces the readers see
      if (t.setup) {
        if (t.setup.own) return;   // the setup wizard reads the board itself
        const pcs = boardPieces(s);
        if (pcs) {
          t.phys = pcs.map((p, i) => (p === '?' ? (t.setup.target[i] ? 'x' : 'x') : p));
          t.changed(); t.checkSetup();
        }
        return;
      }
      const now = s.fen.split(' ')[0];
      if (now !== this.lastFen) {
        this.lastFen = now;
        this.follow(t, now);
      }
      // the piece in the air (the board knows which square went empty)
      const held = typeof s.lifted === 'number' && s.lifted >= 0 ? s.lifted : null;
      if (held !== t.held && !t.over) {
        const p = held == null ? null : t.phys[held];
        if (held == null || (p && t.isUser(C.colorOf(p)) && C.colorOf(p) === t.game.turn) || (t.pending && t.pending.move.from === held)) {
          t.held = held; t.changed();
        }
      }
      // a piece put where it can't go: the board flashes it red, and so does the app
      if (s.wrong && s.wrong !== this.lastWrong) {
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
