/* First-run setup. The box and the manual carry the first steps (put it
 * together, plug it in, scan the QR code); the app takes over from there:
 * connect the device if it isn't yet, find the tiles, check the lights, home
 * Wi-Fi, names, set up the pieces, then the offer of the board tutorial. */
(function () {
  const CB = globalThis.CB;
  const { h, $, toast } = CB.UI;
  const C = CB.Chess, Store = CB.Store, Pix = CB.Pix;
  const TILES = [['A5-D8', 0, 0], ['E5-H8', 224, 0], ['A1-D4', 0, 224], ['E1-H4', 224, 224]];
  const SSID = 'CHESSBOARD', PASS = 'chessboard';

  const Onboarding = {
    start(app) {
      this.app = app; this.i = 0; this.real = app.link && app.link.kind === 'real'; this.connected = this.real;
      this.wifi = { list: null, pick: '', joined: '' };
      this.tiles = null;
      this.show();
    },
    close(done = true) {
      this.stopTimer();
      $('#overlay').innerHTML = ''; $('#overlay').className = '';
      this.app.ledShow(null);
      if (done) { Store.data.onboarded = true; Store.save(); }
      if (this.app.table.setup) { this.app.table.setup = null; this.app.table.newGame({ quiet: true }); }
    },
    steps() {
      // served by the board itself: the device is already connected
      return [this.welcome, !this.real && this.connect, this.tilesStep, this.lights, this.homeWifi, this.names, this.pieces, this.done].filter(Boolean);
    },
    stopTimer() { clearInterval(this.timer); this.timer = null; },
    show() {
      this.stopTimer();
      const steps = this.steps(), step = steps[this.i];
      // steps that use the board itself leave it bright and tappable
      const see = step === this.lights || step === this.pieces || step === this.connect;
      const ov = $('#overlay'); ov.className = 'wizard-wrap' + (see ? ' see' : ''); ov.innerHTML = '';
      const body = step.call(this);
      const dots = h('div', { class: 'dots' }, steps.map((_, k) => h('span', { class: k === this.i ? 'on' : k < this.i ? 'done' : '' })));
      ov.appendChild(h('div', { class: 'wizard panel' },
        h('div', { class: 'row' }, h('div', { class: 'eyebrow' }, `SETUP ${String(this.i + 1).padStart(2, '0')}/${String(steps.length).padStart(2, '0')}`), dots,
          h('button', { class: 'btn tiny ghost', onclick: () => this.close(true) }, 'Skip setup')),
        body));
    },
    next() { this.i = Math.min(this.i + 1, this.steps().length - 1); this.show(); },
    back() { this.i = Math.max(0, this.i - 1); this.show(); },
    nav(nextLabel = 'Next', { disabled = false, onNext } = {}) {
      return h('div', { class: 'row end' },
        this.i > 0 && h('button', { class: 'btn ghost', onclick: () => this.back() }, 'Back'),
        h('button', { class: 'btn primary', disabled, onclick: () => (onNext ? onNext() : this.next()) }, nextLabel));
    },
    ok(text) { return h('div', { class: 'okline with-icon' }, text ? h('span', { html: Pix.svg('check', { px: 12 }) }) : '', text ? h('span', {}, text) : ''); },

    welcome() {
      return h('div', {},
        h('h2', {}, 'Hello. Let’s wake up your board.'),
        h('p', {}, 'A few minutes: connect, check the tiles and the lights, join your Wi-Fi, set up the pieces. Then pick a game: a friend across the world, a bot that talks back, or lessons.'),
        h('div', { class: 'choice' },
          h('button', { class: 'mode-card c-target', onclick: () => { this.demo = false; this.next(); } }, h('div', { class: 'mode-icon', html: Pix.svg('board', { px: 22 }) }), h('div', {}, h('div', { class: 'mode-name' }, 'I have my board'), h('div', { class: 'mode-blurb' }, 'Set it up for real.'))),
          h('button', { class: 'mode-card c-bot', onclick: () => { this.demo = true; this.next(); } }, h('div', { class: 'mode-icon', html: Pix.svg('eye', { px: 22 }) }), h('div', {}, h('div', { class: 'mode-name' }, 'Just looking'), h('div', { class: 'mode-blurb' }, 'Walk through it with the demo board on screen.')))));
    },

    connect() {
      const ssid = (this.app.link && this.app.link.ssid) || SSID;
      const qr = h('div', { class: 'qr', html: CB.QR.svg(CB.QR.wifi(ssid, PASS)) });
      return h('div', {},
        h('h2', {}, 'Connect your device'),
        h('p', {}, 'Plug the board in first: the USB-C socket on the A1-D4 edge, with a 5 V / 3 A charger. It makes its own Wi-Fi network, ', h('code', {}, ssid), ', until it knows yours.'),
        this.rippleNote(),
        h('div', { class: 'methods' },
          h('div', { class: 'method' }, h('b', {}, '1 · QR code'),
            h('div', { class: 'row' }, qr, h('div', { class: 'small' }, 'Point a phone camera at this code (it’s on the box and in the manual too). The phone joins ', h('code', {}, ssid), ' and this app opens on it by itself.'))),
          h('div', { class: 'method' }, h('b', {}, '2 · Join the network'),
            h('div', { class: 'small' }, 'On a computer or a phone: join the Wi-Fi network ', h('code', {}, ssid), ' (password ', h('code', {}, PASS), '), then open ', h('code', {}, 'http://192.168.4.1'), '.')),
          h('div', { class: 'method dim' }, h('b', {}, '3 · USB cable or Bluetooth'), h('div', { class: 'small' }, 'Chrome or Edge, through Improv Wi-Fi. Arrives with a firmware update.'))),
        this.ok(this.connected ? `Connected to ${ssid}` : ''),
        h('div', { class: 'row end' },
          h('button', { class: 'btn ghost', onclick: () => this.back() }, 'Back'),
          !this.connected && h('button', { class: 'btn', onclick: () => { this.connected = true; CB.Speech.chime('ok', 0.15); this.show(); } }, 'Demo: pretend I joined'),
          h('button', { class: 'btn primary', disabled: !this.connected, onclick: () => this.next() }, 'Next')));
    },

    // Tile A1-D4 asks each tile's expander over the link post: the ones that answer are in
    tilesStep() {
      const L = this.app.link;
      const pic = h('div', { class: 'tiles-diagram tilecheck', html: tilesSVG(this.tiles) });
      const msg = h('div', {});
      const next = h('button', { class: 'btn primary', disabled: !this.tilesOk(), onclick: () => this.next() }, 'Next');
      const anyway = h('button', { class: 'btn ghost', onclick: () => this.next() }, 'Continue anyway');
      const draw = () => {
        pic.innerHTML = tilesSVG(this.tiles);
        msg.innerHTML = '';
        const miss = this.tiles ? this.tiles.filter((t) => !t.present) : null;
        if (!miss) msg.appendChild(h('p', { class: 'dim' }, 'Asking the tiles…'));
        else if (!miss.length) { msg.appendChild(this.ok('All 4 tiles found.')); next.disabled = false; anyway.style.display = 'none'; }
        else {
          next.disabled = true; anyway.style.display = '';
          const names = miss.map((t) => t.name).join(', ');
          msg.appendChild(h('p', { class: 'miss' }, `${miss.length === 1 ? 'Tile' : 'Tiles'} ${names} ${miss.length === 1 ? 'isn’t' : 'aren’t'} answering.`));
          msg.appendChild(h('ol', { class: 'setup-list' },
            h('li', {}, 'Unplug the USB cable (never lift a tile with it plugged in).'),
            h('li', {}, `Lift ${miss.length === 1 ? 'that tile' : 'those tiles'} and set ${miss.length === 1 ? 'it' : 'them'} down again, flat on the centre post: the magnet pulls it onto the spring pins.`),
            h('li', {}, 'Plug the cable back in. This page looks again by itself.')));
        }
      };
      const poll = async () => {
        try {
          const s = await L.state();
          const known = Object.fromEntries((s.tiles || []).map((t) => [t.name, !!t.present]));
          this.tiles = TILES.map(([name]) => ({ name, present: !!known[name] }));
        } catch (e) { /* the board restarts while plugged back in: keep the last answer */ }
        draw();
      };
      setTimeout(() => { poll(); this.timer = setInterval(poll, 1500); }, 0);
      draw();
      return h('div', {},
        h('h2', {}, 'Your four tiles'),
        h('p', {}, 'Tile A1-D4, the one with the USB-C socket, checks the other three through the centre post.'),
        this.real && h('p', { class: 'small' }, 'When it was plugged in, red rings should have rippled out from the USB-C socket across every tile. ',
          h('button', { class: 'btn tiny ghost', onclick: () => this.app.ledShow('ripple') }, 'Ripple again')),
        pic, msg,
        L.kind === 'demo' && h('button', { class: 'btn tiny ghost', onclick: () => { const miss = L.missing.has('E5-H8'); L.setTilePresent('E5-H8', miss); this.tiles = null; poll(); } }, 'Demo: unplug or replug E5-H8'),
        h('details', {}, h('summary', {}, 'How it goes together'),
          h('ul', { class: 'setup-list' },
            h('li', {}, 'The 4 base corners join with their magnets (south-west first, then south-east and north-west, then north-east).'),
            h('li', {}, 'Each tile drops into its corner. A1-D4, with the USB-C socket, goes in the south-west, on White’s left.'),
            h('li', {}, 'No tools: magnets pull each tile down onto the spring pins of the centre post.'))),
        h('div', { class: 'row end' }, h('button', { class: 'btn ghost', onclick: () => this.back() }, 'Back'), anyway, next));
    },
    // What the board does when it gets power, with the same ripple on the screen's board
    rippleNote() {
      setTimeout(() => this.app.ledShow('ripple'), 300);
      return h('p', { class: 'small' }, 'When it has power, red rings ripple out from the USB-C socket across the board. If they stop short or keep starting over, push the plug in until it clicks, or try another cable or charger. ',
        h('button', { class: 'btn tiny ghost', onclick: () => this.app.ledShow('ripple') }, 'Show me'));
    },
    tilesOk() { return !!this.tiles && this.tiles.every((t) => t.present); },

    lights() {
      setTimeout(() => { this.app.ledShow('walk'); CB.Speech.chime('start', 0.15); }, 300);
      return h('div', {},
        h('h2', {}, 'Check the lights'),
        h('p', {}, 'Watch the board: a light sweeps across every square, row by row, and it chimes. Every square lit up means every tile’s lights work.'),
        h('details', {}, h('summary', {}, 'Nothing happened?'),
          h('ul', {}, h('li', {}, 'Try another cable or charger; laptop ports may not give enough power.'),
            h('li', {}, 'Some squares stayed dark? Unplug, check that tile sits flat on the centre post, plug in again.'),
            h('li', {}, 'Turn the brightness up in Settings, Board.'))),
        h('div', { class: 'row end' }, h('button', { class: 'btn ghost', onclick: () => this.back() }, 'Back'), h('button', { class: 'btn ghost', onclick: () => this.app.ledShow('walk') }, 'Show again'), h('button', { class: 'btn primary', onclick: () => this.next() }, 'I saw the lights')));
    },

    homeWifi() {
      const L = this.app.link, w = this.wifi;
      const list = h('div', { class: 'wifi-list' }, w.list ? '' : 'Looking for networks…');
      const pass = h('input', { type: 'password', placeholder: 'Wi-Fi password', autocomplete: 'new-password' });
      const manual = h('input', { type: 'text', placeholder: 'or type the network name', value: w.pick });
      const status = this.ok(w.joined ? `Joined ${w.joined}. Your board is at http://chessboard.local` : '');
      const draw = () => {
        list.innerHTML = '';
        for (const n of w.list || []) {
          list.appendChild(h('button', { class: 'wifi' + (w.pick === n.ssid ? ' on' : ''), onclick: () => { w.pick = n.ssid; manual.value = n.ssid; draw(); } },
            h('span', {}, n.ssid), h('span', { class: 'dim with-icon', html: (n.auth ? Pix.svg('lock', { px: 10 }) : '') + Pix.bars(n.rssi, 10) })));
        }
      };
      if (!w.list) L.scan().then((r) => { w.list = r; draw(); }).catch((e) => { list.textContent = 'This board can’t scan yet (' + e.message + '). Type the name below.'; w.list = []; });
      else setTimeout(draw, 0);
      const join = async () => {
        const ssid = manual.value.trim();
        if (!ssid) return toast('Pick a network');
        status.textContent = 'Joining ' + ssid + '…';
        try {
          await L.setWifi(ssid, pass.value);
          pass.value = '';
          const st = await L.state();
          w.joined = ssid;
          w.ip = st.ip || '';
          status.replaceWith(this.ok(`Joined ${ssid}${st.ip ? ' as ' + st.ip : ''}. Your board is at http://chessboard.local`));
          CB.Speech.chime('ok', 0.15);
        } catch (e) { status.textContent = 'Could not join: ' + e.message; }
      };
      return h('div', {},
        h('h2', {}, 'Your home Wi-Fi'),
        h('p', {}, 'So the board can reach your friends, the bot and updates. The password goes straight to the board; this app doesn’t keep it.'),
        list, manual, CB.UI.secret(pass),
        h('div', { class: 'row' }, h('button', { class: 'btn', onclick: join }, 'Join')),
        status,
        h('div', { class: 'row end' }, h('button', { class: 'btn ghost', onclick: () => this.back() }, 'Back'), h('button', { class: 'btn ghost', onclick: () => this.next() }, 'Skip for now'), h('button', { class: 'btn primary', onclick: () => this.next() }, 'Next')));
    },

    names() {
      const s = Store.s;
      return h('div', {},
        h('h2', {}, 'Who’s playing?'),
        h('div', { class: 'field' }, h('label', {}, 'Your name'), h('input', { type: 'text', value: s.playerName === 'You' ? '' : s.playerName, placeholder: 'You', onchange: (e) => Store.set('playerName', e.target.value.trim() || 'You') })),
        h('div', { class: 'field' }, h('label', {}, 'Name the board'), h('input', { type: 'text', value: s.boardName, onchange: (e) => Store.set('boardName', e.target.value.trim() || 'CHESSBOARD') })),
        h('div', { class: 'field' }, h('label', {}, 'How should the board talk to you? (change it any time)'),
          this.app.personaPicker(s.persona, (id) => { Store.set('persona', id); this.app.gamePersona = id; this.show(); })),
        this.nav());
    },

    pieces() {
      const t = this.app.table, L = this.app.link;
      const start = C.parseFEN(C.START).b;
      const count = h('div', { class: 'okline' });
      const update = () => { count.textContent = t.setup ? `${t.setupMissing()} squares to go` : 'All 32 pieces found'; };
      const off = () => { t.handlers.change = (t.handlers.change || []).filter((f) => f !== update); };
      t.on('change', update);
      t.startSetup(start, () => {
        off(); this.stopTimer();
        // a new board learns each piece's NFC tag from the starting position
        if (this.real && !(this.known >= 32)) L.cmd('learn').catch(() => {});
        this.app.say('setupDone');
        CB.Speech.chime('ok', 0.15);
        const Ls = {}; for (let s = 0; s < 64; s++) if (start[s]) Ls[s] = { color: 'ok', effect: 'breathe', speed: 1 };
        t.extraLeds = Ls; t.changed();
        setTimeout(() => { t.extraLeds = null; t.newGame({ quiet: true }); this.next(); }, 1600);
      });
      if (this.real && t.setup) t.setup.own = true;   // read here, not by the mirror
      if (this.real) {
        // follow the real pieces: a tag on a square counts; known tags must be the right piece
        // the light check (or an old firmware's endless walk) gives way to the setup lights
        if (L.cmd) L.cmd('led game').then(() => L.cmd('new')).catch(() => {});
        const poll = async () => {
          try {
            const s = await L.state();
            this.known = s.pieces;
            if (!t.setup || !Array.isArray(s.sq)) return;
            t.phys = s.sq.map((q, i) => {
              if (!q.uid) return null;
              const p = q.p && /[pnbrqkPNBRQK]/.test(q.p) ? q.p : null;
              return p || start[i] || 'x';
            });
            t.changed(); t.checkSetup();
          } catch (e) { /* keep waiting */ }
        };
        setTimeout(() => { poll(); this.timer = setInterval(poll, 600); }, 0);
      }
      update();
      return h('div', {},
        h('h2', {}, 'Set up the pieces'),
        h('p', {}, 'Every square that needs a piece glows. Put the right piece there and its light goes out; a wrong piece glows red. On a new board this also teaches it which piece is which: each one has its own NFC tag.'),
        !this.real && h('p', { class: 'dim small' }, 'Demo: tap a glowing square to put its piece there.'),
        count,
        h('div', { class: 'row end' }, h('button', { class: 'btn ghost', onclick: () => { off(); t.setup = null; t.newGame({ quiet: true }); this.back(); } }, 'Back'),
          !this.real && h('button', { class: 'btn', onclick: () => t.fillSetup() }, 'Place all (demo)')));
    },

    done() {
      const url = 'http://chessboard.local';
      return h('div', {},
        h('h2', {}, 'All set.'),
        h('p', {}, 'Bookmark your board: on your home Wi-Fi it lives at ', h('code', {}, url), '. Scan this to open it on another phone.'),
        h('div', { class: 'qr big', html: CB.QR.svg(url) }),
        this.wifi && this.wifi.ip && h('p', { class: 'dim small' }, 'If a phone can’t open that name, use ', h('code', {}, 'http://' + this.wifi.ip), ' (it can change if your router restarts).'),
        h('p', {}, 'Want a two-minute tutorial on the board itself? Not chess rules: what the lights mean, how it feels your moves, and the game modes.'),
        h('div', { class: 'row end' },
          h('button', { class: 'btn ghost', onclick: () => { Store.data.tourDone = true; this.close(true); toast('The tutorial is in Settings, Help, whenever you want it'); } }, 'I’ll figure it out'),
          h('button', { class: 'btn primary', onclick: () => { this.close(true); CB.Tour.start(this.app); } }, 'Show me how it works')));
    },
  };

  // The 4 tiles from above, cut like the PCBs, pulled slightly apart; tiles = null while asking
  function tilesSVG(tiles) {
    const G = CB.BoardGeo, gap = 7;
    const state = (name) => (tiles ? (tiles.find((t) => t.name === name) || {}).present : null);
    const parts = TILES.map(([name, x, y]) => {
      const dx = x ? gap : -gap, dy = y ? gap : -gap, st = state(name);
      const stroke = st === false ? 'var(--check)' : st ? '#fff' : '#555';
      const cls = st === false ? 't-missing' : '';
      const sub = st === false ? 'NOT FOUND' : st ? 'FOUND' : '…';
      return `<g transform="translate(${dx} ${dy})" class="${cls}"><path d="${G.toPath(G.outline(x, y, x + 224, y + 224))}" fill="#000" stroke="${stroke}" stroke-width="${st === false ? 4 : 2}"/>
        <text x="${x + 112}" y="${y + 108}" fill="${st === false ? 'var(--check)' : '#fff'}" font-size="26" text-anchor="middle">${name}</text>
        <text x="${x + 112}" y="${y + 140}" fill="${st === false ? 'var(--check)' : st ? 'var(--target)' : '#888'}" font-size="16" text-anchor="middle" letter-spacing="3">${sub}</text></g>`;
    }).join('');
    return `<svg viewBox="-40 -24 528 520" xmlns="http://www.w3.org/2000/svg" font-family="Roboto Mono, monospace">${parts}
      <rect x="-${gap + 5}" y="${355 + gap - 9}" width="6" height="18" fill="#fff"/><text x="${-gap + 8}" y="${355 + gap + 5}" fill="#9aa" font-size="13">USB-C</text>
      <circle cx="224" cy="224" r="7" fill="#fff"/>
      <text x="224" y="486" fill="#9aa" font-size="15" text-anchor="middle">White sits on this side</text></svg>`;
  }

  CB.Onboarding = Onboarding;
})();
