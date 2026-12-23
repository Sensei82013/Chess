/* The board's light shows, with the same numbers as the firmware
 * (components/core/ledfx.c), so the app shows what the board does. DOM-free.
 *   Ripple (ledfx_ripple): at power-on, red rings run out from the USB-C socket.
 *   Sweep (ledfx_sweep): setup's light check, a white band over every square. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};
  // mm from a1's south-west corner, x east, y north
  const LED_OFFSET = 16.25;                  // an LED's footprint centre from its square's centre, each axis
  const USB = [-24, 207.8 - 24];             // J2's mouth: A1-D4's west edge, 207.8 mm up from the south edge
  const SPEED = 0.30, FRONT = 20, TAIL = 40, GAP = 90, FAR = 470;   // mm per ms, mm
  const RINGS = [255, 140, 70];
  const MS = 2400;
  const DX = [-1, 1, 1, -1], DY = [1, 1, -1, -1];   // NW NE SE SW

  function ledMm(sq, corner) {
    return [25 + 50 * (sq & 7) + LED_OFFSET * DX[corner & 3], 25 + 50 * (sq >> 3) + LED_OFFSET * DY[corner & 3]];
  }

  // 0..255 for one LED (square 0..63, corner 0..3 = NW NE SE SW) t ms after power-on
  function level(sq, corner, t) {
    if (t < 0 || t >= MS) return 0;
    const [x, y] = ledMm(sq, corner), d = Math.hypot(x - USB[0], y - USB[1]), crest = SPEED * t;
    let v = 0;
    RINGS.forEach((peak, i) => {
      const ahead = d - (crest - GAP * i), u = ahead > 0 ? ahead / FRONT : -ahead / TAIL;
      if (u < 1) v = Math.max(v, peak * (1 - u) * (1 - u));
    });
    v *= 1 - 0.35 * Math.min(1, d / FAR);
    return v >= 1 ? Math.floor(v) : 0;
  }

  CB.Ripple = { MS, USB, ledMm, level, color: [255, 0, 0] };

  // The light check: a1-h1, h2-a2, ... at 20 squares a second, a band 4 squares wide each side
  const SWEEP_MS = 3600, PER_MS = 0.020, HALF = 4;
  const sweepOrder = (sq) => { const r = sq >> 3, f = sq & 7; return r * 8 + (r & 1 ? 7 - f : f); };
  function sweepLevel(sq, t) {
    if (t < 0 || t >= SWEEP_MS) return 0;
    const d = Math.abs(sweepOrder(sq) - (PER_MS * t - HALF));
    return d < HALF ? 1 - d / HALF : 0;
  }
  CB.Sweep = { MS: SWEEP_MS, order: sweepOrder, level: sweepLevel };
})();
