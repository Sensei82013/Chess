/* The board drawn like the real PCB tiles: 50 mm squares, 24 mm border with
 * A-H / 01-08, octagon rims round every coil, and the 4 LEDs per square at the
 * octagon's diagonal corners glowing through the rim slits. Coordinates are mm. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};
  const C = CB.Chess;
  const NS = 'http://www.w3.org/2000/svg';
  const SQ = 50, B0 = 24, FULL = 448;
  const GLYPH = { k: '♚', q: '♛', r: '♜', b: '♝', n: '♞', p: '♟' };

  // LED colours (match firmware ledfx.c), plus the modes' own
  const COLORS = {
    place: [150, 150, 150], wrong: [255, 30, 30], source: [255, 255, 255], target: [20, 230, 70],
    take: [255, 110, 0], check: [255, 0, 0], danger: [255, 160, 0], hint: [40, 110, 255],
    last: [90, 90, 110], bot: [0, 220, 255], friend: [255, 60, 170], ok: [20, 230, 70], gold: [255, 200, 40],
  };
  // Effects: solid, breathe (all 4 pulse), spin (brightness flows round the ring), flash, chase (rainbow)
  const CORNER = [[-1, 1], [1, 1], [1, -1], [-1, -1]];   // NW, NE, SE, SW (dx, dy up)

  function el(tag, attrs = {}, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }

  class BoardView {
    constructor(host, opts = {}) {
      this.host = host;
      this.flip = !!opts.flip;
      this.pieceSet = opts.pieceSet || 'glyph';
      this.brightness = opts.brightness == null ? 1 : opts.brightness;
      this.onSquare = opts.onSquare || (() => {});
      this.leds = {};          // sq -> {color, effect, speed, phase}
      this.pieces = new Array(64).fill(null);
      this.held = null;        // square whose piece is lifted
      this.build();
      this.raf = null;
      this.start = performance.now();
      this.loop = this.loop.bind(this);
      requestAnimationFrame(this.loop);
    }

    // Screen position (mm) of a square's centre
    center(sq) {
      let f = sq & 7, r = sq >> 3;
      if (this.flip) { f = 7 - f; r = 7 - r; }
      return [B0 + f * SQ + SQ / 2, B0 + (7 - r) * SQ + SQ / 2];
    }

    build() {
      this.host.innerHTML = '';
      this.grads = {};
      const svg = this.svg = el('svg', { viewBox: `0 0 ${FULL} ${FULL}`, class: 'board-svg', role: 'img', 'aria-label': 'Chess board' }, this.host);
      const defs = el('defs', {}, svg);
      const g = el('radialGradient', { id: 'glow' }, defs);
      el('stop', { offset: '0', 'stop-color': '#fff', 'stop-opacity': '1' }, g);
      el('stop', { offset: '0.35', 'stop-color': '#fff', 'stop-opacity': '0.55' }, g);
      el('stop', { offset: '1', 'stop-color': '#fff', 'stop-opacity': '0' }, g);
      const blur = el('filter', { id: 'soft', x: '-50%', y: '-50%', width: '200%', height: '200%' }, defs);
      el('feGaussianBlur', { stdDeviation: '2.2' }, blur);
      const shadow = el('filter', { id: 'lift', x: '-50%', y: '-50%', width: '200%', height: '200%' }, defs);
      el('feDropShadow', { dx: '0', dy: '4', stdDeviation: '3', 'flood-color': '#000', 'flood-opacity': '0.7' }, shadow);

      // Board outline: 10 mm chamfers on the 4 outer corners
      const ch = 10;
      el('path', { d: `M${ch},0H${FULL - ch}L${FULL},${ch}V${FULL - ch}L${FULL - ch},${FULL}H${ch}L0,${FULL - ch}V${ch}Z`, fill: '#000', stroke: '#2a2a2a', 'stroke-width': '1' }, svg);
      // Frames
      el('rect', { x: 3, y: 3, width: FULL - 6, height: FULL - 6, fill: 'none', stroke: '#fff', 'stroke-width': 0.35, opacity: 0.7 }, svg);
      el('rect', { x: B0 - 1.2, y: B0 - 1.2, width: 400 + 2.4, height: 400 + 2.4, fill: 'none', stroke: '#fff', 'stroke-width': 1.1 }, svg);
      this.labels = el('g', { class: 'labels' }, svg);
      this.drawLabels();
      // Corner brackets
      for (const [x, y, sx, sy] of [[8, 8, 1, 1], [FULL - 8, 8, -1, 1], [FULL - 8, FULL - 8, -1, -1], [8, FULL - 8, 1, -1]]) {
        el('path', { d: `M${x},${y + sy * 9}V${y}H${x + sx * 9}`, fill: 'none', stroke: '#fff', 'stroke-width': 0.8 }, svg);
      }

      this.squareG = el('g', {}, svg);
      this.glowG = el('g', { class: 'glows' }, svg);
      this.pieceG = el('g', {}, svg);
      this.hitG = el('g', {}, svg);
      this.sq = [];
      for (let s = 0; s < 64; s++) this.sq[s] = this.buildSquare(s);
      this.drawPieces();
    }

    drawLabels() {
      this.labels.innerHTML = '';
      for (let i = 0; i < 8; i++) {
        const file = this.flip ? 7 - i : i, rank = this.flip ? i : 7 - i;
        const x = B0 + i * SQ + SQ / 2, y = B0 + i * SQ + SQ / 2;
        for (const yy of [B0 / 2 + 4.3, FULL - B0 / 2 + 4.3 - 2]) {
          const t = el('text', { x, y: yy, class: 'edge-label', 'text-anchor': 'middle' }, this.labels);
          t.textContent = C.FILES[file].toUpperCase();
        }
        for (const xx of [B0 / 2, FULL - B0 / 2]) {
          const t = el('text', { x: xx, y: y + 3, class: 'edge-label', 'text-anchor': 'middle' }, this.labels);
          t.textContent = '0' + (rank + 1);
        }
        // tick marks at square boundaries
        const p = B0 + i * SQ;
        el('line', { x1: p, y1: B0 - 6, x2: p, y2: B0 - 2.5, stroke: '#fff', 'stroke-width': 0.4 }, this.labels);
        el('line', { x1: p, y1: FULL - B0 + 2.5, x2: p, y2: FULL - B0 + 6, stroke: '#fff', 'stroke-width': 0.4 }, this.labels);
        el('line', { x1: B0 - 6, y1: p, x2: B0 - 2.5, y2: p, stroke: '#fff', 'stroke-width': 0.4 }, this.labels);
        el('line', { x1: FULL - B0 + 2.5, y1: p, x2: FULL - B0 + 6, y2: p, stroke: '#fff', 'stroke-width': 0.4 }, this.labels);
      }
    }

    buildSquare(s) {
      const [cx, cy] = this.center(s);
      const dark = C.isDark(s), ink = dark ? '#fff' : '#000';
      const g = el('g', { class: 'sq' }, this.squareG);
      el('rect', { x: cx - 25, y: cy - 25, width: 50, height: 50, fill: dark ? '#000' : '#fff' }, g);
      el('rect', { x: cx - 21, y: cy - 21, width: 42, height: 42, fill: 'none', stroke: ink, 'stroke-width': 0.8, opacity: dark ? 1 : 1 }, g);
      // Octagon rims (36 and 42 mm across flats); the slit dashes light up
      const oct = (apo) => {
        const k = apo * Math.tan(Math.PI / 8), pts = [];
        for (const [x, y] of [[-k, -apo], [k, -apo], [apo, -k], [apo, k], [k, apo], [-k, apo], [-apo, k], [-apo, -k]]) pts.push(`${cx + x},${cy + y}`);
        return pts.join(' ');
      };
      el('polygon', { points: oct(18), fill: 'none', stroke: dark ? '#fff' : '#000', 'stroke-width': 0.8, opacity: 0.9 }, g);
      el('polygon', { points: oct(21), fill: 'none', stroke: dark ? '#fff' : '#000', 'stroke-width': 0.8, opacity: 0.9 }, g);
      const label = el('text', { x: cx - 19.5, y: cy - 14.5, class: 'sq-label', fill: ink }, g);
      label.textContent = C.sqName(s);
      // Glows: 4 LEDs at 21.5 mm out along the diagonals, plus the lit rim
      const glows = CORNER.map(([dx, dy]) => el('circle', {
        cx: cx + dx * 15.2, cy: cy - dy * 15.2, r: 13, fill: 'url(#glow)', opacity: 0, class: 'led',
      }, this.glowG));
      const rim = el('polygon', { points: oct(18), fill: 'none', 'stroke-width': 2.2, 'stroke-dasharray': '2 1.25', opacity: 0, filter: 'url(#soft)' }, this.glowG);
      const hit = el('rect', { x: cx - 25, y: cy - 25, width: 50, height: 50, fill: 'transparent', class: 'hit', 'data-sq': s }, this.hitG);
      hit.addEventListener('click', () => this.onSquare(s));
      return { g, glows, rim, hit };
    }

    // One radial gradient per colour (hues quantised so the chase effect stays cheap)
    gradient(rgb) {
      const q = rgb.map((v) => Math.round(v / 16) * 16);
      const id = 'glow-' + q.join('-');
      this.grads = this.grads || {};
      if (!this.grads[id]) {
        const g = el('radialGradient', { id }, this.svg.querySelector('defs'));
        const c = `rgb(${q[0]},${q[1]},${q[2]})`;
        el('stop', { offset: '0', 'stop-color': c, 'stop-opacity': '1' }, g);
        el('stop', { offset: '0.35', 'stop-color': c, 'stop-opacity': '0.5' }, g);
        el('stop', { offset: '1', 'stop-color': c, 'stop-opacity': '0' }, g);
        this.grads[id] = `url(#${id})`;
      }
      return this.grads[id];
    }

    setFlip(f) {
      if (this.flip === !!f) return;
      this.flip = !!f;
      this.build();
    }

    setPieces(arr) { this.pieces = arr.slice(); this.drawPieces(); }
    setHeld(sq) { this.held = sq; this.drawPieces(); }

    drawPieces() {
      this.pieceG.innerHTML = '';
      for (let s = 0; s < 64; s++) {
        const p = this.pieces[s];
        if (!p) continue;
        const [cx, cy] = this.center(s);
        const white = p === p.toUpperCase(), t = p.toLowerCase();
        const lifted = this.held === s;
        const g = el('g', { class: 'piece' + (lifted ? ' lifted' : ''), transform: `translate(${cx},${cy + (lifted ? -6 : 0)})` }, this.pieceG);
        if (lifted) g.setAttribute('filter', 'url(#lift)');
        if (this.pieceSet === 'components') CB.PieceArt.draw(g, t, white, el);
        else {
          const txt = el('text', {
            x: 0, y: 11, 'text-anchor': 'middle', class: 'glyph',
            fill: white ? '#fff' : '#0b0b0b', stroke: white ? '#000' : '#fff', 'stroke-width': white ? 1.6 : 1.1,
          }, g);
          txt.textContent = GLYPH[t];
        }
      }
    }

    // LEDs: map sq -> {color: name|[r,g,b], effect, speed}; null clears
    setLeds(map) { this.leds = {}; for (const k in map) if (map[k]) this.leds[k] = map[k]; }
    setLed(sq, spec) { if (spec) this.leds[sq] = spec; else delete this.leds[sq]; }
    clearLeds() { this.leds = {}; }

    loop(now) {
      const t = (now - this.start) / 1000;
      for (let s = 0; s < 64; s++) {
        const spec = this.leds[s], sq = this.sq[s];
        if (!spec) {
          if (sq.on) { sq.glows.forEach((c) => c.setAttribute('opacity', 0)); sq.rim.setAttribute('opacity', 0); sq.on = false; }
          continue;
        }
        sq.on = true;
        const rgb = typeof spec.color === 'string' ? COLORS[spec.color] || COLORS.source : spec.color || COLORS.source;
        const sp = spec.speed || 1, ph = spec.phase || 0;
        let lv = [1, 1, 1, 1], col = rgb;
        switch (spec.effect) {
          case 'breathe': { const v = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin((t * sp + ph) * Math.PI)); lv = [v, v, v, v]; break; }
          case 'flash': { const v = Math.sin((t * sp * 4 + ph) * Math.PI) > 0 ? 1 : 0.1; lv = [v, v, v, v]; break; }
          case 'spin': {   // a bright spot flows round the 4 corners, fading behind
            const pos = ((t * sp * 1.2 + ph) % 1 + 1) % 1 * 4;
            lv = [0, 1, 2, 3].map((k) => { const d = ((pos - k) % 4 + 4) % 4; return 0.12 + 0.88 * Math.max(0, 1 - d / 2.2); });
            break;
          }
          case 'chase': {
            const hue = (t * 120 * sp + s * 12) % 360;
            col = hsl(hue); lv = [0, 1, 2, 3].map((k) => 0.5 + 0.5 * Math.sin(t * 6 * sp + k * Math.PI / 2));
            break;
          }
          default: break;
        }
        const b = (spec.level == null ? 1 : spec.level) * this.brightness;
        const css = `rgb(${col[0]},${col[1]},${col[2]})`, fill = this.gradient(col);
        sq.glows.forEach((c, k) => {
          if (c.getAttribute('fill') !== fill) c.setAttribute('fill', fill);
          c.setAttribute('opacity', (lv[k] * b).toFixed(3));
        });
        const avg = (lv[0] + lv[1] + lv[2] + lv[3]) / 4;
        sq.rim.setAttribute('stroke', css);
        sq.rim.setAttribute('opacity', (avg * b * 0.9).toFixed(3));
      }
      this.raf = requestAnimationFrame(this.loop);
    }
  }

  function hsl(h) {
    const f = (n) => { const k = (n + h / 30) % 12; return Math.round(255 * (0.5 - 0.5 * Math.max(-1, Math.min(k - 3, 9 - k, 1)))); };
    return [f(0), f(8), f(4)];
  }

  CB.BoardView = BoardView;
  CB.LED_COLORS = COLORS;
})();
