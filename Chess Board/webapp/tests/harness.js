/* A tiny test harness that runs the same in Node and in a browser. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};
  const tests = [];
  const fmt = (v) => { try { return JSON.stringify(v); } catch (e) { return String(v); } };
  const T = {
    tests,
    full: false,
    test(name, fn, opts = {}) { tests.push({ name, fn, slow: !!opts.slow }); },
    eq(a, b, msg = '') { if (fmt(a) !== fmt(b)) throw new Error(`${msg} expected ${fmt(b)}, got ${fmt(a)}`); },
    ok(c, msg = 'assertion failed') { if (!c) throw new Error(msg); },
    async run({ full = false, log = console.log } = {}) {
      T.full = full;
      let passed = 0, failed = 0, skipped = 0;
      const t0 = Date.now();
      for (const t of tests) {
        if (t.slow && !full) { skipped++; continue; }
        const s = Date.now();
        try { await t.fn(); passed++; log(`  ok   ${t.name} (${Date.now() - s} ms)`); }
        catch (e) { failed++; log(`  FAIL ${t.name}: ${e && e.message}`); }
      }
      log(`${passed} passed, ${failed} failed, ${skipped} slow tests skipped, ${((Date.now() - t0) / 1000).toFixed(1)} s`);
      return { passed, failed, skipped };
    },
  };
  CB.T = T;
  // the unit tests play with the built-in engine: no downloads, the same moves every run
  if (CB.Brain) CB.Brain.force = 'builtin';
})();
