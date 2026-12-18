/* Intro «Котёл алхимика»: a hill at night, pines in the mist, a cauldron on its last embers — a black shape with light
   inside. A vial hangs on a branch for every player. An arrival: the vial fills with the player's colour, a drop of it
   flies into the cauldron and a veil of coloured smoke begins to rise. The veils only climb and sway until the last
   one is there — then they bend into the campaign sign. The finale: the vials give up their light, spark by spark, and
   the sign turns gold.
   Everything is a silhouette, haze or light: no painted surfaces. */
(function () {
  'use strict';
  const Scene = window.RitualScene, Geo = window.RitualGeo, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng, canvas, beat} = kit;
  const T = Scene.timing, F = Scene.beats;
  const SCALE = .8, SY = -142;                                                 // the sign in the smoke
  const BREW = {y: 214, rx: 128, ry: 17};                                      // the surface of the brew
  const FILL = 620, FLY_AT = 420, LAND_AT = 1420, RISE = 2600;                 // ms of an arrival
  const GATHER = 1900, STEPS = 44, STRANDS = 9;                                // a veil of smoke bends into its part of the sign
  const inSmoke = p => ({x: p.x * SCALE, y: SY + (p.y + 2) * SCALE});
  const hill = x => 338 + 64 * Math.pow(Math.abs(x) / 800, 1.7) + 5 * Math.sin(x * .011 + 1) + 2.4 * Math.sin(x * .031);

  class CauldronIntro extends kit.IntroBase {
    constructor(scene) {
      super(scene);
      const s = scene, n = s.players.length, rand = rng(7717 + n * 3);
      this.signLead = 200; this.partings = true;
      this.stars = s.geo.pts.map(p => inSmoke({x: p.sx, y: p.sy}));
      this.inked = Geo.fragments(s.geo, inSmoke, 5);
      this.tint = s.players.map((_, i) => {
        const c = HUES[i % HUES.length], rgb = m => `rgb(${c.map(v => Math.round(mix(v, 255, m))).join(',')})`;
        return {c, glow: kit.glowSprite(c), soft: kit.softSprite(c), line: rgb(.18), hot: rgb(.74)};
      });
      const rows = [Math.ceil(n / 2), Math.floor(n / 2)];
      this.vials = s.players.map((_, i) => {
        const right = i % 2, side = right ? 1 : -1, row = Math.floor(i / 2), q = rows[right] > 1 ? row / (rows[right] - 1) : .4;
        return {side, x: side * mix(556, 384, q), y: mix(-232, 168, q) + (right ? 22 : -8), land: {x: -side * 18 + (rand() - .5) * 120, y: BREW.y + (rand() - .5) * 12}, p: rand() * TAU, foot: ((i + .5) / n - .5) * 150};
      });
      this.night = Array.from({length: 210}, () => { const bright = rand() < .09; return {x: (rand() * 2 - 1) * 900, y: -480 + Math.pow(rand(), 1.15) * 700, s: bright ? 1.5 : .55 + rand() * .55, bright, a: .25 + rand() * .75, p: rand() * TAU, v: 900 + rand() * 2600}; });
      this.haze = [                                              // great soft patches of night, as in «Созвездие»
        {x: -330, y: -210, r: 520, c: 'violet', a: .2, v: 11000}, {x: 250, y: -250, r: 560, c: 'blue', a: .2, v: 13000}, {x: 520, y: 40, r: 520, c: 'teal', a: .13, v: 9000}, {x: -560, y: 120, r: 520, c: 'blue', a: .15, v: 12000}, {x: 0, y: -40, r: 430, c: 'teal', a: .13, v: 8000}, {x: -600, y: -380, r: 420, c: 'blue', a: .2, v: 10000}, {x: 620, y: -370, r: 420, c: 'violet', a: .2, v: 12500}
      ].map(h => ({...h, p: rand() * TAU}));
      this.clouds = Array.from({length: 9}, () => ({x: rand() * 2400, y: -380 + rand() * 520, w: 620 + rand() * 560, h: 240 + rand() * 220, v: 5 + rand() * 7, a: .1 + rand() * .12}));
      this.fog = Array.from({length: 11}, (_, k) => ({x: rand() * 2000, y: 196 + k * 17 + rand() * 20, w: 520 + rand() * 480, h: 70 + rand() * 70, v: (k % 2 ? 1 : -1) * (6 + rand() * 9), a: .2 + rand() * .2, p: rand() * TAU}));
      this.breath = Array.from({length: 13}, () => ({x: (rand() * 2 - 1) * 70, p: rand(), v: .03 + rand() * .025, r: 90 + rand() * 90, w: rand() * TAU}));
      this.sparks = Array.from({length: 12}, () => ({x: (rand() * 2 - 1) * 70, p: rand(), v: .07 + rand() * .08, w: rand() * TAU}));
      this.fire = [-88, -60, -32, -4, 26, 56, 86].map((x, k) => ({x, y: 356, h: (k % 2 ? 66 : 48) * (1 - Math.abs(x) / 260), w: 27, p: rand() * TAU, v: .55 + rand() * .3}));
      this.flies = Array.from({length: 13}, (_, k) => ({x: (k % 2 ? 1 : -1) * (190 + rand() * 560), y: 190 + rand() * 120, p: rand() * TAU, q: rand() * TAU, v: 2600 + rand() * 2200, b: 1500 + rand() * 1600}));
      this.idle = [{foot: -26, p: 1.1, c: [120, 226, 214]}, {foot: 30, p: 3.7, c: [112, 170, 240]}].map(q => ({...q, line: `rgb(${q.c.join(',')})`, hot: 'rgb(216,246,246)', soft: kit.softSprite(q.c)}));
      this.mistBlue = kit.mistSprite([70, 96, 160], 5); this.mistPale = kit.mistSprite([104, 134, 178], 4);
    }

    place(p) { const m = inSmoke(p); return this.px(m.x, m.y); }
    focus() { return this.place(this.scene.geo.focus); }
    lights() { return this.stars.map(p => this.px(p.x, p.y)); }

    layout() {
      this.anchors = this.vials.map(v => ({...this.px(v.x + v.side * 66, v.y + 8), ux: v.side, uy: 0}));
      this.starsPx = this.stars.map(p => this.px(p.x, p.y));
      this.runs = this.inked.map(list => list.map(run => run.map(p => this.px(p.x, p.y))));
      this.bent = this.runs.map(list => list.map(run => {                       // the same parts as evenly spaced points, from the lower end up
        const way = run[0].y >= run[run.length - 1].y ? run : [...run].reverse(), far = [0]; for (let k = 1; k < way.length; k++) far.push(far[k - 1] + Math.hypot(way[k].x - way[k - 1].x, way[k].y - way[k - 1].y));
        const all = far[far.length - 1] || 1, out = []; for (let k = 0, j = 1; k <= STEPS; k++) { const d = all * k / STEPS; while (j < way.length - 1 && far[j] < d) j++; const q = clamp01((d - far[j - 1]) / (far[j] - far[j - 1] || 1)); out.push({x: mix(way[j - 1].x, way[j].x, q), y: mix(way[j - 1].y, way[j].y, q)}); } return out;
      }));
      this.scene.title.style.top = 'calc(50% + var(--ru) * 404px)';
      this.back = this.paintPines();
      this.front = this.paintHill(); this.pot = this.paintPot(); this.boughs = this.paintBoughs();
      this.swirl = [[92, 214, 200], [70, 130, 196]].map((c, k) => this.paintArm(c, 3 + k)); this.arms = this.tint.map((q, i) => this.paintArm(q.c, 20 + i)); this.goldArm = this.paintArm([255, 190, 92], 5);
    }

    // A soft streak of colour that winds into the brew, 220 × 220.
    paintArm(c, seed) {
      const sheet = canvas(220, 220), ctx = sheet.getContext('2d'), rand = rng(seed), turns = 1.2 + rand() * .4, N = 60;
      ctx.translate(110, 110); ctx.lineCap = 'round';
      for (const [w, a] of [[40, .05], [26, .09], [14, .16], [6, .2]]) for (let k = 0; k < N; k++) {
        const at = j => { const q = j / N, t = q * turns * TAU, r = 98 * Math.pow(1 - q, .85) + 6; return [Math.cos(t) * r, Math.sin(t) * r]; }, q = k / N;
        ctx.strokeStyle = `rgba(${c.join(',')},${a * Math.sin(Math.PI * Math.min(1, q * 1.1 + .04))})`; ctx.lineWidth = w * (1 - q * .7); ctx.beginPath(); ctx.moveTo(...at(k)); ctx.lineTo(...at(k + 1)); ctx.stroke();
      }
      return sheet;
    }

    // Two ridges of pines far away, each paler than the one in front of it.
    paintPines() {
      const u = this.scene.unit, rand = rng(318);
      return [{base: 214, amp: 34, color: '#101b3a', size: 30, step: 15, seed: 1.2}, {base: 262, amp: 46, color: '#0a1128', size: 52, step: 24, seed: 4.1}].map(r => {
        const {canvas: sheet, ctx} = this.sheet(), ridge = x => r.base - r.amp * Math.pow(Math.abs(x) / 800, 1.4) + 10 * Math.sin(x * .006 + r.seed) + 5 * Math.sin(x * .017 + r.seed * 2);
        ctx.fillStyle = r.color; ctx.beginPath(); let p = this.px(-1000, 520); ctx.moveTo(p.x, p.y); for (let x = -1000; x <= 1000; x += 12) { p = this.px(x, ridge(x)); ctx.lineTo(p.x, p.y); } p = this.px(1000, 520); ctx.lineTo(p.x, p.y); ctx.fill();
        for (let x = -990; x < 990; x += r.step * (.5 + rand() * .9)) {
          const h = r.size * (.55 + rand() * .75), w = h * .2, o = this.px(x, ridge(x) + 3); ctx.beginPath(); ctx.moveTo(o.x, o.y - h * u);
          for (let k = 1; k <= 5; k++) { const y = o.y - h * (1 - k / 5) * u, half = w * (k / 5) * u; ctx.lineTo(o.x + half, y); ctx.lineTo(o.x + half * .45, y - h * .02 * u); } ctx.lineTo(o.x, o.y);
          for (let k = 5; k >= 1; k--) { const y = o.y - h * (1 - k / 5) * u, half = w * (k / 5) * u; ctx.lineTo(o.x - half * .45, y - h * .02 * u); ctx.lineTo(o.x - half, y); } ctx.closePath(); ctx.fill();
        }
        return sheet;
      });
    }

    // The hill with the grass on it.
    paintHill() {
      const u = this.scene.unit, rand = rng(77), {canvas: sheet, ctx} = this.sheet(), at = (x, y) => this.px(x, y), a = at(0, 330), b = at(0, 480), g = ctx.createLinearGradient(0, a.y, 0, b.y); g.addColorStop(0, '#060a17'); g.addColorStop(1, '#020308');
      ctx.fillStyle = g; ctx.beginPath(); let p = at(-1000, 4000); ctx.moveTo(p.x, p.y); for (let x = -1000; x <= 1000; x += 10) { p = at(x, hill(x)); ctx.lineTo(p.x, p.y); } p = at(1000, 4000); ctx.lineTo(p.x, p.y); ctx.fill();
      ctx.strokeStyle = '#060a17'; ctx.lineCap = 'round';
      for (let k = 0; k < 520; k++) { const x = (rand() * 2 - 1) * 960, y = hill(x) + 3, h = (6 + rand() * 15) * (Math.abs(x) < 110 ? .5 : 1), bend = (rand() - .5) * 12, o = at(x, y), q = at(x + bend * .4, y - h * .6), e = at(x + bend, y - h); ctx.lineWidth = (.8 + rand() * 1.1) * u; ctx.beginPath(); ctx.moveTo(o.x, o.y); ctx.quadraticCurveTo(q.x, q.y, e.x, e.y); ctx.stroke(); }
      return sheet;
    }

    // The cauldron on its three legs, as black as the hill.
    paintPot() {
      const u = this.scene.unit, {canvas: sheet, ctx} = this.sheet(), o = this.px(0, 0); ctx.translate(o.x, o.y); ctx.scale(u, u); ctx.lineJoin = 'round'; ctx.lineCap = 'round';
      const iron = ctx.createLinearGradient(0, 210, 0, 350); iron.addColorStop(0, '#070b18'); iron.addColorStop(1, '#030409'); ctx.fillStyle = iron; ctx.strokeStyle = '#05070f';
      for (const side of [-1, 1]) { ctx.beginPath(); ctx.moveTo(side * 58, 312); ctx.quadraticCurveTo(side * 90, 326, side * 92, 356); ctx.lineTo(side * 100, 356); ctx.quadraticCurveTo(side * 104, 322, side * 84, 300); ctx.closePath(); ctx.fill(); }
      for (const [x0, y0, x1, y1, w] of [[-78, 358, 30, 347, 11], [-26, 346, 80, 357, 12], [-50, 362, 54, 360, 13]]) { ctx.lineWidth = w; ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke(); }
      for (const side of [-1, 1]) { ctx.lineWidth = 6; ctx.beginPath(); ctx.arc(side * 150, 250, 17, 0, TAU); ctx.stroke(); }
      ctx.beginPath(); ctx.moveTo(-134, 216); ctx.bezierCurveTo(-166, 258, -138, 326, 0, 328); ctx.bezierCurveTo(138, 326, 166, 258, 134, 216); ctx.closePath(); ctx.fill();
      ctx.save(); ctx.clip(); const warm = ctx.createRadialGradient(0, 352, 10, 0, 352, 120); warm.addColorStop(0, 'rgba(255,140,70,.34)'); warm.addColorStop(.45, 'rgba(226,96,50,.11)'); warm.addColorStop(1, 'rgba(200,80,50,0)'); ctx.fillStyle = warm; ctx.fillRect(-170, 200, 340, 160);
      for (const side of [-1, 1]) { const cold = ctx.createRadialGradient(side * 170, 236, 6, side * 170, 236, 110); cold.addColorStop(0, 'rgba(96,130,210,.26)'); cold.addColorStop(1, 'rgba(96,130,210,0)'); ctx.fillStyle = cold; ctx.fillRect(-170, 200, 340, 160); } ctx.restore();
      ctx.fillStyle = iron; ctx.beginPath(); ctx.ellipse(0, 214, 142, 22, 0, 0, TAU); ctx.fill();
      ctx.globalCompositeOperation = 'lighter'; ctx.lineWidth = 1.2; for (const [x0, y0, x1, y1] of [[-70, 351, 24, 341.6], [-20, 340.4, 76, 350.6]]) { const g = ctx.createLinearGradient(x0, 0, x1, 0); g.addColorStop(0, 'rgba(255,150,70,.2)'); g.addColorStop(.5, 'rgba(255,170,84,.9)'); g.addColorStop(1, 'rgba(255,150,70,.2)'); ctx.strokeStyle = g; ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke(); }
      return sheet;
    }

    // Bare boughs of an old tree reach in from both sides; the vials hang on them.
    paintBoughs() {
      const u = this.scene.unit, {canvas: sheet, ctx} = this.sheet(), rand = rng(2041); ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.strokeStyle = '#03050d';
      const grow = (x, y, turn, length, width, side, depth) => {
        const N = depth ? 9 : 22, spine = [{x, y}], thin = q => Math.max(.06, Math.pow(1 - q, .8)); let a = turn; for (let k = 0; k < N; k++) {
          const q = k / N, nx = x + Math.cos(a) * length / N, ny = y + Math.sin(a) * length / N; if (nx < (depth ? 350 : 270) || ny > -190) break; const p = this.px(side * x, y), e = this.px(side * nx, ny);
          ctx.lineWidth = Math.max(.7, width * thin(q)) * u; ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(e.x, e.y); ctx.stroke(); x = nx; y = ny; spine.push({x, y}); a += depth ? (rand() - .5) * .3 + .025 : (turn - a) * .3 + (rand() - .5) * .22;
          if (depth < 3 && k > 1 && rand() < (depth ? .62 : .5)) grow(x, y, a + (rand() < .5 ? -1 : 1) * (.35 + rand() * .6), length * (depth ? .28 + rand() * .22 : .16 + rand() * .2), width * thin(q) * .5, side, depth + 1);
        } return spine;
      };
      const boughs = {}; for (const side of [-1, 1]) { boughs[side] = grow(960, -340, Math.PI + .06, 700, 30, side, 0); grow(950, -420, Math.PI + .02, 470, 18, side, 0); }
      for (const v of this.vials) { const far = Math.abs(v.x), list = boughs[v.side], k = Math.max(1, list.findIndex(p => p.x <= far)), a = list[k - 1], b = list[k]; v.top = this.px(v.x, mix(a.y, b.y, clamp01((a.x - far) / (a.x - b.x || 1)))); }
      return sheet;
    }

    // ---- The ceremony -------------------------------------------------------------------------------------
    arrive(i, t) {
      const s = this.scene;
      s.cue(t + 80, () => s.play(v => { const now = v.ctx.currentTime; v.ping(1320, now, .014, .7, .8); v.ping(1760, now + .16, .01, .7, .8); }), true);            // glass
      s.cue(t + LAND_AT - 40, () => s.play(v => {
        const now = v.ctx.currentTime;
        v.duckMusic(); v.boom(.02, .07); v.noise(now, .7, .02, 'lowpass', 800, 220, .7);
        for (let k = 0; k < 3; k++) v.ping(220 * Math.pow(1.19, k + i % 3), now + .12 + k * .12, .016, .22, .7);
        v.tlink(i, .75, .18);
      }));
      this.signCue(i, 700, () => s.play(v => { const now = v.ctx.currentTime; v.noise(now, 1.2, .012, 'bandpass', 700, 2200, .8, .8); v.ping(523 * Math.pow(1.122, i % 5), now + .5, .026, 2.2, 1); }));
    }

    startFinale(t) {
      const s = this.scene;
      s.cue(t + F.morph, () => s.play(v => { v.pad([196, 246.9, 293.7, 392], 0, 1.8, 1.6, 2.8, .026); v.noise(v.ctx.currentTime, 3, .01, 'bandpass', 400, 1700, .8, .9); }), true);
      s.cue(t + 5000, () => s.play(v => { for (let k = 0; k < 6; k++) v.ping(1175 * Math.pow(1.122, [0, 2, 4, 7, 9, 12][k]), v.ctx.currentTime + k * .11, .014, 1.3, 1); }), true);
    }

    draw(ft) {
      const s = this.scene, ctx = this.ctx, u = s.unit, t = s.time, reduced = s.reduced, finale = s.phase === 'finale', sp = this.sprites, W = s.width, H = s.height, n = s.players.length;
      const wave = (v, p) => reduced ? .5 : .5 + .5 * Math.sin(t / v + p), ages = s.players.map((_, i) => this.age(i)), times = s.players.map((_, i) => this.signAge(i)), away = s.players.map((_, i) => this.parting(i, ft)), gold = away.reduce((m, a) => m + a.gold, 0) / n;
      const joined = ages.map(a => a < 0 ? 0 : ease((a - (reduced ? 200 : LAND_AT)) / 1600)), gathered = ease(Math.max(...times) / 2400), pulse = reduced ? 0 : ages.reduce((m, a) => a > LAND_AT ? Math.max(m, Math.pow(1 - clamp01((a - LAND_AT) / 2200), 2)) : m, 0);

      // ---- The night: one deep tone, great patches of haze, stars
      const sky = ctx.createLinearGradient(0, this.px(0, -450).y, 0, this.px(0, 330).y); sky.addColorStop(0, '#03040d'); sky.addColorStop(.55, '#070b20'); sky.addColorStop(1, '#10203f');
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.fillStyle = sky; ctx.fillRect(0, 0, W, H); ctx.globalCompositeOperation = 'lighter';
      for (const h of this.haze) { const p = this.px(h.x + (reduced ? 0 : 60 * Math.sin(t / h.v + h.p)), h.y + (reduced ? 0 : 34 * Math.cos(t / h.v * 1.3 + h.p))), r = h.r * u; ctx.globalAlpha = h.a * (.8 + .4 * wave(h.v * .6, h.p)); ctx.drawImage(sp.soft[h.c], p.x - r, p.y - r * .74, r * 2, r * 1.48); }
      for (const c of this.clouds) { const x = ((c.x + (reduced ? 0 : t / 1000 * c.v)) % 2700) - 1350, p = this.px(x, c.y); ctx.globalAlpha = c.a; ctx.drawImage(this.mistBlue, p.x - c.w / 2 * u, p.y - c.h / 2 * u, c.w * u, c.h * u); }
      ctx.fillStyle = '#dfe8ff';
      for (const d of this.night) { const low = 1 - clamp01((d.y - 60) / 150), a = d.a * low * (.4 + .6 * wave(d.v, d.p)); if (a < .02) continue; const p = this.px(d.x, d.y); if (d.bright) this.glow(sp.glow.blue, p.x, p.y, 10 * u, a); ctx.globalAlpha = a; ctx.beginPath(); ctx.arc(p.x, p.y, Math.max(.5, d.s * u), 0, TAU); ctx.fill(); }
      const fall = beat(t, 16000, 88); if (!reduced && fall.ms > 0 && fall.ms < 900) { const q = fall.ms / 900, x = -420 + fall.rand() * 600, y = -400 + fall.rand() * 130, a = this.px(x + q * 210, y + q * 84), b = this.px(x + Math.max(0, q - .3) * 210, y + Math.max(0, q - .3) * 84); this.line([b, a], 1.6 * u, '#cfe0ff', Math.sin(Math.PI * q) * .7); }

      // ---- The far pines sink in the mist
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(this.back[0], 0, 0, W, H); this.banks(this.fog.slice(0, 5), .8, this.mistPale);
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(this.back[1], 0, 0, W, H); this.banks(this.fog.slice(5), .7, this.mistPale);

      // ---- The light over the cauldron takes the colours of those who have come
      ctx.globalCompositeOperation = 'lighter'; const o = this.px(0, BREW.y), glowAt = (image, r, a, dy = 0) => { ctx.globalAlpha = Math.min(1, a); ctx.drawImage(image, o.x - r * u, o.y + (dy - r) * u, r * 2 * u, r * 2 * u); };
      glowAt(gold > .5 ? sp.soft.gold : sp.soft.teal, 330, .2 + .06 * wave(3300, 0) + .25 * pulse, -30);
      for (const c of this.breath) { const q = reduced ? c.p : (c.p + t / 1000 * c.v) % 1, i = Math.floor(c.w / TAU * n) % n, p = this.px(c.x * (1 + q * 2.6) + (reduced ? 0 : Math.sin(t / 2600 + c.w + q * 3) * 40 * q), BREW.y - 10 - q * 560), r = c.r * (.6 + 1.9 * q) * u; ctx.globalAlpha = Math.sin(Math.PI * Math.pow(q, .6)) * .13 * (1 - .4 * gathered); ctx.drawImage(gold > .5 ? sp.soft.gold : joined[i] > .5 ? this.tint[i].soft : sp.soft.teal, p.x - r, p.y - r, r * 2, r * 2); }

      // ---- Threads of smoke; after the last drop they bend into the sign
      const quiet = 1 - ease(joined.reduce((a, b) => a + b, 0) / Math.min(3, n));
      if (quiet > 0) for (const q of this.idle) this.thread(q, 1, .56 * quiet, t, reduced);
      for (let i = 0; i < n; i++) if (joined[i] > 0) { const rise = reduced ? 1 : clamp01((ages[i] - LAND_AT) / RISE), gone = times[i] > 0 ? ease(times[i] / GATHER) : 0; if (gone < 1) this.thread({...this.tint[i], foot: this.vials[i].foot, p: this.vials[i].p}, easeOut(rise), .62 * joined[i] * (1 - Math.pow(gone, 3)), t, reduced, reduced ? 0 : gone, this.bent[i]); }
      for (let i = 0; i < n; i++) if (times[i] > 0) this.drawPart(i, times[i], ft, wave, finale, away[i]);

      // ---- The hill, the fire, the cauldron in front of it: light only inside and along the edge
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(this.front, 0, 0, W, H);
      ctx.globalCompositeOperation = 'lighter'; const under = this.px(0, 344), heat = reduced ? .9 : .86 + .1 * Math.sin(t / 310) + .06 * Math.sin(t / 97); ctx.globalAlpha = .34 * heat; ctx.drawImage(sp.soft.ember, under.x - 300 * u, under.y - 96 * u, 600 * u, 192 * u); ctx.globalAlpha = .5 * heat; ctx.drawImage(sp.soft.ember, under.x - 120 * u, under.y - 34 * u, 240 * u, 68 * u);
      kit.blaze(s, ctx, (x, y) => this.px(x, y), this.fire, .5, gold * .3);
      ctx.globalCompositeOperation = 'lighter'; if (!reduced) for (const e of this.sparks) { const q = (e.p + t / 1000 * e.v) % 1, p = this.px((e.x > 0 ? 1 : -1) * (70 + 110 * Math.pow(q, .5)) + e.x * .4 + Math.sin(q * 8 + e.w) * 9, 340 - q * 260); this.glow(sp.glow.ember, p.x, p.y, 4.4 * (1 - q * .5) * u, Math.sin(Math.PI * Math.pow(q, .5)) * .8); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(this.pot, 0, 0, W, H);
      this.drawBrew(ages, joined, t, wave, gold, pulse, reduced);
      ctx.globalCompositeOperation = 'source-over'; this.banks(this.fog.slice(8), .3, this.mistPale);

      ctx.globalCompositeOperation = 'lighter'; for (const f of this.flies) { const on = reduced ? .5 : Math.pow(.5 + .5 * Math.sin(t / f.b + f.q), 2), p = this.px(f.x + (reduced ? 0 : 56 * Math.sin(t / f.v + f.p) + 18 * Math.sin(t / f.v * 2.7 + f.q)), f.y + (reduced ? 0 : 26 * Math.sin(t / f.v * 1.6 + f.q))); if (on < .03) continue; this.glow(sp.soft.gold, p.x, p.y, 30 * u, .3 * on); this.glow(sp.glow.gold, p.x, p.y, 8 * u, .95 * on); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(this.boughs, 0, 0, W, H);
      for (let i = 0; i < n; i++) this.drawVial(i, ages[i], t, wave, reduced, away[i].left);
      for (let i = 0; i < n; i++) { const v = this.vials[i]; this.spark(this.px(v.x, v.y + 12), this.starsPx[i], away[i].fly, this.tint[i]); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
      if (finale) this.goldSign(ft, p => this.place(p), SCALE);
      for (let i = 0; i < n; i++) { const v = this.vials[i], p = this.px(v.x + v.side * 20, v.y + 8); this.label(i, this.anchors[i], p, ft); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // One veil of smoke: fine strands that part and twist the higher they are and melt into the night. While the sign
    // gathers (`bend` 0…1) the strands close up and lie down along the part given in `parts`.
    thread(q, rise, alpha, t, reduced, bend = 0, parts = [null]) {
      const ctx = this.ctx, u = this.scene.unit, top = 600 * rise, time = reduced ? 0 : t / 1000, open = 1 - Math.pow(bend, 3), body = v => Math.min(1, v * 16) * Math.pow(1 - v, 1.1) * .95;
      const spine = [], twist = [], lie = []; for (let k = 0; k <= STEPS; k++) { const h = k / STEPS * top, v = h / 600; lie.push(easeInOut(clamp01(bend * 1.6 - .6 * (1 - k / STEPS)))); spine.push({x: q.foot * (1 - .25 * Math.sin(Math.PI * Math.min(1, v * 1.4))) + v * 62 * Math.sin(v * 4.6 - time * .42 + q.p) + v * v * 46 * Math.sin(v * 9.5 - time * .7 + q.p * 2.3) + q.foot * v * .9, y: BREW.y - 2 - h}); twist.push((1.2 + 60 * Math.pow(v, 1.15)) * Math.sin(v * 6.2 - time * .5 + q.p * 1.7) * open); }
      ctx.globalCompositeOperation = 'lighter'; ctx.lineCap = 'butt'; ctx.lineJoin = 'round';
      for (const part of parts) {
        const at = (k, d) => { const m = this.px(spine[k].x + d * twist[k], spine[k].y); return part ? {x: mix(m.x, part[k].x, lie[k]), y: mix(m.y, part[k].y, lie[k])} : m; }, level = k => { const e = (k + 2) / STEPS; return alpha * mix(body(e * rise) * (rise < 1 ? Math.min(1, (1 - e) * 5) : 1), .55, lie[Math.min(STEPS, k + 2)]); };
        for (let k = 0; k < STEPS; k += 2) { const m = at(k, 0), a = level(k), v = k / STEPS * rise; this.glow(q.soft, m.x, m.y, mix(34 + 46 * v, 34, lie[k]) * u, a * .11); }
        for (let j = 0; j < STRANDS; j++) { const d = j / (STRANDS - 1) * 2 - 1, way = spine.map((_, k) => at(k, d)); for (let k = 0; k < STEPS; k += 4) {
          const a = level(k); if (a < .01) continue; ctx.beginPath(); ctx.moveTo(way[k].x, way[k].y); for (let e = 1; e <= 4; e++) ctx.lineTo(way[k + e].x, way[k + e].y);
          ctx.globalAlpha = a * .17; ctx.strokeStyle = q.line; ctx.lineWidth = 5 * u; ctx.stroke(); if (j % 4 === 0) { ctx.globalAlpha = a * .5; ctx.strokeStyle = q.hot; ctx.lineWidth = 1.1 * u; ctx.stroke(); }
        } }
      }
      ctx.globalAlpha = 1;
    }

    drawBrew(ages, joined, t, wave, gold, pulse, reduced) {
      const s = this.scene, ctx = this.ctx, u = s.unit, sp = this.sprites, o = this.px(0, BREW.y), rx = BREW.rx * u, ry = BREW.ry * u, n = ages.length, spin = reduced ? 0 : t / 7200, main = gold > .5 ? '255,206,120' : '126,236,220';
      ctx.save(); ctx.beginPath(); ctx.ellipse(o.x, o.y, rx, ry, 0, 0, TAU); ctx.clip(); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.fillStyle = '#04161c'; ctx.fillRect(o.x - rx, o.y - ry, rx * 2, ry * 2); ctx.globalCompositeOperation = 'lighter';
      const arm = (image, turn, alpha) => { if (alpha < .02) return; ctx.save(); ctx.translate(o.x, o.y); ctx.scale(rx / 100, ry / 100); ctx.rotate(-turn); ctx.globalAlpha = Math.min(1, alpha); ctx.drawImage(image, -110, -110); ctx.restore(); };
      const share = joined.reduce((a, b) => a + b, 0) / n; arm(this.swirl[0], spin, 1 - .6 * share); arm(this.swirl[1], spin + 3.1, 1 - .6 * share);
      for (let i = 0; i < n; i++) arm(this.arms[i], spin + i / n * TAU, joined[i] * .95 * (1 - .8 * gold)); if (gold > 0) for (let k = 0; k < 3; k++) arm(this.goldArm, spin + k * 2.09, gold);
      ctx.globalAlpha = .34 + .1 * wave(2100, 0) + .3 * pulse; ctx.drawImage(gold > .5 ? sp.soft.gold : sp.soft.teal, o.x - rx, o.y - ry * 1.2, rx * 2, ry * 2.4);
      if (!reduced) for (let i = 0; i < n; i++) { const since = ages[i] - LAND_AT, v = this.vials[i]; if (since < 0 || since > 2000) continue; const p = this.px(v.land.x, v.land.y); for (let k = 0; k < 3; k++) { const q = clamp01((since - k * 260) / 1400); if (q <= 0 || q >= 1) continue; ctx.globalAlpha = (1 - q) * .8; ctx.strokeStyle = this.tint[i].hot; ctx.lineWidth = 1.2 * u; ctx.beginPath(); ctx.ellipse(p.x, p.y, 130 * easeOut(q) * u, 130 * easeOut(q) * u * ry / rx, 0, 0, TAU); ctx.stroke(); } }
      ctx.restore();
      // the edge of the iron: brew light on the rim, a little of the night on the sides, embers below
      ctx.save(); ctx.translate(o.x, o.y); ctx.scale(u, u); ctx.globalCompositeOperation = 'lighter'; ctx.lineCap = 'round'; const edge = (x0, x1, stops) => { const g = ctx.createLinearGradient(x0, 0, x1, 0); for (const [at, a] of stops) g.addColorStop(at, `rgba(${main},${a})`); return g; }, lit = .85 + .15 * wave(2100, 0) + .4 * pulse;
      ctx.globalAlpha = Math.min(1, lit); ctx.strokeStyle = edge(-142, 142, [[0, .08], [.3, .7], [.5, .95], [.7, .7], [1, .08]]); ctx.lineWidth = 1.5; ctx.beginPath(); ctx.ellipse(0, 0, BREW.rx + 2, BREW.ry + 1.4, 0, 0, TAU); ctx.stroke();
      ctx.globalAlpha = .5 * Math.min(1, lit); ctx.strokeStyle = edge(-142, 142, [[0, .0], [.2, .5], [.5, .16], [.8, .5], [1, .0]]); ctx.lineWidth = 1.3; ctx.beginPath(); ctx.ellipse(0, 0, 142, 22, 0, .02, Math.PI - .02); ctx.stroke();
      for (const side of [-1, 1]) { const g = ctx.createLinearGradient(0, 12, 0, 112); g.addColorStop(0, 'rgba(150,180,240,.0)'); g.addColorStop(.35, 'rgba(150,180,240,.42)'); g.addColorStop(.7, 'rgba(255,140,70,.34)'); g.addColorStop(1, 'rgba(255,130,60,.75)'); ctx.globalAlpha = 1; ctx.strokeStyle = g; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.moveTo(side * 137, 6); ctx.bezierCurveTo(side * 165, 44, side * 137, 110, side * 34, 113.4); ctx.stroke(); ctx.globalAlpha = .4; ctx.strokeStyle = 'rgb(150,180,240)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(side * 150, 36, 19.6, side > 0 ? -1.2 : Math.PI + 1.2, side > 0 ? 1 : Math.PI - 1, side < 0); ctx.stroke(); }
      ctx.restore(); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // A vial of the thinnest glass hangs in the air; the drop that leaves it draws a line of light.
    drawVial(i, age, t, wave, reduced, left = 0) {
      const s = this.scene, ctx = this.ctx, u = s.unit, sp = this.sprites, v = this.vials[i], tint = this.tint[i], on = age < 0 ? 0 : ease(age / FILL) * (1 - .8 * left), p = this.px(v.x, v.y + 0), tilt = (reduced ? 0 : .05 * Math.sin(t / 2500 + v.p * 2)) + (age > 0 && !reduced ? -v.side * .5 * Math.sin(Math.PI * clamp01((age - 200) / 1300)) : 0);
      ctx.globalCompositeOperation = 'lighter'; this.glow(tint.soft, p.x, p.y + 10 * u, 130 * u, on * (.3 + .06 * wave(1700, v.p))); if (!on) this.glow(sp.soft.blue, p.x, p.y + 10 * u, 60 * u, .12 + .05 * wave(2300, v.p));
      ctx.globalCompositeOperation = 'source-over'; const neck = {x: p.x + 34 * u * Math.sin(tilt), y: p.y - 34 * u * Math.cos(tilt)}; this.line([v.top, neck], 1.5 * u, '#03050d', .95); ctx.globalCompositeOperation = 'lighter'; { const g = ctx.createLinearGradient(0, v.top.y, 0, neck.y); g.addColorStop(0, 'rgba(150,176,230,0)'); g.addColorStop(1, on > .5 ? tint.line : 'rgb(150,176,230)'); ctx.globalAlpha = mix(.22, .6, on); ctx.strokeStyle = g; ctx.lineWidth = .8 * u; ctx.beginPath(); ctx.moveTo(v.top.x, v.top.y); ctx.lineTo(neck.x, neck.y); ctx.stroke(); }
      ctx.save(); ctx.translate(p.x, p.y); ctx.scale(u, u); ctx.rotate(tilt); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      const glass = () => { ctx.beginPath(); ctx.moveTo(-5.5, -34); ctx.lineTo(-5.5, -15); ctx.bezierCurveTo(-27, -7, -28, 34, 0, 34); ctx.bezierCurveTo(28, 34, 27, -7, 5.5, -15); ctx.lineTo(5.5, -34); };
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = .5; glass(); ctx.fillStyle = '#060a18'; ctx.fill();
      ctx.save(); glass(); ctx.clip(); ctx.rotate(-tilt); ctx.globalCompositeOperation = 'lighter'; const level = 9; if (on > 0) { ctx.globalAlpha = on; const g = ctx.createRadialGradient(0, 20, 1, 0, 18, 27); g.addColorStop(0, tint.hot); g.addColorStop(.34, tint.line); g.addColorStop(1, `rgba(${tint.c.join(',')},.22)`); ctx.fillStyle = g; const y = level + (reduced ? 0 : Math.sin(t / 900 + v.p) * .8); ctx.fillRect(-40, y, 80, 40); ctx.globalAlpha = on * .6; ctx.fillStyle = tint.hot; ctx.fillRect(-40, y, 80, 1); } else { ctx.globalAlpha = .16; ctx.fillStyle = tint.line; ctx.fillRect(-40, level, 80, 40); } ctx.restore();
      ctx.globalCompositeOperation = 'lighter'; glass(); ctx.globalAlpha = mix(.34, .6, on); ctx.strokeStyle = on > .5 ? tint.line : '#a9bfe8'; ctx.lineWidth = 1; ctx.stroke(); ctx.beginPath(); ctx.moveTo(-8.5, -34); ctx.lineTo(8.5, -34); ctx.lineWidth = 1.5; ctx.stroke();
      ctx.globalAlpha = mix(.2, .5, on); ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(-1, 12, 17, 2.7, 3.7); ctx.stroke(); ctx.restore();
      if (on > 0) this.glow(tint.glow, p.x, p.y + 16 * u, 30 * u, on * .55);
      // the drop
      const from = {x: v.x - v.side * 16, y: v.y - 30}, to = v.land, peak = Math.min(from.y, to.y) - 70, path = q => { const k = clamp01(q); return this.px(mix(from.x, to.x, k), mix(mix(from.y, peak, k), mix(peak, to.y, k), k)); };
      if (!reduced && age > FLY_AT && age < LAND_AT + 900) {
        const q = easeInOut((age - FLY_AT) / (LAND_AT - FLY_AT)), fade = 1 - clamp01((age - LAND_AT) / 900), from0 = Math.max(0, q - .55); ctx.globalCompositeOperation = 'lighter';
        for (let k = 0; k < 24; k++) { const a = mix(from0, q, k / 24), b = mix(from0, q, (k + 1) / 24), m = (k + 1) / 24; this.line([path(a), path(b)], 1.4 * u, tint.hot, .75 * m * m * fade); this.line([path(a), path(b)], 9 * u, tint.line, .16 * m * m * fade); }
        if (q < 1) { const at = path(q); this.glow(tint.soft, at.x, at.y, 64 * u, .5); this.glow(tint.glow, at.x, at.y, 20 * u, 1); this.glow(sp.core, at.x, at.y, 4.4 * u, 1); }
      }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // A part of the sign: a fine line of smoke light with a star where the player is.
    drawPart(i, age, ft, wave, finale, away) {
      const s = this.scene, ctx = this.ctx, u = s.unit, reduced = s.reduced, sp = this.sprites, tint = this.tint[i], on = reduced ? ease(age / 700) : ease((age - GATHER * .5) / 1000), star = this.starsPx[i], level = on * (.92 + .08 * wave(1500, i * 1.7));
      const g = finale ? this.goldAt(i, ft) : {flare: 0, hold: 0}, flare = Math.max(g.flare, away.land >= 0 ? .8 * Math.pow(1 - clamp01(away.land / 1100), 2) : 0);
      ctx.globalCompositeOperation = 'lighter';
      for (const [share, wide, near, spike, line, hot] of [[1 - away.gold, tint.soft, tint.glow, sp.spike, tint.line, tint.hot], [away.gold, sp.soft.gold, sp.glow.gold, sp.spikeGold, 'rgb(255,186,96)', 'rgb(255,240,206)']]) {
        const k = level * share; if (k < .01) continue;
        for (const run of this.bent[i]) { const long = run.reduce((m, p, j) => j ? m + Math.hypot(p.x - run[j - 1].x, p.y - run[j - 1].y) : 0, 0) / u, N = Math.max(1, Math.round(long / 9)), each = Math.min(1.2, long / N / 9); for (let j = 0; j < N; j++) { const p = run[Math.round((j + .5) / N * STEPS)]; this.glow(near, p.x, p.y, 17 * u, .16 * k * each); this.glow(wide, p.x, p.y, 52 * u, .05 * k * each); } }
        for (const run of this.runs[i]) { this.line(run, 6 * u, line, .3 * k); this.line(run, 2.4 * u, hot, .95 * k); }
        this.glow(wide, star.x, star.y, 110 * u, 1.6 / this.stars.length * k); this.glow(near, star.x, star.y, 24 * u, .9 * on * share); this.glow(spike, star.x, star.y, 34 * u, .5 * on * share);
      }
      this.glow(sp.core, star.x, star.y, 4.6 * u, on);
      if (flare > 0) { this.glow(sp.glow.gold, star.x, star.y, (50 + 90 * flare) * u, flare); if (!reduced) this.glow(sp.spikeGold, star.x, star.y, (60 + 130 * flare) * u, flare * .8); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    destroy() { this.scene.title.style.top = ''; }
  }

  Scene.registerIntro('cauldron', {name: 'Котёл алхимика', label: 'Склянки участников', create: scene => new CauldronIntro(scene)});
})();
