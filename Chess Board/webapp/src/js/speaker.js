/* Settings, Board speaker: pick a voice, shape its sound and hear it on the board.
 * The equaliser runs on the board (its "eq" command), so the sliders work on the
 * voices already there, and the board keeps what is set. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};
  const { h, toast } = CB.UI;

  const db = (v) => (v > 0 ? '+' : '') + v + ' dB';
  const hz = (v) => v + ' Hz';
  const band = (label) => ({ label, min: -12, max: 12, step: 1, show: db });
  // in the order of the board's `eq` command
  const CONTROLS = [
    { label: 'Bass cut', min: 100, max: 800, step: 10, show: hz },
    band('500 Hz'), band('900 Hz'), band('2 kHz'), band('3.9 kHz'), band('6.2 kHz'),
    { label: 'Treble cut', min: 3000, max: 8000, step: 100, show: (v) => (v >= 8000 ? 'off' : hz(v)) },
  ];
  const PRESETS = [
    ['Softer treble', [400, 0, -2, 0, 4, 0, 7500]],
    ['Bright', [400, 0, -2, 0, 10, 3, 8000]],
    ['Bass cut only', [400, 0, 0, 0, 0, 0, 8000]],
  ];
  // every voice pack has clips for these
  const PHRASES = [
    ['Check', 'Knight takes g4, check'],
    ['Promotion', 'e pawn takes d8, promotes to queen, checkmate'],
    ['Castling', 'Castles kingside'],
    ['Mate', 'Queen to h4, checkmate. White wins.'],
  ];

  CB.Speaker = {
    CONTROLS, PRESETS, PHRASES,
    voice: null,          // the one being tried; the game's own until another is picked
    text: PHRASES[0][1],
    before: null,         // the sound before the last change, to compare
    auto: false,
    queue: Promise.resolve(),

    settings(app) {
      const box = h('div', { id: 'speaker-tune' });
      // what was last read shows at once, so the page doesn't jump while the board answers
      if (this.state && this.linked === app.link) this.draw(app, box);
      else box.appendChild(h('p', { class: 'dim small' }, 'Reading the board…'));
      this.read(app, box);
      return box;
    },

    async read(app, box) {
      const link = app.link;
      await this.queue;
      try { this.state = await link.state(); } catch (e) { box.textContent = 'No answer from the board: ' + e.message; return; }
      if (this.linked !== link) { this.linked = link; this.before = null; }
      this.draw(app, box);
    },

    // one command at a time, in the order they were made
    send(app, line) {
      this.queue = this.queue.then(() => app.link.cmd(line)).then(() => {}, (e) => toast('The board did not answer: ' + e.message));
      return this.queue;
    },

    async play(app) {
      const P = CB.Personas, p = P.byId[this.voice] || app.persona(), text = this.text.trim();
      if (!text) return;
      await this.queue;
      if (app.link.kind !== 'real') { app.speakLine(text, p); return; }
      if (!(await app.link.say(p.id, text))) toast('The board did not say that. It knows chess moves and each voice’s own lines.', 4000);
    },

    setEq(app, box, values) {
      const s = this.state;
      if (values.join() === s.eq.join()) return;
      this.before = s.eq.slice();
      s.eq = values.slice();
      this.send(app, 'eq ' + s.eq.join(' '));
      this.draw(app, box);
      if (this.auto) this.play(app);
    },

    draw(app, box) {
      const s = this.state, link = app.link, demo = link.kind !== 'real', tunable = Array.isArray(s.eq), live = tunable && !!s.eqOn;
      const note = demo ? 'Demo board: Play speaks on this device, without the equaliser.'
        : !tunable ? 'Update the board’s firmware (Board tab) to get the equaliser.'
          : !s.voicePack ? 'The board has no voices yet: upload voice.bin in the Board tab.'
            : !s.eqOn ? 'The voices on the board have their tone built in, so the equaliser is off. Upload a new voice.bin in the Board tab.'
              : 'These change the board’s own speaker, and the board remembers them.';
      box.innerHTML = '';
      box.appendChild(h('p', { class: 'dim small note' }, note));

      const slider = (label, value, c, onDone, off) => {
        const out = h('b', {}, c.show(value));
        const input = h('input', { type: 'range', min: c.min, max: c.max, step: c.step, value, 'aria-label': label, disabled: off,
          oninput: (e) => { out.textContent = c.show(+e.target.value); }, onchange: (e) => onDone(+e.target.value) });
        return h('label', { class: 'eq-row' }, h('span', {}, label), input, out);
      };

      if (s.volume != null) box.appendChild(slider('Volume', s.volume, { min: 0, max: 100, step: 5, show: String }, (v) => {
        s.volume = v;
        this.send(app, 'volume ' + v);
        if (this.auto) this.play(app);
      }));

      const voices = app.visiblePersonas();
      if (!voices.some((p) => p.id === this.voice)) this.voice = null;
      const chosen = this.voice || app.persona().id;
      box.appendChild(h('div', { class: 'field' }, h('label', {}, 'Voice to try'),
        h('select', { id: 'speaker-voice', onchange: (e) => { this.voice = e.target.value; this.play(app); } },
          voices.map((p) => h('option', { value: p.id, selected: p.id === chosen }, p.name)))));
      const words = h('input', { type: 'text', id: 'speaker-words', value: this.text, maxlength: 200, oninput: (e) => { this.text = e.target.value; }, onkeydown: (e) => { if (e.key === 'Enter') this.play(app); } });
      const say = (text) => { this.text = words.value = text; this.play(app); };
      box.appendChild(h('div', { class: 'field' }, h('label', {}, 'Test words'), words,
        h('div', { class: 'row wrap' },
          h('button', { class: 'btn', onclick: () => this.play(app) }, demo ? 'Play' : 'Play on the board'),
          PHRASES.map(([name, text]) => h('button', { class: 'btn tiny', onclick: () => say(text) }, name)),
          h('button', { class: 'btn tiny', onclick: () => say(CB.Personas.line(this.voice || app.persona().id, 'start') || PHRASES[0][1]) }, 'Its own line'))));

      if (!tunable) return;
      box.appendChild(h('div', { class: 'field' }, h('label', {}, 'Equaliser'),
        h('div', { class: 'seg' }, ...PRESETS.map(([name, values]) => h('button', { class: values.join() === s.eq.join() ? 'on' : '', disabled: !live, onclick: () => this.setEq(app, box, values) }, name)))));
      CONTROLS.forEach((c, i) => box.appendChild(slider(c.label, s.eq[i], c, (v) => {
        const values = s.eq.slice();
        values[i] = v;
        this.setEq(app, box, values);
      }, !live)));
      box.appendChild(h('div', { class: 'row wrap' },
        h('button', { class: 'btn tiny', disabled: !live || !this.before, onclick: () => { this.setEq(app, box, this.before); if (!this.auto) this.play(app); } }, 'Compare with the one before')));
      box.appendChild(h('label', { class: 'toggle' }, h('input', { type: 'checkbox', checked: this.auto, onchange: (e) => { this.auto = e.target.checked; } }), h('span', {}, 'Play after each change')));
    },
  };
})();
