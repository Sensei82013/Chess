/* Long Distance Relationship, the parts with no DOM: invite codes, the game
 * session between two boards, the transports it runs over, a pretend friend for
 * playing alone, reminder timing and the LED ripples for nudges and emoji.
 *
 * Protocol (JSON messages, any transport that delivers to the other side):
 *   hello {name, have}            guest -> host, also after a reload
 *   welcome {name, hostColor, fen, moves}   host -> guest
 *   ping {have}                   host -> guest after the host reloads
 *   move {ply, uci}               either way; ply counts from 1
 *   sync? {}   sync {moves}       when a side sees a gap; the longer list wins
 *   nudge {}  emoji {e}  resign {}  rematch {color}  bye {}
 */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};
  const C = CB.Chess;

  // ---- invite codes: a piece word and 4 digits, easy to say on the phone ----
  const WORDS = ['KNIGHT', 'ROOK', 'BISHOP', 'QUEEN', 'KING', 'PAWN', 'CASTLE', 'GAMBIT', 'FORK', 'PIN'];
  function makeCode(rand = Math.random) {
    return WORDS[Math.floor(rand() * WORDS.length)] + '-' + String(Math.floor(rand() * 10000)).padStart(4, '0');
  }
  function normCode(text) {
    const m = String(text || '').toUpperCase().replace(/[^A-Z0-9]/g, '').match(/^([A-Z]+)(\d{4})$/);
    return m && WORDS.includes(m[1]) ? m[1] + '-' + m[2] : null;
  }

  // ---- transports ----
  // A pair of in-memory ends, for tests (and as the model for the others).
  function memoryPair(delay = 0) {
    const a = { onmessage: null }, b = { onmessage: null };
    const deliver = (to, msg) => setTimeout(() => to.onmessage && to.onmessage(JSON.parse(JSON.stringify(msg))), delay);
    a.send = (m) => deliver(b, m); b.send = (m) => deliver(a, m);
    a.close = b.close = () => {};
    return [a, b];
  }
  // Two tabs or windows of this browser on the same device.
  function channel(code) {
    const bc = new BroadcastChannel('chessboard-ldr-' + code);
    const t = { onmessage: null, kind: 'tabs' };
    bc.onmessage = (e) => t.onmessage && t.onmessage(e.data);
    t.send = (m) => bc.postMessage(m);
    t.close = () => bc.close();
    return t;
  }

  // ---- a pretend friend: plays the other side with the engine, like a person would ----
  class PretendFriend {
    constructor({ name = 'Alex', level = 3, speed = 1, rand = Math.random } = {}) {
      this.kind = 'pretend'; this.name = name; this.level = level; this.speed = speed; this.rand = rand;
      this.onmessage = null; this.game = null; this.color = null; this.timers = [];
      this.later(() => this.out({ t: 'hello', name, have: 0 }), 1200);
    }
    later(fn, ms) { this.timers.push(setTimeout(fn, ms * this.speed)); }
    out(msg) { setTimeout(() => { if (!this.closed && this.onmessage) this.onmessage(msg); }, 0); }
    close() { this.timers.forEach(clearTimeout); this.timers = []; this.closed = true; }
    send(msg) {
      if (this.closed) return;
      if (msg.t === 'welcome' || msg.t === 'sync') {
        if (msg.t === 'welcome' && !this.game) { this.color = C.other(msg.hostColor); this.game = new C.Game(msg.fen || C.START); }
        if (!this.game) return;
        const have = this.game.history.length, list = msg.moves || [];
        for (let i = have; i < list.length; i++) this.game.play(list[i]);
        this.maybeMove();
      } else if (msg.t === 'ping') this.out({ t: 'hello', name: this.name, have: this.game ? this.game.history.length : 0 });
      else if (msg.t === 'move' && this.game) {
        if (msg.ply !== this.game.history.length + 1) return this.out({ t: 'sync?' });
        const e = this.game.play(msg.uci);
        if (!e) return;
        if (e.move.capture && this.rand() < 0.4) this.later(() => this.out({ t: 'emoji', e: this.rand() < 0.5 ? 'shock' : 'angry' }), 700);
        this.maybeMove();
      } else if (msg.t === 'nudge') {
        this.later(() => this.out({ t: 'emoji', e: 'laugh' }), 600);
        this.hurry = true;
      } else if (msg.t === 'resign') this.later(() => this.out({ t: 'emoji', e: 'trophy' }), 800);
      else if (msg.t === 'rematch') {
        this.color = C.other(msg.color); this.game = new C.Game();
        this.maybeMove();
      }
    }
    maybeMove() {
      const g = this.game;
      if (!g || g.over() || g.turn !== this.color || this.busy) return;
      this.busy = true;
      const think = this.hurry ? 900 : 2500 + this.rand() * 5000;
      this.hurry = false;
      this.later(() => {
        this.busy = false;
        if (this.closed) return;
        if (g !== this.game || g.turn !== this.color) return this.maybeMove();
        const pos = g.pos;
        this.busy = true;
        const choose = CB.Brain ? CB.Brain.pick(pos, this.level, this.rand) : Promise.resolve(CB.Engine.bestMove(pos, this.level, this.rand));
        choose.catch(() => CB.Engine.bestMove(pos, this.level, this.rand)).then((m) => {
          this.busy = false;
          if (this.closed) return;
          if (g !== this.game || g.pos !== pos) return this.maybeMove();   // the game moved on while it thought
          if (!m) return;
          const e = g.play(m);
          this.out({ t: 'move', ply: g.history.length, uci: C.uci(e.move) });
          if (e.san.includes('#')) this.later(() => this.out({ t: 'emoji', e: 'flame' }), 900);
        });
      }, think);
    }
  }

  // ---- the session: keeps both sides' move lists in step ----
  class Session {
    constructor(transport, { role, code, name, color = 'w', fen = C.START, moves = [], friend = '' }) {
      this.t = transport; this.role = role; this.code = code; this.name = name; this.friend = friend;
      this.color = color;          // my colour; the host's choice decides the guest's
      this.fen = fen; this.moves = moves.slice();
      this.handlers = {}; this.joined = false; this.lastSeen = 0;
      transport.onmessage = (m) => this.receive(m);
    }
    on(ev, fn) { (this.handlers[ev] = this.handlers[ev] || []).push(fn); return this; }
    emit(ev, ...a) { (this.handlers[ev] || []).forEach((fn) => fn(...a)); }
    send(msg) { this.t.send(msg); }
    start() {
      if (this.role === 'host') this.send({ t: 'ping', have: this.moves.length });
      else this.send({ t: 'hello', name: this.name, have: this.moves.length });
    }
    close() { try { this.send({ t: 'bye' }); } catch (e) { /* */ } this.t.close(); }

    sendMove(uci) {
      this.moves.push(uci);
      this.send({ t: 'move', ply: this.moves.length, uci });
    }
    nudge() { this.send({ t: 'nudge' }); }
    emoji(e) { this.send({ t: 'emoji', e }); }
    resign() { this.send({ t: 'resign' }); }
    rematch() {
      this.color = C.other(this.color); this.moves = []; this.fen = C.START;
      this.send({ t: 'rematch', color: this.color });
      this.emit('rematch', this.color);
    }

    // their list extends ours: adopt it; ours extends theirs: send ours
    merge(list) {
      const mine = this.moves, n = Math.min(mine.length, list.length);
      for (let i = 0; i < n; i++) if (mine[i] !== list[i]) { this.emit('conflict', list); return; }
      if (list.length > mine.length) { this.moves = list.slice(); this.emit('resync', this.moves.slice()); }
      else if (mine.length > list.length) this.send({ t: 'sync', moves: mine });
    }

    receive(m) {
      if (!m || !m.t) return;
      this.lastSeen = Date.now();
      switch (m.t) {
        case 'hello':
          if (this.role !== 'host') return;
          this.friend = m.name || this.friend || 'Friend';
          this.send({ t: 'welcome', name: this.name, hostColor: this.color, fen: this.fen, moves: this.moves });
          if (!this.joined) { this.joined = true; this.emit('joined', this.friend, this.color); }
          break;
        case 'welcome': {
          if (this.role !== 'guest') return;
          this.friend = m.name || 'Friend';
          const fresh = !this.joined;
          this.color = C.other(m.hostColor); this.fen = m.fen || C.START;
          this.joined = true;
          if (fresh && !this.moves.length) { this.moves = (m.moves || []).slice(); this.emit('joined', this.friend, this.color, this.moves.slice()); }
          else { if (fresh) this.emit('joined', this.friend, this.color, this.moves.slice()); this.merge(m.moves || []); }
          break;
        }
        case 'ping':
          if (this.role === 'guest') this.send({ t: 'hello', name: this.name, have: this.moves.length });
          break;
        case 'move':
          if (m.ply === this.moves.length + 1) { this.moves.push(m.uci); this.emit('move', m.uci, m.ply); }
          else if (m.ply <= this.moves.length && this.moves[m.ply - 1] === m.uci) { /* already have it */ }
          else this.send({ t: 'sync?' });
          break;
        case 'sync?': this.send({ t: 'sync', moves: this.moves }); break;
        case 'sync': this.merge(m.moves || []); break;
        case 'nudge': this.emit('nudge'); break;
        case 'emoji': { const r = react(m.e); if (r) this.emit('emoji', r); break; }
        case 'resign': this.emit('resign'); break;
        case 'rematch':
          this.color = C.other(m.color); this.moves = []; this.fen = C.START;
          this.emit('rematch', this.color, true);
          break;
        case 'bye': this.emit('left'); break;
        default: break;
      }
    }
  }

  // ---- reminders: "an occasional speaker reminder" when it is your move ----
  function inQuiet(hour, from, to) {
    if (from === to) return false;
    return from < to ? hour >= from && hour < to : hour >= from || hour < to;
  }
  // When is the next reminder due? Returns {at, quiet}. cadenceMin 0 = off.
  function nextReminder(since, lastReminder, cadenceMin, quietFrom, quietTo, now = Date.now()) {
    if (!cadenceMin) return null;
    const step = cadenceMin * 60000;
    const at = Math.max(since, lastReminder || 0) + step;
    const hour = new Date(Math.max(at, now)).getHours();
    return { at, quiet: inQuiet(hour, quietFrom, quietTo) };
  }

  // ---- reactions (8-bit icons) and the LED ripples they send ----
  // id: [icon, LED colour, what it says]. The wire carries the id.
  const REACT = {
    heart: ['heart', 'friend', 'Love it'], trophy: ['trophy', 'target', 'Well played'], laugh: ['laugh', 'gold', 'Ha'],
    shock: ['shock', 'bot', 'What?!'], flame: ['flame', 'take', 'On fire'], angry: ['angry', 'check', 'Grr'],
  };
  const REACTIONS = Object.keys(REACT);
  const EMOJI = Object.fromEntries(REACTIONS.map((k) => [k, REACT[k][1]]));   // id -> LED colour
  // a friend on an older app version still sends emoji
  const LEGACY = { '\u2764\uFE0F': 'heart', '\u2764': 'heart', '\u{1F44F}': 'trophy', '\u{1F602}': 'laugh', '\u{1F605}': 'laugh',
    '\u{1F631}': 'shock', '\u{1F525}': 'flame', '\u{1F624}': 'angry' };
  function react(e) { e = String(e || '').slice(0, 12); return REACT[e] ? e : LEGACY[e] || null; }
  // A ring that grows out of the centre square: t in seconds, about 1.6 s end to end.
  function ripple(center, t, color = 'friend') {
    const L = {}, cx = center & 7, cy = center >> 3, r = t * 5;
    if (t < 0 || r > 9) return L;
    for (let s = 0; s < 64; s++) {
      const d = Math.max(Math.abs((s & 7) - cx), Math.abs((s >> 3) - cy));
      const k = 1 - Math.abs(d - r) / 1.2;
      if (k > 0) L[s] = { color, level: Math.min(1, k) * (1 - r / 10) };
    }
    return L;
  }

  CB.LDRCore = { WORDS, makeCode, normCode, memoryPair, channel, PretendFriend, Session, inQuiet, nextReminder, ripple, EMOJI, REACTIONS, REACT, react };
})();
