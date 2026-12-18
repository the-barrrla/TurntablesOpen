/* Intro «Логово дракона»: mountains in the mist, a huge low moon, and on the highest rock a dragon sleeps — it breathes,
   smoke goes up from its nostrils. An arrival: a torch of the player's colour comes along the cliff and stops at the
   edge. With the last torch the dragon wakes up: it raises its head and breathes fire along the edge of the moon. The
   moon goes dark inside a ring of fire, and the campaign sign burns there. The finale: the torches go over to the sign
   one by one, it turns gold, the dragon spreads its wings. Silhouettes, haze and light only: no painted stone. */
(function () {
  'use strict';
  const Scene = window.RitualScene, Geo = window.RitualGeo, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng, beat} = kit;
  const T = Scene.timing, F = Scene.beats;
  const MOON = {x: 0, y: -116, r: 246}, SCALE = .69;                           // the sign burns inside the moon
  const DRAGON = {x: -4, y: 204, s: 1.31};
  const WALK = 1050, LIT_AT = 1150;                                            // ms of an arrival: the torch comes, it is raised
  const UP_AT = 120, FIRE_AT = 560, ROUND_AT = 700, ROUND = 620, SHOW_AT = 1250, DRAW = 1300;       // ms on the clock of the sign
  const onMoon = p => ({x: MOON.x + p.x * SCALE, y: MOON.y + (p.y + 2) * SCALE});

  // The dragon looks to the right, its origin is on the rock under the breast. A spine is [x, y, half-width] from the tail to the skull.
  const POSES = {
    sleep: {spine: [[-242, 108, 1.2], [-252, 70, 4], [-230, 30, 8], [-178, 0, 15], [-114, -26, 33], [-54, -41, 43], [4, -38, 41], [62, -27, 25], [110, -15, 17], [146, -11, 13]], tilt: .1,
      wing: [[6, -58], [-18, -106], [-168, -42], [-156, -24], [-134, -12], [-106, -8], [-76, -18]], far: [[14, -58], [-6, -100], [-150, -44], [-140, -28], [-120, -16], [-96, -12], [-66, -20]],
      fore: [[14, -26, 18], [10, -12, 12], [40, -6, 8], [64, -4, 6], [78, -2, 3]], fore2: [[24, -24, 16], [30, -12, 11], [58, -7, 8], [84, -4, 6], [98, -2, 3]], hind: [[-112, -24, 30], [-84, -16, 20], [-92, -6, 8], [-66, -4, 6], [-50, -2, 3]]},
    wake: {spine: [[-292, 92, 1.2], [-272, 66, 4], [-236, 24, 8], [-178, -4, 15], [-116, -36, 32], [-58, -61, 36], [-2, -80, 37], [50, -106, 24], [104, -138, 15.5], [160, -150, 12]], tilt: -.2,
      wing: [[-2, -98], [-58, -166], [-224, -132], [-222, -90], [-194, -54], [-150, -28], [-86, -44]], far: [[8, -96], [-14, -160], [-164, -146], [-172, -108], [-152, -72], [-118, -46], [-72, -46]],
      fore: [[4, -64, 21], [-8, -36, 12], [10, -12, 7.5], [20, -4, 6.5], [36, -2, 3]], fore2: [[20, -66, 20], [22, -36, 11], [40, -12, 7.5], [52, -4, 6.5], [68, -2, 3]], hind: [[-112, -32, 31], [-80, -24, 19], [-98, -10, 8], [-78, -4, 6.5], [-58, -2, 3]]},
    wide: {spine: [[-316, 34, 1.2], [-284, 40, 4], [-238, 20, 8], [-178, -8, 15], [-116, -40, 32], [-58, -68, 36], [0, -92, 37], [50, -122, 24], [98, -164, 15.5], [152, -184, 12]], tilt: -.3,
      wing: [[0, -110], [-74, -236], [-244, -336], [-326, -240], [-330, -152], [-258, -82], [-88, -46]], far: [[14, -108], [108, -226], [282, -300], [340, -210], [318, -132], [236, -84], [30, -60]],
      fore: [[6, -74, 21], [-8, -40, 12], [10, -12, 7.5], [20, -4, 6.5], [36, -2, 3]], fore2: [[24, -78, 20], [32, -44, 11], [48, -14, 7.5], [60, -4, 6.5], [76, -2, 3]], hind: [[-112, -34, 31], [-80, -26, 19], [-98, -10, 8], [-78, -4, 6.5], [-58, -2, 3]]}
  };
  const FIRE = -1.16;                                                          // the head while it breathes fire
  const lerp = (a, b, k) => a.map((p, i) => p.map((v, j) => mix(v, b[i][j], k)));
  const blend = (a, b, k) => k <= 0 ? a : k >= 1 ? b : Object.fromEntries(Object.keys(a).map(m => [m, m === 'tilt' ? mix(a.tilt, b.tilt, k) : lerp(a[m], b[m], k)]));

  class DragonIntro extends kit.IntroBase {
    constructor(scene) {
      super(scene);
      const s = scene, n = s.players.length, rand = rng(4211 + n * 5);
      this.signLead = SHOW_AT; this.partings = true;
      this.stars = s.geo.pts.map(p => onMoon({x: p.sx, y: p.sy}));
      this.inked = Geo.fragments(s.geo, onMoon, 5);
      this.tint = s.players.map((_, i) => { const c = HUES[i % HUES.length], rgb = m => `rgb(${c.map(v => Math.round(mix(v, 255, m))).join(',')})`; return {c, glow: kit.glowSprite(c), soft: kit.softSprite(c), line: rgb(.2), hot: rgb(.72)}; });
      const rows = [Math.ceil(n / 2), Math.floor(n / 2)];
      this.heroes = s.players.map((_, i) => { const right = i % 2, many = rows[right], row = Math.floor(i / 2), q = many > 1 ? row / (many - 1) : .5, side = right ? 1 : -1; return {side, x: side * mix(386, 540, q), y: mix(316, 118, q) + (right ? 8 : 0), look: i % 4, p: rand() * TAU}; });
      this.sky = Array.from({length: 170}, () => ({x: (rand() * 2 - 1) * 1300, y: -1100 + Math.pow(rand(), .7) * 1160, s: rand() < .14 ? 1.5 : .5 + rand() * .5, p: rand() * TAU, v: 700 + rand() * 2300}));
      this.haze = [{x: -520, y: -220, r: 620, c: 'violet', a: .2, v: 12000}, {x: 560, y: -160, r: 620, c: 'red', a: .13, v: 14000}, {x: 0, y: 140, r: 760, c: 'ember', a: .2, v: 9000}].map(h => ({...h, p: rand() * TAU}));
      const bank = (many, y, dy, h, a, v) => Array.from({length: many}, (_, k) => ({x: rand() * 2600, y: y + (rand() - .5) * dy, w: 460 + rand() * 500, h: h * (.7 + rand() * .6), v: (k % 2 ? 1 : -1) * (v + rand() * v), a: a * (.7 + rand() * .6), p: rand() * TAU}));
      this.clouds = bank(6, -60, 260, 46, .5, 10); this.deep = bank(8, 170, 90, 90, .62, 9); this.low = bank(7, 300, 90, 90, .7, 8); this.near = bank(5, 410, 60, 70, .5, 12);
      this.pale = kit.mistSprite([176, 112, 108], 12); this.dusk = kit.mistSprite([104, 58, 78], 7); this.grey = kit.softSprite([190, 158, 164]);
      this.embers = Array.from({length: 34}, () => ({x: (rand() * 2 - 1) * 620, p: rand(), v: .03 + rand() * .05, w: rand() * TAU, s: .5 + rand() * .8}));
      this.ring = Array.from({length: 58}, () => ({a: rand() * TAU, p: rand() * TAU, v: 130 + rand() * 260, s: .7 + rand() * .7}));
    }

    place(p) { const m = onMoon(p); return this.px(m.x, m.y); }
    focus() { return this.place(this.scene.geo.focus); }
    lights() { return this.stars.map(p => this.px(p.x, p.y)); }

    layout() {
      const s = this.scene;
      this.starsPx = this.stars.map(p => this.px(p.x, p.y));
      this.runs = this.inked.map((list, i) => list.map(run => { const pts = run.map(p => this.px(p.x, p.y)); return {pts, from: Geo.nearest(pts, this.starsPx[i].x, this.starsPx[i].y)}; }));
      this.anchors = this.heroes.map(h => ({...this.px(h.x + h.side * 62, h.y - 22), ux: h.side, uy: 0}));
      s.title.style.top = 'calc(50% + var(--ru) * 388px)';
      s.title.style.textShadow = '0 0 calc(var(--ru) * 6px) rgba(10,5,8,.95), 0 0 calc(var(--ru) * 20px) rgba(10,5,8,.9)';
      this.back = this.paintRanges(); this.rock = this.paintRock();
    }

    // Three ranges of mountains, the farther the paler; they melt into the mist at the foot.
    paintRanges() {
      const {canvas: sheet, ctx} = this.sheet(), foot = this.px(0, 330).y;
      for (const [base, high, tone, seed, step] of [[60, 150, [86, 44, 60], 3, 130], [130, 150, [54, 27, 42], 9, 170], [226, 170, [29, 14, 25], 21, 210]]) {
        const rand = rng(seed * 97), peaks = Array.from({length: 24}, () => rand()), ridge = x => { let y = 0, a = 1, f = 1; for (let k = 0; k < 4; k++) { const q = (x + 2000) / step * f + seed * k, i = Math.floor(q), e = q - i, p = j => peaks[((j % 24) + 24) % 24]; y += a * mix(p(i), p(i + 1), k ? e : e * e * (3 - 2 * e)); a *= .42; f *= 2.3; } return y / 1.65; };
        const g = ctx.createLinearGradient(0, this.px(0, base - high).y, 0, foot), c = a => `rgba(${tone.join(',')},${a})`; g.addColorStop(0, c(1)); g.addColorStop(.6, c(.9)); g.addColorStop(1, c(.5)); ctx.fillStyle = g; ctx.beginPath(); ctx.moveTo(this.px(-1700, 0).x, this.px(0, 4000).y);
        for (let x = -1700; x <= 1700; x += 7) { const p = this.px(x, base + 20 - high * ridge(x) * (.55 + .5 * clamp01((Math.abs(x) - 120) / 500))); ctx.lineTo(p.x, p.y); } ctx.lineTo(this.px(1700, 0).x, this.px(0, 4000).y); ctx.closePath(); ctx.fill();
      }
      return sheet;
    }

    // The rock of the dragon and the two cliffs with the ledges where the party stands.
    paintRock() {
      const {canvas: sheet, ctx} = this.sheet(), u = this.scene.unit, o = this.px(0, 0); ctx.translate(o.x, o.y); ctx.scale(u, u); ctx.lineJoin = 'round';
      const rough = (pts, seed, size) => { const rand = rng(seed), out = [pts[0]]; for (let k = 1; k < pts.length; k++) { const a = pts[k - 1], b = pts[k], long = Math.hypot(b[0] - a[0], b[1] - a[1]), many = a[2] ? 1 : Math.max(1, Math.round(long / 17)); for (let j = 1; j <= many; j++) { const q = j / many, e = j < many ? size : 0; out.push([mix(a[0], b[0], q) + (rand() - .5) * e, mix(a[1], b[1], q) + (rand() - .5) * e]); } } return out; };
      const mass = (edge, top) => {
        const path = () => { ctx.beginPath(); edge.forEach((p, k) => k ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])); };
        path(); ctx.lineTo(edge[edge.length - 1][0], 4000); ctx.lineTo(edge[0][0], 4000); ctx.closePath(); const g = ctx.createLinearGradient(0, top, 0, 450); g.addColorStop(0, '#10070d'); g.addColorStop(1, '#070308'); ctx.fillStyle = g; ctx.fill();
        const rim = ctx.createLinearGradient(0, top, 0, 420); rim.addColorStop(0, 'rgba(255,196,150,.6)'); rim.addColorStop(1, 'rgba(255,170,130,0)'); ctx.strokeStyle = rim; ctx.lineWidth = 1.2; path(); ctx.stroke();
      };
      mass(rough([[-420, 470], [-372, 372], [-330, 318], [-282, 236], [-212, 214], [-150, 202], [-40, 206], [90, 203], [216, 205], [258, 213], [280, 262], [304, 330], [336, 392], [392, 480]], 5, 9), 200);
      for (const side of [-1, 1]) {
        const steps = this.heroes.filter(h => h.side === side).sort((a, b) => b.y - a.y), edge = [[side * 296, 480]]; let last = {x: 330, y: 400};
        for (const h of steps) { const x = Math.abs(h.x); edge.push([side * mix(last.x, x - 34, .86), mix(last.y, h.y, .4)], [side * (x - 34), h.y + 3, 1], [side * (x + 30), h.y + 1]); last = {x: x + 30, y: h.y}; }
        edge.push([side * (last.x + 46), last.y - 62], [side * (last.x + 120), last.y - 104], [side * (last.x + 170), last.y - 172], [side * 1000, last.y - 250], [side * 1700, last.y - 330]); mass(rough(edge, 31 + side, 10), steps.length ? steps[steps.length - 1].y - 150 : 100);
      }
      return sheet;
    }

    // ---- The ceremony -------------------------------------------------------------------------------------
    arrive(i, t) {
      const s = this.scene;
      for (let k = 0; k < 4; k++) s.cue(t + 60 + k * 250, () => s.play(v => v.noise(v.ctx.currentTime, .09, .02, 'lowpass', 340, 160, .7)), true);      // steps on the stones
      s.cue(t + LIT_AT, () => s.play(v => { const now = v.ctx.currentTime; v.duckMusic(); v.noise(now, .7, .036, 'bandpass', 500, 1400, .6, .9); v.tlink(i, .75, .12); v.boom(.05, .06); }));
      this.signCue(i, SHOW_AT, () => s.play(v => { const now = v.ctx.currentTime; v.noise(now, 1, .024, 'bandpass', 360, 1200, .7, .9); v.ping(392 * Math.pow(1.122, i % 5), now + .1, .03, 1.9, .9); }));
      if (i === s.players.length - 1) this.signCue(i, 60 - i * T.signStagger, () => s.play(v => { const now = v.ctx.currentTime; v.boom(0, .16); v.pad([55, 82.4, 110], 0, .9, 1.2, 1.8, .05); v.noise(now + .5, 1.1, .07, 'bandpass', 300, 1500, .7, .7); v.boom(.62, .12); }));      // it wakes and breathes fire
    }

    startFinale(t) {
      const s = this.scene;
      s.cue(t + 4900, () => s.play(v => { for (let k = 0; k < 2; k++) v.noise(v.ctx.currentTime + k * .62, .6, .05, 'lowpass', 160, 620, .6); v.boom(.5, .14); }), true);               // the wings
    }

    draw(ft) {
      const s = this.scene, ctx = this.ctx, u = s.unit, t = s.time, reduced = s.reduced, finale = s.phase === 'finale', sp = this.sprites, W = s.width, H = s.height, n = s.players.length;
      const wave = (v, p) => reduced ? .5 : .5 + .5 * Math.sin(t / v + p), ages = s.players.map((_, i) => this.age(i)), times = s.players.map((_, i) => this.signAge(i)), away = s.players.map((_, i) => this.parting(i, ft)), gold = away.reduce((m, a) => m + a.gold, 0) / n;
      const woke = Math.max(...times), up = reduced ? ease(woke / 700) : easeInOut((woke - UP_AT) / 620), round = reduced ? (woke > 0 ? 1 : 0) : easeInOut((woke - ROUND_AT) / ROUND), dark = reduced ? ease(woke / 900) : ease((woke - ROUND_AT - 60) / 620), ringed = reduced ? dark : clamp01(round * 3), wide = finale ? reduced ? ease((ft - 4600) / 1200) : easeInOut((ft - 4500) / 1100) : 0;
      const full = img => { ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(img, 0, 0, W, H); }, m = this.px(MOON.x, MOON.y), R = MOON.r * u;

      // ---- The sky, the moon, the mountains
      const back = ctx.createLinearGradient(0, this.px(0, -450).y, 0, this.px(0, 260).y); back.addColorStop(0, '#080611'); back.addColorStop(.42, '#1b1024'); back.addColorStop(.78, '#3c1c2c'); back.addColorStop(1, '#5d2c34');
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.fillStyle = back; ctx.fillRect(0, 0, W, H); if (dark > 0) { ctx.globalAlpha = .5 * dark; ctx.fillStyle = '#06030a'; ctx.fillRect(0, 0, W, H); } ctx.globalCompositeOperation = 'lighter';
      for (const h of this.haze) { const p = this.px(h.x + (reduced ? 0 : 50 * Math.sin(t / h.v + h.p)), h.y + (reduced ? 0 : 24 * Math.cos(t / h.v * 1.3 + h.p))), r = h.r * u; ctx.globalAlpha = h.a * (1 - .4 * dark); ctx.drawImage(sp.soft[h.c], p.x - r, p.y - r * .7, r * 2, r * 1.4); }
      for (const d of this.sky) { const p = this.px(d.x, d.y); if (p.y < 0) continue; const k = (.3 + .7 * Math.pow(wave(d.v, d.p), 2)) * clamp01((Math.hypot(d.x - MOON.x, d.y - MOON.y) - MOON.r - 20) / 260) * (1 - .8 * clamp01((d.y + 160) / 200)) * (.75 + .25 * dark); if (k <= .02) continue; this.glow(sp.glow.white, p.x, p.y, 7.5 * d.s * u, .5 * k); this.glow(sp.core, p.x, p.y, 1.25 * d.s * u, k); }
      if (dark < 1) { this.glow(sp.soft.ember, m.x, m.y, R * 2.1, .5 * (1 - dark)); this.glow(sp.soft.warm, m.x, m.y, R * 1.6, .42 * (1 - dark)); }
      if (ringed > 0) { this.glow(sp.soft.red, m.x, m.y, R * 2.5, .5 * round); this.glow(sp.soft.ember, m.x, m.y, R * (1.9 + .06 * wave(900, 0)), .95 * round); this.glow(gold > .5 ? sp.soft.gold : sp.soft.ember, m.x, m.y, R * 1.5, .5 * round + .25 * gold); }
      ctx.globalCompositeOperation = 'source-over'; const disc = ctx.createRadialGradient(m.x - R * .25, m.y - R * .3, R * .1, m.x, m.y, R); disc.addColorStop(0, '#f6ddb6'); disc.addColorStop(.62, '#e2b285'); disc.addColorStop(1, '#b9785c'); ctx.globalAlpha = 1; ctx.fillStyle = disc; ctx.beginPath(); ctx.arc(m.x, m.y, R, 0, TAU); ctx.fill();
      ctx.save(); ctx.clip(); ctx.globalAlpha = .16; for (const [x, y, r] of [[-90, -60, 120], [70, 20, 130], [-40, 110, 110], [120, -120, 80]]) ctx.drawImage(sp.soft.violet, m.x + (x - r) * u, m.y + (y - r * .8) * u, r * 2 * u, r * 1.6 * u); ctx.restore();
      if (dark > 0) { const night = ctx.createRadialGradient(m.x, m.y, R * .2, m.x, m.y, R); night.addColorStop(0, '#090409'); night.addColorStop(.8, '#0d0509'); night.addColorStop(1, '#2a0e0c'); ctx.globalAlpha = dark; ctx.fillStyle = night; ctx.beginPath(); ctx.arc(m.x, m.y, R * 1.002, 0, TAU); ctx.fill(); ctx.globalAlpha = 1; }
      this.banks(this.clouds, .8 * (1 - .75 * dark), this.dusk);
      if (!reduced) this.drawBirds(t, 1 - dark);
      const mouth = this.mouth({...POSES.wake, tilt: FIRE}); if (ringed > 0) this.drawRing(m, R, Math.atan2(mouth.y - m.y, mouth.x - m.x), round, ringed, gold, t, wave);
      full(this.back); this.banks(this.deep, .86 * (1 - .4 * dark), this.pale);

      // ---- The rock, the dragon, the party
      ctx.globalCompositeOperation = 'source-over'; const speak = reduced ? 0 : Math.max(ease((woke - FIRE_AT + 160) / 200) * (1 - ease((woke - FIRE_AT - 620) / 260)), .75 * wide * (1 - ease((ft - 6300) / 500))); this.drawDragon(up, wide, t, wave, speak, dark); full(this.rock);
      if (!reduced && woke > FIRE_AT && woke < FIRE_AT + 1000) this.drawFire(mouth, woke - FIRE_AT, t);
      if (!reduced) this.drawSmoke(t, 1 - up);
      ctx.globalCompositeOperation = 'source-over'; this.banks(this.low, .8 * (1 - .4 * dark), this.dusk);
      if (dark > 0 && !reduced) { ctx.globalCompositeOperation = 'lighter'; for (const e of this.embers) { const q = (e.p + t / 1000 * e.v) % 1, p = this.px(e.x + 30 * Math.sin(t / 1300 + e.w), 260 - 620 * q), k = dark * Math.sin(Math.PI * q) * (.5 + .5 * wave(300, e.w)); this.glow(sp.glow.ember, p.x, p.y, 9 * e.s * u, .9 * k); this.glow(sp.glow.gold, p.x, p.y, 3.4 * e.s * u, .9 * k); } }
      for (let i = 0; i < n; i++) if (times[i] > SHOW_AT) this.drawPart(i, times[i] - SHOW_AT, ft, wave, finale, away[i]);
      for (let i = 0; i < n; i++) if (ages[i] >= 0) this.drawHero(i, ages[i], t, wave, away[i].left);
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; this.banks(this.near, .75 * (1 - .4 * dark), this.dusk);
      for (let i = 0; i < n; i++) this.spark(this.torch(i), this.starsPx[i], away[i].fly, this.tint[i], 60);
      if (finale) this.goldSign(ft, p => this.place(p), SCALE);
      for (let i = 0; i < n; i++) this.label(i, this.anchors[i], this.torch(i), ft);
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // The ring of fire: it starts where the flame touches the moon and closes on the other side.
    drawRing(m, R, from, round, level, gold, t, wave) {
      const ctx = this.ctx, u = this.scene.unit, sp = this.sprites, half = Math.PI * round; ctx.globalCompositeOperation = 'lighter'; ctx.lineCap = 'round';
      for (const [w, color, a] of [[15, '255,96,40', .2], [7, gold > .5 ? '255,176,84' : '255,122,52', .5], [2.6, '255,222,168', .95]]) { ctx.globalAlpha = a * level; ctx.strokeStyle = `rgb(${color})`; ctx.lineWidth = w * u; ctx.beginPath(); ctx.arc(m.x, m.y, R, from - half, from + half); ctx.stroke(); }
      for (const f of this.ring) { let d = Math.abs(((f.a - from) % TAU + TAU + Math.PI) % TAU - Math.PI); if (d > half) continue; const k = level * (.25 + .75 * wave(f.v * 2.4, f.p)), out = R + (1 + 5 * wave(f.v * 3.1, f.p * 2)) * u; this.glow(sp.glow.ember, m.x + Math.cos(f.a) * out, m.y + Math.sin(f.a) * out, (34 + 34 * f.s) * u, .3 * k); if (gold > 0) this.glow(sp.glow.gold, m.x + Math.cos(f.a) * out, m.y + Math.sin(f.a) * out, 44 * u, .26 * k * gold); }
      if (round < 1) for (const k of [-1, 1]) { const x = m.x + Math.cos(from + k * half) * R, y = m.y + Math.sin(from + k * half) * R; this.glow(sp.soft.ember, x, y, 110 * u, .8); this.glow(sp.glow.gold, x, y, 46 * u, 1); this.glow(sp.core, x, y, 7 * u, 1); }
    }

    // ---- The dragon ---------------------------------------------------------------------------------------
    headAt(pose) { const a = pose.spine[9]; return {x: a[0], y: a[1], tilt: pose.tilt}; }
    mouth(pose) { const h = this.headAt(pose), c = Math.cos(h.tilt), s = Math.sin(h.tilt), lx = 60, ly = 5; return this.px(DRAGON.x + (h.x + lx * c - ly * s) * DRAGON.s, DRAGON.y + (h.y + lx * s + ly * c) * DRAGON.s); }

    drawDragon(up, wide, t, wave, speak, dark) {
      const ctx = this.ctx, u = this.scene.unit, reduced = this.scene.reduced, o = this.px(DRAGON.x, DRAGON.y), k = DRAGON.s * u; let pose = wide > 0 ? blend(POSES.wake, POSES.wide, wide) : blend(POSES.sleep, POSES.wake, up);
      const breath = reduced ? 0 : Math.sin(t / 1250) * (1 - .6 * up), flap = reduced ? 0 : wide * Math.sin(t / 330) * 14;
      pose = {...pose, jaw: .02 + .5 * speak, tilt: pose.tilt + (FIRE - POSES.wake.tilt) * speak * (wide > 0 ? .5 : 1), spine: pose.spine.map(([x, y, r], i) => i < 4 ? [x + (reduced ? 0 : (4 - i) * 1.5 * Math.sin(t / 1700 - i * .7)), y + (reduced ? 0 : (4 - i) * 1.1 * Math.cos(t / 2100 - i * .6)), r] : i < 7 ? [x, y - 1.2 * breath, r * (1 + .032 * breath)] : [x, y - .5 * breath * (10 - i) / 3, r]), wing: pose.wing.map(([x, y], i) => [x - (i && i < 6 ? .2 * flap : 0), y - 2.4 * breath * (i < 2 ? 1 : .4) + (i > 0 && i < 6 ? flap * (i === 1 ? .4 : 1) : 0)]), far: pose.far.map(([x, y], i) => [x, y - 2 * breath * (i < 2 ? 1 : .4) + (i > 0 && i < 6 ? flap * (i === 1 ? .4 : 1) : 0)])};
      const rim = dark > .5 ? 'rgba(255,150,84,.75)' : 'rgba(255,206,160,.75)', ink = '#080408';
      ctx.save(); ctx.translate(o.x, o.y); ctx.scale(k, k); ctx.lineJoin = 'round'; ctx.lineCap = 'round'; ctx.globalAlpha = 1;
      this.wing(pose.far, '#1b0c12', 'rgba(255,170,120,.4)', wide); this.body(pose, rim, 0, -1.1); this.body(pose, ink, 0, 0); this.wing(pose.wing, ink, rim, 1);
      // the eye
      const h = this.headAt(pose); ctx.translate(h.x, h.y); ctx.rotate(h.tilt); if (up < .5) { ctx.strokeStyle = 'rgba(255,206,160,.55)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(13, -4.5); ctx.quadraticCurveTo(17, -2.6, 21, -4); ctx.stroke(); }
      ctx.restore(); if (up > .05) { const c = Math.cos(h.tilt), s = Math.sin(h.tilt), p = this.px(DRAGON.x + (h.x + 17 * c + 5 * s) * DRAGON.s, DRAGON.y + (h.y + 17 * s - 5 * c) * DRAGON.s), a = ease(up * 2); ctx.globalCompositeOperation = 'lighter'; this.glow(this.sprites.glow.gold, p.x, p.y, 17 * u, a); this.glow(this.sprites.core, p.x, p.y, 3 * u, a); ctx.globalCompositeOperation = 'source-over'; }
      ctx.globalAlpha = 1;
    }

    // The two edges of a smooth shape around a spine of [x, y, half-width].
    outline(key, many) {
      const pts = []; for (let k = 0; k < key.length - 1; k++) { const a = key[Math.max(0, k - 1)], b = key[k], c = key[k + 1], d = key[Math.min(key.length - 1, k + 2)]; for (let j = 0; j < many; j++) { const q = j / many, f = m => .5 * (2 * b[m] + (c[m] - a[m]) * q + (2 * a[m] - 5 * b[m] + 4 * c[m] - d[m]) * q * q + (3 * b[m] - a[m] - 3 * c[m] + d[m]) * q * q * q); pts.push({x: f(0), y: f(1), r: Math.max(.6, f(2))}); } }
      const e = key[key.length - 1]; pts.push({x: e[0], y: e[1], r: e[2]});
      return pts.map((p, i) => { const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)], l = Math.hypot(b.x - a.x, b.y - a.y) || 1, tx = (b.x - a.x) / l, ty = (b.y - a.y) / l; return {ax: p.x + ty * p.r, ay: p.y - tx * p.r, bx: p.x - ty * p.r, by: p.y + tx * p.r, tx, ty, r: p.r}; });
    }
    solid(edge) { const ctx = this.ctx; ctx.beginPath(); edge.forEach((p, i) => i ? ctx.lineTo(p.ax, p.ay) : ctx.moveTo(p.ax, p.ay)); for (let i = edge.length - 1; i >= 0; i--) ctx.lineTo(edge[i].bx, edge[i].by); ctx.closePath(); ctx.fill(); }

    // Tail, trunk and neck are one smooth shape around the spine; then the crest, the legs and the head.
    body(pose, color, dx, dy) {
      const ctx = this.ctx, edge = this.outline(pose.spine, 9); ctx.save(); ctx.translate(dx, dy); ctx.fillStyle = ctx.strokeStyle = color; this.solid(edge);
      ctx.beginPath(); for (let i = 14; i < edge.length - 4; i += 3) { if (i > 40 && i < 56) continue; const p = edge[i], q = edge[i + 2], h = 4 + p.r * .2; ctx.moveTo(p.ax, p.ay + .5); ctx.lineTo((p.ax + q.ax) / 2 + p.ty * h - p.tx * h * .8, (p.ay + q.ay) / 2 - p.tx * h - p.ty * h * .8); ctx.lineTo(q.ax, q.ay + .5); } ctx.fill();      // the crest
      const t = edge[0]; ctx.beginPath(); ctx.moveTo(t.ax + t.tx * 9, t.ay + t.ty * 9); ctx.lineTo(t.ax - t.tx * 3 + t.ty * 8, t.ay - t.ty * 3 - t.tx * 8); ctx.lineTo(t.ax - t.tx * 16, t.ay - t.ty * 16); ctx.lineTo(t.ax - t.tx * 3 - t.ty * 8, t.ay - t.ty * 3 + t.tx * 8); ctx.closePath(); ctx.fill();      // the tip of the tail
for (const limb of [pose.fore2, pose.fore, pose.hind]) this.solid(this.outline(limb, 6));      // the legs
      // the head: two horns, the skull, the jaw with a beard of spikes
      const h = this.headAt(pose); ctx.translate(h.x, h.y); ctx.rotate(h.tilt);
      ctx.beginPath(); ctx.moveTo(10, -11); ctx.quadraticCurveTo(-12, -17, -24, -30); ctx.quadraticCurveTo(-34, -37, -50, -37); ctx.quadraticCurveTo(-40, -25, -28, -17); ctx.quadraticCurveTo(-14, -7, 0, -3); ctx.closePath(); ctx.fill(); ctx.beginPath(); ctx.moveTo(0, -5); ctx.quadraticCurveTo(-18, -8, -38, -15); ctx.quadraticCurveTo(-24, -2, -4, 3); ctx.closePath(); ctx.fill();
      ctx.beginPath(); ctx.moveTo(-12, -11); ctx.quadraticCurveTo(2, -16, 14, -14); ctx.quadraticCurveTo(20, -13, 26, -9); ctx.quadraticCurveTo(38, -6, 48, -8); ctx.quadraticCurveTo(57, -10, 61, -3); ctx.quadraticCurveTo(62, 2, 57, 3); ctx.lineTo(54, 6); ctx.lineTo(51, 3); ctx.quadraticCurveTo(34, 5, 22, 4); ctx.quadraticCurveTo(6, 12, -12, 12); ctx.closePath(); ctx.fill();
      ctx.save(); ctx.translate(6, 5); ctx.rotate(pose.jaw); ctx.beginPath(); ctx.moveTo(-12, 0); ctx.quadraticCurveTo(12, 2, 30, 0); ctx.quadraticCurveTo(42, 0, 49, -1); ctx.quadraticCurveTo(50, 4, 43, 6); ctx.lineTo(37, 6.5); ctx.lineTo(33, 13); ctx.lineTo(29, 7); ctx.lineTo(22, 8); ctx.lineTo(16, 15); ctx.lineTo(13, 8); ctx.lineTo(4, 8); ctx.lineTo(-8, 17); ctx.lineTo(-10, 6); ctx.closePath(); ctx.fill(); ctx.restore(); ctx.restore();
    }

    // A wing: shoulder, wrist, four fingers, the place where the skin meets the body.
    wing(p, color, rim, level) {
      if (level <= .02) return; const ctx = this.ctx, [s, w, a, b, c, d, e] = p, pull = (m, n, k = .24) => [mix((m[0] + n[0]) / 2, w[0], k), mix((m[1] + n[1]) / 2, w[1], k)];
      const shape = () => { ctx.beginPath(); ctx.moveTo(...s); ctx.quadraticCurveTo(mix(s[0], w[0], .5) - 9, mix(s[1], w[1], .5) + 6, ...w); ctx.quadraticCurveTo(mix(w[0], a[0], .45), mix(w[1], a[1], .45) - Math.hypot(a[0] - w[0], a[1] - w[1]) * .09, ...a); for (const [m, n] of [[a, b], [b, c], [c, d], [d, e]]) ctx.quadraticCurveTo(...pull(m, n), ...n); ctx.closePath(); };
      ctx.globalAlpha = level; ctx.save(); ctx.translate(0, -1.1); ctx.fillStyle = rim; shape(); ctx.fill(); ctx.restore(); ctx.fillStyle = color; shape(); ctx.fill();
      for (const [c, y] of [[rim, -1.1], [color, 0]]) { ctx.fillStyle = c; ctx.beginPath(); ctx.moveTo(w[0] - 5, w[1] + 2 + y); ctx.quadraticCurveTo(w[0] + 1, w[1] - 4 + y, w[0] + 9, w[1] - 11 + y); ctx.quadraticCurveTo(w[0] + 6, w[1] + y, w[0] + 2, w[1] + 5 + y); ctx.closePath(); ctx.fill(); }
      ctx.strokeStyle = rim; ctx.lineWidth = .9; ctx.globalAlpha = .3 * level; for (const f of [b, c, d]) { ctx.beginPath(); ctx.moveTo(...w); ctx.quadraticCurveTo(mix(w[0], f[0], .5) - 4, mix(w[1], f[1], .5) - 5, ...f); ctx.stroke(); } ctx.beginPath(); ctx.moveTo(...s); ctx.quadraticCurveTo(mix(s[0], w[0], .5) - 9, mix(s[1], w[1], .5) + 6, ...w); ctx.stroke(); ctx.globalAlpha = 1;
    }

    // Birds far away: now and then a flock crosses the moon.
    drawBirds(t, level) {
      const b = beat(t, 10500, 23); if (level <= .02 || b.ms < 0 || b.ms > 8200) return; const ctx = this.ctx, u = this.scene.unit, dir = b.rand() < .5 ? -1 : 1, y0 = -230 + b.rand() * 150, many = 5 + Math.floor(b.rand() * 4); ctx.strokeStyle = '#2a1220'; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      for (let j = 0; j < many; j++) { const q = (b.ms - Math.abs(j - 2) * 210) / 7600; if (q <= 0 || q >= 1) continue; const p = this.px(dir * mix(-430, 430, q) + (j % 3) * 5, y0 - 50 * q + (j - 2) * 15 + 5 * Math.sin(t / 700 + j * 2)), k = (7.5 - .5 * j) * u, f = Math.sin(t / 130 + j * 1.7); ctx.globalAlpha = .85 * level * Math.min(1, Math.sin(Math.PI * q) * 3.2); ctx.lineWidth = 1.7 * u; ctx.beginPath(); ctx.moveTo(p.x - k, p.y - k * .55 * f); ctx.quadraticCurveTo(p.x - k * .45, p.y - k * (.35 + .3 * f), p.x, p.y); ctx.quadraticCurveTo(p.x + k * .45, p.y - k * (.35 + .3 * f), p.x + k, p.y - k * .55 * f); ctx.stroke(); } ctx.globalAlpha = 1;
    }

    // Smoke from the nostrils of the sleeping dragon.
    drawSmoke(t, level) {
      if (level <= .02) return; const ctx = this.ctx, u = this.scene.unit, o = {x: DRAGON.x + (146 + 60) * DRAGON.s, y: DRAGON.y - 16 * DRAGON.s}; ctx.globalCompositeOperation = 'source-over';
      for (let j = 0; j < 7; j++) { const q = (t / 6200 + j / 7) % 1, p = this.px(o.x + 16 * q + 46 * q * q + 12 * Math.sin(q * 6 + t / 2400), o.y - 190 * q), r = (9 + 60 * q) * u; ctx.globalAlpha = .42 * level * Math.sin(Math.PI * Math.pow(q, .6)) * (.75 + .25 * Math.sin(j * 2.4)); ctx.drawImage(this.grey, p.x - r, p.y - r * .7, r * 2, r * 1.4); } ctx.globalAlpha = 1;
    }

    // The breath of fire: it goes up along the edge of the moon.
    drawFire(mouth, ms, t) {
      const u = this.scene.unit, sp = this.sprites, grow = easeOut(ms / 220), gone = ease((ms - 560) / 420), a = FIRE - .2, long = 200 * u; this.ctx.globalCompositeOperation = 'lighter';
      for (let k = 0; k < 22; k++) { const q = k / 21; if (q > grow) break; const x = mouth.x + Math.cos(a - .34 * q) * long * q + Math.sin(t / 60 + k * 1.9) * 9 * q * u, y = mouth.y + Math.sin(a - .34 * q) * long * q + Math.cos(t / 70 + k * 2.3) * 7 * q * u, v = (1 - gone) * (1 - .5 * q) * clamp01((q - gone * .9) * 6 + (gone > 0 ? 0 : 1)); this.glow(sp.soft.ember, x, y, (32 + 62 * q) * u, .2 * v); this.glow(sp.glow.ember, x, y, (18 + 38 * q) * u, .42 * v); this.glow(sp.glow.gold, x, y, (9 + 15 * q) * u, .3 * v * (1 - q * .7)); if (q < .5) this.glow(sp.core, x, y, 4 * u, .5 * v * (1 - 2 * q)); }
      this.glow(sp.soft.ember, mouth.x, mouth.y, 130 * u, .34 * (1 - gone));
    }

    // ---- The party ----------------------------------------------------------------------------------------
    torch(i) { const h = this.heroes[i]; return this.px(h.x - h.side * 17, h.y - 52); }

    drawHero(i, age, t, wave, left) {
      const ctx = this.ctx, s = this.scene, u = s.unit, reduced = s.reduced, sp = this.sprites, h = this.heroes[i], tint = this.tint[i], q = reduced ? 1 : easeInOut(age / WALK), shown = reduced ? ease(age / 600) : ease(age / 300), step = reduced ? 0 : Math.abs(Math.sin(age / 120)) * 2.4 * (1 - q), raise = reduced ? 1 : ease((age - WALK + 160) / 260), flash = reduced || age < LIT_AT ? 0 : Math.pow(1 - clamp01((age - LIT_AT) / T.settle), 2), dim = 1 - .92 * left, p = this.px(h.x + h.side * 128 * (1 - q), h.y - 26 * (1 - q) * (1 - q) - step);
      const hand = {x: p.x - h.side * 17 * u, y: p.y - mix(34, 52, raise) * u}, light = shown * dim * (.86 + .14 * wave(190, h.p) * wave(310, h.p * 2)) * mix(.55, 1, raise);
      ctx.globalCompositeOperation = 'lighter'; this.glow(tint.soft, hand.x, hand.y, (84 + 110 * flash) * u, .56 * light + .4 * flash); ctx.globalAlpha = .5 * light; ctx.drawImage(tint.soft, p.x - 62 * u, p.y - 9 * u, 124 * u, 22 * u);
      ctx.save(); ctx.globalCompositeOperation = 'source-over'; ctx.translate(p.x, p.y); ctx.scale(-h.side * u, u); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      for (const [dx, dy, color, a] of [[.9, -1.1, tint.line, .7 * light], [0, 0, '#060306', shown]]) {
        ctx.globalAlpha = a; ctx.fillStyle = ctx.strokeStyle = color; ctx.save(); ctx.translate(dx, dy); ctx.beginPath(); ctx.moveTo(-13, 2); ctx.quadraticCurveTo(-13, -20, -8, -34); ctx.quadraticCurveTo(0, -40, 8, -34); ctx.quadraticCurveTo(12, -18, 12, 2); ctx.closePath(); ctx.fill();
        if (h.look === 0) { ctx.beginPath(); ctx.moveTo(-8, -32); ctx.quadraticCurveTo(-10, -48, 1, -51); ctx.quadraticCurveTo(10, -46, 8, -32); ctx.closePath(); ctx.fill(); }                    // a hood
        else { ctx.beginPath(); ctx.arc(1, -42, 6.4, 0, TAU); ctx.fill(); if (h.look === 1) { ctx.beginPath(); ctx.moveTo(-13, -44); ctx.lineTo(-2, -48); ctx.lineTo(-3, -64); ctx.lineTo(7, -47); ctx.lineTo(15, -43); ctx.closePath(); ctx.fill(); } else if (h.look === 2) { ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(6, -10); ctx.lineTo(-14, -50); ctx.moveTo(-15, -40); ctx.lineTo(-5, -45); ctx.stroke(); } else { ctx.beginPath(); ctx.arc(-10, -20, 11, 0, TAU); ctx.fill(); } }
        ctx.lineWidth = 3.4; ctx.beginPath(); ctx.moveTo(4, -28); ctx.lineTo(16, -mix(22, 34, raise)); ctx.stroke(); ctx.lineWidth = 2.6; ctx.beginPath(); ctx.moveTo(15, -mix(10, 24, raise)); ctx.lineTo(17, -mix(32, 48, raise)); ctx.stroke(); ctx.restore();
      }
      ctx.restore(); this.flame(hand, (19 + 12 * flash) * u, tint, light, t, h.p); ctx.globalCompositeOperation = 'lighter'; this.glow(tint.glow, hand.x, hand.y - 5 * u, (25 + 26 * flash) * u, .9 * light); if (flash > 0) this.glow(sp.spike, hand.x, hand.y, 120 * flash * u, flash * .7); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    flame(p, h, tint, level, t, seed) {
      const ctx = this.ctx, reduced = this.scene.reduced; ctx.globalCompositeOperation = 'lighter';
      for (const [k, color, a] of [[1, tint.line, .8], [.58, tint.hot, .95]]) { const lean = reduced ? 0 : (Math.sin(t / 130 + seed) + Math.sin(t / 73 + seed * 2)) * .1 * h, high = h * k * (reduced ? 1 : .9 + .16 * Math.sin(t / 97 + seed * 3)), w = h * .3 * k; ctx.globalAlpha = a * level; ctx.fillStyle = color; ctx.beginPath(); ctx.moveTo(p.x, p.y + h * .12); ctx.bezierCurveTo(p.x - w * 1.5, p.y, p.x - w * .7, p.y - high * .5, p.x + lean, p.y - high); ctx.bezierCurveTo(p.x + w * .9, p.y - high * .45, p.x + w * 1.4, p.y, p.x, p.y + h * .12); ctx.fill(); }
    }

    // A part of the sign burns on the dark moon, from the player's star outwards.
    drawPart(i, time, ft, wave, finale, away) {
      const s = this.scene, u = s.unit, reduced = s.reduced, sp = this.sprites, tint = this.tint[i], q = reduced ? 1 : easeInOut(time / DRAW), on = reduced ? ease(time / 800) : ease(time / 300), g = finale ? this.goldAt(i, ft) : {flare: 0, hold: 0}, star = this.starsPx[i], level = on * (.9 + .1 * wave(1100, i * 2)), flare = Math.max(g.flare, away.land >= 0 ? .8 * Math.pow(1 - clamp01(away.land / 1100), 2) : 0);
      this.ctx.globalCompositeOperation = 'lighter';
      const part = this.runs[i].map(r => { const last = r.pts.length - 1, a = Math.round(mix(r.from, 0, q)), b = Math.round(mix(r.from, last, q)); return {pts: r.pts.slice(a, b + 1), ends: q < 1 ? [a > 0 ? r.pts[a] : null, b < last ? r.pts[b] : null] : []}; });
      for (const [share, wide, near, body, hot] of [[1 - away.gold, tint.soft, tint.glow, tint.line, tint.hot], [away.gold, sp.soft.gold, sp.glow.gold, 'rgb(255,184,88)', 'rgb(255,240,206)']]) {
        const k = level * share; if (k < .01) continue;
        for (const r of part) { for (let j = 0; j < r.pts.length; j += 2) { this.glow(near, r.pts[j].x, r.pts[j].y, 20 * u, .14 * k); if (j % 4 === 0) this.glow(wide, r.pts[j].x, r.pts[j].y, 60 * u, .05 * k); } this.line(r.pts, 6 * u, body, .55 * k); this.line(r.pts, 2.4 * u, hot, .95 * k); for (const e of r.ends) if (e) { this.glow(near, e.x, e.y, 26 * u, k); this.glow(sp.core, e.x, e.y, 3.4 * u, k); } }
        this.glow(wide, star.x, star.y, 90 * u, .34 * k); this.glow(near, star.x, star.y, 20 * u, .8 * k); this.glow(sp.core, star.x, star.y, 3 * u, k);
      }
      if (flare > 0) { this.glow(sp.glow.gold, star.x, star.y, (60 + 110 * flare) * u, flare); if (!reduced) this.glow(sp.spikeGold, star.x, star.y, (70 + 140 * flare) * u, flare * .8); }
    }

    destroy() { const t = this.scene.title.style; t.top = ''; t.textShadow = ''; }
  }

  Scene.registerIntro('dragon', {name: 'Логово дракона', label: 'Факелы участников', create: scene => new DragonIntro(scene)});
})();
