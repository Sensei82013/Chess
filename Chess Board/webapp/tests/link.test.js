(function () {
  const { test, eq, ok } = CB.T;
  test('the demo board keeps the speaker\'s volume and equaliser', async () => {
    const L = new CB.Link.DemoLink();
    await L.cmd('eq 300 1 2 3 4 5 6000');
    await L.cmd('volume 140');
    const s = await L.state();
    eq(s.eq, [300, 1, 2, 3, 4, 5, 6000]);
    eq(s.volume, 100, 'kept within 0 to 100');
  });
  test('the board speaker: what the app sends and how it reads the answer', async () => {
    const sent = [], keep = globalThis.fetch;
    let answer = { said: true };
    globalThis.fetch = async (url, opt) => { sent.push([url, opt && opt.body]); return { ok: true, json: async () => answer, text: async () => '' }; };
    try {
      const L = new CB.Link.RealLink('http://board');
      ok(await L.say('pbp', 'Knight to g4. He said "go"\nnow'), 'said');
      eq(sent[0][0], 'http://board/api/say');
      eq(sent[0][1], 'pbp\nKnight to g4. He said  go  now', 'voice on the first line; quotes and newlines out of the text');
      answer = { said: false };
      ok(!(await L.say('zen', 'Something it has no clip for.')), 'not said: the app speaks it');
      globalThis.fetch = async () => { throw new Error('offline'); };
      ok(!(await L.say('zen', 'x')), 'a board that does not answer = not said');
    } finally { globalThis.fetch = keep; }
  });
})();
