/* Intro «Врата подземелья»: a cave under the mountain, one shaft of cold light, and a black gate as high as a tower
   between two stone guards. Far away thin waterfalls turn into mist, sometimes a bat crosses the light. An arrival: a
   hooded hero walks in with a lantern of the player's colour, a spark goes from the lantern to the arch and opens one
   of its locks. The leaves of the gate stay empty until the last lock is open — then the campaign sign shines through
   them, line by line. The finale: the lanterns give up their light spark by spark, the sign turns gold, the eyes of
   the guards light up and the gate opens. Silhouettes, haze and light only: no painted stone. */
(function () {
  'use strict';
  const Scene = window.RitualScene, Geo = window.RitualGeo, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng, canvas, beat} = kit;
  const T = Scene.timing, F = Scene.beats;
  const SCALE = .76, SY = -76;                                                 // the sign on the gate
  const HALF = 246, SPRING = -138, TOP = SPRING - HALF * 1.04, FOOT = 198, BAND = 42;      // the leaves and the arch around them
  const WALK = 860, SEND = 820, OPEN_AT = 1400;                                // ms of an arrival: the hero walks in; the spark leaves; the lock opens
  const DRAW = 1500;                                                           // ms of the sign: a part is drawn
  const FLOOR = 238;
  const onGate = p => ({x: p.x * SCALE, y: SY + (p.y + 2) * SCALE});
  const arch = (c, grow = 0) => { const w = HALF + grow, h = (SPRING - TOP) + grow; c.moveTo(-w, FOOT); c.lineTo(-w, SPRING); c.ellipse(0, SPRING, w, h, 0, Math.PI, TAU); c.lineTo(w, FOOT); };

  class GateIntro extends kit.IntroBase {
    constructor(scene) {
      super(scene);
      const s = scene, n = s.players.length, rand = rng(6121 + n * 7);
      this.partings = true;
      this.stars = s.geo.pts.map(p => onGate({x: p.sx, y: p.sy}));
      this.inked = Geo.fragments(s.geo, onGate, 5);
      this.tint = s.players.map((_, i) => { const c = HUES[i % HUES.length], rgb = m => `rgb(${c.map(v => Math.round(mix(v, 255, m))).join(',')})`; return {c, glow: kit.glowSprite(c), soft: kit.softSprite(c), line: rgb(.2), hot: rgb(.72)}; });
      const gap = Math.min(168, 1220 / n);
      this.heroes = s.players.map((_, i) => { const x = (i - (n - 1) / 2) * gap; return {x, y: 284 + 20 * Math.pow(Math.abs(x) / 560, 2), side: x < -1 ? -1 : 1, look: i % 8, z: (n > 6 ? .94 : 1.06) * (.97 + rand() * .06), p: rand() * TAU}; });
      this.locks = s.players.map((_, i) => { const a = Math.PI + (n > 1 ? mix(.16, .84, i / (n - 1)) : .5) * Math.PI, r = BAND / 2 + 1; return {x: Math.cos(a) * (HALF + r), y: SPRING + Math.sin(a) * (SPRING - TOP + r), a, p: rand() * TAU}; });
      this.dust = Array.from({length: 70}, () => ({x: (rand() * 2 - 1), y: rand(), v: .006 + rand() * .016, w: rand() * TAU, d: 18 + rand() * 46, s: .5 + rand() * 1, b: 900 + rand() * 1900}));
      this.falls = [{x: -668, w: 15, top: -330, foot: 206, p: 1}, {x: -742, w: 8, top: -210, foot: 190, p: 2}, {x: 690, w: 18, top: -380, foot: 214, p: 3}, {x: 606, w: 7, top: -150, foot: 180, p: 4}].map(f => ({...f, drops: Array.from({length: 14}, () => ({p: rand(), v: .22 + rand() * .2, x: rand() * 2 - 1, h: 40 + rand() * 70}))}));
      this.haze = [{x: -520, y: -60, r: 520, c: 'indigo', a: .34, v: 12000}, {x: 560, y: -40, r: 560, c: 'blue', a: .26, v: 14000}, {x: 0, y: 210, r: 620, c: 'indigo', a: .24, v: 9000}].map(h => ({...h, p: rand() * TAU}));
      const bank = (many, y, dy, h, a) => Array.from({length: many}, (_, k) => ({x: rand() * 2400, y: y + (rand() - .5) * dy, w: 420 + rand() * 460, h: h * (.7 + rand() * .6), v: (k % 2 ? 1 : -1) * (12 + rand() * 12), a: a * (.7 + rand() * .6), p: rand() * TAU}));
      this.far = bank(8, 60, 320, 120, .6); this.floor = bank(7, 236, 40, 40, .62); this.near = bank(5, 330, 60, 60, .34);
      this.mist = kit.mistSprite([120, 152, 208], 17); this.shaft = kit.beamSprite([150, 186, 240], .3, 4); this.dawn = kit.beamSprite([255, 204, 128], .22, 2);
    }

    place(p) { const m = onGate(p); return this.px(m.x, m.y); }
    focus() { return this.place(this.scene.geo.focus); }
    lights() { return this.stars.map(p => this.px(p.x, p.y)); }

    layout() {
      const s = this.scene, k = s.unit * s.ratio;
      this.anchors = this.heroes.map(h => ({...this.px(h.x, h.y + 62), ux: 0, uy: 1}));
      this.starsPx = this.stars.map(p => this.px(p.x, p.y)); this.locksPx = this.locks.map(p => this.px(p.x, p.y));
      this.runs = this.inked.map((list, i) => list.map(run => { const pts = run.map(p => this.px(p.x, p.y)), from = Geo.nearest(pts, this.starsPx[i].x, this.starsPx[i].y); return {pts, from}; }));
      s.title.style.top = 'calc(50% + var(--ru) * 392px)';
      s.title.style.textShadow = '0 0 calc(var(--ru) * 6px) rgba(4,6,12,.95), 0 0 calc(var(--ru) * 20px) rgba(4,6,12,.9)';
      this.back = this.paintDepth(); this.wall = this.paintWall(); this.leaf = this.paintLeaf(k); this.guard = this.paintGuard(k);
      this.figures = Array.from({length: 8}, (_, i) => i < s.players.length ? this.paintHero(this.heroes[i].look, k * 1.15) : null);
    }

    // Stone columns that grow from the floor and the roof of the cave, far in the mist.
    paintDepth() {
      const {canvas: sheet, ctx} = this.sheet(), u = this.scene.unit, rand = rng(31);
      for (const [many, y0, tone, size] of [[26, 190, 'rgba(26,42,74,.62)', .8], [17, 226, 'rgba(13,21,40,.86)', 1.25]]) {
        ctx.fillStyle = tone;
        for (let k = 0; k < many; k++) {
          const x = -1300 + 2600 * (k + rand()) / many, w = (15 + rand() * 26) * size, down = rand() < .6, long = (90 + rand() * 230) * size, a = this.px(x - w, down ? -470 : y0 + 60), b = this.px(x + w, 0), tip = this.px(x + (rand() - .5) * 10, down ? -470 + long + 90 : y0 - long * .8);
          ctx.beginPath(); ctx.moveTo(a.x - w * .5 * u, down ? Math.min(0, a.y) : a.y); ctx.quadraticCurveTo(mix(a.x, tip.x, .72), mix(a.y, tip.y, .4), tip.x, tip.y); ctx.quadraticCurveTo(mix(b.x, tip.x, .72), mix(a.y, tip.y, .4), b.x + w * .5 * u, down ? Math.min(0, a.y) : a.y); ctx.closePath(); ctx.fill();
        }
      }
      return sheet;
    }

    // The rock with the arch, the steps and the floor: one black shape, a cold hair of light along its edges.
    paintWall() {
      const {canvas: sheet, ctx} = this.sheet(), u = this.scene.unit, o = this.px(0, 0); ctx.translate(o.x, o.y); ctx.scale(u, u); ctx.lineJoin = 'round'; ctx.lineCap = 'round';
      const grad = (x0, y0, x1, y1, stops) => { const g = ctx.createLinearGradient(x0, y0, x1, y1); stops.forEach(([at, v]) => g.addColorStop(at, v)); return g; };
      for (const k of [-1, 1]) {                               // the rock: rough edges, the far ledge paler than the near one
        for (const [x0, tone, seed] of [[586, '#101a30', 5], [540, '#0a1020', 8]]) {
          const rand = rng(seed + k), edge = []; for (let y = -480; y <= FLOOR + 6; y += 17) { const q = (y + 480) / 720; edge.push({x: x0 + 26 * Math.sin(y * .013 + seed) + 13 * Math.sin(y * .041 + seed * 2) + (rand() - .5) * 17 + 78 * Math.pow(q, 7) - 34 * Math.pow(1 - q, 4), y}); }
          ctx.beginPath(); ctx.moveTo(0, -1500); ctx.lineTo(k * edge[0].x, -1500); for (const p of edge) ctx.lineTo(k * p.x, p.y); ctx.lineTo(0, FLOOR + 6); ctx.closePath(); ctx.fillStyle = grad(0, -520, 0, -230, [[0, '#060a16'], [1, tone]]); ctx.fill();
        }
      }
      ctx.fillStyle = '#080d19'; ctx.fillRect(-6, -380, 12, 380 + FLOOR);
      // the arch
      ctx.beginPath(); arch(ctx, BAND); ctx.closePath(); ctx.fillStyle = '#05070e'; ctx.fill();
      const cold = grad(-HALF, TOP, HALF, FOOT, [[0, 'rgba(176,206,255,.75)'], [.5, 'rgba(150,180,230,.42)'], [1, 'rgba(120,150,210,.12)']]); ctx.strokeStyle = cold;
      for (const [g, w, a] of [[BAND, 1.6, 1], [BAND - 7, .8, .5], [4, 1.2, .8]]) { ctx.lineWidth = w; ctx.globalAlpha = a; ctx.beginPath(); arch(ctx, g); ctx.stroke(); } ctx.globalAlpha = 1;
      // steps and the floor; the light of the shaft lies on them
      [[318, FOOT, 14], [356, FOOT + 14, 13], [398, FOOT + 27, 14]].forEach(([w, y, h], k) => { ctx.fillStyle = ['#0a0f1b', '#090d18', '#080b15'][k]; ctx.fillRect(-w, y, w * 2, h + 2); ctx.fillStyle = grad(-w, 0, w, 0, [[0, 'rgba(170,200,255,0)'], [.36, 'rgba(184,212,255,.75)'], [.7, 'rgba(170,200,255,.3)'], [1, 'rgba(170,200,255,0)']]); ctx.fillRect(-w, y, w * 2, 1.3); });
      ctx.fillStyle = grad(0, FLOOR, 0, 450, [[0, '#0b1120'], [.3, '#070a14'], [1, '#020308']]); ctx.beginPath(); ctx.moveTo(-1600, FLOOR + 4); ctx.lineTo(1600, FLOOR + 4); ctx.lineTo(1600, 4000); ctx.lineTo(-1600, 4000); ctx.closePath(); ctx.fill();
      ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.translate(0, FLOOR + 34); ctx.scale(1, .13); const pool = ctx.createRadialGradient(0, 0, 20, 0, 0, 620); pool.addColorStop(0, 'rgba(120,158,226,.5)'); pool.addColorStop(.5, 'rgba(80,112,184,.2)'); pool.addColorStop(1, 'rgba(60,90,160,0)'); ctx.fillStyle = pool; ctx.fillRect(-640, -230, 1280, 900); ctx.restore();
      return sheet;
    }

    // One leaf of the gate, the left one: smooth and black, an inner edge, a ring to pull.
    paintLeaf(k) {
      const c = canvas(Math.max(2, Math.ceil((HALF + 2) * k)), Math.max(2, Math.ceil((FOOT - TOP + 4) * k))), ctx = c.getContext('2d'); ctx.scale(k, k); ctx.translate(HALF + 2, 2 - TOP); ctx.lineCap = 'round';
      const half = grow => { const w = HALF + grow, h = SPRING - TOP + grow; ctx.beginPath(); ctx.moveTo(0, FOOT + grow); ctx.lineTo(-w, FOOT + grow); ctx.lineTo(-w, SPRING); ctx.ellipse(0, SPRING, w, h, 0, Math.PI, Math.PI * 1.5); ctx.closePath(); };
      const g = ctx.createLinearGradient(0, TOP, 0, FOOT); g.addColorStop(0, '#111a2e'); g.addColorStop(.5, '#0b1120'); g.addColorStop(1, '#070a14'); half(0); ctx.fillStyle = g; ctx.fill();
      ctx.save(); ctx.clip(); const v = ctx.createLinearGradient(-HALF, 0, 0, 0); v.addColorStop(0, 'rgba(0,0,0,.45)'); v.addColorStop(.4, 'rgba(0,0,0,0)'); v.addColorStop(.97, 'rgba(0,0,0,0)'); v.addColorStop(1, 'rgba(0,0,0,.7)'); ctx.fillStyle = v; ctx.fillRect(-HALF, TOP, HALF, FOOT - TOP); ctx.restore();
      const cold = ctx.createLinearGradient(-HALF, TOP, 0, FOOT); cold.addColorStop(0, 'rgba(176,206,255,.5)'); cold.addColorStop(1, 'rgba(120,150,210,.1)'); ctx.strokeStyle = cold; ctx.lineWidth = 1; ctx.save(); half(0); ctx.clip();
      const inner = () => { ctx.beginPath(); ctx.moveTo(-12, FOOT - 14); ctx.lineTo(-HALF + 16, FOOT - 14); ctx.lineTo(-HALF + 16, SPRING); ctx.ellipse(0, SPRING, HALF - 16, SPRING - TOP - 16, 0, Math.PI, Math.PI * 1.5 - .05); ctx.lineTo(-12, FOOT - 14); ctx.stroke(); }; inner(); ctx.restore();
      ctx.strokeStyle = 'rgba(176,206,255,.36)'; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.arc(-30, 118, 10, 0, TAU); ctx.stroke(); ctx.fillStyle = 'rgba(176,206,255,.5)'; ctx.beginPath(); ctx.arc(-30, 108, 2.4, 0, TAU); ctx.fill();
      return c;
    }

    // A stone guard, 200 × 520 units, its feet at (100, 500).
    paintGuard(k) {
      const c = canvas(Math.max(2, Math.ceil(200 * k)), Math.max(2, Math.ceil(520 * k))), ctx = c.getContext('2d'); ctx.scale(k, k); ctx.translate(100, 500); ctx.lineJoin = 'round'; ctx.lineCap = 'round';
      const body = () => { ctx.beginPath(); ctx.moveTo(-66, 0); ctx.bezierCurveTo(-60, -120, -62, -220, -50, -296); ctx.bezierCurveTo(-72, -318, -66, -362, -34, -378); ctx.bezierCurveTo(-28, -388, -30, -404, -27, -420); ctx.bezierCurveTo(-22, -458, -8, -470, 2, -478); ctx.bezierCurveTo(12, -468, 24, -456, 28, -420); ctx.bezierCurveTo(30, -404, 28, -388, 34, -378); ctx.bezierCurveTo(66, -362, 72, -318, 50, -296); ctx.bezierCurveTo(62, -220, 60, -120, 66, 0); ctx.closePath(); };
      const base = () => { ctx.beginPath(); ctx.roundRect(-80, 0, 160, 18, 2); };
      ctx.save(); ctx.translate(1.6, -1); ctx.fillStyle = 'rgba(160,192,246,.4)'; body(); ctx.fill(); base(); ctx.fill(); ctx.restore();
      const g = ctx.createLinearGradient(0, -478, 0, 18); g.addColorStop(0, '#080d19'); g.addColorStop(1, '#04060c'); ctx.fillStyle = g; body(); ctx.fill(); base(); ctx.fill();
      ctx.fillStyle = '#020307'; ctx.beginPath(); ctx.moveTo(0, -454); ctx.bezierCurveTo(16, -444, 18, -420, 15, -402); ctx.bezierCurveTo(8, -390, -8, -390, -15, -402); ctx.bezierCurveTo(-18, -420, -16, -444, 0, -454); ctx.fill();
      // the sword it leans on, a few folds of the cloak
      ctx.strokeStyle = 'rgba(160,192,246,.34)'; ctx.lineWidth = 1.1; ctx.beginPath(); ctx.moveTo(-6, -262); ctx.lineTo(-5, -26); ctx.lineTo(0, -10); ctx.lineTo(5, -26); ctx.lineTo(6, -262); ctx.moveTo(-34, -266); ctx.lineTo(34, -266); ctx.moveTo(0, -266); ctx.lineTo(0, -306); ctx.stroke(); ctx.beginPath(); ctx.arc(0, -312, 6, 0, TAU); ctx.stroke();
      ctx.strokeStyle = 'rgba(150,182,236,.14)'; for (const [x, y] of [[-40, -250], [-26, -210], [28, -214], [42, -252]]) { ctx.beginPath(); ctx.moveTo(x, y); ctx.quadraticCurveTo(x * 1.04, -110, x * 1.16, -10); ctx.stroke(); }
      return c;
    }

    // A hero seen from behind, 130 × 130 units, the feet at (65, 118). The lantern is drawn by the scene.
    paintHero(look, k) {
      const c = canvas(Math.max(2, Math.ceil(130 * k)), Math.max(2, Math.ceil(130 * k))), ctx = c.getContext('2d'); ctx.scale(k, k); ctx.translate(65, 118); ctx.lineJoin = 'round'; ctx.lineCap = 'round';
      const path = (q, pts) => { q.beginPath(); q.moveTo(pts[0], pts[1]); for (let j = 2; j < pts.length; j += 4) q.quadraticCurveTo(pts[j], pts[j + 1], pts[j + 2], pts[j + 3]); q.closePath(); q.fill(); };
      const cloak = (q, w, h) => path(q, [-w, 0, -w * .9, -h * .5, -w * .58, -h, 0, -h * 1.12, w * .58, -h, w * .9, -h * .5, w, 0, w * .5, 4, w * .28, -1, 0, 5, -w * .3, 0, -w * .6, 4, -w, 0]), head = (q, y, r) => { q.beginPath(); q.ellipse(0, y, r * .92, r, 0, 0, TAU); q.fill(); }, hood = (q, y) => path(q, [-13, y + 12, -15, y - 8, 1, y - 17, 15, y - 7, 13, y + 12, 0, y + 18, -13, y + 12]);
      const bar = (q, x0, y0, x1, y1, w) => { q.lineWidth = w; q.beginPath(); q.moveTo(x0, y0); q.lineTo(x1, y1); q.stroke(); };
      const shapes = [
        q => { cloak(q, 23, 58); hood(q, -66); bar(q, -27, 2, -27, -92, 3); q.lineWidth = 3; q.beginPath(); q.arc(-22, -92, 6, Math.PI, TAU * .9); q.stroke(); },                                   // a druid with a staff
        q => { cloak(q, 25, 56); head(q, -66, 10); path(q, [-24, -44, -26, -58, -14, -60, 0, -56, 14, -60, 26, -58, 24, -44, 0, -50, -24, -44]); bar(q, -18, -22, 20, -80, 4); bar(q, 10, -76, 24, -66, 3.4); },     // a fighter, the sword on the back
        q => { cloak(q, 22, 56); head(q, -62, 10); path(q, [-22, -64, -10, -70, -8, -76, -2, -92, 9, -104, 7, -86, 9, -76, 12, -70, 23, -64, 0, -58, -22, -64]); },                                             // a wizard in a pointed hat
        q => { cloak(q, 21, 58); hood(q, -66); q.lineWidth = 2.8; q.beginPath(); q.arc(-30, -44, 36, -1.0, 1.0); q.stroke(); bar(q, 10, -40, 20, -78, 6); bar(q, 17, -78, 18, -86, 1.6); bar(q, 22, -77, 24, -85, 1.6); },      // an archer
        q => { cloak(q, 28, 42); head(q, -50, 12); path(q, [-13, -50, -15, -66, 0, -66, 15, -66, 13, -50, 0, -46, -13, -50]); bar(q, -20, -8, 24, -66, 4); path(q, [12, -62, 20, -80, 36, -70, 36, -58, 24, -52, 22, -60, 12, -62]); },      // a dwarf with an axe
        q => { cloak(q, 22, 58); head(q, -66, 10); path(q, [-9, -72, -22, -78, -18, -92, -16, -80, -4, -76, -6, -74, -9, -72]); path(q, [9, -72, 22, -78, 18, -92, 16, -80, 4, -76, 6, -74, 9, -72]); q.lineWidth = 3; q.beginPath(); q.moveTo(14, -6); q.quadraticCurveTo(34, -4, 34, -22); q.stroke(); },      // horns and a tail
        q => { cloak(q, 24, 54); head(q, -64, 10.5); path(q, [-11, -62, -12, -77, 0, -78, 12, -77, 11, -62, 0, -58, -11, -62]); q.beginPath(); q.arc(0, -32, 20, 0, TAU); q.fill(); },                                // a paladin, the shield on the back
        q => { cloak(q, 20, 56); head(q, -65, 9.5); path(q, [-11, -66, -10, -78, 0, -77, 10, -78, 11, -66, 13, -46, 9, -40, 0, -36, -9, -40, -13, -46, -11, -66]); q.beginPath(); q.ellipse(-9, -22, 10, 13, .5, 0, TAU); q.fill(); bar(q, -4, -32, 16, -66, 4); }      // a bard, the lute on the back
      ];
      for (const [dx, dy, color] of [[0, -1.6, 'rgba(176,206,255,.8)'], [0, 0, '#04060c']]) { ctx.save(); ctx.translate(dx, dy); ctx.fillStyle = ctx.strokeStyle = color; shapes[look](ctx); ctx.restore(); }
      if (look === 6) { ctx.strokeStyle = 'rgba(176,206,255,.4)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(0, -32, 19, Math.PI * 1.05, TAU * .95); ctx.stroke(); ctx.beginPath(); ctx.arc(0, -32, 5, 0, TAU); ctx.stroke(); }
      return c;
    }

    // ---- The ceremony -------------------------------------------------------------------------------------
    arrive(i, t) {
      const s = this.scene;
      for (let k = 0; k < 4; k++) s.cue(t + 80 + k * 210, () => s.play(v => v.noise(v.ctx.currentTime, .06, .014, 'lowpass', 520, 220, .5)), true);      // steps on the stone
      s.cue(t + SEND, () => s.play(v => v.noise(v.ctx.currentTime, .6, .014, 'bandpass', 900, 3600, .5, 1.4)), true);
      s.cue(t + OPEN_AT, () => s.play(v => {
        const now = v.ctx.currentTime;
        v.duckMusic(); for (let k = 0; k < 4; k++) v.noise(now + k * .07, .04, .036, 'bandpass', 1700 - k * 180, 900, .3, 4);      // the lock turns
        v.boom(.3, .14); v.ping(146.8, now + .3, .06, 1.6, .7); v.tlink(i, .75, .34);
      }));
      this.signCue(i, 0, () => s.play(v => { const now = v.ctx.currentTime; v.ping(392 * Math.pow(1.122, (i * 2) % 7), now, .022, 1.8, 1, 'sine'); v.ping(784 * Math.pow(1.122, (i * 2) % 7), now + .18, .012, 1.8, 1, 'sine'); v.noise(now, 1.2, .012, 'bandpass', 600, 2400, .6, 1.6); }));
    }

    startFinale(t) {
      const s = this.scene;
      s.cue(t + 5200, () => s.play(v => { v.noise(v.ctx.currentTime, 1.6, .06, 'lowpass', 90, 340, .6); v.boom(.1, .2); v.pad([196, 246.9, 293.7, 392], .1, 1, 1.4, 1.8, .03); }), true);      // the gate opens
    }

    draw(ft) {
      const s = this.scene, ctx = this.ctx, u = s.unit, t = s.time, reduced = s.reduced, finale = s.phase === 'finale', sp = this.sprites, W = s.width, H = s.height, n = s.players.length;
      const wave = (v, p) => reduced ? .5 : .5 + .5 * Math.sin(t / v + p), ages = s.players.map((_, i) => this.age(i)), times = s.players.map((_, i) => this.signAge(i)), away = s.players.map((_, i) => this.parting(i, ft)), gold = away.reduce((m, a) => m + a.gold, 0) / n;
      const opened = ages.reduce((m, a) => m + (a < 0 ? 0 : ease((a - OPEN_AT) / 700)), 0) / n, apart = finale ? (reduced ? ease((ft - 5200) / 1200) * .5 : easeInOut((ft - 5200) / 1900)) : 0;
      const full = img => { ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(img, 0, 0, W, H); };

      // ---- The cave
      const back = ctx.createLinearGradient(0, this.px(0, -450).y, 0, this.px(0, 260).y); back.addColorStop(0, '#060a16'); back.addColorStop(.5, '#101b34'); back.addColorStop(1, '#1b2c4e');
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.fillStyle = back; ctx.fillRect(0, 0, W, H); ctx.globalCompositeOperation = 'lighter';
      for (const h of this.haze) { const p = this.px(h.x + (reduced ? 0 : 50 * Math.sin(t / h.v + h.p)), h.y + (reduced ? 0 : 24 * Math.cos(t / h.v * 1.3 + h.p))), r = h.r * u; ctx.globalAlpha = h.a; ctx.drawImage(sp.soft[h.c], p.x - r, p.y - r * .78, r * 2, r * 1.56); }
      this.drawFalls(t, reduced); full(this.back); ctx.globalCompositeOperation = 'source-over'; this.banks(this.far, .7, this.mist);
      full(this.wall);
      for (const k of [-1, 1]) { const p = this.px(k * 408, FLOOR - 6); ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = .62 + .05 * wave(3700, k); ctx.drawImage(sp.soft.blue, p.x - 190 * u, p.y - 560 * u, 380 * u, 620 * u); ctx.globalAlpha = .5; ctx.drawImage(sp.soft.indigo, p.x - 170 * u, p.y - 500 * u, 340 * u, 480 * u); ctx.globalCompositeOperation = 'source-over'; ctx.save(); ctx.translate(p.x, p.y); ctx.scale(k, 1); ctx.globalAlpha = 1; ctx.drawImage(this.guard, -100 * u, -500 * u, 200 * u, 520 * u); ctx.restore(); }
      this.drawGate(opened, apart, gold, wave);
      for (let i = 0; i < n; i++) this.drawLock(i, ages[i], t, wave, gold, away[i]);
      if (finale) { const k = ease((ft - F.trace + 300) / 900); for (const side of [-1, 1]) for (const e of [-6, 6]) { const p = this.px(side * 408 + e, FLOOR - 6 - 417); ctx.globalCompositeOperation = 'lighter'; this.glow(sp.glow.gold, p.x, p.y, 13 * u, k); this.glow(sp.core, p.x, p.y, 2 * u, k); } }      // the guards wake up

      // ---- The shaft of light with the dust in it, a bat
      const top = this.px(-70, -520), sw = 820 * u, sh = 1010 * u; ctx.globalCompositeOperation = 'lighter'; ctx.save(); ctx.translate(top.x, top.y); ctx.rotate(-.09 + (reduced ? 0 : .008 * Math.sin(t / 5200))); ctx.globalAlpha = (.36 + .07 * wave(3100, 1)) * (1 - .4 * apart); ctx.drawImage(this.shaft, -sw / 2, 0, sw, sh); ctx.restore();
      for (const d of this.dust) { const q = reduced ? d.y : (d.y + t / 1000 * d.v) % 1, half = mix(120, 330, q), p = this.px(-60 + 70 * q + d.x * half + (reduced ? 0 : d.d * Math.sin(t / 3100 + d.w)), -440 + 690 * q), k = Math.sin(Math.PI * q) * (.35 + .65 * Math.pow(wave(d.b, d.w), 2)); this.glow(sp.glow.white, p.x, p.y, 8.5 * d.s * u, .7 * k); this.glow(sp.core, p.x, p.y, 1.5 * d.s * u, k); }
      if (!reduced) this.drawBats(t);
      for (let i = 0; i < n; i++) if (times[i] > 0) this.drawPart(i, times[i], ft, wave, finale, away[i]);
      ctx.globalCompositeOperation = 'source-over'; this.banks(this.floor, .6, this.mist);

      // ---- The party
      for (let i = 0; i < n; i++) if (ages[i] >= 0) this.drawHero(i, ages[i], t, wave, away[i].left, apart);
      for (let i = 0; i < n; i++) { const a = this.lantern(i), k = reduced ? 0 : clamp01((ages[i] - SEND) / (OPEN_AT - SEND)); if (ages[i] > 0) this.flySpark(a, this.locksPx[i], k, this.tint[i]); this.spark(a, this.starsPx[i], away[i].fly, this.tint[i], 60); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; this.banks(this.near, .55, this.mist);
      if (finale) this.goldSign(ft, p => this.place(p), SCALE);
      for (let i = 0; i < n; i++) { const h = this.heroes[i]; this.label(i, this.anchors[i], this.px(h.x, h.y + 26), ft); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // Thin waterfalls far away: they turn into mist before they reach the floor.
    drawFalls(t, reduced) {
      const ctx = this.ctx, u = this.scene.unit, sp = this.sprites; ctx.globalCompositeOperation = 'lighter';
      for (const f of this.falls) {
        const a = this.px(f.x, f.top), b = this.px(f.x, f.foot), w = f.w * u, g = ctx.createLinearGradient(0, a.y, 0, b.y); g.addColorStop(0, 'rgba(170,200,255,0)'); g.addColorStop(.12, 'rgba(170,200,255,.5)'); g.addColorStop(.7, 'rgba(150,184,246,.3)'); g.addColorStop(1, 'rgba(150,184,246,0)');
        for (const [m, k] of [[1.8, .25], [1, .5], [.4, .5]]) { ctx.globalAlpha = k; ctx.fillStyle = g; ctx.fillRect(a.x - w * m / 2, a.y, w * m, b.y - a.y); }
        for (const d of f.drops) { const q = reduced ? d.p : (d.p + t / 1000 * d.v) % 1, e = q * q * .6 + q * .4, y = mix(a.y, b.y, e); ctx.globalAlpha = .85 * Math.sin(Math.PI * Math.min(1, q + .1)); ctx.drawImage(sp.glow.white, a.x + d.x * w * .45 - w * .3, y - d.h / 2 * u, w * .6, d.h * u); }
        ctx.globalAlpha = .4; ctx.drawImage(sp.soft.blue, b.x - f.w * 8 * u, b.y - 60 * u, f.w * 16 * u, 110 * u);
      }
    }

    // The two leaves, the light in the gap between them, and what is behind when they open.
    drawGate(opened, apart, gold, wave) {
      const ctx = this.ctx, u = this.scene.unit, sp = this.sprites, o = this.px(0, 0), a = this.px(-HALF - 2, TOP - 2), w = (HALF + 2) * u, h = (FOOT - TOP + 4) * u, gapHalf = apart * HALF * .42;
      if (apart > 0) {
        ctx.save(); ctx.translate(o.x, o.y); ctx.scale(u, u); ctx.beginPath(); arch(ctx); ctx.closePath(); ctx.clip(); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; const g = ctx.createRadialGradient(0, -40, 10, 0, -40, 360); g.addColorStop(0, '#e0a04a'); g.addColorStop(.45, '#9a5a1c'); g.addColorStop(1, '#2c1406'); ctx.fillStyle = g; ctx.fillRect(-HALF, TOP, HALF * 2, FOOT - TOP); ctx.restore();
      }
      const open = 1 - apart * .42; ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
      for (const k of [1, -1]) { ctx.save(); ctx.translate(o.x - k * (HALF + 2) * u, a.y); ctx.scale(k * open, 1); ctx.drawImage(this.leaf, 0, 0, w, h); if (apart > 0) { ctx.globalAlpha = apart * .5; const s = ctx.createLinearGradient(w * .5, 0, w, 0); s.addColorStop(0, 'rgba(0,0,0,0)'); s.addColorStop(1, 'rgba(2,3,7,1)'); ctx.fillStyle = s; ctx.globalCompositeOperation = 'source-atop'; } ctx.restore(); }
      // the gap: the more locks are open, the more light comes through
      const y0 = this.px(0, TOP + 6).y, y1 = this.px(0, FOOT).y; ctx.globalCompositeOperation = 'lighter';
      if (apart <= 0) { const k = (.1 + .9 * opened) * (.8 + .2 * wave(1700, 0)); for (const [wide, al, c0, c1] of [[9, .07, '150,190,255', '255,196,110'], [3.2, .2, '176,208,255', '255,206,130'], [1.2, .75, '226,238,255', '255,240,206']]) { const g = ctx.createLinearGradient(0, y0, 0, y1); for (const [at, v] of [[0, 0], [.16, 1], [.84, 1], [1, .5]]) g.addColorStop(at, `rgba(${gold > .5 ? c1 : c0},${v})`); ctx.globalAlpha = al * k; ctx.fillStyle = g; ctx.fillRect(o.x - wide * u / 2, y0, wide * u, y1 - y0); } }
      else {
        const c = this.px(0, -40); this.glow(sp.soft.gold, c.x, c.y, (260 + 460 * apart) * u, .5 * apart); this.glow(sp.glow.gold, c.x, c.y, (90 + 200 * apart) * u, .16 * apart);
const f = this.px(0, FOOT - 36), bw = (520 + 560 * apart) * u; ctx.globalAlpha = apart * (.62 + .08 * wave(700, 0)); ctx.drawImage(this.dawn, f.x - bw / 2, f.y, bw, 430 * u);      // the light falls on the floor and on the party
      }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // A lock on the arch: a ring with three gaps around a keyhole; when it opens, it turns and stays alight.
    drawLock(i, age, t, wave, gold, away) {
      const ctx = this.ctx, u = this.scene.unit, reduced = this.scene.reduced, sp = this.sprites, p = this.locksPx[i], l = this.locks[i], tint = this.tint[i], on = age < 0 ? 0 : ease((age - OPEN_AT) / (reduced ? 700 : 260)), since = age - OPEN_AT, flash = reduced || on <= 0 ? 0 : Math.pow(1 - clamp01(since / T.settle), 2), turn = l.a + (on > 0 ? (reduced ? 2.1 : 2.1 * easeOut(since / 900)) : reduced ? 0 : .05 * Math.sin(t / 1900 + l.p));
      ctx.globalCompositeOperation = 'lighter';
      if (on > 0) { const k = on * (.8 + .2 * wave(1200, l.p)); this.glow(tint.soft, p.x, p.y, (70 + 110 * flash) * u, (.55 * k + .4 * flash) * (1 - away.gold)); this.glow(tint.glow, p.x, p.y, (26 + 40 * flash) * u, .8 * k * (1 - away.gold)); if (away.gold > 0) { this.glow(sp.soft.gold, p.x, p.y, 70 * u, .5 * away.gold); this.glow(sp.glow.gold, p.x, p.y, 26 * u, .7 * away.gold); } if (flash > 0) this.glow(sp.spike, p.x, p.y, 130 * flash * u, flash * .8); }
      const r = 14.5 * u; ctx.lineCap = 'round';
      const rings = (color, a, w) => { ctx.globalAlpha = a; ctx.strokeStyle = color; ctx.lineWidth = w * u; for (let j = 0; j < 3; j++) { ctx.beginPath(); ctx.arc(p.x, p.y, r, turn + j * TAU / 3 + .26, turn + (j + 1) * TAU / 3 - .26); ctx.stroke(); } ctx.beginPath(); ctx.arc(p.x, p.y, r * .56, 0, TAU); ctx.stroke(); };
      rings('rgb(170,198,246)', .34 * (1 - on) + .12 * (1 - on) * wave(2300, l.p), 1.5); if (on > 0) { const g = away.gold; if (g < 1) { rings(tint.line, .95 * on * (1 - g), 2.2); rings(tint.hot, .6 * on * (1 - g), 1); } if (g > 0) { rings('rgb(255,184,88)', .95 * g, 2.2); rings('rgb(255,240,206)', .6 * g, 1); } }
      this.glow(sp.core, p.x, p.y, (1.8 + 2.2 * on) * u, .3 + .7 * on);
    }

    lantern(i) { const h = this.heroes[i]; return this.px(h.x + h.side * 29 * h.z, h.y - 33 * h.z); }

    // The light a hero sends to a lock.
    flySpark(a, b, q, tint) {
      if (q <= 0 || q >= 1) return; const u = this.scene.unit, sp = this.sprites, at = k => { const e = easeInOut(k); return {x: mix(a.x, b.x, e), y: mix(a.y, b.y, e) - Math.sin(Math.PI * e) * 34 * u}; }, from = Math.max(0, q - .35); this.ctx.globalCompositeOperation = 'lighter';
      for (let k = 0; k < 14; k++) { const m = (k + 1) / 14; this.line([at(mix(from, q, k / 14)), at(mix(from, q, m))], 1.8 * u * m, tint.hot, .8 * m * m); } const p = at(q); this.glow(tint.soft, p.x, p.y, 64 * u, .5); this.glow(tint.glow, p.x, p.y, 20 * u, 1); this.glow(sp.core, p.x, p.y, 4 * u, 1);
    }

    drawHero(i, age, t, wave, left, apart) {
      const ctx = this.ctx, s = this.scene, u = s.unit, reduced = s.reduced, sp = this.sprites, h = this.heroes[i], tint = this.tint[i], q = reduced ? 1 : easeOut(age / WALK), shown = reduced ? ease(age / 600) : ease(age / 420), step = reduced ? 0 : Math.abs(Math.sin(age / 105)) * 3.4 * (1 - q), z = h.z * mix(1.3, 1, q), x = h.x + h.side * 46 * (1 - q), y = h.y + 78 * (1 - q) - step, p = this.px(x, y), dim = 1 - .9 * left;
      const at = this.px(x + h.side * 29 * z, y - 33 * z + (reduced ? 0 : Math.sin(t / 900 + h.p) * 1.2)), light = shown * dim * (.82 + .18 * wave(420, h.p) * wave(770, h.p * 2)), lift = reduced ? 0 : Math.pow(Math.sin(Math.PI * clamp01((age - SEND + 260) / 620)), 2);
      // the light on the floor and around the hero
      ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = .5 * light; ctx.drawImage(tint.soft, at.x - 92 * u, p.y - 12 * u, 184 * u, 34 * u); this.glow(tint.soft, at.x, at.y, (86 + 50 * lift) * u, (.52 + .4 * lift) * light);
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = shown * .6; ctx.drawImage(sp.soft.indigo, p.x - 1, p.y, 2, 1); ctx.globalAlpha = shown;
      const w = 130 * z * u; ctx.save(); ctx.translate(p.x, p.y); ctx.scale(h.side, 1); ctx.drawImage(this.figures[i], -w / 2, -118 * z * u, w, w); ctx.restore();
      if (apart > 0) { ctx.globalCompositeOperation = 'lighter'; this.glow(sp.soft.gold, p.x, p.y - 66 * z * u, 40 * u, .5 * apart); }
      // the lantern
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = shown; ctx.strokeStyle = ctx.fillStyle = '#04060c'; ctx.lineCap = 'round'; const k = z * u; ctx.lineWidth = 4.6 * k; ctx.beginPath(); ctx.moveTo(p.x + h.side * 12 * k, p.y - 46 * k); ctx.lineTo(at.x, at.y - 15 * k); ctx.stroke(); ctx.lineWidth = 1.4 * k; ctx.beginPath(); ctx.arc(at.x, at.y - 8 * k, 5 * k, Math.PI, TAU); ctx.stroke(); ctx.fillRect(at.x - 6 * k, at.y - 8.6 * k, 12 * k, 2.4 * k); ctx.fillRect(at.x - 6 * k, at.y + 7 * k, 12 * k, 2.6 * k);
      ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = light; ctx.fillStyle = tint.line; ctx.fillRect(at.x - 4.6 * k, at.y - 6 * k, 9.2 * k, 12.6 * k); ctx.fillStyle = tint.hot; ctx.fillRect(at.x - 2 * k, at.y - 4 * k, 4 * k, 9 * k); this.glow(tint.glow, at.x, at.y, (30 + 18 * lift) * u, .95 * light); this.glow(sp.core, at.x, at.y, (3.4 + 2 * lift) * u, light);
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    drawBats(t) {
      const b = beat(t, 9400, 41); if (b.ms < 0 || b.ms > 3600) return; const ctx = this.ctx, u = this.scene.unit, dir = b.rand() < .5 ? -1 : 1, y0 = -330 + b.rand() * 120, many = 1 + Math.floor(b.rand() * 3); ctx.globalCompositeOperation = 'source-over'; ctx.fillStyle = '#03050a';
      for (let j = 0; j < many; j++) { const q = (b.ms - j * 260) / 3000; if (q <= 0 || q >= 1) continue; const p = this.px(dir * mix(-520, 520, q), y0 + 60 * Math.sin(q * 5 + j * 2) + j * 26), flap = Math.sin(t / 46 + j), k = (1 - .18 * j) * u; ctx.globalAlpha = .9 * Math.min(1, Math.sin(Math.PI * q) * 3); ctx.beginPath(); ctx.moveTo(p.x, p.y + 3 * k); ctx.quadraticCurveTo(p.x - 8 * k, p.y - 2 * k - 7 * flap * k, p.x - 19 * k, p.y - 9 * flap * k); ctx.quadraticCurveTo(p.x - 10 * k, p.y - 8 * flap * k - 3 * k, p.x - 2.4 * k, p.y - 3.4 * k); ctx.lineTo(p.x + 2.4 * k, p.y - 3.4 * k); ctx.quadraticCurveTo(p.x + 10 * k, p.y - 8 * flap * k - 3 * k, p.x + 19 * k, p.y - 9 * flap * k); ctx.quadraticCurveTo(p.x + 8 * k, p.y - 2 * k - 7 * flap * k, p.x, p.y + 3 * k); ctx.fill(); }
      ctx.globalAlpha = 1;
    }

    // A part of the sign: light comes through the gate along its lines, from the player's star outwards.
    drawPart(i, time, ft, wave, finale, away) {
      const s = this.scene, u = s.unit, reduced = s.reduced, sp = this.sprites, tint = this.tint[i], q = reduced ? 1 : easeInOut(time / DRAW), on = reduced ? ease(time / 800) : ease(time / 300), g = finale ? this.goldAt(i, ft) : {flare: 0, hold: 0}, star = this.starsPx[i], level = on * (.9 + .1 * wave(1100, i * 2)), flare = Math.max(g.flare, away.land >= 0 ? .8 * Math.pow(1 - clamp01(away.land / 1100), 2) : 0);
      this.ctx.globalCompositeOperation = 'lighter';
      const part = this.runs[i].map(r => { const last = r.pts.length - 1, a = Math.round(mix(r.from, 0, q)), b = Math.round(mix(r.from, last, q)); return {pts: r.pts.slice(a, b + 1), ends: q < 1 ? [a > 0 ? r.pts[a] : null, b < last ? r.pts[b] : null] : []}; });
      for (const [share, wide, near, body, hot] of [[1 - away.gold, tint.soft, tint.glow, tint.line, tint.hot], [away.gold, sp.soft.gold, sp.glow.gold, 'rgb(255,184,88)', 'rgb(255,240,206)']]) {
        const k = level * share; if (k < .01) continue;
        for (const r of part) { for (let j = 0; j < r.pts.length; j += 2) { this.glow(near, r.pts[j].x, r.pts[j].y, 20 * u, .14 * k); if (j % 4 === 0) this.glow(wide, r.pts[j].x, r.pts[j].y, 60 * u, .05 * k); } this.line(r.pts, 5 * u, body, .55 * k); this.line(r.pts, 2 * u, hot, .95 * k); for (const e of r.ends) if (e) { this.glow(near, e.x, e.y, 26 * u, k); this.glow(sp.core, e.x, e.y, 3.4 * u, k); } }
        this.glow(wide, star.x, star.y, 90 * u, .34 * k); this.glow(near, star.x, star.y, 20 * u, .8 * k); this.glow(sp.core, star.x, star.y, 3 * u, k);
      }
      if (flare > 0) { this.glow(sp.glow.gold, star.x, star.y, (60 + 110 * flare) * u, flare); if (!reduced) this.glow(sp.spikeGold, star.x, star.y, (70 + 140 * flare) * u, flare * .8); }
    }

    destroy() { const t = this.scene.title.style; t.top = ''; t.textShadow = ''; }
  }

  Scene.registerIntro('gate', {name: 'Врата подземелья', label: 'Герои у врат', create: scene => new GateIntro(scene)});
})();
