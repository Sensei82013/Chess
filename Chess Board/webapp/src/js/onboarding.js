/* First-run setup: unbox, assemble, power, connect the phone, home Wi-Fi,
 * names, set up the pieces, then the offer of a tour. */
(function () {
  const CB = globalThis.CB;
  const { h, $, toast } = CB.UI;
  const C = CB.Chess, Store = CB.Store;

  const Onboarding = {
    start(app) {
      this.app = app; this.i = 0; this.real = app.link && app.link.kind === 'real'; this.connected = this.real;
      this.wifi = { list: null, pick: '', joined: '' };
      this.show();
    },
    close(done = true) {
      $('#overlay').innerHTML = ''; $('#overlay').className = '';
      this.app.ledShow(null);
      if (done) { Store.data.onboarded = true; Store.save(); }
      if (this.app.table.setup) { this.app.table.setup = null; this.app.table.newGame({ quiet: true }); }
    },
    steps() {
      return [this.welcome, this.assemble, this.power, this.connect, this.homeWifi, this.names, this.pieces, this.done];
    },
    show() {
      const steps = this.steps(), step = steps[this.i];
      const ov = $('#overlay'); ov.className = 'wizard-wrap'; ov.innerHTML = '';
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

    welcome() {
      return h('div', {},
        h('h2', {}, 'Hello. Let’s wake up your board.'),
        h('p', {}, 'Five minutes: put it together, plug it in, connect your phone, set up the pieces. Then pick a game: a friend across the world, a bot that talks back, or lessons.'),
        h('div', { class: 'choice' },
          h('button', { class: 'mode-card c-target', onclick: () => { this.demo = false; this.next(); } }, h('div', { class: 'mode-emoji' }, '📦'), h('div', {}, h('div', { class: 'mode-name' }, 'I have my board'), h('div', { class: 'mode-blurb' }, 'Set it up for real.'))),
          h('button', { class: 'mode-card c-bot', onclick: () => { this.demo = true; this.next(); } }, h('div', { class: 'mode-emoji' }, '👀'), h('div', {}, h('div', { class: 'mode-name' }, 'Just looking'), h('div', { class: 'mode-blurb' }, 'Walk through it with the demo board on screen.')))));
    },

    assemble() {
      const items = ['The 4 base corners join with their magnets (SW first, then SE and NW, then NE).',
        'Each tile drops into its corner. Tile A1-D4, the one with the USB-C socket, goes in the south-west.',
        'The USB cable stays unplugged while you place or lift tiles.'];
      const checks = items.map(() => false);
      const next = h('button', { class: 'btn primary', disabled: true, onclick: () => this.next() }, 'Done');
      const list = h('div', { class: 'checks' }, items.map((t, k) => h('label', { class: 'toggle' + (k === 2 ? ' warn' : '') },
        h('input', { type: 'checkbox', onchange: (e) => { checks[k] = e.target.checked; next.disabled = !checks.every(Boolean); } }), h('span', {}, t))));
      return h('div', {},
        h('h2', {}, 'Put it together'),
        h('div', { class: 'tiles-diagram', html: tilesSVG() }),
        list,
        h('p', { class: 'dim small' }, 'No tools. Each tile sits on the centre link post; magnets pull it down onto the spring pins.'),
        h('div', { class: 'row end' }, h('button', { class: 'btn ghost', onclick: () => this.back() }, 'Back'), h('button', { class: 'btn ghost', onclick: () => this.next() }, 'Skip'), next));
    },

    power() {
      setTimeout(() => { this.app.ledShow('walk'); CB.Speech.chime('start', 0.15); }, 300);
      return h('div', {},
        h('h2', {}, 'Plug it in'),
        h('p', {}, 'Use the USB-C socket on the A1-D4 edge and a 5 V / 3 A phone charger. The lights sweep across the board and it chimes. That means every tile is talking.'),
        h('details', {}, h('summary', {}, 'Nothing happened?'),
          h('ul', {}, h('li', {}, 'Try another cable or charger; laptop ports may not give enough power.'),
            h('li', {}, 'Unplug, check every tile sits flat on the centre post, plug in again.'),
            h('li', {}, 'Only some squares lit? A tile is not seated: unplug first, then reseat it.'))),
        h('div', { class: 'row end' }, h('button', { class: 'btn ghost', onclick: () => this.back() }, 'Back'), h('button', { class: 'btn ghost', onclick: () => this.app.ledShow('walk') }, 'Show again'), h('button', { class: 'btn primary', onclick: () => this.next() }, 'I saw the lights')));
    },

    connect() {
      const ssid = (this.app.link && (this.app.link.ssid || this.app.link.name)) || 'ChessBoard-XXXX';
      const ok = h('div', { class: 'okline' }, this.connected ? `✓ Connected to ${ssid}` : '');
      const qr = h('div', { class: 'qr', html: CB.QR.svg(CB.QR.wifi(ssid, 'chessboard')) });
      return h('div', {},
        h('h2', {}, 'Connect your phone'),
        h('p', {}, 'Pick whichever is easiest. The board makes its own Wi-Fi until it knows yours.'),
        h('div', { class: 'methods' },
          h('div', { class: 'method' }, h('b', {}, '1 · Scan the sticker'),
            h('div', { class: 'row' }, qr, h('div', { class: 'small' }, 'Point your phone camera at the sticker under the board (this is it). It joins ', h('code', {}, ssid), ' (password ', h('code', {}, 'chessboard'), ') and this page opens by itself. If it doesn’t, go to ', h('code', {}, 'http://192.168.4.1'), '.'))),
          h('div', { class: 'method dim' }, h('b', {}, '2 · USB cable'), h('div', { class: 'small' }, 'Chrome or Edge on a computer, through Improv Wi-Fi. Arrives with a firmware update.')),
          h('div', { class: 'method dim' }, h('b', {}, '3 · Bluetooth'), h('div', { class: 'small' }, 'Chrome on Android, through Improv Wi-Fi. Arrives with a firmware update.'))),
        ok,
        h('div', { class: 'row end' },
          h('button', { class: 'btn ghost', onclick: () => this.back() }, 'Back'),
          !this.connected && h('button', { class: 'btn', onclick: () => { this.connected = true; CB.Speech.chime('ok', 0.15); this.show(); } }, this.real ? 'I’m connected' : 'Demo: pretend I joined'),
          h('button', { class: 'btn primary', disabled: !this.connected, onclick: () => this.next() }, 'Next')));
    },

    homeWifi() {
      const L = this.app.link, w = this.wifi;
      const list = h('div', { class: 'wifi-list' }, w.list ? '' : 'Looking for networks…');
      const pass = h('input', { type: 'password', placeholder: 'Wi-Fi password', autocomplete: 'new-password' });
      const manual = h('input', { type: 'text', placeholder: 'or type the network name', value: w.pick });
      const status = h('div', { class: 'okline' }, w.joined ? `✓ Joined ${w.joined}. Your board is at http://chessboard.local` : '');
      const draw = () => {
        list.innerHTML = '';
        for (const n of w.list || []) {
          const bars = n.rssi > -55 ? '▂▄▆█' : n.rssi > -67 ? '▂▄▆' : n.rssi > -75 ? '▂▄' : '▂';
          list.appendChild(h('button', { class: 'wifi' + (w.pick === n.ssid ? ' on' : ''), onclick: () => { w.pick = n.ssid; manual.value = n.ssid; draw(); } }, h('span', {}, n.ssid), h('span', { class: 'dim' }, (n.auth ? '🔒 ' : '') + bars)));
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
          status.textContent = `✓ Joined ${ssid}${st.ip ? ' as ' + st.ip : ''}. Your board is at http://chessboard.local`;
          CB.Speech.chime('ok', 0.15);
        } catch (e) { status.textContent = 'Could not join: ' + e.message; }
      };
      return h('div', {},
        h('h2', {}, 'Your home Wi-Fi'),
        h('p', {}, 'So the board can reach your friends, the bot and updates. The password goes straight to the board; this app doesn’t keep it.'),
        list, manual, pass,
        h('div', { class: 'row' }, h('button', { class: 'btn', onclick: join }, 'Join')),
        status,
        h('div', { class: 'row end' }, h('button', { class: 'btn ghost', onclick: () => this.back() }, 'Back'), h('button', { class: 'btn ghost', onclick: () => this.next() }, 'Skip for now'), h('button', { class: 'btn primary', onclick: () => this.next() }, 'Next')));
    },

    names() {
      const s = Store.s;
      return h('div', {},
        h('h2', {}, 'Who’s playing?'),
        h('div', { class: 'field' }, h('label', {}, 'Your name'), h('input', { type: 'text', value: s.playerName === 'You' ? '' : s.playerName, placeholder: 'You', onchange: (e) => Store.set('playerName', e.target.value.trim() || 'You') })),
        h('div', { class: 'field' }, h('label', {}, 'Name the board'), h('input', { type: 'text', value: s.boardName, onchange: (e) => Store.set('boardName', e.target.value.trim() || 'ChessBoard') })),
        h('div', { class: 'field' }, h('label', {}, 'How should the board talk to you? (change it any time)'),
          this.app.personaPicker(s.persona, (id) => { Store.set('persona', id); this.app.gamePersona = id; this.show(); })),
        this.nav());
    },

    pieces() {
      const t = this.app.table;
      const start = C.parseFEN(C.START).b;
      const count = h('div', { class: 'okline' });
      const update = () => { count.textContent = t.setup ? `${t.setupMissing()} squares to go` : '✓ All 32 pieces found'; };
      const off = () => { t.handlers.change = (t.handlers.change || []).filter((f) => f !== update); };
      t.on('change', update);
      t.startSetup(start, () => {
        off();
        this.app.say('setupDone');
        CB.Speech.chime('ok', 0.15);
        const L = {}; for (let s = 0; s < 64; s++) if (start[s]) L[s] = { color: 'ok', effect: 'breathe', speed: 1 };
        t.extraLeds = L; t.changed();
        setTimeout(() => { t.extraLeds = null; t.newGame({ quiet: true }); this.next(); }, 1600);
      });
      update();
      return h('div', {},
        h('h2', {}, 'Set up the pieces'),
        h('p', {}, 'Every square that needs a piece glows. Put the right piece there and its light goes out; a wrong piece flashes red. On a new board this also teaches it which piece is which: each one has its own NFC tag.'),
        h('p', { class: 'dim small' }, 'Demo: tap a glowing square to put its piece there.'),
        count,
        h('div', { class: 'row end' }, h('button', { class: 'btn ghost', onclick: () => { off(); t.setup = null; t.newGame({ quiet: true }); this.back(); } }, 'Back'),
          h('button', { class: 'btn', onclick: () => t.fillSetup() }, 'Place all (demo)')));
    },

    done() {
      const url = 'http://chessboard.local';
      return h('div', {},
        h('h2', {}, 'All set.'),
        h('p', {}, 'Bookmark your board: on your home Wi-Fi it lives at ', h('code', {}, url), '. Scan this to open it on another phone.'),
        h('div', { class: 'qr big', html: CB.QR.svg(url) }),
        h('p', {}, 'Want the two-minute tour of the lights and the game modes?'),
        h('div', { class: 'row end' },
          h('button', { class: 'btn ghost', onclick: () => { Store.data.tourDone = true; this.close(true); toast('You can replay the tour from Settings → Help'); } }, 'Skip, I know chess'),
          h('button', { class: 'btn primary', onclick: () => { this.close(true); CB.Tour.start(this.app); } }, 'Start the tour')));
    },
  };

  // The base and the 4 tiles from above, with the assembly order
  function tilesSVG() {
    const tile = (x, y, name, n, usb) => `<g><rect x="${x}" y="${y}" width="96" height="96" fill="#000" stroke="#fff" stroke-width="1.2"/>
      <text x="${x + 48}" y="${y + 44}" fill="#fff" font-size="11" text-anchor="middle">${name}</text>
      <text x="${x + 48}" y="${y + 62}" fill="#9aa" font-size="9" text-anchor="middle">step ${n}</text>
      ${usb ? `<rect x="${x - 6}" y="${y + 70}" width="8" height="12" fill="#fff"/><text x="${x - 10}" y="${y + 93}" fill="#fff" font-size="8" text-anchor="end">USB-C</text>` : ''}</g>`;
    return `<svg viewBox="-30 -10 260 225" xmlns="http://www.w3.org/2000/svg" font-family="Roboto Mono, monospace">
      <rect x="-6" y="-6" width="212" height="212" fill="none" stroke="#555" stroke-dasharray="4 3"/>
      ${tile(4, 4, 'A5-D8', 2)}${tile(104, 4, 'E5-H8', 3)}${tile(4, 104, 'A1-D4', 1, true)}${tile(104, 104, 'E1-H4', 2)}
      <circle cx="104" cy="104" r="6" fill="#fff"/><text x="112" y="100" fill="#fff" font-size="8">link post</text>
      <text x="100" y="218" fill="#9aa" font-size="9" text-anchor="middle">white sits on this side ↓</text></svg>`;
  }

  CB.Onboarding = Onboarding;
})();
