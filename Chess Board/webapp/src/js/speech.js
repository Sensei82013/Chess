/* Spoken words: SAN to "Knight to g4", the board speaker's word list, and the
 * phone's voice (speech synthesis) with bleeps. The pure parts run without a DOM. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};
  const PIECE = { K: 'King', Q: 'Queen', R: 'Rook', B: 'Bishop', N: 'Knight' };

  function sanToWords(san) {
    if (!san) return '';
    let s = san.replace(/[!?]/g, '');
    let tail = '';
    if (s.endsWith('#')) { tail = ', checkmate'; s = s.slice(0, -1); }
    else if (s.endsWith('+')) { tail = ', check'; s = s.slice(0, -1); }
    if (s === 'O-O') return 'Castles kingside' + tail;
    if (s === 'O-O-O') return 'Castles queenside' + tail;
    let promo = '';
    const pm = s.match(/=([QRBN])$/);
    if (pm) { promo = ', promotes to ' + PIECE[pm[1]].toLowerCase(); s = s.slice(0, -2); }
    const m = s.match(/^([KQRBN])?([a-h])?([1-8])?(x)?([a-h][1-8])$/);
    if (!m) return san;
    const [, piece, fromFile, fromRank, takes, to] = m;
    let words;
    if (piece) {
      const from = (fromFile || '') + (fromRank || '');
      words = PIECE[piece] + (from ? ' from ' + from : '') + (takes ? ' takes ' : ' to ') + to;
    } else {
      words = takes ? fromFile + ' pawn takes ' + to : 'Pawn to ' + to;
    }
    return words + promo + tail;
  }

  // The words the board speaker needs as clips in flash to say any move.
  const CLIP_WORDS = ['king', 'queen', 'rook', 'bishop', 'knight', 'pawn', 'to', 'takes', 'from',
    'a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', '1', '2', '3', '4', '5', '6', '7', '8',
    'castles', 'kingside', 'queenside', 'promotes', 'check', 'checkmate', 'stalemate', 'draw',
    'your move', 'white wins', 'black wins',
    'white', 'black', 'take the', 'piece', 'off'];
  // Said whole, in every voice (kind "line" in the board's voice pack)
  const SETUP_CLEAR = 'Take the pieces off the red squares.';   // setting up: "Black king to a1", "Take the black king off e1"

  // "[bleep:word]" marks a swear. Returns [{text}|{bleep, word}] segments.
  function segments(line) {
    const out = [], re = /\[bleep:([^\]]+)\]/g;
    let last = 0, m;
    while ((m = re.exec(line))) {
      if (m.index > last) out.push({ text: line.slice(last, m.index) });
      out.push({ bleep: true, word: m[1] });
      last = re.lastIndex;
    }
    if (last < line.length) out.push({ text: line.slice(last) });
    return out;
  }
  // Text for the screen: swears starred out when bleeping
  function display(line, bleep = true) {
    return segments(line).map((s) => (s.bleep ? (bleep ? s.word[0] + '*'.repeat(Math.max(2, s.word.length - 1)) : s.word) : s.text)).join('');
  }

  // ---- Phone voice (browser only) ----
  let audio = null, queue = Promise.resolve(), muted = false;
  // Browsers start audio only after a tap; open the audio on the first one, so a voice
  // line that arrives later (the bot's move, a friend's) still plays
  if (globalThis.document && document.addEventListener) {
    const unlock = () => {
      try { audio = audio || new (globalThis.AudioContext || globalThis.webkitAudioContext)(); if (audio.state === 'suspended') audio.resume(); } catch (e) { /* */ }
    };
    document.addEventListener('pointerdown', unlock, { once: true, capture: true });
    document.addEventListener('keydown', unlock, { once: true, capture: true });
  }
  const synth = () => (typeof speechSynthesis !== 'undefined' ? speechSynthesis : null);

  function beep(ms = 260, freq = 1000, vol = 0.25) {
    return new Promise((res) => {
      try {
        audio = audio || new (globalThis.AudioContext || globalThis.webkitAudioContext)();
        const o = audio.createOscillator(), g = audio.createGain();
        o.type = 'sine'; o.frequency.value = freq; g.gain.value = vol;
        o.connect(g); g.connect(audio.destination);
        o.start(); o.stop(audio.currentTime + ms / 1000);
        o.onended = res;
      } catch (e) { res(); }
    });
  }

  // Short tones for board events (also what the board's beep n plays)
  function chime(kind, vol = 0.18) {
    const seq = { move: [[660, 70]], capture: [[440, 60], [330, 90]], check: [[880, 90], [880, 90]],
      win: [[523, 120], [659, 120], [784, 120], [1047, 260]], lose: [[392, 160], [330, 160], [262, 300]],
      wrong: [[200, 220]], ok: [[784, 80], [1047, 120]], nudge: [[988, 80], [1319, 120]], start: [[392, 90], [523, 90], [659, 140]] }[kind] || [[660, 70]];
    return seq.reduce((p, [f, ms]) => p.then(() => beep(ms, f, vol)), Promise.resolve());
  }

  // ---- choosing a voice (pure: works on any list of {name, lang, localService}) ----
  // Browsers ship robotic voices first. The good ones are the neural/cloud voices:
  // Edge's "... Online (Natural)", Chrome's "Google ...", Apple's Premium/Enhanced.
  const FEMALE = /\b(zira|aria|jenny|michelle|ana|libby|sonia|maisie|natasha|clara|emma|ava|samantha|allison|susan|karen|moira|tessa|fiona|victoria|serena|kate|joanna|salli|kimberly|ivy|kendra|amy|nicole|olivia|female|woman)\b/i;
  const MALE = /\b(david|mark|guy|davis|tony|jason|eric|christopher|roger|steffan|andrew|brian|ryan|thomas|william|daniel|alex|fred|tom|aaron|arthur|oliver|gordon|rishi|evan|nathan|matthew|joey|justin|russell|male|man)\b/i;
  function voiceScore(v) {
    const n = v.name || '';
    let s = 0;
    if (/^en([-_]|$)/i.test(v.lang || '')) s += 100; else return -1;
    if (/natural|neural/i.test(n)) s += 60;
    else if (/online/i.test(n)) s += 45;
    else if (/premium|enhanced|siri/i.test(n)) s += 50;
    else if (/^google/i.test(n)) s += 40;
    if (/compact|espeak|robot|novelty|whisper|bells|bubbles|zarvox|trinoids|albert|bad news|boing|cellos|organ|jester|superstar|wobble|hysterical/i.test(n)) s -= 80;
    if (/en[-_](us|gb)/i.test(v.lang || '')) s += 5;
    return s;
  }
  const genderOf = (v) => (FEMALE.test(v.name) ? 'f' : MALE.test(v.name) ? 'm' : '');
  // The best voice for a personality's wish {gender: 'f'|'m', accent: 'GB'|'US'|'AU'...}
  function chooseVoice(voices, want = {}, name = '') {
    if (name) { const v = voices.find((x) => x.name === name); if (v) return v; }
    let best = null, bestS = -1;
    for (const v of voices) {
      let s = voiceScore(v);
      if (s < 0) continue;
      if (want.gender && genderOf(v) === want.gender) s += 25;
      if (want.accent && new RegExp('[-_]' + want.accent + '$', 'i').test(v.lang)) s += 12;
      if (s > bestS) { best = v; bestS = s; }
    }
    return best || voices[0] || null;
  }
  // Big pitch shifts make every engine sound robotic: keep them gentle
  const gentle = (x, lo, hi) => Math.min(hi, Math.max(lo, x || 1));

  function pickVoice(name, want) {
    const s = synth(); if (!s) return null;
    return chooseVoice(s.getVoices(), want, name);
  }

  // ---- Natural voices: Kokoro-82M (Apache 2.0), run in the browser ----
  // The library (2 MB) comes from jsDelivr and the model from Hugging Face the first time;
  // the browser caches both, so later visits load from disk and work offline. With a
  // graphics chip (WebGPU) the full-precision model (~330 MB) runs about 3x faster than
  // real time; without one the 8-bit model (~90 MB) runs on the CPU, about 2x slower
  // than real time (measured on an Intel laptop). Half precision gave NaN audio on
  // WebGPU, so it isn't used. Anything that fails falls back to the browser's voices.
  const KOKORO_URL = 'https://cdn.jsdelivr.net/npm/kokoro-js@1.2.1/dist/kokoro.web.js';
  const KOKORO_MODEL = 'onnx-community/Kokoro-82M-v1.0-ONNX';
  // Some browsers (the desktop app's, at least) refuse one cache entry over ~300 MB, so
  // the 326 MB GPU model would download again on every visit. This stores big files in
  // parts under the library's own cache and puts them back together when it asks.
  const PART = 96e6;
  function chunkedCaches() {
    const cs = globalThis.caches;
    if (!cs || cs.__cbChunked) return;
    const open = cs.open.bind(cs);
    cs.open = async (name) => {
      const c = await open(name);
      if (name !== 'transformers-cache') return c;
      return {
        keys: (...a) => c.keys(...a), delete: (...a) => c.delete(...a),
        async match(key) {
          const k = String(key && key.url || key);
          const hit = await c.match(k);
          if (hit) return hit;
          const man = await c.match(k + '?cbparts');
          if (!man) return undefined;
          const { n, headers } = await man.json();
          const parts = [];
          for (let i = 0; i < n; i++) { const r = await c.match(k + '?cbpart=' + i); if (!r) return undefined; parts.push(await r.blob()); }
          return new Response(new Blob(parts), { headers });
        },
        async put(key, res) {
          const k = String(key && key.url || key);
          const buf = new Uint8Array(await res.arrayBuffer());
          if (buf.length <= 2 * PART) return c.put(k, new Response(buf, { headers: res.headers }));
          const n = Math.ceil(buf.length / PART);
          for (let i = 0; i < n; i++) await c.put(k + '?cbpart=' + i, new Response(buf.subarray(i * PART, (i + 1) * PART)));
          const headers = {}; res.headers.forEach((v, h) => { headers[h] = v; });
          return c.put(k + '?cbparts', new Response(JSON.stringify({ n, headers })));   // (the cache ignores #fragments, so parts go in the query)
        },
      };
    };
    cs.__cbChunked = true;
  }

  const Natural = {
    status: 'off', progress: 0, error: '', tts: null, device: '', listeners: new Set(), cache: new Map(),
    on(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); },
    emit() { for (const fn of this.listeners) { try { fn(this); } catch (e) { /* */ } } },
    ready() { return this.status === 'ready' && !!this.tts; },
    load() {
      if (this.loading) return this.loading;
      this.status = 'loading'; this.progress = 0; this.error = ''; this.emit();
      const files = {};
      const progress_callback = (p) => {
        if (p && p.status === 'progress' && p.total) {
          files[p.file] = [p.loaded || 0, p.total];
          let got = 0, all = 0;
          for (const [g, t] of Object.values(files)) { got += g; all += t; }
          this.progress = all ? got / all : 0; this.emit();
        }
      };
      this.loading = (async () => {
        try {
          chunkedCaches();
          const lib = await import(KOKORO_URL);
          let gpu = false;
          try { gpu = !!(globalThis.navigator && navigator.gpu && await navigator.gpu.requestAdapter()); } catch (e) { gpu = false; }
          this.device = gpu ? 'webgpu' : 'wasm';
          try {
            this.tts = await lib.KokoroTTS.from_pretrained(KOKORO_MODEL, gpu ? { dtype: 'fp32', device: 'webgpu', progress_callback } : { dtype: 'q8', device: 'wasm', progress_callback });
          } catch (e) {
            if (!gpu) throw e;
            this.device = 'wasm';
            this.tts = await lib.KokoroTTS.from_pretrained(KOKORO_MODEL, { dtype: 'q8', device: 'wasm', progress_callback });
          }
          await this.tts.generate('Ready.', { voice: 'af_heart' });   // compiles the GPU shaders once, not on the first real line
          this.status = 'ready'; this.progress = 1;
        } catch (e) {
          this.status = 'failed'; this.error = (e && e.message) || String(e); this.tts = null; this.loading = null;
        }
        this.emit();
        return this.ready();
      })();
      return this.loading;
    },
    // One sentence as an AudioBuffer (cached)
    async render(text, voice, speed) {
      const key = voice + '|' + speed + '|' + text;
      let buf = this.cache.get(key);
      if (buf) return buf;
      audio = audio || new (globalThis.AudioContext || globalThis.webkitAudioContext)();
      const out = await this.tts.generate(text, { voice, speed });
      const pcm = out.audio;
      for (let i = 0; i < pcm.length; i++) { const v = pcm[i]; pcm[i] = isFinite(v) ? Math.max(-1, Math.min(1, v)) : 0; }
      buf = audio.createBuffer(1, pcm.length, out.sampling_rate);
      buf.copyToChannel(pcm, 0);
      this.cache.set(key, buf);
      if (this.cache.size > 120) this.cache.delete(this.cache.keys().next().value);
      return buf;
    },
    // Speak text, a sentence at a time: the next sentence renders while this one plays
    async speak(text, voice = 'af_heart', speed = 1, volume = 1) {
      const parts = splitSentences(text);
      let next = this.render(parts[0], voice, speed);
      for (let i = 0; i < parts.length; i++) {
        const buf = await next;
        if (i + 1 < parts.length) next = this.render(parts[i + 1], voice, speed);
        await this.play(buf, volume);
      }
    },
    async play(buf, volume) {
      if (audio.state === 'suspended') { try { await audio.resume(); } catch (e) { /* */ } }
      return new Promise((res) => {
        const src = audio.createBufferSource(), g = audio.createGain();
        g.gain.value = volume;
        src.buffer = buf; src.connect(g); g.connect(audio.destination);
        src.onended = res;
        this.playing = src;
        src.start();
        setTimeout(res, buf.duration * 1000 + 800);
      });
    },
    stop() { try { if (this.playing) this.playing.stop(); } catch (e) { /* */ } this.playing = null; },
  };

  // Sentences, for rendering a long line in pieces (short ones stay whole)
  function splitSentences(text) {
    const out = [];
    for (const s of String(text).split(/(?<=[.!?…])\s+/)) {
      if (!s.trim()) continue;
      if (out.length && (out[out.length - 1].length < 12 || s.length < 12)) out[out.length - 1] += ' ' + s;
      else out.push(s);
    }
    return out.length ? out : [String(text)];
  }

  async function sayOne(text, opt) {
    if (opt.natural && opt.kokoro && Natural.ready() && text.trim()) {
      try { return await Natural.speak(text, opt.kokoro, Math.min(1.3, Math.max(0.75, opt.rate || 1)), opt.volume == null ? 1 : opt.volume); }
      catch (e) { /* fall through to the browser voice */ }
    }
    return sayBrowser(text, opt);
  }
  function sayBrowser(text, opt) {
    return new Promise((res) => {
      const s = synth();
      if (!s || !text.trim()) return res();
      const u = new SpeechSynthesisUtterance(text);
      const v = pickVoice(opt.voice, opt.want); if (v) { u.voice = v; u.lang = v.lang; }
      u.rate = gentle(opt.rate, 0.8, 1.25); u.pitch = gentle(opt.pitch, 0.9, 1.1); u.volume = opt.volume == null ? 1 : opt.volume;
      let done = false; const finish = () => { if (!done) { done = true; res(); } };
      u.onend = finish; u.onerror = finish;
      setTimeout(finish, 1500 + text.length * 120);   // some browsers never fire onend
      s.speak(u);
    });
  }

  // Speak a line with bleeps; queued so lines never overlap.
  function say(line, opt = {}) {
    if (muted || opt.silent) return queue;
    queue = queue.then(async () => {
      for (const seg of segments(line)) {
        if (seg.bleep) { if (opt.bleep === false) await sayOne(seg.word, opt); else await beep(280, 1000, 0.2 * (opt.volume == null ? 1 : opt.volume)); }
        else await sayOne(seg.text, opt);
      }
    });
    return queue;
  }
  function stop() { const s = synth(); if (s) s.cancel(); Natural.stop(); queue = Promise.resolve(); }
  function setMuted(m) { muted = m; if (m) stop(); }

  CB.Speech = { sanToWords, CLIP_WORDS, SETUP_CLEAR, segments, display, say, stop, beep, chime, setMuted, chooseVoice, voiceScore, genderOf, Natural, KOKORO_URL, KOKORO_MODEL, splitSentences,
    voices: () => (synth() ? synth().getVoices() : []) };
})();
