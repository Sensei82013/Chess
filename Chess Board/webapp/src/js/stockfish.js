/* Stockfish as the chess engine: it picks the bot's and the pretend friend's moves,
 * Claude's candidate moves and the hints. The build is Stockfish 19 "lite,
 * single-threaded" in WebAssembly (stockfish.js by Nathan Rugg, GPL-3.0): a 28 KB
 * loader and a 1.8 MB engine, fetched from unpkg the first time and kept by the
 * browser's cache after that. Single-threaded because the board serves this app over
 * plain http, where the multi-threaded builds can't run (no SharedArrayBuffer).
 *
 * The app talks to it over UCI in a Web Worker and never links its code, and the
 * built-in engine (engine.js) plays whenever Stockfish can't: no internet (the
 * board's own network), a hosted copy that blocks downloads, a browser without
 * WebAssembly workers, or an engine that stops answering. Tutoring keeps the
 * built-in engine, whose mate prover is exact. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};
  const C = CB.Chess, E = CB.Engine;

  const VERSION = '19.0.2';
  const BASE = `https://unpkg.com/stockfish@${VERSION}/bin/`;
  const JS_URL = BASE + 'stockfish-19-lite-single.js';
  const WASM_URL = BASE + 'stockfish-19-lite-single.wasm';
  const NAME = 'Stockfish 19';
  const SIZE = '1.9 MB';
  const SOURCE = 'https://github.com/official-stockfish/Stockfish';
  const PORT = 'https://github.com/nmrugg/stockfish.js';
  const RETRY_MS = 60000;   // after a failed load, try again on the next use after this long

  // ---- UCI output ----
  // One "info ... pv ..." line -> { multipv, depth, uci, pv, score }, the score for
  // the side to move in the built-in engine's units (centipawns; a mate in n moves is
  // MATE - (2n - 1), being mated in n is -(MATE - 2n)), so both engines' numbers mean
  // the same thing to the rest of the app. Bound-only lines (lowerbound/upperbound)
  // are left out: they are a search's guesses, not its result.
  function parseInfo(line) {
    if (typeof line !== 'string' || !line.startsWith('info ') || line.indexOf(' pv ') < 0) return null;
    if (/ (lowerbound|upperbound)( |$)/.test(line)) return null;
    const num = (re) => { const m = line.match(re); return m ? +m[1] : null; };
    const mate = num(/ score mate (-?\d+)/), cp = num(/ score cp (-?\d+)/);
    let score;
    if (mate !== null) score = mate > 0 ? E.MATE - (2 * mate - 1) : -(E.MATE + 2 * mate);
    else if (cp !== null) score = cp;
    else return null;
    const pv = line.slice(line.indexOf(' pv ') + 4).trim().split(/\s+/);
    return { multipv: num(/ multipv (\d+)/) || 1, depth: num(/ depth (\d+)/) || 0, uci: pv[0], pv, score };
  }
  const parseBest = (line) => { const m = /^bestmove (\S+)/.exec(line || ''); return m && m[1] !== '(none)' ? m[1] : null; };

  // ---- the engine in a worker ----
  const Fish = {
    NAME, VERSION, SIZE, SOURCE, PORT, JS_URL, WASM_URL,
    status: 'off',      // off | loading | ready | failed
    error: '',
    failedAt: 0,
    worker: null,
    waiter: null,
    queue: Promise.resolve(),
    loading: null,
    listeners: new Set(),

    on(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); },
    emit() { for (const fn of [...this.listeners]) { try { fn(this); } catch (e) { /* a listener's problem */ } } },
    supported() {
      return typeof Worker !== 'undefined' && typeof WebAssembly === 'object' && typeof fetch === 'function' &&
        typeof Blob !== 'undefined' && typeof URL !== 'undefined' && typeof URL.createObjectURL === 'function';
    },
    usable() { return this.status === 'ready' || (this.status !== 'failed' || Date.now() - this.failedAt > RETRY_MS); },

    // Resolves true once the engine answers, false if it can't run here.
    load(timeout = 25000) {
      if (this.status === 'ready') return Promise.resolve(true);
      if (this.loading) return this.loading;
      if (!this.supported()) { this.fail('this browser can’t run it'); return Promise.resolve(false); }
      if (this.status === 'failed' && Date.now() - this.failedAt < RETRY_MS) return Promise.resolve(false);
      this.status = 'loading'; this.error = ''; this.emit();
      this.loading = (async () => {
        try {
          // A worker can't start from another site's address, so the loader comes
          // over fetch and runs from a blob; the part after # tells it where the
          // engine (.wasm) is.
          const ctl = typeof AbortController !== 'undefined' ? new AbortController() : null;
          const timer = setTimeout(() => ctl && ctl.abort(), timeout);
          let src;
          try {
            const res = await fetch(JS_URL, ctl ? { signal: ctl.signal } : {});
            if (!res.ok) throw new Error('the download failed (' + res.status + ')');
            src = await res.text();
          } finally { clearTimeout(timer); }
          const url = URL.createObjectURL(new Blob([src], { type: 'text/javascript' }));
          const w = new Worker(url + '#' + encodeURIComponent(WASM_URL));
          this.worker = w;
          w.onmessage = (e) => { if (this.waiter) this.waiter(String(e.data)); };
          w.onerror = (e) => { if (e && e.preventDefault) e.preventDefault(); this.crash(e && e.message ? e.message : 'it stopped'); };
          await this.ask('uci', /^uciok/, timeout);    // the engine downloads during this
          this.post('setoption name Hash value 16');
          await this.ask('isready', /^readyok/, 10000);
          this.status = 'ready'; this.emit();
          return true;
        } catch (err) {
          this.fail(err && err.name === 'AbortError' ? 'no answer from unpkg.com (no internet?)' : reason(err));
          return false;
        } finally { this.loading = null; }
      })();
      return this.loading;
    },
    fail(why) {
      if (this.worker) { try { this.worker.terminate(); } catch (e) { /* gone already */ } }
      this.worker = null; this.waiter = null;
      this.status = 'failed'; this.error = why || 'it stopped'; this.failedAt = Date.now();
      this.emit();
    },
    crash(why) { const w = this.waiter; this.fail(why); if (w) w(null); },

    post(cmd) { this.worker.postMessage(cmd); },
    // Send a command and wait for the first line matching `done`; every line goes to onLine.
    ask(cmd, done, ms, onLine) {
      return new Promise((resolve, reject) => {
        if (!this.worker) return reject(new Error(this.error || 'not running'));
        const t = setTimeout(() => { this.waiter = null; reject(new Error('it stopped answering')); }, ms);
        this.waiter = (line) => {
          if (line === null) { clearTimeout(t); return reject(new Error(this.error)); }
          if (onLine) onLine(line);
          if (done.test(line)) { clearTimeout(t); this.waiter = null; resolve(line); }
        };
        this.post(cmd);
      });
    },
    // One job at a time: UCI is a conversation, and two searches must not overlap.
    run(job) {
      const next = this.queue.then(job, job);
      this.queue = next.catch(() => {});
      return next;
    },

    // Search a position. elo: play like that rating (Stockfish's own UCI_Elo, 1320-3190).
    // Resolves { best, lines: [{ uci, score, depth, pv }] best first }.
    search(fen, { multipv = 1, depth = 0, movetime = 0, elo = 0 } = {}) {
      return this.run(async () => {
        if (this.status !== 'ready' && !(await this.load())) throw new Error(this.error);
        this.post('setoption name MultiPV value ' + Math.max(1, Math.min(250, multipv | 0)));
        this.post('setoption name UCI_LimitStrength value ' + (elo ? 'true' : 'false'));
        if (elo) this.post('setoption name UCI_Elo value ' + Math.max(1320, Math.min(3190, Math.round(elo))));
        await this.ask('isready', /^readyok/, 10000);
        this.post('position fen ' + fen);
        const lines = {};
        const go = 'go' + (depth ? ' depth ' + depth : '') + (movetime ? ' movetime ' + movetime : '') + (!depth && !movetime ? ' depth 12' : '');
        const done = await this.ask(go, /^bestmove/, (movetime || 0) + 20000, (line) => {
          const x = parseInfo(line);
          if (x && (!lines[x.multipv] || x.depth >= lines[x.multipv].depth)) lines[x.multipv] = x;
        });
        const list = Object.values(lines).sort((a, b) => a.multipv - b.multipv);
        return { best: parseBest(done) || (list[0] && list[0].uci) || null, lines: list };
      }).catch((err) => {
        // an engine that stopped answering is put down; a later use loads a fresh one
        if (/stopped|crash|not running/.test(String(err && err.message))) this.fail(reason(err));
        throw err;
      });
    },
    newGame() {
      if (this.status !== 'ready') return Promise.resolve();
      return this.run(async () => { this.post('ucinewgame'); await this.ask('isready', /^readyok/, 10000); }).catch(() => {});
    },
  };

  const reason = (err) => {
    const m = String((err && err.message) || err || 'unknown');
    if (/Failed to fetch|NetworkError|Load failed|network/i.test(m)) return 'it couldn’t be downloaded (no internet?)';
    return m.replace(/^Error:\s*/, '');
  };

  // ---- choosing moves: Stockfish when it can, the built-in engine when it can't ----
  const Store = () => CB.Store && CB.Store.s ? CB.Store.s : {};
  const level = (n) => E.LEVELS[Math.max(1, Math.min(E.LEVELS.length - 1, (n | 0) || 5))];
  let warned = false;

  const Brain = {
    Fish, parseInfo, parseBest,
    force: null,   // 'builtin' or 'stockfish' overrides the setting (the unit tests use the built-in engine)
    wanted() { return (this.force || Store().engine || 'stockfish') === 'stockfish'; },
    // Stockfish is (or may soon be) the one playing
    active() { return this.wanted() && Fish.supported() && Fish.usable(); },
    name() { return this.active() ? NAME : 'the built-in engine'; },
    label() { return this.active() ? 'Stockfish' : 'Bot'; },
    preload() { if (this.active() && Fish.status === 'off') Fish.load(); },
    newGame() { if (this.active()) Fish.newGame(); },
    async ready() { return this.active() && (Fish.status === 'ready' || await Fish.load()); },
    // Tell the player once that the built-in engine took over
    noteFallback(app) {
      if (warned || !this.wanted()) return;
      warned = true;
      const msg = `Stockfish couldn’t run (${Fish.error || 'no answer'}). The built-in engine is playing instead.`;
      if (app && app.notice) app.notice(msg); else if (CB.UI && CB.UI.toast) CB.UI.toast(msg, 6000);
    },

    // The move to play at a strength level (engine.js LEVELS): levels 1-8 score the
    // moves with a short search and add that level's noise, as the built-in engine
    // does; 9 and 10 are Stockfish with no limit but time.
    async pick(pos, lv, rand = Math.random, app) {
      if (await this.ready()) {
        try { const m = await fishPick(pos, level(lv), rand); if (m) return m; } catch (e) { /* falls back below */ }
      }
      this.noteFallback(app);
      return E.bestMove(pos, lv, rand);
    },
    // The best move, for a hint
    async best(pos, app) {
      if (await this.ready()) {
        try { const r = await Fish.search(C.toFEN(pos), { movetime: 800 }); const m = r.best && C.moveFromUCI(pos, r.best); if (m) return m; } catch (e) { /* falls back */ }
      }
      this.noteFallback(app);
      return E.bestMove(pos, 7);
    },
    // Claude's choices: the n best moves scored by Stockfish, plus the move Stockfish
    // would play at this level (marked enginePick). null when Stockfish can't, so the
    // caller uses the built-in engine's list.
    async candidates(pos, lv, n = 6, rand = Math.random) {
      if (!(await this.ready())) return null;
      try {
        const r = await Fish.search(C.toFEN(pos), { multipv: n, movetime: 700 });
        const list = [];
        for (const x of r.lines) {
          const move = C.moveFromUCI(pos, x.uci);
          if (move && !list.some((c) => c.uci === C.uci(move))) list.push({ move, uci: C.uci(move), san: C.san(pos, move), score: x.score });
        }
        if (!list.length) return null;
        const pick = await fishPick(pos, level(lv), rand);
        if (pick && !list.some((c) => c.uci === C.uci(pick))) list.push({ move: pick, uci: C.uci(pick), san: C.san(pos, pick), score: list[list.length - 1].score });
        (list.find((c) => pick && c.uci === C.uci(pick)) || list[0]).enginePick = true;
        return list;
      } catch (e) { return null; }
    },
  };

  async function fishPick(pos, L, rand) {
    const fen = C.toFEN(pos);
    const legal = C.legalMoves(pos);
    if (!legal.length) return null;
    const F = L.fish || { depth: L.depth, noise: L.noise };
    if (!F.depth) {
      const r = await Fish.search(fen, { movetime: F.ms || 1000, elo: F.elo || 0 });
      return r.best ? C.moveFromUCI(pos, r.best) : null;
    }
    // the moves scored, then the level's noise: a beginner's natural mistakes
    const r = await Fish.search(fen, { multipv: F.top ? Math.min(F.top, legal.length) : legal.length, depth: F.depth, movetime: 3000 });
    let best = null, bestV = -Infinity;
    for (const x of r.lines) {
      const v = x.score + (rand() * 2 - 1) * (F.noise || 0);
      if (v > bestV) { bestV = v; best = x.uci; }
    }
    return best ? C.moveFromUCI(pos, best) : null;
  }

  CB.Fish = Fish;
  CB.Brain = Brain;
})();
