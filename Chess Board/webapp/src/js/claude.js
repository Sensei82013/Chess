/* Claude as the Bot Lover opponent. The built-in engine lists candidate moves
 * with scores; Claude picks one at the chosen strength and says a line in the
 * game's commentary voice. Anything that goes wrong (no key, no internet, an
 * error, a refusal, a move that isn't legal) falls back to the engine's move,
 * so the game never stalls.
 *
 * Calls go straight from this browser to the Claude API with the player's own
 * key (kept in this browser only), through the official SDK, loaded from a CDN
 * the first time Claude plays. Boards given to friends will need a small proxy
 * that holds the key instead (see AGENTS.md, Web app). */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};
  const C = CB.Chess, E = CB.Engine, P = CB.Personas, Store = CB.Store;

  const SDK_URL = 'https://cdn.jsdelivr.net/npm/@anthropic-ai/sdk@1.25.0/+esm';
  const MODELS = [
    ['claude-sonnet-5-5', 'Claude Sonnet 5.5', 'Sonnet'],
    ['claude-opus-5-5', 'Claude Opus 5.5 (strongest, slower)', 'Opus'],
    ['claude-haiku-5-5', 'Claude Haiku 5.5 (fastest, cheapest)', 'Haiku'],
  ];
  // models that take the server-side refusal fallback (Haiku 5.5 has none)
  const FALLBACKS = new Set(['claude-sonnet-5-5', 'claude-opus-5-5', 'claude-opus-5', 'claude-fable-5-1', 'claude-fable-5-2']);
  const SCHEMA = {
    type: 'object',
    properties: {
      move: { type: 'string', description: 'Your move in UCI notation, copied from the candidate list, e.g. g8f6' },
      comment: { type: 'string', description: 'One short spoken line in your commentary voice, or an empty string' },
    },
    required: ['move', 'comment'],
    additionalProperties: false,
  };

  const modelName = (id) => (MODELS.find((m) => m[0] === id) || [id, id, 'Claude'])[2];
  const modelLabel = (id) => (MODELS.find((m) => m[0] === id) || [id, id])[1].replace(/ \(.*\)$/, '');
  const pawns = (cp) => {
    if (Math.abs(cp) > E.MATE - 100) return (cp > 0 ? '+' : '-') + 'mate';
    return (cp >= 0 ? '+' : '') + (cp / 100).toFixed(1);
  };

  // The engine's view: up to n root moves, scored for the side to move, plus the
  // move the engine itself would pick at this strength (it adds the level's noise).
  function candidates(pos, level, n = 6, rand = Math.random) {
    const L = E.LEVELS[Math.max(1, Math.min(E.LEVELS.length - 1, level))];
    const scored = E.analyze(pos, { depth: Math.max(2, Math.min(3, L.depth)), ms: 900 });
    if (!scored.length) return [];
    const list = scored.slice(0, n).map((x) => ({ move: x.move, uci: C.uci(x.move), san: C.san(pos, x.move), score: x.score }));
    let pick = E.bestMove(pos, level, rand);
    if (pick && !list.some((c) => c.uci === C.uci(pick))) {
      const s = scored.find((x) => C.uci(x.move) === C.uci(pick));
      list.push({ move: pick, uci: C.uci(pick), san: C.san(pos, pick), score: s ? s.score : 0 });
    }
    if (pick) list.find((c) => c.uci === C.uci(pick)).enginePick = true;
    return list;
  }

  function moveList(game) {
    const out = [];
    game.history.forEach((e, i) => {
      if (i % 2 === 0) out.push(`${Math.floor(i / 2) + 1}. ${e.san}`); else out[out.length - 1] += ' ' + e.san;
    });
    return out.join(' ') || '(none yet)';
  }

  function system({ persona, color, level, bleep }) {
    const L = E.LEVELS[Math.max(1, Math.min(E.LEVELS.length - 1, level))];
    const voice = persona.id === 'library'
      ? 'The voice is "Library": silent. Always leave the comment empty.'
      : `The voice is "${persona.name}": ${persona.tagline} One or two short sentences, at most 25 words, to be spoken aloud by a small speaker in the board. ` +
        'React to the game: the player\'s last move, your plan, a threat, the score. Do not name your own move; the board announces it. Plain words only: no emoji, no markdown, no move notation like Nf6 (say "knight" or "f6" instead). ' +
        `You speak for your own side, ${color === 'w' ? 'White' : 'Black'}: pleased when your pieces do well, teasing when the player's do badly, never cheering the player on.`;
    const swears = persona.id === 'bongcloud'
      ? `Swearing fits this voice. Wrap every swear word in [bleep:...], like [bleep:damn]; the app ${bleep ? 'bleeps' : 'speaks'} them. Nothing hateful, nothing about real people.`
      : 'Keep it clean: no swearing.';
    return [
      'You are the opponent in a game of chess on a physical chessboard. The board lights your move on its LEDs and its speaker says it, then the player moves your piece for you.',
      `You play ${color === 'w' ? 'White' : 'Black'}. Play like a ${L.elo}-rated player ("${L.name}").`,
      'Each turn you get the position and candidate moves from a chess engine, scored in pawns from your side (+ is good for you). Pick exactly one move from that list and copy its UCI string.',
      L.elo >= 1600 ? 'At this strength choose the best candidate unless two are close.'
        : `At this strength you are human: usually a sound move, sometimes a natural-looking weaker one. The move marked "engine pick" is a fair choice for a ${L.elo} player.`,
      voice,
      swears,
    ].join('\n');
  }

  function userText({ pos, game, cands, color }) {
    const last = game.history[game.history.length - 1];
    const lines = [
      `Position (FEN): ${C.toFEN(pos)}`,
      `Moves so far: ${moveList(game)}`,
      last ? `The player just played ${last.san}.` : 'You move first.',
      C.inCheck(pos) ? 'You are in check.' : '',
      `Candidates for ${color === 'w' ? 'White' : 'Black'}:`,
      ...cands.map((c) => `- ${c.uci} (${c.san}) ${pawns(c.score)}${c.enginePick ? ' engine pick' : ''}`),
    ];
    return lines.filter(Boolean).join('\n');
  }

  // The request for one move: stateless (the position and the move list are all
  // Claude needs), JSON out, low effort so the board doesn't wait long.
  function buildRequest({ model, persona, color, level, bleep, pos, game, cands }) {
    const L = E.LEVELS[Math.max(1, Math.min(E.LEVELS.length - 1, level))];
    const req = {
      model,
      max_tokens: 16000,
      system: system({ persona, color, level, bleep }),
      messages: [{ role: 'user', content: userText({ pos, game, cands, color }) }],
      output_config: { effort: L.elo >= 1600 ? 'medium' : 'low', format: { type: 'json_schema', schema: SCHEMA } },
    };
    if (FALLBACKS.has(model)) { req.betas = ['server-side-fallback-2026-07-01']; req.fallbacks = 'default'; }
    return req;
  }

  // Claude's answer -> { move, comment } with a legal move, or a reason it can't be used
  function parseReply(res, pos, cands) {
    if (!res) return { error: 'no reply' };
    if (res.stop_reason === 'refusal') return { error: 'declined' };
    if (res.stop_reason === 'max_tokens') return { error: 'cut off' };
    const text = (res.content || []).filter((b) => b.type === 'text').map((b) => b.text).join('');
    let out;
    try { out = JSON.parse(text); } catch (e) { return { error: 'unreadable reply' }; }
    const uci = String(out.move || '').trim().toLowerCase();
    const move = C.legalMoves(pos).find((m) => C.uci(m) === uci);
    if (!move) return { error: `illegal move ${uci || '(none)'}` };
    const comment = String(out.comment || '').replace(/\s+/g, ' ').trim().slice(0, 240);
    return { move, comment, fromList: cands.some((c) => c.uci === uci) };
  }

  // ---- the client ----
  let client = null, clientKey = '', sdk = null;
  async function getClient(key) {
    if (client && clientKey === key) return client;
    if (!sdk) sdk = await import(SDK_URL);
    const Anthropic = sdk.default || sdk.Anthropic;
    client = new Anthropic({ apiKey: key, dangerouslyAllowBrowser: true, maxRetries: 1 });
    clientKey = key;
    return client;
  }
  // a copy hosted as a Claude artifact can't reach other sites (its page blocks them)
  const hosted = () => typeof location !== 'undefined' && /claude/i.test(location.hostname || '');
  function describe(err) {
    if (!err) return 'unknown error';
    if (hosted() && !err.status) return "this hosted copy can't reach the Claude API; open the app file or the board's page";
    if (err.status === 401) return 'the API key was not accepted';
    if (err.status === 403) return 'the key has no access to this model';
    if (err.status === 404) return 'model not found';
    if (err.status === 429) return 'rate limited, try again in a minute';
    if (err.status === 529 || err.status === 503) return 'Claude is busy';
    if (err.status === 400) return 'bad request: ' + ((err.error && err.error.error && err.error.error.message) || err.message || '').slice(0, 120);
    if (/import|fetch|network|Failed/i.test(err.message || '')) return 'no internet connection';
    return (err.message || String(err)).slice(0, 120);
  }

  function enabled() { return !!(Store.s.apiKey || '').trim(); }

  // Table opponent: (pos, game) -> Promise<{ move, comment }>
  function opponent(app, level) {
    let warned = false;
    return async (pos, game) => {
      const s = Store.s, color = pos.turn;
      const t0 = Date.now();
      const cands = (CB.Brain && await CB.Brain.candidates(pos, level)) || candidates(pos, level);
      const engine = cands.find((c) => c.enginePick) || cands[0];
      if (!engine) return null;
      const fallback = (why) => {
        if (!warned) {
          warned = true;
          const msg = `Claude didn't move (${why}). ${CB.Brain && CB.Brain.active() ? 'Stockfish' : 'The built-in engine'} is playing for it.`;
          if (app && app.notice) app.notice(msg); else if (CB.UI && CB.UI.toast) CB.UI.toast(msg, 5000);
        }
        return { move: engine.move, comment: '' };
      };
      if (!enabled()) return fallback('no API key in Settings');
      let res;
      try {
        const c = await (CB.Claude._client ? Promise.resolve(CB.Claude._client) : getClient(s.apiKey.trim()));
        const req = buildRequest({ model: s.model, persona: app.persona(), color, level, bleep: s.bleep, pos, game, cands });
        res = await c.beta.messages.create(req, { timeout: 45000 });
      } catch (err) {
        return fallback(describe(err));
      }
      const out = parseReply(res, pos, cands);
      if (out.error) return fallback(out.error);
      warned = false;
      const wait = 600 - (Date.now() - t0);
      if (wait > 0) await new Promise((r) => setTimeout(r, wait));
      return { move: out.move, comment: out.comment };
    };
  }

  // ---- Tutoring: Claude as the coach ----
  // The forced mate as SAN, attacker first (the engine proves it; Claude explains it).
  function mateLine(pos, n) {
    const out = [];
    for (let left = n; left > 0; left--) {
      const m = E.findMate(pos, left);
      if (!m) break;
      out.push(C.san(pos, m)); pos = C.play(pos, m);
      if (left > 1) { const d = E.defend(pos, left - 1); if (!d) break; out.push(C.san(pos, d)); pos = C.play(pos, d); }
    }
    return out;
  }

  // kind 'hint': guide without giving the move away; kind 'why': explain the mate just played
  function buildCoachRequest({ kind, model, persona, bleep, fen, n, line, played, title, tip }) {
    const pos = C.parseFEN(fen);
    const side = pos.turn === 'w' ? 'White' : 'Black';
    const voice = persona.id === 'library'
      ? 'Be brief and plain.'
      : `Speak in the voice "${persona.name}": ${persona.tagline}`;
    const swears = persona.id === 'bongcloud'
      ? `Swearing fits this voice; wrap every swear word in [bleep:...], like [bleep:damn]. Nothing hateful.`
      : 'Keep it clean: no swearing.';
    const sys = [
      'You are the coach in a short checkmate lesson, built like a Duolingo lesson, on a physical chessboard with lights. The player is a beginner or improving player.',
      'Your words are spoken aloud by the board, so write at most 40 words of plain speech: no lists, no markdown, no emoji. Say moves in words ("queen to h7", "the knight jumps to f7"), never in notation like Qh7.',
      voice,
      swears,
    ].join('\n');
    const facts = [
      `Lesson: ${title}. ${tip || ''}`.trim(),
      `Puzzle position (FEN): ${fen}`,
      `${side} to move and mate in ${n}.`,
      `The forced line the engine found: ${line.join(' ')}`,
    ];
    let ask;
    if (kind === 'why') {
      facts.push(`The player solved it with: ${played.join(' ')}`);
      ask = 'In one or two sentences, explain why this mate works: which squares the king lacks and what each piece does. Praise briefly.';
    } else {
      if (played && played.length) facts.push(`Moves played so far in this puzzle: ${played.join(' ')}`);
      ask = 'Give the player a hint in one or two sentences: point at the idea (which piece, which squares the king cannot reach, what a check would do), as a coach asking a leading question. Do not say the move itself or its target square.';
    }
    const req = {
      model, max_tokens: 16000, system: sys,
      messages: [{ role: 'user', content: facts.join('\n') + '\n\n' + ask }],
      output_config: { effort: 'low' },
    };
    if (FALLBACKS.has(model)) { req.betas = ['server-side-fallback-2026-07-01']; req.fallbacks = 'default'; }
    return req;
  }

  // -> spoken text; throws an Error with a plain message when Claude can't answer
  async function coach(opts) {
    const s = Store.s;
    if (!enabled()) throw new Error('add a Claude API key in Settings');
    let res;
    try {
      const c = await (CB.Claude._client ? Promise.resolve(CB.Claude._client) : getClient(s.apiKey.trim()));
      res = await c.beta.messages.create(buildCoachRequest(Object.assign({ model: s.model, bleep: s.bleep }, opts)), { timeout: 45000 });
    } catch (err) { throw new Error(describe(err)); }
    if (res.stop_reason === 'refusal') throw new Error('Claude declined');
    const text = (res.content || []).filter((b) => b.type === 'text').map((b) => b.text).join(' ').replace(/\s+/g, ' ').trim();
    if (!text) throw new Error('no answer');
    return text.slice(0, 400);
  }

  // ---- Settings panel ----
  function settings(app) {
    const { h } = CB.UI, s = Store.s;
    const wrap = h('div', {});
    wrap.appendChild(h('div', { class: 'panel-title' }, 'Claude'));
    wrap.appendChild(h('p', { class: 'dim small' },
      'To play Claude in Bot Lover and ask it for help in Tutoring, paste a Claude API key. Create one in the Claude Console (platform.claude.com, API keys). ' +
      'The key stays in this browser and goes only to the Claude API; each Claude move or explanation is one small request billed to that key.'));
    if (hosted()) wrap.appendChild(h('div', { class: 'notice' }, "This hosted copy can't reach the Claude API or a real board: it is a demo. Open chessboard.html on your computer or phone, or the board's own page, to play Claude."));
    const status = h('div', { class: 'dim small', id: 'claude-status' }, enabled() ? 'A key is saved.' : 'No key saved.');
    const input = h('input', { type: 'password', autocomplete: 'off', placeholder: 'sk-ant-…', value: s.apiKey || '',
      onchange: (e) => { Store.set('apiKey', e.target.value.trim()); client = null; status.textContent = enabled() ? 'Key saved.' : 'No key saved.'; } });
    wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'API key'), CB.UI.secret(input, 'key')));
    wrap.appendChild(h('div', { class: 'field' }, h('label', {}, 'Model'),
      h('select', { onchange: (e) => Store.set('model', e.target.value) },
        MODELS.map(([id, label]) => h('option', { value: id, selected: id === s.model }, label)))));
    wrap.appendChild(h('div', { class: 'row wrap' },
      h('button', { class: 'btn', onclick: async () => {
        Store.set('apiKey', input.value.trim());
        if (!enabled()) { status.textContent = 'Paste a key first.'; return; }
        status.textContent = 'Checking…';
        try {
          const c = await getClient(Store.s.apiKey);
          const page = await c.models.list();
          const ids = (page.data || []).map((m) => m.id);
          status.textContent = ids.includes(Store.s.model) ? `Key works. ${modelLabel(Store.s.model)} is available.` : `Key works, but ${Store.s.model} isn't listed for it.`;
        } catch (err) { status.textContent = 'Not working: ' + describe(err) + '.'; }
      } }, 'Check key'),
      h('button', { class: 'btn', onclick: () => { Store.set('apiKey', ''); input.value = ''; client = null; status.textContent = 'Key removed from this browser.'; } }, 'Forget key')));
    wrap.appendChild(status);
    return wrap;
  }

  CB.Claude = { opponent, settings, enabled, candidates, buildRequest, parseReply, system, userText, modelName, modelLabel, MODELS, SDK_URL, describe, hosted,
    mateLine, buildCoachRequest, coach, _client: null };
})();
