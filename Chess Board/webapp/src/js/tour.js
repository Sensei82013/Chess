/* The board tutorial: how this board works (not chess rules). What the lights
 * mean, by doing it, then the game modes and the commentary. On the demo board
 * the app moves pieces into each position; on a real board the player sets each
 * position up, guided by the lights and a checklist. Skippable, replayable. */
(function () {
  const CB = globalThis.CB;
  const { h, $ } = CB.UI;
  const C = CB.Chess, Store = CB.Store, Pix = CB.Pix;
  const sq = C.sqIndex;
  const NAME = (p) => `${p === p.toUpperCase() ? 'white' : 'black'} ${C.NAMES[p.toLowerCase()]}`;

  // What to change on the board to go from one position to another, as plain steps
  function changes(from, to) {
    const off = [], on = [];
    for (let s = 0; s < 64; s++) {
      if (from[s] && from[s] !== to[s]) off.push(s);
      if (to[s] && to[s] !== from[s]) on.push(s);
    }
    const out = [];
    for (const dst of on.slice()) {
      const p = to[dst];
      const k = off.findIndex((s) => from[s] === p);
      if (k < 0) continue;
      const src = off.splice(k, 1)[0];
      on.splice(on.indexOf(dst), 1);
      out.push({ text: `Move the ${NAME(p)} from ${C.sqName(src)} to ${C.sqName(dst)}`, done: (b) => b[dst] === p && b[src] !== p });
    }
    for (const s of off) out.push({ text: `Take the ${NAME(from[s])} off ${C.sqName(s)}`, done: (b) => b[s] !== from[s] });
    for (const s of on) out.push({ text: `Put a ${NAME(to[s])} on ${C.sqName(s)}`, done: (b) => b[s] === to[s] });
    return out;
  }

  const Tour = {
    changes,
    offer(app) {
      this.app = app;
      const ov = $('#overlay'); ov.className = 'tour-wrap';
      ov.innerHTML = '';
      ov.appendChild(h('div', { class: 'tour panel' },
        h('div', { class: 'eyebrow' }, 'HOW THE BOARD WORKS'),
        h('p', {}, 'A two-minute tutorial on the board itself, not on chess: what the lights mean, how it feels your moves, and the game modes.'),
        h('div', { class: 'row end' }, h('button', { class: 'btn ghost', onclick: () => this.finish() }, 'I’ll figure it out'), h('button', { class: 'btn primary', onclick: () => this.start(app) }, 'Show me how it works'))));
    },
    start(app) {
      this.app = app; this.i = 0; this.wait = null;
      this.real = app.link && app.link.kind === 'real';
      app.setTab('play'); app.playView = 'tour'; app.render();
      this.show();
    },
    finish() {
      const app = this.app;
      clearInterval(this.wait); this.offChange();
      $('#overlay').innerHTML = ''; $('#overlay').className = '';
      app.squareHook = null; app.ledOverride = null; app.promptOverride = null;
      app.table.paused = false; app.table.setup = null;
      app.table.showDanger = Store.s.showDanger;
      app.table.newGame({ quiet: true });
      app.playView = 'modes'; app.render();
      Store.data.tourDone = true; Store.save();
    },
    steps() {
      const app = this.app, t = app.table;
      return [
        { title: 'It wakes up with a ripple', fen: C.START, text: 'Each time the board gets power, red rings ripple out from the USB-C socket across all four tiles: the cable is good and every tile answered. If the ripple stops short, or keeps starting over, push the plug in fully or try another cable.',
          enter() { app.ledOverride = null; app.sync(); app.ledShow('ripple'); } },
        { title: 'Lights under every square', fen: C.START, text: 'Each square has LEDs hidden under the board, shining through the slits. Brightness flows around the ring; the faster it spins, the more it wants your attention.',
          enter() { app.ledOverride = { [sq('c3')]: { color: 'target', effect: 'breathe' }, [sq('d4')]: { color: 'bot', effect: 'spin' }, [sq('e5')]: { color: 'friend', effect: 'spin', speed: 0.6 }, [sq('f6')]: { color: 'check', effect: 'spin', speed: 2 } }; app.sync(); } },
        { title: 'Pick up a piece', fen: C.START, interactive: true, text: () => (this.real ? 'Lift the pawn on e2. The board feels it leave through the NFC reader under the square.' : 'Lift the pawn on e2 (tap it). The board feels it leave through the NFC reader under the square.'),
          doneText: 'Felt it.',
          enter() { app.ledOverride = null; this.hook((s) => s === sq('e2')); this.waitFor(() => t.held === sq('e2')); } },
        { title: 'Green means it can go there', fen: C.START, interactive: true, text: 'The green squares are its legal moves. Put it on e4.', doneText: 'Pawn to e4.',
          enter() { this.hook((s) => s === sq('e4') || s === sq('e2')); this.waitFor(() => t.game.history.length === 1 && t.game.history[0].san === 'e4'); } },
        { title: "Your opponent's move", fen: 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1', interactive: true, text: 'When the bot moves, its piece spins cyan and the square to put it on glows. A friend’s move is pink. Lift the black pawn on e7 and put it on e5.',
          doneText: 'That is how you make the bot’s or a friend’s moves for them.',
          enter() { t.mode = 'bot'; t.userColor = 'w'; t.oppKind = 'bot'; t.remoteMove('e5'); app.oppName = 'the bot'; this.hook(null); this.waitFor(() => !t.pending && t.game.history.length === 2); } },
        { title: 'Amber is danger, orange is a capture', fen: 'rnbqkb1r/pppp1ppp/5n2/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3', interactive: true,
          text: 'Your e4 pawn glows amber: the black knight can take it. Your knight can take the pawn on e5: lift the knight on f3 and put it on e5 (that square glows orange).', doneText: 'Knight takes e5.',
          enter() { t.showDanger = true; this.hook(null); this.waitFor(() => t.game.history.some((e) => e.san === 'Nxe5')); } },
        { title: 'Red spinning is check', fen: 'rnb1kbnr/pppp1ppp/8/4p3/4P2q/5P2/PPPP2PP/RNBQKBNR w KQkq - 1 3', interactive: true,
          text: 'The black queen checks your king: its square spins red. Get out of check: block with the g2 pawn, or move the king.', doneText: 'Out of check.',
          enter() { this.hook(null); this.waitFor(() => t.game.history.length >= 1 && !C.inCheck(t.game.pos)); } },
        { title: 'A red flash: not allowed', fen: C.START, interactive: true,
          text: () => (this.real ? 'Put a piece somewhere it can’t go and its square flashes red (the board says so too). Try it: put the knight from b1 on b3, then back.' : 'Put a piece somewhere it can’t go and its square flashes red (the board says so too). Try it: lift the knight on b1 and tap b3.'),
          doneText: 'That is the red flash. Put the knight back on b1.',
          enter() { this.hook(null); this.wrongSeen = false; const f = () => { this.wrongSeen = true; }; t.on('wrong', f); this.waitFor(() => this.wrongSeen, () => { t.handlers.wrong = t.handlers.wrong.filter((x) => x !== f); }); } },
        { title: 'Four ways to play', html: true,
          body: () => h('div', { class: 'tour-modes' }, app.MODES.map((m) => h('div', { class: `mini c-${m.color}` }, h('b', { class: 'with-icon', html: Pix.svg(m.icon, { px: 14 }) + `<span>${m.name}</span>` }), h('span', {}, m.blurb)))),
          enter() { app.ledOverride = { [sq('d4')]: { color: 'bot', effect: 'spin' }, [sq('e4')]: { color: 'friend', effect: 'spin' }, [sq('d5')]: { color: 'hint', effect: 'spin' }, [sq('e5')]: { color: 'target', effect: 'breathe' } }; app.sync(); } },
        { title: 'Pick a personality', html: true,
          body: () => h('div', {}, h('p', { class: 'small' }, 'The board talks while you play. Choose how nice it is, per game. Tap the play button to hear one.'), app.personaPicker(Store.s.persona, (id) => { Store.set('persona', id); this.show(); })),
          enter() { app.ledOverride = null; app.sync(); } },
        { title: 'That’s it', text: 'Replay this any time from Settings, Help. Have fun, and be nice to the knights.',
          enter() { const L = {}; for (let s = 0; s < 64; s += 1) if ((s + (s >> 3)) % 5 === 0) L[s] = { effect: 'chase', speed: 0.8 }; app.ledOverride = L; app.sync(); } },
      ];
    },
    hook(allow) {
      this.app.squareHook = allow ? (s) => (allow(s) ? true : false) : null;
    },
    waitFor(cond, cleanup) {
      clearInterval(this.wait);
      this.wait = setInterval(() => {
        if (!cond()) return;
        clearInterval(this.wait);
        if (cleanup) cleanup();
        CB.Speech.chime('ok', 0.12);
        this.doneStep = true;
        this.panel();
      }, 120);
    },
    offChange() {
      const t = this.app && this.app.table;
      if (t && this.onChange) t.handlers.change = (t.handlers.change || []).filter((f) => f !== this.onChange);
      this.onChange = null;
    },

    // A step: put its position on the board (the real board: the player does it), then the step itself
    show() {
      const steps = this.steps(), st = steps[this.i], app = this.app, t = app.table;
      clearInterval(this.wait); this.offChange();
      this.doneStep = false; this.setupList = null;
      app.squareHook = null; app.ledOverride = null; t.setup = null;
      if (!this.real && t.held != null) { t.held = null; t.changed(); }   // a demo piece left in the air goes back
      const [fenBoard, fenTurn] = st.fen ? st.fen.split(' ') : [];
      const need = st.fen && (this.i === 0 || Tour.placement(t.phys) !== fenBoard || Tour.placement(t.game.pos.b) !== fenBoard || t.game.pos.turn !== fenTurn);
      if (need) {
        const from = t.phys.slice();
        t.newGame({ mode: 'face', fen: st.fen, quiet: true, userColor: 'w' });
        app.view.setFlip(false);
        if (this.real && Tour.placement(from) !== st.fen.split(' ')[0]) {
          const target = t.game.pos.b.slice();
          this.setupList = changes(from, target);
          t.phys = from;
          t.startSetup(target, () => { this.setupList = null; this.offChange(); st.enter.call(this); this.panel(); }, { clear: false });
          if (t.setup) {
            this.onChange = () => { if (this.setupList) this.panel(); };
            t.on('change', this.onChange);
            this.panel();
            return;
          }
        }
      }
      st.enter.call(this);
      this.panel();
    },
    panel() {
      const steps = this.steps(), st = steps[this.i], t = this.app.table;
      const last = this.i === steps.length - 1;
      const text = typeof st.text === 'function' ? st.text() : st.text;
      const ov = $('#overlay'); ov.className = 'tour-wrap'; ov.innerHTML = '';
      let body;
      if (this.setupList) {
        body = h('div', {},
          h('p', {}, 'First set up this position on your board. The squares to fill glow; pieces to take off glow red.'),
          h('ol', { class: 'setup-list' }, this.setupList.map((c) => h('li', { class: c.done(t.phys) ? 'done' : '' }, c.text))));
      } else body = st.html ? st.body() : h('p', {}, text);
      const done = this.doneStep && st.interactive;
      ov.appendChild(h('div', { class: 'tour panel' },
        h('div', { class: 'row' }, h('div', { class: 'eyebrow' }, `HOW THE BOARD WORKS ${this.i + 1}/${steps.length}`), h('button', { class: 'btn tiny ghost', onclick: () => this.finish() }, 'End tutorial')),
        h('div', { class: 'tour-title' }, this.setupList ? `Set up: ${st.title.toLowerCase()}` : st.title),
        body,
        done && h('div', { class: 'doneline' }, h('span', { html: Pix.svg('check', { px: 12 }) }), h('span', {}, st.doneText || 'Done.')),
        h('div', { class: 'row end' },
          this.i > 0 && h('button', { class: 'btn ghost', onclick: () => { this.i--; this.show(); } }, 'Back'),
          (st.interactive || this.setupList) && !done && h('button', { class: 'btn ghost', onclick: () => this.next() }, this.setupList ? 'Skip set-up' : 'Skip step'),
          (!st.interactive || done) && !this.setupList && h('button', { class: 'btn primary', onclick: () => (last ? this.finish() : this.next()) }, last ? 'Finish' : 'Next step'))));
    },
    next() {
      clearInterval(this.wait); this.offChange();
      const t = this.app.table;
      if (this.setupList && t.setup) { t.setup = null; t.phys = t.game.pos.b.slice(); this.setupList = null; t.changed(); }
      if (this.i >= this.steps().length - 1) return this.finish();
      this.i++; this.show();
    },
    placement(b) { return C.toFEN({ b, turn: 'w', castle: '', ep: -1, half: 0, full: 1 }).split(' ')[0]; },
  };

  CB.Tour = Tour;
})();
