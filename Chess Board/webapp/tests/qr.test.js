(function () {
  const { test, eq, ok } = CB.T, Q = CB.QR;

  function checkSymbol(q) {
    const n = q.size, m = q.modules;
    eq(n, q.version * 4 + 17, 'size');
    // finder patterns
    for (const [cx, cy] of [[3, 3], [n - 4, 3], [3, n - 4]]) {
      for (let dy = -3; dy <= 3; dy++) for (let dx = -3; dx <= 3; dx++) {
        const d = Math.max(Math.abs(dx), Math.abs(dy));
        eq(m[cy + dy][cx + dx], d !== 2, `finder at ${cx},${cy}`);
      }
    }
    for (let i = 8; i < n - 8; i++) { eq(m[6][i], i % 2 === 0, 'timing row'); eq(m[i][6], i % 2 === 0, 'timing col'); }
    ok(m[n - 8][8], 'dark module');
    // read the format bits back (first copy) and check the BCH code
    let bits = 0;
    const read = [];
    for (let i = 0; i <= 5; i++) read.push(m[i][8]);
    read.push(m[7][8], m[8][8], m[8][7]);
    for (let i = 9; i < 15; i++) read.push(m[8][14 - i]);
    read.forEach((b, i) => { if (b) bits |= 1 << i; });
    bits ^= 0x5412;
    const data = bits >>> 10;
    let rem = data;
    for (let i = 0; i < 10; i++) rem = (rem << 1) ^ ((rem >>> 9) * 0x537);
    eq((data << 10) | (rem & 0x3ff), bits, 'BCH format code');
    eq(data & 7, q.mask, 'mask in format');
    eq(data >>> 3, { L: 1, M: 0, Q: 3, H: 2 }[q.ecl], 'ecl in format');
    // second copy matches the first
    const second = [];
    for (let i = 0; i < 8; i++) second.push(m[8][n - 1 - i]);
    for (let i = 8; i < 15; i++) second.push(m[n - 15 + i][8]);
    eq(second, read, 'format copies agree');
  }

  test('QR symbols are well formed (sizes 1-10)', () => {
    const texts = ['hi', 'http://chessboard.local', Q.wifi('ChessBoard-4911', 'chessboard'), 'x'.repeat(100), 'y'.repeat(180)];
    const versions = new Set();
    for (const t of texts) for (const e of ['L', 'M']) { const q = Q.encode(t, e); checkSymbol(q); versions.add(q.version); }
    ok(versions.size >= 4, 'several versions used: ' + [...versions]);
  });
  test('Wi-Fi join string escapes specials', () => {
    eq(Q.wifi('My;Net', 'p:a"ss'), 'WIFI:T:WPA;S:My\\;Net;P:p\\:a\\"ss;;');
    eq(Q.wifi('Open'), 'WIFI:T:nopass;S:Open;;');
  });
  test('svg output has a quiet zone', () => {
    const svg = Q.svg('hello');
    ok(svg.startsWith('<svg') && svg.includes('viewBox="0 0 29 29"'), svg.slice(0, 80));
    ok(!svg.includes('<rect') && svg.includes('fill="currentColor"'), 'no background, modules in the text colour');
    ok(Q.svg('hello', { light: '#fff', dark: '#000' }).includes('<rect'), 'a background only when asked for');
  });
  test('too long text is refused', () => {
    let threw = false; try { Q.encode('z'.repeat(400)); } catch (e) { threw = true; }
    ok(threw);
  });
})();
