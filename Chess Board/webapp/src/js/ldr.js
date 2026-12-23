/* Long Distance Relationship: invite a friend, join with a code, play across
 * the world. The friend's moves light up pink on your board and the speaker says
 * them; reminders, nudges and emoji reactions that ripple across the lights. */
(function () {
  const CB = globalThis.CB;
  const { h, $, toast, modal } = CB.UI;
  const C = CB.Chess, Core = CB.LDRCore, Store = CB.Store, S = CB.Speech, Pix = CB.Pix;
  const SAVE = 'chessboard.ldr.';        // + code + '.' + role, in localStorage
  const MINE = 'chessboard.ldr.mine';    // this tab's game, in sessionStorage

  const store = (kind) => { try { return globalThis[kind]; } catch (e) { return null; } };
  const lsGet = (k) => { try { return JSON.parse(store('localStorage').getItem(k) || 'null'); } catch (e) { return null; } };
  const lsSet = (k, v) => { try { store('localStorage').setItem(k, JSON.stringify(v)); } catch (e) { /* private mode */ } };
  const ssGet = (k) => { try { return store('sessionStorage').getItem(k); } catch (e) { return null; } };
  const ssSet = (k, v) => { try { store('sessionStorage').setItem(k, v); } catch (e) { /* */ } };

  const TRANSPORTS = [
    { id: 'pretend', label: 'Pretend friend', note: 'Works alone: the engine plays your friend, at a human pace.' },
    { id: 'tabs', label: 'Second tab', note: 'Open the invite in another tab or window on this device and play both sides.' },
    { id: 'lichess', label: 'Lichess (soon)', note: 'Your friend plays from anywhere, on their board or on lichess.org.', soon: true },
  ];
  const CADENCE = [[0, 'Off'], [1, '1 min (demo)'], [15, '15 min'], [60, '1 hour'], [240, '4 hours'], [1440, 'Daily']];

  const LDR = {
    app: null, session: null, info: null, waiter: null, queue: [], view: 'menu', joinCode: '', anim: null,

    init(app) {
      this.app = app;
      const t = app.table;
      t.on('move', (e, by) => {
        if (t.mode !== 'ldr' || !this.session || by !== 'user') return;
        this.session.sendMove(C.uci(e.move));
        this.info.since = Date.now(); this.info.lastRem = 0;
        this.save();
      });
      t.on('pendingDone', () => { if (t.mode === 'ldr' && this.info) { this.info.since = Date.now(); this.info.pend = false; this.save(); } });
      t.on('over', () => { if (t.mode === 'ldr' && this.info) { this.info.over = true; this.save(); } });
      const code = Core.normCode(new URLSearchParams(location.search).get('ldr'));
      if (code) { this.joinCode = code; this.view = 'join'; app.playView = 'setup-ldr'; app.setTab('play'); }
      const mine = ssGet(MINE);
      if (mine && !code) { const saved = lsGet(SAVE + mine); if (saved && !saved.info.over) this.resume(saved); }
      setInterval(() => this.tick(), 10000);
      globalThis.addEventListener && globalThis.addEventListener('beforeunload', () => { if (this.session && this.session.t.kind === 'tabs') this.session.t.send({ t: 'bye' }); });
    },

    // ---- sessions ----
    transport(kind, code, friend) {
      if (kind === 'tabs') return Core.channel(code);
      return new Core.PretendFriend({ name: friend || 'Alex', level: Math.max(2, Math.min(5, Store.s.botLevel - 1)) });
    },
    open({ kind, role, code, name, color, friend, moves = [], fen }) {
      if (this.session) this.session.t.close();
      const s = new Core.Session(this.transport(kind, code, friend), { role, code, name, color, friend, moves, fen });
      s.kind = kind;
      this.session = s;
      s.on('joined', (who, myColor, list) => {
        if (this.info && this.info.code === code && this.app.table.mode === 'ldr' && this.app.playView === 'game') { toast(`${who} is back`); return; }
        this.begin(list || s.moves);
        toast(`${who} joined. You play ${myColor === 'w' ? 'White' : 'Black'}.`, 4000);
      });
      s.on('move', (uci) => this.friendMove(uci));
      s.on('resync', (list) => { toast('Caught up with ' + s.friend); this.begin(list, true); });
      s.on('conflict', () => toast('The two boards disagree about the game. Start a rematch to reset.', 6000));
      s.on('nudge', () => {
        this.app.say('nudge', { name: s.friend }) || this.app.speakLine(`${s.friend} sends a nudge.`);
        if (Store.s.voice) S.chime('nudge', 0.1 * Store.s.volume);
        this.rippleShow(27, 'friend', 2);
      });
      s.on('emoji', (e) => {
        toast(`${s.friend}: ${Core.REACT[e][2]}`, 3000);
        const last = this.app.table.game.lastMove();
        this.rippleShow(last ? last.move.to : 27, Core.EMOJI[e] || 'friend', 1);
      });
      s.on('resign', () => {
        const t = this.app.table;
        if (t.over) return;
        t.over = true; t.pending = null; t.thinking = false; t.token++;
        this.info.over = true; this.save();
        this.app.speakLine(`${s.friend} resigned. ` + (CB.Personas.line(this.app.persona().id, 'win') || 'You win.'));
        if (Store.s.voice) S.chime('win', 0.12 * Store.s.volume);
        t.changed();
      });
      s.on('rematch', (myColor, fromFriend) => {
        if (fromFriend) toast(`${s.friend} wants a rematch. You play ${myColor === 'w' ? 'White' : 'Black'}.`, 4000);
        this.begin([]);
      });
      s.on('left', () => toast(`${s.friend} closed the game. It waits here until they come back.`, 4000));
      return s;
    },
    host(opts) {
      const code = Core.makeCode();
      let color = opts.color === 'random' ? (Math.random() < 0.5 ? 'w' : 'b') : opts.color;
      this.info = null;
      this.open({ kind: opts.kind, role: 'host', code, name: opts.name, color, friend: opts.kind === 'pretend' ? opts.friend : '' });
      this.lobby = { code, kind: opts.kind, role: 'host' };
      this.view = 'lobby'; this.app.render();
    },
    join(code, name) {
      this.info = null;
      const s = this.open({ kind: 'tabs', role: 'guest', code, name, color: 'b' });
      this.lobby = { code, kind: 'tabs', role: 'guest' };
      this.view = 'lobby'; this.app.render();
      s.start();
      clearInterval(this.helloTimer);
      this.helloTimer = setInterval(() => { if (s.joined || this.session !== s) clearInterval(this.helloTimer); else s.start(); }, 2000);
    },
    resume(saved) {
      const i = saved.info;
      const s = this.open({ kind: i.kind, role: i.role, code: i.code, name: i.name, color: i.color, friend: i.friend, moves: saved.moves, fen: i.fen });
      this.info = Object.assign({}, i);
      // the friend's last move had not been made on this board yet: it is pending again
      if (i.pend && saved.moves.length) this.begin(saved.moves.slice(0, -1), true, saved.moves.slice(-1));
      else this.begin(saved.moves, true);
      s.joined = true;   // the game is already on: a later 'joined' only means they are back
      s.start();
    },
    begin(moves, quiet = false, queued = []) {
      const s = this.session;
      this.queue = queued.slice(); this.waiter = null;
      const prev = this.info && this.info.code === s.code ? this.info : {};
      this.info = Object.assign({ since: Date.now(), lastRem: 0, started: Date.now() }, prev, {
        code: s.code, role: s.role, kind: s.kind, name: s.name, friend: s.friend || prev.friend || 'Friend', color: s.color, fen: s.fen, over: false, pend: queued.length > 0,
      });
      this.lobby = null; this.view = 'menu';
      this.app.startGame('ldr', { friend: this.info.friend, color: s.color, fen: s.fen, moves, quiet, opponent: () => this.waitFriend() });
      ssSet(MINE, s.code + '.' + s.role);
      this.save();
    },
    waitFriend() {
      const t = this.app.table;
      if (this.queue.length) return Promise.resolve({ move: this.queue.shift() });
      return new Promise((resolve) => { this.waiter = { token: t.token, resolve }; });
    },
    friendMove(uci) {
      const t = this.app.table;
      this.info.since = Date.now(); this.info.lastRem = 0; this.info.pend = true;
      if (this.waiter && this.waiter.token === t.token && t.thinking) { const w = this.waiter; this.waiter = null; w.resolve({ move: uci }); }
      else this.queue.push(uci);
      this.save();
    },
    save() {
      if (!this.session || !this.info) return;
      lsSet(SAVE + this.info.code + '.' + this.info.role, { info: this.info, moves: this.session.moves, at: Date.now() });
    },
    saved() {
      const out = [], ls = store('localStorage');
      if (!ls) return out;
      for (let i = 0; i < ls.length; i++) {
        const k = ls.key(i);
        if (k && k.startsWith(SAVE) && k !== MINE) { const v = lsGet(k); if (v && v.info && !v.info.over) out.push(v); }
      }
      return out.sort((a, b) => b.at - a.at);
    },

    // ---- reminders, nudges, ripples ----
    tick() {
      const t = this.app.table, i = this.info;
      if (!i || t.mode !== 'ldr' || t.over || t.thinking || t.setup) return;
      const myTurn = t.pending || t.game.turn === t.userColor;
      if (!myTurn) return;
      const s = Store.s, r = Core.nextReminder(i.since, i.lastRem, s.reminderMins, s.quietFrom, s.quietTo);
      if (!r || Date.now() < r.at) return;
      i.lastRem = Date.now(); this.save();
      const last = t.game.lastMove();
      this.rippleShow(last ? last.move.to : 27, 'friend', 1);
      if (!r.quiet) { this.app.say('yourMove', { name: i.friend }, `${i.friend} is waiting.`); if (s.voice) S.chime('nudge', 0.08 * s.volume); }
    },
    nudge() {
      if (!this.app.table.thinking) return toast('It is your move: nothing to nudge about');
      const now = Date.now();
      if (now - (this.lastNudge || 0) < 30000) return toast('Nudged already. Give them a moment.');
      this.lastNudge = now;
      this.session.nudge();
      toast(`Nudged ${this.info.friend}: their board chimes and ripples pink`);
    },
    react(e) { this.session.emoji(e); toast(`Sent: ${Core.REACT[e][2]}`); this.rippleShow(27, Core.EMOJI[e] || 'friend', 1); },
    rippleShow(center, color, times = 1) {
      const app = this.app, t = app.table, t0 = Date.now(), len = 1.7;
      cancelAnimationFrame(this.anim);
      const step = () => {
        const k = (Date.now() - t0) / 1000;
        if (k > len * times) { t.extraLeds = null; app.view.setLeds(app.ledOverride || t.leds()); return; }
        t.extraLeds = Core.ripple(center, k % len, color);
        app.view.setLeds(app.ledOverride || t.leds());
        this.anim = requestAnimationFrame(step);
      };
      step();
    },

    // another mode took the board: a reload should not jump back into the friend game
    // (it stays in the Resume list)
    forgetTab() { try { store('sessionStorage').removeItem(MINE); } catch (e) { /* */ } },

    // ---- hooks the app calls ----
    sendResign() { if (this.session) { this.session.resign(); if (this.info) { this.info.over = true; this.save(); } } },
    rematch() { if (this.session) this.session.rematch(); },

    gameExtras(app) {
      const i = this.info, s = Store.s, t = app.table;
      if (!i) return h('div', {});
      const via = { pretend: 'pretend friend', tabs: 'second tab', lichess: 'Lichess' }[i.kind] || i.kind;
      const box = h('div', { class: 'ldr-extras' });
      box.appendChild(h('div', { class: 'kv' }, h('span', {}, 'Playing'), h('b', {}, `${i.friend} · ${via} · ${i.code}`)));
      box.appendChild(h('div', { class: 'row wrap' },
        h('button', { class: 'btn', title: 'Their board chimes and ripples pink', onclick: () => this.nudge() }, 'Nudge'),
        ...Core.REACTIONS.map((e) => h('button', { class: 'btn react', title: 'Send: ' + Core.REACT[e][2], 'aria-label': Core.REACT[e][2], onclick: () => this.react(e), html: Pix.svg(Core.REACT[e][0], { px: 16 }) }))));
      box.appendChild(h('div', { class: 'field' }, h('label', {}, 'Remind me it is my move'),
        h('div', { class: 'seg' }, ...CADENCE.map(([v, l]) => h('button', { class: s.reminderMins === v ? 'on' : '', onclick: () => { Store.set('reminderMins', v); app.render(); } }, l)))));
      const hour = (key) => h('select', { onchange: (e) => Store.set(key, +e.target.value) }, Array.from({ length: 24 }, (_, k) => h('option', { value: k, selected: s[key] === k }, String(k).padStart(2, '0') + ':00')));
      box.appendChild(h('div', { class: 'field' }, h('label', {}, 'Quiet hours: lights only, no voice'), h('div', { class: 'row' }, hour('quietFrom'), h('span', {}, 'to'), hour('quietTo'))));
      if (i.role === 'host' && i.kind === 'tabs') box.appendChild(h('button', { class: 'btn tiny', onclick: () => app.copy(this.link(i.code), 'Invite link copied') }, 'Copy invite link'));
      return box;
    },

    link(code) { return location.href.split(/[?#]/)[0] + '?ldr=' + code; },

    renderSetup(app) {
      const wrap = h('div', {});
      const back = () => { if (this.view === 'menu') { app.playView = 'modes'; } else { if (this.view === 'lobby' && this.session && !this.info) { this.session.t.close(); this.session = null; } this.view = 'menu'; } app.render(); };
      wrap.appendChild(h('div', { class: 'row' }, h('button', { class: 'btn tiny', onclick: back }, '← Back'), h('div', { class: 'panel-title with-icon', html: Pix.svg('letter', { px: 16 }) + '<span>Long Distance Relationship</span>' })));
      const v = this.view;
      if (v === 'host') wrap.appendChild(this.hostForm(app));
      else if (v === 'join') wrap.appendChild(this.joinForm(app));
      else if (v === 'lobby') wrap.appendChild(this.lobbyView(app));
      else {
        wrap.appendChild(h('p', { class: 'dim' }, 'Your friend moves a piece on their board and it lights up pink on yours, with the speaker calling it out. You make their move on your board, then yours goes back to them. No clock: play over a coffee or over a week.'));
        if (this.session && this.info && !this.info.over) {
          wrap.appendChild(h('button', { class: 'mode-card c-friend', onclick: () => this.begin(this.session.moves, true) },
            h('div', { class: 'mode-icon', html: Pix.svg('play', { px: 22 }) }), h('div', {}, h('div', { class: 'mode-name' }, `Back to the game with ${this.info.friend}`), h('div', { class: 'mode-blurb' }, `${this.session.moves.length} moves so far · ${this.info.code}`))));
        } else {
          for (const g of this.saved().slice(0, 3)) {
            wrap.appendChild(h('button', { class: 'mode-card c-friend', onclick: () => this.resume(g) },
              h('div', { class: 'mode-icon', html: Pix.svg('play', { px: 22 }) }), h('div', {}, h('div', { class: 'mode-name' }, `Resume with ${g.info.friend}`), h('div', { class: 'mode-blurb' }, `${g.moves.length} moves · ${g.info.code} · ${new Date(g.at).toLocaleString()}`))));
          }
        }
        wrap.appendChild(h('button', { class: 'mode-card c-friend', onclick: () => { this.view = 'host'; app.render(); } },
          h('div', { class: 'mode-icon', html: Pix.svg('letter', { px: 22 }) }), h('div', {}, h('div', { class: 'mode-name' }, 'Invite a friend'), h('div', { class: 'mode-blurb' }, 'Get a code and a link to send them.'))));
        wrap.appendChild(h('button', { class: 'mode-card c-bot', onclick: () => { this.view = 'join'; app.render(); } },
          h('div', { class: 'mode-icon', html: Pix.svg('key', { px: 22 }) }), h('div', {}, h('div', { class: 'mode-name' }, 'Join with a code'), h('div', { class: 'mode-blurb' }, 'Your friend sent you something like ROOK-4821.'))));
      }
      return wrap;
    },

    hostForm(app) {
      const s = Store.s, st = this.form = this.form || { kind: 'pretend', color: 'w', friend: s.friendName, name: s.playerName === 'You' ? '' : s.playerName };
      const box = h('div', {});
      const redraw = () => app.render();
      box.appendChild(h('div', { class: 'field' }, h('label', {}, 'Your friend is'),
        h('div', { class: 'seg' }, ...TRANSPORTS.map((x) => h('button', { class: st.kind === x.id ? 'on' : '', disabled: !!x.soon, onclick: () => { st.kind = x.id; redraw(); } }, x.label))),
        h('p', { class: 'dim small' }, TRANSPORTS.find((x) => x.id === st.kind).note)));
      box.appendChild(h('div', { class: 'field' }, h('label', {}, 'Your name (your friend hears it)'), h('input', { type: 'text', value: st.name, placeholder: 'your name', oninput: (e) => { st.name = e.target.value; } })));
      if (st.kind === 'pretend') box.appendChild(h('div', { class: 'field' }, h('label', {}, "Friend's name"), h('input', { type: 'text', value: st.friend, oninput: (e) => { st.friend = e.target.value; } })));
      box.appendChild(h('div', { class: 'field' }, h('label', {}, 'You play'),
        h('div', { class: 'seg' }, ...[['w', 'White'], ['b', 'Black'], ['random', 'Random']].map(([c, l]) => h('button', { class: st.color === c ? 'on' : '', onclick: () => { st.color = c; redraw(); } }, l)))));
      box.appendChild(h('button', { class: 'btn primary wide', onclick: () => {
        const typed = (st.name || '').trim(), friend = (st.friend || '').trim() || 'Alex';
        const name = typed && typed.toLowerCase() !== 'you' ? typed : 'your friend';
        if (typed) Store.set('playerName', typed);
        if (st.kind === 'pretend') Store.set('friendName', friend);
        this.host({ kind: st.kind, color: st.color, name, friend });
      } }, 'Create the invite'));
      return box;
    },

    joinForm(app) {
      const code = h('input', { type: 'text', value: this.joinCode, placeholder: 'ROOK-4821', autocapitalize: 'characters', class: 'code-in' });
      const name = h('input', { type: 'text', value: Store.s.playerName === 'You' ? '' : Store.s.playerName, placeholder: 'your name' });
      const go = () => {
        const c = Core.normCode(code.value);
        if (!c) return toast('That code looks wrong: a word and 4 digits, like ROOK-4821');
        const n = name.value.trim() || 'your friend';
        if (name.value.trim()) Store.set('playerName', name.value.trim());
        this.joinCode = c;
        this.join(c, n);
      };
      return h('div', {},
        h('div', { class: 'field' }, h('label', {}, 'Invite code'), code),
        h('div', { class: 'field' }, h('label', {}, 'Your name'), name),
        h('p', { class: 'dim small' }, 'No board? No problem: play on this screen. Tap a piece to lift it and a square to put it down.'),
        h('button', { class: 'btn primary wide', onclick: go }, 'Join the game'));
    },

    lobbyView(app) {
      const l = this.lobby, s = this.session;
      if (!l || !s) { this.view = 'menu'; return h('div', {}); }
      const box = h('div', { class: 'lobby' });
      if (l.role === 'guest') {
        box.appendChild(h('div', { class: 'big-code' }, l.code));
        box.appendChild(h('p', {}, 'Connecting to your friend…'));
        box.appendChild(h('p', { class: 'dim small' }, 'In this version the invite only reaches another tab of this browser. Lichess, for friends anywhere, comes next.'));
        return box;
      }
      box.appendChild(h('div', { class: 'big-code' }, l.code));
      if (l.kind === 'tabs') {
        const url = this.link(l.code);
        box.appendChild(h('div', { class: 'qr', html: CB.QR.svg(url) }));
        box.appendChild(h('div', { class: 'row wrap' },
          h('button', { class: 'btn primary', onclick: () => window.open(url, '_blank') }, 'Open the friend’s side in a new tab'),
          h('button', { class: 'btn', onclick: () => app.copy(url, 'Invite link copied') }, 'Copy link')));
        box.appendChild(h('p', { class: 'dim small' }, 'Waiting for your friend to join. Each tab is one board: move in one, watch it light up pink in the other.'));
      } else box.appendChild(h('p', {}, `Waiting for ${s.friend || 'your friend'} to pick up…`));
      return box;
    },
  };

  CB.LDR = LDR;
})();
