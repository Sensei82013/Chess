/* The two-minute tour: what the lights mean, by doing it on the board, then the
 * game modes and the commentary. Skippable, replayable from Settings. */
(function () {
  const CB = globalThis.CB;
  const { h, $ } = CB.UI;
  const C = CB.Chess, Store = CB.Store, P = CB.Personas;
  const sq = C.sqIndex;

  const Tour = {
    offer(app) {
      this.app = app;
      const ov = $('#overlay'); ov.className = 'tour-wrap';
      ov.innerHTML = '';
      ov.appendChild(h('div', { class: 'tour panel' },
        h('div', { class: 'eyebrow' }, 'TOUR'),
        h('p', {}, 'Two minutes on what the lights mean and the game modes?'),
        h('div', { class: 'row end' }, h('button', { class: 'btn ghost', onclick: () => this.finish() }, 'No thanks'), h('button', { class: 'btn primary', onclick: () => this.start(app) }, 'Show me'))));
    },
    start(app) {
      this.app = app; this.i = 0; this.wait = null;
      app.setTab('play'); app.playView = 'tour'; app.render();
      this.show();
    },
    finish() {
      const app = this.app;
      $('#overlay').innerHTML = ''; $('#overlay').className = '';
      app.squareHook = null; app.ledOverride = null; app.promptOverride = null;
      app.table.paused = false;
      app.table.showDanger = Store.s.showDanger;
      app.table.newGame({ quiet: true });
      app.playView = 'modes'; app.render();
      Store.data.tourDone = true; Store.save();
    },
    steps() {
      const app = this.app, t = app.table;
      const position = (fen, mode = 'face') => { t.newGame({ mode, fen, quiet: true, userColor: 'w' }); app.view.setFlip(false); };
      return [
        { title: 'Lights under every square', text: 'Each square has 4 lights hidden round its ring, shining through the slits. Brightness flows round the ring; the faster it spins, the more it wants your attention.',
          enter() { position(C.START); app.ledOverride = { [sq('c3')]: { color: 'target', effect: 'breathe' }, [sq('d4')]: { color: 'bot', effect: 'spin' }, [sq('e5')]: { color: 'friend', effect: 'spin', speed: 0.6 }, [sq('f6')]: { color: 'check', effect: 'spin', speed: 2 } }; app.sync(); } },
        { title: 'Pick up a piece', text: 'Lift the pawn on e2 (tap it). The board feels it leave through the NFC reader under the square.', interactive: true,
          enter() { app.ledOverride = null; position(C.START); this.hook((s) => s === sq('e2')); this.waitFor(() => t.held === sq('e2')); } },
        { title: 'Green means it can go there', text: 'The green squares are its legal moves. Put it on e4.', interactive: true,
          enter() { this.hook((s) => s === sq('e4') || s === sq('e2')); this.waitFor(() => t.game.history.length === 1 && t.game.history[0].san === 'e4'); } },
        { title: "Your opponent's move", text: 'When the bot moves, its piece spins cyan and the square to put it on glows. A friend’s move is pink. Lift the black pawn on e7 and put it on e5.', interactive: true,
          enter() { t.mode = 'bot'; t.userColor = 'w'; t.oppKind = 'bot'; t.remoteMove('e5'); app.oppName = 'the bot'; this.hook(null); this.waitFor(() => !t.pending && t.game.history.length === 2); } },
        { title: 'Amber is danger, orange is a capture', text: 'Your e4 pawn glows amber: a black knight can take it. Your knight can take the pawn on e5: lift the knight on f3 and put it on e5 (it lights orange).', interactive: true,
          enter() { position('rnbqkb1r/pppp1ppp/5n2/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3', 'face'); t.showDanger = true; this.hook(null); this.waitFor(() => t.game.history.some((e) => e.san === 'Nxe5')); } },
        { title: 'Red spinning is check', text: 'The black queen checks your king. Block it: move the g2 pawn to g3.', interactive: true,
          enter() { position('rnb1kbnr/pppp1ppp/8/4p3/4P2q/5P2/PPPP2PP/RNBQKBNR w KQkq - 1 3', 'face'); this.hook(null); this.waitFor(() => t.game.history.some((e) => e.san === 'g3')); } },
        { title: 'A red flash: not allowed', text: 'Put a piece somewhere it can’t go and its square flashes red (the board says so too). Try it: lift the knight on b1 and tap b3.', interactive: true,
          enter() { position(C.START); this.hook(null); this.wrongSeen = false; const f = () => { this.wrongSeen = true; }; t.on('wrong', f); this.waitFor(() => this.wrongSeen, () => { t.handlers.wrong = t.handlers.wrong.filter((x) => x !== f); }); } },
        { title: 'Four ways to play', html: true,
          body: () => h('div', { class: 'tour-modes' }, app.MODES.map((m) => h('div', { class: `mini c-${m.color}` }, h('b', {}, m.emoji + ' ' + m.name), h('span', {}, m.blurb)))),
          enter() { position(C.START); app.ledOverride = { [sq('d4')]: { color: 'bot', effect: 'spin' }, [sq('e4')]: { color: 'friend', effect: 'spin' }, [sq('d5')]: { color: 'hint', effect: 'spin' }, [sq('e5')]: { color: 'target', effect: 'breathe' } }; app.sync(); } },
        { title: 'Pick a personality', html: true,
          body: () => h('div', {}, h('p', { class: 'small' }, 'The board talks while you play. Choose how nice it is, per game. Tap ▶ to hear one.'), app.personaPicker(Store.s.persona, (id) => { Store.set('persona', id); this.show(); })),
          enter() { app.ledOverride = null; app.sync(); } },
        { title: 'That’s it', text: 'Replay this any time from Settings → Help. Have fun, and be nice to the knights.',
          enter() { const L = {}; for (let s = 0; s < 64; s += 1) if ((s + (s >> 3)) % 5 === 0) L[s] = { effect: 'chase', speed: 0.8 }; app.ledOverride = L; app.sync(); } },
      ];
    },
    hook(allow) {
      this.app.squareHook = allow ? (s) => (allow(s) ? true : false) : null;
    },
    waitFor(cond, cleanup) {
      clearInterval(this.wait);
      this.wait = setInterval(() => {
        if (cond()) {
          clearInterval(this.wait);
          if (cleanup) cleanup();
          CB.Speech.chime('ok', 0.12);
          this.doneStep = true;
          setTimeout(() => this.next(), 700);
        }
      }, 120);
    },
    show() {
      const steps = this.steps(), st = steps[this.i], app = this.app;
      clearInterval(this.wait); this.doneStep = false;
      app.squareHook = null;
      st.enter.call(this);
      const ov = $('#overlay'); ov.className = 'tour-wrap'; ov.innerHTML = '';
      ov.appendChild(h('div', { class: 'tour panel' },
        h('div', { class: 'row' }, h('div', { class: 'eyebrow' }, `TOUR ${this.i + 1}/${steps.length}`), h('button', { class: 'btn tiny ghost', onclick: () => this.finish() }, 'Skip tour')),
        h('div', { class: 'tour-title' }, st.title),
        st.html ? st.body() : h('p', {}, st.text),
        h('div', { class: 'row end' },
          this.i > 0 && h('button', { class: 'btn ghost', onclick: () => { this.i--; this.show(); } }, 'Back'),
          st.interactive && h('button', { class: 'btn ghost', onclick: () => this.next() }, 'Skip step'),
          !st.interactive && h('button', { class: 'btn primary', onclick: () => (this.i === steps.length - 1 ? this.finish() : this.next()) }, this.i === steps.length - 1 ? 'Finish' : 'Next'))));
    },
    next() {
      clearInterval(this.wait);
      if (this.i >= this.steps().length - 1) return this.finish();
      this.i++; this.show();
    },
  };

  CB.Tour = Tour;
})();
