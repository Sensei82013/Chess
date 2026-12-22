(function () {
  const { test, eq, ok } = CB.T, C = CB.Chess, Cl = CB.Claude, Store = CB.Store, P = CB.Personas;

  // a fake SDK client: records requests, answers with what the test sets
  function fake(answer) {
    const calls = [];
    return { calls, beta: { messages: { create: async (req, opts) => { calls.push({ req, opts }); if (answer instanceof Error) throw answer; return typeof answer === 'function' ? answer(req) : answer; } } } };
  }
  const reply = (obj, extra = {}) => Object.assign({ stop_reason: 'end_turn', content: [{ type: 'text', text: JSON.stringify(obj) }] }, extra);
  const app = (id = 'pbp') => ({ persona: () => P.byId[id], notices: [], notice(m) { this.notices.push(m); } });
  async function withSettings(over, fn) {
    const keep = Object.assign({}, Store.s), key = Store.key; Store.key = 'chessboard.test';
    Object.assign(Store.data.settings, over);
    try { return await fn(); } finally { Store.data.settings = keep; Store.key = key; Cl._client = null; }
  }
  const afterE4 = () => { const g = new C.Game(); g.play(C.moveFromSAN(g.pos, 'e4')); return g; };

  test('candidates: scored legal moves, with the engine pick marked', () => {
    const g = afterE4(), cands = Cl.candidates(g.pos, 3, 6, () => 0.5);
    ok(cands.length >= 6, 'count ' + cands.length);
    const legal = C.legalMoves(g.pos).map(C.uci);
    for (const c of cands) ok(legal.includes(c.uci), c.uci);
    eq(cands.filter((c) => c.enginePick).length, 1);
  });
  test('request: model, JSON schema out, effort, no sampling params, fallbacks only where they exist', () => {
    const g = afterE4(), cands = Cl.candidates(g.pos, 4);
    const base = { persona: P.byId.pbp, color: 'b', level: 4, bleep: true, pos: g.pos, game: g, cands };
    const r = Cl.buildRequest(Object.assign({ model: 'claude-sonnet-5-5' }, base));
    eq(r.model, 'claude-sonnet-5-5');
    eq(r.output_config.format.type, 'json_schema');
    eq(r.output_config.format.schema.additionalProperties, false);
    eq(r.output_config.effort, 'low');
    ok(!('temperature' in r) && !('thinking' in r) && !('tool_choice' in r), 'no sampling, thinking or forced tools');
    eq(r.fallbacks, 'default'); eq(r.betas, ['server-side-fallback-2026-07-01']);
    ok(/You play Black/.test(r.system) && /Play-by-Play/.test(r.system), 'system names the side and voice');
    ok(r.messages[0].content.includes(C.toFEN(g.pos)) && r.messages[0].content.includes('1. e4'), 'user turn has the position and moves');
    const hk = Cl.buildRequest(Object.assign({ model: 'claude-haiku-5-5' }, base));
    ok(!('fallbacks' in hk) && !('betas' in hk), 'Haiku 5.5 has no server-side fallback');
    eq(Cl.buildRequest(Object.assign({}, base, { model: 'claude-opus-5-5', level: 8 })).output_config.effort, 'medium');
  });
  test('system prompt follows the commentary voice', () => {
    const sys = (id, bleep) => Cl.system({ persona: P.byId[id], color: 'w', level: 3, bleep });
    ok(/no swearing/.test(sys('grandma', true)), 'clean by default');
    ok(/\[bleep:/.test(sys('bongcloud', true)) && /bleeps/.test(sys('bongcloud', true)), 'bongcloud swears, bleeped');
    ok(/speaks them/.test(sys('bongcloud', false)), 'unbleeped');
    ok(/empty/.test(sys('library', true)), 'library stays quiet');
  });
  test('parseReply: legal move and comment; refusal, junk and illegal moves are rejected', () => {
    const g = afterE4(), cands = Cl.candidates(g.pos, 4);
    const ok1 = Cl.parseReply(reply({ move: 'g8f6', comment: '  Bring it on.  ' }), g.pos, cands);
    eq(C.uci(ok1.move), 'g8f6'); eq(ok1.comment, 'Bring it on.');
    eq(Cl.parseReply(reply({ move: 'e1e2', comment: '' }), g.pos, cands).error, 'illegal move e1e2');
    eq(Cl.parseReply({ stop_reason: 'refusal', content: [] }, g.pos, cands).error, 'declined');
    eq(Cl.parseReply({ stop_reason: 'end_turn', content: [{ type: 'text', text: 'Nf6!' }] }, g.pos, cands).error, 'unreadable reply');
    eq(Cl.parseReply({ stop_reason: 'end_turn', content: [{ type: 'thinking', thinking: '' }, { type: 'text', text: '{"move":"E7E5","comment":"x"}' }] }, g.pos, cands).move.to, C.sqIndex('e5'));
  });
  test('opponent: plays Claude\'s move and passes its comment on', async () => {
    await withSettings({ apiKey: 'sk-test', model: 'claude-sonnet-5-5', bleep: true }, async () => {
      const f = fake(reply({ move: 'c7c5', comment: 'Sicilian time.' }));
      Cl._client = f;
      const g = afterE4(), a = app();
      const res = await Cl.opponent(a, 4)(g.pos, g);
      eq(C.uci(res.move), 'c7c5'); eq(res.comment, 'Sicilian time.');
      eq(f.calls.length, 1); eq(f.calls[0].opts.timeout, 45000); eq(a.notices.length, 0);
    });
  });
  test('opponent: falls back to the engine on no key, errors, refusals and illegal moves', async () => {
    const g = afterE4();
    for (const [name, settings, answer] of [
      ['no key', { apiKey: '' }, reply({ move: 'c7c5', comment: '' })],
      ['network error', { apiKey: 'sk-test' }, new Error('Failed to fetch')],
      ['refusal', { apiKey: 'sk-test' }, { stop_reason: 'refusal', content: [] }],
      ['illegal', { apiKey: 'sk-test' }, reply({ move: 'a1a8', comment: 'cheat' })],
    ]) {
      await withSettings(Object.assign({ model: 'claude-sonnet-5-5' }, settings), async () => {
        Cl._client = fake(answer);
        const a = app();
        const play = Cl.opponent(a, 4);
        const res = await play(g.pos, g);
        ok(res && C.legalMoves(g.pos).some((m) => C.uci(m) === C.uci(res.move)), name + ': legal engine move');
        eq(res.comment, '', name + ': no comment');
        eq(a.notices.length, 1, name + ': one notice');
        await play(g.pos, g); eq(a.notices.length, 1, name + ': not repeated');
      });
    }
  });
  test('coach: the mate line and the request for a hint or an explanation', () => {
    const fen = '6k1/8/5K2/8/8/8/1R6/5R2 w - - 0 1';
    const line = Cl.mateLine(C.parseFEN(fen), 2);
    eq(line.length, 3, 'attacker, defence, mate: ' + line.join(' '));
    ok(line[2].endsWith('#'), 'ends in mate');
    const base = { model: 'claude-sonnet-5-5', persona: P.byId.grandma, bleep: true, fen, n: 2, line, played: [], title: 'Rook ladder', tip: 'Two rooks take turns.' };
    const hint = Cl.buildCoachRequest(Object.assign({ kind: 'hint' }, base));
    ok(/Do not say the move/.test(hint.messages[0].content), 'hint keeps the move secret');
    ok(hint.messages[0].content.includes(line.join(' ')), 'gives Claude the proven line');
    ok(!hint.output_config.format && hint.output_config.effort === 'low', 'plain text, low effort');
    eq(hint.fallbacks, 'default');
    const why = Cl.buildCoachRequest(Object.assign({}, base, { kind: 'why', played: line, persona: P.byId.bongcloud }));
    ok(/explain why/.test(why.messages[0].content) && /\[bleep:/.test(why.system), 'why + bongcloud voice');
  });
  test('coach: returns the spoken text, or a plain error', async () => {
    await withSettings({ apiKey: 'sk-test', model: 'claude-haiku-5-5' }, async () => {
      const f = fake({ stop_reason: 'end_turn', content: [{ type: 'text', text: 'Which rook can  check next?' }] });
      Cl._client = f;
      const text = await Cl.coach({ kind: 'hint', persona: P.byId.pbp, fen: '6k1/8/5K2/8/8/8/1R6/5R2 w - - 0 1', n: 2, line: [], played: [], title: 't' });
      eq(text, 'Which rook can check next?');
      eq(f.calls[0].req.model, 'claude-haiku-5-5');
      Cl._client = fake(Object.assign(new Error('x'), { status: 401 }));
      let msg = ''; try { await Cl.coach({ kind: 'hint', persona: P.byId.pbp, fen: '6k1/8/5K2/8/8/8/1R6/5R2 w - - 0 1', n: 2, line: [], played: [], title: 't' }); } catch (e) { msg = e.message; }
      eq(msg, 'the API key was not accepted');
    });
  });
  test('error messages are plain', () => {
    eq(Cl.describe({ status: 401 }), 'the API key was not accepted');
    eq(Cl.describe({ status: 429 }), 'rate limited, try again in a minute');
    eq(Cl.describe(new Error('Failed to fetch dynamically imported module')), 'no internet connection');
  });
})();
