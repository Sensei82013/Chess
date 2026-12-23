/* Settings and progress, kept in the browser (localStorage). The API key never
 * leaves this browser except in requests to the AI service the user picks. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};
  const KEY = 'chessboard.app';

  const DEFAULTS = {
    schema: 1,
    onboarded: false,
    tourDone: false,
    settings: {
      persona: 'pbp', chattiness: 2, bleep: true, voice: true, voiceName: '', naturalVoice: false, speaker: 'board', volume: 0.9,
      brightness: 0.9, pieceSet: 'pixel', flip: false, autoQueen: true, showDanger: true,
      playerName: 'You', boardName: 'CHESSBOARD', ledTheme: 'classic', winShow: 'classic',
      engine: 'stockfish', botLevel: 4, botBrain: 'engine', botColor: 'w', apiKey: '', model: 'claude-sonnet-5-5',
      bongUnlocked: false, autoOpp: false, idleReminder: 60,
      friendName: 'Alex', reminderMins: 240, quietFrom: 22, quietTo: 8,
    },
    progress: { xp: 0, streak: 0, lastDay: '', hearts: 5, heartsAt: 0, lessons: {}, missed: [] },
    games: [],
    secrets: {},
  };

  const clone = (o) => JSON.parse(JSON.stringify(o));
  function merge(base, over) {
    if (!over || typeof over !== 'object') return base;
    for (const k of Object.keys(base)) {
      if (!(k in over)) continue;
      if (base[k] && typeof base[k] === 'object' && !Array.isArray(base[k])) base[k] = merge(base[k], over[k]);
      else base[k] = over[k];
    }
    // keep keys the defaults don't know (lesson ids and so on)
    for (const k of Object.keys(over)) if (!(k in base)) base[k] = over[k];
    return base;
  }

  const mem = {};
  const ls = {
    get: (k) => { try { return globalThis.localStorage ? localStorage.getItem(k) : mem[k] || null; } catch (e) { return mem[k] || null; } },
    set: (k, v) => { try { if (globalThis.localStorage) localStorage.setItem(k, v); else mem[k] = v; } catch (e) { mem[k] = v; } },
    del: (k) => { try { if (globalThis.localStorage) localStorage.removeItem(k); } catch (e) { /* */ } delete mem[k]; },
  };

  const Store = {
    key: KEY,
    data: clone(DEFAULTS),
    load() {
      let saved = null;
      try { saved = JSON.parse(ls.get(this.key) || 'null'); } catch (e) { saved = null; }
      this.data = merge(clone(DEFAULTS), saved);
      // older versions: the emoji-font pieces are now the 8-bit ones
      if (this.data.settings.pieceSet === 'glyph') this.data.settings.pieceSet = 'pixel';
      return this.data;
    },
    save() { ls.set(this.key, JSON.stringify(this.data)); },
    get s() { return this.data.settings; },
    set(key, value) { this.data.settings[key] = value; this.save(); },
    reset() { ls.del(this.key); this.data = clone(DEFAULTS); },
    DEFAULTS,
  };

  CB.Store = Store;
})();
