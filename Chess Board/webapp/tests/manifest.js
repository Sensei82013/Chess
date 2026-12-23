/* What the tests load, in order: the DOM-free app modules, the harness, the tests.
 * Used by run.js (Node, CI) and index.html (any browser). */
(function () {
  const MANIFEST = {
    src: ['chess', 'engine', 'stockfish', 'speech', 'personas', 'qr', 'pixel', 'store', 'secrets', 'table', 'mirror', 'ldr-core', 'lessons', 'claude', 'link', 'light-shows', 'changelog'],
    tests: ['chess', 'engine', 'stockfish', 'speech', 'personas', 'qr', 'pixel', 'secrets', 'mirror', 'store', 'table', 'ldr', 'tutor', 'claude', 'link', 'light-shows', 'build'],
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = MANIFEST;
  else {
    const v = '?v=' + Date.now();   // never test a cached copy
    for (const f of MANIFEST.src) document.write(`<script src="../src/js/${f}.js${v}"><\/script>`);
    document.write(`<script src="harness.js${v}"><\/script>`);
    for (const f of MANIFEST.tests) document.write(`<script src="${f}.test.js${v}"><\/script>`);
  }
})();
