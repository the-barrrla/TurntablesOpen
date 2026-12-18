/* Room «Оркестр бардов»: bards sit on a dark hill under a black sky, and their music paints it. The light of a player
   enters the instrument; with every division of the tutorial the bard plays fuller, more strings of light rise from the
   instrument and a band of northern lights of the player's colour gets brighter above. A fight — war drums, red rings go
   out of the instrument, loot — golden notes, a rest — a small fire beside and a quiet song. A ready bard has the campaign
   sign over them. When all are ready the whole orchestra plays the theme and the lights flow together over the hill. */
(function () {
  'use strict';
  const Scene = window.RitualScene, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng} = kit;
  const INK = '#05070f', GROUND = 168;
  const tone = (c, k, w = 0) => `rgb(${c.map(v => Math.round(Math.min(255, mix(v * k, 255, w)))).join(',')})`;
  const hill = x => GROUND + 22 * Math.pow(x / 800, 2) + 4 * Math.sin(x / 150 + 2) + 1.5 * Math.sin(x / 41);

  // ---- The bards -----------------------------------------------------------------------------------------
  // All look to the right, the feet at y = 0; the height of a sitting one is about 140.
  const COAT = c => { c.moveTo(-38, 0); c.quadraticCurveTo(-38, -46, -24, -88); c.quadraticCurveTo(-18, -104, -4, -108); c.lineTo(10, -107); c.quadraticCurveTo(21, -99, 19, -82); c.lineTo(15, -54); c.quadraticCurveTo(36, -54, 41, -46); c.quadraticCurveTo(45, -40, 41, -8); c.quadraticCurveTo(52, -7, 54, 0); c.lineTo(29, 0); c.quadraticCurveTo(31, -22, 27, -28); c.quadraticCurveTo(12, -26, 7, 0); c.closePath(); };
  const FACE = [c => c.ellipse(5, -121, 9.6, 11, 0, 0, TAU), c => { c.moveTo(13, -124); c.quadraticCurveTo(15, -120, 18, -118); c.lineTo(14, -115); c.lineTo(8, -112); c.closePath(); }, c => c.rect(-1, -114, 10, 12)];
  const HEADS = [
    [c => { c.moveTo(-12, -102); c.quadraticCurveTo(-25, -122, -14, -137); c.quadraticCurveTo(2, -148, 15, -134); c.quadraticCurveTo(20, -127, 16, -121); c.lineTo(18, -116); c.lineTo(14, -111); c.lineTo(13, -102); c.closePath(); }],      // a hood
    [...FACE, c => { c.moveTo(22, -126); c.quadraticCurveTo(4, -133, -17, -125); c.quadraticCurveTo(-10, -133, -5, -133); c.quadraticCurveTo(-2, -147, 10, -145); c.quadraticCurveTo(15, -142, 15, -133); c.closePath(); }, c => { c.moveTo(0, -135); c.quadraticCurveTo(-14, -158, -36, -154); c.quadraticCurveTo(-24, -140, 0, -130); c.closePath(); }],      // a hat with a feather
    [...FACE, c => { c.moveTo(14, -127); c.quadraticCurveTo(10, -138, -2, -136); c.quadraticCurveTo(-15, -133, -17, -116); c.quadraticCurveTo(-18, -96, -27, -80); c.quadraticCurveTo(-12, -82, -6, -98); c.quadraticCurveTo(-2, -110, 1, -124); c.closePath(); }],      // long hair
    [...FACE, c => { c.moveTo(23, -124); c.quadraticCurveTo(4, -129, -19, -123); c.quadraticCurveTo(-9, -130, -6, -132); c.quadraticCurveTo(-8, -150, -26, -160); c.quadraticCurveTo(4, -162, 14, -131); c.closePath(); }],      // a pointed hat bent back
    [...FACE, c => { c.moveTo(13, -126); c.quadraticCurveTo(6, -136, -6, -128); c.quadraticCurveTo(-12, -118, -10, -103); c.lineTo(0, -103); c.lineTo(0, -120); c.closePath(); }, c => { c.moveTo(7, -129); c.quadraticCurveTo(2, -141, -12, -141); c.quadraticCurveTo(-24, -140, -26, -128); c.quadraticCurveTo(-18, -134, -10, -133); c.quadraticCurveTo(-2, -132, 0, -124); c.closePath(); }],      // horns laid back
    [...FACE, c => { c.moveTo(14, -127); c.quadraticCurveTo(7, -136, -5, -130); c.quadraticCurveTo(-11, -122, -7, -111); c.lineTo(1, -113); c.lineTo(2, -124); c.closePath(); }, c => c.ellipse(-10, -132, 7.4, 6.6, 0, 0, TAU), c => { c.moveTo(4, -123); c.quadraticCurveTo(-6, -127, -19, -131); c.quadraticCurveTo(-10, -120, 1, -114); c.closePath(); }],      // an elf with a bun
    [...FACE, c => { c.moveTo(25, -125); c.quadraticCurveTo(3, -130, -21, -123); c.quadraticCurveTo(-9, -132, -7, -134); c.quadraticCurveTo(-4, -143, 4, -143); c.quadraticCurveTo(14, -143, 15, -133); c.closePath(); }],      // a wide hat
    [...FACE, c => { c.moveTo(15, -118); c.quadraticCurveTo(20, -102, 10, -86); c.quadraticCurveTo(0, -96, -2, -112); c.closePath(); }, c => { c.moveTo(14, -127); c.quadraticCurveTo(5, -138, -5, -130); c.quadraticCurveTo(-10, -122, -7, -108); c.lineTo(1, -110); c.lineTo(2, -124); c.closePath(); }]      // a beard
  ];
  // An instrument: `at` — where the music comes out; draw(d, k) with d = {wood, wire, limb, t, go}, go 0–1 — how lively it is played.
  const BAND = [
    {at: [34, -70], voice: 'lute', draw(d) {
      const c = d.ctx, a = d.t / 190; c.save(); c.translate(24, -64); c.rotate(-.52); d.wood(q => { q.moveTo(-26, 0); q.quadraticCurveTo(-26, -20, -2, -20); q.quadraticCurveTo(14, -18, 25, -4); q.lineTo(68, -3); q.lineTo(79, 9); q.lineTo(74, 13); q.lineTo(64, 3.4); q.lineTo(25, 4); q.quadraticCurveTo(14, 18, -2, 20); q.quadraticCurveTo(-26, 20, -26, 0); q.closePath(); }); d.hole(1, 0, 5.4); for (const y of [-1.8, -.6, .6, 1.8]) d.wire([[-17, y * 2], [66, y]], y); c.restore();
      d.limb([[2, -98], [-8, -68], [26 + 4 * d.go * Math.sin(a), -60 + 7 * d.go * Math.sin(a)]]); d.limb([[8, -98], [40, -72], [62 + 4 * d.go * Math.sin(d.t / 510), -89]]);
    }},
    {at: [60, -82], voice: 'harp', draw(d) {
      d.stick([[40, -100], [52, -56], [76, -6]], 9); d.stick([[40, -102], [52, -96], [62, -112], [74, -128], [88, -128]], 6); d.stick([[88, -129], [94, -70], [80, -5]], 5.4); d.stick([[66, -3], [90, -3]], 6);
      for (let k = 0; k < 9; k++) { const q = (k + .6) / 9.2; d.wire([[mix(45, 88, q), mix(-100, -126, Math.pow(q, .8)) + 3], [mix(46, 78, q), mix(-84, -8, q)]], k); } const r = Math.sin(d.t / 330) * d.go; d.limb([[6, -98], [24, -76], [56 + 8 * r, -74 + 6 * r]]); d.limb([[2, -98], [16, -66], [58 - 9 * r, -52]]);
    }},
    {at: [50, -62], voice: 'drum', draw(d) {
      d.wood(q => { q.moveTo(25, -58); q.quadraticCurveTo(28, -34, 41, -26); q.quadraticCurveTo(40, -10, 35, 0); q.lineTo(67, 0); q.quadraticCurveTo(62, -10, 61, -26); q.quadraticCurveTo(74, -34, 77, -58); q.closePath(); }); for (let k = 0; k < 7; k++) d.wire([[28 + k * 7.6, -54], [42 + k * 3, -27]], k, .5); d.disc(51, -58, 26, 7); const hit = p => d.go * 17 * Math.pow(Math.abs(Math.sin(d.t / 240 + p)), .7); d.limb([[4, -98], [20, -76], [42, -64 - hit(0)]]); d.limb([[8, -98], [36, -84], [60, -64 - hit(1.6)]]);
    }},
    {at: [66, -94], voice: 'flute', draw(d) {
      const c = d.ctx; c.save(); c.translate(17, -114); c.rotate(.42 + .05 * d.go * Math.sin(d.t / 700)); d.stick([[0, 0], [60, 0]], 5.4); d.stick([[57, 0], [64, 0]], 8); for (let k = 0; k < 6; k++) d.hole(16 + k * 7, -.6, 1.3); c.restore(); const f = 2 * d.go * Math.sin(d.t / 130); d.limb([[2, -96], [16, -74], [36, -103 + f]]); d.limb([[8, -96], [34, -74], [54, -95 - f]]);
    }},
    {at: [40, -112], voice: 'fiddle', draw(d) {
      const c = d.ctx, m = d.go * 15 * Math.sin(d.t / 360); c.save(); c.translate(14, -108); c.rotate(-.1); d.wood(q => { q.moveTo(2, 0); q.quadraticCurveTo(2, -11, 13, -10.5); q.quadraticCurveTo(20, -6, 25, -8); q.quadraticCurveTo(34, -8.5, 35, -2); q.lineTo(60, -1.8); q.quadraticCurveTo(67, -6, 67, 1); q.quadraticCurveTo(66, 5, 60, 2); q.lineTo(35, 2); q.quadraticCurveTo(34, 8.5, 25, 8); q.quadraticCurveTo(20, 6, 13, 10.5); q.quadraticCurveTo(2, 11, 2, 0); q.closePath(); }); for (const y of [-1, 1]) d.wire([[8, y], [60, y * .5]], y); c.restore();
      d.limb([[8, -96], [40, -76], [66, -110]]); d.limb([[2, -98], [26, -72], [48 - m * .35, -78 + m]]); c.save(); c.translate(48 - m * .35, -78 + m); c.rotate(-1.92); d.stick([[-4, 0], [66, 0]], 1.8); d.wire([[0, 3.4], [64, 3.4]], 0, .7); c.restore();
    }},
    {at: [88, -122], voice: 'horn', draw(d) {
      const path = [[18, -113], [30, -84], [50, -64], [74, -64], [90, -82], [91, -112]], w = [1.8, 2.6, 4.4, 7, 10.5, 17]; d.wood(q => { path.forEach(([x, y], k) => { const a = path[Math.max(0, k - 1)], b = path[Math.min(5, k + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]), nx = (b[1] - a[1]) / l, ny = -(b[0] - a[0]) / l; q[k ? 'lineTo' : 'moveTo'](x + nx * w[k], y + ny * w[k]); }); path.slice().reverse().forEach(([x, y], j) => { const k = 5 - j, a = path[Math.max(0, k - 1)], b = path[Math.min(5, k + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]), nx = (b[1] - a[1]) / l, ny = -(b[0] - a[0]) / l; q.lineTo(x - nx * w[k], y - ny * w[k]); }); q.closePath(); }); d.disc(91, -112, 17.5, 5); d.limb([[4, -97], [18, -74], [40, -74 + 2 * d.go * Math.sin(d.t / 420)]]); d.limb([[8, -97], [40, -82], [70, -70]]);
    }},
    {at: [56, -132], voice: 'bells', draw(d) {
      const c = d.ctx, r = d.go * .22 * Math.sin(d.t / 95), up = d.go * 6 * Math.sin(d.t / 380); d.limb([[8, -98], [40, -92], [54, -118 + up]]); c.save(); c.translate(58, -134 + up); c.rotate(.3 + r); d.ring(0, 0, 20, 17, 5); for (let k = 0; k < 8; k++) { const a = k / 8 * TAU; d.disc(Math.cos(a) * 19, Math.sin(a) * 16, 3.4, 3.4); } c.restore(); d.limb([[2, -98], [22, -72], [46 + 10 * d.go * Math.abs(Math.sin(d.t / 380)), -100]]);
    }},
    {at: [46, -70], voice: 'viol', draw(d) {
      const c = d.ctx, m = d.go * 14 * Math.sin(d.t / 520); c.save(); c.translate(56, 0); c.rotate(-.17); d.stick([[0, -14], [0, 0]], 2.2); d.wood(q => { q.moveTo(0, -10); q.quadraticCurveTo(-24, -10, -24, -30); q.quadraticCurveTo(-23, -44, -13, -49); q.quadraticCurveTo(-20, -56, -19, -66); q.quadraticCurveTo(-17, -80, -4, -82); q.lineTo(-3.4, -128); q.quadraticCurveTo(-7, -140, 1, -140); q.quadraticCurveTo(7, -138, 3.4, -128); q.lineTo(4, -82); q.quadraticCurveTo(17, -80, 19, -66); q.quadraticCurveTo(20, -56, 13, -49); q.quadraticCurveTo(23, -44, 24, -30); q.quadraticCurveTo(24, -10, 0, -10); q.closePath(); }); for (const x of [-1.8, 0, 1.8]) d.wire([[x * 1.5, -26], [x, -128]], x); for (const x of [-9, 9]) d.hole(x, -44, 2, 6); c.restore(); d.limb([[8, -98], [28, -92], [36, -112 + 5 * d.go * Math.sin(d.t / 900)]]); d.limb([[2, -98], [4, -66], [26 + m, -52]]); d.stick([[22 + m, -52], [86 + m, -60]], 1.8);
    }}
  ];
  // The theme in F: every instrument has its own small phrase out of it (steps of the pentatonic scale).
  const F = [0, 2, 4, 7, 9], note = (n, base = 349.23) => base * Math.pow(2, (F[((n % 5) + 5) % 5] + 12 * Math.floor(n / 5)) / 12);
  const PHRASE = {lute: [0, 2, 3, 5, 4], harp: [0, 3, 5, 7, 8, 10], drum: [0, 0, 1, 0], flute: [5, 7, 6, 8], fiddle: [3, 5, 4, 6], horn: [0, 3, 5], bells: [5, 7, 5, 8], viol: [0, 2, 1, 3]};
  const sound = (v, kind, n, at, k) => {
    const when = v.ctx.currentTime + at, f = note(n);
    if (kind === 'lute') { v.ping(f, when, .05 * k, 1, .6, 'triangle'); v.ping(f * 2, when, .014 * k, .4, .5); }
    else if (kind === 'harp') { v.ping(f, when, .05 * k, 2.2, .8); v.ping(f * 2.01, when, .012 * k, .9, .6); v.ping(f * 3, when, .005 * k, .4, .4); }
    else if (kind === 'drum') { v.ping(f / 4, when, .16 * k, .5, .35); v.noise(when, .07, .03 * k, 'lowpass', 900, 200, .3); }
    else if (kind === 'flute') v.pad([f], at, .07, .14, .5, .026 * k);
    else if (kind === 'fiddle') v.pad([f, f * 1.003], at, .1, .16, .55, .03 * k);
    else if (kind === 'horn') v.pad([f / 2, f], at, .12, .3, .9, .03 * k);
    else if (kind === 'bells') { v.ping(f * 4, when, .034 * k, 1, .6); v.noise(when, .09, .016 * k, 'highpass', 7000, 8000, .4); }
    else v.pad([f / 2, f / 2 * 1.004], at, .14, .26, .8, .034 * k);
  };

  class BardsRoom extends kit.RoomBase {
    constructor(scene) {
      super(scene, 'bards');
      const rand = rng(6120);
      this.tint = scene.players.map((_, i) => { const c = HUES[i % HUES.length]; return {rgb: c, glow: kit.glowSprite(c), soft: kit.softSprite(c), dark: tone(c, .3), mid: tone(c, .62), light: tone(c, 1, .12), hot: tone(c, 1, .62), veil: this.veil(c)}; });
      this.sky = Array.from({length: 170}, () => ({x: (rand() * 2 - 1) * 1300, y: -900 + Math.pow(rand(), .85) * 980, s: .5 + rand() * .7, p: rand() * TAU, v: 800 + rand() * 2400}));
      this.haze = [{x: -420, y: 60, r: 640, c: 'blue', a: .26, v: 12000}, {x: 480, y: 40, r: 660, c: 'indigo', a: .3, v: 14000}].map(h => ({...h, p: rand() * TAU}));
      const bank = (many, y, dy, h, a, v) => Array.from({length: many}, (_, k) => ({x: rand() * 2600, y: y + (rand() - .5) * dy, w: 460 + rand() * 500, h: h * (.7 + rand() * .6), v: (k % 2 ? 1 : -1) * (v + rand() * v), a: a * (.7 + rand() * .6), p: rand() * TAU}));
      this.far = bank(8, 134, 50, 54, .5, 8); this.pale = kit.mistSprite([116, 140, 190], 33);
      this.notes = scene.players.map((_, i) => Array.from({length: 9}, (_, k) => ({d: k / 9 + rand() * .06, v: 5200 + rand() * 2600, line: Math.floor(rand() * 5) - 2, kind: Math.floor(rand() * 3), p: rand() * TAU, i})));
      this.cast = scene.players.map((_, i) => ({band: i % 8, head: (i * 3 + 1) % 8}));
    }

    // One ray of the northern lights: bright below, melting upwards and to the sides.
    veil(rgb) {
      const c = kit.canvas(48, 256), ctx = c.getContext('2d'), g = ctx.createLinearGradient(0, 0, 0, 256), q = a => `rgba(${rgb.join(',')},${a})`; g.addColorStop(0, q(0)); g.addColorStop(.35, q(.12)); g.addColorStop(.72, q(.5)); g.addColorStop(.9, q(1)); g.addColorStop(.95, q(.7)); g.addColorStop(1, q(0)); ctx.fillStyle = g; ctx.fillRect(0, 0, 48, 256);
      const m = ctx.createLinearGradient(0, 0, 48, 0); for (let k = 0; k <= 8; k++) m.addColorStop(k / 8, `rgba(0,0,0,${Math.pow(Math.sin(Math.PI * k / 8), 2)})`); ctx.globalCompositeOperation = 'destination-in'; ctx.fillStyle = m; ctx.fillRect(0, 0, 48, 256); return c;
    }

    arrange() {
      const s = this.scene, n = s.players.length, u = s.unit, pitch = this.pitch = Math.min(240, 1480 / n), K = this.K = Math.min(1.08, pitch / 190);
      this.xs = s.players.map((_, i) => (i - (n - 1) / 2) * pitch); this.feet = this.xs.map(x => hill(x) + 2); this.dir = this.xs.map(x => x > 1 ? -1 : 1); this.seat = this.xs.map((x, i) => x - this.dir[i] * 20 * K);      // the figure with its instrument is wider in front
      this.mouth = this.xs.map((_, i) => { const [x, y] = BAND[this.cast[i].band].at; return {x: this.seat[i] + this.dir[i] * x * K, y: this.feet[i] + y * K}; });
      this.anchors = this.mouth.map(p => this.px(p.x, p.y)); this.ground = this.paintGround();
      this.nodes.forEach((node, i) => { const p = this.px(this.xs[i], 226); this.put(node.card, p.x, p.y, (pitch - 22) * u); const size = 33 * Math.max(.8, K) * u, q = this.px(this.xs[i], this.feet[i] - 186 * K); this.put(node.icon, q.x, q.y - size / 2, size); });
    }

    paintGround() {
      const {canvas: sheet, ctx} = this.sheet(), u = this.scene.unit, o = this.px(0, 0), rand = rng(77); ctx.translate(o.x, o.y); ctx.scale(u, u); ctx.lineCap = 'round';
      const wood = (base, high, color, seed, step) => {      // a line of firs, higher towards the sides
        ctx.fillStyle = color; ctx.beginPath(); ctx.moveTo(-1700, 400); for (let x = -1700; x < 1700; x += step) { const w = 80, top = base - 8 + 9 * Math.sin(x / w + seed); ctx.lineTo(x, top); } ctx.lineTo(1700, 400); ctx.closePath(); ctx.fill(); ctx.beginPath();
        for (let x = -1700; x < 1700; x += step * (.45 + rand() * .9)) { const far = Math.min(1.5, Math.abs(x) / 800), h = high * (.5 + .45 * Math.abs(Math.sin(x / 137 + seed)) + .75 * far) * (.6 + rand() * .6), y = base + 6, hw = h * (.17 + rand() * .05), tiers = 6; ctx.moveTo(x - hw, y); for (let k = 0; k < tiers; k++) { const q = 1 - k / tiers; ctx.lineTo(x - hw * q, y - h * k / tiers - h * .05); ctx.lineTo(x - hw * q * .62, y - h * (k + .72) / tiers); } ctx.lineTo(x, y - h * 1.04); for (let k = tiers - 1; k >= 0; k--) { const q = 1 - k / tiers; ctx.lineTo(x + hw * q * .62, y - h * (k + .72) / tiers); ctx.lineTo(x + hw * q, y - h * k / tiers - h * .05); } ctx.lineTo(x + hw, y); } ctx.fill();
      };
      wood(140, 56, 'rgb(20,36,60)', 1, 15); wood(162, 78, 'rgb(9,17,33)', 4, 22);
      const g = ctx.createLinearGradient(0, GROUND, 0, 450); g.addColorStop(0, '#0a1020'); g.addColorStop(.35, '#050812'); g.addColorStop(1, '#020308'); ctx.fillStyle = g; ctx.beginPath(); ctx.moveTo(-1700, 4000); for (let x = -1700; x <= 1700; x += 10) ctx.lineTo(x, hill(x)); ctx.lineTo(1700, 4000); ctx.closePath(); ctx.fill();
      for (const [color, w, many, high] of [['rgba(150,180,230,.34)', 1, 260, 9], ['#070c18', 1.5, 520, 12]]) { ctx.strokeStyle = color; ctx.lineWidth = w; ctx.beginPath(); for (let k = 0; k < many; k++) { const x = (rand() * 2 - 1) * 1300, y = hill(x) + 2 + rand() * 3, h = high * (.4 + rand() * .8), lean = (rand() - .4) * h * .7; ctx.moveTo(x, y); ctx.quadraticCurveTo(x + lean * .2, y - h * .6, x + lean, y - h); } ctx.stroke(); }
      return sheet;
    }

    // ---- Sound ---------------------------------------------------------------------------------------------
    render(i, node, player, iconChanged) {
      const grew = !this.root.hidden && node.done > node.to, done = !this.root.hidden && node.ready && node.readyAt === null; super.render(i, node, player, iconChanged); if (!grew && !done) return;
      const kind = BAND[this.cast[i].band].voice, tune = PHRASE[kind], many = done ? tune.length : Math.min(tune.length, 2 + Math.round(node.progress * 3)); this.scene.play(v => { if (done) v.duckMusic(); for (let k = 0; k < many; k++) sound(v, kind, tune[k] + (done && k === many - 1 ? 2 : 0), .1 + k * .19, done ? 1 : .8); });
    }

    phase(phase) {
      super.phase(phase); if (phase !== 'departing') return; const kinds = [...new Set(this.cast.map(c => BAND[c.band].voice))];      // the theme: the more bards, the fuller it is
      const theme = [[0, 0], [3, .36], [5, .72], [4, 1.26], [3, 1.44], [2, 1.8], [3, 2.16], [5, 2.52], [7, 2.88], [8, 3.24], [7, 3.6]];
      this.scene.play(v => { v.duckMusic(); kinds.forEach((kind, j) => { for (const [k, [n, at]] of theme.entries()) { if (kind === 'drum') { sound(v, kind, k % 3 ? 0 : 1, .5 + k * .36, .6); continue; } if (kind === 'horn' && k % 3) continue; if (kind === 'viol' && k % 2) continue; if (kind === 'bells' && k % 4) continue; sound(v, kind, n + (kind === 'harp' ? 5 : kind === 'viol' ? -5 : j % 3 === 2 ? 2 : 0), .5 + at + (j % 3) * .012, .62); } }); });
    }

    // ---- The frame -----------------------------------------------------------------------------------------
    play(i) { return Math.pow(this.level(i) / this.scene.segments, .8) * this.lit(i); }

    paint(ctx, t) {
      const s = this.scene, u = s.unit, W = s.width, H = s.height, reduced = s.reduced, sp = this.sprites, n = s.players.length, wave = (v, p) => reduced ? .5 : .5 + .5 * Math.sin(t / v + p), left = this.leaving(), all = left < 0 ? 0 : ease((left - 300) / 2400), plays = this.xs.map((_, i) => this.play(i)), sum = plays.reduce((a, b) => a + b, 0) / n;
      const back = ctx.createLinearGradient(0, this.px(0, -450).y, 0, this.px(0, 190).y); back.addColorStop(0, '#03040c'); back.addColorStop(.55, '#070d20'); back.addColorStop(.86, '#10203c'); back.addColorStop(1, '#1b3250'); ctx.fillStyle = back; ctx.fillRect(0, 0, W, H); ctx.globalCompositeOperation = 'lighter';
      for (const h of this.haze) { const p = this.px(h.x + (reduced ? 0 : 50 * Math.sin(t / h.v + h.p)), h.y + (reduced ? 0 : 20 * Math.cos(t / h.v * 1.3 + h.p))), r = h.r * u; ctx.globalAlpha = h.a; ctx.drawImage(sp.soft[h.c], p.x - r, p.y - r * .5, r * 2, r); }
      for (const d of this.sky) { const p = this.px(d.x, d.y); if (p.y < 0) continue; const k = (.3 + .7 * Math.pow(wave(d.v, d.p), 2)) * (1 - .9 * clamp01((d.y + 90) / 170)) * (1 - .45 * sum); if (k < .03) continue; this.glow(sp.glow.white, p.x, p.y, 7 * d.s * u, .5 * k); this.glow(sp.core, p.x, p.y, 1.2 * d.s * u, k); }
      this.drawLights(t, plays, all);
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(this.ground, 0, 0, W, H); this.banks(this.far, .55, this.pale);
      for (let i = 0; i < n; i++) this.drawStaff(i, t, plays[i], wave, all);
      for (let i = 0; i < n; i++) this.drawBard(i, t, plays[i], wave);
      for (let i = 0; i < n; i++) this.drawOver(i, t, plays[i], wave, all);
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // The northern lights: two curtains across the sky, every player lights the part over their place.
    drawLights(t, plays, all) {
      const ctx = this.ctx, s = this.scene, u = s.unit, time = s.reduced ? 40000 : t, n = plays.length, half = Math.min(1000, s.width / u / 2 + 40), step = 15, wide = mix(this.pitch * .62, this.pitch * .95, all); ctx.globalCompositeOperation = 'lighter';
      const line = (x, b) => (b ? -196 : -92) + 34 * Math.sin(x / 230 + time / 5200 + b * 2) + 17 * Math.sin(x / 88 - time / 3300 + b) - 70 * all * Math.cos(x / 620) * (b ? 1.1 : 1) - .00006 * x * x * (1 - all);
      for (const b of [1, 0]) for (let x = -half; x <= half; x += step) {
        const fold = .5 + .5 * Math.sin(x / 47 + time / 1900 + b * 3) * Math.sin(x / 113 - time / 2700), ray = .55 + .45 * Math.sin(x / 13.7 + time / 900 + 2 * Math.sin(x / 61)), y = line(x, b) + 16 * fold;
        for (let i = 0; i < n; i++) { const d = Math.abs(x - this.xs[i]) / wide; if (d > 1.5 || plays[i] < .02) continue; const a = Math.exp(-2.6 * d * d) * plays[i] * (.34 + .66 * fold) * ray * (b ? .4 : .62) * (1 + .12 * all) * (1 + .2 * this.readiness(i)); if (a < .012) continue; const h = (b ? 190 : 250) * (.4 + .6 * plays[i]) * (.62 + .5 * fold) * (1 + .25 * all), p = this.px(x, y); ctx.globalAlpha = Math.min(1, a); ctx.drawImage(this.tint[i].veil, p.x - step * 1.9 * u, p.y - h * u, step * 3.8 * u, h * 1.06 * u); }
      }
    }

    // The strings of light that rise from the instrument, with notes on them.
    path(i, f, t, line) {
      const m = this.mouth[i], d = this.dir[i], time = this.scene.reduced ? 2000 : t, spread = 5.2 * this.K * Math.pow(f, .6) * (1 + .5 * Math.sin(f * 5 + time / 1300)); return {x: m.x + d * 46 * this.K * Math.sin(f * 2.5) * (1 - .3 * f) + 15 * f * Math.sin(f * 6.4 - time / 1100 + i) - d * 26 * f * f + line * spread * .62, y: mix(m.y, -150, f) + line * spread * .8};
    }
    drawStaff(i, t, play, wave, all) {
      if (play <= .01) return; const ctx = this.ctx, u = this.scene.unit, tint = this.tint[i], sp = this.sprites, reduced = this.scene.reduced, fight = this.mood(i, 'fight'), loot = this.mood(i, 'loot'), lines = 1 + play * 4.2, reach = mix(.35, 1, ease(play * 1.6)); ctx.globalCompositeOperation = 'lighter';
      for (let k = 0; k < 5; k++) { const a = clamp01(lines - k); if (a <= 0) continue; const line = [0, -1, 1, -2, 2][k], pts = []; for (let j = 0; j <= 22; j++) { const p = this.path(i, j / 22 * reach, t, line); pts.push(this.px(p.x, p.y)); } const g = ctx.createLinearGradient(0, pts[0].y, 0, pts[22].y); g.addColorStop(0, tint.hot); g.addColorStop(.5, tint.light); g.addColorStop(1, 'rgba(0,0,0,0)'); this.line(pts, 1.3 * u, g, (.5 + .16 * wave(700, k + i)) * a * (1 - .3 * fight)); }
      const many = Math.round(1 + play * 5); this.notes[i].forEach((q, j) => { if (j >= many) return; const f = reduced ? (q.d * .9 + .05) % 1 : (q.d + t / q.v) % 1, a = Math.sin(Math.PI * clamp01(f * 1.04)) * (f < reach ? 1 : 0), p = this.path(i, f, t, q.line), at = this.px(p.x, p.y); if (a <= .03) return; this.glow(loot > .5 ? sp.glow.gold : tint.glow, at.x, at.y, (13 + 7 * loot) * this.K * u, .8 * a); this.note(at, (3.1 + 1.1 * loot) * this.K * u, q.kind, loot > .5 ? '#ffd98a' : tint.hot, a, Math.sin(t / 600 + q.p) * .2); });
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }
    note(p, r, kind, color, a, turn) {
      const ctx = this.ctx; ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(turn); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = Math.min(1, a); ctx.fillStyle = ctx.strokeStyle = color; ctx.lineWidth = r * .42; ctx.beginPath(); ctx.ellipse(0, 0, r * 1.15, r * .85, -.4, 0, TAU); if (kind === 2) ctx.ellipse(r * 3.4, -r * .5, r * 1.15, r * .85, -.4, 0, TAU); ctx.fill(); ctx.beginPath(); ctx.moveTo(r, -r * .2); ctx.lineTo(r, -r * 4.6); if (kind === 1) ctx.quadraticCurveTo(r * 1.5, -r * 3.4, r * 2.9, -r * 2.9); if (kind === 2) { ctx.lineTo(r * 4.4, -r * 5.1); ctx.lineTo(r * 4.4, -r * .7); } ctx.stroke(); ctx.restore();
    }

    drawBard(i, t, play, wave) {
      const ctx = this.ctx, u = this.scene.unit, K = this.K, tint = this.tint[i], sp = this.sprites, lit = this.lit(i), reduced = this.scene.reduced, o = this.px(this.seat[i], this.feet[i]), m = this.px(this.mouth[i].x, this.mouth[i].y), cast = this.cast[i], fight = this.mood(i, 'fight'), rest = this.mood(i, 'rest'), go = reduced ? 0 : clamp01(play * 1.3) * (1 + .35 * fight) * (1 - .55 * rest), since = this.landedFor(i), flash = reduced || since > 1600 || since < 0 ? 0 : Math.pow(1 - clamp01(since / 1600), 2), bright = .3 * lit + .7 * play, step = t - this.nodes[i].at, beat = !reduced && step > 0 && step < 1500 && this.nodes[i].to > this.nodes[i].from ? Math.sin(Math.PI * step / 1500) : 0;
      ctx.globalCompositeOperation = 'lighter'; const g = this.px(this.xs[i], this.feet[i]); ctx.globalAlpha = .16 + .4 * bright; ctx.drawImage(tint.soft, g.x - 118 * K * u, g.y - 16 * u, 236 * K * u, 42 * u); this.glow(tint.soft, m.x, m.y, (84 + 70 * flash + 40 * beat) * K * u, .2 * lit + .4 * play + .6 * flash + .3 * beat);
      ctx.save(); ctx.translate(o.x, o.y); ctx.scale(this.dir[i] * K * u, K * u); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.lineJoin = ctx.lineCap = 'round';
      const rim = `rgba(${tint.rgb.map(v => Math.round(mix(v, 190, .35))).join(',')},${(.34 + .5 * bright).toFixed(2)})`, solid = (...parts) => { for (const [dy, color] of [[-1.5, rim], [0, INK]]) { ctx.save(); ctx.translate(dy ? .7 : 0, dy); ctx.fillStyle = color; for (const trace of parts) { ctx.beginPath(); trace(ctx); ctx.fill(); } ctx.restore(); } };
      const stump = c => { c.moveTo(-30, 4); c.lineTo(-26, -32); c.quadraticCurveTo(-6, -37, 16, -32); c.lineTo(20, 4); c.closePath(); }; solid(stump);
      const sway = go * .035 * Math.sin(t / 620 + i * 1.3); ctx.translate(0, -30); ctx.rotate(sway); ctx.translate(0, 30); solid(COAT); ctx.fillStyle = INK; ctx.beginPath(); stump(ctx); ctx.fill(); ctx.save(); ctx.translate(5, -108); ctx.rotate(go * .07 * Math.sin(t / 520 + i)); ctx.translate(-5, 108); solid(...HEADS[cast.head]); ctx.restore();
      const paint = ctx.createLinearGradient(0, -130, 0, 0); paint.addColorStop(0, tint.light); paint.addColorStop(1, tint.mid); const a0 = mix(.16, 1, bright);
      const under = trace => { ctx.globalAlpha = 1; ctx.fillStyle = '#0c1020'; ctx.beginPath(); trace(ctx); ctx.fill(); ctx.strokeStyle = rim; ctx.lineWidth = 1.1; ctx.stroke(); };
      const pen = (pts, w, color, a = 1) => { ctx.globalAlpha = a; ctx.strokeStyle = color; ctx.lineWidth = w; ctx.beginPath(); ctx.moveTo(pts[0][0], pts[0][1]); if (pts.length === 2) ctx.lineTo(pts[1][0], pts[1][1]); else { for (let k = 1; k < pts.length - 1; k++) { const e = k === pts.length - 2 ? pts[k + 1] : [(pts[k][0] + pts[k + 1][0]) / 2, (pts[k][1] + pts[k + 1][1]) / 2]; ctx.quadraticCurveTo(pts[k][0], pts[k][1], e[0], e[1]); } } ctx.stroke(); ctx.globalAlpha = 1; };
      const bent = (pts, w, color) => { ctx.strokeStyle = color; ctx.lineWidth = w; ctx.beginPath(); pts.forEach((p, k) => ctx[k ? 'lineTo' : 'moveTo'](p[0], p[1])); ctx.stroke(); };
      BAND[cast.band].draw({ctx, t: reduced ? 0 : t + i * 377, go,
        wood: trace => { under(trace); ctx.globalAlpha = a0; ctx.fillStyle = paint; ctx.beginPath(); trace(ctx); ctx.fill(); ctx.globalAlpha = .75 * a0; ctx.strokeStyle = tint.hot; ctx.lineWidth = 1; ctx.stroke(); ctx.globalAlpha = 1; },
        stick: (pts, w) => { pen(pts, w + 1.6, rim); pen(pts, w, '#0c1020'); pen(pts, w, paint, a0); },
        disc: (x, y, rx, ry) => { ctx.globalAlpha = 1; ctx.fillStyle = '#0c1020'; ctx.beginPath(); ctx.ellipse(x, y, rx, ry, 0, 0, TAU); ctx.fill(); ctx.globalAlpha = a0; ctx.fillStyle = tint.hot; ctx.fill(); ctx.globalAlpha = 1; },
        ring: (x, y, rx, ry, w) => { for (const [c, a, q] of [[rim, 1, w + 1.6], ['#0c1020', 1, w], [paint, a0, w]]) { ctx.globalAlpha = a; ctx.strokeStyle = c; ctx.lineWidth = q; ctx.beginPath(); ctx.ellipse(x, y, rx, ry, 0, 0, TAU); ctx.stroke(); } ctx.globalAlpha = 1; },
        hole: (x, y, r, ry = r) => { ctx.fillStyle = '#080a14'; ctx.beginPath(); ctx.ellipse(x, y, r, ry, 0, 0, TAU); ctx.fill(); },
        wire: (pts, k, a = 1) => { const tremble = go > .05 ? .5 + .5 * Math.sin(t / 60 + k * 2.4) : .4; pen(pts, 1, tint.hot, a * mix(.2, .55 + .45 * tremble, bright)); },
        limb: pts => { bent(pts, 11, rim); bent(pts, 9.4, INK); }
      });
      ctx.restore(); ctx.globalCompositeOperation = 'lighter'; const r = (30 + 30 * flash + 16 * beat) * K * u; this.glow(tint.glow, m.x, m.y, r, (.22 + .3 * wave(900, i)) * bright + flash + .4 * beat); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    drawOver(i, t, play, wave, all) {
      const ctx = this.ctx, u = this.scene.unit, K = this.K, sp = this.sprites, reduced = this.scene.reduced, ready = this.readiness(i), m = this.px(this.mouth[i].x, this.mouth[i].y), fight = this.mood(i, 'fight'), rest = this.mood(i, 'rest'), tint = this.tint[i]; ctx.globalCompositeOperation = 'lighter';
      if (fight > 0) { for (let k = 0; k < 3; k++) { const f = reduced ? .25 + k * .25 : (t / 1050 + k / 3) % 1, r = mix(14, 104, easeOut(f)) * K * u; ctx.globalAlpha = fight * Math.pow(1 - f, 1.5) * .85; ctx.strokeStyle = '#ff6a4c'; ctx.lineWidth = mix(4, 1, f) * u; ctx.beginPath(); ctx.ellipse(m.x, m.y, r, r * .86, 0, 0, TAU); ctx.stroke(); } this.glow(sp.glow.red, m.x, m.y, 52 * K * u, fight * (.35 + .45 * Math.pow(wave(170, 0), 2))); }      // war drums
      if (rest > 0) { const x = this.seat[i] - this.dir[i] * 62 * K, p = this.px(x, hill(x) + 2), v = .8 + .2 * wave(140, i) * wave(90, i * 2); this.glow(sp.soft.ember, p.x, p.y - 8 * u, 96 * K * u, .85 * rest * v); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = rest; ctx.strokeStyle = INK; ctx.lineWidth = 3.6 * K * u; ctx.lineCap = 'round'; ctx.beginPath(); for (const d of [-1, 1]) { ctx.moveTo(p.x - d * 13 * K * u, p.y); ctx.lineTo(p.x + d * 11 * K * u, p.y - 6 * K * u); } ctx.stroke(); ctx.globalCompositeOperation = 'lighter'; for (let j = 0; j < 5; j++) { const f = (reduced ? j * .2 : t / 640 + j * .2) % 1, w = (11 - 8 * f) * K * u; ctx.globalAlpha = rest * Math.sin(Math.PI * Math.min(1, f + .2)) * .9; ctx.drawImage(sp.glow.ember, p.x + Math.sin(j * 2.2 + t / 300) * 3 * u - w, p.y - 6 * u - f * 30 * K * u - w * 1.3, w * 2, w * 2.6); } this.glow(sp.core, p.x, p.y - 6 * u, 5 * K * u, .9 * rest); }
      if (ready > 0 && all < 1) { const x = this.xs[i], y = this.feet[i] - 190 * K, c = this.px(x, y), k = ready * (1 - all), size = 46 * Math.max(.8, K); this.glow(sp.soft.gold, c.x, c.y, size * 1.1 * u, (.44 + .06 * wave(1500, i)) * k); this.glow(tint.soft, c.x, c.y, size * 1.7 * u, .3 * k); for (const pts of this.signPaths(x, y, size)) { const p = pts.map(q => this.px(q.x, q.y)); this.line(p, Math.max(1.2, size * .07) * u, 'rgb(255,176,84)', .42 * k); this.line(p, Math.max(1, size * .034) * u, 'rgb(255,238,200)', k); } }
      if (all > 0 && i === 0) { const c = this.px(0, -372); this.glow(sp.soft.gold, c.x, c.y, 330 * u, (.42 + .06 * wave(1300, 0)) * all); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }
  }
  BardsRoom.prototype.banks = kit.IntroBase.prototype.banks;

  Scene.registerRoom('bards', {name: 'Оркестр бардов', create: scene => new BardsRoom(scene)});
})();
