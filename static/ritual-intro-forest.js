/* Intro «Светящийся лес»: a night forest full of mist and one huge old tree, black against the moonlit haze. In the
   grass on both sides sleep the fireflies, a flock for every player. An arrival: a light of the player's colour comes
   from between the trees, falls into the grass and wakes the flock; it rises and dances over its place. When the last
   flock is awake, all of them fly up into the crown and settle there as the campaign sign. The finale: the last lights
   leave the grass one by one, the sign and the edges of the leaves turn gold. Silhouettes, haze and light only. */
(function () {
  'use strict';
  const Scene = window.RitualScene, Geo = window.RitualGeo, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng, canvas, beat} = kit;
  const T = Scene.timing, F = Scene.beats;
  const SCALE = .8, SY = -134;                                                 // the sign in the crown
  const CROWN = {x: 0, y: -138, rx: 392, ry: 252};
  const FLY = 900, WAKE = 1000;                                                // ms of an arrival: the light is on its way; the flock wakes up
  const LIFT = 620, SETTLE = 1280;                                             // ms of the sign: the last firefly takes off; each one is on its way
  const FLOCK = 15, BEAD = 12.5;
  const inCrown = p => ({x: p.x * SCALE, y: SY + (p.y + 2) * SCALE});
  // The glade: four banks of grass, the nearest first. In the middle they lie low, to the sides they climb.
  const BANKS = [{mid: 338, at: 400, y: 316, z: 1.12}, {mid: 266, at: 548, y: 236, z: 1}, {mid: 226, at: 424, y: 164, z: .88}, {mid: 188, at: 560, y: 94, z: .78}];
  const ground = (k, x) => { const b = BANKS[k]; return b.mid + (b.y - b.mid) * Math.pow(Math.abs(x) / b.at, 1.7) + (3 * Math.sin(x * .017 + k * 2) + 2 * Math.sin(x * .043 + k)) * b.z; };

  class ForestIntro extends kit.IntroBase {
    constructor(scene) {
      super(scene);
      const s = scene, n = s.players.length, rand = rng(2903 + n * 11);
      this.partings = true;
      this.stars = s.geo.pts.map(p => inCrown({x: p.sx, y: p.sy}));
      this.inked = Geo.fragments(s.geo, inCrown, 5);
      this.tint = s.players.map((_, i) => { const c = HUES[i % HUES.length], rgb = m => `rgb(${c.map(v => Math.round(mix(v, 255, m))).join(',')})`; return {c, glow: kit.glowSprite(c), soft: kit.softSprite(c), line: rgb(.24), hot: rgb(.72)}; });
      // The places in the grass, in turn on both sides of the tree, every next pair on a farther bank.
      this.homes = s.players.map((_, i) => {
        const side = i % 2 ? 1 : -1, k = Math.floor(i / 2), b = BANKS[k], x = side * (b.at + (rand() - .5) * 18);
        return {side, k, x, y: ground(k, x), z: b.z, p: rand() * TAU, blades: Array.from({length: 13}, (_, j) => ({x: (j - 6) * 7.4 + (rand() - .5) * 6, h: 34 + rand() * 34 - Math.abs(j - 6) * 3, lean: (j - 6) * 2.6 + (rand() - .5) * 12, p: rand() * TAU, seed: rand() < .4}))};
      });
      this.flock = this.homes.map(() => Array.from({length: FLOCK}, () => ({a: .5 + rand() * .7, b: .6 + rand() * .8, p: rand() * TAU, q: rand() * TAU, rx: 16 + rand() * 42, ry: 10 + rand() * 30, dir: rand() < .5 ? -1 : 1, at: rand(), w: 500 + rand() * 900})));
      // Where the fireflies settle: evenly along the player's part of the sign, every third one sits a little aside.
      this.perch = this.inked.map((runs, i) => {
        const out = [{...this.stars[i], big: 1}]; let left = BEAD * .6;
        for (const run of runs) for (let k = 1; k < run.length; k++) { const a = run[k - 1], b = run[k], d = Math.hypot(b.x - a.x, b.y - a.y); for (; left < d; left += BEAD) out.push({x: mix(a.x, b.x, left / d), y: mix(a.y, b.y, left / d), big: 0}); left -= d; }
        return out.map((p, j) => ({...p, at: j / out.length * .72 + rand() * .28, p: rand() * TAU, bow: (rand() - .5) * 150, w: 700 + rand() * 900, s: p.big ? 1.5 : .8 + rand() * .4}));
      });
      this.wild = Array.from({length: 46}, () => ({x: (rand() * 2 - 1) * 780, y: mix(-60, 330, Math.pow(rand(), .7)), rx: 20 + rand() * 60, ry: 10 + rand() * 30, a: .1 + rand() * .22, b: .12 + rand() * .25, p: rand() * TAU, q: rand() * TAU, w: 900 + rand() * 1700, s: .6 + rand() * .8}));
      this.fall = Array.from({length: 13}, () => ({x: (rand() * 2 - 1) * 360, p: rand(), v: .028 + rand() * .022, w: rand() * TAU, s: 3.4 + rand() * 2.6}));
      this.gilt = Array.from({length: 46}, () => ({x: (rand() * 2 - 1) * 370, y: -330 + rand() * 330, d: rand() * 2600, v: 46 + rand() * 60, w: rand() * TAU, s: 3.4 + rand() * 3}));
      this.grass = Array.from({length: 210}, () => { const x = (rand() * 2 - 1) * 1300; return {x, h: 16 + Math.pow(rand(), 2) * 44, lean: (rand() - .5) * 20, p: x * .006 + rand() * .8, w: rand()}; });
      this.haze = [{x: -40, y: -170, r: 640, c: 'teal', a: .46, v: 12000}, {x: -480, y: -60, r: 560, c: 'teal', a: .2, v: 10000}, {x: 500, y: -120, r: 560, c: 'indigo', a: .24, v: 14000}, {x: 0, y: 170, r: 640, c: 'teal', a: .18, v: 9000}].map(h => ({...h, p: rand() * TAU}));
      const bank = (many, y, dy, h, a) => Array.from({length: many}, (_, k) => ({x: rand() * 2400, y: y + (rand() - .5) * dy, w: 440 + rand() * 460, h: h * (.7 + rand() * .6), v: (k % 2 ? 1 : -1) * (13 + rand() * 12), a: a * (.7 + rand() * .6), p: rand() * TAU}));
      this.far = bank(8, 40, 260, 110, .52); this.middle = bank(7, 176, 90, 64, .5); this.near = bank(5, 296, 50, 44, .4);
      this.mist = kit.mistSprite([112, 190, 196], 11);
    }

    place(p) { const m = inCrown(p); return this.px(m.x, m.y); }
    focus() { return this.place(this.scene.geo.focus); }
    lights() { return this.stars.map(p => this.px(p.x, p.y)); }

    layout() {
      const s = this.scene;
      this.anchors = this.homes.map(h => ({...this.px(h.x + h.side * 84, h.y - 40 * h.z), ux: h.side, uy: 0}));
      this.starsPx = this.stars.map(p => this.px(p.x, p.y));
      this.runs = this.inked.map(list => list.map(run => run.map(p => this.px(p.x, p.y))));
      s.title.style.top = 'calc(50% + var(--ru) * 398px)';
      s.title.style.textShadow = '0 0 calc(var(--ru) * 6px) rgba(2,8,10,.95), 0 0 calc(var(--ru) * 20px) rgba(2,8,10,.9)';
      this.woods = [this.paintWoods(0), this.paintWoods(1)]; this.banksFar = this.paintBanks([3, 2]); this.bankTree = this.paintBanks([1]); this.bankNear = this.paintBanks([0]);
      this.leaves = this.leaves || this.growTree(); this.tree = this.paintTree('rgba(142,214,214,.62)', true); this.gold = this.paintTree('rgba(255,196,104,.9)', false);
      this.edge = this.paintEdge();
    }

    // Trunks in the mist: the far ones pale and thin, the nearer ones dark.
    paintWoods(near) {
      const {canvas: sheet, ctx} = this.sheet(), u = this.scene.unit, rand = rng(40 + near), count = near ? 19 : 40, top = 0, foot = this.px(0, near ? 250 : 215).y;
      const g = ctx.createLinearGradient(0, top, 0, foot); if (near) { g.addColorStop(0, 'rgba(3,13,19,.95)'); g.addColorStop(.66, 'rgba(5,24,31,.9)'); g.addColorStop(1, 'rgba(10,40,46,.15)'); } else { g.addColorStop(0, 'rgba(6,28,38,.9)'); g.addColorStop(.6, 'rgba(12,52,62,.8)'); g.addColorStop(1, 'rgba(20,70,78,.1)'); }
      ctx.fillStyle = g; ctx.strokeStyle = g; ctx.lineCap = 'round';
      for (let k = 0; k < count; k++) {
        const x = -1250 + 2500 * (k + .5 + (rand() - .5) * .8) / count; if (near && Math.abs(x) < 330) continue;
        const w = (near ? 17 + rand() * 17 : 7 + rand() * 9), lean = (rand() - .5) * 46, a = this.px(x, -450), b = this.px(x, near ? 250 : 215), half = w / 2 * u;
        ctx.beginPath(); ctx.moveTo(a.x + lean * u - half * .62, Math.min(0, a.y)); ctx.quadraticCurveTo(mix(a.x, b.x, .5) - half * .8, mix(a.y, b.y, .5), b.x - half * 1.25, b.y); ctx.lineTo(b.x + half * 1.25, b.y); ctx.quadraticCurveTo(mix(a.x, b.x, .5) + half * .8, mix(a.y, b.y, .5), a.x + lean * u + half * .62, Math.min(0, a.y)); ctx.closePath(); ctx.fill();
        for (let j = 0; j < 4; j++) { const y = -400 + j * 92 + rand() * 60, side = rand() < .5 ? -1 : 1, q = (y + 450) / 700, from = {x: mix(a.x + lean * u, b.x, q), y: this.px(0, y).y}, long = (50 + rand() * 80) * u * (near ? 1.2 : .8); ctx.lineWidth = w * .2 * u; ctx.beginPath(); ctx.moveTo(from.x, from.y); ctx.quadraticCurveTo(from.x + side * long * .5, from.y - 8 * u, from.x + side * long, from.y - (30 + rand() * 40) * u); ctx.stroke(); }
      }
      return sheet;
    }

    // The banks of grass, a soft edge of blades along the top of each.
    paintBanks(list) {
      const {canvas: sheet, ctx} = this.sheet(), u = this.scene.unit, tone = [['#030a0d', '#020608'], ['#061419', '#03090c'], ['#0c2a31', '#071a1f'], ['#133c43', '#0b262c']];
      for (const k of list) {
        const rand = rng(90 + k), b = BANKS[k], g = ctx.createLinearGradient(0, this.px(0, b.y - 40).y, 0, this.px(0, b.mid + 90).y); g.addColorStop(0, tone[k][0]); g.addColorStop(1, tone[k][1]); ctx.fillStyle = g; ctx.strokeStyle = tone[k][0]; ctx.lineCap = 'round';
        ctx.beginPath(); for (let x = -1300; x <= 1300; x += 12) { const p = this.px(x, Math.max(-60, ground(k, x))); x === -1300 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y); } ctx.lineTo(this.px(1300, 0).x, this.px(0, 4000).y); ctx.lineTo(this.px(-1300, 0).x, this.px(0, 4000).y); ctx.closePath(); ctx.fill();
        for (let j = 0; j < 520; j++) { const x = (rand() * 2 - 1) * 1200, y = Math.max(-60, ground(k, x)) + 2, h = (5 + Math.pow(rand(), 2) * 22) * b.z, p = this.px(x, y), lean = (rand() - .5) * 14 * b.z; ctx.lineWidth = (.8 + rand() * 1.1) * b.z * u; ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.quadraticCurveTo(p.x + lean * .2 * u, p.y - h * .6 * u, p.x + lean * u, p.y - h * u); ctx.stroke(); }
      }
      return sheet;
    }

    // The old tree grows: boughs fork until they are twigs, a handful of leaves sits at the end of each.
    growTree() {
      const rand = rng(1211), limbs = [], leaves = [], lobes = an => .9 + .1 * Math.sin(an * 3 + 1) + .09 * Math.sin(an * 5 + 2.4) + .06 * Math.sin(an * 9 + .6), inside = (x, y) => { const dx = (x - CROWN.x) / CROWN.rx, dy = (y - CROWN.y) / CROWN.ry; return Math.hypot(dx, dy) / lobes(Math.atan2(dy, dx)); };
      const grow = (x, y, a, w, long, depth) => {
        const bend = (rand() - .5) * .34, mx = x + Math.cos(a + bend) * long * .5, my = y + Math.sin(a + bend) * long * .5, ex = x + Math.cos(a) * long, ey = y + Math.sin(a) * long, thin = w * (depth > 6 ? .6 : .76);
        limbs.push({x, y, mx, my, ex, ey, w, thin, depth});
        if (depth >= 4) { const many = depth >= 7 ? 15 : 6; for (let j = 0; j < many; j++) { const d = Math.sqrt(rand()) * (depth >= 7 ? 31 : 22), an = rand() * TAU; leaves.push({x: ex + Math.cos(an) * d, y: ey + Math.sin(an) * d * .74, r: 2.6 + rand() * 3.6, a: rand() * TAU, v: rand()}); } }
        const out = inside(ex, ey) > .9 + rand() * .16; if (depth >= 8 || (out && depth >= 6)) return;
        if (out) { for (const side of [-1, 0, 1]) grow(ex, ey, a + side * .5 + (rand() - .5) * .3, thin * .5, long * .5, 6); return; }      // at the edge of the crown a bough ends in twigs, not in a stub
        const forks = depth < 2 ? 3 : rand() < .3 ? 3 : 2;
        for (let j = 0; j < forks; j++) { let an = a + (j - (forks - 1) / 2) * (depth < 2 ? .62 : .72) + (rand() - .5) * .42; const out = Math.atan2(ey - CROWN.y - 60, ex - CROWN.x), pull = Math.atan2(Math.sin(out - an), Math.cos(out - an)); an += pull * .13; grow(ex, ey, an, thin * (forks > 2 ? .8 : .86), long * (.8 + rand() * .1), depth + 1); }
      };
      for (const [x, y, a, w, long] of [[-22, 66, -2.62, 25, 104], [-12, 44, -2.02, 27, 104], [4, 34, -1.5, 29, 100], [18, 48, -.98, 26, 102], [26, 70, -.46, 24, 104]]) grow(x, y, a, w, long, 0);
      return {limbs, leaves};
    }

    // `solid` — the black tree with a cold edge; not solid — only the edges of its leaves, for the gold of the finale.
    // It stands on a sheet of 1000 × 860 units, its middle at (500, 460).
    paintTree(rimColor, solid) {
      const k = this.scene.unit * this.scene.ratio, c = canvas(Math.max(2, Math.ceil(1000 * k)), Math.max(2, Math.ceil(860 * k))), ctx = c.getContext('2d'); ctx.scale(k, k); ctx.translate(500, 460); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      const {limbs, leaves} = this.leaves, widths = new Map(), w = l => { const v = Math.max(.9, (l.w + l.thin) / 2); return v < 4 ? Math.round(v * 4) / 4 : Math.round(v); }; for (const l of limbs) { const k = w(l); widths.has(k) ? widths.get(k).push(l) : widths.set(k, [l]); }
      const wood = q => {
        q.beginPath(); q.moveTo(-196, 292); q.bezierCurveTo(-120, 276, -74, 250, -58, 190); q.bezierCurveTo(-42, 130, -46, 90, -44, 44); q.lineTo(-14, 26); q.lineTo(26, 30); q.lineTo(46, 56); q.bezierCurveTo(42, 96, 42, 134, 60, 190); q.bezierCurveTo(78, 248, 128, 274, 206, 290); q.lineTo(120, 300); q.bezierCurveTo(70, 296, 34, 280, 16, 262); q.bezierCurveTo(0, 284, -26, 298, -84, 302); q.closePath(); q.fill();
        q.beginPath(); q.moveTo(-48, 152); q.bezierCurveTo(-92, 134, -150, 128, -226, 106); q.bezierCurveTo(-154, 120, -100, 118, -46, 118); q.closePath(); q.fill();                      // the bough the owl sits on
        for (const [w, list] of widths) { q.lineWidth = w; q.beginPath(); for (const l of list) { q.moveTo(l.x, l.y); q.quadraticCurveTo(l.mx, l.my, l.ex, l.ey); } q.stroke(); }
      };
      const sow = (list, color) => { ctx.fillStyle = color; ctx.beginPath(); for (const l of list) { const c = Math.cos(l.a), z = Math.sin(l.a), r = l.r, b = r * .78; ctx.moveTo(l.x - c * r, l.y - z * r); ctx.quadraticCurveTo(l.x - z * b, l.y + c * b, l.x + c * r, l.y + z * r); ctx.quadraticCurveTo(l.x + z * b, l.y - c * b, l.x - c * r, l.y - z * r); } ctx.fill(); };      // many leaves in one path
      ctx.fillStyle = ctx.strokeStyle = rimColor; ctx.save(); ctx.translate(-.8, -1.2); wood(ctx); ctx.restore(); ctx.save(); ctx.translate(1, -.5); ctx.globalAlpha = .6; wood(ctx); ctx.restore(); ctx.globalAlpha = 1;
      const bark = ctx.createLinearGradient(0, -400, 0, 300); bark.addColorStop(0, '#051316'); bark.addColorStop(1, '#03080b');
      if (solid) { ctx.fillStyle = ctx.strokeStyle = bark; wood(ctx); const tones = Array.from({length: 24}, () => []); leaves.forEach((l, j) => tones[(j * 7 % 3) * 8 + Math.min(7, Math.floor((.25 + .75 * clamp01((-l.y - 60) / 300)) * l.v * 8))].push(l)); tones.forEach((list, j) => { const v = (j % 8 + .5) / 8; sow(list, `rgb(${Math.round(3 + 12 * v)},${Math.round(12 + 34 * v)},${Math.round(15 + 36 * v)})`); }); return c; }
      ctx.globalCompositeOperation = 'destination-out'; ctx.fillStyle = ctx.strokeStyle = '#000'; wood(ctx); ctx.globalCompositeOperation = 'source-over';
      for (let j = 0; j < 4; j++) { ctx.globalAlpha = .2 + .2 * j; sow(leaves.filter(l => l.v > .66 && Math.floor((l.v - .66) / .34 * 4) === j), rimColor); }
      return c;
    }

    // Leaves close to the eye hang into the picture from above.
    paintEdge() {
      const {canvas: sheet, ctx} = this.sheet(), rand = rng(555), u = this.scene.unit, low = this.px(0, -450).y > 0 ? -470 : -470; ctx.fillStyle = ctx.strokeStyle = '#010507'; ctx.lineCap = 'round';
      for (const side of [-1, 1]) for (let b = 0; b < 5; b++) {
        const x0 = 860 - b * 62, long = 190 - b * 22 + rand() * 40, fall = .5 + rand() * .35; let from = this.px(side * x0, low);
        for (let j = 0; j <= 26; j++) { const q = j / 26, p = this.px(side * (x0 - q * long * .8), low + q * long * fall + 34 * q * q); ctx.lineWidth = (4 * (1 - q) + 1) * u; ctx.beginPath(); ctx.moveTo(from.x, from.y); ctx.lineTo(p.x, p.y); ctx.stroke(); from = p; for (let m = 0; m < 3; m++) { const a = rand() * TAU, d = (6 + rand() * 12) * u; ctx.beginPath(); ctx.ellipse(p.x + Math.cos(a) * d, p.y + Math.sin(a) * d, (7 + rand() * 6) * u, (2.8 + rand() * 2) * u, a, 0, TAU); ctx.fill(); } }
      }
      return sheet;
    }

    // ---- The ceremony -------------------------------------------------------------------------------------
    arrive(i, t) {
      const s = this.scene;
      s.cue(t + 150, () => s.play(v => v.noise(v.ctx.currentTime, .9, .01, 'bandpass', 1400, 4200, .6, 2)), true);
      s.cue(t + WAKE, () => s.play(v => {
        const now = v.ctx.currentTime, root = 261.6 * Math.pow(1.122, i % 4);
        v.duckMusic(); [1, 1.25, 1.5, 2].forEach((k, j) => v.ping(root * k, now + j * .1, .03, 1.4, .9, 'sine'));                  // the flock wakes up
        v.noise(now, .5, .012, 'bandpass', 600, 1800, .6, 1); v.tlink(i, .6, .42);
      }));
      this.signCue(i, 250, () => s.play(v => { const now = v.ctx.currentTime; for (let k = 0; k < 5; k++) v.ping(523 * Math.pow(1.122, (i * 2 + k * 2) % 9), now + k * .22, .013, 1, 1, 'sine'); v.noise(now, 1.2, .008, 'bandpass', 900, 2600, .6, 1.4); }));
    }

    startFinale(t) {
      const s = this.scene;
      s.cue(t + F.trace, () => s.play(v => { for (let k = 0; k < 7; k++) v.ping([784, 988, 1175, 1319, 1568, 1175, 1976][k], v.ctx.currentTime + k * .17, .011, 1.2, 1, 'sine'); }), true);
    }

    draw(ft) {
      const s = this.scene, ctx = this.ctx, u = s.unit, t = s.time, reduced = s.reduced, finale = s.phase === 'finale', sp = this.sprites, W = s.width, H = s.height, n = s.players.length;
      const wave = (v, p) => reduced ? .5 : .5 + .5 * Math.sin(t / v + p), ages = s.players.map((_, i) => this.age(i)), times = s.players.map((_, i) => this.signAge(i)), away = s.players.map((_, i) => this.parting(i, ft)), gold = away.reduce((m, a) => m + a.gold, 0) / n, lit = finale ? ease((ft - F.trace) / 1600) : 0;
      const full = img => { ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(img, 0, 0, W, H); };

      // ---- The night, the moonlit haze, the trunks in it
      const back = ctx.createLinearGradient(0, this.px(0, -450).y, 0, this.px(0, 300).y); back.addColorStop(0, '#03121a'); back.addColorStop(.42, '#0a3440'); back.addColorStop(1, '#155058');
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.fillStyle = back; ctx.fillRect(0, 0, W, H); ctx.globalCompositeOperation = 'lighter';
      for (const h of this.haze) { const p = this.px(h.x + (reduced ? 0 : 50 * Math.sin(t / h.v + h.p)), h.y + (reduced ? 0 : 24 * Math.cos(t / h.v * 1.3 + h.p))), r = h.r * u; ctx.globalAlpha = h.a * (.9 + .1 * wave(5200, h.p)); ctx.drawImage(sp.soft[h.c], p.x - r, p.y - r * .78, r * 2, r * 1.56); }
      full(this.woods[0]); this.banks(this.far, 1, this.mist); full(this.woods[1]); this.banks(this.middle, .7, this.mist); full(this.banksFar);
      for (let i = 0; i < n; i++) if (this.homes[i].k >= 2) this.drawHome(i, ages[i], t, wave, away[i].left, times[i]);
      this.banks(this.middle, .55, this.mist);

      // ---- The tree; it moves a little, the owl sits on its bough
      const o = this.px(0, 0), sway = reduced ? 0 : .0042 * Math.sin(t / 2600) + .0018 * Math.sin(t / 1130 + 1);
      ctx.save(); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.translate(o.x, o.y + 280 * u); ctx.transform(1, 0, -sway, 1, 0, 0); ctx.drawImage(this.tree, -500 * u, -740 * u, 1000 * u, 860 * u);
      if (lit > 0) { ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = lit * (.46 + .12 * wave(600, 0)); ctx.drawImage(this.gold, -500 * u, -740 * u, 1000 * u, 860 * u); } ctx.restore();
      this.drawOwl(t, ages, wave);
      if (gold > 0) { const c = this.px(0, SY); ctx.globalCompositeOperation = 'lighter'; this.glow(sp.soft.gold, c.x, c.y, 430 * u, .13 * gold + .1 * lit); }
      full(this.bankTree);
      for (let i = 0; i < n; i++) if (this.homes[i].k === 1) this.drawHome(i, ages[i], t, wave, away[i].left, times[i]);
      this.banks(this.near, .8, this.mist); full(this.bankNear);
      for (let i = 0; i < n; i++) if (this.homes[i].k === 0) this.drawHome(i, ages[i], t, wave, away[i].left, times[i]);
      this.drawGrass(t, reduced);

      // ---- Fireflies that belong to nobody, and leaves that fall
      ctx.globalCompositeOperation = 'lighter';
      for (const f of this.wild) { const p = reduced ? this.px(f.x, f.y) : this.px(f.x + f.rx * Math.sin(t / 1000 * f.a + f.p), f.y + f.ry * Math.sin(t / 1000 * f.b + f.q)), k = reduced ? .5 : Math.pow(.5 + .5 * Math.sin(t / f.w + f.p), 3); this.glow(sp.glow.warm, p.x, p.y, 17 * f.s * u, .8 * k); this.glow(sp.core, p.x, p.y, 2.3 * f.s * u, k); }
      ctx.globalCompositeOperation = 'source-over';
      if (!reduced) for (const l of this.fall) { const q = (l.p + t / 1000 * l.v) % 1, p = this.px(l.x + 46 * Math.sin(q * 11 + l.w), mix(40, 330, q)); this.leaf(p, l.s * u, t / 700 + l.w, 'rgb(126,196,190)', .4 * Math.sin(Math.PI * q)); }
      for (let i = 0; i < n; i++) if (times[i] > 0) this.drawPart(i, times[i], ft, t, wave, finale, away[i], ages[i]);
      for (let i = 0; i < n; i++) { const h = this.homes[i]; this.spark(this.px(h.x, h.y - 46 * h.z), this.starsPx[i], away[i].fly, this.tint[i], 60); }
      if (lit > 0 && !reduced) { ctx.globalCompositeOperation = 'lighter'; for (const l of this.gilt) { const q = (ft - F.trace - l.d) / 1000; if (q <= 0) continue; const p = this.px(l.x + 34 * Math.sin(q * 1.7 + l.w), l.y + l.v * q); this.leaf(p, l.s * u, q * 2 + l.w, 'rgb(255,196,104)', .8 * clamp01(q * 2)); this.glow(sp.glow.gold, p.x, p.y, 12 * u, .35 * clamp01(q * 2)); } }
      full(this.edge);
      if (finale) this.goldSign(ft, p => this.place(p), SCALE);
      for (let i = 0; i < n; i++) { const h = this.homes[i], p = this.px(h.x + h.side * 34 * h.z, h.y - 40 * h.z); this.label(i, this.anchors[i], p, ft); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    leaf(p, r, a, color, alpha) { const ctx = this.ctx; if (alpha <= 0) return; ctx.globalAlpha = alpha; ctx.fillStyle = color; ctx.beginPath(); ctx.ellipse(p.x, p.y, r, r * (.2 + .34 * Math.abs(Math.sin(a * 1.3))), a, 0, TAU); ctx.fill(); }

    // Long grass at the very front, it moves with the wind.
    drawGrass(t, reduced) {
      const ctx = this.ctx, u = this.scene.unit; ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.strokeStyle = '#02070a'; ctx.lineCap = 'round';
      for (const [from, to, w] of [[0, .5, 1.5], [.5, 1, 2.5]]) { ctx.lineWidth = w * u; ctx.beginPath(); for (const g of this.grass) { if (g.w < from || g.w >= to) continue; const y = ground(0, g.x) + 6, sway = reduced ? 0 : 7 * Math.sin(t / 1500 - g.p) * g.h / 40, a = this.px(g.x, y), b = this.px(g.x + g.lean * .3, y - g.h * .6), c = this.px(g.x + g.lean + sway, y - g.h); ctx.moveTo(a.x, a.y); ctx.quadraticCurveTo(b.x, b.y, c.x, c.y); } ctx.stroke(); }
    }

    // The owl on the bough: it blinks, it looks at whoever has just come.
    drawOwl(t, ages, wave) {
      const ctx = this.ctx, u = this.scene.unit, reduced = this.scene.reduced, sp = this.sprites, o = this.px(-146, 121); let look = 0;
      ages.forEach((a, i) => { if (a > 0 && a < 2600) look = this.homes[i].side * ease(a / 500) * ease((2600 - a) / 500); });
      const b = beat(t, 3900, 23), shut = !reduced && ((b.ms > 0 && b.ms < 170) || (b.rand() < .35 && b.ms > 320 && b.ms < 470)) ? 1 : 0, turn = look * 3.6;
      ctx.save(); ctx.translate(o.x, o.y); ctx.scale(u, u); ctx.globalCompositeOperation = 'source-over';
      for (const [dx, dy, color, al] of [[-.7, -1.1, 'rgb(142,214,214)', .6], [0, 0, '#03090c', 1]]) { ctx.globalAlpha = al; ctx.fillStyle = color; ctx.save(); ctx.translate(dx, dy); ctx.beginPath(); ctx.ellipse(0, -16, 13.5, 19, 0, 0, TAU); ctx.fill(); ctx.beginPath(); ctx.ellipse(turn * .4, -33, 14, 11.5, 0, 0, TAU); ctx.fill(); ctx.beginPath(); ctx.moveTo(-13.6 + turn * .4, -36); ctx.quadraticCurveTo(-14 + turn * .4, -42, -17.5 + turn * .4, -46.5); ctx.quadraticCurveTo(-9 + turn * .4, -46, 0 + turn * .4, -42.5); ctx.quadraticCurveTo(9 + turn * .4, -46, 17.5 + turn * .4, -46.5); ctx.quadraticCurveTo(14 + turn * .4, -44, 13.6 + turn * .4, -35); ctx.closePath(); ctx.fill(); ctx.beginPath(); ctx.moveTo(-6, -4); ctx.lineTo(-3, 15); ctx.lineTo(4, 15); ctx.lineTo(6, -4); ctx.closePath(); ctx.fill(); ctx.restore(); }
      ctx.restore(); ctx.globalCompositeOperation = 'lighter';
      if (!shut) for (const e of [-5.6, 5.6]) { const x = o.x + (e + turn) * u, y = o.y - 33 * u; this.glow(sp.glow.gold, x, y, 8 * u, .5); ctx.globalAlpha = .95; ctx.fillStyle = '#ffd27a'; ctx.beginPath(); ctx.arc(x, y, 3.7 * u, 0, TAU); ctx.fill(); }
    }

    // Where firefly j of flock i is now: it sleeps in the grass, then dances over it.
    mote(i, j, age, t) {
      const h = this.homes[i], f = this.flock[i][j], up = this.scene.reduced ? 1 : ease((age - WAKE - f.at * 700) / 900), s = this.scene.reduced ? 0 : t / 1000;
      const x = h.x + (f.rx * Math.cos(s * f.a * f.dir + f.p)) * h.z * mix(.5, 1, up), y = h.y - 10 - (40 * up + f.ry * Math.sin(s * f.b + f.q) * up) * h.z;
      return {x, y, up};
    }

    drawHome(i, age, t, wave, left, time) {
      const ctx = this.ctx, s = this.scene, u = s.unit, reduced = s.reduced, sp = this.sprites, h = this.homes[i], tint = this.tint[i], z = h.z, at = this.px(h.x, h.y - 16 * z), dim = 1 - .85 * left, awake = age < 0 ? 0 : reduced ? ease((age - 500) / 800) : ease((age - FLY) / 700), on = awake * dim;
      ctx.globalCompositeOperation = 'lighter';
      if (age < 0) { const k = reduced ? .4 : Math.pow(wave(1500, h.p), 2); this.glow(sp.glow.teal, at.x, at.y + 4 * u, 26 * z * u, .12 + .26 * k); this.glow(sp.core, at.x, at.y + 4 * u, 1.8 * z * u, .25 + .5 * k); }      // they sleep: one faint light in the grass
      else {
        const burst = reduced || age < FLY ? 0 : Math.pow(1 - clamp01((age - FLY) / 1200), 2);
        this.glow(tint.soft, at.x, at.y - 36 * z * u, (112 + 60 * burst) * z * u, (.5 + .06 * wave(1300, h.p) + .5 * burst) * on); this.glow(tint.glow, at.x, at.y + 6 * z * u, (46 + 40 * burst) * z * u, (.6 + .4 * burst) * on);
        if (burst > 0) this.glow(sp.spike, at.x, at.y, 120 * burst * z * u, burst * .8);
      }
      // the tuft stands black in front of its own light
      const lean = reduced ? 0 : 5 * Math.sin(t / 1500 - h.x * .006); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.lineCap = 'round'; ctx.strokeStyle = ctx.fillStyle = ['#02070a', '#040e12', '#081e24', '#0c2a30'][h.k];
      for (const b of h.blades) { const a = this.px(h.x + b.x * z, h.y + 5), m = this.px(h.x + (b.x + b.lean * .2) * z, h.y - b.h * .6 * z), e = this.px(h.x + (b.x + b.lean + lean * b.h / 50) * z, h.y - b.h * z); ctx.lineWidth = (b.seed ? 1.3 : 2.2) * z * u; ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.quadraticCurveTo(m.x, m.y, e.x, e.y); ctx.stroke(); if (b.seed) { ctx.beginPath(); ctx.ellipse(e.x, e.y, 2.5 * z * u, 6.4 * z * u, (b.lean + lean) * .012, 0, TAU); ctx.fill(); } }
      if (age < 0) return;
      ctx.globalCompositeOperation = 'lighter';
      if (!reduced && age < FLY) {                             // the light comes from between the trees
        const q = age / FLY, way = k => { const e = easeInOut(k); return this.px(mix(h.x * .36 + h.side * 90, h.x, e) + Math.sin(k * 7 + h.p) * 22 * (1 - k), mix(h.y - 190, h.y - 14, e * e) + Math.cos(k * 6) * 12 * (1 - k)); }, p = way(q), k = Math.min(1, q * 4);
        for (let j = 1; j < 14; j++) { const a = way(Math.max(0, q - j * .014)); this.glow(tint.glow, a.x, a.y, 15 * (1 - j / 14) * z * u, .35 * k * (1 - j / 14)); }
        this.glow(tint.soft, p.x, p.y, 70 * z * u, .6 * k); this.glow(tint.glow, p.x, p.y, 24 * z * u, k); this.glow(sp.core, p.x, p.y, 4.4 * z * u, k);
      }
      for (let j = 0; j < FLOCK; j++) {
        const f = this.flock[i][j]; let k = reduced ? awake : ease((age - WAKE - f.at * 700) / 400); if (k <= 0) continue;
        if (j >= 4 && time > 0) k *= 1 - ease((time - f.at * 300) / 260);                                                  // most of them have left for the crown, four stay with the player
        const m = this.mote(i, j, age, t), p = this.px(m.x, m.y), b = k * dim * (.6 + .4 * wave(f.w, f.p)); this.glow(tint.glow, p.x, p.y, 14 * z * u, .75 * b); this.glow(sp.core, p.x, p.y, 2.1 * z * u, b);
      }
    }

    // A part of the sign: the fireflies of one player fly up and settle on the leaves.
    drawPart(i, time, ft, t, wave, finale, away, age) {
      const s = this.scene, u = s.unit, reduced = s.reduced, sp = this.sprites, tint = this.tint[i], h = this.homes[i], star = this.starsPx[i], g = finale ? this.goldAt(i, ft) : {flare: 0, hold: 0}, flare = Math.max(g.flare, away.land >= 0 ? .8 * Math.pow(1 - clamp01(away.land / 1100), 2) : 0);
      this.ctx.globalCompositeOperation = 'lighter';
      const joined = reduced ? ease((time - 600) / 900) : ease((time - LIFT - SETTLE * .72) / 700);
      for (const [share, wide, near, body, hot] of [[1 - away.gold, tint.soft, tint.glow, tint.line, tint.hot], [away.gold, sp.soft.gold, sp.glow.gold, 'rgb(255,184,88)', 'rgb(255,238,196)']]) {
        if (share < .01) continue;
        if (joined > 0) { for (const run of this.runs[i]) { this.line(run, 7 * u, body, .2 * joined * share); this.line(run, 2 * u, hot, .62 * joined * share); } this.glow(wide, star.x, star.y, 100 * u, .32 * joined * share); }
        this.perch[i].forEach((b, j) => {
          const q = reduced ? ease((time - 600) / 900) : clamp01((time - b.at * LIFT) / SETTLE); if (q <= 0) return;
          let x, y; const down = reduced ? 1 : q, drift = reduced ? 0 : 1.1 * Math.sin(t / b.w + b.p);
          if (down >= 1) { x = star.x; y = star.y; const p = this.px(b.x + drift, b.y + drift * .7); x = p.x; y = p.y; }
          else { const m = this.mote(i, j % FLOCK, age, t), e = easeInOut(q), bow = Math.sin(Math.PI * e); const p = this.px(mix(m.x, b.x, e) + bow * b.bow * .5 + 8 * Math.sin(t / 210 + b.p) * bow, mix(m.y, b.y, e) - bow * Math.abs(b.bow) * .3 + 6 * Math.cos(t / 170 + b.p) * bow); x = p.x; y = p.y; }
          const k = share * Math.min(1, q * 5) * (.72 + .28 * wave(b.w, b.p)), r = b.s * (1 + .35 * (1 - down)); this.glow(wide, x, y, 50 * u, .065 * k); this.glow(near, x, y, 15.5 * r * u, k); this.glow(sp.core, x, y, 2.5 * r * u, k);
        });
      }
      if (flare > 0) { this.glow(sp.glow.gold, star.x, star.y, (60 + 110 * flare) * u, flare); if (!reduced) this.glow(sp.spikeGold, star.x, star.y, (70 + 140 * flare) * u, flare * .8); }
    }

    destroy() { const t = this.scene.title.style; t.top = ''; t.textShadow = ''; }
  }

  Scene.registerIntro('forest', {name: 'Светящийся лес', label: 'Светлячки участников', create: scene => new ForestIntro(scene)});
})();
