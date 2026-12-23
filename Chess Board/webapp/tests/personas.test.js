(function () {
  const { test, eq, ok } = CB.T, P = CB.Personas;
  test('six open personalities, kind to unhinged, and five hidden ones', () => {
    const open = P.list.filter((p) => !p.secret || p.id === 'bongcloud');
    eq(open.map((p) => p.rank), [0, 1, 2, 3, 4, 5]);
    eq(new Set(P.list.map((p) => p.id)).size, P.list.length);
    const secret = P.list.filter((p) => p.secret).map((p) => p.id);
    eq(secret, ['bongcloud', 'holyhell', 'speedrun', 'stable', 'opera', 'nightowl']);
    for (const id of secret) ok(CB.Secrets.byId[id] && CB.Secrets.byId[id].kind === 'voice', id + ' is a listed secret voice');
    for (const p of P.list) ok(CB.Pix.S[p.icon], p.id + ' has a pixel icon ' + p.icon);
    ok(!P.list.some((p) => 'emoji' in p || 'hidden' in p), 'no emoji or hidden fields left');
  });
  test('every voice answers for its own side in Bot Lover', () => {
    for (const p of P.list) {
      if (p.id === 'library') continue;
      for (const ev of ['rStart', 'rMove', 'rTake', 'rLost', 'rWin', 'rLose']) ok((p.lines[ev] || []).length, `${p.id} has no ${ev}`);
    }
    for (const [ev, r] of Object.entries(P.RIVAL)) ok(r === null || P.EVENTS.includes(r), `${ev} maps to unknown ${r}`);
  });
  test('Play-by-Play covers every event, so fallbacks always work', () => {
    for (const ev of P.EVENTS) ok((P.byId.pbp.lines[ev] || []).length, 'pbp has no ' + ev);
  });
  test('every line fills in and has well-formed bleeps', () => {
    const vars = { move: 'Knight to g4', piece: 'knight', sq: 'g4', name: 'Alex', me: 'Sam', side: 'Black', you: 'White' };
    for (const p of P.list) for (const ev of Object.keys(p.lines)) {
      ok(P.EVENTS.includes(ev), `${p.id} has unknown event ${ev}`);
      for (const l of p.lines[ev]) {
        const out = P.fill(l, vars);
        ok(!/[{}]/.test(out), `${p.id}.${ev}: ${out}`);
        ok((l.match(/\[/g) || []).length === (l.match(/\[bleep:[^\]]+\]/g) || []).length, `${p.id}.${ev} bad bleep: ${l}`);
        if (p.id !== 'bongcloud' && p.id !== 'holyhell') ok(!l.includes('[bleep:'), `${p.id} swears: ${l}`);
      }
    }
  });
  test('line() avoids repeats and Library stays quiet', () => {
    const seen = new Set();
    for (let i = 0; i < 3; i++) seen.add(P.line('pbp', 'start'));
    eq(seen.size, 3);
    eq(P.line('library', 'goodMove'), null);
    ok(P.line('zen', 'nudge', { name: 'Alex' }).includes('Alex'));
  });
  test('chattiness gates events', () => {
    ok(P.speaks(0, 'oppMove') && !P.speaks(0, 'goodMove'));
    ok(P.speaks(1, 'blunder') && !P.speaks(1, 'youCapture'));
    ok(P.speaks(2, 'youCapture'));
  });
  test('capitalises a placeholder at the start', () => {
    eq(P.fill('{move}. Deal with it.', { move: 'knight to g4' }), 'Knight to g4. Deal with it.');
  });
})();
