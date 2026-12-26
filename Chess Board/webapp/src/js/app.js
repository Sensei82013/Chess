/* The app: tabs (Play, Learn, Board, Settings), the board, the speaker line
 * under it, and the glue between the table, the commentary and the board link. */
(function () {
  const CB = globalThis.CB;
  const { h, $, toast, modal } = CB.UI;
  const Pix = CB.Pix, X = CB.Secrets;
  const C = CB.Chess, E = CB.Engine, S = CB.Speech, P = CB.Personas, Store = CB.Store;
  const VERSION = '__VERSION__';

  const MODES = [
    { id: 'bot', name: 'Bot Lover', color: 'bot', icon: 'bot', blurb: 'Play an AI. It tells you its moves with the lights and a voice: "Knight to g4."' },
    { id: 'ldr', name: 'Long Distance Relationship', color: 'friend', icon: 'letter', blurb: 'Your friend moves a piece on their board, anywhere in the world, and it lights up on yours.' },
    { id: 'tutor', name: 'Tutoring', color: 'hint', icon: 'cap', blurb: 'The lights help you set up famous positions, then you find the checkmate. Bite-size lessons.' },
    { id: 'face', name: 'Face to Face', color: 'target', icon: 'pawn', blurb: 'Two players, one board. The classic, with the board keeping score.' },
  ];

  const SHOW = { stampede: 'stampede', rainbow: 'rainbow-run' };
  function hslRgb(hue) {
    const f = (n) => { const k = (n + hue / 30) % 12; return Math.round(255 * (0.5 - 0.5 * Math.max(-1, Math.min(k - 3, 9 - k, 1)))); };
    return [f(0), f(8), f(4)];
  }
  // A closed knight's tour (Warnsdorff's rule from a1), for the Stampede show
  function knightTour() {
    const J = [[1, 2], [2, 1], [2, -1], [1, -2], [-1, -2], [-2, -1], [-2, 1], [-1, 2]];
    const next = (s, seen) => J.map(([df, dr]) => [(s & 7) + df, (s >> 3) + dr]).filter(([f, r]) => f >= 0 && f < 8 && r >= 0 && r < 8 && !seen.has(r * 8 + f)).map(([f, r]) => r * 8 + f);
    const path = [0], seen = new Set([0]);
    while (path.length < 64) {
      const opts = next(path[path.length - 1], seen);
      if (!opts.length) break;
      opts.sort((a, b) => next(a, seen).length - next(b, seen).length);
      path.push(opts[0]); seen.add(opts[0]);
    }
    for (let s = 0; s < 64; s++) if (!seen.has(s)) path.push(s);
    return path;
  }

  const App = {
    VERSION, MODES,
    tab: 'play', playView: 'modes', selectedMode: null, lastLine: null, idleTimer: null,

    async init() {
      Store.load();
      const s = Store.s;
      S.setMuted(!s.voice);
      if (s.naturalVoice && !/claude/i.test(location.hostname || '')) setTimeout(() => S.Natural.load(), 1500);   // from the browser's cache after the first time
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
      $('#mark').innerHTML = Pix.svg('N', { px: 14 });
      $('#speaker-icon').innerHTML = Pix.svg('speaker', { px: 16 });
      let taps = 0, tapT = 0;
      $('#version').onclick = () => {
        const now = Date.now(); taps = now - tapT < 600 ? taps + 1 : 1; tapT = now;
        if (taps >= 7) { taps = 0; return this.workshop(); }
        clearTimeout(this.clTimer); this.clTimer = setTimeout(() => { if (taps && taps < 3) this.showChangelog(); taps = 0; }, 650);
      };
      const params = new URLSearchParams(location.search);
      this.link = params.get('board') ? new CB.Link.RealLink(params.get('board').replace(/\/$/, '')) : await CB.Link.detect();
      this.updateConn();
      if (this.link.kind === 'real') this.followBoard();
      else setTimeout(() => this.view.ripple(), 500);   // the demo board powers on like the real one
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
      this.view.setHeld(t.held, t.removed);
      this.view.setLeds(this.ledOverride || t.leds());
      this.renderPrompt();
      if (this.tab === 'play' && this.playView === 'game') this.refreshGamePanel();
      if (this.tab === 'learn' && CB.Tutor) CB.Tutor.refresh();
    },

    // ---- commentary ----
    persona() { return P.byId[this.gamePersona || Store.s.persona] || P.byId.pbp; },
    say(event, vars = {}, extra = '') {
      const p = this.persona(), t = this.table;
      if (t.mode === 'bot' && event in P.RIVAL) {
        event = P.RIVAL[event];
        if (!event) return null;
        const me = t.userColor === 'w' ? 'White' : 'Black';
        vars = Object.assign({ side: me === 'White' ? 'Black' : 'White', you: me }, vars);
      }
      if (!P.speaks(Store.s.chattiness, event) && !extra) return null;
      let line = P.speaks(Store.s.chattiness, event) ? P.line(p.id, event, Object.assign({ name: this.oppName || 'your opponent', me: Store.s.playerName }, vars)) : null;
      if (extra) line = line ? line + ' ' + extra : extra;
      if (!line) return null;
      this.speakLine(line, p);
      return line;
    },
    // The promise resolves when the line has been spoken (about: a board can't tell)
    speakLine(line, p = this.persona()) {
      this.lastLine = { text: line, icon: p.icon, name: p.name };
      const box = $('#speaker-text');
      if (box) { box.textContent = S.display(line, Store.s.bleep); $('#speaker-icon').innerHTML = Pix.svg(p.icon, { px: 18 }); $('#speaker').classList.add('on'); }
      const phone = () => S.say(line, Object.assign({}, p.voice, { voice: Store.s.voiceName, volume: Store.s.volume, bleep: Store.s.bleep, natural: Store.s.naturalVoice }));
      // a real board says it on its own speaker when it has the clips (its voice pack)
      const L = this.link;
      if (Store.s.voice && Store.s.speaker !== 'device' && L && L.kind === 'real' && L.say && L.last && L.last.voicePack) {
        if (this.boardVoice !== p.id) { this.boardVoice = p.id; L.cmd('voice ' + p.id).catch(() => {}); }
        return L.say(p.id, line).then((said) => (said ? new Promise((r) => setTimeout(r, 500 + 65 * line.length)) : phone()));
      }
      return phone();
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
      for (const id of X.afterMove(this.table.game, entry, by, this.table.mode)) X.unlock(id, this);
      if (by === 'user') {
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
        if (this.table.mode === 'bot') {
          // the bot calls its own move, then cheers its side (or Claude's own comment)
          if (this.table.game.over()) { this.speakLine(words + '.'); return; }
          const ev = entry.san.includes('+') ? 'rCheck' : m.capture ? 'rTake' : 'rMove';
          const said = comment ? null : P.speaks(s.chattiness, ev) && (ev !== 'rMove' || Math.random() < 0.5)
            ? P.line(this.persona().id, ev, { move: words, piece: capName, name: this.oppName, me: s.playerName, side: this.table.userColor === 'w' ? 'Black' : 'White', you: this.table.userColor === 'w' ? 'White' : 'Black' }) : null;
          const text = comment ? `${words}. ${comment}` : said ? (ev === 'rMove' && said.toLowerCase().includes(words.toLowerCase()) ? said : `${words}. ${said}`) : `${words}.`;
          this.speakLine(text);
          return;
        }
        let extra = '';
        if (m.capture && !comment && Math.random() < 0.5) extra = P.line(this.persona().id, 'theyCapture', { piece: capName, name: this.oppName }) || '';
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
      if (ev === 'win' && s.winShow && s.winShow !== 'classic' && X.has(s.winShow)) setTimeout(() => this.ledShow(SHOW[s.winShow]), 600);
      const userWon = status === 'mate' && (t.mode === 'face' || ev === 'win');
      for (const id of X.afterGame(t.game, { mode: t.mode, userWon, level: s.botLevel })) X.unlock(id, this);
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
    // A secret was found: say so once, in its own voice if it is one
    onSecret(x) {
      const where = { voice: 'Pick it under Commentary.', pieces: 'Pick it in Settings, Board.', show: 'Pick it in Settings, Board.' }[x.kind];
      toast(`Secret found: ${x.name}, a new ${X.KIND[x.kind]}. ${where}`, 6000);
      if (x.kind === 'voice' && P.byId[x.id]) {
        const intro = x.id === 'bongcloud' ? 'Bongcloud detected. Something has been unlocked. God help us all.' : (P.line(x.id, 'start') || x.name);
        setTimeout(() => this.speakLine(intro, P.byId[x.id]), 900);
      }
      if (this.tab === 'settings') this.render();
    },
    visiblePersonas() { return P.list.filter((p) => !p.secret || X.has(p.secret)); },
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
        const B = CB.Brain;
        B.newGame();
        const elo = !B.active() && L.fishOnly ? E.LEVELS[E.BUILTIN_MAX].elo : L.elo;
        oppName = claude ? CB.Claude.modelName(s.model) : 'the bot';
        this.oppLabel = claude ? `${CB.Claude.modelLabel(s.model)} · plays like ${elo}` : `${B.label()} · ${L.name} (~${elo})`;
        opponent = opts.brain === 'claude' && CB.Claude ? CB.Claude.opponent(this, level) : async (pos) => {
          const t0 = Date.now();
          const move = await B.pick(pos, level, Math.random, this);
          const wait = 700 - (Date.now() - t0);
          if (wait > 0) await new Promise((r) => setTimeout(r, wait));
          return { move };
        };
      } else if (mode === 'ldr') {
        oppName = opts.friend || s.friendName; oppKind = 'friend'; this.oppLabel = 'Friend · ' + oppName;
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
          h('div', { class: 'mode-icon', html: Pix.svg(m.icon, { px: 30 }) }),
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
      if (id === 'bot') { this.botPick = null; this.playView = 'setup-bot'; this.render(); }
      else if (id === 'face') this.startGame('face');
      else if (id === 'tutor') this.setTab('learn');
      else if (id === 'ldr') { if (!CB.LDR) return toast('Long Distance Relationship arrives in the next version'); this.playView = 'setup-ldr'; this.render(); }
    },

    personaPicker(current, onPick) {
      const box = h('div', { class: 'personas' }), self = this;
      for (const p of this.visiblePersonas()) {
        // picking a voice plays it, and playing one picks it
        const choose = () => { S.stop(); self.speakLine(P.line(p.id, 'start') || p.name, p); onPick(p.id); };
        const row = h('div', { class: 'persona' + (p.id === current ? ' on' : '') + (p.secret ? ' found' : '') },
          h('span', { class: 'p-icon', html: Pix.svg(p.icon, { px: 18 }) }),
          h('div', { class: 'p-text', onclick: () => choose() },
            h('div', { class: 'p-name' }, p.name),
            h('div', { class: 'p-tag' }, p.tagline)),
          h('button', { class: 'btn tiny icon', title: 'Pick and hear it', 'aria-label': 'Pick and hear ' + p.name, html: Pix.svg('play', { px: 10 }), onclick: (e) => { e.stopPropagation(); choose(); } }));
        box.appendChild(row);
      }
      return box;
    },

    renderBotSetup() {
      const s = Store.s;
      const st = { brain: s.botBrain, level: s.botLevel, color: this.botPick || null, persona: s.persona };
      const wrap = h('div', {});
      const redraw = () => { const p = $('#panel'); p.innerHTML = ''; p.appendChild(this.renderBotSetup()); };
      wrap.appendChild(h('div', { class: 'row' }, h('button', { class: 'btn tiny', onclick: () => { this.playView = 'modes'; this.render(); } }, '← Back'), h('div', { class: 'panel-title with-icon', html: Pix.svg('bot', { px: 16 }) + '<span>Bot Lover</span>' })));
      const hasClaude = !!CB.Claude;
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'Opponent'),
        h('div', { class: 'seg' },
          h('button', { class: st.brain === 'engine' ? 'on' : '', onclick: () => { Store.set('botBrain', 'engine'); redraw(); } }, CB.Brain.wanted() ? 'Stockfish' : 'Built-in engine (offline)'),
          h('button', { class: st.brain === 'claude' ? 'on' : '', disabled: !hasClaude, onclick: () => { Store.set('botBrain', 'claude'); redraw(); } }, hasClaude ? CB.Claude.modelLabel(s.model) : 'Claude Sonnet (v1.3)'))));
      if (st.brain === 'claude' && hasClaude && !CB.Claude.enabled()) {
        wrap.appendChild(h('div', { class: 'notice' }, `Claude needs an API key: add one in Settings → Claude. Until then ${CB.Brain.name()} plays its moves.`,
          h('div', {}, h('button', { class: 'btn tiny', onclick: () => this.setTab('settings') }, 'Open Settings'))));
      }
      if (st.brain === 'claude') wrap.appendChild(h('p', { class: 'dim small' }, `${CB.Brain.wanted() ? 'Stockfish' : 'The engine'} suggests candidate moves; Claude picks one at the strength below and talks in the commentary voice you choose. Needs internet.`));
      else wrap.appendChild(this.engineStatus(redraw, true));
      CB.Brain.preload();
      const L = E.LEVELS[st.level] || E.LEVELS[4];
      const capped = L.fishOnly && !CB.Brain.active();
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, `Strength: ${st.level} · ${L.name} (about ${L.elo})` + (capped ? ': needs Stockfish, so the built-in engine plays like level 8' : '')),
        h('input', { type: 'range', min: 1, max: E.LEVELS.length - 1, value: st.level, oninput: (e) => { Store.set('botLevel', +e.target.value); redraw(); } })));
      wrap.appendChild(h('div', { class: 'field' + (st.color ? '' : ' need') }, h('label', {}, st.color ? 'You play' : 'Pick your colour: the bot cheers for the other side'),
        h('div', { class: 'seg' }, ...[['w', 'White'], ['b', 'Black'], ['random', 'Random']].map(([v, l]) => h('button', { class: st.color === v ? 'on' : '', onclick: () => { this.botPick = v; redraw(); } }, l)))));
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'Commentary'), this.personaPicker(st.persona, (id) => { Store.set('persona', id); redraw(); })));
      wrap.appendChild(h('button', { class: 'btn primary wide', disabled: !st.color, onclick: () => {
        let color = this.botPick;
        if (color === 'random') { color = Math.random() < 0.5 ? 'w' : 'b'; toast(`You play ${color === 'w' ? 'White' : 'Black'}. The bot plays ${color === 'w' ? 'Black' : 'White'}.`, 4000); }
        this.startGame('bot', { brain: Store.s.botBrain, level: Store.s.botLevel, color, persona: Store.s.persona });
      } }, st.color ? 'Start game' : 'Pick a colour first'));
      return wrap;
    },

    renderGame() {
      const t = this.table, mode = MODES.find((m) => m.id === t.mode) || MODES[3];
      const wrap = h('div', { id: 'game-panel' });
      wrap.appendChild(h('div', { class: 'row' }, h('div', { class: 'panel-title with-icon', html: Pix.svg(mode.icon, { px: 16 }) + `<span>${mode.name}</span>` }), h('span', { class: 'dim small' }, this.oppLabel || '')));
      wrap.appendChild(h('div', { id: 'game-status', class: 'status-line' }));
      wrap.appendChild(h('div', { id: 'moves', class: 'moves' }));
      const btns = h('div', { class: 'row wrap' },
        h('button', { class: 'btn', onclick: () => this.giveHint() }, 'Hint'),
        t.mode !== 'ldr' && h('button', { class: 'btn', onclick: () => { if (this.table.undo()) this.say('takeback'); } }, 'Undo'),
        h('button', { class: 'btn', onclick: () => { this.view.setFlip(!this.view.flip); this.sync(); } }, 'Flip'),
        h('button', { class: 'btn', onclick: () => this.copy(t.game.pgn(this.pgnTags()), 'PGN copied') }, 'PGN'),
        h('button', { class: 'btn', onclick: () => this.resign() }, 'Resign'),
        h('button', { class: 'btn', onclick: () => { this.playView = 'modes'; this.table.newGame({ quiet: true }); this.render(); } }, 'Menu'));
      wrap.appendChild(btns);
      const sel = h('select', { onchange: (e) => { this.gamePersona = e.target.value; this.speakLine(P.line(e.target.value, 'start') || '', P.byId[e.target.value]); } },
        this.visiblePersonas().map((p) => h('option', { value: p.id, selected: p.id === this.persona().id }, p.name)));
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
    async giveHint() {
      const t = this.table;
      if (t.over || t.pending || t.thinking || t.setup || this.hinting) return;
      if (!t.isUser(t.game.turn)) return;
      const pos = t.game.pos;
      this.hinting = true;
      let m;
      try { m = await CB.Brain.best(pos, this); } finally { this.hinting = false; }
      if (!m || t.game.pos !== pos || t.over) return;   // the position changed while it thought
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
      else if (t.removed) {
        const r = t.removed, side = C.colorOf(r.piece) === 'w' ? 'White' : 'Black', at = C.sqName(r.sq);
        text = `You picked up ${side}'s ${C.NAMES[r.piece.toLowerCase()]} from ${at}. To take it, move your piece onto ${at} (orange). Or tap ${at} to put it back.`;
      }
      else text = `${t.game.turn === 'w' ? 'White' : 'Black'} to move.${t.mode !== 'face' && t.game.turn !== t.userColor ? '' : ' Lift a piece.'}`;
      bar.appendChild(h('span', {}, text));
      if (btn) bar.appendChild(btn);
    },
    rematch() {
      const t = this.table;
      if (t.mode === 'bot') this.startGame('bot', { brain: Store.s.botBrain, level: Store.s.botLevel, color: t.userColor === 'w' ? 'b' : 'w', persona: this.gamePersona });   // sides swap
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
      const quick = ['status', 'selftest', 'stats', 'board', 'scan on', 'scan off', 'learn', 'new', 'led sweep', 'led ripple', 'led walk', 'led game', 'help'];
      wrap.appendChild(h('div', { class: 'panel-title small' }, 'Console'));
      wrap.appendChild(h('div', { class: 'row wrap' }, quick.map((c) => h('button', { class: 'btn tiny', onclick: () => this.runCmd(c) }, c))));
      wrap.appendChild(input);
      wrap.appendChild(out);
      // lights
      wrap.appendChild(h('div', { class: 'panel-title small' }, 'Lights'));
      wrap.appendChild(h('div', { class: 'row wrap' },
        h('button', { class: 'btn tiny', onclick: () => this.ledShow('ripple') }, 'Power-on ripple'),
        h('button', { class: 'btn tiny', onclick: () => this.ledShow('walk') }, 'Light check'),
        h('button', { class: 'btn tiny', onclick: () => this.ledShow('rainbow') }, 'Rainbow'),
        h('button', { class: 'btn tiny', onclick: () => this.ledShow('legend') }, 'Colour legend'),
        h('button', { class: 'btn tiny', onclick: () => this.ledShow(null) }, 'Off')));
      // wifi + update
      wrap.appendChild(h('div', { class: 'panel-title small' }, 'Wi-Fi'));
      const ssid = h('input', { type: 'text', placeholder: 'home network name', autocomplete: 'off' });
      const pass = h('input', { type: 'password', placeholder: 'password', autocomplete: 'new-password' });
      wrap.appendChild(h('div', { class: 'row wrap' }, ssid, CB.UI.secret(pass), h('button', { class: 'btn', onclick: async () => { toast(await L.setWifi(ssid.value.trim(), pass.value)); pass.value = ''; } }, 'Join')));
      wrap.appendChild(h('div', { class: 'panel-title small' }, 'Firmware update over Wi-Fi'));
      const file = h('input', { type: 'file', accept: '.bin' });
      const bar = h('div', { class: 'progress' }, h('div', {}));
      wrap.appendChild(h('div', { class: 'row wrap' }, file, h('button', { class: 'btn', onclick: async () => {
        if (!file.files[0]) return toast('Pick chessboard.bin first');
        try { await L.ota(file.files[0], (f) => { bar.firstChild.style.width = (f * 100).toFixed(0) + '%'; }); toast('Uploaded. The board restarts with the new firmware.'); } catch (e) { toast(e.message); }
      } }, 'Upload')));
      wrap.appendChild(bar);
      if (L.voicePack) {
        wrap.appendChild(h('div', { class: 'panel-title small' }, 'The board’s voices'));
        wrap.appendChild(h('p', { class: 'dim small' }, L.last && L.last.voicePack ? `Installed; speaking as ${(P.byId[L.last.voice] || {}).name || L.last.voice}.` : 'None installed yet: the board only beeps.'));
        const vf = h('input', { type: 'file', accept: '.bin' });
        const vbar = h('div', { class: 'progress' }, h('div', {}));
        wrap.appendChild(h('div', { class: 'row wrap' }, vf, h('button', { class: 'btn', onclick: async () => {
          if (!vf.files[0]) return toast('Pick voice.bin first');
          try { toast(await L.voicePack(vf.files[0], (f) => { vbar.firstChild.style.width = (f * 100).toFixed(0) + '%'; })); } catch (e) { toast(e.message); }
        } }, 'Upload')));
        wrap.appendChild(vbar);
      }
      wrap.appendChild(h('button', { class: 'btn', onclick: () => CB.Onboarding.start(this) }, 'Run the setup again'));
      return wrap;
    },
    async refreshHardware() {
      const box = $('#hw'); if (!box || !this.link) return;
      try {
        const s = await this.link.state();
        box.innerHTML = '';
        box.appendChild(h('div', { class: 'kv' }, h('span', {}, 'Board'), h('b', {}, this.link.kind === 'demo' ? 'Demo (simulated)' : (s.ap || 'Chess board'))));
        box.appendChild(h('div', { class: 'kv' }, h('span', {}, 'Firmware'), h('b', {}, s.fw + (s.build ? ' · ' + s.build : ''))));
        if (s.app) box.appendChild(h('div', { class: 'kv' }, h('span', {}, 'App on the board'), h('b', {}, 'v' + s.app + (s.app === VERSION ? '' : ` (this page: v${VERSION})`))));
        box.appendChild(h('div', { class: 'kv' }, h('span', {}, 'Own Wi-Fi'), h('b', {}, s.ap || '')));
        box.appendChild(h('div', { class: 'kv' }, h('span', {}, 'Home Wi-Fi'), h('b', {}, s.home ? `${s.home} · ${s.ip}` : 'not set')));
        box.appendChild(h('div', { class: 'kv' }, h('span', {}, 'Readers'), h('b', {}, `${s.readers} of 64`)));
        const tiles = h('div', { class: 'tiles' });
        for (const t of s.tiles || []) tiles.appendChild(h('div', { class: 'tile' + (t.present ? ' ok' : '') }, h('b', {}, t.name), h('span', {}, t.present ? `${t.ma} mA` : 'absent')));
        box.appendChild(tiles);
      } catch (e) { box.textContent = 'No answer from the board: ' + e.message; }
    },
    // Served by the board and the board now carries a newer app (it was flashed while
    // this page stayed open): reload once, so the buttons send what the board expects.
    checkBoardApp() {
      const s = this.link && this.link.last, app = s && s.app;
      if (!app || app === VERSION || this.link.base || !/^https?:$/.test(location.protocol)) return;
      const key = 'cb-reloaded-for';
      try { if (sessionStorage.getItem(key) === app) return; sessionStorage.setItem(key, app); } catch (e) { return; }
      toast(`The board was updated to v${app}: reloading`, 2500);
      setTimeout(() => location.reload(), 1500);
    },
    async runCmd(line) {
      const out = $('#console-out'); if (!out) return;
      out.textContent += '> ' + line + '\n';
      try { out.textContent += (await this.link.cmd(line)) + '\n'; } catch (e) { out.textContent += 'error: ' + e.message + '\n'; }
      out.scrollTop = out.scrollHeight;
      if (line.startsWith('led sweep')) this.ledShow('walk', { local: true });
      if (line.startsWith('led ripple')) this.view.ripple();
    },
    // A real board drives the app: its pieces, moves and lights (mirror.js)
    followBoard() { this.poll(); CB.Mirror.start(this); },
    poll() {
      clearInterval(this.pollTimer);
      this.pollTimer = setInterval(async () => {
        try { await this.link.state(); this.online = true; this.checkBoardApp(); } catch (e) { this.online = false; }
        this.updateConn();
        if (this.tab === 'board') this.refreshHardware();
      }, 3000);
    },
    updateConn() {
      const c = $('#conn'); if (!c || !this.link) return;
      c.innerHTML = '';
      c.appendChild(h('span', { class: 'dot' }));
      if (this.link.kind === 'demo') { c.appendChild(document.createTextNode('DEMO BOARD')); c.className = 'conn demo'; }
      else { c.appendChild(document.createTextNode((this.online === false ? 'OFFLINE · ' : '') + (this.link.name || 'BOARD'))); c.className = 'conn ' + (this.online === false ? 'off' : 'on'); }
    },

    // LED shows on the virtual board (and the real one gets "led walk")
    ledShow(kind, opts = {}) {
      clearInterval(this.showTimer); this.ledOverride = null;
      if (!kind) { this.sync(); return; }
      if (kind === 'ripple') {   // red rings from the USB-C socket, as at power-on
        this.sync(); this.view.ripple();
        if (this.link && this.link.kind === 'real') this.link.cmd('led ripple').catch(() => {});
        return;
      }
      // the board runs the same light check, then goes back to its game lights
      if (this.link && this.link.kind === 'real' && kind === 'walk' && !opts.local) this.link.cmd('led sweep').catch(() => {});
      const t0 = Date.now();
      const frame = () => {
        const k = (Date.now() - t0) / 1000, L = {};
        if (kind === 'walk') {   // CB.Sweep: as fast as the board's own (ledfx_sweep)
          for (let s = 0; s < 64; s++) { const v = CB.Sweep.level(s, k * 1000); if (v > 0) L[s] = { color: 'source', level: v }; }
          if (k * 1000 >= CB.Sweep.MS) { clearInterval(this.showTimer); this.ledOverride = null; this.view.fadeIn(); this.sync(); return; }
        } else if (kind === 'rainbow') { for (let s = 0; s < 64; s += (s % 9 === 0 ? 1 : 3)) L[s] = { effect: 'chase', speed: 0.7, phase: s / 64 }; }
        else if (kind === 'stampede') {
          // a knight's tour of light: one hop every 0.18 s, the last few hops fading behind it
          const tour = this.knightTour || (this.knightTour = knightTour());
          const n = Math.floor(k / 0.18);
          for (let j = 0; j < 6; j++) { const s = tour[((n - j) % 64 + 64) % 64]; L[s] = { color: j ? 'friend' : 'gold', level: 1 - j / 6 }; }
          if (k > 6) { clearInterval(this.showTimer); this.ledOverride = null; this.sync(); return; }
        } else if (kind === 'rainbow-run') {
          // a rainbow running round the outer ring of squares
          const ring = [];
          for (let f = 0; f < 8; f++) ring.push(f);
          for (let r = 1; r < 8; r++) ring.push(r * 8 + 7);
          for (let f = 6; f >= 0; f--) ring.push(56 + f);
          for (let r = 6; r > 0; r--) ring.push(r * 8);
          ring.forEach((s, i) => { const hue = ((i / ring.length) * 360 + k * 240) % 360; L[s] = { color: hslRgb(hue), level: 0.9 }; });
          if (k > 6) { clearInterval(this.showTimer); this.ledOverride = null; this.sync(); return; }
        }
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
      wrap.appendChild(toggle('voice', 'Voice on', (v) => S.setMuted(!v)));
      const voices = S.voices().filter((v) => S.voiceScore(v) >= 0).sort((a, b) => S.voiceScore(b) - S.voiceScore(a));
      if (voices.length) {
        wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'Voice'), h('select', { onchange: (e) => Store.set('voiceName', e.target.value) }, h('option', { value: '' }, 'Automatic: the best one for each personality'), voices.map((v) => h('option', { value: v.name, selected: v.name === s.voiceName }, v.name + (S.voiceScore(v) >= 140 ? ' (natural)' : ''))))));
        if (S.voiceScore(voices[0]) < 140 && !s.naturalVoice) wrap.appendChild(h('p', { class: 'dim small' }, 'This browser only has basic voices. Turn on natural voices below, or use Microsoft Edge, which has natural ones built in.'));
      }
      wrap.appendChild(this.naturalVoiceField(redraw));
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'Who speaks'),
        h('div', { class: 'seg' }, ...[['board', 'The board'], ['device', 'This device']].map(([v, l]) => h('button', { class: (s.speaker || 'board') === v ? 'on' : '', onclick: () => { Store.set('speaker', v); redraw(); } }, l)))));
      wrap.appendChild(h('p', { class: 'dim small' }, 'The board says moves and the lines it knows in each personality’s voice (it always bleeps); anything else comes from this device.'));
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, `Volume on this device ${Math.round(s.volume * 100)}%`), h('input', { type: 'range', min: 0, max: 1, step: 0.05, value: s.volume, onchange: (e) => { Store.set('volume', +e.target.value); redraw(); } })));

      wrap.appendChild(h('div', { class: 'panel-title' }, 'Board'));
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, `LED brightness ${Math.round(s.brightness * 100)}%`), h('input', { type: 'range', min: 0.1, max: 1, step: 0.05, value: s.brightness, oninput: (e) => { Store.set('brightness', +e.target.value); this.view.brightness = +e.target.value; } })));
      wrap.appendChild(h('div', { class: 'panel-title small' }, 'Board speaker'));
      wrap.appendChild(CB.Speaker.settings(this));
      wrap.appendChild(h('div', { class: 'panel-title small' }, 'Screen and play'));
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'Pieces on screen'),
        h('div', { class: 'seg' }, ...[['pixel', '8-bit'], ['components', 'Components (the real parts, from above)']].concat(X.has('ghost') ? [['ghost', 'Ghost']] : []).map(([v, l]) => h('button', { class: s.pieceSet === v ? 'on' : '', onclick: () => { Store.set('pieceSet', v); this.view.pieceSet = v; this.view.drawPieces(); redraw(); } }, l)))));
      const shows = X.found().filter((x) => x.kind === 'show');
      if (shows.length) wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'When you win, the lights'),
        h('div', { class: 'seg' }, ...[['classic', 'Classic']].concat(shows.map((x) => [x.id, x.name])).map(([v, l]) => h('button', { class: (s.winShow || 'classic') === v ? 'on' : '', onclick: () => { Store.set('winShow', v); if (v !== 'classic') this.ledShow(SHOW[v]); redraw(); } }, l)))));
      wrap.appendChild(toggle('showDanger', 'Show my pieces in danger (amber)', (v) => { this.table.showDanger = v; this.sync(); }));
      wrap.appendChild(toggle('autoQueen', 'Always promote to a queen', (v) => { this.table.autoQueen = v; }));
      wrap.appendChild(toggle('autoOpp', "Demo: move the opponent's pieces for me", (v) => { this.table.autoOpp = v; }));
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'Remind me when it is my move after'),
        h('div', { class: 'seg' }, ...[[0, 'Never'], [30, '30 s'], [60, '1 min'], [180, '3 min']].map(([v, l]) => h('button', { class: s.idleReminder === v ? 'on' : '', onclick: () => { Store.set('idleReminder', v); redraw(); } }, l)))));

      wrap.appendChild(h('div', { class: 'panel-title' }, 'Chess engine'));
      wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'Who picks the moves'),
        h('div', { class: 'seg' }, ...[['stockfish', 'Stockfish 19'], ['builtin', 'Built-in (offline)']].map(([v, l]) => h('button', { class: (s.engine || 'stockfish') === v ? 'on' : '', onclick: () => { Store.set('engine', v); if (v === 'stockfish') CB.Brain.Fish.load(); redraw(); } }, l)))));
      wrap.appendChild(this.engineStatus(redraw));
      wrap.appendChild(h('p', { class: 'dim small' }, 'Stockfish plays the bot and the pretend friend, gives the hints and suggests Claude’s moves. Tutoring always uses the built-in engine, which proves every mate.'));
      wrap.appendChild(h('p', { class: 'dim small credit' }, 'Stockfish is free software (GPL-3.0) by the Stockfish developers: ',
        h('a', { href: CB.Fish.SOURCE, target: '_blank', rel: 'noopener' }, 'source'),
        '. The WebAssembly version is stockfish.js by Nathan Rugg (',
        h('a', { href: CB.Fish.PORT, target: '_blank', rel: 'noopener' }, 'source'), ').'));

      wrap.appendChild(h('div', { class: 'panel-title' }, 'You'));
      const txt = (key, label) => h('div', { class: 'field' }, h('label', {}, label), h('input', { type: 'text', value: s[key], onchange: (e) => Store.set(key, e.target.value.trim()) }));
      wrap.appendChild(txt('playerName', 'Your name'));
      wrap.appendChild(txt('boardName', "Board's name"));
      if (CB.Claude) wrap.appendChild(CB.Claude.settings(this));

      const found = X.found();
      if (found.length) {
        wrap.appendChild(h('div', { class: 'panel-title' }, `Secrets ${found.length}/${X.LIST.length}`));
        wrap.appendChild(h('div', { class: 'collection' }, X.LIST.map((x) => X.has(x.id)
          ? h('div', { class: 'slot found', title: `${x.name} · ${X.KIND[x.kind]}` }, h('span', { html: Pix.svg(x.icon, { px: 22 }) }), h('span', { class: 'small' }, x.name))
          : h('div', { class: 'slot' }, h('span', { html: Pix.svg('lock', { px: 18 }) }), h('span', { class: 'small dim' }, '???')))));
      }

      wrap.appendChild(h('div', { class: 'panel-title' }, 'Help'));
      wrap.appendChild(h('div', { class: 'row wrap' },
        h('button', { class: 'btn', onclick: () => CB.Tour.start(this) }, 'How the board works'),
        h('button', { class: 'btn', onclick: () => CB.Onboarding.start(this) }, 'Set up a board'),
        h('button', { class: 'btn', onclick: () => this.showChangelog() }, "What's new"),
        h('button', { class: 'btn', onclick: async () => { if (await modal('Reset everything?', 'Settings, progress and saved games are deleted from this browser.', [{ label: 'Cancel', value: false }, { label: 'Reset', value: true, primary: true }])) { Store.reset(); location.reload(); } } }, 'Reset app')));
      wrap.appendChild(h('p', { class: 'dim small' }, `Chess Board app v${VERSION}`));
      return wrap;
    },

    // Which engine plays, and how Stockfish is doing: one line that follows its loading
    engineStatus(redraw, short = false) {
      const F = CB.Fish, B = CB.Brain;
      const line = h('div', { class: 'small engine-status' });
      const retry = h('button', { class: 'btn tiny', onclick: () => { F.failedAt = 0; F.load(); } }, 'Try again');
      const box = h('div', { class: 'field' }, line);
      const show = () => {
        const failed = F.status === 'failed';
        line.className = 'small engine-status' + (failed && B.wanted() ? ' warn' : ' dim');
        line.textContent = !B.wanted() ? 'The built-in engine plays: it works with no internet, also on the board’s own network, and plays up to about 1800.'
          : !F.supported() ? 'This browser can’t run Stockfish, so the built-in engine plays.'
          : F.status === 'ready' ? `${F.NAME} is ready.`
          : F.status === 'loading' ? `Loading ${F.NAME} (${F.SIZE})…`
          : failed ? `Stockfish couldn’t load (${F.error}). The built-in engine plays instead.` + (/claude/i.test(location.hostname || '') ? ' This hosted copy can’t download it; open the app file or the board’s page.' : '')
          : short ? `${F.NAME} loads when the game starts (${F.SIZE} the first time, then from this browser).`
          : `The first game downloads ${F.SIZE} from unpkg.com; after that it loads from this browser. With no internet the built-in engine plays.`;
        if (failed && B.wanted()) { if (!retry.isConnected) box.appendChild(retry); } else if (retry.isConnected) retry.remove();
      };
      // follows the engine until the screen it is on goes away (it may start loading
      // before this line is on the page)
      let seen = false;
      const off = F.on(() => { if (box.isConnected) seen = true; else if (seen) return off(); show(); });
      show();
      return box;
    },

    // Hidden: for the people building the board
    // Natural voices (Kokoro): a switch, a progress bar while the model downloads, and the result
    naturalVoiceField(redraw) {
      const s = Store.s, N = S.Natural;
      const box = h('div', { class: 'field natural' });
      const status = h('div', { class: 'small' });
      const bar = h('div', { class: 'lesson-bar' }, h('div', { style: { width: '0%' } }));
      const show = () => {
        bar.style.display = N.status === 'loading' ? '' : 'none';
        bar.firstChild.style.width = Math.round(N.progress * 100) + '%';
        status.className = 'small' + (N.status === 'failed' ? ' warn' : ' dim');
        status.textContent = !s.naturalVoice ? 'Free and open source (Kokoro-82M). The first time it downloads about 330 MB on a computer with a graphics chip (fast), or 90 MB otherwise (slower: lines start a few seconds late). After that it loads from this browser and works offline.'
          : N.status === 'loading' ? `Downloading the voices… ${Math.round(N.progress * 100)}%`
          : N.status === 'ready' ? 'Ready' + (N.device === 'webgpu' ? ' (graphics chip)' : ' (no graphics chip here, so lines start a few seconds late)') + '. Each personality has its own voice; tap a play button above to hear one.'
          : N.status === 'failed' ? `Couldn't load them (${N.error}). The browser's voices speak instead.` + (/claude/i.test(location.hostname || '') ? ' This hosted copy can’t download them; open the app file or the board’s page.' : '')
          : 'Starting…';
      };
      const off = N.on(() => { if (!box.isConnected) return off(); show(); });
      box.appendChild(h('label', { class: 'toggle' }, h('input', { type: 'checkbox', checked: !!s.naturalVoice, onchange: (e) => {
        Store.set('naturalVoice', e.target.checked);
        if (e.target.checked) N.load().then((ok) => { if (ok) this.speakLine(P.line(this.persona().id, 'start') || 'Natural voices are ready.'); });
        show();
      } }), h('span', {}, 'Natural voices')));
      box.appendChild(bar); box.appendChild(status);
      show();
      return box;
    },
    async workshop() {
      const pick = await modal('Workshop', `Secrets found: ${X.found().length} of ${X.LIST.length}.`, [{ label: 'Close', value: '' }, { label: 'Lock all', value: 'lock' }, { label: 'Unlock all', value: 'unlock', primary: true }]);
      if (pick === 'unlock') { X.unlockAll(); toast('Everything unlocked'); }
      if (pick === 'lock') { X.lockAll(); if (P.byId[Store.s.persona] && P.byId[Store.s.persona].secret) Store.set('persona', 'pbp'); toast('Locked again'); }
      this.render();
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
