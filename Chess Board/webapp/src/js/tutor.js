/* Tutoring: the Learn tab. A path of lessons (Duolingo-style), the puzzle player
 * (voice and lights guide the set-up one piece at a time, you find the mate, the
 * defence answers in cyan),
 * hints that escalate, hearts, XP, streak, review of missed puzzles, and a
 * sandbox: set up any position and the coach looks for a mate. */
(function () {
  const CB = globalThis.CB;
  const { h, $, toast, modal } = CB.UI;
  const C = CB.Chess, E = CB.Engine, L = CB.Lessons, Store = CB.Store, S = CB.Speech, P = CB.Personas, Pix = CB.Pix;
  const PALETTE = ['K', 'Q', 'R', 'B', 'N', 'P', 'k', 'q', 'r', 'b', 'n', 'p'];

  const Tutor = {
    app: null, lesson: null, p: null, state: 'path', coachLine: '', edit: null,
    // Setting up: the step is said once, again every REPEAT_MS until it is done, and no more
    // after MAX_REPEATS with nothing moving on the board (until something does)
    REPEAT_MS: 20000, MAX_REPEATS: 15, SETTLE_MS: 1500, step: null, talking: null,

    setup(app) {
      if (this.app) return;
      this.app = app;
      const t = app.table;
      t.on('move', (e, by, before) => { if (t.mode === 'tutor' && this.lesson) this.onMove(e, by, before); });
      t.on('change', () => this.guide());
      t.on('pendingDone', () => { if (t.mode === 'tutor' && this.p && this.p.phase === 'answer') { this.p.phase = 'play'; this.render(); } });
    },
    pr() { return L.refill(Store.data.progress); },
    coach(event, vars = {}, fallback = '', extra = '') {
      const p = this.app.persona();
      let line = P.line(p.id, event, vars) || fallback;
      if (extra) line = line ? line + ' ' + extra : extra;
      if (!line) return;
      this.coachLine = S.display(line, Store.s.bleep);
      this.talk(line);
      const box = $('#coach-line'); if (box) box.textContent = this.coachLine;
    },
    talk(line) {
      const done = Promise.resolve(this.app.speakLine(line, this.app.persona())).catch(() => {}).then(() => { if (this.talking === done) this.talking = null; });
      this.talking = done;
    },

    // ---- setting up, one piece at a time ----
    stepNow() {
      const t = this.app && this.app.table;
      return t && this.p && this.p.phase === 'setup' ? t.setupStep() : null;
    },
    stepText: (st) => L.stepText(st),
    // Called on every change on the board: a new step is said; the same one only starts its
    // 20 seconds again, because something is happening
    guide() {
      const st = this.stepNow();
      if (!st) return this.stopGuide();
      const t = this.app.table, key = this.stepText(st), left = t.setupMissing(), was = this.step;
      if (was && was.key === key && was.left === left) return;
      const g = this.step = was || { timer: 0, repeats: 0 };
      const same = g.sq === st.sq, done = g.sq == null || t.phys[g.sq] === t.setup.target[g.sq];
      const lifted = same && !st.off && st.from == null;          // the piece asked for is in the air
      const news = g.key !== key && !lifted;
      Object.assign(g, { key, left, sq: st.sq, repeats: 0 });
      if (news) this.later(done ? 0 : this.SETTLE_MS, true);      // a piece sliding past isn't put down yet
      else if (!g.news && !g.waiting) this.later(this.REPEAT_MS);
    },
    // news: a step that turns out to be the one just said again waits for its repeat
    later(ms, news = false) {
      const g = this.step;
      clearTimeout(g.timer);
      g.news = news;                                              // a new step is still to be said
      g.timer = setTimeout(() => {
        const st = this.step === g && this.stepNow();
        g.news = false;
        if (!st) return;
        if (news && g.said === this.stepText(st)) this.later(this.REPEAT_MS);
        else this.sayStep();
      }, ms);
    },
    // Says the step as it is now, after whatever is being said (never a queue of old ones)
    sayStep() {
      const g = this.step, st = this.stepNow();
      if (!g || !st) return;
      if (this.talking) {
        clearTimeout(g.timer);
        if (!g.waiting) { g.waiting = true; this.talking.then(() => { g.waiting = false; if (this.step === g) this.sayStep(); }); }
        return;
      }
      g.said = this.stepText(st);
      this.talk(g.said);
      clearTimeout(g.timer);
      g.timer = setTimeout(() => { if (this.step === g && ++g.repeats <= this.MAX_REPEATS) this.sayStep(); }, this.REPEAT_MS);
    },
    stopGuide() { if (this.step) clearTimeout(this.step.timer); this.step = null; },

    // ---- lessons ----
    startLesson(id, { review = false } = {}) {
      const pr = this.pr();
      clearTimeout(this.nextTimer); this.p = null; this.coachLine = '';
      if (CB.LDR) CB.LDR.forgetTab();
      let lesson;
      if (review) {
        if (!pr.missed.length) return toast('Nothing to review: no missed puzzles.');
        lesson = { id: 'review', title: 'Review', icon: 'repeat', tip: 'Puzzles you missed. No hearts lost here, and each one you solve first try gives a heart back.', puzzles: pr.missed.slice(0, 5).map((m) => ({ fen: m.fen, name: m.name || '', n: m.n })), review: true };
      } else {
        const l = L.find(id);
        if (!l) return;
        if (pr.hearts <= 0) return this.noHearts();
        lesson = Object.assign({}, l, { puzzles: l.puzzles.map((x) => Object.assign({ n: l.unit.n }, x)) });
      }
      this.lesson = Object.assign(lesson, { i: 0, mistakes: 0, hints: 0, xp: 0, solvedFirst: 0 });
      this.state = 'lesson';
      this.app.table.showDanger = false;
      this.app.promptOverride = () => this.prompt();
      this.app.setTab('learn');
      this.coach('lessonStart', { name: lesson.title }, `${lesson.title}. Let's go.`);
      this.loadPuzzle();
    },
    loadPuzzle() {
      const l = this.lesson, x = l.puzzles[l.i], pos = C.parseFEN(x.fen);
      this.p = { fen: x.fen, name: x.name, n: x.n, left: x.n, side: pos.turn, misses: 0, hintLevel: 0, shown: false, phase: 'setup' };
      const t = this.app.table;
      t.extraLeds = null; t.hint = null;
      this.app.view.setFlip(Store.s.flip !== (pos.turn === 'b'));
      t.startSetup(pos.b, () => this.beginPlay(), { clear: false, guide: true });
      this.render();
    },
    beginPlay() {
      const p = this.p, t = this.app.table;
      p.phase = 'play';
      this.app.oppName = 'The defence';
      t.newGame({ mode: 'tutor', userColor: p.side, fen: p.fen, quiet: true, oppName: 'The defence', oppKind: 'bot', opponent: (pos) => this.defend(pos) });
      this.coach('setupDone', {}, 'Ready.');
      this.render();
    },
    defend(pos) {
      return new Promise((resolve) => setTimeout(() => {
        if (!this.p || this.p.phase !== 'reply') return resolve({ move: null });
        resolve({ move: E.defend(pos, this.p.left) });
      }, 650));
    },
    onMove(e, by, before) {
      const p = this.p, t = this.app.table;
      if (!p) return;
      t.extraLeds = null;
      if (by !== 'user') { p.phase = 'answer'; this.render(); return; }
      if (p.phase !== 'play') return;
      const verdict = L.judge(before, e.move, p.left);
      if (verdict === 'mate') return this.solved();
      if (verdict === 'good') {
        p.left--; p.phase = 'reply';
        if (Store.s.voice) S.chime('ok', 0.06 * Store.s.volume);
        this.coach('goodMove', {}, 'Good.');
        this.render();
        return;
      }
      this.wrong(before);
    },
    wrong(before) {
      const p = this.p, l = this.lesson, t = this.app.table;
      p.phase = 'wrong'; p.misses++; l.mistakes++;
      t.paused = true;
      if (!l.review) L.loseHeart(Store.data.progress);
      Store.save();
      if (Store.s.voice) S.chime('wrong', 0.08 * Store.s.volume);
      this.coach('lessonFail', {}, 'Not quite.');
      this.render();
      setTimeout(() => {
        // take the move back (on the real board: the lights show where the piece goes back to)
        t.token++; t.thinking = false; t.pending = null; t.over = false;
        if (t.game.history.length) t.game.undo();
        t.phys = t.game.pos.b.slice(); t.paused = false;
        p.phase = 'play';
        if (p.misses >= 3 && !p.shown) this.showAnswer();
        else if (!l.review && Store.data.progress.hearts <= 0) return this.noHearts();
        t.changed();
        this.render();
      }, 1100);
    },
    hint() {
      const p = this.p, t = this.app.table;
      if (!p || p.phase !== 'play') return;
      const m = E.findMate(t.game.pos, p.left);
      if (!m) return;
      p.hintLevel++; this.lesson.hints++;
      if (p.hintLevel === 1) {
        t.extraLeds = { [m.from]: { color: 'hint', effect: 'spin', speed: 1 } };
        this.coach('hint', {}, 'Hint.', `Look at your ${C.NAMES[m.piece.toLowerCase()]}.`);
      } else {
        t.extraLeds = null; t.setHint(m);
        this.coach('hint', {}, 'Hint.', `${S.sanToWords(C.san(t.game.pos, m))}.`);
      }
      t.changed(); this.render();
    },
    showAnswer() {
      const p = this.p, t = this.app.table;
      const m = E.findMate(t.game.pos, p.left);
      p.shown = true;
      if (m) { t.setHint(m); this.coach('none', {}, '', `Here is the idea: ${S.sanToWords(C.san(t.game.pos, m))}. Play it on the board.`); }
      this.remember();
    },
    remember() {
      const pr = Store.data.progress, p = this.p;
      if (!pr.missed.some((m) => m.fen === p.fen)) pr.missed.unshift({ fen: p.fen, n: p.n, name: p.name || '' });
      pr.missed = pr.missed.slice(0, 30);
      Store.save();
    },
    // Claude explains (needs a key; the built-in hints work without one)
    async askClaude(kind) {
      const p = this.p, l = this.lesson, t = this.app.table;
      if (!p || this.asking) return;
      clearTimeout(this.nextTimer);   // stay on this puzzle while Claude talks
      this.asking = true; this.render();
      try {
        const played = t.game.history.map((e) => e.san);
        const line = CB.Claude.mateLine(C.parseFEN(p.fen), p.n);
        const text = await CB.Claude.coach({ kind, persona: this.app.persona(), fen: p.fen, n: p.n, line, played, title: l.title, tip: l.tip });
        if (this.p === p) { if (kind === 'hint') { p.hintLevel = Math.max(p.hintLevel, 1); l.hints++; } this.coach('none', {}, '', text); }
      } catch (err) { toast("Claude couldn't answer: " + err.message + '.', 4000); }
      this.asking = false;
      if (this.p === p) this.render();
    },
    solved() {
      const p = this.p, l = this.lesson, pr = Store.data.progress;
      p.phase = 'solved';
      if (CB.Secrets) for (const id of CB.Secrets.afterPuzzle(p)) CB.Secrets.unlock(id, this.app);
      const xp = L.puzzleXP(p);
      l.xp += xp;
      if (xp === 10) l.solvedFirst++;
      if (p.misses || p.hintLevel) this.remember();
      if (l.review && !p.misses && !p.hintLevel && !p.shown) {
        pr.missed = pr.missed.filter((m) => m.fen !== p.fen);
        pr.hearts = Math.min(L.HEARTS, pr.hearts + 1);
      }
      Store.save();
      if (Store.s.voice) S.chime('win', 0.1 * Store.s.volume);
      this.coach('lessonPass', {}, 'Solved.');
      this.render();
      clearTimeout(this.nextTimer);
      this.nextTimer = setTimeout(() => this.next(), 2200);
    },
    next() {
      const l = this.lesson;
      if (!l || this.p.phase !== 'solved') return;
      if (l.i + 1 < l.puzzles.length) { l.i++; this.loadPuzzle(); }
      else this.finish();
    },
    finish() {
      const l = this.lesson, pr = Store.data.progress;
      const stars = L.stars(l.mistakes, l.hints);
      const bonus = 10 + (stars === 3 ? 5 : 0);
      l.xp += bonus; l.stars = stars;
      pr.xp += l.xp;
      if (!l.review) pr.lessons[l.id] = { stars: Math.max(stars, (pr.lessons[l.id] || {}).stars || 0), at: Date.now() };
      l.streak = L.bumpStreak(pr);
      Store.save();
      this.state = 'done';
      this.app.ledShow('rainbow');
      setTimeout(() => this.app.ledShow(null), 2500);
      this.render();
    },
    leave() {
      if (!this.app) return;
      clearTimeout(this.nextTimer); this.stopGuide();
      const t = this.app.table;
      this.lesson = null; this.p = null; this.state = 'path'; this.edit = null;
      this.app.promptOverride = null; this.app.squareHook = null;
      t.showDanger = Store.s.showDanger; t.extraLeds = null; t.paused = false;
      t.newGame({ quiet: true });
      this.render();
    },
    noHearts() {
      const pr = this.pr(), mins = Math.ceil(L.nextHeartIn(pr) / 60000);
      if (this.lesson) this.leave();
      this.state = 'nohearts';
      this.render();
      if (this.app.tab !== 'learn') this.app.setTab('learn');
      toast(`Out of hearts. One comes back in ${mins} min.`);
    },

    // ---- the board's prompt line while in a lesson ----
    prompt() {
      const p = this.p, t = this.app.table;
      const st = this.stepNow();
      if (st) return { text: `${this.stepText(st)} ${t.setupMissing()} to go.`, btn: h('button', { class: 'btn tiny', onclick: () => this.sayStep() }, 'Say it again') };
      if (!p || t.setup || t.pending) return null;
      const side = p.side === 'w' ? 'White' : 'Black';
      if (p.phase === 'play') return { text: `${side} to move · mate in ${p.left}${p.n > 1 && p.left < p.n ? ' (keep going)' : ''}`, btn: h('button', { class: 'btn tiny', onclick: () => this.hint() }, 'Hint') };
      if (p.phase === 'reply') return { text: 'The defence is answering…' };
      if (p.phase === 'wrong') return { text: 'Not that one. The move goes back.' };
      if (p.phase === 'solved') return { text: 'Checkmate!', btn: h('button', { class: 'btn tiny', onclick: () => this.next() }, 'Next →') };
      return null;
    },

    // ---- sandbox: set up any position ----
    startEdit() {
      const t = this.app.table;
      this.state = 'edit';
      this.edit = { piece: 'Q', side: 'w' };
      if (CB.LDR) CB.LDR.forgetTab();
      t.showDanger = false;
      t.newGame({ quiet: true });
      t.phys = new Array(64).fill(null);
      t.phys[C.sqIndex('e1')] = 'K'; t.phys[C.sqIndex('e8')] = 'k';
      this.app.squareHook = (sq) => { if (this.state !== 'edit') return true; const pc = this.edit.piece; t.phys[sq] = t.phys[sq] === pc || pc === 'x' ? null : pc; t.changed(); return false; };
      t.changed();
      this.render();
    },
    editFEN() {
      const b = this.app.table.phys;
      let out = '';
      for (let r = 7; r >= 0; r--) {
        let e = 0;
        for (let f = 0; f < 8; f++) { const pc = b[r * 8 + f]; if (!pc) e++; else { if (e) out += e; e = 0; out += pc; } }
        if (e) out += e;
        if (r) out += '/';
      }
      return `${out} ${this.edit.side} - - 0 1`;
    },
    editProblem() {
      const b = this.app.table.phys;
      const count = (p) => b.filter((x) => x === p).length;
      if (count('K') !== 1 || count('k') !== 1) return 'Each side needs exactly one king.';
      for (let f = 0; f < 8; f++) if (/p/i.test(b[f] || '') || /p/i.test(b[56 + f] || '')) return 'Pawns can’t stand on the first or last rank.';
      const pos = C.parseFEN(this.editFEN());
      if (C.inCheck(Object.assign({}, pos, { turn: C.other(pos.turn) }))) return 'The side not to move is in check: that can’t happen.';
      return null;
    },
    async findInEdit() {
      const bad = this.editProblem();
      if (bad) return toast(bad);
      const fen = this.editFEN(), pos = C.parseFEN(fen);
      const st = C.status(pos);
      if (st === 'mate' || st === 'stalemate') return toast(st === 'mate' ? 'That is already checkmate.' : 'That is stalemate.');
      toast('The coach is looking…', 1200);
      await new Promise((r) => setTimeout(r, 50));
      const n = L.mateDepth(pos, 3);
      if (!n) {
        const go = await modal('No forced mate in 3', 'Play this position out against the bot instead?', [{ label: 'Keep editing', value: false }, { label: 'Play it', value: true, primary: true }]);
        if (go) { this.leave(); this.app.startGame('bot', { fen, color: pos.turn, level: Store.s.botLevel, brain: 'engine' }); }
        return;
      }
      this.app.squareHook = null;
      this.lesson = { id: 'sandbox', title: 'Your position', icon: 'board', tip: `There is a forced mate in ${n}. Find it.`, puzzles: [{ fen, n, name: 'Your position' }], i: 0, mistakes: 0, hints: 0, xp: 0, solvedFirst: 0, review: true };
      this.state = 'lesson';
      this.app.promptOverride = () => this.prompt();
      this.coach('lessonStart', {}, `Mate in ${n}. Over to you.`);
      this.loadPuzzle();
    },

    // ---- rendering ----
    refresh() {
      if (this.app.tab !== 'learn') return;
      const st = $('#tutor-status'); if (st) st.textContent = this.statusText();
      const box = $('#setup-step'), step = this.stepNow();
      if (box && step && box.dataset.step !== this.stepText(step)) box.replaceWith(this.stepView(step));
    },
    // The step on screen: which piece, where, and a button to hear it again
    stepView(st) {
      const text = this.stepText(st);
      return h('div', { id: 'setup-step', class: 'setup-step', 'data-step': text },
        h('span', { class: 'step-piece', html: st.piece === 'x' ? Pix.svg('cross', { px: 30 }) : Pix.pieceSvg(st.piece, C.colorOf(st.piece) === 'w', 40) }),
        h('b', {}, text),
        h('button', { class: 'btn tiny', onclick: () => this.sayStep() }, 'Say it again'));
    },
    statusText() {
      const p = this.p, t = this.app.table;
      if (!p) return '';
      if (t.setup) {
        const n = t.setupMissing(), gone = t.setup.gone;
        return `Set up the position: ${n} square${n === 1 ? '' : 's'} to go. The bright square is next; red ones come off.` +
          (gone ? ` ${gone} piece${gone === 1 ? ' is' : 's are'} on tiles that aren't plugged in and count${gone === 1 ? 's' : ''} as placed.` : '');
      }
      if (t.pending) return `The defence played ${t.pending.san}. Make that move on the board (cyan).`;
      return { play: `${p.side === 'w' ? 'White' : 'Black'} to move. Mate in ${p.left}.`, reply: 'Good move. The defence is thinking…', wrong: 'Not quite: that lets the king out. Try again.', solved: 'Checkmate!', answer: '' }[p.phase] || '';
    },
    render() {
      if (!this.app || this.app.tab !== 'learn') return;
      const panel = $('#panel'); if (!panel) return;
      panel.innerHTML = ''; panel.appendChild(this.view());
    },
    statsRow() {
      const pr = this.pr(), mins = Math.ceil(L.nextHeartIn(pr) / 60000);
      return h('div', { class: 'tutor-stats' },
        h('span', { title: 'Days in a row', html: Pix.svg('flame', { px: 14 }) + ` ${L.liveStreak(pr)}` }),
        h('span', { title: 'Experience', html: Pix.svg('bolt', { px: 14 }) + ` ${pr.xp} XP` }),
        h('span', { class: 'hearts', title: pr.hearts < L.HEARTS ? `Next heart in ${mins} min` : 'Full', html: Pix.row('heart', 'heartOff', pr.hearts, L.HEARTS, 13) }));
    },
    view() {
      if (this.state === 'lesson' && this.lesson) return this.lessonView();
      if (this.state === 'done' && this.lesson) return this.doneView();
      if (this.state === 'edit') return this.editView();
      return this.pathView();
    },
    pathView() {
      const pr = this.pr(), wrap = h('div', {});
      wrap.appendChild(h('div', { class: 'row' }, h('div', { class: 'panel-title with-icon', html: Pix.svg('cap', { px: 16 }) + '<span>Tutoring</span>' }), this.statsRow()));
      if (this.state === 'nohearts' || pr.hearts <= 0) {
        wrap.appendChild(h('div', { class: 'notice' }, `Out of hearts. One comes back every 20 minutes (next in ${Math.ceil(L.nextHeartIn(pr) / 60000)} min). Review puzzles cost none and give hearts back.`));
        this.state = 'path';
      }
      for (const u of L.UNITS) {
        wrap.appendChild(h('div', { class: 'unit' }, h('div', { class: 'unit-title' }, u.title), h('div', { class: 'unit-blurb' }, u.blurb)));
        const path = h('div', { class: 'path' });
        u.lessons.forEach((l, i) => {
          const open = L.unlocked(l.id, pr.lessons), stars = (pr.lessons[l.id] || {}).stars || 0;
          path.appendChild(h('button', { class: 'node' + (open ? '' : ' locked') + (stars ? ' done' : ''), style: { marginLeft: [0, 46, 92, 46][i % 4] + 'px' }, onclick: () => (open ? this.startLesson(l.id) : toast('Finish the lesson before it first')) },
            h('span', { class: 'node-dot', html: Pix.svg(open ? l.icon : 'lock', { px: 22 }) }),
            h('span', { class: 'node-text' }, h('b', {}, l.title), h('span', { class: 'stars' }, h('span', { html: Pix.row('star', null, stars, 3, 11) }), ` · ${l.puzzles.length} puzzles`))));
        });
        wrap.appendChild(path);
      }
      wrap.appendChild(h('div', { class: 'panel-title small' }, 'Practice'));
      wrap.appendChild(h('button', { class: 'mode-card c-hint', disabled: !pr.missed.length, onclick: () => this.startLesson(null, { review: true }) },
        h('div', { class: 'mode-icon', html: Pix.svg('repeat', { px: 22 }) }), h('div', {}, h('div', { class: 'mode-name' }, `Review (${pr.missed.length})`), h('div', { class: 'mode-blurb' }, 'Puzzles you missed or needed hints for. Solving them gives hearts back.'))));
      wrap.appendChild(h('button', { class: 'mode-card c-target', onclick: () => this.startEdit() },
        h('div', { class: 'mode-icon', html: Pix.svg('board', { px: 22 }) }), h('div', {}, h('div', { class: 'mode-name' }, 'Your own position'), h('div', { class: 'mode-blurb' }, 'Set up any position. The coach looks for a mate and walks you through it.'))));
      return wrap;
    },
    lessonView() {
      const l = this.lesson, p = this.p, wrap = h('div', { class: 'lesson' });
      wrap.appendChild(h('div', { class: 'row' }, h('button', { class: 'btn tiny', onclick: () => this.leave() }, 'Leave'), h('div', { class: 'panel-title with-icon' }, h('span', { html: Pix.svg(l.icon || 'cap', { px: 16 }) }), h('span', {}, l.title)), l.review ? h('span', {}) : this.statsRow()));
      const bar = h('div', { class: 'lesson-bar' }, h('div', { style: { width: ((l.i + (p && p.phase === 'solved' ? 1 : 0)) / l.puzzles.length * 100) + '%' } }));
      wrap.appendChild(bar);
      wrap.appendChild(h('div', { class: 'coach' }, h('span', { class: 'coach-icon', html: Pix.svg(this.app.persona().icon, { px: 20 }) }), h('span', { id: 'coach-line' }, this.coachLine || l.tip)));
      if (l.i === 0 && p && p.phase === 'setup') wrap.appendChild(h('p', { class: 'dim small' }, l.tip));
      if (p && p.name) wrap.appendChild(h('div', { class: 'puzzle-name' }, p.name));
      const step = this.stepNow();
      if (step) wrap.appendChild(this.stepView(step));
      wrap.appendChild(h('div', { id: 'tutor-status', class: 'status-line' }, this.statusText()));
      const t = this.app.table;
      wrap.appendChild(h('div', { class: 'row wrap' },
        t.setup && h('button', { class: 'btn', onclick: () => t.fillSetup() }, 'Place all (demo)'),
        p && p.phase === 'play' && h('button', { class: 'btn', onclick: () => this.hint() }, p.hintLevel ? 'Bigger hint' : 'Hint'),
        p && p.phase === 'play' && p.misses > 0 && !p.shown && h('button', { class: 'btn', onclick: () => { this.showAnswer(); t.changed(); this.render(); } }, 'Show me'),
        p && p.phase === 'play' && CB.Claude && CB.Claude.enabled() && h('button', { class: 'btn', disabled: !!this.asking, onclick: () => this.askClaude('hint') }, this.asking ? 'Asking…' : 'Ask Claude'),
        p && p.phase === 'solved' && CB.Claude && CB.Claude.enabled() && h('button', { class: 'btn', disabled: !!this.asking, onclick: () => this.askClaude('why') }, this.asking ? 'Asking…' : 'Why it works'),
        p && p.phase === 'solved' && h('button', { class: 'btn primary', onclick: () => this.next() }, l.i + 1 < l.puzzles.length ? 'Next puzzle →' : 'Finish →')));
      wrap.appendChild(h('p', { class: 'dim small' }, `Puzzle ${l.i + 1} of ${l.puzzles.length}. Any move that keeps the mate going counts.`));
      return wrap;
    },
    doneView() {
      const l = this.lesson, wrap = h('div', { class: 'lesson done' });
      wrap.appendChild(h('div', { class: 'panel-title' }, l.id === 'sandbox' ? 'Solved' : l.review ? 'Review done' : 'Lesson complete'));
      wrap.appendChild(h('div', { class: 'big-stars', html: Pix.row('star', null, l.stars, 3, 30) }));
      wrap.appendChild(h('div', { class: 'kv' }, h('span', {}, 'XP'), h('b', {}, '+' + l.xp)));
      wrap.appendChild(h('div', { class: 'kv' }, h('span', {}, 'First try'), h('b', {}, `${l.solvedFirst} of ${l.puzzles.length}`)));
      wrap.appendChild(h('div', { class: 'kv' }, h('span', {}, 'Streak'), h('b', { class: 'with-icon', html: Pix.svg('flame', { px: 14 }) + `<span>${l.streak} day${l.streak === 1 ? '' : 's'}</span>` })));
      const list = L.all(), i = list.findIndex((x) => x.id === l.id), nxt = list[i + 1];
      if (l.id === 'sandbox') {
        wrap.appendChild(h('div', { class: 'row wrap' },
          h('button', { class: 'btn', onclick: () => this.leave() }, 'Back to the path'),
          h('button', { class: 'btn primary', onclick: () => this.startEdit() }, 'Set up another')));
        return wrap;
      }
      wrap.appendChild(h('div', { class: 'row wrap' },
        h('button', { class: 'btn', onclick: () => this.leave() }, 'Back to the path'),
        h('button', { class: 'btn', onclick: () => (l.review ? this.startLesson(null, { review: true }) : this.startLesson(l.id)) }, 'Again'),
        nxt && !l.review && h('button', { class: 'btn primary', onclick: () => this.startLesson(nxt.id) }, `Next: ${nxt.title} →`)));
      return wrap;
    },
    editView() {
      const e = this.edit, wrap = h('div', {});
      wrap.appendChild(h('div', { class: 'row' }, h('button', { class: 'btn tiny', onclick: () => this.leave() }, '← Back'), h('div', { class: 'panel-title with-icon', html: Pix.svg('board', { px: 16 }) + '<span>Your own position</span>' })));
      wrap.appendChild(h('p', { class: 'dim small' }, 'On the real board, just put the pieces down: the readers see them. Here, pick a piece and tap squares (tap again to remove).'));
      const pal = h('div', { class: 'palette' });
      for (const pc of PALETTE.concat(['x'])) pal.appendChild(h('button', { class: 'btn pal' + (e.piece === pc ? ' on' : ''), onclick: () => { e.piece = pc; this.render(); }, title: pc === 'x' ? 'Remove' : (pc === pc.toUpperCase() ? 'White ' : 'Black ') + C.NAMES[pc.toLowerCase()], html: pc === 'x' ? Pix.svg('cross', { px: 18 }) : Pix.pieceSvg(pc, pc === pc.toUpperCase(), 24) }));
      wrap.appendChild(pal);
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'To move'), h('div', { class: 'seg' }, ...[['w', 'White'], ['b', 'Black']].map(([v, lbl]) => h('button', { class: e.side === v ? 'on' : '', onclick: () => { e.side = v; this.render(); } }, lbl)))));
      const t = this.app.table;
      wrap.appendChild(h('div', { class: 'row wrap' },
        h('button', { class: 'btn', onclick: () => { t.phys = new Array(64).fill(null); t.changed(); } }, 'Clear'),
        h('button', { class: 'btn', onclick: () => { t.phys = C.parseFEN(C.START).b.slice(); t.changed(); } }, 'Start position'),
        h('button', { class: 'btn', onclick: () => { const x = L.all()[Math.floor(Math.random() * L.all().length)]; const pz = x.puzzles[Math.floor(Math.random() * x.puzzles.length)]; const pos = C.parseFEN(pz.fen); t.phys = pos.b.slice(); e.side = pos.turn; t.changed(); this.render(); } }, 'Surprise me'),
        h('button', { class: 'btn primary', onclick: () => this.findInEdit() }, 'Find the mate')));
      return wrap;
    },
  };

  CB.Tutor = {
    render(app) { Tutor.setup(app); return Tutor.view(); },
    refresh() { Tutor.refresh(); },
    // another game is starting on the board: drop the lesson without touching the table
    abandon() {
      if (!Tutor.app || (!Tutor.lesson && Tutor.state !== 'edit')) return;
      clearTimeout(Tutor.nextTimer); Tutor.stopGuide();
      const app = Tutor.app, t = app.table;
      Tutor.lesson = null; Tutor.p = null; Tutor.edit = null; Tutor.state = 'path';
      app.promptOverride = null; app.squareHook = null;
      t.showDanger = Store.s.showDanger; t.extraLeds = null; t.paused = false;
    },
    _: Tutor,
  };
})();
