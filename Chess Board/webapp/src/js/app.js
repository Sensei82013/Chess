/* The app: tabs (Play, Learn, Board, Settings), the board, the speaker line
 * under it, and the glue between the table, the commentary and the board link. */
(function () {
  const CB = globalThis.CB;
  const { h, $, toast, modal } = CB.UI;
  const C = CB.Chess, E = CB.Engine, S = CB.Speech, P = CB.Personas, Store = CB.Store;
  const VERSION = '__VERSION__';

  const MODES = [
    { id: 'bot', name: 'Bot Lover', color: 'bot', emoji: '🤖', blurb: 'Play an AI. It tells you its moves with the lights and a voice: "Knight to g4."' },
    { id: 'ldr', name: 'Long Distance Relationship', color: 'friend', emoji: '💌', blurb: 'Your friend moves a piece on their board, anywhere in the world, and it lights up on yours.' },
    { id: 'tutor', name: 'Tutoring', color: 'hint', emoji: '🎓', blurb: 'The lights help you set up famous positions, then you find the checkmate. Bite-size lessons.' },
    { id: 'face', name: 'Face to Face', color: 'target', emoji: '♟', blurb: 'Two players, one board. The classic, with the board keeping score.' },
  ];

  const App = {
    VERSION, MODES,
    tab: 'play', playView: 'modes', selectedMode: null, lastLine: null, idleTimer: null,

    async init() {
      Store.load();
      const s = Store.s;
      S.setMuted(!s.voice);
      this.table = new CB.Table();
      this.table.autoQueen = s.autoQueen; this.table.showDanger = s.showDanger; this.table.autoOpp = s.autoOpp;
      this.view = new CB.BoardView($('#board'), { flip: s.flip, pieceSet: s.pieceSet, brightness: s.brightness, onSquare: (sq) => this.onSquare(sq) });
      this.table.on('change', () => this.sync());
      this.table.on('move', (e, by, before, comment) => this.onMove(e, by, before, comment));
      this.table.on('over', (res, st) => this.onOver(res, st));
      this.table.on('wrong', (sq, why) => this.onWrong(sq, why));
      this.table.on('start', () => this.say('start'));
      this.table.on('yourMove', () => this.armIdle());
      this.table.on('promote', (moves, done) => this.askPromotion(moves, done));
      this.table.on('error', (err) => toast('Opponent error: ' + err.message));
      this.sync();
      this.renderTabs();
      this.render();
      $('#version').textContent = 'v' + VERSION;
      $('#version').onclick = () => this.showChangelog();
      const params = new URLSearchParams(location.search);
      this.link = params.get('board') ? new CB.Link.RealLink(params.get('board').replace(/\/$/, '')) : await CB.Link.detect();
      this.updateConn();
      if (this.link.kind === 'real') this.poll();
      // ?demo skips the setup; an invite link (?ldr=CODE) goes straight to the game: a friend may have no board
      if (params.has('demo') || params.has('ldr')) { Store.data.onboarded = true; Store.data.tourDone = true; }
      if (!Store.data.onboarded) CB.Onboarding.start(this);
      else if (!Store.data.tourDone) CB.Tour.offer(this);
      if (CB.LDR) CB.LDR.init(this);
    },

    // ---- board and table ----
    onSquare(sq) {
      if (this.squareHook && this.squareHook(sq) === false) return;
      this.table.tap(sq);
      this.armIdle();
    },
    sync() {
      const t = this.table;
      this.view.setPieces(t.phys);
      this.view.setHeld(t.held);
      this.view.setLeds(this.ledOverride || t.leds());
      this.renderPrompt();
      if (this.tab === 'play' && this.playView === 'game') this.refreshGamePanel();
      if (this.tab === 'learn' && CB.Tutor) CB.Tutor.refresh();
    },

    // ---- commentary ----
    persona() { return P.byId[this.gamePersona || Store.s.persona] || P.byId.pbp; },
    say(event, vars = {}, extra = '') {
      const p = this.persona();
      if (!P.speaks(Store.s.chattiness, event) && !extra) return null;
      let line = P.speaks(Store.s.chattiness, event) ? P.line(p.id, event, Object.assign({ name: this.oppName || 'your opponent', me: Store.s.playerName }, vars)) : null;
      if (extra) line = line ? line + ' ' + extra : extra;
      if (!line) return null;
      this.speakLine(line, p);
      return line;
    },
    speakLine(line, p = this.persona()) {
      this.lastLine = { text: line, emoji: p.emoji, name: p.name };
      const box = $('#speaker-text');
      if (box) { box.textContent = S.display(line, Store.s.bleep); $('#speaker-emoji').textContent = p.emoji; $('#speaker').classList.add('on'); }
      S.say(line, Object.assign({}, p.voice, { voice: Store.s.voiceName, volume: Store.s.volume, bleep: Store.s.bleep }));
    },

    onMove(entry, by, before, comment) {
      const m = entry.move, s = Store.s;
      const capName = m.capture ? C.NAMES[m.capture.toLowerCase()] : '';
      if (s.voice) S.chime(m.capture ? 'capture' : 'move', 0.08 * s.volume);
      if (this.table.mode === 'tutor') {
        // lessons do their own coaching; the defence's moves are just called out
        if (by !== 'user') {
          if (this.link && this.link.kind === 'real') this.link.cmd('hint ' + C.uci(m)).catch(() => {});
          this.speakLine(S.sanToWords(entry.san) + '.');
        }
        return;
      }
      if (by === 'user') {
        this.checkBongcloud();
        if (this.table.game.over()) return;   // onOver speaks
        const check = entry.san.includes('+');
        const quick = () => {
          let ev = null;
          if (check) ev = 'youCheck';
          const q = this.quality(before, m);
          if (q === 'blunder') ev = 'blunder';
          else if (!ev && q === 'great') ev = 'greatMove';
          if (!ev && m.capture) ev = 'youCapture';
          if (!ev && m.flag && m.flag.startsWith('castle') && Math.random() < 0.6) ev = 'castle';
          if (!ev && m.promo) ev = 'promote';
          if (!ev && q === 'good' && Math.random() < 0.3) ev = 'goodMove';
          if (this.table.mode === 'face') {
            // narrate both sides' moves; a sportscaster names them
            const words = S.sanToWords(entry.san);
            if (ev) this.say(ev, { piece: capName, sq: C.sqName(m.to) });
            else if (Store.s.chattiness >= 2 && this.persona().id === 'pbp') this.speakLine(words + '.');
          } else if (ev) this.say(ev, { piece: capName, sq: C.sqName(m.to) });
        };
        setTimeout(quick, 40);
      } else {
        // a real board shows the opponent's move on its own LEDs (firmware: hint <uci>)
        if (this.link && this.link.kind === 'real') this.link.cmd('hint ' + C.uci(m)).catch(() => {});
        const words = S.sanToWords(entry.san);
        let extra = '';
        if (m.capture && !comment && Math.random() < 0.5) extra =P.line(this.persona().id, 'theyCapture', { piece: capName, name: this.oppName }) || '';
        if (comment) extra = (extra ? extra + ' ' : '') + comment;
        const line = this.say('oppMove', { move: words, name: this.oppName }, extra);
        if (!line) this.speakLine(words + '.');
      }
    },
    quality(before, m) {
      try {
        const scored = E.analyze(before, { depth: 2, ms: 350 });
        if (scored.length < 2) return null;
        const best = scored[0].score, mine = scored.find((x) => C.uci(x.move) === C.uci(m));
        if (!mine) return null;
        const loss = best - mine.score;
        if (loss >= 250) return 'blunder';
        if (C.uci(scored[0].move) === C.uci(m) && best - scored[1].score >= 150) return 'great';
        if (loss <= 30) return 'good';
      } catch (e) { /* analysis is optional */ }
      return null;
    },
    onOver(result, status) {
      const t = this.table, s = Store.s;
      if (t.mode === 'tutor') return;
      let ev = 'draw';
      if (status === 'mate') {
        const winner = result === '1-0' ? 'w' : 'b';
        ev = t.mode === 'face' ? 'win' : winner === t.userColor ? 'win' : 'lose';
      }
      if (s.voice) S.chime(ev === 'draw' ? 'ok' : ev, 0.12 * s.volume);
      this.say(ev);
      this.saveGame();
      if (this.onGameOver) this.onGameOver(ev);
    },
    onWrong(sq, why) {
      const now = Date.now();
      if (Store.s.voice) S.chime('wrong', 0.08 * Store.s.volume);
      if (why === 'setupDone' || now - (this.lastWrong || 0) < 4000) return;
      this.lastWrong = now;
      this.say('wrong');
    },
    armIdle() {
      clearTimeout(this.idleTimer);
      const secs = Store.s.idleReminder;
      if (!secs || this.table.mode === 'ldr' || this.table.mode === 'tutor') return;
      this.idleTimer = setTimeout(() => {
        const t = this.table;
        if (t.over || t.setup || this.playView !== 'game') return;
        if (t.pending || (t.mode === 'face') || (t.game.turn === t.userColor && !t.thinking)) this.say('idle');
      }, secs * 1000);
    },
    checkBongcloud() {
      const sans = this.table.game.history.map((e) => e.san);
      const white = sans[0] === 'e4' && sans[1] === 'e5' && sans[2] === 'Ke2';
      const black = sans[1] === 'e5' && sans[3] === 'Ke7';
      if ((white || black) && !Store.s.bongUnlocked) {
        Store.set('bongUnlocked', true);
        toast('☁️ Full Bongcloud unlocked. Find it in Settings → Commentary.', 5000);
        this.speakLine('Bongcloud detected. Something has been unlocked. God help us all.', P.byId.bongcloud);
      }
    },
    async askPromotion(moves, done) {
      const pick = await modal('Promote to…', 'Which piece do you want?', ['q', 'r', 'b', 'n'].map((p) => ({ label: C.NAMES[p], value: p, primary: p === 'q' })));
      done(moves.find((m) => m.promo === (pick || 'q')));
    },
    saveGame() {
      const t = this.table;
      const g = { date: new Date().toISOString(), mode: t.mode, opp: this.oppName || '', result: t.game.result(), pgn: t.game.pgn(this.pgnTags()) };
      Store.data.games.unshift(g); Store.data.games = Store.data.games.slice(0, 30); Store.save();
    },
    pgnTags() {
      const t = this.table, me = Store.s.playerName || 'You', opp = this.oppName || 'Opponent';
      if (t.mode === 'face') return { White: 'White', Black: 'Black' };
      return t.userColor === 'w' ? { White: me, Black: opp } : { White: opp, Black: me };
    },

    // ---- games ----
    startGame(mode, opts = {}) {
      const s = Store.s;
      if (CB.Tutor) CB.Tutor.abandon();
      if (mode !== 'ldr' && CB.LDR) CB.LDR.forgetTab();
      this.gamePersona = opts.persona || s.persona;
      this.selectedMode = mode;
      this.playView = 'game';
      this.ledOverride = null;
      let userColor = opts.color || 'w';
      if (userColor === 'random') userColor = Math.random() < 0.5 ? 'w' : 'b';
      let opponent = null, oppName = '', oppKind = 'bot';
      if (mode === 'bot') {
        const level = opts.level || s.botLevel;
        const L = E.LEVELS[level];
        const claude = opts.brain === 'claude' && CB.Claude;
        oppName = claude ? CB.Claude.modelName(s.model) : 'the bot';
        this.oppLabel = claude ? `${CB.Claude.modelLabel(s.model)} · plays like ${L.elo}` : `Bot · ${L.name} (~${L.elo})`;
        opponent = opts.brain === 'claude' && CB.Claude ? CB.Claude.opponent(this, level) : async (pos) => {
          const t0 = Date.now();
          const move = E.bestMove(pos, level);
          const wait = 700 - (Date.now() - t0);
          if (wait > 0) await new Promise((r) => setTimeout(r, wait));
          return { move };
        };
      } else if (mode === 'ldr') {
        oppName = opts.friend || s.friendName; oppKind = 'friend'; this.oppLabel = '💌 ' + oppName;
        opponent = opts.opponent || null;
      } else {
        oppName = ''; this.oppLabel = 'Face to Face';
      }
      this.oppName = oppName;
      this.table.newGame({ mode, userColor, fen: opts.fen, moves: opts.moves, opponent, oppName, oppKind, quiet: opts.quiet });
      this.view.setFlip(s.flip !== (userColor === 'b'));
      this.setTab('play');
      this.armIdle();
    },

    // ---- rendering ----
    renderTabs() {
      const tabs = [['play', 'Play'], ['learn', 'Learn'], ['board', 'Board'], ['settings', 'Settings']];
      const nav = $('#tabs'); nav.innerHTML = '';
      for (const [id, label] of tabs) nav.appendChild(h('button', { class: 'tab' + (this.tab === id ? ' on' : ''), onclick: () => this.setTab(id) }, label));
    },
    setTab(id) { this.tab = id; this.renderTabs(); this.render(); },
    render() {
      const panel = $('#panel'); panel.innerHTML = '';
      const fn = { play: () => this.renderPlay(), learn: () => (CB.Tutor ? CB.Tutor.render(this) : this.renderSoon('Tutoring')), board: () => this.renderBoard(), settings: () => this.renderSettings() }[this.tab];
      panel.appendChild(fn());
    },
    renderSoon(name) { return h('div', { class: 'panel' }, h('div', { class: 'panel-title' }, name), h('p', {}, 'Coming in the next version.')); },

    renderPlay() {
      if (this.playView === 'game') return this.renderGame();
      if (this.playView === 'setup-bot') return this.renderBotSetup();
      if (this.playView === 'setup-ldr' && CB.LDR) return CB.LDR.renderSetup(this);
      const wrap = h('div', {}, h('div', { class: 'panel-title' }, 'Choose a game'));
      for (const m of MODES) {
        wrap.appendChild(h('button', { class: `mode-card c-${m.color}`, onclick: () => this.pickMode(m.id) },
          h('div', { class: 'mode-emoji' }, m.emoji),
          h('div', {}, h('div', { class: 'mode-name' }, m.name), h('div', { class: 'mode-blurb' }, m.blurb))));
      }
      if (Store.data.games.length) {
        wrap.appendChild(h('div', { class: 'panel-title small' }, 'Recent games'));
        for (const g of Store.data.games.slice(0, 5)) {
          wrap.appendChild(h('div', { class: 'recent' }, h('span', {}, `${g.date.slice(0, 10)} · ${MODES.find((m) => m.id === g.mode)?.name || g.mode}${g.opp ? ' · ' + g.opp : ''}`), h('b', {}, g.result),
            h('button', { class: 'btn tiny', onclick: () => this.copy(g.pgn, 'PGN copied') }, 'PGN')));
        }
      }
      return wrap;
    },
    pickMode(id) {
      if (id === 'bot') { this.playView = 'setup-bot'; this.render(); }
      else if (id === 'face') this.startGame('face');
      else if (id === 'tutor') this.setTab('learn');
      else if (id === 'ldr') { if (!CB.LDR) return toast('Long Distance Relationship arrives in the next version'); this.playView = 'setup-ldr'; this.render(); }
    },

    personaPicker(current, onPick) {
      const box = h('div', { class: 'personas' });
      for (const p of P.list) {
        const locked = p.hidden && !Store.s.bongUnlocked;
        const row = h('div', { class: 'persona' + (p.id === current ? ' on' : '') + (locked ? ' locked' : '') },
          h('span', { class: 'p-emoji' }, locked ? '🔒' : p.emoji),
          h('div', { class: 'p-text', onclick: () => { if (!locked) onPick(p.id); } },
            h('div', { class: 'p-name' }, locked ? '??? · rank ' + p.rank : p.name),
            h('div', { class: 'p-tag' }, locked ? 'Hidden. Rumour says it appears when a king walks out on move two.' : p.tagline)),
          !locked && h('button', { class: 'btn tiny', title: 'Hear it', onclick: (e) => { e.stopPropagation(); this.speakLine(P.line(p.id, 'start') || p.name, p); } }, '▶'));
        box.appendChild(row);
      }
      return box;
    },

    renderBotSetup() {
      const s = Store.s;
      const st = { brain: s.botBrain, level: s.botLevel, color: s.botColor, persona: s.persona };
      const wrap = h('div', {});
      const redraw = () => { const p = $('#panel'); p.innerHTML = ''; p.appendChild(this.renderBotSetup()); };
      wrap.appendChild(h('div', { class: 'row' }, h('button', { class: 'btn tiny', onclick: () => { this.playView = 'modes'; this.render(); } }, '← Back'), h('div', { class: 'panel-title' }, '🤖 Bot Lover')));
      const hasClaude = !!CB.Claude;
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'Opponent'),
        h('div', { class: 'seg' },
          h('button', { class: st.brain === 'engine' ? 'on' : '', onclick: () => { Store.set('botBrain', 'engine'); redraw(); } }, 'Built-in engine (offline)'),
          h('button', { class: st.brain === 'claude' ? 'on' : '', disabled: !hasClaude, onclick: () => { Store.set('botBrain', 'claude'); redraw(); } }, hasClaude ? CB.Claude.modelLabel(s.model) : 'Claude Sonnet (v1.3)'))));
      if (st.brain === 'claude' && hasClaude && !CB.Claude.enabled()) {
        wrap.appendChild(h('div', { class: 'notice' }, 'Claude needs an API key: add one in Settings → Claude. Until then the built-in engine plays its moves.',
          h('div', {}, h('button', { class: 'btn tiny', onclick: () => this.setTab('settings') }, 'Open Settings'))));
      }
      if (st.brain === 'claude') wrap.appendChild(h('p', { class: 'dim small' }, 'The engine suggests candidate moves; Claude picks one at the strength below and talks in the commentary voice you choose. Needs internet.'));
      const L = E.LEVELS[st.level];
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, `Strength: ${st.level} · ${L.name} (about ${L.elo})`),
        h('input', { type: 'range', min: 1, max: 8, value: st.level, oninput: (e) => { Store.set('botLevel', +e.target.value); redraw(); } })));
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'You play'),
        h('div', { class: 'seg' }, ...[['w', 'White'], ['b', 'Black'], ['random', 'Random']].map(([v, l]) => h('button', { class: st.color === v ? 'on' : '', onclick: () => { Store.set('botColor', v); redraw(); } }, l)))));
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'Commentary'), this.personaPicker(st.persona, (id) => { Store.set('persona', id); redraw(); })));
      wrap.appendChild(h('button', { class: 'btn primary wide', onclick: () => this.startGame('bot', { brain: Store.s.botBrain, level: Store.s.botLevel, color: Store.s.botColor, persona: Store.s.persona }) }, 'Start game'));
      return wrap;
    },

    renderGame() {
      const t = this.table, mode = MODES.find((m) => m.id === t.mode) || MODES[3];
      const wrap = h('div', { id: 'game-panel' });
      wrap.appendChild(h('div', { class: 'row' }, h('div', { class: 'panel-title' }, `${mode.emoji} ${mode.name}`), h('span', { class: 'dim small' }, this.oppLabel || '')));
      wrap.appendChild(h('div', { id: 'game-status', class: 'status-line' }));
      wrap.appendChild(h('div', { id: 'moves', class: 'moves' }));
      const btns = h('div', { class: 'row wrap' },
        h('button', { class: 'btn', onclick: () => this.giveHint() }, '💡 Hint'),
        t.mode !== 'ldr' && h('button', { class: 'btn', onclick: () => { if (this.table.undo()) this.say('takeback'); } }, '↶ Undo'),
        h('button', { class: 'btn', onclick: () => { this.view.setFlip(!this.view.flip); this.sync(); } }, '⇅ Flip'),
        h('button', { class: 'btn', onclick: () => this.copy(t.game.pgn(this.pgnTags()), 'PGN copied') }, 'PGN'),
        h('button', { class: 'btn', onclick: () => this.resign() }, '🏳 Resign'),
        h('button', { class: 'btn', onclick: () => { this.playView = 'modes'; this.table.newGame({ quiet: true }); this.render(); } }, 'Menu'));
      wrap.appendChild(btns);
      const sel = h('select', { onchange: (e) => { this.gamePersona = e.target.value; this.speakLine(P.line(e.target.value, 'start') || '', P.byId[e.target.value]); } },
        P.list.filter((p) => !p.hidden || Store.s.bongUnlocked).map((p) => h('option', { value: p.id, selected: p.id === this.persona().id }, `${p.emoji} ${p.name}`)));
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'Commentary'), sel));
      if (CB.LDR && t.mode === 'ldr') wrap.appendChild(CB.LDR.gameExtras(this));
      setTimeout(() => this.refreshGamePanel(), 0);
      return wrap;
    },
    refreshGamePanel() {
      const t = this.table, st = $('#game-status'), mv = $('#moves');
      if (!st || !mv) return;
      const g = t.game, status = g.status();
      let text;
      if (t.over) text = status === 'mate' ? `Checkmate · ${g.result()}` : `Draw (${status}) · ½-½`;
      else if (t.pending) text = `${this.oppName || 'Opponent'} played ${t.pending.san}: make it on the board`;
      else if (t.thinking) text = `${this.oppName || 'Opponent'} is thinking…`;
      else text = `${g.turn === 'w' ? 'White' : 'Black'} to move${status === 'check' ? ' · CHECK' : ''}`;
      st.textContent = text;
      mv.innerHTML = '';
      const hist = g.history;
      let n = C.parseFEN(g.startFEN).full, i = 0;
      if (hist.length && hist[0].before.turn === 'b') { mv.appendChild(h('span', { class: 'mn' }, n + '.')); mv.appendChild(h('span', {}, '…')); mv.appendChild(h('span', {}, hist[0].san)); i = 1; n++; }
      for (; i < hist.length; i += 2) {
        mv.appendChild(h('span', { class: 'mn' }, n++ + '.'));
        mv.appendChild(h('span', {}, hist[i].san));
        mv.appendChild(h('span', {}, hist[i + 1] ? hist[i + 1].san : ''));
      }
      mv.scrollTop = mv.scrollHeight;
    },
    giveHint() {
      const t = this.table;
      if (t.over || t.pending || t.thinking || t.setup) return;
      if (!t.isUser(t.game.turn)) return;
      const m = E.bestMove(t.game.pos, 7);
      if (!m) return;
      t.setHint(m);
      this.say('hint');
    },
    async resign() {
      const t = this.table;
      if (t.over) return;
      const ok = await modal('Resign?', 'Give up this game?', [{ label: 'Keep playing', value: false }, { label: 'Resign', value: true, primary: true }]);
      if (!ok) return;
      t.over = true; t.pending = null; t.thinking = false; t.token++;
      this.say(t.mode === 'face' ? 'draw' : 'lose');
      if (CB.LDR && t.mode === 'ldr') CB.LDR.sendResign(this);
      t.changed();
    },

    renderPrompt() {
      const bar = $('#prompt'); if (!bar) return;
      const t = this.table; bar.innerHTML = '';
      let text = '', btn = null;
      const o = typeof this.promptOverride === 'function' ? this.promptOverride() : this.promptOverride;
      if (o) { text = o.text; btn = o.btn; }
      else if (t.setup) { text = `Place the pieces on the glowing squares · ${t.setupMissing()} to go`; btn = h('button', { class: 'btn tiny', onclick: () => t.fillSetup() }, 'Place all (demo)'); }
      else if (this.playView !== 'game' && !t.game.history.length) text = 'Tap a piece to lift it, tap a square to put it down. That is what the board feels through its NFC readers.';
      else if (t.over) { text = 'Game over · ' + t.game.result(); btn = h('button', { class: 'btn tiny', onclick: () => this.rematch() }, 'Rematch'); }
      else if (t.pending) {
        text = `${this.oppName || 'Opponent'}: ${S.sanToWords(t.pending.san)}. Lift the ${t.pending.by === 'friend' ? 'pink' : 'cyan'} spinning piece and put it on the glowing square.`;
        btn = h('button', { class: 'btn tiny', onclick: () => t.executePending() }, 'Do it for me');
      } else if (t.thinking) text = `${this.oppName || 'Opponent'} is thinking…`;
      else if (t.held != null) text = `Put the ${C.NAMES[t.phys[t.held].toLowerCase()]} on a green square (orange takes). Tap it again to put it back.`;
      else if (t.removed) text = 'Captured piece off the board. Now move your piece onto the orange square.';
      else text = `${t.game.turn === 'w' ? 'White' : 'Black'} to move.${t.mode !== 'face' && t.game.turn !== t.userColor ? '' : ' Lift a piece.'}`;
      bar.appendChild(h('span', {}, text));
      if (btn) bar.appendChild(btn);
    },
    rematch() {
      const t = this.table;
      if (t.mode === 'bot') this.startGame('bot', { brain: Store.s.botBrain, level: Store.s.botLevel, color: t.userColor === 'w' ? 'b' : 'w', persona: this.gamePersona });
      else if (t.mode === 'ldr' && CB.LDR) CB.LDR.rematch(this);
      else this.startGame(t.mode);
    },

    // ---- Board tab: the hardware ----
    renderBoard() {
      const wrap = h('div', {});
      const L = this.link;
      wrap.appendChild(h('div', { class: 'panel-title' }, 'Your board'));
      wrap.appendChild(h('div', { id: 'hw', class: 'hw' }, 'Reading the board…'));
      this.refreshHardware();
      // console
      const out = h('pre', { id: 'console-out', class: 'console' }, L && L.kind === 'demo' ? 'Demo board. Commands answer like the real one.\n' : '');
      const input = h('input', { type: 'text', placeholder: 'command, e.g. status', id: 'console-in', onkeydown: (e) => { if (e.key === 'Enter') { this.runCmd(e.target.value); e.target.value = ''; } } });
      const quick = ['status', 'selftest', 'stats', 'board', 'scan on', 'scan off', 'learn', 'new', 'led walk', 'led game', 'help'];
      wrap.appendChild(h('div', { class: 'panel-title small' }, 'Console'));
      wrap.appendChild(h('div', { class: 'row wrap' }, quick.map((c) => h('button', { class: 'btn tiny', onclick: () => this.runCmd(c) }, c))));
      wrap.appendChild(input);
      wrap.appendChild(out);
      // lights
      wrap.appendChild(h('div', { class: 'panel-title small' }, 'Lights'));
      wrap.appendChild(h('div', { class: 'row wrap' },
        h('button', { class: 'btn tiny', onclick: () => this.ledShow('walk') }, 'Boot sweep'),
        h('button', { class: 'btn tiny', onclick: () => this.ledShow('rainbow') }, 'Rainbow'),
        h('button', { class: 'btn tiny', onclick: () => this.ledShow('legend') }, 'Colour legend'),
        h('button', { class: 'btn tiny', onclick: () => this.ledShow(null) }, 'Off')));
      // wifi + update
      wrap.appendChild(h('div', { class: 'panel-title small' }, 'Wi-Fi'));
      const ssid = h('input', { type: 'text', placeholder: 'home network name', autocomplete: 'off' });
      const pass = h('input', { type: 'password', placeholder: 'password', autocomplete: 'new-password' });
      wrap.appendChild(h('div', { class: 'row wrap' }, ssid, pass, h('button', { class: 'btn', onclick: async () => { toast(await L.setWifi(ssid.value.trim(), pass.value)); pass.value = ''; } }, 'Join')));
      wrap.appendChild(h('div', { class: 'panel-title small' }, 'Firmware update over Wi-Fi'));
      const file = h('input', { type: 'file', accept: '.bin' });
      const bar = h('div', { class: 'progress' }, h('div', {}));
      wrap.appendChild(h('div', { class: 'row wrap' }, file, h('button', { class: 'btn', onclick: async () => {
        if (!file.files[0]) return toast('Pick chessboard.bin first');
        try { await L.ota(file.files[0], (f) => { bar.firstChild.style.width = (f * 100).toFixed(0) + '%'; }); toast('Uploaded. The board restarts with the new firmware.'); } catch (e) { toast(e.message); }
      } }, 'Upload')));
      wrap.appendChild(bar);
      wrap.appendChild(h('button', { class: 'btn', onclick: () => CB.Onboarding.start(this) }, 'Run the setup again'));
      return wrap;
    },
    async refreshHardware() {
      const box = $('#hw'); if (!box || !this.link) return;
      try {
        const s = await this.link.state();
        box.innerHTML = '';
        box.appendChild(h('div', { class: 'kv' }, h('span', {}, 'Board'), h('b', {}, this.link.kind === 'demo' ? 'Demo (simulated)' : (s.ap || 'Chess board'))));
        box.appendChild(h('div', { class: 'kv' }, h('span', {}, 'Firmware'), h('b', {}, s.fw)));
        box.appendChild(h('div', { class: 'kv' }, h('span', {}, 'Own Wi-Fi'), h('b', {}, s.ap || '')));
        box.appendChild(h('div', { class: 'kv' }, h('span', {}, 'Home Wi-Fi'), h('b', {}, s.home ? `${s.home} · ${s.ip}` : 'not set')));
        box.appendChild(h('div', { class: 'kv' }, h('span', {}, 'Readers'), h('b', {}, `${s.readers} of 64`)));
        const tiles = h('div', { class: 'tiles' });
        for (const t of s.tiles || []) tiles.appendChild(h('div', { class: 'tile' + (t.present ? ' ok' : '') }, h('b', {}, t.name), h('span', {}, t.present ? `${t.ma} mA` : 'absent')));
        box.appendChild(tiles);
      } catch (e) { box.textContent = 'No answer from the board: ' + e.message; }
    },
    async runCmd(line) {
      const out = $('#console-out'); if (!out) return;
      out.textContent += '> ' + line + '\n';
      try { out.textContent += (await this.link.cmd(line)) + '\n'; } catch (e) { out.textContent += 'error: ' + e.message + '\n'; }
      out.scrollTop = out.scrollHeight;
      if (line.startsWith('led walk')) this.ledShow('walk');
    },
    poll() {
      clearInterval(this.pollTimer);
      this.pollTimer = setInterval(async () => {
        try { await this.link.state(); this.online = true; } catch (e) { this.online = false; }
        this.updateConn();
        if (this.tab === 'board') this.refreshHardware();
      }, 3000);
    },
    updateConn() {
      const c = $('#conn'); if (!c || !this.link) return;
      if (this.link.kind === 'demo') { c.textContent = '● DEMO BOARD'; c.className = 'conn demo'; }
      else { c.textContent = (this.online === false ? '○ OFFLINE · ' : '● ') + (this.link.name || 'BOARD'); c.className = 'conn ' + (this.online === false ? 'off' : 'on'); }
    },

    // LED shows on the virtual board (and the real one gets "led walk")
    ledShow(kind) {
      clearInterval(this.showTimer); this.ledOverride = null;
      if (!kind) { this.sync(); return; }
      if (this.link && this.link.kind === 'real' && kind === 'walk') this.link.cmd('led walk').catch(() => {});
      const t0 = Date.now();
      const frame = () => {
        const k = (Date.now() - t0) / 1000, L = {};
        if (kind === 'walk') {
          const n = Math.floor(k * 20);
          for (let s = 0; s < 64; s++) { const order = (s >> 3) % 2 ? (s >> 3) * 8 + 7 - (s & 7) : s; if (Math.abs(order - n % 80) < 4) L[s] = { color: 'source', level: 1 - Math.abs(order - n % 80) / 4 }; }
          if (k > 4.2) { clearInterval(this.showTimer); this.ledOverride = null; this.sync(); return; }
        } else if (kind === 'rainbow') { for (let s = 0; s < 64; s += (s % 9 === 0 ? 1 : 3)) L[s] = { effect: 'chase', speed: 0.7, phase: s / 64 }; }
        else if (kind === 'legend') {
          const legend = ['place', 'source', 'target', 'take', 'danger', 'check', 'hint', 'bot', 'friend', 'wrong', 'gold'];
          legend.forEach((c, i) => { L[16 + i + (i >= 8 ? 0 : 0)] = { color: c, effect: c === 'bot' || c === 'friend' ? 'spin' : c === 'wrong' ? 'flash' : 'breathe' }; });
        }
        this.ledOverride = L; this.view.setLeds(L);
      };
      frame();
      this.showTimer = setInterval(frame, 50);
      if (kind === 'legend') toast('Row 3–4: place · lifted · can go · can take · in danger · check · hint · bot · friend · wrong · draw', 6000);
    },

    // ---- Settings ----
    renderSettings() {
      const s = Store.s, wrap = h('div', {});
      const redraw = () => this.render();
      const toggle = (key, label, after) => h('label', { class: 'toggle' }, h('input', { type: 'checkbox', checked: !!s[key], onchange: (e) => { Store.set(key, e.target.checked); if (after) after(e.target.checked); } }), h('span', {}, label));
      wrap.appendChild(h('div', { class: 'panel-title' }, 'Commentary'));
      wrap.appendChild(this.personaPicker(s.persona, (id) => { Store.set('persona', id); this.gamePersona = id; redraw(); }));
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'Chattiness'),
        h('div', { class: 'seg' }, ...[[0, 'Only when needed'], [1, 'Big moments'], [2, 'Every move']].map(([v, l]) => h('button', { class: s.chattiness === v ? 'on' : '', onclick: () => { Store.set('chattiness', v); redraw(); } }, l)))));
      wrap.appendChild(toggle('bleep', 'Bleep the swears'));
      wrap.appendChild(toggle('voice', 'Voice on (this phone speaks; the board speaker joins when its clips exist)', (v) => S.setMuted(!v)));
      const voices = S.voices().filter((v) => /^en/i.test(v.lang));
      if (voices.length) wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'Voice'), h('select', { onchange: (e) => Store.set('voiceName', e.target.value) }, h('option', { value: '' }, 'Default'), voices.map((v) => h('option', { value: v.name, selected: v.name === s.voiceName }, v.name)))));
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, `Volume ${Math.round(s.volume * 100)}%`), h('input', { type: 'range', min: 0, max: 1, step: 0.05, value: s.volume, onchange: (e) => { Store.set('volume', +e.target.value); redraw(); } })));

      wrap.appendChild(h('div', { class: 'panel-title' }, 'Board'));
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, `LED brightness ${Math.round(s.brightness * 100)}%`), h('input', { type: 'range', min: 0.1, max: 1, step: 0.05, value: s.brightness, oninput: (e) => { Store.set('brightness', +e.target.value); this.view.brightness = +e.target.value; } })));
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'Pieces on screen'),
        h('div', { class: 'seg' }, ...[['glyph', 'Classic'], ['components', 'Components (the real pieces, from above)']].map(([v, l]) => h('button', { class: s.pieceSet === v ? 'on' : '', onclick: () => { Store.set('pieceSet', v); this.view.pieceSet = v; this.view.drawPieces(); redraw(); } }, l)))));
      wrap.appendChild(toggle('showDanger', 'Show my pieces in danger (amber)', (v) => { this.table.showDanger = v; this.sync(); }));
      wrap.appendChild(toggle('autoQueen', 'Always promote to a queen', (v) => { this.table.autoQueen = v; }));
      wrap.appendChild(toggle('autoOpp', "Demo: move the opponent's pieces for me", (v) => { this.table.autoOpp = v; }));
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'Remind me when it is my move after'),
        h('div', { class: 'seg' }, ...[[0, 'Never'], [30, '30 s'], [60, '1 min'], [180, '3 min']].map(([v, l]) => h('button', { class: s.idleReminder === v ? 'on' : '', onclick: () => { Store.set('idleReminder', v); redraw(); } }, l)))));

      wrap.appendChild(h('div', { class: 'panel-title' }, 'You'));
      const txt = (key, label) => h('div', { class: 'field' }, h('label', {}, label), h('input', { type: 'text', value: s[key], onchange: (e) => Store.set(key, e.target.value.trim()) }));
      wrap.appendChild(txt('playerName', 'Your name'));
      wrap.appendChild(txt('boardName', "Board's name"));
      if (CB.Claude) wrap.appendChild(CB.Claude.settings(this));

      wrap.appendChild(h('div', { class: 'panel-title' }, 'Help'));
      wrap.appendChild(h('div', { class: 'row wrap' },
        h('button', { class: 'btn', onclick: () => CB.Tour.start(this) }, '▶ Replay the tour'),
        h('button', { class: 'btn', onclick: () => CB.Onboarding.start(this) }, 'Set up a board'),
        h('button', { class: 'btn', onclick: () => this.showChangelog() }, "What's new"),
        h('button', { class: 'btn', onclick: async () => { if (await modal('Reset everything?', 'Settings, progress and saved games are deleted from this browser.', [{ label: 'Cancel', value: false }, { label: 'Reset', value: true, primary: true }])) { Store.reset(); location.reload(); } } }, 'Reset app')));
      wrap.appendChild(h('p', { class: 'dim small' }, `Chess Board app v${VERSION}`));
      return wrap;
    },

    showChangelog() {
      const body = h('div', { class: 'changelog' }, (CB.CHANGELOG || []).map(([v, items]) => h('div', {}, h('b', {}, 'v' + v), h('ul', {}, items.map((i) => h('li', {}, i))))));
      modal("What's new", body);
    },
    copy(text, msg) {
      (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(() => toast(msg)).catch(() => modal('Copy this', h('textarea', { class: 'pgn', readonly: true }, text)));
    },
  };

  CB.App = App;
  if (typeof window !== 'undefined') window.addEventListener('DOMContentLoaded', () => App.init());
})();
