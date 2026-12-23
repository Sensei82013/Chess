/* The board drawn like the real PCB tiles: 50 mm squares, 24 mm border with
 * A-H / 01-08, octagon rims round every coil, and the 4 LEDs per square at the
 * octagon's diagonal corners glowing through the rim slits. Coordinates are mm. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};
  const C = CB.Chess;
  const NS = 'http://www.w3.org/2000/svg';
  const SQ = 50, B0 = 24, FULL = 448, ROW = 9.5, CHAMFER = 10;

  // The PCB edge cuts (tools/board_notches.json and make_boards.py): 10 mm chamfers on the
  // board's 4 outer corners, 7 notches 44 mm wide at the edge, 5.3 mm deep, 45 deg walls.
  const NOTCHES = [['N', 124], ['N', 324], ['E', 124], ['E', 324], ['S', 124], ['S', 324], ['W', 124]].map(([edge, centre]) => ({ edge, centre, width: 44, depth: 5.3 }));
  const HOLES_AT = [74, 174, 274, 374];   // M4 holes on every outer edge, in the label row
  function notchPts(n) {
    const a = n.centre, w = n.width, d = n.depth;
    if (n.edge === 'N') return [[a - w / 2, 0], [a - w / 2 + d, d], [a + w / 2 - d, d], [a + w / 2, 0]];
    if (n.edge === 'E') return [[FULL, a - w / 2], [FULL - d, a - w / 2 + d], [FULL - d, a + w / 2 - d], [FULL, a + w / 2]];
    if (n.edge === 'S') return [[a + w / 2, FULL], [a + w / 2 - d, FULL - d], [a - w / 2 + d, FULL - d], [a - w / 2, FULL]];
    return [[0, a + w / 2], [d, a + w / 2 - d], [d, a - w / 2 + d], [0, a - w / 2]];
  }
  // Outline of the box (x0,y0)-(x1,y1) of the assembled board, clockwise: chamfers on the
  // board's outer corners inside it and the notches on its outer edges.
  function outline(x0 = 0, y0 = 0, x1 = FULL, y1 = FULL) {
    const k = CHAMFER, pts = [];
    const outer = (x, y) => (x === 0 || x === FULL) && (y === 0 || y === FULL);
    const along = (edge, lo, hi, rev) => {
      const ns = NOTCHES.filter((n) => n.edge === edge && n.centre > lo && n.centre < hi).sort((a, b) => a.centre - b.centre);
      return (rev ? ns.reverse() : ns).flatMap(notchPts);
    };
    const corner = (x, y, ax, ay, bx, by) => { if (outer(x, y)) pts.push([x + ax * k, y + ay * k], [x + bx * k, y + by * k]); else pts.push([x, y]); };
    corner(x0, y0, 0, 1, 1, 0); if (y0 === 0) pts.push(...along('N', x0, x1));
    corner(x1, y0, -1, 0, 0, 1); if (x1 === FULL) pts.push(...along('E', y0, y1));
    corner(x1, y1, 0, -1, -1, 0); if (y1 === FULL) pts.push(...along('S', x0, x1, true));
    corner(x0, y1, 1, 0, 0, -1); if (x0 === 0) pts.push(...along('W', y0, y1, true));
    return pts;
  }
  const toPath = (pts) => 'M' + pts.map(([x, y]) => `${+x.toFixed(2)},${+y.toFixed(2)}`).join('L') + 'Z';
  const HOLES = [].concat(...HOLES_AT.map((a) => [[a, ROW], [a, FULL - ROW], [ROW, a], [FULL - ROW, a]]));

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
      this.pieceSet = opts.pieceSet || 'pixel';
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

      // The board's edge cuts, turned with the board when it is flipped
      const edge = el('g', { transform: this.flip ? `rotate(180 ${FULL / 2} ${FULL / 2})` : '' }, svg);
      el('path', { d: toPath(outline()), fill: '#000', stroke: '#3a3a3a', 'stroke-width': '0.8', 'stroke-linejoin': 'miter' }, edge);
      // the joins between the 4 tiles
      el('path', { d: `M${FULL / 2},0V${FULL}M0,${FULL / 2}H${FULL}`, stroke: '#5a5a5a', 'stroke-width': 0.35 }, edge);
      // the 16 M4 holes: 9 mm silver pads (HASL) round 4.5 mm holes
      for (const [x, y] of HOLES) {
        el('circle', { cx: x, cy: y, r: 4.5, fill: '#c9c9c9' }, edge);
        el('circle', { cx: x, cy: y, r: 2.25, fill: '#050505' }, edge);
      }
      // Frame round the playing area
      el('rect', { x: B0 - 1.2, y: B0 - 1.2, width: 400 + 2.4, height: 400 + 2.4, fill: 'none', stroke: '#fff', 'stroke-width': 1.1 }, svg);
      this.labels = el('g', { class: 'labels' }, svg);
      this.drawLabels();
      // Corner brackets, inside the chamfers
      for (const [x, y, sx, sy] of [[13, 13, 1, 1], [FULL - 13, 13, -1, 1], [FULL - 13, FULL - 13, -1, -1], [13, FULL - 13, 1, -1]]) {
        el('path', { d: `M${x},${y + sy * 10}V${y}H${x + sx * 10}`, fill: 'none', stroke: '#fff', 'stroke-width': 0.9 }, svg);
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
        for (const yy of [ROW + 3.3, FULL - ROW + 3.3]) {
          const t = el('text', { x, y: yy, class: 'edge-label', 'text-anchor': 'middle' }, this.labels);
          t.textContent = C.FILES[file].toUpperCase();
        }
        for (const xx of [ROW + 1.5, FULL - ROW - 1.5]) {
          const t = el('text', { x: xx, y: y + 3.3, class: 'edge-label', 'text-anchor': 'middle' }, this.labels);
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
      // the 0.5 mm plated slits: 4 dashes on the inner rim's E, W and diagonal sides, the 2 middle
      // ones on the outer rim's diagonals; none through the label (NW)
      const slits = [];
      const side = (apo, k, n) => {   // side k: 0 N, 1 NE, 2 E, ... clockwise
        const a = Math.PI / 2 - (k * Math.PI) / 4, len = 2 * apo * Math.tan(Math.PI / 8), cx0 = cx + apo * Math.cos(a), cy0 = cy - apo * Math.sin(a);
        const ux = Math.cos(a - Math.PI / 2), uy = -Math.sin(a - Math.PI / 2), span = n * 2 + (n - 1) * 1.25;
        for (let i = 0; i < n; i++) {
          const s0 = -span / 2 + i * 3.25;
          slits.push(`M${(cx0 + ux * s0).toFixed(2)},${(cy0 + uy * s0).toFixed(2)}l${(ux * 2).toFixed(2)},${(uy * 2).toFixed(2)}`);
        }
        return len;
      };
      for (const k of [1, 2, 3, 5, 6]) side(18, k, 4);
      for (const k of [1, 3, 5]) side(21, k, 2);
      el('path', { d: slits.join(''), stroke: dark ? '#000' : '#fff', 'stroke-width': 0.5, opacity: 0.9 }, g);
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
    // held: the square of the player's own lifted piece. inHand: an opponent's piece the
    // player took off to capture it ({sq, piece}): drawn lifted and faded on its square, so
    // it doesn't look as if it vanished.
    setHeld(sq, inHand = null) { this.held = sq; this.inHand = inHand; this.drawPieces(); }

    drawPieces() {
      this.pieceG.innerHTML = '';
      for (let s = 0; s < 64; s++) {
        const p = this.pieces[s];
        if (!p) continue;
        const [cx, cy] = this.center(s);
        const white = p === p.toUpperCase(), t = p.toLowerCase();
        const lifted = this.held === s;
        const g = el('g', { class: 'piece' + (lifted ? ' lifted' : ''), transform: `translate(${cx},${cy + (lifted ? -6 : 0)})`, 'data-sq': s, 'data-p': p }, this.pieceG);
        if (lifted) g.setAttribute('filter', 'url(#lift)');
        if (this.pieceSet === 'components') CB.PieceArt.draw(g, t, white, el);
        else if (this.pieceSet === 'ghost') ghost(g, t, white, C.isDark(s), el);
        else CB.Pix.piece(g, t, white, el, 32);
      }
      const ih = this.inHand;
      if (ih && ih.piece && !this.pieces[ih.sq]) {
        const [cx, cy] = this.center(ih.sq), p = ih.piece, white = p === p.toUpperCase(), t = p.toLowerCase();
        const g = el('g', { class: 'piece lifted in-hand', transform: `translate(${cx},${cy - 6})`, opacity: 0.55, filter: 'url(#lift)', 'data-sq': ih.sq, 'data-p': p }, this.pieceG);
        if (this.pieceSet === 'components') CB.PieceArt.draw(g, t, white, el);
        else if (this.pieceSet === 'ghost') ghost(g, t, white, C.isDark(ih.sq), el);
        else CB.Pix.piece(g, t, white, el, 32);
      }
    }

    // LEDs: map sq -> {color: name|[r,g,b], effect, speed}; null clears
    setLeds(map) { this.leds = {}; for (const k in map) if (map[k]) this.leds[k] = map[k]; }
    setLed(sq, spec) { if (spec) this.leds[sq] = spec; else delete this.leds[sq]; }
    clearLeds() { this.leds = {}; }
    // The power-on ripple (CB.Ripple): red rings from the USB-C socket, over everything else
    ripple() { this.rippleAt = performance.now(); }
    // After a light show the lights come back like the board's (ledfx_fade): from dark over
    // 1 s, with time restarted so breathing starts at its dimmest and swells.
    fadeIn(now = performance.now()) { this.fadeAt = now; this.start = now; }

    drawRipple(ms) {
      const R = CB.Ripple, fill = this.gradient(R.color), css = `rgb(${R.color.join(',')})`;
      for (let s = 0; s < 64; s++) {
        const sq = this.sq[s], lv = [0, 1, 2, 3].map((k) => R.level(s, this.flip ? (k + 2) % 4 : k, ms) / 255);
        sq.on = true;
        sq.glows.forEach((c, k) => {
          if (c.getAttribute('fill') !== fill) c.setAttribute('fill', fill);
          c.setAttribute('opacity', (lv[k] * this.brightness).toFixed(3));
        });
        sq.rim.setAttribute('stroke', css);
        sq.rim.setAttribute('opacity', (((lv[0] + lv[1] + lv[2] + lv[3]) / 4) * this.brightness * 0.9).toFixed(3));
      }
    }

    loop(now) {
      const t = (now - this.start) / 1000;
      if (this.rippleAt != null) {
        if (now - this.rippleAt < CB.Ripple.MS) { this.drawRipple(now - this.rippleAt); this.raf = requestAnimationFrame(this.loop); return; }
        this.rippleAt = null;
        this.fadeIn(now);
      }
      let fade = 1;
      if (this.fadeAt != null) {
        const x = (now - this.fadeAt) / 1000;
        if (x >= 1) this.fadeAt = null; else fade = x <= 0 ? 0 : x * x * (3 - 2 * x);
      }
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
          case 'breathe': { const v = 0.35 + 0.65 * (0.5 - 0.5 * Math.cos((t * sp + ph) * Math.PI)); lv = [v, v, v, v]; break; }   // dimmest at t = 0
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
        const b = (spec.level == null ? 1 : spec.level) * this.brightness * fade;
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

  // Ghost pieces (a secret): white ones are hollow outlines, black ones a faint silhouette
  function ghost(g, t, white, darkSq, el) {
    const rows = CB.Pix.S[t.toUpperCase()], k = 32 / 14, w = rows[0].length;
    const box = el('g', { transform: `translate(${(-w * k) / 2},${-rows.length * k + 14.5}) scale(${k})`, 'shape-rendering': 'crispEdges', opacity: 0.8 }, g);
    const ink = darkSq ? '#f4f4f4' : '#000';
    if (!white) el('path', { d: CB.Pix.path(rows, '#'), fill: ink, opacity: 0.45 }, box);
    el('path', { d: CB.Pix.path(rows, 'o'), fill: ink }, box);
  }

  function hsl(h) {
    const f = (n) => { const k = (n + h / 30) % 12; return Math.round(255 * (0.5 - 0.5 * Math.max(-1, Math.min(k - 3, 9 - k, 1)))); };
    return [f(0), f(8), f(4)];
  }

  CB.BoardView = BoardView;
  CB.BoardGeo = { FULL, SQ, B0, ROW, NOTCHES, HOLES, outline, toPath };
  CB.LED_COLORS = COLORS;
})();
