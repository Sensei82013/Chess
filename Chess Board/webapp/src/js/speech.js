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
    'your move', 'white wins', 'black wins'];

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

  function pickVoice(name) {
    const s = synth(); if (!s) return null;
    const voices = s.getVoices();
    return voices.find((v) => v.name === name) || voices.find((v) => /^en(-|_)/i.test(v.lang)) || voices[0] || null;
  }

  function sayOne(text, opt) {
    return new Promise((res) => {
      const s = synth();
      if (!s || !text.trim()) return res();
      const u = new SpeechSynthesisUtterance(text);
      const v = pickVoice(opt.voice); if (v) u.voice = v;
      u.rate = opt.rate || 1; u.pitch = opt.pitch || 1; u.volume = opt.volume == null ? 1 : opt.volume;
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
  function stop() { const s = synth(); if (s) s.cancel(); queue = Promise.resolve(); }
  function setMuted(m) { muted = m; if (m) stop(); }

  CB.Speech = { sanToWords, CLIP_WORDS, segments, display, say, stop, beep, chime, setMuted,
    voices: () => (synth() ? synth().getVoices() : []) };
})();
