/* The table: the physical board (what is on each square, which piece is in the
 * air) and the game it should match. Lifts and placements come from the real
 * board's NFC readers or from taps on the demo board. It decides what the LEDs
 * show and tells the app what happened. No DOM. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};
  const C = CB.Chess;
  const VAL = { p: 1, n: 3, b: 3, r: 5, q: 9, k: 100 };

  class Table {
    constructor() {
      this.handlers = {};
      this.game = new C.Game();
      this.phys = this.game.pos.b.slice();
      this.held = null; this.removed = null; this.pending = null; this.hint = null;
      this.flashes = {}; this.mode = 'face'; this.userColor = 'w'; this.opponent = null;
      this.thinking = false; this.setup = null; this.over = false; this.autoQueen = true;
      this.showDanger = true; this.autoOpp = false; this.extraLeds = null; this.paused = false;
    }
    on(ev, fn) { (this.handlers[ev] = this.handlers[ev] || []).push(fn); return this; }
    emit(ev, ...a) { (this.handlers[ev] || []).forEach((fn) => fn(...a)); }
    changed() { this.emit('change'); }

    // moves: replay these first (a game resumed after a reload, or resynced with a friend)
    newGame({ mode = 'face', userColor = 'w', fen = C.START, moves = [], opponent = null, oppName = 'Opponent', oppKind = 'bot', quiet = false } = {}) {
      this.mode = mode; this.userColor = userColor; this.opponent = opponent; this.oppName = oppName; this.oppKind = oppKind;
      this.game.reset(fen);
      for (const m of moves) if (!this.game.play(m)) break;
      this.phys = this.game.pos.b.slice();
      this.held = null; this.removed = null; this.pending = null; this.hint = null; this.over = this.game.over();
      this.thinking = false; this.setup = null; this.token = (this.token || 0) + 1;
      if (!quiet) this.emit('start');
      this.changed();
      if (this.isOppTurn()) this.oppTurn();
    }

    isUser(c) { return this.mode === 'face' || c === this.userColor; }
    isOppTurn() { return this.mode !== 'face' && this.game.turn !== this.userColor && !this.game.over(); }
    physMatches() { return this.phys.every((p, i) => p === this.game.pos.b[i]); }

    // Demo board: a tap lifts a piece or puts the held one down.
    tap(sq) {
      if (this.paused) return;
      if (this.setup) return this.setupTap(sq);
      if (this.held == null) {
        if (this.phys[sq]) this.lift(sq);
        else if (this.removed && this.removed.sq === sq) { this.phys[sq] = this.removed.piece; this.removed = null; this.changed(); }
        else if (this.pending) this.wrong(sq, 'pending');
      } else this.place(sq);
    }

    lift(sq) {
      const p = this.phys[sq];
      if (!p || this.held != null) return;
      if (this.over) return this.wrong(sq, 'over');
      if (this.pending) {
        const m = this.pending.move;
        if (sq === m.from) { this.held = sq; return this.changed(); }
        if (m.capture && sq === this.victimSquare(m)) { this.phys[sq] = null; return this.changed(); }
        return this.wrong(sq, 'pending');
      }
      if (this.thinking) return this.wrong(sq, 'wait');
      const pos = this.game.pos, c = C.colorOf(p);
      if (c === pos.turn && this.isUser(c)) { this.held = sq; this.hint = null; this.emit('lift', sq); return this.changed(); }
      if (c !== pos.turn && this.isUser(pos.turn) && !this.removed && this.game.moves().some((m) => m.capture && this.victimSquare(m) === sq)) {
        this.removed = { sq, piece: p }; this.phys[sq] = null; return this.changed();
      }
      this.wrong(sq, this.isUser(pos.turn) ? 'notYours' : 'notYourTurn');
    }

    place(sq) {
      if (this.held == null) return;
      const from = this.held, piece = this.phys[from];
      if (sq === from) { this.held = null; return this.changed(); }
      if (this.pending) {
        const m = this.pending.move;
        if (from === m.from && sq === m.to) {
          this.phys = this.game.pos.b.slice();
          this.held = null; this.pending = null;
          this.emit('pendingDone');
          this.changed();
          return this.afterOpp();
        }
        return this.wrong(sq, 'pendingWrong');
      }
      const moves = this.game.moves().filter((m) => m.from === from && m.to === sq);
      if (!moves.length) {
        if (this.phys[sq] && C.colorOf(this.phys[sq]) === C.colorOf(piece)) { this.held = sq; return this.changed(); }
        return this.wrong(sq, 'illegal');
      }
      if (moves.length > 1) {   // promotion
        if (this.autoQueen) return this.userMove(moves.find((m) => m.promo === 'q'));
        return this.emit('promote', moves, (m) => this.userMove(m));
      }
      this.userMove(moves[0]);
    }

    victimSquare(m) { return m.flag === 'ep' ? m.to + (C.colorOf(m.piece) === 'w' ? -8 : 8) : m.to; }

    userMove(m) {
      if (this.removed && (!m.capture || this.victimSquare(m) !== this.removed.sq)) {
        // they took a different piece off: it goes back first
        this.phys[this.removed.sq] = this.removed.piece; this.removed = null;
      }
      const before = this.game.pos;
      const entry = this.game.play(m);
      if (!entry) return this.wrong(m.to, 'illegal');
      this.phys = this.game.pos.b.slice();
      this.held = null; this.removed = null; this.hint = null;
      this.emit('move', entry, 'user', before);
      this.changed();
      if (this.checkOver()) return;
      if (this.isOppTurn()) this.oppTurn();
      else this.emit('yourMove');
    }

    oppTurn() {
      if (!this.opponent) return;
      const token = this.token, pos = this.game.pos;
      this.thinking = true; this.changed();
      Promise.resolve().then(() => new Promise((r) => setTimeout(r, 30))).then(() => this.opponent(pos, this.game)).then((res) => {
        if (token !== this.token) return;
        this.thinking = false;
        if (!res || !res.move) { this.changed(); return; }
        const entry = this.game.play(res.move);
        if (!entry) { this.changed(); return; }
        this.pending = { move: entry.move, san: entry.san, by: this.oppKind, comment: res.comment || '' };
        this.emit('move', entry, this.oppKind, pos, res.comment || '');
        this.changed();
        if (this.autoOpp) setTimeout(() => { if (this.pending && this.pending.move === entry.move) this.executePending(); }, 1500);
      }).catch((err) => { this.thinking = false; this.emit('error', err); this.changed(); });
    }

    // "Do it for me": the app moves the opponent's piece on the demo board.
    executePending() {
      if (!this.pending) return;
      this.phys = this.game.pos.b.slice();
      this.held = null; this.pending = null;
      this.emit('pendingDone'); this.changed();
      this.afterOpp();
    }
    // A friend's move arriving from far away (Long Distance Relationship)
    remoteMove(text) {
      const before = this.game.pos;
      const entry = this.game.play(text);
      if (!entry) return null;
      this.pending = { move: entry.move, san: entry.san, by: this.oppKind, comment: '' };
      this.emit('move', entry, this.oppKind, before, '');
      this.changed();
      if (this.autoOpp) setTimeout(() => { if (this.pending && this.pending.move === entry.move) this.executePending(); }, 1500);
      return entry;
    }

    afterOpp() { if (!this.checkOver()) this.emit('yourMove'); }

    checkOver() {
      if (!this.game.over()) return false;
      this.over = true;
      this.emit('over', this.game.result(), this.game.status());
      this.changed();
      return true;
    }

    wrong(sq, why) {
      this.flashes[sq] = Date.now() + 1000;
      this.emit('wrong', sq, why);
      this.changed();
      setTimeout(() => this.changed(), 1050);
    }

    undo() {
      if (this.mode === 'ldr') return false;
      this.token = (this.token || 0) + 1;
      this.thinking = false; this.pending = null; this.held = null; this.removed = null; this.hint = null; this.over = false;
      if (!this.game.history.length) return false;
      this.game.undo();
      if (this.mode !== 'face') while (this.game.history.length && this.game.turn !== this.userColor) this.game.undo();
      this.phys = this.game.pos.b.slice();
      this.changed();
      if (this.isOppTurn()) this.oppTurn();
      return true;
    }

    setHint(move) { this.hint = move; this.changed(); }

    // ---- Set-up mode: the LEDs show where each piece goes ----
    startSetup(target, onDone, { clear = true } = {}) {
      this.setup = { target: target.slice(), onDone };
      if (clear) this.phys = new Array(64).fill(null);
      this.held = null; this.pending = null; this.hint = null;
      this.changed();
      this.checkSetup();
    }
    setupTap(sq) {
      const want = this.setup.target[sq], have = this.phys[sq];
      if (have && have !== want) this.phys[sq] = null;            // wrong piece: take it off
      else if (!have && want) this.phys[sq] = want;               // demo: the right piece from the tray
      else if (have && !want) this.phys[sq] = null;
      else if (have === want) return this.wrong(sq, 'setupDone');
      this.changed();
      this.checkSetup();
    }
    setupMissing() { return this.setup ? this.setup.target.reduce((n, p, i) => n + (p !== this.phys[i] ? 1 : 0), 0) : 0; }
    fillSetup() { if (this.setup) { this.phys = this.setup.target.slice(); this.changed(); this.checkSetup(); } }
    checkSetup() {
      if (!this.setup) return;
      if (this.setupMissing() === 0) {
        const done = this.setup.onDone;
        this.setup = null;
        this.changed();
        if (done) done();
      }
    }

    // Pieces of the given colour attacked and not safely defended
    danger(color) {
      const b = this.game.pos.b, foe = C.other(color), out = [];
      for (let s = 0; s < 64; s++) {
        const p = b[s];
        if (!p || C.colorOf(p) !== color || p.toLowerCase() === 'k') continue;
        if (!C.attacked(b, s, foe)) continue;
        const defended = C.attacked(b, s, color);
        let cheapest = 100;
        for (const m of C.legalMoves(Object.assign({}, this.game.pos, { turn: foe }), true)) if (m.to === s) cheapest = Math.min(cheapest, VAL[m.piece.toLowerCase()]);
        if (!defended || cheapest < VAL[p.toLowerCase()]) out.push(s);
      }
      return out;
    }

    // What every square's LEDs show right now
    leds() {
      const L = {}, now = Date.now();
      const set = (s, spec) => { L[s] = spec; };
      if (this.setup) {
        this.setup.target.forEach((want, s) => {
          const have = this.phys[s];
          if (want && !have) set(s, { color: 'place', effect: 'breathe', speed: 0.6, level: 0.8 });
          else if (have && have !== want) set(s, { color: 'wrong', effect: 'breathe', speed: 0.45, level: 0.7 });   // take this one off
        });
      } else {
        const last = this.game.lastMove();
        if (last && !this.pending) { set(last.move.from, { color: 'last', level: 0.5 }); set(last.move.to, { color: 'last', level: 0.6 }); }
        const pos = this.game.pos;
        if (this.showDanger && !this.over && !this.pending) {
          const side = this.mode === 'face' ? pos.turn : this.userColor;
          for (const s of this.danger(side)) set(s, { color: 'danger', effect: 'breathe', speed: 0.5, level: 0.8 });
        }
        if (C.inCheck(pos) && !this.over) set(C.kingSq(pos.b, pos.turn), { color: 'check', effect: 'spin', speed: 2 });
        if (this.hint) { set(this.hint.from, { color: 'hint', effect: 'spin', speed: 1 }); set(this.hint.to, { color: 'hint', effect: 'breathe', speed: 1 }); }
        if (this.removed) set(this.removed.sq, { color: 'take', effect: 'breathe', speed: 1.2 });
        if (this.held != null) {
          set(this.held, { color: 'source' });
          for (const m of this.game.moves()) if (m.from === this.held) set(m.to, m.capture ? { color: 'take', effect: 'breathe', speed: 1.4 } : { color: 'target', effect: 'breathe', speed: 1 });
        }
        if (this.pending) {
          const m = this.pending.move, col = this.pending.by === 'friend' ? 'friend' : 'bot';
          if (this.held == null) set(m.from, { color: col, effect: 'spin', speed: 1.2 });
          set(m.to, { color: col, effect: m.capture ? 'flash' : 'breathe', speed: m.capture ? 0.6 : 1.2 });
          if (m.capture && this.phys[this.victimSquare(m)] && this.victimSquare(m) !== m.to) set(this.victimSquare(m), { color: 'take', effect: 'flash', speed: 0.6 });
        }
        if (this.thinking) {
          const k = C.kingSq(pos.b, pos.turn);
          if (k >= 0 && !L[k]) set(k, { color: this.oppKind === 'friend' ? 'friend' : 'bot', effect: 'breathe', speed: 0.6, level: 0.7 });
        }
        if (this.over) {
          const st = this.game.status();
          if (st === 'mate') {
            const winner = C.other(pos.turn);
            set(C.kingSq(pos.b, winner), { effect: 'chase', speed: 1 });
            set(C.kingSq(pos.b, pos.turn), { color: 'check', effect: 'flash', speed: 0.4 });
          } else {
            set(C.kingSq(pos.b, 'w'), { color: 'gold', effect: 'breathe' });
            set(C.kingSq(pos.b, 'b'), { color: 'gold', effect: 'breathe' });
          }
        }
      }
      if (this.extraLeds) Object.assign(L, this.extraLeds);
      for (const s in this.flashes) {
        if (this.flashes[s] > now) L[s] = { color: 'wrong', effect: 'flash', speed: 1 };
        else delete this.flashes[s];
      }
      return L;
    }
  }

  CB.Table = Table;
})();
