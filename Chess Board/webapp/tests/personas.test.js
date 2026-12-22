(function () {
  const { test, eq, ok } = CB.T, P = CB.Personas;
  test('six personalities, kind to unhinged, unique ids', () => {
    eq(P.list.map((p) => p.rank), [0, 1, 2, 3, 4, 5]);
    eq(new Set(P.list.map((p) => p.id)).size, P.list.length);
    ok(P.byId.bongcloud.hidden, 'Full Bongcloud is hidden until unlocked');
    ok(P.list.filter((p) => p.hidden).length === 1, 'only one hidden');
  });
  test('Play-by-Play covers every event, so fallbacks always work', () => {
    for (const ev of P.EVENTS) ok((P.byId.pbp.lines[ev] || []).length, 'pbp has no ' + ev);
  });
  test('every line fills in and has well-formed bleeps', () => {
    const vars = { move: 'Knight to g4', piece: 'knight', sq: 'g4', name: 'Alex', me: 'Sam' };
    for (const p of P.list) for (const ev of Object.keys(p.lines)) {
      ok(P.EVENTS.includes(ev), `${p.id} has unknown event ${ev}`);
      for (const l of p.lines[ev]) {
        const out = P.fill(l, vars);
        ok(!/[{}]/.test(out), `${p.id}.${ev}: ${out}`);
        ok((l.match(/\[/g) || []).length === (l.match(/\[bleep:[^\]]+\]/g) || []).length, `${p.id}.${ev} bad bleep: ${l}`);
        if (p.id !== 'bongcloud') ok(!l.includes('[bleep:'), `${p.id} swears: ${l}`);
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
