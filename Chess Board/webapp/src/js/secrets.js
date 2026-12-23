/* Hidden unlockables, like the characters and karts of a racing game: extra
 * commentary voices, a piece set and win light shows. Nothing in the app says
 * how to find one; they spread by word of mouth (the list for the designers is
 * webapp/SECRETS.md). Found ones are kept in the browser. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};
  const C = CB.Chess;

  // kind: voice (a commentary persona of the same id), pieces (a piece set), show (a win light show)
  const LIST = [
    { id: 'bongcloud', kind: 'voice', name: 'Full Bongcloud', icon: 'cloud' },
    { id: 'holyhell', kind: 'voice', name: 'Holy Hell', icon: 'burst' },
    { id: 'speedrun', kind: 'voice', name: 'Speedrunner', icon: 'clock' },
    { id: 'stable', kind: 'voice', name: 'Stable Hand', icon: 'horseshoe' },
    { id: 'opera', kind: 'voice', name: 'Opera Box', icon: 'monocle' },
    { id: 'nightowl', kind: 'voice', name: 'Night Owl', icon: 'moon' },
    { id: 'ghost', kind: 'pieces', name: 'Ghost pieces', icon: 'ghost' },
    { id: 'stampede', kind: 'show', name: 'Stampede', icon: 'N' },
    { id: 'rainbow', kind: 'show', name: 'Rainbow Run', icon: 'star' },
  ];
  const byId = Object.fromEntries(LIST.map((x) => [x.id, x]));
  const KIND = { voice: 'commentary voice', pieces: 'piece set', show: 'win light show' };

  const Secrets = {
    LIST, byId, KIND,
    store() { const d = CB.Store.data; if (!d.secrets || typeof d.secrets !== 'object') d.secrets = {}; return d.secrets; },
    has(id) { return !!this.store()[id] || (id === 'bongcloud' && !!CB.Store.s.bongUnlocked); },
    found() { return LIST.filter((x) => this.has(x.id)); },
    // Returns true the first time
    unlock(id, app) {
      if (!byId[id] || this.has(id)) return false;
      this.store()[id] = new Date().toISOString();
      if (id === 'bongcloud') CB.Store.s.bongUnlocked = true;
      CB.Store.save();
      if (app && app.onSecret) app.onSecret(byId[id]);
      return true;
    },
    lockAll() { CB.Store.data.secrets = {}; CB.Store.s.bongUnlocked = false; CB.Store.save(); },
    unlockAll() { for (const x of LIST) this.store()[x.id] = this.store()[x.id] || new Date().toISOString(); CB.Store.s.bongUnlocked = true; CB.Store.save(); },

    // After every move. by: 'user' or the opponent's kind; mode: the table's mode.
    afterMove(game, entry, by, mode) {
      const out = [], sans = game.history.map((e) => e.san), m = entry.move;
      const mine = by === 'user' || mode === 'face';
      if ((sans[0] === 'e4' && sans[1] === 'e5' && sans[2] === 'Ke2') || (sans[1] === 'e5' && sans[3] === 'Ke7')) out.push('bongcloud');
      if (mine && m.flag === 'ep') out.push('holyhell');
      if (mine && m.promo === 'n') out.push('stable');
      const b = game.pos.b;
      if (['d4', 'e4', 'd5', 'e5'].every((s) => (b[C.sqIndex(s)] || '').toLowerCase() === 'n')) out.push('stampede');
      return out;
    },
    // When a game ends. userWon: the player (or either side face to face) gave mate.
    afterGame(game, { mode, userWon, level, now = new Date() }) {
      const out = [], status = game.status();
      if (status === 'mate' && userWon) {
        const winner = C.other(game.pos.turn);
        const movesByWinner = game.history.filter((e) => C.colorOf(e.move.piece) === winner).length;
        if (movesByWinner <= 4) out.push('speedrun');
        if (mode === 'bot' && level >= 8) out.push('rainbow');
      }
      if (status === 'stalemate') out.push('ghost');
      if (game.history.length >= 2 && now.getHours() < 4) out.push('nightowl');
      return out;
    },
    afterPuzzle(puzzle) { return puzzle && /opera/i.test(puzzle.name || '') ? ['opera'] : []; },
  };

  CB.Secrets = Secrets;
})();
