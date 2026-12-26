/* The link to the board: the real one over its HTTP API (/api/state, /api/cmd,
 * /api/wifi, /api/ota), or a demo board that answers the same way. */
(function () {
  const CB = globalThis.CB = globalThis.CB || {};

  function timeout(ms, p) {
    return Promise.race([p, new Promise((_, rej) => setTimeout(() => rej(new Error('timeout')), ms))]);
  }

  class RealLink {
    constructor(base = '') { this.base = base; this.kind = 'real'; this.name = 'Chess board'; this.last = null; }
    async state() {
      const r = await timeout(2500, fetch(this.base + '/api/state?app=1', { cache: 'no-store' }));   // ?app: the app does the talking
      if (!r.ok) throw new Error('HTTP ' + r.status);
      this.last = await r.json();
      this.name = this.last.ap || this.name;
      return this.last;
    }
    async cmd(line) {
      const r = await timeout(15000, fetch(this.base + '/api/cmd', { method: 'POST', body: line }));
      return r.text();
    }
    // The board's speaker says it if every sentence is one of its clips; false = say it yourself
    async say(voice, text) {
      try {
        const body = (voice || '') + '\n' + String(text).replace(/["\\\n\r]/g, ' ').slice(0, 1500);
        const r = await timeout(1500, fetch(this.base + '/api/say', { method: 'POST', body }));
        if (!r.ok) return false;
        return !!(await r.json()).said;
      } catch (e) { return false; }
    }
    async voicePack(file, onProgress) { return this.upload('/api/voice', file, onProgress); }
    async setWifi(ssid, pass) {
      const r = await timeout(8000, fetch(this.base + '/api/wifi', { method: 'POST', body: ssid + '\n' + (pass || '') }));
      return r.text();
    }
    async scan() {
      const r = await timeout(10000, fetch(this.base + '/api/wifi/scan', { cache: 'no-store' }));
      if (!r.ok) throw new Error('scan not supported by this firmware yet');
      return r.json();
    }
    async ota(file, onProgress) { return this.upload('/api/ota', file, onProgress); }
    upload(path, file, onProgress) {
      return new Promise((resolve, reject) => {
        const x = new XMLHttpRequest();
        x.open('POST', this.base + path);
        x.upload.onprogress = (e) => onProgress && e.lengthComputable && onProgress(e.loaded / e.total);
        x.onload = () => (x.status < 300 ? resolve(x.responseText) : reject(new Error(x.responseText || 'HTTP ' + x.status)));
        x.onerror = () => reject(new Error('upload failed'));
        x.send(file);
      });
    }
  }

  // Answers like a board with tile A1-D4 working and the other three tiles plugged in.
  class DemoLink {
    constructor() {
      this.kind = 'demo'; this.name = 'Demo board'; this.ssid = 'CHESSBOARD'; this.home = ''; this.ip = '';
      this.missing = new Set();   // demo: tiles to pretend are unplugged
      this.volume = 80; this.eq = [400, 0, -2, 0, 4, 0, 7500];
      this.started = Date.now();
    }
    async state() {
      const up = (Date.now() - this.started) / 1000;
      return {
        fw: 'demo', uptime: up, ap: this.ssid, home: this.home, ip: this.ip,
        tiles: ['A1-D4', 'E1-H4', 'A5-D8', 'E5-H8'].map((name, i) => ({ name, present: !this.missing.has(name), ma: this.missing.has(name) ? 0 : 180 + i * 7 })),
        volume: this.volume, eq: this.eq.slice(), eqOn: 1,
        readers: 64 - 16 * this.missing.size, scan: true, rounds: Math.floor(up * 6), buserr: 0, pieces: 32, phase: 'play', status: 'play',
      };
    }
    async cmd(line) {
      const [c, ...args] = line.trim().split(/\s+/);
      const help = ['status', 'selftest', 'scan on|off', 'board', 'stats', 'learn', 'new', 'fen <fen>', 'hint <move>', 'led game|off|walk', 'bright 0..100', 'volume 0..100', 'eq [default|flat|7 numbers]', 'beep <n>', 'wifi [<ssid> [pass]]'];
      await new Promise((r) => setTimeout(r, 150));
      switch (c) {
        case 'volume': if (args.length) this.volume = Math.max(0, Math.min(100, Math.round(+args[0]) || 0)); return `volume ${this.volume}`;
        case 'eq': if (args.length === 7) this.eq = args.map(Number); return 'eq ' + this.eq.join(' ');
        case 'help': return help.map((x) => '  ' + x).join('\n');
        case 'status': return `demo board, firmware demo\ntiles: A1-D4 E1-H4 A5-D8 E5-H8 (all present)\nreaders working: 64 of 64\nown network: ${this.ssid}  home: ${this.home || '(none)'}`;
        case 'selftest': return 'all 64 readers answer (id 0x2A)';
        case 'wifi': return `own network ${this.ssid} (password chessboard)\nhome: ${this.home || 'not set'}`;
        case '': return '';
        default: return `ok (demo): ${line}`;
      }
    }
    async setWifi(ssid) {
      await new Promise((r) => setTimeout(r, 1800));
      this.home = ssid; this.ip = '192.168.1.' + (20 + Math.floor(Math.random() * 200));
      return 'saved';
    }
    async scan() {
      await new Promise((r) => setTimeout(r, 1200));
      return [{ ssid: 'Lovelace-5G', rssi: -48, auth: true }, { ssid: 'Turing Machine', rssi: -61, auth: true },
        { ssid: 'NETGEAR42', rssi: -70, auth: true }, { ssid: 'CoffeeShop Guest', rssi: -78, auth: false }];
    }
    async ota() { throw new Error('the demo board has no firmware to update'); }
    setTilePresent(name, present) { if (present) this.missing.delete(name); else this.missing.add(name); }
  }

  // Served by the board (same origin), its API answers; anywhere else, demo.
  async function detect() {
    if (typeof location !== 'undefined' && /^https?:$/.test(location.protocol) && !/\.github\.io$|claude|localhost$|127\.0\.0\.1/.test(location.hostname)) {
      try {
        const real = new RealLink('');
        const s = await real.state();
        if (s && s.fw) return real;
      } catch (e) { /* not a board */ }
    }
    return new DemoLink();
  }

  CB.Link = { RealLink, DemoLink, detect };
})();
