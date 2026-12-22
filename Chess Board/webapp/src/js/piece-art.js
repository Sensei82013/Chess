/* "Components" piece set: the real pieces seen from above. Pawn = standing
 * 1N5349B zener, rook = Rubycon can, knight = Würth toroid, bishop = IRFP260N
 * under its WE-HTO heatsink, queen = STM32 in LQFP-64, king = the same with a
 * finned heatsink. Drawn in mm around the square's centre. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};

  function draw(g, t, white, el) {
    const body = white ? '#f2f2f2' : '#121212', ink = white ? '#000' : '#fff', cu = '#c87533';
    const w = 0.7;
    switch (t) {
      case 'p':
        el('circle', { r: 6.2, fill: body, stroke: ink, 'stroke-width': w }, g);
        el('circle', { r: 4.6, fill: 'none', stroke: '#8a8a8a', 'stroke-width': 1.4 }, g);
        el('circle', { r: 1.1, fill: '#bbb' }, g);
        break;
      case 'r':
        el('circle', { r: 13.5, fill: body, stroke: ink, 'stroke-width': w }, g);
        el('circle', { r: 11.8, fill: 'none', stroke: ink, 'stroke-width': 0.4, opacity: 0.7 }, g);
        for (const a of [0, 120, 240]) el('line', { x1: 0, y1: 0, x2: 0, y2: -8.5, stroke: ink, 'stroke-width': 0.9, transform: `rotate(${a})` }, g);
        el('circle', { r: 1.4, fill: ink }, g);
        break;
      case 'n': {
        el('circle', { r: 14, fill: body, stroke: ink, 'stroke-width': w }, g);
        el('circle', { r: 6.2, fill: '#000', stroke: ink, 'stroke-width': w }, g);
        for (let a = 0; a < 360; a += 12) el('line', { x1: 0, y1: -6.6, x2: 0, y2: -13.6, stroke: cu, 'stroke-width': 1.1, transform: `rotate(${a})` }, g);
        break;
      }
      case 'b':
        el('rect', { x: -9.5, y: -6, width: 19, height: 12, rx: 1, fill: body, stroke: ink, 'stroke-width': w }, g);
        for (let x = -7.5; x <= 7.5; x += 2.5) el('line', { x1: x, y1: -4.6, x2: x, y2: 4.6, stroke: ink, 'stroke-width': 0.45, opacity: 0.8 }, g);
        el('rect', { x: -8, y: 4.2, width: 16, height: 3.2, fill: '#1b1b1b', stroke: '#888', 'stroke-width': 0.4 }, g);
        el('circle', { cx: 0, cy: -3.2, r: 1.3, fill: 'none', stroke: ink, 'stroke-width': 0.6 }, g);
        break;
      case 'q':
      case 'k': {
        const s = 6.5;
        for (let i = 0; i < 8; i++) {
          const o = -5.25 + i * 1.5;
          for (const [x1, y1, x2, y2] of [[o, -s, o, -s - 2.2], [o, s, o, s + 2.2], [-s, o, -s - 2.2, o], [s, o, s + 2.2, o]])
            el('line', { x1, y1, x2, y2, stroke: '#b9b9b9', 'stroke-width': 0.6 }, g);
        }
        el('rect', { x: -s, y: -s, width: 2 * s, height: 2 * s, fill: white ? '#e9e9e9' : '#1a1a1a', stroke: ink, 'stroke-width': w }, g);
        el('circle', { cx: -s + 1.8, cy: -s + 1.8, r: 0.8, fill: ink }, g);
        if (t === 'k') {
          for (let x = -3.6; x <= 3.6; x += 1.8) el('rect', { x: x - 0.45, y: -4.5, width: 0.9, height: 9, fill: white ? '#bdbdbd' : '#555' }, g);
          el('rect', { x: -4.8, y: -4.8, width: 9.6, height: 9.6, fill: 'none', stroke: ink, 'stroke-width': 0.5 }, g);
        } else {
          const txt = el('text', { x: 0, y: 1.6, 'text-anchor': 'middle', class: 'chip-text', fill: ink }, g);
          txt.textContent = 'STM32';
        }
        break;
      }
      default: break;
    }
  }

  CB.PieceArt = { draw };
})();
