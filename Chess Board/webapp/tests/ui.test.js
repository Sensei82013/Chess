/* UI regression tests: the built app (dist/chessboard.html, the file that ships) runs in a
 * frame and is clicked the way a person would: on the board's squares and on buttons. After
 * every click the screen is checked against the game, so a piece that vanishes, doubles or
 * lands on the wrong square fails the run.
 *
 * Browser only: open tests/ui.html, or run `python tests/browser.py` (headless Chrome or
 * Edge; CI runs it on every push). Add a test here for every bug found by hand. */
(function () {
  const CB = globalThis.CB;
  const { test, eq, ok } = CB.T;
  if (typeof document === 'undefined' || !document.getElementById('ui-tests-page')) return;

  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  let frame = null, html = null;

  // A fresh app with its own storage: `store` is what it finds saved (null = a first visit)
  async function openApp(store = { onboarded: true, tourDone: true }) {
    if (!html) html = await (await fetch('../dist/chessboard.html?v=' + Date.now(), { cache: 'no-store' })).text();
    if (frame) { frame.remove(); frame = null; }
    for (const k of Object.keys(localStorage)) if (/^chessboard\./.test(k)) localStorage.removeItem(k);
    try { sessionStorage.clear(); } catch (e) { /* */ }
    const base = { settings: { voice: false, naturalVoice: false, engine: 'builtin' } };   // Stockfish only where a test asks
    if (store) localStorage.setItem('chessboard.app', JSON.stringify(Object.assign(base, store, { settings: Object.assign(base.settings, store.settings || {}) })));
    const errors = window.__uiErrors = [];
    // catches every error in the app from its first line on
    const probe = '<script>window.onerror=function(m,s,l){parent.__uiErrors.push(m+" (line "+l+")")};' +
      'window.addEventListener("unhandledrejection",function(e){parent.__uiErrors.push("unhandled rejection: "+(e.reason&&e.reason.message||e.reason))});' +
      'var ce=console.error;console.error=function(){parent.__uiErrors.push("console.error: "+[].map.call(arguments,String).join(" "));ce.apply(console,arguments)};<\/script>';
    frame = document.createElement('iframe');
    frame.style.cssText = 'width:1280px;height:900px;border:1px solid #333';
    frame.srcdoc = html.replace(/<head>/i, '<head>' + probe);
    const loaded = new Promise((r) => frame.addEventListener('load', r, { once: true }));
    document.body.appendChild(frame);
    await loaded;
    const w = frame.contentWindow;
    for (let i = 0; i < 200 && !(w.CB && w.CB.App && w.CB.App.table && w.CB.App.view && w.CB.App.link); i++) await wait(25);
    ok(w.CB && w.CB.App && w.CB.App.table, 'the app started');
    // the demo board powers on with the ripple half a second in: let it start, then skip it,
    // so the lights the tests look at aren't covered by it
    const v = w.CB.App.view;
    for (let i = 0; i < 60 && v.rippleAt == null; i++) await wait(25);
    ok(v.rippleAt != null, 'the demo board powers on with the ripple');
    v.rippleAt = null; v.fadeAt = null;
    const ctx = { w, d: w.document, A: w.CB.App, C: w.CB.Chess, errors };
    ctx.noErrors = (when = '') => eq(errors, [], 'errors in the app' + (when ? ' ' + when : '') + ':');
    return ctx;
  }

  // ---- doing things like a person ----
  function click(ctx, name) {
    const s = ctx.C.sqIndex(name);
    const hit = ctx.d.querySelector(`rect.hit[data-sq="${s}"]`);
    ok(hit, `square ${name} has a tap area`);
    hit.dispatchEvent(new ctx.w.MouseEvent('click', { bubbles: true }));
  }
  const visible = (e) => !!(e && e.getClientRects().length && ctx0(e).getComputedStyle(e).visibility !== 'hidden');
  const ctx0 = (e) => e.ownerDocument.defaultView;
  function button(ctx, re, root) {
    const all = [...(root || ctx.d).querySelectorAll('button')].filter((b) => visible(b) && !b.disabled);
    return all.find((b) => re.test(b.textContent.trim()));
  }
  function press(ctx, re, root) {
    const b = button(ctx, re, root);
    ok(b, `a button ${re} is on screen`);
    b.click();
    return b;
  }
  const prompt = (ctx) => (ctx.d.querySelector('#prompt') || {}).textContent || '';

  // ---- what is on screen ----
  function screen(ctx) {
    const at = {};
    for (const g of ctx.d.querySelectorAll('.piece')) {
      const s = +g.getAttribute('data-sq');
      (at[s] = at[s] || []).push({ p: g.getAttribute('data-p'), lifted: g.classList.contains('lifted'), inHand: g.classList.contains('in-hand') });
    }
    return at;
  }
  const count = (ctx) => ctx.d.querySelectorAll('.piece').length;
  // Paints one frame now (a background tab gets few animation frames), keeping one frame loop
  function paint(ctx) {
    const v = ctx.A.view;
    ctx.w.cancelAnimationFrame(v.raf);
    v.loop(ctx.w.performance.now());
  }
  function glow(ctx, name) {
    paint(ctx);
    const q = ctx.A.view.sq[ctx.C.sqIndex(name)];
    return Math.max(...q.glows.map((c) => +c.getAttribute('opacity') || 0));
  }

  // The rule every test checks after every step: the screen shows the pieces on the board
  // (table.phys) and only those, one per square, plus a piece picked up to be captured; and
  // the board matches the game except where a move is being carried out.
  function check(ctx, when) {
    const T = ctx.A.table, C = ctx.C, at = screen(ctx), name = (s) => C.sqName(+s);
    const where = when ? ` (${when})` : '';
    for (let s = 0; s < 64; s++) {
      const drawn = at[s] || [], p = T.phys[s];
      const inHand = T.removed && T.removed.sq === s && !p;
      if (p) {
        ok(drawn.length === 1 && drawn[0].p === p, `${name(s)} holds ${p} but the screen shows ${JSON.stringify(drawn)}${where}`);
      } else if (inHand) {
        ok(drawn.length === 1 && drawn[0].p === T.removed.piece && drawn[0].inHand, `${name(s)}: the piece picked up to be captured should show in hand${where}`);
      } else ok(!drawn.length, `${name(s)} is empty but the screen shows ${JSON.stringify(drawn)}${where}`);
      if (!T.pending && !T.setup && !inHand) {
        ok(T.phys[s] === T.game.pos.b[s], `${name(s)}: the game has ${T.game.pos.b[s]} but the board shows ${T.phys[s]}${where}`);
      }
    }
    ctx.noErrors(when);
  }

  async function faceToFace(ctx) {
    press(ctx, /^Face to Face/);
    await wait(50);
    eq(ctx.A.table.mode, 'face', 'Face to Face started');
    check(ctx, 'new game');
  }
  async function move(ctx, from, to) {
    click(ctx, from); check(ctx, 'lift ' + from);
    click(ctx, to); await wait(30); check(ctx, `${from}-${to}`);
  }

  // ---------------------------------------------------------------- tests

  test('UI: the app opens, setup can be skipped, every tab renders, version label', async () => {
    const ctx = await openApp(null);
    ok(/wake up your board/i.test(ctx.d.body.textContent), 'a first visit starts the setup');
    press(ctx, /^Skip setup$/);
    await wait(50);
    for (const tab of ['Learn', 'Board', 'Settings', 'Play']) {
      press(ctx, new RegExp('^' + tab + '$'), ctx.d.querySelector('#tabs'));
      await wait(50);
      const panel = ctx.d.querySelector('#tabs').parentElement;
      ok(panel.textContent.length > 200, `the ${tab} tab shows something`);
      ctx.noErrors('on the ' + tab + ' tab');
    }
    const version = (await (await fetch('../VERSION', { cache: 'no-store' })).text()).trim();
    eq(ctx.d.querySelector('#version').textContent, 'v' + version, 'the version label');
    check(ctx, 'after the tabs');
  });

  test('UI: a black piece tapped on White\'s turn stays on its square', async () => {
    const ctx = await openApp();
    await faceToFace(ctx);
    click(ctx, 'e7');
    check(ctx, 'tap e7 on White\'s turn');
    eq(screen(ctx)[ctx.C.sqIndex('e7')], [{ p: 'p', lifted: false, inHand: false }], 'e7 on screen');
    ok(/White to move/.test(prompt(ctx)), 'still White to move');
  });

  test('UI: a black piece White can take stays on screen when picked up (bug of v1.7.3)', async () => {
    const ctx = await openApp();
    await faceToFace(ctx);
    await move(ctx, 'e2', 'e4');
    await move(ctx, 'd7', 'd5');
    click(ctx, 'd5');                  // White to move: pick up the black pawn
    check(ctx, 'pick up d5');
    eq(screen(ctx)[ctx.C.sqIndex('d5')], [{ p: 'p', lifted: true, inHand: true }], 'the black pawn shows in hand on d5');
    eq(count(ctx), 32, 'nothing vanished');
    ok(/put it back/i.test(prompt(ctx)), 'the prompt says how to put it back: ' + prompt(ctx));
    click(ctx, 'd5');                  // put it back
    check(ctx, 'put d5 back');
    eq(screen(ctx)[ctx.C.sqIndex('d5')], [{ p: 'p', lifted: false, inHand: false }], 'back on d5');
    click(ctx, 'd5'); click(ctx, 'e4'); check(ctx, 'take off d5, lift e4');
    click(ctx, 'd5'); await wait(30); check(ctx, 'exd5');
    eq(screen(ctx)[ctx.C.sqIndex('d5')], [{ p: 'P', lifted: false, inHand: false }], 'the white pawn took on d5');
    eq(count(ctx), 31, 'one piece captured');
    eq(ctx.A.table.game.turn, 'b', 'Black to move');
  });

  test('UI: lift, see the targets, put down; an illegal drop loses nothing', async () => {
    const ctx = await openApp();
    await faceToFace(ctx);
    click(ctx, 'g1');
    check(ctx, 'lift g1');
    eq(screen(ctx)[ctx.C.sqIndex('g1')], [{ p: 'N', lifted: true, inHand: false }], 'the knight is lifted');
    await wait(120);
    ok(glow(ctx, 'f3') > 0.05 && glow(ctx, 'h3') > 0.05, 'f3 and h3 light up as targets');
    ok(glow(ctx, 'e4') === 0, 'e4 stays dark');
    click(ctx, 'g4');                  // not a knight move
    await wait(30);
    check(ctx, 'illegal g4');
    eq(count(ctx), 32, 'every piece is still there');
    click(ctx, 'f3'); await wait(30);
    check(ctx, 'Nf3');
    eq(screen(ctx)[ctx.C.sqIndex('f3')], [{ p: 'N', lifted: false, inHand: false }], 'knight on f3');
    eq(ctx.A.table.game.turn, 'b', 'Black to move');
  });

  test('UI: 400 random taps never lose or double a piece', async () => {
    const ctx = await openApp();
    await faceToFace(ctx);
    let seed = 7;
    const rnd = (n) => { seed = (Math.imul(seed, 1103515245) + 12345) & 0x7fffffff; return (seed >>> 8) % n; };
    const T = ctx.A.table, C = ctx.C;
    for (let i = 0; i < 400; i++) {
      if (T.game.over()) { press(ctx, /^(New game|Rematch|Play again)$/i); await wait(30); continue; }
      let s;
      const r = rnd(10);
      if (r < 4 && T.held != null) {             // usually somewhere the lifted piece can go
        const to = T.game.moves().filter((m) => m.from === T.held).map((m) => m.to);
        s = to.length ? to[rnd(to.length)] : rnd(64);
      } else if (r < 7) {                         // a square with a piece on it
        const full = []; for (let k = 0; k < 64; k++) if (T.phys[k]) full.push(k);
        s = full[rnd(full.length)];
      } else s = rnd(64);                         // anywhere
      click(ctx, C.sqName(s));
      if (i % 25 === 0) await wait(5);
      check(ctx, `tap ${i}: ${C.sqName(s)}`);
    }
    ok(T.game.history.length > 5, 'the taps also played some moves: ' + T.game.history.length);
  }, { slow: true });

  test('UI: Bot Lover: pick a colour, move, the bot answers on the board', async () => {
    const ctx = await openApp({ settings: { botLevel: 1 } });
    press(ctx, /^Bot Lover/);
    await wait(30);
    ok(!button(ctx, /^Start/), 'no Start before a colour is picked');
    press(ctx, /^White$/);
    await wait(30);
    press(ctx, /^Start/);
    await wait(50);
    eq(ctx.A.table.mode, 'bot', 'a bot game');
    await move(ctx, 'e2', 'e4');
    const T = ctx.A.table;
    for (let i = 0; i < 100 && !T.pending && T.game.turn !== 'w'; i++) await wait(50);
    ok(T.pending || T.game.turn === 'w', 'the bot moved within 5 s');
    if (T.pending) {
      const m = T.pending.move, C = ctx.C;
      check(ctx, 'bot move shown');
      await wait(150);
      ok(glow(ctx, C.sqName(m.from)) > 0 || glow(ctx, C.sqName(m.to)) > 0, 'the bot\'s move lights up');
      if (m.capture) click(ctx, C.sqName(m.to));
      click(ctx, C.sqName(m.from)); click(ctx, C.sqName(m.to)); await wait(50);
      check(ctx, 'bot move carried out');
    }
    eq(T.game.turn, 'w', 'White to move again');
  });

  // The real engine, downloaded from unpkg like the app does. With no internet the
  // test checks that the built-in engine takes over instead (CI has internet).
  test('UI: Stockfish plays Bot Lover, gives the hint and scores Claude\'s candidates', async () => {
    const ctx = await openApp({ settings: { engine: 'stockfish', botLevel: 10 } });
    const F = ctx.w.CB.Fish, B = ctx.w.CB.Brain, C = ctx.C, E = ctx.w.CB.Engine, T = ctx.A.table;
    press(ctx, /^Bot Lover/);
    await wait(30);
    ok(button(ctx, /^Stockfish$/), 'the opponent button names Stockfish');
    ok(/Full Stockfish/.test(ctx.d.body.textContent), 'level 10 is offered');
    for (let i = 0; i < 900 && (F.status === 'off' || F.status === 'loading'); i++) await wait(50);   // loads on this screen, up to 45 s
    const offline = F.status === 'failed' && /download|internet|unpkg/.test(F.error);
    if (!offline) eq(F.status, 'ready', 'Stockfish loaded (' + F.error + ')');
    // say which way it went: browser.py prints NOTE lines, so CI's log shows it
    const out = document.getElementById('out');
    if (out) out.appendChild(document.createTextNode(offline ? `NOTE Stockfish unreachable (${F.error}): only the fallback was checked\n` : `NOTE Stockfish ${F.VERSION} downloaded and running\n`));
    press(ctx, /^Black$/);
    await wait(30);
    press(ctx, /^Start/);
    await wait(50);
    eq(T.mode, 'bot', 'a bot game');
    ok(offline ? /^Bot/.test(ctx.A.oppLabel) : /^Stockfish · Full Stockfish/.test(ctx.A.oppLabel), 'the label says who plays: ' + ctx.A.oppLabel);
    for (let i = 0; i < 200 && !T.pending; i++) await wait(50);
    ok(T.pending, 'White\'s first move came within 10 s');
    let m = T.pending.move;
    check(ctx, 'the engine\'s move shown');
    click(ctx, C.sqName(m.from)); click(ctx, C.sqName(m.to)); await wait(50);
    check(ctx, 'its move carried out');
    eq(T.game.turn, 'b', 'Black to move');
    press(ctx, /^Hint$/);
    for (let i = 0; i < 100 && !T.hint; i++) await wait(50);
    ok(T.hint && C.legalMoves(T.game.pos).some((x) => C.uci(x) === C.uci(T.hint)), 'a legal hint within 5 s');
    if (!offline) {
      eq(F.status, 'ready', 'still running');
      const mate = C.parseFEN('r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4');
      eq(C.san(mate, await B.pick(mate, 10)), 'Qxf7#', 'level 10 mates');
      eq(C.san(mate, await B.pick(mate, 6)), 'Qxf7#', 'level 6 (a little noise) still sees mate in one');
      const cands = await B.candidates(mate, 3);
      ok(cands && cands.length >= 6, 'six candidates for Claude');
      eq(cands[0].san, 'Qxf7#', 'mate first');
      ok(cands[0].score > E.MATE - 10, 'scored as a mate: ' + cands[0].score);
      eq(cands.filter((c) => c.enginePick).length, 1, 'one engine pick');
      const start = C.parseFEN(C.START), legal = new Set(C.legalMoves(start).map(C.uci));
      for (const lv of [1, 3, 5, 8]) ok(legal.has(C.uci(await B.pick(start, lv))), 'level ' + lv + ' plays a legal move');
      const free = C.parseFEN('4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1');
      eq(C.san(free, await B.pick(free, 5)), 'Rxd5', 'level 5 takes a free queen');
    }
    ctx.noErrors('playing with Stockfish');
  });

  test('UI: the setup walks through on the demo board; the Wi-Fi password has an eye button', async () => {
    const ctx = await openApp(null);
    press(ctx, /^Just looking/);
    let sawWifi = false;
    for (let step = 0; step < 20; step++) {
      await wait(80);
      ctx.noErrors('in the setup, step ' + step);
      const pass = [...ctx.d.querySelectorAll('.secret input')].find(visible);
      if (pass && /home Wi-Fi/i.test(ctx.d.body.textContent) && !sawWifi) {
        sawWifi = true;
        const eye = pass.parentElement.querySelector('.eye');
        eq(pass.type, 'password', 'the password starts hidden');
        eye.click(); eq(pass.type, 'text', 'the eye shows it');
        eq(eye.getAttribute('aria-label'), 'Hide password', 'and offers to hide it');
        eye.click(); eq(pass.type, 'password', 'and hides it again');
      }
      const next = button(ctx, /^(Demo: pretend I joined|I saw the lights|Next step|Next|Skip for now|Start playing|Done|Finish|I'll figure it out)$/);
      if (!next) break;
      next.click();
    }
    ok(sawWifi, 'the setup reached the Wi-Fi step');
    ok(!ctx.d.querySelector('.onboard, .setup-panel') || !visible(ctx.d.querySelector('.onboard, .setup-panel')), 'the setup closed at the end');
    check(ctx, 'after the setup');
  });

  // asked for on 2026-12-25: "make sure LEDs and voice tells you where to set up pieces for
  // tutoring ... and also to make sure it repeats instructions after 20 seconds"
  test('UI: a lesson says and lights one piece at a time, repeats it, and starts when all are placed', async () => {
    const ctx = await openApp();
    const said = [], T = ctx.w.CB.Tutor._, t = ctx.A.table;
    eq(T.REPEAT_MS, 20000, 'the instruction comes again after 20 seconds');
    T.REPEAT_MS = 400; T.SETTLE_MS = 60;
    const speak = ctx.A.speakLine;
    ctx.A.speakLine = function (line, p) { said.push(line); return speak.call(this, line, p); };
    press(ctx, /^Learn$/); await wait(50);
    ctx.d.querySelector('.node').click();
    await wait(80);
    ok(t.setup && t.setup.guide, 'the puzzle is being set up');
    // from the full board the lesson starts on: one instruction for all the spare pieces
    const clear = 'Take the pieces off the red squares.';
    for (let i = 0; i < 40 && said[said.length - 1] !== clear; i++) await wait(50);
    eq(said[said.length - 1], clear, 'the spare pieces come off in one go');
    for (let n; (n = t.setupStep()).all;) { t.phys[n.sq] = null; t.changed(); await wait(60); }
    eq(said.filter((x) => x === clear).length, 1, 'not said again while pieces are coming off');
    t.phys = new Array(64).fill(null); t.changed(); await wait(80);     // an empty board
    const want = () => T.stepText(t.setupStep());
    let first = want();
    ok(/^(Black|White) king to [a-h][1-8]\.$/.test(first), 'kings first: ' + first);
    for (let i = 0; i < 20 && said[said.length - 1] !== first; i++) await wait(50);
    eq(said[said.length - 1], first, 'it is said');
    ok(ctx.d.querySelector('#setup-step').textContent.includes(first), 'and shown');
    ok(prompt(ctx).includes(first), 'under the board too');
    const n = said.length;
    await wait(1000);
    ok(said.length >= n + 2 && said.slice(n).every((x) => x === first), 'repeated while nothing happens: ' + JSON.stringify(said.slice(n)));
    // the step's square is brighter than one that comes later
    const st = t.setupStep(), later = t.setup.target.findIndex((p, s) => p && !t.phys[s] && s !== st.sq);
    let hi = 0, lo = 0;
    for (let i = 0; i < 8; i++) { hi = Math.max(hi, glow(ctx, ctx.C.sqName(st.sq))); lo = Math.max(lo, glow(ctx, ctx.C.sqName(later))); await wait(60); }
    ok(hi > lo * 2 && lo > 0, `the square to fill is the bright one (${hi.toFixed(2)} against ${lo.toFixed(2)})`);
    // do what it says until everything is placed
    T.REPEAT_MS = 20000;
    let steps = 0;
    while (t.setup && steps < 40) {
      const text = want(), sq = ctx.C.sqName(t.setupStep().sq);
      for (let i = 0; i < 40 && said[said.length - 1] !== text; i++) await wait(20);
      eq(said[said.length - 1], text, 'step ' + (steps + 1) + ' is said');
      click(ctx, sq); await wait(20); check(ctx, 'after ' + text); steps++;
    }
    ok(!t.setup && T.p.phase === 'play', 'then the puzzle starts');
    eq(ctx.d.querySelector('#setup-step'), null, 'and the step is gone');
    const m = said.length; T.REPEAT_MS = 100; await wait(400);
    ok(!said.slice(m).some((x) => / to [a-h][1-8]\.$/.test(x) && /^(Black|White)/.test(x)), 'no more set-up instructions');
    press(ctx, /^Leave$/); await wait(50);
    ctx.noErrors('in the lesson');
  });
  test('UI: leaving a lesson stops the set-up voice', async () => {
    const ctx = await openApp();
    const said = [], T = ctx.w.CB.Tutor._;
    T.REPEAT_MS = 100;
    ctx.A.speakLine = (line) => { said.push(line); return Promise.resolve(); };
    press(ctx, /^Learn$/); await wait(50);
    ctx.d.querySelector('.node').click(); await wait(300);
    ctx.A.table.phys = new Array(64).fill(null); ctx.A.table.changed(); await wait(300);
    ok(said.length > 2, 'it was talking');
    press(ctx, /^Leave$/); await wait(20);
    const n = said.length; await wait(500);
    eq(said.length, n, 'silence after leaving');
    ctx.noErrors('after leaving');
  });

  // ---- a real board, played by hand ----
  // Behaves like the firmware (game.c, console.c): waits for a position, follows legal moves,
  // take-backs and the piece in the air. `put` is the hand: it sets what stands on the squares.
  function fakeBoard(C, tiles = ['A1-D4', 'E1-H4', 'A5-D8', 'E5-H8']) {
    const place = (pos) => C.toFEN(pos).split(' ')[0];
    const b = { kind: 'real', name: 'CHESSBOARD', last: null, log: [], seen: new Array(64).fill(null), pos: C.parseFEN(C.START), past: [], phase: 0, guide: '', hint: [-1, -1] };
    const same = (pos) => place(pos) === place(Object.assign({}, pos, { b: b.seen }));
    b.put = (pieces) => {
      b.seen = Array.isArray(pieces) ? pieces.slice() : b.seen.map((p, i) => (C.sqName(i) in pieces ? pieces[C.sqName(i)] : p));
      if (same(b.pos)) { b.phase = 1; return; }
      if (b.phase !== 1) return;
      const m = C.legalMoves(b.pos).find((x) => same(C.play(b.pos, x)));
      if (m) { b.past.push(b.pos); b.pos = C.play(b.pos, m); b.hint = [-1, -1]; } else if (b.past.length && same(b.past[b.past.length - 1])) b.pos = b.past.pop();
    };
    b.cmd = async (line) => {
      await wait(5);
      b.log.push(line);
      const [c, ...a] = line.split(' ');
      if (c === 'fen' || c === 'new') { b.pos = C.parseFEN(c === 'new' ? C.START : a.join(' ')); b.past = []; b.phase = 0; b.guide = ''; b.hint = [-1, -1]; b.put(b.seen); }
      if (c === 'guide') { if (b.phase) return 'nothing is being set up'; b.guide = a.join(' '); }
      if (c === 'hint') { if (b.phase !== 1) return 'use: hint'; const m = C.legalMoves(b.pos).find((x) => C.uci(x) === a[0]); if (m) b.hint = [m.from, m.to]; }
      return '';
    };
    b.state = async () => {
      await wait(5);
      const diff = b.pos.b.map((p, i) => (p !== b.seen[i] ? i : -1)).filter((i) => i >= 0);
      const lifted = b.phase === 1 && diff.length === 1 && !b.seen[diff[0]] && C.colorOf(b.pos.b[diff[0]]) === b.pos.turn ? diff[0] : -1;
      const wrong = diff.filter((i) => b.seen[i]).reduce((v, i) => v | (1n << BigInt(i)), 0n).toString(16).padStart(16, '0');
      return b.last = { fw: 'fake', app: '', ap: 'CHESSBOARD', phase: b.phase, fen: C.toFEN(b.pos), lifted, wrong, hint: b.hint, pieces: 32,
        tiles: ['A1-D4', 'E1-H4', 'A5-D8', 'E5-H8'].map((name) => ({ name, present: tiles.includes(name) ? 1 : 0 })),
        sq: b.seen.map((p) => ({ p: p || '', uid: p ? 'AA' : '' })) };
    };
    return b;
  }
  const until = async (what, fn, more = () => '') => { for (let i = 0; i < 120; i++) { if (fn()) return; await wait(50); } ok(false, 'waited 6 s for: ' + what + ' ' + more()); };
  async function openWithBoard(tiles) {
    const ctx = await openApp(), board = fakeBoard(ctx.C, tiles);
    await board.state();                                   // as Link.detect does
    ctx.A.link = board; ctx.A.followBoard();
    ctx.close = () => { ctx.w.CB.Mirror.stop(); clearInterval(ctx.A.pollTimer); };
    return { ctx, board };
  }

  // found by running a lesson on the real board, 2026-12-26: the app never followed the board's
  // pieces outside the first set-up, because nothing started mirror.js
  test('UI: a whole lesson puzzle on a real board: set up by the lights, a wrong move, back, the mate', async () => {
    const { ctx, board } = await openWithBoard();
    const { C, A } = ctx, T = ctx.w.CB.Tutor._, t = A.table, said = [];
    T.SETTLE_MS = 100;
    A.speakLine = (line) => { said.push(line); return Promise.resolve(); };
    // pieces standing about: one of them is a king the puzzle needs, elsewhere
    const { fen } = ctx.w.CB.Lessons.all()[0].puzzles[0], want = C.parseFEN(fen).b;
    const free = want.map((p, i) => (p ? -1 : i)).filter((i) => i >= 0);
    board.put({ [C.sqName(free[3])]: 'K', [C.sqName(free[9])]: 'n' });
    press(ctx, /^Learn$/); await wait(600);
    ctx.d.querySelector('.node').click();
    await until('the board has the position', () => C.toFEN(board.pos).split(' ')[0] === fen.split(' ')[0]);
    for (let i = 0; t.setup && i < 20; i++) {
      if (!i) eq(t.setupStep().all, undefined, 'the first step goes by what is on the board, not the full set on the screen');
      await until('the app shows the board', () => t.phys.every((p, s) => p === board.seen[s]));
      const st = t.setupStep(), text = T.stepText(st);
      await until('it says "' + text + '"', () => said.includes(text));
      await until('the board lights the step', () => board.guide === (st.from == null ? '' : C.sqName(st.from) + ' ') + C.sqName(st.sq), () => JSON.stringify([st, board.guide, board.phase, board.log.slice(-6)]));
      if (st.off) board.put({ [C.sqName(st.sq)]: null });
      else { if (st.from != null) board.put({ [C.sqName(st.from)]: null }); board.put({ [C.sqName(st.sq)]: st.piece }); }
      await wait(20);
      await until('the step counts', () => !t.setup || T.stepText(t.setupStep()) !== text);
    }
    ok(said.some((x) => /^White king from /.test(x)), 'the king on the board is moved: ' + JSON.stringify(said));
    await until('the puzzle starts on the board too', () => T.p.phase === 'play' && board.phase === 1 && C.toFEN(board.pos) === fen);
    const L = ctx.w.CB.Lessons, bad = C.legalMoves(t.game.pos).find((m) => !m.capture && L.judge(t.game.pos, m, 1) === 'wrong');
    const before = board.seen.slice();
    board.put({ [C.sqName(bad.from)]: null });
    await until('the lifted piece shows', () => t.held === bad.from);
    board.put(C.play(board.pos, bad).b);
    await until('the wrong move is seen', () => T.p.misses === 1);
    await until('and taken back on the screen', () => T.p.phase === 'play' && t.game.history.length === 0);
    board.put(before);
    await wait(700);
    eq([T.p.misses, T.p.phase], [1, 'play'], 'putting it back is not a move');
    board.put(C.play(board.pos, ctx.w.CB.Engine.findMate(board.pos, 1)).b);
    await until('the mate on the board solves it', () => T.p.phase === 'solved');
    ctx.noErrors('in a lesson on a real board');
    ctx.close();
  });
  test('UI: one tile plugged in: a lesson asks only for the pieces on that tile', async () => {
    const { ctx, board } = await openWithBoard(['A1-D4']);
    const { C, A } = ctx, t = A.table, T = ctx.w.CB.Tutor._;
    press(ctx, /^Learn$/); await wait(50);
    ctx.d.querySelector('.node').click();
    await wait(1200);
    const mine = C.parseFEN(ctx.w.CB.Lessons.all()[0].puzzles[0].fen).b.map((p, i) => (p && (i & 7) < 4 && i < 32 ? i : -1)).filter((i) => i >= 0);
    if (mine.length) {
      eq(t.setupMissing(), mine.length, 'only the squares of the tile that is there');
      ok(/plugged in/.test(ctx.d.querySelector('#tutor-status').textContent), 'and it says so');
      board.put(Object.fromEntries(mine.map((i) => [C.sqName(i), t.setup.target[i]])));
    }
    await until('the puzzle starts', () => T.p.phase === 'play');
    ctx.noErrors('with one tile');
    ctx.close();
  });
  test('UI: with a real board connected, pieces can still be moved by tapping the screen', async () => {
    const { ctx, board } = await openWithBoard();
    const { A } = ctx, t = A.table;
    let wrongs = 0; t.on('wrong', () => { wrongs++; });
    board.put({ a4: 'q', b2: 'k' });                       // tags lying about, no game on the board
    press(ctx, /^Play$/); await wait(50);
    A.startGame('face');
    await wait(700);
    click(ctx, 'e2'); await wait(1300);
    eq(t.held, ctx.C.sqIndex('e2'), 'a piece lifted on the screen stays lifted');
    click(ctx, 'e4'); await wait(700);
    eq(t.game.history.length, 1, 'and the move counts');
    eq(wrongs, 0, 'pieces lying about before the game are not wrong moves');
    ctx.noErrors('tapping with a board connected');
    ctx.close();
  });
  test('UI: Bot Lover on a real board: the bot opens, its move is lit once the pieces stand, both sides are followed', async () => {
    const { ctx, board } = await openWithBoard();
    const { A, C } = ctx, t = A.table;
    A.startGame('bot', { brain: 'engine', level: 1, color: 'b' });
    await until('the bot has moved', () => t.pending);
    await wait(700);
    eq(t.game.history.length, 1, 'its move waits to be made on the board');
    board.put(C.parseFEN(C.START).b);
    await until('the board lights it', () => board.hint[0] === t.pending.move.from && board.hint[1] === t.pending.move.to);
    board.put(C.play(board.pos, t.pending.move).b);
    await until('the bot\'s move is made', () => !t.pending);
    const mine = C.legalMoves(board.pos).find((m) => m.piece === 'p');
    board.put(C.play(board.pos, mine).b);
    await until('my move on the board counts, and the bot answers', () => t.game.history.length === 3);
    ctx.noErrors('in Bot Lover on a real board');
    ctx.close();
  });

  // found by hand in v1.7.5: in Settings the API key's eye sat in a 160 px tall box under the field
  test('UI: every eye button sits inside its field (Settings, Board tab)', async () => {
    const ctx = await openApp();
    const fits = (where) => {
      const boxes = [...ctx.d.querySelectorAll('.secret')].filter(visible);
      ok(boxes.length, 'a hidden field with an eye in ' + where);
      for (const b of boxes) {
        const inp = b.querySelector('input').getBoundingClientRect(), eye = b.querySelector('.eye').getBoundingClientRect(), box = b.getBoundingClientRect();
        ok(Math.abs(box.height - inp.height) <= 2, `${where}: the box is as tall as its field (${box.height.toFixed(0)} vs ${inp.height.toFixed(0)} px)`);
        ok(eye.top >= inp.top - 1 && eye.bottom <= inp.bottom + 1 && eye.right <= inp.right + 1 && eye.left >= inp.left, `${where}: the eye is inside the field`);
      }
    };
    press(ctx, /^Settings$/); await wait(50); fits('Settings');
    press(ctx, /^Board$/); await wait(50); fits('the Board tab');
    ctx.noErrors('looking at the password fields');
  });

  test('UI: voices: tapping a voice picks it, and so does its play button', async () => {
    const ctx = await openApp();
    press(ctx, /^Settings$/, ctx.d.querySelector('#tabs'));
    await wait(50);
    const rows = [...ctx.d.querySelectorAll('.persona')].filter(visible);
    ok(rows.length >= 5, 'the voices are listed');
    rows[1].querySelector('.p-text').click(); await wait(30);
    let on = [...ctx.d.querySelectorAll('.persona.on')].filter(visible);
    eq(on.length, 1, 'one voice picked');
    eq(on[0].querySelector('.p-name').textContent, rows[1].querySelector('.p-name').textContent, 'tapping its name picks it');
    const third = [...ctx.d.querySelectorAll('.persona')].filter(visible)[2];
    third.querySelector('button').click(); await wait(30);
    on = [...ctx.d.querySelectorAll('.persona.on')].filter(visible);
    eq(on.length, 1, 'still one voice picked');
    eq(on[0].querySelector('.p-name').textContent, third.querySelector('.p-name').textContent, 'its play button picks it');
    ctx.noErrors('picking voices');
  });

  // the sliders and test words of Settings, Board speaker
  const speaker = async (ctx) => {
    press(ctx, /^Settings$/, ctx.d.querySelector('#tabs'));
    await until('the speaker section is filled', () => ctx.d.querySelector('#speaker-voice'));
    return ctx.d.querySelector('#speaker-tune');
  };
  const slide = (ctx, box, label, value) => {
    const i = box.querySelector(`input[aria-label="${label}"]`);
    ok(i && !i.disabled, `the ${label} slider can be moved`);
    i.value = value;
    i.dispatchEvent(new ctx.w.Event('input', { bubbles: true }));
    i.dispatchEvent(new ctx.w.Event('change', { bubbles: true }));
  };

  test('UI: board speaker on a real board: the sliders set it, the test words play on it', async () => {
    const { ctx, board } = await openWithBoard();
    const heard = [], state = board.state, sound = { volume: 80, eq: [400, 0, -2, 0, 4, 0, 7500], eqOn: 1, voicePack: 1 };
    board.state = async () => (board.last = Object.assign(await state(), sound, { eq: sound.eq.slice() }));
    board.say = async (voice, text) => { heard.push([voice, text]); return !/zzz/.test(text); };
    let box = await speaker(ctx);
    const sent = () => board.log.filter((l) => /^(eq|volume) /.test(l));
    eq(box.querySelectorAll('input[type=range]').length, 8, 'volume and seven equaliser sliders');
    slide(ctx, box, '3.9 kHz', 8); await wait(50);
    slide(ctx, box, 'Volume', 55); await wait(50);
    eq(sent(), ['eq 400 0 -2 0 8 0 7500', 'volume 55'], 'the board is told');
    press(ctx, /^Compare with the one before$/, box); await wait(80);
    eq(sent()[2], 'eq 400 0 -2 0 4 0 7500', 'compare goes back to the sound before');
    eq(heard.length, 1, 'and plays it');
    press(ctx, /^Bright$/, box); await wait(50);
    eq(sent()[3], 'eq 400 0 -2 0 10 3 8000', 'a preset sets all seven');
    eq(box.querySelector('input[aria-label="Treble cut"]').nextSibling.textContent, 'off', 'no treble cut reads as off');
    // another voice, and words of one's own
    const sel = box.querySelector('#speaker-voice'); sel.value = 'zen';
    sel.dispatchEvent(new ctx.w.Event('change', { bubbles: true })); await wait(50);
    const words = box.querySelector('#speaker-words'); words.value = 'Bishop to c6';
    words.dispatchEvent(new ctx.w.Event('input', { bubbles: true }));
    heard.length = 0;
    press(ctx, /^Play on the board$/, box); await wait(50);
    press(ctx, /^Castling$/, box); await wait(50);
    eq(heard, [['zen', 'Bishop to c6'], ['zen', 'Castles kingside']], 'the chosen voice says them');
    ok(!board.log.some((l) => /^voice /.test(l)), 'trying a voice leaves the board\'s own');
    eq(ctx.w.CB.Store.s.persona, ctx.A.persona().id, 'and the game\'s');
    ctx.noErrors('tuning the board speaker');
    ctx.close();
  });

  test('UI: board speaker: an older firmware, or voices with their tone built in', async () => {
    const { ctx, board } = await openWithBoard();
    const state = board.state;
    let extra = {};
    board.state = async () => (board.last = Object.assign(await state(), extra));
    board.say = async () => true;
    let box = await speaker(ctx);
    ok(/Update the board/.test(box.textContent), 'an old firmware asks for the update');
    eq(box.querySelectorAll('input[type=range]').length, 0, 'and shows no sliders it cannot work');
    ok(button(ctx, /^Play on the board$/, box), 'the voices can still be tried');
    extra = { volume: 80, eq: [400, 0, -2, 0, 4, 0, 7500], eqOn: 0, voicePack: 1 };
    ctx.A.render(); await until('it reads again', () => /tone built in/.test(ctx.d.querySelector('#speaker-tune').textContent));
    box = ctx.d.querySelector('#speaker-tune');
    ok(box.querySelector('input[aria-label="3.9 kHz"]').disabled, 'the equaliser is greyed out');
    ok(!box.querySelector('input[aria-label="Volume"]').disabled, 'the volume still works');
    ctx.noErrors('with an older board');
    ctx.close();
  });

  test('UI: board speaker on the demo board: the settings stick, Play speaks here', async () => {
    const ctx = await openApp(), said = [];
    ctx.A.speakLine = (line, p) => { said.push([line, p.id]); return Promise.resolve(); };
    const box = await speaker(ctx);
    ok(/Demo board/.test(box.textContent), 'it says what a demo can do');
    slide(ctx, box, 'Bass cut', 250); await wait(400);
    eq(ctx.A.link.eq[0], 250, 'the demo board keeps it');
    press(ctx, /^Play$/, box); await wait(50);
    eq(said, [['Knight takes g4, check', ctx.A.persona().id]], 'spoken by this device');
    ctx.noErrors('on the demo board');
  });

  test('UI: after the light check the lights fade in from dark', async () => {
    const ctx = await openApp();
    await faceToFace(ctx);
    click(ctx, 'g1');                  // f3 and h3 breathe as targets
    await wait(100);
    ctx.A.ledShow('walk');
    await wait(ctx.w.CB.Sweep.MS + 60);
    const early = glow(ctx, 'f3');
    await wait(1100);
    const later = glow(ctx, 'f3');
    ok(early < 0.15, 'just after the sweep the targets are dark or dim: ' + early.toFixed(2));
    ok(later > early + 0.1, 'a second later they are bright: ' + later.toFixed(2));
    check(ctx, 'after the light check');
  });
})();
