(function () {
  const { test, eq, ok } = CB.T, C = CB.Chess, L = CB.LDRCore;
  const tick = (ms = 5) => new Promise((r) => setTimeout(r, ms));
  const until = async (fn, ms = 3000) => { const t0 = Date.now(); while (!fn()) { if (Date.now() - t0 > ms) throw new Error('timed out'); await tick(); } };

  function pair({ hostColor = 'w', hostMoves = [], guestMoves = [] } = {}) {
    const [a, b] = L.memoryPair();
    const host = new L.Session(a, { role: 'host', code: 'ROOK-0001', name: 'Sam', color: hostColor, moves: hostMoves });
    const guest = new L.Session(b, { role: 'guest', code: 'ROOK-0001', name: 'Alex', moves: guestMoves });
    const log = { host: [], guest: [] };
    for (const [s, k] of [[host, 'host'], [guest, 'guest']]) for (const ev of ['joined', 'move', 'resync', 'nudge', 'emoji', 'resign', 'rematch', 'conflict', 'left']) s.on(ev, (...a) => log[k].push([ev, ...a]));
    return { host, guest, log };
  }

  test('invite codes: a piece word and 4 digits, forgiving to type', () => {
    for (let i = 0; i < 50; i++) { const c = L.makeCode(); ok(/^[A-Z]+-\d{4}$/.test(c) && L.normCode(c) === c, c); }
    eq(L.normCode(' rook 4821 '), 'ROOK-4821');
    eq(L.normCode('rook-48'), null);
    eq(L.normCode('HELLO-1234'), null);
  });
  test('guest joins, gets the other colour, moves go both ways', async () => {
    const { host, guest, log } = pair({ hostColor: 'b' });
    guest.start();
    await until(() => guest.joined && host.joined);
    eq(host.friend, 'Alex'); eq(guest.friend, 'Sam'); eq(guest.color, 'w');
    guest.sendMove('e2e4');
    await until(() => host.moves.length === 1);
    host.sendMove('e7e5');
    await until(() => guest.moves.length === 2);
    eq(host.moves, ['e2e4', 'e7e5']); eq(guest.moves, host.moves);
    eq(log.host.filter((e) => e[0] === 'move').length, 1);
    eq(log.guest.filter((e) => e[0] === 'move')[0], ['move', 'e7e5', 2]);
  });
  test('duplicate moves are ignored, a gap asks for a sync', async () => {
    const { host, guest, log } = pair();
    guest.start(); await until(() => guest.joined);
    host.sendMove('e2e4'); await until(() => guest.moves.length === 1);
    host.send({ t: 'move', ply: 1, uci: 'e2e4' });
    await tick(20);
    eq(log.guest.filter((e) => e[0] === 'move').length, 1);
    // host plays two moves but the first message is lost
    host.moves.push('e7e5'); host.moves.push('g1f3');
    host.send({ t: 'move', ply: 3, uci: 'g1f3' });
    await until(() => guest.moves.length === 3);
    eq(guest.moves, ['e2e4', 'e7e5', 'g1f3']);
    ok(log.guest.some((e) => e[0] === 'resync'), 'resynced');
  });
  test('a reload resumes from the saved moves on either side', async () => {
    const moves = ['e2e4', 'e7e5', 'g1f3'];
    // the guest saw one more move than the host before the host reloaded
    const { host, guest, log } = pair({ hostMoves: moves.slice(0, 2), guestMoves: moves });
    guest.joined = true;
    host.start();     // host back: pings, guest says hello, host welcomes, guest sends its longer list
    await until(() => host.moves.length === 3);
    eq(host.moves, moves);
    ok(log.host.some((e) => e[0] === 'resync'));
  });
  test('nudge, emoji, resign, rematch reach the other side', async () => {
    const { host, guest, log } = pair({ hostColor: 'w' });
    guest.start(); await until(() => guest.joined);
    guest.nudge(); host.emoji('heart'); guest.resign();
    await until(() => log.host.some((e) => e[0] === 'resign'));
    ok(log.host.some((e) => e[0] === 'nudge'));
    eq(log.guest.find((e) => e[0] === 'emoji'), ['emoji', 'heart']);
    host.sendMove('d2d4');
    await until(() => guest.moves.length === 1);
    host.rematch();
    await until(() => log.guest.some((e) => e[0] === 'rematch'));
    eq(host.color, 'b'); eq(guest.color, 'w'); eq(guest.moves, []); eq(host.moves, []);
  });
  test('the pretend friend joins and plays a legal game', async () => {
    const pf = new L.PretendFriend({ name: 'Robo', level: 2, speed: 0 });
    const s = new L.Session(pf, { role: 'host', code: 'PAWN-0002', name: 'Sam', color: 'b' });
    const g = new C.Game();
    s.on('move', (uci) => { ok(g.play(uci), 'friend move legal: ' + uci); });
    s.start();
    await until(() => s.joined && s.moves.length === 1);
    eq(s.friend, 'Robo');
    // answer with the engine until the game ends or 20 plies
    for (let i = 0; i < 10 && !g.over(); i++) {
      const m = CB.Engine.bestMove(g.pos, 1);
      if (!m) break;
      g.play(m); s.sendMove(C.uci(m));
      if (g.over()) break;
      const n = s.moves.length;
      await until(() => s.moves.length === n + 1 || pf.game.over());
    }
    // the friend's last move reaches the session a tick after the friend plays it
    await until(() => s.moves.length === pf.game.history.length);
    eq(pf.game.history.map((e) => C.uci(e.move)), s.moves);
    pf.close();
  });
  test('reminders: cadence, off, and quiet hours', () => {
    const at = (h) => new Date(2026, 11, 22, h, 30).getTime();
    eq(L.nextReminder(at(10), 0, 0, 22, 8), null);
    const r = L.nextReminder(at(10), 0, 60, 22, 8, at(10));
    eq(r.at, at(11)); eq(r.quiet, false);
    eq(L.nextReminder(at(23) - 3600000, 0, 60, 22, 8, at(23)).quiet, true);
    ok(L.inQuiet(3, 22, 8) && !L.inQuiet(12, 22, 8) && L.inQuiet(13, 12, 14) && !L.inQuiet(5, 5, 5));
    eq(L.nextReminder(at(10), at(10) + 600000, 15, 22, 8).at, at(10) + 600000 + 900000);
  });
  test('ripples grow from the centre and fade out', () => {
    const c = C.sqIndex('d4');
    ok(L.ripple(c, 0)[c].level > 0.9, 'starts at the centre');
    const mid = L.ripple(c, 0.4);
    ok(!mid[c] && mid[C.sqIndex('f4')], 'ring two squares out');
    eq(Object.keys(L.ripple(c, 5)).length, 0);
    for (const e of L.REACTIONS) ok(L.EMOJI[e] && CB.Pix.S[L.REACT[e][0]], 'colour and icon for ' + e);
    eq(L.react('\u2764\uFE0F'), 'heart', 'an old emoji still reads');
    eq(L.react('flame'), 'flame'); eq(L.react('<script>'), null);
  });
})();
