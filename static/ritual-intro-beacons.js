/* Intro «Сигнальные огни»: night over three ranges of mountains. On a peak for every player stands a watch
   tower with a brazier; in the sky the places of the campaign sign wait as dim points. The night lives before
   anyone has come: the northern lights stream over the ranges, stars fall, mist creeps through the valleys,
   a caravan goes by with its lanterns, a dragon crosses the sky, and on the dark towers the watch strikes
   sparks. An arrival: a flint
   is struck, the fire takes, a stream of sparks climbs from it to the player's place in the sky and lights a
   star there. When the whole party is here, the stars draw their parts of the sign as burning threads, one
   after another. The finale: the fires flare, dawn rises behind the far range, the sign turns to gold. */
(function () {
  'use strict';
  const Scene = window.RitualScene, Geo = window.RitualGeo, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng, canvas, beat} = kit;
  const T = Scene.timing, F = Scene.beats, partial = Geo.partial;
  const SCALE = .76, SY = -170;                                   // the sign in the sky
  const BASE = [205, 285, 362], SLOPE = [.56, .66, .8];           // the three ranges, far to near: the valley line, the steepness
  const ROCK = [['#1c2849', '#0f1730'], ['#121b35', '#0a1125'], ['#0a1020', '#060a15']];
  const FLY_AT = 1350, FLY_LEN = 800, DRAW_AT = 2150, DRAW_LEN = 950;       // ms from the arrival
  const onSky = p => ({x: p.x * SCALE, y: SY + (p.y + 2) * SCALE});

  // One ray of the northern lights: green at the foot, violet above, soft at the sides.
  function raySprite(foot, top) {
    const c = canvas(32, 128), ctx = c.getContext('2d'), up = ctx.createLinearGradient(0, 128, 0, 0), across = ctx.createLinearGradient(0, 0, 32, 0);
    const tint = (v, a) => `rgba(${v[0]},${v[1]},${v[2]},${a})`;
    up.addColorStop(0, tint(foot, 0)); up.addColorStop(.1, tint(foot, 1)); up.addColorStop(.36, tint(foot, .5)); up.addColorStop(.62, tint(top, .3)); up.addColorStop(1, tint(top, 0));
    ctx.fillStyle = up; ctx.fillRect(0, 0, 32, 128);
    for (const [at, a] of [[0, 0], [.2, .24], [.5, 1], [.8, .24], [1, 0]]) across.addColorStop(at, `rgba(0,0,0,${a})`);
    ctx.globalCompositeOperation = 'destination-in'; ctx.fillStyle = across; ctx.fillRect(0, 0, 32, 128);
    return c;
  }

  // A dragon from the side, facing right, about 130 wide; `f` (−1…1) — where its wings are.
  function dragon(ctx, f, bend) {
    const wing = (dx, k) => {
      const y = v => v * f * k;
      ctx.beginPath(); ctx.moveTo(22 + dx, -7); ctx.quadraticCurveTo(32 + dx, y(-30) - 10, 19 + dx, y(-62) - 11);       // the arm to the wrist, then the long finger
      ctx.quadraticCurveTo(0 + dx, y(-96) - 10, -38 + dx, y(-112) - 2);
      ctx.quadraticCurveTo(-27 + dx, y(-82) - 2, -50 + dx, y(-74) + 1); ctx.quadraticCurveTo(-31 + dx, y(-54), -54 + dx, y(-38) + 3); ctx.quadraticCurveTo(-30 + dx, y(-24) + 1, -42 + dx, y(-8) + 5);
      ctx.quadraticCurveTo(-24 + dx, 0, -12 + dx, 4); ctx.closePath(); ctx.fill();
    };
    ctx.fillStyle = '#0d1630'; wing(9, .84);                                  // the far wing
    ctx.fillStyle = '#02040b';
    ctx.beginPath(); ctx.moveTo(60, -13); ctx.lineTo(50, -18); ctx.lineTo(41, -25); ctx.lineTo(44, -17); ctx.quadraticCurveTo(33, -17, 24, -9);      // the head, the horns, the neck
    ctx.quadraticCurveTo(4, -13, -18, -5); ctx.quadraticCurveTo(-46, 2 + bend * 5, -72, -4 + bend * 9); ctx.lineTo(-86, -13 + bend * 11); ctx.lineTo(-79, -2 + bend * 9); ctx.lineTo(-87, 6 + bend * 9); ctx.lineTo(-71, 1 + bend * 8);
    ctx.quadraticCurveTo(-40, 11 + bend * 4, -12, 7); ctx.quadraticCurveTo(12, 9, 26, -1); ctx.quadraticCurveTo(36, -9, 44, -10); ctx.lineTo(58, -8); ctx.closePath(); ctx.fill();
    ctx.beginPath(); ctx.moveTo(-8, 5); ctx.lineTo(-22, 15); ctx.lineTo(-13, 5); ctx.fill();
    wing(0, 1);
    ctx.strokeStyle = 'rgba(170,200,255,.42)'; ctx.lineWidth = 1.2;           // the moon on its back
    ctx.beginPath(); ctx.moveTo(44, -17); ctx.quadraticCurveTo(33, -17, 24, -9); ctx.quadraticCurveTo(32, -30 * f - 10, 19, -62 * f - 11); ctx.quadraticCurveTo(0, -96 * f - 10, -38, -112 * f - 2); ctx.stroke();
  }

  class BeaconsIntro extends kit.IntroBase {
    constructor(scene) {
      super(scene);
      this.signLead = DRAW_AT;
      const n = scene.players.length, rand = rng(5179 + n);
      this.fires = Geo.beacons(scene.geo);
      this.stars = scene.geo.pts.map(p => onSky({x: p.sx, y: p.sy}));
      this.inked = Geo.fragments(scene.geo, onSky, 6);
      this.tint = scene.players.map((_, i) => ({glow: kit.glowSprite(HUES[i % HUES.length])}));
      // The ranges: the peaks of the fires and plain peaks between them.
      this.peaks = [[], [], []];
      for (const f of this.fires) this.peaks[f.layer].push({x: f.x, y: f.y, left: SLOPE[f.layer] * (.85 + rand() * .3), right: SLOPE[f.layer] * (.85 + rand() * .3), fire: true});
      for (let layer = 0; layer < 3; layer++) {
        for (let x = -1500 + rand() * 120; x < 1500; x += 170 + rand() * 150) {
          if (this.peaks[layer].some(p => p.fire && Math.abs(p.x - x) < 120)) continue;
          this.peaks[layer].push({x, y: BASE[layer] - 50 - rand() * 75, left: SLOPE[layer] * (.8 + rand() * .5), right: SLOPE[layer] * (.8 + rand() * .5), fire: false});
        }
      }
      const own = rng(6607);
      this.rays = [raySprite([70, 240, 190], [110, 110, 250]), raySprite([90, 210, 255], [170, 90, 240])];
      this.mists = [
        Array.from({length: 6}, (_, k) => ({x: own() * 2400, y: 176 + own() * 26, w: 300 + own() * 240, h: 34 + own() * 20, v: (k % 2 ? 1 : -1) * (7 + own() * 9), a: .34 + own() * .2, p: own() * TAU})),
        Array.from({length: 6}, (_, k) => ({x: own() * 2400, y: 286 + own() * 34, w: 340 + own() * 260, h: 44 + own() * 24, v: (k % 2 ? 1 : -1) * (10 + own() * 12), a: .4 + own() * .24, p: own() * TAU}))
      ];
      this.clouds = Array.from({length: 5}, () => ({x: own() * 2400, y: -380 + own() * 170, w: 300 + own() * 260, h: 40 + own() * 34, v: 9 + own() * 9, a: .16 + own() * .14, p: own() * TAU}));
      this.sprites.vapour = kit.mistSprite([150, 176, 236], 33);
      this.sparks = Array.from({length: 16}, () => ({x: (own() * 2 - 1) * 780, y: 372 + own() * 60, p: own() * TAU, q: own() * TAU, v: .3 + own() * .5, r: 14 + own() * 26}));
      this.rough = [0, 1, 2].map(() => [.021 + rand() * .01, rand() * TAU, .047 + rand() * .02, rand() * TAU, .11 + rand() * .04, rand() * TAU]);
      // The sun comes up where the far range is lowest.
      this.sunX = 120;
      for (let x = -280, low = -1e9; x <= 340; x += 10) { const y = this.ridge(0, x); if (y > low) { low = y; this.sunX = x; } }
      this.twinkle = Array.from({length: 44}, () => ({x: (rand() * 2 - 1) * 800, y: -445 + rand() * 470, p: rand() * TAU, v: 600 + rand() * 900, size: 1 + rand() * 1.5}));
    }

    // The line of range `layer` at `x`: the peaks are cones, the rock between them is rough.
    ridge(layer, x) {
      let y = BASE[layer], near = 1e9;
      for (const p of this.peaks[layer]) {
        const d = x - p.x, a = Math.abs(d);
        y = Math.min(y, p.y + Math.pow(a, 1.06) * (d < 0 ? p.left : p.right));
        if (a < near) near = a;
      }
      const r = this.rough[layer];
      return y + (Math.sin(x * r[0] + r[1]) * 8 + Math.sin(x * r[2] + r[3]) * 4.4 + Math.sin(x * r[4] + r[5]) * 2) * Math.min(1, near / 30) * (.6 + layer * .25);
    }

    place(p) { const m = onSky(p); return this.px(m.x, m.y); }
    focus() { return this.place(this.scene.geo.focus); }
    lights() { return this.flames.map(p => ({x: p.x, y: p.y})); }

    layout() {
      const s = this.scene;
      this.o = this.px(0, 0);
      this.flames = this.fires.map(f => this.px(f.x, f.y - 60 * f.k));
      this.starsPx = this.stars.map(p => this.px(p.x, p.y));
      this.runs = this.inked.map(list => list.map(run => run.map(p => this.px(p.x, p.y))));
      this.anchors = this.fires.map(f => ({...this.px(f.x, f.y + 64), ux: 0, uy: 1}));      // the name stands under the tower
      // The sparks climb almost straight up and then lean to their star.
      this.bend = this.fires.map((f, i) => this.px(f.x + (this.stars[i].x - f.x) * .1, this.stars[i].y + (f.y - 60 * f.k - this.stars[i].y) * .3));
      s.title.style.top = 'calc(50% + var(--ru) * 346px)';      // the name of the campaign lies on the dark slope in front
      this.sky = this.paintSky();
      this.land = this.paintLand();
    }

    // A point of the way of the sparks of player i: 0 — the fire, 1 — the star.
    curve(i, q) {
      const a = this.flames[i], b = this.bend[i], c = this.starsPx[i], r = 1 - q;
      return {x: r * r * a.x + 2 * r * q * b.x + q * q * c.x, y: r * r * a.y + 2 * r * q * b.y + q * q * c.y};
    }

    // ---- Painted once -------------------------------------------------------------------------------
    paintSky() {
      const s = this.scene, u = s.unit, sheet = this.sheet(), ctx = sheet.ctx, rand = rng(2203), sp = this.sprites;
      const X = s.width / 2 / u + 2, Y = s.height / 2 / u + 2;
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      const sky = ctx.createLinearGradient(0, -Math.max(Y, 460), 0, 230);
      sky.addColorStop(0, '#03050f'); sky.addColorStop(.55, '#0a1230'); sky.addColorStop(1, '#1d2858');
      ctx.fillStyle = sky; ctx.fillRect(-X, -Y, X * 2, Y * 2);
      for (let k = 0; k < 22; k++) {        // a pale road of stars across the sky
        const q = k / 21;
        this.glow(sp.soft.indigo, mix(-X, X, q) + (rand() - .5) * 90, mix(-90, -430, q) + (rand() - .5) * 70, 150 + rand() * 90, .1, ctx);
      }
      for (let k = 0, count = Math.round(X * (Y + 230) / 1000); k < count; k++) {
        const road = rand() < .4, q = rand(), x = road ? mix(-X, X, q) + (rand() - .5) * 240 : (rand() * 2 - 1) * X, y = road ? mix(-90, -430, q) + (rand() - .5) * 170 : -Y + rand() * (Y + 230);
        const size = .5 + rand() * rand() * 1.5;
        ctx.globalAlpha = 1;
        ctx.fillStyle = `rgba(${rand() < .2 ? '255,226,200' : '214,226,255'},${(.2 + rand() * .65).toFixed(2)})`;
        ctx.beginPath(); ctx.arc(x, y, size, 0, TAU); ctx.fill();
        if (size > 1.5) this.glow(sp.glow.blue, x, y, size * 5, .35, ctx);
      }
      ctx.globalAlpha = 1;
      const moon = {x: -X * .74, y: Math.max(-Y * .72, -340)};
      this.glow(sp.soft.blue, moon.x, moon.y, 190, .3, ctx);
      ctx.globalAlpha = 1;
      const disc = canvas(128), cut = disc.getContext('2d');
      cut.fillStyle = '#e8eefb'; cut.beginPath(); cut.arc(64, 64, 58, 0, TAU); cut.fill();
      cut.globalCompositeOperation = 'destination-out';
      cut.beginPath(); cut.arc(90, 53, 54, 0, TAU); cut.fill();
      ctx.drawImage(disc, moon.x - 30, moon.y - 30, 60, 60);
      ctx.restore();
      return sheet;
    }

    paintLand() {
      const s = this.scene, u = s.unit, sheet = this.sheet(), ctx = sheet.ctx, rand = rng(8087);
      const X = s.width / 2 / u + 2, Y = s.height / 2 / u + 2;
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      ctx.lineJoin = 'round';
      for (let layer = 0; layer < 3; layer++) {
        const fill = ctx.createLinearGradient(0, BASE[layer] - 130, 0, BASE[layer] + 120);
        fill.addColorStop(0, ROCK[layer][0]); fill.addColorStop(1, ROCK[layer][1]);
        ctx.fillStyle = fill;
        ctx.beginPath(); ctx.moveTo(-X - 12, Y);
        for (let x = -X - 12; x <= X + 12; x += 6) ctx.lineTo(x, this.ridge(layer, x));
        ctx.lineTo(X + 12, Y); ctx.closePath(); ctx.fill();
        for (const p of this.peaks[layer]) {
          if (Math.abs(p.x) > X + 200) continue;
          const reach = 120 + layer * 20;
          ctx.fillStyle = `rgba(0,0,4,${.2 + layer * .04})`;                 // the side turned away from the moon
          ctx.beginPath(); ctx.moveTo(p.x, p.y);
          for (let d = 6; d <= reach; d += 6) ctx.lineTo(p.x + d, this.ridge(layer, p.x + d));
          ctx.lineTo(p.x + reach * .3, this.ridge(layer, p.x + reach) + 8); ctx.lineTo(p.x - 4, p.y + reach * .62); ctx.closePath(); ctx.fill();
          ctx.fillStyle = `rgba(160,184,240,${.1 - layer * .03})`;           // the side the moon looks at
          ctx.beginPath(); ctx.moveTo(p.x, p.y);
          for (let d = 6; d <= reach; d += 6) ctx.lineTo(p.x - d, this.ridge(layer, p.x - d));
          ctx.lineTo(p.x - reach * .45, this.ridge(layer, p.x - reach) + 10); ctx.lineTo(p.x - 4, p.y + reach * .62); ctx.closePath(); ctx.fill();
          if (layer < 2) {                                                   // snow on the top
            const cap = 26 + (1 - layer) * 8, snow = [];
            for (let d = -cap; d <= cap; d += 4) snow.push({x: p.x + d, y: this.ridge(layer, p.x + d) - .5});
            for (const [d, drop] of [[cap, 0], [cap * .55, 20], [cap * .3, 9], [0, 27], [-cap * .3, 11], [-cap * .6, 22], [-cap, 0]]) snow.push({x: p.x + d, y: this.ridge(layer, p.x + d) + drop});
            ctx.fillStyle = layer ? 'rgba(200,216,255,.3)' : 'rgba(206,222,255,.44)';
            this.shape(snow, ctx); ctx.fill();
          }
        }
        if (layer === 2) {
          for (let x = -X; x < X; x += 13 + rand() * 12) {                   // firs along the near range
            if (this.peaks[2].some(p => p.fire && Math.abs(p.x - x) < 34)) continue;
            const y = this.ridge(2, x) + 3, h = 11 + rand() * 10;
            ctx.fillStyle = '#060a15'; ctx.beginPath(); ctx.moveTo(x - h * .34, y); ctx.lineTo(x, y - h); ctx.lineTo(x + h * .34, y); ctx.closePath(); ctx.fill();
          }
        }
        for (const f of this.fires) if (f.layer === layer) this.paintTower(ctx, f);
        if (layer < 2) {                                                     // mist lies in the valley
          const y0 = BASE[layer] - 44, mist = ctx.createLinearGradient(0, y0, 0, y0 + 120);
          mist.addColorStop(0, 'rgba(120,146,214,0)'); mist.addColorStop(.5, 'rgba(120,146,214,.14)'); mist.addColorStop(1, 'rgba(120,146,214,0)');
          ctx.fillStyle = mist; ctx.fillRect(-X, y0, X * 2, 120);
        }
      }
      // The slope the watcher stands on, with tall firs.
      const front = x => 420 + Math.sin(x * .006 + 1.3) * 16 + Math.sin(x * .017 + .4) * 7;
      ctx.fillStyle = '#03050b';
      ctx.beginPath(); ctx.moveTo(-X - 12, Y + 2);
      for (let x = -X - 12; x <= X + 12; x += 8) ctx.lineTo(x, front(x));
      ctx.lineTo(X + 12, Y + 2); ctx.closePath(); ctx.fill();
      for (let x = -X; x < X; x += 18 + rand() * 30) {
        const y = front(x) + 6, h = 26 + rand() * 34, w = h * .3;
        if (Math.abs(x) < 250 && h > 34) continue;        // the name of the campaign needs the middle
        ctx.beginPath();
        for (let tier = 0; tier < 3; tier++) {
          const base = y - tier * h * .27, half = w * (1 - tier * .24);
          ctx.moveTo(x - half, base); ctx.lineTo(x, base - h * .5); ctx.lineTo(x + half, base); ctx.closePath();
        }
        ctx.fill();
      }
      ctx.restore();
      const far = Math.hypot(s.width, s.height) / 2, dim = ctx.createRadialGradient(s.cx, s.cy, far * .55, s.cx, s.cy, far);
      dim.addColorStop(0, 'rgba(0,0,6,0)'); dim.addColorStop(1, 'rgba(0,0,6,.5)');
      ctx.fillStyle = dim; ctx.fillRect(0, 0, s.width, s.height);
      return sheet;
    }

    // A watch tower on its peak: masonry, a parapet, a brazier.
    paintTower(ctx, f) {
      const {x, y, k} = f;
      ctx.fillStyle = ['#0b1124', '#070c1a', '#04070f'][f.layer];
      ctx.beginPath(); ctx.moveTo(x - 15 * k, y + 7 * k); ctx.lineTo(x - 11 * k, y - 40 * k); ctx.lineTo(x + 11 * k, y - 40 * k); ctx.lineTo(x + 15 * k, y + 7 * k); ctx.closePath(); ctx.fill();
      ctx.fillRect(x - 16 * k, y - 47 * k, 32 * k, 8 * k);
      for (const dx of [-16, -3.5, 9]) ctx.fillRect(x + dx * k, y - 53 * k, 7 * k, 7 * k);
      ctx.beginPath(); ctx.moveTo(x - 10 * k, y - 61 * k); ctx.quadraticCurveTo(x, y - 46 * k, x + 10 * k, y - 61 * k); ctx.closePath(); ctx.fill();
      ctx.fillStyle = 'rgba(170,192,244,.3)';             // the moon on its side
      ctx.beginPath(); ctx.moveTo(x - 15 * k, y + 7 * k); ctx.lineTo(x - 11 * k, y - 40 * k); ctx.lineTo(x - 9.2 * k, y - 40 * k); ctx.lineTo(x - 13 * k, y + 7 * k); ctx.closePath(); ctx.fill();
      ctx.fillRect(x - 16 * k, y - 47 * k, 32 * k, 1.2 * k);
      ctx.fillStyle = 'rgba(160,184,240,.07)';
      for (const dy of [-30, -19, -8]) ctx.fillRect(x - 13 * k, y + dy * k, 26 * k, k);
      ctx.fillStyle = 'rgba(0,0,0,.6)'; ctx.fillRect(x - 1.6 * k, y - 30 * k, 3.2 * k, 10 * k);
    }

    // ---- The ceremony ---------------------------------------------------------------------------------
    arrive(i, t) {
      const s = this.scene;
      s.cue(t + 380, () => s.play(v => {      // a flint over the brazier
        for (let k = 0; k < 3; k++) v.noise(v.ctx.currentTime + k * .19, .05, .03, 'bandpass', 3600, 2200, .15, 3);
      }), true);
      s.cue(t + T.charge, () => s.play(v => {
        const now = v.ctx.currentTime;
        v.duckMusic();
        v.noise(now, .9, .08, 'lowpass', 220, 1500, .35);      // the fire takes
        v.boom(0, .05);
        v.pad([196, 293.7], .12, .25, .45, 1.1, .02);          // a horn answers from the peak
        v.tlink(i, .9, .1);
      }));
      s.cue(t + FLY_AT, () => s.play(v => v.noise(v.ctx.currentTime, .9, .016, 'bandpass', 1600, 5200, .4, 1.3)), true);      // sparks go up
    }

    startFinale(t) {
      const s = this.scene;
      s.cue(t + F.morph, () => s.play(v => {
        v.noise(v.ctx.currentTime, 3.2, .022, 'lowpass', 180, 800, .5);      // the wind before dawn
        for (let k = 0; k < 6; k++) v.tlink(k * 2, .2, .5 + k * .34, 1);
      }), true);
    }

    // ---- The night lives --------------------------------------------------------------------------------
    // The northern lights: curtains of rays that fold and wander.
    aurora(level) {
      const s = this.scene, ctx = this.ctx, u = s.unit, t = s.reduced ? 4000 : s.time, X = s.width / 2 / u + 60;
      if (level <= .01) return;
      for (const [k, base, high, speed, ph] of [[0, -96, 250, 1, 0], [1, -190, 210, -.8, 2.4], [0, -262, 180, .6, 4.4]]) {
        const step = 27, w = 62;
        for (let x = -X; x <= X; x += step) {
          const a = x * .0046 + ph, fold = Math.sin(a + t / 5200 * speed) * 46 + Math.sin(a * 2.3 - t / 3400) * 20, body = .5 + .5 * Math.sin(a * 1.4 + t / 6100 * speed + ph), ray = .55 + .45 * Math.sin(x * .071 + t / 830 * speed + ph * 3) * Math.sin(x * .023 - t / 1270);
          const alpha = level * Math.pow(body, 1.5) * ray * .5;
          if (alpha < .008) continue;
          const h = high * (.7 + .5 * body + .16 * Math.sin(x * .05 + t / 1100)), p = this.px(x + Math.sin(a * 3 + t / 4100) * 22, base + fold);
          ctx.globalAlpha = Math.min(1, alpha); ctx.drawImage(this.rays[k], p.x - w * u, p.y - h * u, w * 2 * u, h * 1.08 * u);
        }
      }
      ctx.globalAlpha = 1;
    }

    // A falling star, every few seconds.
    falling(level) {
      const s = this.scene, b = beat(s.time, 4600, 31), q = b.ms / 900;
      if (s.reduced || level <= 0 || q <= 0 || q >= 1) return;
      const u = s.unit, from = {x: (b.rand() * 2 - 1) * 700, y: -430 + b.rand() * 200}, dir = b.rand() < .5 ? -1 : 1, a = .35 + b.rand() * .35, len = 260 + b.rand() * 160, fade = Math.sin(Math.PI * q) * level;
      for (let j = 0; j < 14; j++) {
        const d = len * Math.max(0, easeOut(q) - j * .024), p = this.px(from.x + dir * Math.cos(a) * d, from.y + Math.sin(a) * d);
        this.glow(this.sprites.glow.white, p.x, p.y, (11 - j * .6) * u, fade * (1 - j / 14) * .8);
        if (!j) this.glow(this.sprites.core, p.x, p.y, 2.2 * u, fade);
      }
    }

    // The dragon of these mountains crosses the sky; half-way it breathes fire.
    wyrm(level) {
      const s = this.scene, ctx = this.ctx, u = s.unit, b = beat(s.time, 29000, 4), q = b.ms / 13000, X = s.width / 2 / u + 130;
      if (s.reduced || level <= 0 || q <= 0 || q >= 1) return;
      const dir = b.rand() < .5 ? -1 : 1, y0 = -40 - b.rand() * 90, at = .3 + b.rand() * .35, size = .95 + b.rand() * .25, ms = b.ms;
      const glide = Math.sin(ms / 1500) > .55, f = glide ? .6 + .05 * Math.sin(ms / 300) : Math.sin(ms / 210) * .8 + .18, x = dir * mix(-X, X, q), y = y0 - Math.sin(Math.PI * q) * 60 + Math.sin(ms / 900) * 10 - f * 5, p = this.px(x, y);
      ctx.save();
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = level;
      ctx.translate(p.x, p.y); ctx.scale(dir * u * size, u * size); ctx.rotate(-.05 + Math.sin(ms / 900 + 1.5) * .05);
      dragon(ctx, f, Math.sin(ms / 420));
      ctx.restore();
      const burn = (q - at) * 13000;
      if (burn > 0 && burn < 1500) {
        ctx.globalCompositeOperation = 'lighter';
        const on = Math.sin(Math.PI * burn / 1500);
        for (let j = 0; j < 12; j++) {
          const r = (burn / 520 + j / 12) % 1, fx = p.x + dir * (62 + 92 * r) * u * size, fy = p.y + (-10 + r * 22 + Math.sin(j * 4 + burn / 90) * 5 * r) * u * size;
          this.glow(this.sprites.glow.ember, fx, fy, (9 + 22 * r) * u * size, on * (1 - r) * .95 * level);
          if (j % 3 === 0) this.glow(this.sprites.glow.warm, fx, fy, (6 + 9 * r) * u * size, on * (1 - r) * level);
        }
        this.glow(this.sprites.soft.ember, p.x + dir * 90 * u, p.y, 130 * u, .3 * on * level);
      }
      ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = 1;
    }

    // A caravan on the road below the near range: a string of lanterns on its way.
    caravan(level) {
      const s = this.scene, u = s.unit, t = s.reduced ? 0 : s.time / 1000, X = s.width / 2 / u + 60;
      for (let k = 0; k < 6; k++) {
        const span = X * 2 + 300, x = ((X * .42 - k * 27 - (k > 3 ? 14 : 0) + t * 15) % span + span) % span - X - 150, y = 382 + Math.sin(x * .011) * 9 + Math.sin(x * .031) * 3 + (s.reduced ? 0 : Math.abs(Math.sin(t * 3.4 + k * 1.7)) * -1.6), p = this.px(x, y);
        const f = s.reduced ? 0 : Math.sin(t * 11 + k * 2) * .1;
        this.glow(this.sprites.soft.ember, p.x, p.y, 34 * u, .3 * level); this.glow(this.sprites.glow.warm, p.x, p.y, 10 * u, (.85 + f) * level); this.glow(this.sprites.core, p.x, p.y, 1.3 * u, level);
      }
    }

    // The towers nobody has lit: a lamp in the slit of the watch, and now and then sparks over the cold brazier.
    watch(ages) {
      const s = this.scene, t = s.time, dark = ages.map((_, i) => i).filter(i => ages[i] < 0);
      if (!dark.length) return;
      const b = beat(t, 3800, 53), busy = s.reduced || b.ms < 0 || b.ms > 1000 ? -1 : dark[Math.floor(b.rand() * dark.length)];
      for (const i of dark) {
        const f = this.fires[i], p = this.px(f.x, f.y - 25 * f.k), k = f.k * s.unit, q = s.reduced ? .8 : .72 + .18 * Math.sin(t / 260 + i * 3) + .1 * Math.sin(t / 97 + i);
        this.glow(this.sprites.glow.warm, p.x, p.y, 15 * k, .85 * q); this.glow(this.sprites.core, p.x, p.y, 1.7 * k, .8 * q);
        if (i !== busy) continue;
        const hit = (Math.sin(b.ms / 29) * .5 + .5) * (Math.sin(b.ms / 97) > -.2 ? 1 : .15) * Math.sin(Math.PI * b.ms / 1000), top = this.flames[i];
        this.glow(this.sprites.glow.warm, top.x, top.y - 4 * k, 20 * k, hit); this.glow(this.sprites.core, top.x, top.y - 4 * k, 2.2 * k, hit);
        for (let j = 0; j < 6; j++) { const r = (b.ms / 430 + j / 6) % 1; this.glow(this.sprites.glow.ember, top.x + Math.sin(j * 2.4) * 20 * r * k, top.y - (4 + 26 * r - 30 * r * r) * k, 3.4 * k, (1 - r) * hit * 1.3); }
      }
    }

    pool(sprite, x, y, rx, ry, alpha) {
      if (alpha <= 0) return;
      this.ctx.globalAlpha = Math.min(1, alpha);
      this.ctx.drawImage(sprite, x - rx, y - ry, rx * 2, ry * 2);
    }

    // A burning thread in the sky.
    thread(pts, level) {
      const u = this.scene.unit;
      this.line(pts, 15 * u, 'rgb(255,112,36)', .13 * level);
      this.line(pts, 5.4 * u, 'rgb(255,150,60)', .6 * level);
      this.line(pts, 2 * u, 'rgb(255,238,206)', .95 * level);
    }

    draw(ft) {
      const s = this.scene, ctx = this.ctx, u = s.unit, t = s.time, reduced = s.reduced, finale = s.phase === 'finale';
      const n = s.players.length, sp = this.sprites, o = this.o, W = s.width, H = s.height;
      const ages = s.players.map((_, i) => this.age(i));
      const strike = ages.map(age => reduced || age < 380 || age >= T.charge ? 0 : (Math.sin(age / 29) * .5 + .5) * (Math.sin(age / 97) > -.2 ? 1 : .15));
      const lit = ages.map(age => age < 0 ? 0 : reduced ? ease((age - 300) / 700) : ease((age - T.charge) / 380));
      const flick = k => reduced ? 0 : Math.sin(t / 87 + k * 2.3) * .5 + Math.sin(t / 211 + k * 1.1) * .5;
      const dawn = !finale ? 0 : reduced ? ease((ft - 1500) / 1500) : easeInOut((ft - F.morph) / F.morphLength);
      const rise = finale ? ease((ft - 300) / 2500) : 0;

      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      ctx.drawImage(this.sky.canvas, 0, 0, W, H);
      if (dawn > 0) {       // the east grows light behind the far range
        const horizon = o.y + 230 * u, g = ctx.createLinearGradient(0, horizon, 0, o.y - 440 * u);
        g.addColorStop(0, `rgba(255,178,108,${(.85 * dawn).toFixed(3)})`); g.addColorStop(.2, `rgba(238,132,118,${(.55 * dawn).toFixed(3)})`);
        g.addColorStop(.5, `rgba(146,104,176,${(.28 * dawn).toFixed(3)})`); g.addColorStop(1, 'rgba(70,80,160,0)');
        ctx.fillStyle = g; ctx.fillRect(0, 0, W, horizon);
      }
      ctx.globalCompositeOperation = 'lighter';
      for (const star of this.twinkle) {
        const p = this.px(star.x, star.y);
        this.glow(sp.glow.blue, p.x, p.y, star.size * 4 * u, (reduced ? .5 : .35 + .4 * Math.sin(t / star.v + star.p)) * (1 - .85 * dawn));
      }
      const night = 1 - dawn, share = s.lit.size / n;
      this.aurora(night * mix(1, .5, share));
      this.falling(night);
      ctx.globalCompositeOperation = 'source-over';
      this.banks(this.clouds, night, sp.vapour);
      this.wyrm(finale ? 1 - ease(ft / 1400) : 1);
      ctx.globalCompositeOperation = 'lighter';
      if (dawn > 0) {
        const sun = this.px(this.sunX, 244 - 44 * dawn);
        this.glow(sp.soft.gold, sun.x, sun.y, (320 + 280 * dawn) * u, .55 * dawn);
        this.glow(sp.glow.warm, sun.x, sun.y, 120 * u, .9 * dawn);
        this.glow(sp.core, sun.x, sun.y, 30 * u, dawn);
      }
      // The sign in the sky: places that wait, stars that are lit, threads that are drawn.
      for (let i = 0; i < n; i++) {
        const p = this.starsPx[i], age = ages[i];
        if (age < 0) { this.glow(sp.glow.white, p.x, p.y, 10 * u, reduced ? .5 : .4 + .15 * Math.sin(t / 900 + i * 2)); this.glow(sp.core, p.x, p.y, 1.5 * u, .7); continue; }
        const gold = finale ? this.goldAt(i, ft) : {flare: 0, hold: 0}, level = (.86 + .14 * flick(i + 3)) * (1 - .75 * gold.hold);
        const sa = this.signAge(i), q = sa < 0 ? 0 : reduced ? ease((sa - 500) / 900) : ease((sa - DRAW_AT) / DRAW_LEN);
        if (q > 0) for (const run of this.runs[i]) {
          const pts = partial(run, q);
          this.thread(pts, level);
          if (q < 1 && !reduced) {
            const tip = pts[pts.length - 1];
            this.glow(this.tint[i].glow, tip.x, tip.y, 26 * u, .95);
            this.glow(sp.core, tip.x, tip.y, 2.6 * u, 1);
          } else if (!reduced && run.length > 2) {       // a spark runs along the thread now and then
            const at = run[Math.floor(((t / 2400 + i * .31) % 1) * (run.length - 1))];
            this.glow(sp.glow.ember, at.x, at.y, 9 * u, .5 * level);
          }
        }
        const here = reduced ? lit[i] : ease((age - FLY_AT - FLY_LEN + 80) / 260), since = age - FLY_AT - FLY_LEN;
        if (here <= 0) { this.glow(sp.glow.white, p.x, p.y, 10 * u, .45); this.glow(sp.core, p.x, p.y, 1.5 * u, .7); continue; }
        const burst = reduced || since < 0 || since > T.settle ? 0 : 1 - easeOut(since / T.settle);
        this.glow(this.tint[i].glow, p.x, p.y, (44 + 70 * burst) * u, (.75 + .25 * burst) * here * (1 - gold.hold));
        this.glow(sp.glow.warm, p.x, p.y, (20 + 26 * burst) * u, .95 * here);
        this.glow(sp.core, p.x, p.y, (4.2 + 3 * burst) * u, here);
        if (burst > 0) this.glow(sp.spike, p.x, p.y, (60 + 180 * burst) * u, burst * .9);
        if (gold.flare > 0 || gold.hold > 0) {
          this.glow(sp.glow.gold, p.x, p.y, (54 + 96 * gold.flare) * u, Math.max(gold.flare, gold.hold * .9));
          if (!reduced) this.glow(sp.spikeGold, p.x, p.y, (70 + 130 * gold.flare) * u, gold.flare * .85);
        }
      }
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      ctx.drawImage(this.land.canvas, 0, 0, W, H);
      this.banks(this.mists[0], .9 - .3 * dawn, sp.vapour);
      ctx.globalCompositeOperation = 'lighter';
      this.caravan(1 - .7 * dawn);
      this.watch(ages);
      ctx.globalCompositeOperation = 'source-over';
      this.banks(this.mists[1], .8 - .3 * dawn, sp.vapour);

      // The fires on the peaks.
      for (let i = 0; i < n; i++) {
        const age = ages[i];
        if (age < 0) continue;
        const f = this.fires[i], p = this.flames[i], k = f.k * u;
        ctx.globalCompositeOperation = 'lighter';
        if (strike[i] > 0) { this.glow(sp.glow.warm, p.x, p.y - 4 * k, 16 * k, strike[i]); this.glow(sp.core, p.x, p.y - 4 * k, 2.4 * k, strike[i]); }
        if (lit[i] <= 0) continue;
        const since = age - T.charge, burst = reduced || since > T.settle ? 0 : 1 - easeOut(since / T.settle), fl = flick(i);
        const gold = finale ? this.goldAt(i, ft) : {flare: 0, hold: 0}, power = lit[i] * (1 + .1 * fl + .55 * burst + .32 * rise);
        this.glow(sp.soft.ember, p.x, p.y, (150 + 12 * fl + 90 * burst + 60 * rise) * k, (.3 + .04 * fl) * lit[i]);
        this.glow(this.tint[i].glow, p.x, p.y - 14 * k, (66 + 80 * burst) * k, (.36 + .4 * burst) * lit[i] * (1 - gold.hold));
        this.pool(sp.soft.ember, p.x, p.y + 74 * k, 124 * k, 46 * k, .17 * lit[i]);        // light on the slope
        if (burst > 0) {
          this.glow(sp.glow.warm, p.x, p.y - 10 * k, (50 + 130 * burst) * k, burst * .8);
          this.glow(sp.spike, p.x, p.y - 10 * k, (50 + 170 * burst) * k, burst * .75);
        }
        ctx.globalCompositeOperation = 'source-over';
        this.flame(p.x, p.y, k, power, reduced ? 0 : Math.sin(t / 140 + i * 2) * 4 * k + Math.sin(t / 61 + i) * 1.6 * k, gold.hold);
        ctx.globalCompositeOperation = 'lighter';
        this.glow(sp.glow.warm, p.x, p.y - 12 * k, 30 * k * power, .7 * lit[i]);
        if (!reduced) for (let j = 0; j < 5; j++) {
          const q = (t / 1300 + j / 5 + i * .21) % 1;
          this.glow(sp.glow.ember, p.x + Math.sin(q * 6 + j * 2 + i) * 9 * k, p.y - (18 + 84 * q) * k, 3.2 * k, (1 - q) * .8 * lit[i]);
        }
      }
      // The sparks on their way to the sky: the first flight, then a thin steady stream.
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < n; i++) {
        const age = ages[i];
        if (age < 0) continue;
        const fly = (age - FLY_AT) / FLY_LEN;
        if (!reduced && fly > 0 && fly < 1) {
          for (let j = 15; j >= 0; j--) {
            const c = this.curve(i, easeInOut(clamp01(fly - j * .016)));
            this.glow(this.tint[i].glow, c.x, c.y, (26 - j * 1.4) * u, (1 - j / 16) * .85);
            if (!j) this.glow(sp.core, c.x, c.y, 3.4 * u, 1);
          }
        }
        const steady = (reduced ? lit[i] : ease((age - FLY_AT - FLY_LEN * .5) / 700)) * (1 - .5 * dawn);
        if (steady <= 0) continue;
        const road = [];
        for (let j = 0; j <= 26; j++) road.push(this.curve(i, .04 + j / 26 * .92));
        this.line(road, 5 * u, 'rgb(255,130,56)', .05 * steady);
        this.line(road, 1.3 * u, 'rgb(255,190,120)', .2 * steady);
        for (let j = 0; j < 12; j++) {
          const q = reduced ? (j + .5) / 12 : (t / 3600 + j / 12 + i * .13) % 1, c = this.curve(i, q);
          const wob = reduced ? 0 : Math.sin(q * 9 + t / 430 + i + j) * 3.4 * u;
          this.glow(sp.glow.ember, c.x + wob, c.y, (7.5 - 3 * q) * u, .85 * Math.sin(Math.PI * q) * steady);
        }
      }
      for (const f of this.sparks) {       // glow-worms on the dark slope in front
        const w = t / 1000 * f.v, p = this.px(f.x + (reduced ? 0 : Math.sin(w * 2 + f.p) * f.r), f.y + (reduced ? 0 : Math.sin(w * 3 + f.q) * f.r * .4));
        this.glow(sp.glow.warm, p.x, p.y, 9 * u, (reduced ? .4 : Math.pow(Math.max(0, Math.sin(t / 1500 + f.q)), 2) * .8) * night);
      }
      if (dawn > 0) {       // the first light lies on the ranges
        const g = ctx.createLinearGradient(0, o.y + 40 * u, 0, o.y + 350 * u);
        g.addColorStop(0, 'rgba(255,150,96,0)'); g.addColorStop(.42, `rgba(255,150,96,${(.19 * dawn).toFixed(3)})`); g.addColorStop(1, 'rgba(255,150,96,0)');
        ctx.globalAlpha = 1; ctx.fillStyle = g; ctx.fillRect(0, o.y + 40 * u, W, 310 * u);
      }
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      if (finale) this.goldSign(ft, p => this.place(p), SCALE);
      for (let i = 0; i < n; i++) s.customLabel(i, this.anchors[i], ft);
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
    }

    destroy() { this.scene.title.style.top = ''; }
  }

  Scene.registerIntro('beacons', {name: 'Сигнальные огни', label: 'Огни участников', create: scene => new BeaconsIntro(scene)});
})();
