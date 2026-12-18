/* Intro «Круг призыва»: a ruined round hall under the ground, the moon looks in through the broken vault.
   A magic circle is carved into the floor, and standing stones wait around it, one for every player. Nothing
   here is still: mist creeps over the floor, leaves fall through the moonlight, braziers burn, a glint runs
   round the carved rings, a stone that still waits stirs now and then. An arrival: the player's star falls
   through the vault into their stone, the stone tears itself off the floor, its rune burns, and the light
   runs to the circle and fills the player's share of the rings. When the whole party is here, sparks fly from
   the runes and draw the campaign sign on the floor. The finale: the rings come apart and turn, the circle
   rises from the floor and stands up to face the party, its stones a crown around it; it burns to gold. */
(function () {
  'use strict';
  const Scene = window.RitualScene, Geo = window.RitualGeo, kit = Scene.kit;
  const {RUNES} = Geo;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng, canvas, beat} = kit;
  const T = Scene.timing, F = Scene.beats, partial = Geo.partial;
  const R = 392, RIN = 340, STAR = 330, CORE = 292, SCALE = .86;      // the rings from the rim inwards; the size of the sign
  const STONES = 505, STEP = 14;                                        // where the stones stand; the dais over the floor
  const FLOOR = {tilt: .36, depth: .00042, cy: 132, size: 1}, RISEN = {tilt: 1, depth: 0, cy: -38, size: .72};      // the circle: on the floor, facing the party
  const RUN_AT = 1250, RUN_LEN = 480, FILL_AT = 1680, FILL_LEN = 950, DONE = FILL_AT + FILL_LEN;      // ms from the arrival: the light runs to the ring, fills the share
  const FLY = 560, DRAW_LEN = 820, SIGN_DONE = FLY + DRAW_LEN;          // the part of the sign: the spark flies, then draws
  const SW = 92, SH = 196;                                              // the box of a stone, its foot at the bottom
  const CHALK = 'rgb(214,246,246)', GILT = 'rgb(255,214,140)', FIRE = [[-676, 232], [676, 232]];
  const backOut = n => { n = clamp01(n) - 1; return 1 + 2.7 * n * n * n + 1.7 * n * n; };
  const rgb = (c, a = 1) => `rgba(${Math.round(c[0])},${Math.round(c[1])},${Math.round(c[2])},${a})`;
  const tone = v => [v * .66, v * .9, v * 1.16];
  const onDisc = p => ({x: p.x * SCALE, y: (p.y + 2) * SCALE});
  const polar = (r, a) => ({x: Math.cos(a) * r, y: Math.sin(a) * r});
  const arc = (r, a0, a1) => {
    const count = Math.max(1, Math.ceil(Math.abs(a1 - a0) / .035)), out = [];
    for (let k = 0; k <= count; k++) out.push(polar(r, mix(a0, a1, k / count)));
    return out;
  };

  // A point of the hall on the screen, in scene units: x to the right, d towards the viewer, h up.
  function project(v, x, d, h = 0) {
    d *= v.size; x *= v.size;
    const p = 1 / (1 - d * v.depth);
    return {x: x * p, y: v.cy + (d * v.tilt - h * Math.sqrt(1 - v.tilt * v.tilt)) * p, p};
  }
  // A circle of radius r lying on the floor is an ellipse on the screen: its half-axes and its centre.
  function oval(v, r) {
    const k = v.depth * r * v.size, q = 1 - k * k;
    return {a: r * v.size / Math.sqrt(q), b: r * v.size * v.tilt / q, y: v.cy + v.tilt * v.depth * (r * v.size) ** 2 / q};
  }

  // Mist that turns inside the circle: arms of a spiral torn by noise.
  function swirlSprite(color) {
    const N = 256, c = canvas(N), ctx = c.getContext('2d'), image = ctx.createImageData && ctx.createImageData(N, N);
    if (!image || !image.data) return c;
    const rand = rng(771), wave = Array.from({length: 9}, (_, k) => ({m: 2 + (k % 4), f: 2.5 + rand() * 7, p: rand() * TAU, w: .5 + rand() * .5}));
    const total = wave.reduce((sum, w) => sum + w.w, 0);
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      const dx = (x + .5) / N * 2 - 1, dy = (y + .5) / N * 2 - 1, r = Math.hypot(dx, dy), a = Math.atan2(dy, dx), i = (y * N + x) * 4;
      let v = 0;
      for (const w of wave) v += w.w * Math.sin(w.m * (a + 3.2 * Math.pow(r, .7)) + w.f * r * 2.2 + w.p);
      const body = Math.pow(clamp01(.5 + v / total * 1.15), 2.2), fade = r >= 1 ? 0 : ease((1 - r) / .4) * mix(.55, 1, ease(r / .5));
      image.data[i] = color[0]; image.data[i + 1] = color[1]; image.data[i + 2] = color[2];
      image.data[i + 3] = Math.round(235 * body * fade);
    }
    ctx.putImageData(image, 0, 0);
    return c;
  }

  // A pillar of light: soft at the sides, gone towards the top.
  function pillarSprite(color) {
    const c = canvas(64, 128), ctx = c.getContext('2d'), up = ctx.createLinearGradient(0, 128, 0, 0), across = ctx.createLinearGradient(0, 0, 64, 0);
    up.addColorStop(0, rgb(color, 0)); up.addColorStop(.07, rgb(color, .5)); up.addColorStop(.16, rgb(color)); up.addColorStop(.48, rgb(color, .42)); up.addColorStop(1, rgb(color, 0));
    ctx.fillStyle = up; ctx.fillRect(0, 0, 64, 128);
    for (const [at, a] of [[0, 0], [.18, .32], [.36, .86], [.5, 1], [.64, .86], [.82, .32], [1, 0]]) across.addColorStop(at, `rgba(0,0,0,${a})`);
    ctx.globalCompositeOperation = 'destination-in'; ctx.fillStyle = across; ctx.fillRect(0, 0, 64, 128);
    return c;
  }

  class CircleIntro extends kit.IntroBase {
    constructor(scene) {
      super(scene);
      const n = scene.players.length, rand = rng(6113 + n);
      this.stars = scene.geo.pts.map(p => onDisc({x: p.sx, y: p.sy}));
      this.inked = Geo.fragments(scene.geo, onDisc, 6);
      this.stones = Geo.stones(scene.geo).map((s, i) => ({
        ...s, lean: (rand() < .5 ? -1 : 1) * (.035 + rand() * .05), bob: rand() * TAU, big: .94 + rand() * .12,
        glyph: Geo.stoneRune(i),
        shards: Array.from({length: 6}, (_, k) => ({
          a: k / 6 * TAU + rand(), r: 50 + rand() * 26, h: 8 + rand() * 150, v: .25 + rand() * .3, spin: (rand() - .5) * 2.4,
          poly: Array.from({length: 5}, (_, j) => polar(3.4 + rand() * 5.4, j / 5 * TAU + rand() * .5))
        }))
      }));
      this.back = null;
      // Every rune and every mark of the ring belongs to the share it stands in.
      this.runes = this.stones.map(() => []);
      this.marks = this.stones.map(() => []);
      this.carved = [];
      const owner = a => this.stones.findIndex(s => { const d = ((a - s.from) % TAU + TAU) % TAU; return d < s.to - s.from; });
      for (let k = 0; k < 48; k++) {
        const a = (k + .5) / 48 * TAU - Math.PI / 2, glyph = RUNES[Math.floor(rand() * RUNES.length)], i = Math.max(0, owner(a));
        this.runes[i].push({a, glyph}); this.carved.push({a, glyph});
      }
      for (let k = 0; k < 96; k++) { const a = (k + .5) / 96 * TAU - Math.PI / 2; this.marks[Math.max(0, owner(a))].push({a, long: k % 4 === 0}); }
      this.tint = scene.players.map((_, i) => {
        const hue = HUES[i % HUES.length];
        return {hue, glow: kit.glowSprite(hue), soft: kit.softSprite(hue), line: rgb(hue.map(v => mix(v, 255, .5))), deep: rgb(hue)};
      });
      this.mistSprites = {swirl: swirlSprite([96, 214, 220]), gold: swirlSprite([255, 206, 130]), pillar: pillarSprite([170, 238, 246]), moon: kit.beamSprite([164, 208, 255], .3, 1), fog: kit.mistSprite([128, 178, 206], 77)};
      this.fog = Array.from({length: 11}, (_, k) => ({x: rand() * 2400, y: -34 + (k % 6) * 50 + rand() * 26, w: 280 + rand() * 240, h: 46 + rand() * 36, v: (k % 2 ? 1 : -1) * (7 + rand() * 13), a: .34 + rand() * .26, p: rand() * TAU}));
      this.veil = Array.from({length: 5}, () => ({x: rand() * 2400, y: 330 + rand() * 90, w: 380 + rand() * 260, h: 74 + rand() * 40, v: 12 + rand() * 18, a: .4 + rand() * .24, p: rand() * TAU}));
      this.dust = Array.from({length: 46}, () => ({x: rand() * 2 - 1, q: rand(), v: .012 + rand() * .02, p: rand() * TAU, size: .7 + rand() * 1.2}));
      this.embers = Array.from({length: 64}, (_, k) => ({a: rand() * TAU, r: k % 3 ? mix(CORE, R, rand()) : rand() * CORE, v: .07 + rand() * .11, q: rand(), p: rand() * TAU, size: .8 + rand() * 1.5, need: k / 64}));
      this.flies = Array.from({length: 13}, () => ({x: (rand() * 2 - 1) * 720, y: -40 + rand() * 330, rx: 40 + rand() * 90, ry: 14 + rand() * 40, v: .1 + rand() * .2, p: rand() * TAU, q: rand() * TAU}));
      this.leaves = Array.from({length: 5}, (_, k) => ({x: (rand() * 2 - 1) * 170, p: rand() * TAU, q: k / 5 + rand() * .1, v: 1 / (11 + rand() * 6), size: 6 + rand() * 4}));
      this.vines = [];
      for (const side of [-1, 1]) for (let k = 0; k < 7; k++) this.vines.push({x: side * (800 - k * 62 - rand() * 34), len: 250 - k * 30 + rand() * 70, p: rand() * TAU, seed: 300 + k + (side + 1) * 20});
      this.half = R + 30;
      this.energy = 0; this.spin = 0; this.pace = 0;
      this.baked = this.stones.map(() => false);
      this.signBaked = this.stones.map(() => false);
      this.signLead = 0;
    }

    // The sign faces the party by the time it is traced in gold and gives off its lights.
    place(p) { const m = onDisc(p), v = RISEN; return this.px(m.x * v.size, v.cy + m.y * v.size); }
    focus() { return this.place(this.scene.geo.focus); }
    lights() { return this.scene.geo.pts.map(p => this.place({x: p.sx, y: p.sy})); }

    layout() {
      const s = this.scene;
      this.o = this.px(0, 0);
      s.title.style.top = 'calc(50% + var(--ru) * 306px)';      // the name of the campaign goes under the risen circle
      this.feet = this.stones.map(st => project(FLOOR, Math.cos(st.a) * STONES, Math.sin(st.a) * STONES, -STEP));
      this.anchors = this.stones.map((st, i) => ({...this.px(this.feet[i].x, this.feet[i].y - (SH * st.big + 64) * this.feet[i].p), ux: 0, uy: -1}));      // the name stands over the stone
      this.back = this.paintHall();
      this.body = this.stones.map((st, i) => this.paintStone(st, i));
      this.creeper = this.vines.map(v => this.paintVine(v));
      // Light already laid lies on three sheets: the outer ring with the runes, the star with the inner ring, the sign.
      this.light = {outer: this.square(), star: this.square(), sign: this.square()};
      this.gold = null;
      this.baked = this.stones.map(() => false);
      this.signBaked = this.stones.map(() => false);
    }

    // The pulse of the circle: how much of it is lit and how fast its rings turn. They start to turn when
    // everyone is here.
    step(dt) {
      const s = this.scene, n = s.players.length, finale = s.phase === 'finale', ft = finale ? s.time - s.phaseStart : 0;
      this.energy += (s.lit.size / n - this.energy) * (1 - Math.exp(-dt / 900));
      const pace = finale ? (ft < 4200 ? 1 : .16) : this.revealed(2600) * .2;
      this.pace += (pace - this.pace) * (1 - Math.exp(-dt / 700));
      if (!s.reduced) this.spin += dt * this.pace * .0011;
    }

    // A sheet the size of the circle, drawn in its units: (0, 0) is the centre.
    square() {
      const s = this.scene, size = Math.max(2, Math.ceil(this.half * 2 * s.unit * s.ratio)), k = size / (this.half * 2);
      const c = canvas(size), ctx = c.getContext('2d');
      ctx.setTransform(k, 0, 0, k, size / 2, size / 2);
      return {canvas: c, ctx};
    }

    // The same sheet in one colour: light that has burnt to gold.
    gilded(sheet) {
      const out = this.square(), h = this.half;
      out.ctx.drawImage(sheet.canvas, -h, -h, h * 2, h * 2);
      out.ctx.globalCompositeOperation = 'source-in';
      out.ctx.fillStyle = GILT; out.ctx.fillRect(-h, -h, h * 2, h * 2);
      return out;
    }

    // Everything drawn by `fn` lies flat on the circle: in its units, as far as a ring of radius r is seen.
    flat(ctx, v, r, h, turn, roll, fn) {
      const e = oval(v, r);
      ctx.save();
      ctx.translate(0, e.y - h * Math.sqrt(1 - v.tilt * v.tilt));
      ctx.rotate(roll); ctx.scale(e.a / r, e.b / r); ctx.rotate(turn);
      fn(ctx);
      ctx.restore();
    }
    // The same for one point.
    flatPoint(v, r, p, turn = 0) {
      const e = oval(v, r), c = Math.cos(turn), sn = Math.sin(turn);
      return {x: (p.x * c - p.y * sn) * e.a / r, y: e.y + (p.x * sn + p.y * c) * e.b / r};
    }

    // ---- Painted once -------------------------------------------------------------------------------
    paintHall() {
      const s = this.scene, u = s.unit, sheet = this.sheet(), ctx = sheet.ctx, rand = rng(3407), sp = this.sprites;
      const X = s.width / 2 / u + 2, Y = s.height / 2 / u + 2, WALL = 960;
      const P = (r, a, h = -STEP) => project(FLOOR, Math.cos(a) * r, Math.sin(a) * r, h);
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      ctx.lineJoin = 'round'; ctx.lineCap = 'round';

      // The wall of the rotunda.
      const wall = ctx.createLinearGradient(0, -460, 0, 20);
      wall.addColorStop(0, '#04070d'); wall.addColorStop(.45, '#0a131d'); wall.addColorStop(1, '#15252f');
      ctx.fillStyle = wall; ctx.fillRect(-X, -Y, X * 2, Y * 2);
      const deg = Math.PI / 180, high = 452;
      // Niches between the columns; in the middle ones the wall has fallen out, and the night stands there.
      for (let k = -5; k <= 5; k++) {
        const mid = -Math.PI / 2 + k * 15 * deg, left = P(WALL, mid - 5.1 * deg), right = P(WALL, mid + 5.1 * deg), base = P(WALL, mid);
        const w = right.x - left.x, x0 = left.x, top = base.y - 268 * base.p, spring = top + w * .5, open = Math.abs(k) <= 1 || Math.abs(k) === 3;
        const niche = d => { ctx.beginPath(); ctx.moveTo(x0 - d, left.y); ctx.lineTo(x0 - d, spring); ctx.arc(x0 + w / 2, spring, w / 2 + d, Math.PI, TAU); ctx.lineTo(x0 + w + d, right.y); ctx.closePath(); };
        ctx.fillStyle = '#1b2d38'; niche(9); ctx.fill();
        ctx.fillStyle = '#0a1219'; niche(4); ctx.fill();
        ctx.save(); niche(0); ctx.clip();
        if (open) {
          const night = ctx.createLinearGradient(0, top, 0, base.y);
          night.addColorStop(0, '#0a1a35'); night.addColorStop(.6, '#1f4a66'); night.addColorStop(1, '#4d8794');
          ctx.fillStyle = night; ctx.fillRect(x0, top - 8, w, base.y - top + 30);
          for (let j = 0; j < 16; j++) { ctx.fillStyle = `rgba(226,240,255,${(.3 + rand() * .6).toFixed(2)})`; ctx.beginPath(); ctx.arc(x0 + rand() * w, top + rand() * (base.y - top) * .55, .5 + rand() * .9, 0, TAU); ctx.fill(); }
          ctx.fillStyle = '#0b1b26';                                         // firs outside
          for (let x = x0 - 6; x < x0 + w + 10; x += 9 + rand() * 8) {
            const hh = 40 + rand() * 62, y = base.y + 4;
            ctx.beginPath();
            for (let q = 0; q < 4; q++) { const b = y - q * hh * .22, half = hh * .2 * (1 - q * .2); ctx.moveTo(x - half, b); ctx.lineTo(x, b - hh * .38); ctx.lineTo(x + half, b); ctx.closePath(); }
            ctx.fill();
          }
          this.glow(sp.soft.blue, x0 + w / 2, base.y - 6, w * .8, .34, ctx); ctx.globalAlpha = 1;
        } else {
          const dark = ctx.createLinearGradient(0, top, 0, base.y);
          dark.addColorStop(0, '#020407'); dark.addColorStop(1, '#0c1820');
          ctx.fillStyle = dark; ctx.fillRect(x0, top - 8, w, base.y - top + 30);
          // someone's statue, long without a face
          ctx.fillStyle = '#16262f';
          const cx = x0 + w / 2, foot = base.y - 2, z = base.p * 1.06;
          ctx.fillRect(cx - 27 * z, foot - 18 * z, 54 * z, 22 * z);
          ctx.beginPath(); ctx.moveTo(cx - 22 * z, foot - 18 * z); ctx.quadraticCurveTo(cx - 27 * z, foot - 96 * z, cx - 13 * z, foot - 126 * z); ctx.lineTo(cx + 13 * z, foot - 126 * z); ctx.quadraticCurveTo(cx + 27 * z, foot - 96 * z, cx + 22 * z, foot - 18 * z); ctx.closePath(); ctx.fill();
          ctx.beginPath(); ctx.ellipse(cx, foot - 138 * z, 11 * z, 15 * z, 0, 0, TAU); ctx.fill();
          ctx.fillStyle = 'rgba(160,206,226,.13)'; ctx.fillRect(cx - 24 * z, foot - 18 * z, 3 * z, 18 * z);
          ctx.beginPath(); ctx.ellipse(cx - 4 * z, foot - 140 * z, 5 * z, 12 * z, .2, 0, TAU); ctx.fill();
        }
        ctx.restore();
      }
      // The columns; some have broken off, and their pieces lie at the foot.
      const columns = Array.from({length: 12}, (_, k) => ({a: -Math.PI / 2 + (k - 5.5) * 15 * deg, cut: [0, 0, .46, 0, 0, 0, 0, 0, 0, .62, 0, 0][k]}));
      for (const c of columns) {
        const b = P(WALL - 22, c.a), z = b.p, w = 29 * z, top = b.y - high * z * (c.cut || 1);
        const body = ctx.createLinearGradient(b.x - w, 0, b.x + w, 0), inner = b.x < 0 ? 1 : 0;      // the side that looks at the moonbeam is lighter
        body.addColorStop(inner ? 1 : 0, '#4a6a78'); body.addColorStop(inner ? .72 : .28, '#2c434f'); body.addColorStop(inner ? .25 : .75, '#14222b'); body.addColorStop(inner ? 0 : 1, '#0a1219');
        ctx.fillStyle = 'rgba(0,0,0,.5)'; ctx.beginPath(); ctx.ellipse(b.x, b.y + 2, w * 1.9, 11 * z, 0, 0, TAU); ctx.fill();
        ctx.fillStyle = body;
        ctx.beginPath(); ctx.moveTo(b.x - w, b.y);
        if (c.cut) { ctx.lineTo(b.x - w, top + 16); ctx.lineTo(b.x - w * .5, top - 4); ctx.lineTo(b.x - w * .12, top + 13); ctx.lineTo(b.x + w * .4, top - 15); ctx.lineTo(b.x + w, top + 8); } else { ctx.lineTo(b.x - w * .88, top); ctx.lineTo(b.x + w * .88, top); }
        ctx.lineTo(b.x + w, b.y); ctx.closePath(); ctx.fill();
        ctx.strokeStyle = 'rgba(0,0,0,.26)'; ctx.lineWidth = 1.3;            // flutes
        for (const q of [-.62, -.3, .02, .34, .64]) { ctx.beginPath(); ctx.moveTo(b.x + q * w, b.y - 14 * z); ctx.lineTo(b.x + q * w * .9, top + 20); ctx.stroke(); }
        ctx.strokeStyle = 'rgba(0,0,0,.34)'; ctx.lineWidth = 1.5;            // drums
        for (let y = b.y - 92 * z; y > top + 20; y -= (84 + rand() * 20) * z) { ctx.beginPath(); ctx.moveTo(b.x - w, y); ctx.quadraticCurveTo(b.x, y + 5, b.x + w, y); ctx.stroke(); }
        ctx.fillStyle = body;
        ctx.fillRect(b.x - w * 1.3, b.y - 12 * z, w * 2.6, 14 * z); ctx.fillRect(b.x - w * 1.14, b.y - 20 * z, w * 2.28, 9 * z);
        if (!c.cut) { ctx.fillRect(b.x - w * 1.12, top - 6 * z, w * 2.24, 12 * z); ctx.fillRect(b.x - w * 1.36, top - 24 * z, w * 2.72, 19 * z); }
        ctx.fillStyle = 'rgba(176,220,238,.2)'; ctx.fillRect(b.x - w * 1.3, b.y - 12 * z, w * 2.6, 1.4);
      }
      // The ring of beams the columns carry; over it the vault is lost in the dark.
      for (const [h0, h1, color] of [[high + 18, high + 74, '#101c25'], [high + 70, high + 78, '#27404c']]) {
        ctx.fillStyle = color; ctx.beginPath();
        for (let k = 0; k <= 60; k++) { const a = -Math.PI + (k / 60) * Math.PI, p = P(WALL - 26, a, h0); if (k) ctx.lineTo(p.x, p.y); else ctx.moveTo(p.x, p.y); }
        for (let k = 60; k >= 0; k--) { const p = P(WALL - 26, -Math.PI + (k / 60) * Math.PI, h1); ctx.lineTo(p.x, p.y); }
        ctx.closePath(); ctx.fill();
      }

      // The floor: rings of slabs around the dais.
      ctx.fillStyle = '#070c11'; ctx.beginPath();
      for (let k = 0; k <= 80; k++) { const p = P(WALL, -Math.PI + k / 80 * Math.PI); if (k) ctx.lineTo(p.x, p.y); else { ctx.moveTo(-X, p.y); ctx.lineTo(p.x, p.y); } }
      ctx.lineTo(X, P(WALL, 0).y); ctx.lineTo(X, Y); ctx.lineTo(-X, Y); ctx.closePath(); ctx.fill();
      const rows = [448, 540, 640, 748, 862, 952, 1090, 1230, 1380, 1540, 1700];
      for (let r = 0; r < rows.length - 1; r++) {
        const r0 = rows[r] + 2, r1 = rows[r + 1] - 2, count = Math.round(r0 * TAU / 128), turn = rand() * TAU, cuts = Array.from({length: count}, (_, k) => turn + (k + (rand() - .5) * .4) / count * TAU);
        for (let k = 0; k < count; k++) {
          const a0 = cuts[k] + 2 / r0, a1 = (k + 1 < count ? cuts[k + 1] : cuts[0] + TAU) - 2 / r0, poly = [];
          const back = Math.sin((a0 + a1) / 2) < 0;
          if (back && r0 > WALL - 90) continue;
          if (Math.max(Math.sin(a0), Math.sin(a1)) * r1 * FLOOR.depth > .8) continue;
          for (let j = 0; j <= 5; j++) poly.push(P(r0, mix(a0, a1, j / 5)));
          for (let j = 5; j >= 0; j--) poly.push(P(r1, mix(a0, a1, j / 5)));
          if (poly.every(p => p.y > Y || Math.abs(p.x) > X)) continue;
          const near = 1 / (1 + Math.pow((r0 - 448) / 420, 2)), v = (17 + rand() * 13) * (.62 + .9 * near), c = tone(v), m = Geo.centroid(poly);
          const face = ctx.createLinearGradient(m.x, m.y - 24, m.x, m.y + 24);
          face.addColorStop(0, rgb(c.map(q => q * 1.22))); face.addColorStop(1, rgb(c.map(q => q * .8)));
          ctx.fillStyle = face; this.shape(poly, ctx); ctx.fill();
          ctx.strokeStyle = `rgba(176,220,238,${(.05 + .1 * near).toFixed(3)})`; ctx.lineWidth = 1;      // the far edge catches the light
          ctx.beginPath(); poly.slice(back ? 6 : 0, back ? 12 : 6).forEach((p, j) => j ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)); ctx.stroke();
          if (rand() < .22) {                                                 // a crack
            let x = m.x + (rand() - .5) * 30, y = m.y - 6;
            ctx.strokeStyle = 'rgba(0,0,0,.5)'; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(x, y);
            for (let j = 0; j < 4; j++) { x += (rand() - .5) * 34; y += 3 + rand() * 6; ctx.lineTo(x, y); }
            ctx.stroke();
          }
          if (rand() < .13) { ctx.fillStyle = 'rgba(52,104,84,.24)'; ctx.beginPath(); ctx.ellipse(m.x + (rand() - .5) * 40, m.y, 16 + rand() * 22, 5 + rand() * 7, 0, 0, TAU); ctx.fill(); }      // moss
        }
      }
      const rubble = (x, y, z, count) => {
        for (let k = 0; k < count; k++) {
          const cx = x + (rand() - .5) * 120 * z, cy = y + rand() * 26 * z, r = (4 + rand() * 15) * z, poly = Array.from({length: 6}, (_, j) => { const p = polar(r * (.7 + rand() * .5), j / 6 * TAU); return {x: cx + p.x, y: cy + p.y * .66}; });
          ctx.fillStyle = 'rgba(0,0,0,.4)'; ctx.beginPath(); ctx.ellipse(cx + 2, cy + r * .5, r * 1.1, r * .34, 0, 0, TAU); ctx.fill();
          ctx.fillStyle = rgb(tone(26 + rand() * 18)); this.shape(poly, ctx); ctx.fill();
          ctx.strokeStyle = 'rgba(176,220,238,.2)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(poly[3].x, poly[3].y); ctx.lineTo(poly[4].x, poly[4].y); ctx.lineTo(poly[5].x, poly[5].y); ctx.stroke();
        }
      };
      for (const c of columns) if (c.cut) { const b = P(WALL - 60, c.a); rubble(b.x, b.y, b.p, 9); }
      rubble(-560, 352, 1.3, 5); rubble(640, 380, 1.4, 6);

      // The dais: its side, its top, the carved circle.
      const low = oval({...FLOOR, cy: FLOOR.cy + STEP}, 446), up = oval(FLOOR, 446), side = ctx.createLinearGradient(0, FLOOR.cy, 0, up.y + up.b + STEP);
      ctx.fillStyle = 'rgba(0,0,0,.55)'; ctx.beginPath(); ctx.ellipse(0, low.y + 7, low.a + 12, low.b + 6, 0, 0, TAU); ctx.fill();
      side.addColorStop(0, '#0c151b'); side.addColorStop(1, '#263c47');
      ctx.fillStyle = side; ctx.beginPath(); ctx.ellipse(0, low.y, low.a, low.b, 0, 0, TAU); ctx.fill();
      this.flat(ctx, FLOOR, 446, 0, 0, 0, c => {
        const top = c.createRadialGradient(0, -20, 20, 0, 0, 446);
        top.addColorStop(0, '#2c4452'); top.addColorStop(.6, '#1e303b'); top.addColorStop(1, '#16242d');
        c.fillStyle = top; c.beginPath(); c.arc(0, 0, 446, 0, TAU); c.fill();
        c.save(); c.clip();
        for (let k = 0; k < 1700; k++) {
          const p = polar(Math.sqrt(rand()) * 446, rand() * TAU);
          c.fillStyle = k % 2 ? `rgba(0,0,0,${(.05 + rand() * .13).toFixed(3)})` : `rgba(190,226,240,${(.015 + rand() * .05).toFixed(3)})`;
          c.beginPath(); c.arc(p.x, p.y, .7 + rand() * 2.6, 0, TAU); c.fill();
        }
        c.strokeStyle = 'rgba(0,0,0,.4)'; c.lineWidth = 2;                     // the joints of the slab
        for (const r of [CORE - 12, 418]) { c.beginPath(); c.arc(0, 0, r, 0, TAU); c.stroke(); }
        for (let k = 0; k < 12; k++) { const a = (k + .5) / 12 * TAU, p = polar(418, a), q = polar(446, a); c.beginPath(); c.moveTo(p.x, p.y); c.lineTo(q.x, q.y); c.stroke(); }
        for (let k = 0; k < 9; k++) {                                          // cracks
          let a = rand() * TAU, p = polar(440, a);
          c.strokeStyle = 'rgba(0,0,0,.5)'; c.lineWidth = 1.4 + rand() * 1.4; c.beginPath(); c.moveTo(p.x, p.y);
          for (let j = 0, r = 440; j < 6; j++) { r -= 20 + rand() * 40; a += (rand() - .5) * .2; p = polar(r, a); c.lineTo(p.x, p.y); }
          c.stroke();
        }
        c.restore();
        c.strokeStyle = 'rgba(190,232,246,.34)'; c.lineWidth = 2.4; c.beginPath(); c.arc(0, 0, 444.5, 0, TAU); c.stroke();
        // The carving: a dark groove with old pale chalk in it.
        for (const [dy, color, k] of [[0, 'rgb(3,8,12)', 1.9], [-1, 'rgb(150,206,220)', .62]]) {
          c.save(); c.translate(0, dy);
          for (const [r, w] of [[R, 4], [R - 9, 1.8], [RIN, 3.2], [CORE, 3.2], [CORE - 7, 1.4]]) this.line(arc(r, 0, TAU), w * k, color, k < 1 ? .5 : .62, c);
          for (const rune of this.carved) this.rune(c, rune, (R + RIN) / 2 - 4, 1.18, 2.4 * k, color, k < 1 ? .55 : .62);
          this.stones.forEach((_, i) => { for (const run of this.facets(i, 1)) this.line(run, 2.6 * k, color, k < 1 ? .42 : .55, c); });
          c.restore();
        }
        c.globalAlpha = 1;
      });

      // The braziers.
      for (const [x, y] of FIRE) {
        ctx.fillStyle = 'rgba(0,0,0,.5)'; ctx.beginPath(); ctx.ellipse(x, y + 72, 42, 11, 0, 0, TAU); ctx.fill();
        ctx.strokeStyle = '#1a2026'; ctx.lineWidth = 6;
        for (const dx of [-26, 0, 26]) { ctx.beginPath(); ctx.moveTo(x + dx * .4, y + 14); ctx.quadraticCurveTo(x + dx * .5, y + 46, x + dx, y + (dx ? 70 : 78)); ctx.stroke(); }
        ctx.strokeStyle = 'rgba(255,170,90,.55)'; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.moveTo(x - 12, y + 16); ctx.quadraticCurveTo(x - 14, y + 46, x - 27, y + 68); ctx.stroke();
        const iron = ctx.createLinearGradient(0, y - 6, 0, y + 22);
        iron.addColorStop(0, '#7a4c2c'); iron.addColorStop(.35, '#3a2c26'); iron.addColorStop(1, '#14181d');
        ctx.fillStyle = iron; ctx.beginPath(); ctx.moveTo(x - 34, y - 6); ctx.quadraticCurveTo(x - 26, y + 24, x, y + 24); ctx.quadraticCurveTo(x + 26, y + 24, x + 34, y - 6); ctx.closePath(); ctx.fill();
        ctx.fillStyle = '#1b0f08'; ctx.beginPath(); ctx.ellipse(x, y - 6, 34, 8, 0, 0, TAU); ctx.fill();
        ctx.fillStyle = '#c2521b';
        for (let k = 0; k < 9; k++) { ctx.beginPath(); ctx.arc(x - 24 + k * 6, y - 6 + (k % 3) * 2 - 2, 3.4, 0, TAU); ctx.fill(); }
      }
      ctx.restore();
      const far = Math.hypot(s.width, s.height) / 2, dim = ctx.createRadialGradient(s.cx, s.cy + 60 * u, far * .42, s.cx, s.cy + 30 * u, far);
      dim.addColorStop(0, 'rgba(0,2,6,0)'); dim.addColorStop(1, 'rgba(0,2,6,.78)');
      ctx.fillStyle = dim; ctx.fillRect(0, 0, s.width, s.height);
      return sheet;
    }

    // A standing stone: rough, a little narrower to the top, with a rune cut into its face. Beside it — the rune
    // as light and the stone as the light of its player falls on it.
    paintStone(st, i) {
      const s = this.scene, k = s.unit * s.ratio * 1.15, pad = 14, w = SW + pad * 2, h = SH + pad * 2, rand = rng(907 + i * 37);
      const make = () => { const c = canvas(Math.max(2, Math.ceil(w * k)), Math.max(2, Math.ceil(h * k))), ctx = c.getContext('2d'); ctx.setTransform(k, 0, 0, k, w / 2 * k, (h - pad) * k); ctx.lineJoin = 'round'; ctx.lineCap = 'round'; return {canvas: c, ctx}; };
      const body = make(), ctx = body.ctx, top = SH - 4, kind = i % 4, outline = [];
      const half = q => (SW / 2 - 3) * (1 - .24 * q - (q > .82 ? Math.pow((q - .82) / .18, 2) * [.4, .24, .52, .3][kind] : 0));      // q — how high, 0–1
      for (let q = 0; q <= 1.001; q += .1) outline.push({x: -half(q) + (rand() - .5) * 6, y: -top * Math.min(1, q) * (q > .99 ? .97 : 1)});
      outline.push({x: [-6, 10, 2, -12][kind], y: -top - 3});
      for (let q = 1; q >= -.001; q -= .1) outline.push({x: half(q) + (rand() - .5) * 6, y: -top * Math.max(0, q) * (q > .99 ? [.93, .99, .96, .9][kind] : 1)});
      const face = ctx.createLinearGradient(-SW / 2, -SH, SW / 2, 0);
      face.addColorStop(0, '#5d7f8e'); face.addColorStop(.35, '#3b5563'); face.addColorStop(.75, '#22343f'); face.addColorStop(1, '#131f27');
      this.shape(outline, ctx); ctx.fillStyle = face; ctx.fill();
      ctx.save(); ctx.clip();
      for (let j = 0; j < 260; j++) {
        const x = (rand() - .5) * SW, y = -rand() * SH;
        ctx.fillStyle = j % 2 ? `rgba(0,0,0,${(.06 + rand() * .13).toFixed(3)})` : `rgba(190,226,240,${(.03 + rand() * .07).toFixed(3)})`;
        ctx.beginPath(); ctx.arc(x, y, .6 + rand() * 2.4, 0, TAU); ctx.fill();
      }
      for (let j = 0; j < 5; j++) {            // layers and chips
        const y = -SH * (.08 + rand() * .86), x = (rand() < .5 ? -1 : 1) * SW * .5;
        ctx.strokeStyle = 'rgba(0,0,0,.36)'; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x * .5, y + 6 + rand() * 8); ctx.lineTo(x * .12, y + rand() * 12); ctx.stroke();
      }
      ctx.fillStyle = 'rgba(58,112,88,.42)';    // moss at the foot
      for (let j = 0; j < 12; j++) { ctx.beginPath(); ctx.ellipse((rand() - .5) * SW, -rand() * rand() * 46, 5 + rand() * 10, 3 + rand() * 5, 0, 0, TAU); ctx.fill(); }
      const shade = ctx.createLinearGradient(0, -60, 0, 0);
      shade.addColorStop(0, 'rgba(0,0,0,0)'); shade.addColorStop(1, 'rgba(0,0,0,.5)');
      ctx.fillStyle = shade; ctx.fillRect(-SW, -60, SW * 2, 64);
      ctx.strokeStyle = 'rgba(190,232,246,.5)'; ctx.lineWidth = 4; ctx.beginPath(); outline.slice(2, 16).forEach((p, j) => j ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)); ctx.stroke();      // the moon on the top edge
      ctx.restore();
      const cut = st.glyph.map(run => run.map(([x, y]) => ({x: x * 3.9, y: y * 3.9 - SH * .56})));
      for (const [dx, dy, color, lw] of [[1.2, 1.4, 'rgba(176,220,238,.34)', 6], [0, 0, '#060c11', 6]]) for (const run of cut) this.line(run.map(p => ({x: p.x + dx, y: p.y + dy})), lw, color, 1, ctx);
      const rune = make(), hue = this.tint[i].hue;
      for (const [lw, a, color] of [[26, .07, rgb(hue)], [17, .13, rgb(hue)], [10, .42, rgb(hue)], [5.6, 1, this.tint[i].line], [2.4, 1, 'rgb(255,255,255)']]) for (const run of cut) this.line(run, lw, color, a, rune.ctx);
      const wash = make();
      wash.ctx.drawImage(body.canvas, -w / 2, -(h - pad), w, h);
      wash.ctx.globalCompositeOperation = 'source-in';
      const light = wash.ctx.createRadialGradient(0, -SH * .5, 8, 0, -SH * .4, SH * .66);
      light.addColorStop(0, rgb(hue, .62)); light.addColorStop(.6, rgb(hue, .26)); light.addColorStop(1, rgb(hue, .44));
      wash.ctx.fillStyle = light; wash.ctx.fillRect(-w, -h, w * 2, h * 2);
      return {stone: body.canvas, rune: rune.canvas, wash: wash.canvas, x: -w / 2, y: -(h - pad), w, h};
    }

    // Ivy that hangs from the broken vault, dark against the hall; it sways about its top.
    paintVine(v) {
      const s = this.scene, k = s.unit * s.ratio, w = 64, c = canvas(Math.max(2, Math.ceil(w * k)), Math.max(2, Math.ceil((v.len + 14) * k))), ctx = c.getContext('2d'), rand = rng(v.seed);
      ctx.setTransform(k, 0, 0, k, w / 2 * k, 0);
      const at = q => ({x: Math.sin(q * 5 + v.p) * 9 * q, y: q * v.len}), stem = Array.from({length: 25}, (_, j) => at(j / 24));
      this.line(stem, 2.6, '#13262a', 1, ctx);
      for (let y = 6; y < v.len; y += 5 + rand() * 5) {
        const p = at(y / v.len), side = rand() < .5 ? -1 : 1, size = 5 + rand() * 6;
        ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(side * (.7 + rand() * .6));
        ctx.fillStyle = ['#2c5750', '#1b3a39', '#12292b'][Math.floor(rand() * 3)];
        ctx.beginPath(); ctx.moveTo(0, 0); ctx.quadraticCurveTo(size * .8, size * .7, 0, size * 2.1); ctx.quadraticCurveTo(-size * .8, size * .7, 0, 0); ctx.fill();
        ctx.restore();
      }
      return {canvas: c, w, h: v.len + 14};
    }

    // ---- The circle --------------------------------------------------------------------------------------
    // One rune of the ring: its top looks out of the circle.
    rune(ctx, rune, r, size, width, color, alpha) {
      const cos = Math.cos(rune.a), sin = Math.sin(rune.a);
      for (const run of rune.glyph) this.line(run.map(([x, y]) => ({x: cos * (r - y * size) - sin * x * size, y: sin * (r - y * size) + cos * x * size})), width, color, alpha, ctx);
    }

    // The player's share of the star band: their vertex with a little circle and what runs from it, `q` (0–1) far.
    facets(i, q) {
      const st = this.stones[i], share = st.to - st.from, tip = polar(STAR, st.mid), out = [];
      for (const side of [-1, 1]) {
        const next = polar(STAR, st.mid + side * share), far = q * .5, a = 17 / Math.hypot(next.x - tip.x, next.y - tip.y);
        if (far > a) out.push([{x: mix(tip.x, next.x, a), y: mix(tip.y, next.y, a)}, {x: mix(tip.x, next.x, far), y: mix(tip.y, next.y, far)}]);
        const l = polar(STAR, st.from), r = polar(STAR, st.to), end = side < 0 ? l : r, m = {x: (l.x + r.x) / 2, y: (l.y + r.y) / 2};      // the second polygon, turned by half a share
        out.push([m, {x: mix(m.x, end.x, q), y: mix(m.y, end.y, q)}]);
      }
      out.push(arc(14, 0, TAU * q).map(p => ({x: tip.x + p.x, y: tip.y + p.y})));
      return out;
    }

    // A line of light in the colour of player i.
    beamLine(ctx, pts, width, i) {
      const t = this.tint[i];
      this.line(pts, width * 5, t.deep, .1, ctx);
      this.line(pts, width * 2.6, t.deep, .34, ctx);
      this.line(pts, width, t.line, 1, ctx);
      this.line(pts, width * .42, 'rgb(255,255,255)', .85, ctx);
    }

    // The player's share of the rings, `q` (0–1) of it, from its middle to both sides.
    layShare(outer, star, i, q) {
      const st = this.stones[i], a0 = mix(st.mid, st.from, q), a1 = mix(st.mid, st.to, q);
      this.beamLine(outer, arc(R, a0, a1), 3.6, i);
      this.line(arc(R - 9, a0, a1), 1.5, this.tint[i].line, .8, outer);
      this.beamLine(outer, arc(RIN, a0, a1), 2.4, i);
      for (const rune of this.runes[i]) {
        if (rune.a < Math.min(a0, a1) - 1e-3 && rune.a + TAU > a1) continue;
        const a = rune.a > a1 ? rune.a - TAU : rune.a < a0 ? rune.a + TAU : rune.a;
        if (a < a0 || a > a1) continue;
        this.rune(outer, rune, (R + RIN) / 2 - 4, 1.18, 7, this.tint[i].deep, .3);
        this.rune(outer, rune, (R + RIN) / 2 - 4, 1.18, 2.3, 'rgb(255,255,255)', .95);
      }
      for (const m of this.marks[i]) {
        const a = [m.a - TAU, m.a, m.a + TAU].find(b => b >= a0 && b <= a1);
        if (a !== undefined) this.line([polar(R + 5, a), polar(R + (m.long ? 17 : 10), a)], 1.8, this.tint[i].line, .8, outer);
      }
      this.beamLine(star, arc(CORE, a0, a1), 2.4, i);
      this.line(arc(CORE - 7, a0, a1), 1.2, this.tint[i].line, .7, star);
      for (const run of this.facets(i, q)) this.beamLine(star, run, 2, i);
      return [polar(R, a0), polar(R, a1)];
    }

    layPart(ctx, run, i) {
      this.line(run, 15, this.tint[i].deep, .16, ctx);
      this.line(run, 7.4, CHALK, .34, ctx);
      this.line(run, 4.4, 'rgb(255,255,255)', 1, ctx);
    }

    // ---- The ceremony ---------------------------------------------------------------------------------
    arrive(i, t) {
      const s = this.scene;
      s.cue(t + 60, () => s.play(v => {
        v.noise(v.ctx.currentTime, 1.05, .05, 'lowpass', 90, 260, .3);                  // the stone stirs
        v.noise(v.ctx.currentTime, 1, .02, 'bandpass', 5200, 1100, .5, 1.3);            // the star falls
      }), true);
      s.cue(t + T.charge, () => s.play(v => {
        const now = v.ctx.currentTime;
        v.duckMusic();
        v.boom(0, .13);
        v.noise(now, .7, .07, 'lowpass', 900, 160, .35);                                // it tears itself off the floor
        for (let k = 0; k < 5; k++) v.noise(now + .12 + k * .09, .05, .02, 'bandpass', 2300 + (k % 3) * 700, 1600, .25, 3);      // crumbs
        v.tlink(i, .95, .04);
      }));
      s.cue(t + FILL_AT, () => s.play(v => { v.noise(v.ctx.currentTime, .9, .016, 'bandpass', 1400, 4600, .5, 1.5); for (let k = 1; k <= 3; k++) v.tlink(i + k * 2, .16, k * .17, 1); }), true);
      this.signCue(i, 0, () => s.play(v => { v.noise(v.ctx.currentTime, .5, .02, 'bandpass', 900, 3800, .5, 1.4); v.tlink(i, .4, FLY / 1000, 1); }));
    }

    startFinale(t) {
      const s = this.scene;
      s.cue(t + 250, () => s.play(v => v.noise(v.ctx.currentTime, 3.6, .05, 'lowpass', 70, 420, .5)), true);      // the rings come apart
      s.cue(t + F.morph, () => s.play(v => {
        v.boom(0, .16);
        v.noise(v.ctx.currentTime, 2.6, .03, 'bandpass', 240, 1500, .6, .9);                                        // the circle rises
        for (let k = 0; k < 7; k++) v.tlink(k * 2, .22, .3 + k * .3, 1);
      }), true);
    }

    // How the circle stands now: 0 — on the floor, 1 — facing the party.
    risen(ft) {
      if (this.scene.phase !== 'finale') return 0;
      return this.scene.reduced ? (ft >= 1700 ? 1 : 0) : easeInOut((ft - F.morph) / F.morphLength);
    }

    // Stone i: where its foot is, how it is turned, how large it is, how bright its rune is.
    pose(i, ft, k) {
      const s = this.scene, t = s.time, st = this.stones[i], foot = this.feet[i], age = this.age(i), reduced = s.reduced;
      const up = age < 0 ? 0 : reduced ? ease((age - 400) / 700) : backOut((age - T.charge) / 800) * (age >= T.charge ? 1 : 0);
      let hover = 27 * up + (reduced || up <= 0 ? 0 : Math.sin(t / 1150 + st.bob) * 4.5 * clamp01((age - T.charge) / 1500)), shake = 0, lean = st.lean * (1 - up), rune = 0;
      if (age < 0) {      // a stone that waits: its rune breathes, and now and then the stone stirs
        rune = reduced ? .1 : .07 + .06 * Math.sin(t / 1300 + st.bob);
        const left = s.players.length - s.lit.size, b = beat(t, left === 1 ? 3600 : 6200, 17);
        const waiting = this.stones.map((_, j) => j).filter(j => this.age(j) < 0), chosen = waiting[Math.floor(b.rand() * waiting.length)];
        if (!reduced && chosen === i && b.ms > 0 && b.ms < 1500) { const q = Math.sin(Math.PI * b.ms / 1500); shake = 1.1 * q; rune += .5 * q; }
      } else if (!reduced && age < T.charge) { const q = age / T.charge; shake = 3.2 * q * q; rune = .1 + .5 * q * q; } else rune = reduced ? up : 1;
      if (s.phase === 'finale' && !reduced) hover += 26 * easeInOut(ft / 1500);
      const jitter = shake ? Math.sin(t / 17 + i) * shake : 0, z = foot.p * st.big;
      let x = foot.x + jitter, y = foot.y - hover * foot.p, turn = lean + jitter * .004, size = z;
      if (k > 0) {        // in the finale the stones become a crown around the risen circle
        const p = polar(350, st.a), out = st.a + Math.PI / 2, half = SH * .26;
        const tx = p.x - Math.cos(st.a) * half, ty = RISEN.cy + p.y - Math.sin(st.a) * half, arch = Math.sin(Math.PI * k) * 60;
        x = mix(x, tx, k); y = mix(y, ty, k) - arch; turn = mix(turn, out, k); size = mix(size, .52, k);
      }
      return {x, y, turn, size, rune, up, hover, shake, age};
    }

    drawStone(i, at, level) {
      const ctx = this.ctx, b = this.body[i], st = this.stones[i], s = this.scene;
      ctx.save();
      ctx.translate(at.x, at.y); ctx.rotate(at.turn); ctx.scale(at.size, at.size);
      ctx.globalAlpha = level; ctx.drawImage(b.stone, b.x, b.y, b.w, b.h);
      ctx.globalCompositeOperation = 'lighter';
      ctx.globalAlpha = level * Math.min(1, at.up) * .75; ctx.drawImage(b.wash, b.x, b.y, b.w, b.h);
      ctx.globalAlpha = level * Math.min(1, at.rune * (s.reduced ? 1 : .9 + .1 * Math.sin(s.time / 640 + st.bob))); ctx.drawImage(b.rune, b.x, b.y, b.w, b.h);
      ctx.restore();
      ctx.globalAlpha = 1;
    }

    // Splinters torn off with the stone turn slowly around it; `front` — those on the near side.
    drawShards(i, at, front) {
      if (at.up <= .05 || this.scene.reduced) return;
      const ctx = this.ctx, t = this.scene.time / 1000;
      for (const sh of this.stones[i].shards) {
        const a = sh.a + t * sh.v, d = Math.sin(a);
        if (d > 0 !== front) continue;
        const x = Math.cos(a) * sh.r, y = -sh.h * Math.min(1, at.up) - Math.sin(t * .8 + sh.a * 3) * 5 + d * 9, c = Math.cos(at.turn), sn = Math.sin(at.turn), z = at.size;
        ctx.save();
        ctx.translate(at.x + (x * c - y * sn) * z, at.y + (x * sn + y * c) * z); ctx.rotate(t * sh.spin + sh.a); ctx.scale(z * (1 + d * .16), z * (1 + d * .16));
        ctx.fillStyle = '#2b414d'; this.shape(sh.poly, ctx); ctx.fill();
        ctx.strokeStyle = this.tint[i].line; ctx.globalAlpha = .5; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(sh.poly[0].x, sh.poly[0].y); ctx.lineTo(sh.poly[1].x, sh.poly[1].y); ctx.lineTo(sh.poly[2].x, sh.poly[2].y); ctx.stroke();
        ctx.restore();
      }
      ctx.globalAlpha = 1;
    }

    draw(ft) {
      const s = this.scene, ctx = this.ctx, u = s.unit, t = s.time, reduced = s.reduced, finale = s.phase === 'finale';
      const n = s.players.length, sp = this.sprites, o = this.o, X = s.width / 2 / u + 2, Y = s.height / 2 / u + 2, h = this.half;
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      ctx.drawImage(this.back.canvas, 0, 0, s.width, s.height);
      const k = this.risen(ft), rise = finale ? ease((ft - 300) / 3200) : 0, power = this.energy;
      const view = k <= 0 ? FLOOR : {tilt: mix(FLOOR.tilt, RISEN.tilt, k), depth: mix(FLOOR.depth, 0, k), cy: mix(FLOOR.cy, RISEN.cy, k) - Math.sin(Math.PI * k) * 46, size: mix(1, RISEN.size, k)};
      const swap = !finale || !reduced ? 1 : ft < 1700 ? 1 - ease((ft - 1100) / 600) : ease((ft - 1700) / 600);      // without motion the circle fades over instead of rising
      const ages = s.players.map((_, i) => this.age(i)), signs = s.players.map((_, i) => this.signAge(i)), poses = this.stones.map((_, i) => this.pose(i, ft, k));
      const moon = (reduced ? .8 : .74 + .16 * Math.sin(t / 3700) + .1 * Math.sin(t / 1570 + 2)) * (1 - .55 * rise);      // clouds pass over the vault

      ctx.save();
      ctx.translate(o.x, o.y); ctx.scale(u, u);
      // The moonbeam and its pool on the dais.
      ctx.globalCompositeOperation = 'lighter';
      const pool = oval(FLOOR, 330);
      ctx.globalAlpha = .34 * moon; ctx.drawImage(sp.soft.blue, -pool.a * 1.25, pool.y - pool.b * 1.5, pool.a * 2.5, pool.b * 3);
      for (const [w, a, lean] of [[430, .3, 0], [300, .26, .035], [520, .14, -.03]]) {
        ctx.save(); ctx.translate(0, -Y - 70); ctx.rotate(lean + (reduced ? 0 : Math.sin(t / 6100 + w) * .012));
        ctx.globalAlpha = a * moon; ctx.drawImage(this.mistSprites.moon, -w, 0, w * 2, Y + 70 + pool.y + pool.b * 2.2);
        ctx.restore();
      }
      // Fires of the braziers: their light on the wall and the floor.
      FIRE.forEach(([x, y], j) => {
        const f = reduced ? 0 : Math.sin(t / 87 + j * 2.3) * .5 + Math.sin(t / 211 + j) * .5;
        this.glow(sp.soft.ember, x, y - 30, 300 + 16 * f, (.3 + .04 * f) * (1 - .4 * rise));
        ctx.globalAlpha = .2 * (1 - .4 * rise); ctx.drawImage(sp.soft.ember, x - 200, y + 30, 400, 96);
      });
      ctx.restore();
      ctx.globalCompositeOperation = 'source-over';
      this.banks(this.fog, (1 - .5 * rise) * .9, this.mistSprites.fog);
      ctx.save();
      ctx.translate(o.x, o.y); ctx.scale(u, u);
      if (rise > 0) { ctx.globalAlpha = .5 * rise; ctx.fillStyle = '#020509'; ctx.fillRect(-X, -Y, X * 2, Y * 2); ctx.globalAlpha = 1; }

      // Shadows and the coloured light under the stones; the stones of the far side.
      const order = this.stones.map((_, i) => i).sort((a, b) => Math.sin(this.stones[a].a) - Math.sin(this.stones[b].a));
      for (const i of order) {
        const foot = this.feet[i], at = poses[i], flat = 1 - k;
        ctx.globalAlpha = (.62 - .2 * at.up) * flat; ctx.fillStyle = '#000';
        ctx.beginPath(); ctx.ellipse(foot.x, foot.y + 1, (44 - 5 * at.up) * foot.p, 12 * foot.p, 0, 0, TAU); ctx.fill();
        if (at.up <= 0) continue;
        ctx.globalCompositeOperation = 'lighter';
        ctx.globalAlpha = Math.min(1, .8 * at.up) * flat; ctx.drawImage(this.tint[i].soft, foot.x - 104 * foot.p, foot.y - 32 * foot.p, 208 * foot.p, 64 * foot.p);
        this.glow(this.tint[i].soft, foot.x, foot.y - 90 * foot.p, 176 * foot.p, .22 * at.up * flat);
        ctx.globalCompositeOperation = 'source-over';
      }
      const stone = i => {
        this.drawShards(i, poses[i], false);
        this.drawStone(i, poses[i], swap);
        this.drawShards(i, poses[i], true);
      };
      const far = i => k > .5 || Math.sin(this.stones[i].a) < .05;
      for (const i of order) if (far(i)) stone(i);

      // The circle. What is finished lies on the sheets, what is being laid is drawn stroke by stroke.
      if (k > 0) this.flat(ctx, view, R, 0, 0, 0, c => {       // the risen circle has a night of its own behind it
        const night = c.createRadialGradient(0, 0, 0, 0, 0, R + 24);
        night.addColorStop(0, 'rgba(2,6,14,.9)'); night.addColorStop(.86, 'rgba(2,6,14,.82)'); night.addColorStop(1, 'rgba(2,6,14,0)');
        c.globalAlpha = ease(k * 1.6) * swap; c.fillStyle = night; c.fillRect(-R - 24, -R - 24, (R + 24) * 2, (R + 24) * 2);
      });
      ctx.globalCompositeOperation = 'lighter';
      const turn = this.spin, part = finale && !reduced ? Math.sin(Math.PI * clamp01(k)) : 0, lift = reduced ? 0 : 10 * ease(this.revealed(2200)) + (finale ? 30 * easeInOut(ft / 1500) : 0);
      const layers = [
        {sheet: 'outer', r: (R + RIN) / 2, h: lift * .4, turn, roll: part * .34},
        {sheet: 'star', r: STAR, h: lift * 1.5, turn: -turn * 1.35, roll: -part * .5},
        {sheet: 'sign', r: CORE * .7, h: lift * .4, turn: 0, roll: 0}
      ];
      const quiet = finale ? ease((ft - (reduced ? 2700 : F.trace - 700)) / 900) : 0;      // while the gold is traced the mist calms down
      const mistLevel = (.15 + .37 * power + .2 * rise) * (1 - .3 * k) * (1 - .62 * quiet) * swap, gold = !finale ? 0 : reduced ? ease((ft - 1800) / 1200) : ease((ft - F.morph - 700) / 1900);
      for (const [speed, size, a] of [[.00011, 1, 1], [-.00007, .8, .7]]) this.flat(ctx, view, R * size, 6, reduced ? 0 : t * speed + turn * Math.sign(speed), 0, c => {
        c.globalAlpha = Math.min(1, mistLevel * a * (1 - gold)); c.drawImage(this.mistSprites.swirl, -R * size, -R * size, R * 2 * size, R * 2 * size);
        c.globalAlpha = Math.min(1, mistLevel * a * gold * .8); if (gold > 0) c.drawImage(this.mistSprites.gold, -R * size, -R * size, R * 2 * size, R * 2 * size);
      });
      // A glint runs round the carved rings, and the runes it passes wake for a moment — even when nobody has come.
      if (!reduced && !finale) for (const [r, speed, phase, a] of [[R, .00062, 0, 1], [CORE, -.00047, 2, .8], [R, .00062, Math.PI, .7]]) {
        const head = (t * speed + phase) % TAU, dir = Math.sign(speed), dim = (1 - .6 * power) * a;
        this.flat(ctx, view, r, 0, 0, 0, c => {
          for (let j = 0; j < 7; j++) this.line(arc(r, head - dir * j * .09, head - dir * (j + 1) * .09), 4.4 - j * .4, 'rgb(150,236,240)', (1 - j / 7) * .62 * dim, c);
          if (r === R) for (const rune of this.carved) {
            const behind = (((head - rune.a) % TAU) + TAU) % TAU;
            if (behind < .9) this.rune(c, rune, (R + RIN) / 2 - 4, 1.18, 2.6, 'rgb(170,244,246)', (1 - behind / .9) * .85 * dim);
          }
        });
        const p = this.flatPoint(view, r, polar(r, head));
        this.glow(sp.glow.teal, p.x, p.y, 34, .9 * dim); this.glow(sp.core, p.x, p.y, 2.4, .9 * dim);
      }
      const sheets = {outer: this.light.outer.ctx, star: this.light.star.ctx, sign: this.light.sign.ctx}, tips = [];
      for (let i = 0; i < n; i++) {
        if (!this.baked[i] && ages[i] >= (reduced ? 1600 : DONE)) { this.layShare(sheets.outer, sheets.star, i, 1); this.baked[i] = true; this.gold = null; }
        if (!this.signBaked[i] && signs[i] >= (reduced ? 1000 : SIGN_DONE)) { for (const run of this.inked[i]) this.layPart(sheets.sign, run, i); this.signBaked[i] = true; this.gold = null; }
      }
      if (gold > 0 && !this.gold) this.gold = {outer: this.gilded(this.light.outer), star: this.gilded(this.light.star), sign: this.gilded(this.light.sign)};
      const breathe = reduced ? 1 : .9 + .1 * Math.sin(t / 900), curtain = reduced ? 0 : (9 + 8 * power + 26 * rise) * (1 - k);
      for (const l of layers) {
        // the light stands over the floor like a low curtain: the same drawing again and again, higher and fainter
        for (let j = 6; j >= 0; j--) {
          if (j && curtain < 1) continue;
          const a = (j ? .2 * Math.pow(1 - j / 7, 1.3) : breathe) * swap;
          this.flat(ctx, view, l.r, l.h + j * curtain / 6, l.turn, l.roll, c => {
            if (gold < 1) { c.globalAlpha = a * (1 - gold); c.drawImage(this.light[l.sheet].canvas, -h, -h, h * 2, h * 2); }
            if (gold > 0) { c.globalAlpha = a * gold; c.drawImage(this.gold[l.sheet].canvas, -h, -h, h * 2, h * 2); }
          });
        }
      }
      for (let i = 0; i < n; i++) {
        if (ages[i] < 0) continue;
        const st = this.stones[i], q = this.baked[i] ? 0 : reduced ? ease((ages[i] - 700) / 900) : ease((ages[i] - FILL_AT) / FILL_LEN);
        if (q > 0) this.flat(ctx, view, (R + RIN) / 2, 0, 0, 0, c => { for (const p of this.layShare(c, c, i, q)) tips.push([i, this.flatPoint(view, (R + RIN) / 2, p)]); });
        // the light runs from the stone to the ring and along it to the middle of the share
        const run = (ages[i] - RUN_AT) / RUN_LEN;
        if (!reduced && run > 0 && run < 1.35) for (let j = 11; j >= 0; j--) {
          const e = easeInOut(clamp01(run - j * .025)), r = mix(STONES - 20, R, ease(e * 1.7)), a = mix(st.a, st.mid, ease((e - .3) / .7)), p = this.flatPoint(view, r, polar(r, a));
          this.glow(this.tint[i].glow, p.x, p.y, 34 - j * 2, (1 - j / 12) * .9 * clamp01((1.35 - run) / .35));
          if (!j) this.glow(sp.core, p.x, p.y, 4, clamp01((1.35 - run) / .35));
        }
        // the spark from the rune to the player's place in the sign, then the drawing of their part
        if (signs[i] < 0 || this.signBaked[i]) continue;
        const draw = reduced ? ease((signs[i] - 300) / 700) : ease((signs[i] - FLY) / DRAW_LEN), fly = signs[i] / FLY;
        if (draw > 0) this.flat(ctx, view, CORE * .7, 0, 0, 0, c => {
          for (const line of this.inked[i]) { const pts = partial(line, draw); this.layPart(c, pts, i); if (draw < 1) tips.push([i, this.flatPoint(view, CORE * .7, pts[pts.length - 1])]); }
        });
        if (!reduced && fly > 0 && fly < 1) {
          const to = this.flatPoint(view, CORE * .7, this.stars[i]), at = poses[i], from = {x: at.x, y: at.y - SH * .56 * at.size};
          for (let j = 10; j >= 0; j--) {
            const e = easeInOut(clamp01(fly - j * .022)), x = mix(from.x, to.x, e), y = mix(from.y, to.y, e) - Math.sin(Math.PI * e) * 120;
            this.glow(this.tint[i].glow, x, y, 32 - j * 2.2, (1 - j / 11) * .9);
            if (!j) this.glow(sp.core, x, y, 4, 1);
          }
        }
      }
      for (const [i, p] of tips) { if (reduced) break; this.glow(this.tint[i].glow, p.x, p.y, 36, .95); this.glow(sp.core, p.x, p.y, 3.2, 1); }
      // The players' places in the sign, once their part is there.
      if (!finale || k < 1) for (let i = 0; i < n; i++) {
        const on = signs[i] < 0 ? 0 : reduced ? ease((signs[i] - 300) / 700) : ease((signs[i] - FLY) / 200), since = signs[i] - FLY;
        if (on <= 0) continue;
        const p = this.flatPoint(view, CORE * .7, this.stars[i]), burst = reduced || since > 900 ? 0 : 1 - easeOut(since / 900);
        this.glow(this.tint[i].glow, p.x, p.y, 30 + 46 * burst, .9 * on * swap); this.glow(sp.core, p.x, p.y, 4, on * swap);
        if (burst > 0) this.glow(sp.spike, p.x, p.y, 40 + 110 * burst, burst * .8);
      }
      // In the finale a pillar of light stands on the circle, and the circle leaves it behind as it rises.
      if (finale && !reduced) {
        const pillar = ease((ft - 500) / 1300) * (1 - ease((ft - 2500) / 1300)), foot = oval(FLOOR, 300);
        if (pillar > 0) for (const [w, a] of [[1.2, .3], [.7, .26], [.3, .3]]) {
          ctx.globalAlpha = a * pillar * (.92 + .08 * Math.sin(t / 90 + w * 9));
          ctx.drawImage(this.mistSprites.pillar, -foot.a * w, foot.y - 640, foot.a * w * 2, 640 + foot.b * .5);
        }
      }
      // Sparks over the circle: the more of the party is here, the more of them rise.
      for (const e of this.embers) {
        const live = clamp01((.16 + .84 * power + rise - e.need) * 6);
        if (live <= 0) continue;
        const q = reduced ? e.q : (e.q + t / 1000 * e.v) % 1, a = e.a + (reduced ? 0 : t * .00005 + q * .5), rr = e.r * (1 - .25 * q * rise), p = project(view, Math.cos(a) * rr, Math.sin(a) * rr, q * (150 + 200 * rise));
        const own = this.stones.findIndex(st => ((a - st.from) % TAU + TAU) % TAU < st.to - st.from), on = own >= 0 && ages[own] >= DONE;
        this.glow(gold > .5 ? sp.glow.gold : on ? this.tint[own].glow : sp.glow.teal, p.x + (reduced ? 0 : Math.sin(t / 900 + e.p) * 7), p.y, e.size * (on || rise ? 6.4 : 5), Math.sin(Math.PI * q) * live * (reduced ? .5 : .8) * swap);
      }
      ctx.globalCompositeOperation = 'source-over';
      for (const i of order) if (!far(i)) stone(i);

      // An arrival: the star falls through the vault into the stone; the stone tears itself off the floor.
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < n; i++) {
        const age = ages[i], at = poses[i], heart = {x: at.x + Math.sin(at.turn) * SH * .56 * at.size, y: at.y - Math.cos(at.turn) * SH * .56 * at.size};
        if (age < 0) continue;
        if (!reduced && age < T.charge) {
          const go = (age - 120) / (T.charge - 120);
          if (go > 0) for (let j = 15; j >= 0; j--) {
            const q = Math.pow(clamp01(go - j * .02), 2.1), x = mix(heart.x * .12, heart.x, ease(q)), y = mix(-Y - 40, heart.y, q);
            this.glow(this.tint[i].glow, x, y, 46 - j * 2.4, (1 - j / 16) * .9);
            if (!j) this.glow(sp.core, x, y, 5, 1);
          }
          const pull = age / T.charge;
          this.glow(this.tint[i].glow, heart.x, heart.y, 30 + 60 * pull * pull, .5 * pull);
          continue;
        }
        const since = age - T.charge, burst = reduced || since > T.settle ? 0 : 1 - easeOut(since / T.settle), g = finale ? this.goldAt(i, ft) : {flare: 0, hold: 0};
        this.glow(this.tint[i].glow, heart.x, heart.y, (78 + 130 * burst) * mix(1, .7, k), (.5 + .5 * burst) * Math.min(1, at.up) * swap * (1 - .5 * g.hold));
        if (burst > 0) {
          this.glow(sp.glow.white, heart.x, heart.y, 60 + 120 * burst, burst * .8);
          this.glow(sp.spike, heart.x, heart.y, 70 + 230 * burst, burst * .9);
          const foot = this.feet[i], e = easeOut(since / 1100);      // dust runs out from under the stone
          if (since < 1100) for (let j = 0; j < 18; j++) {
            const a = j / 18 * TAU + i, d = (40 + 96 * e) * foot.p;
            ctx.globalCompositeOperation = 'source-over';
            this.glow(sp.soft.white, foot.x + Math.cos(a) * d, foot.y + Math.sin(a) * d * .34 - 8 * e, (16 + 22 * e) * foot.p, (1 - since / 1100) * .15);
            ctx.globalCompositeOperation = 'lighter';
          }
        }
      }
      // Crumbs fall from a stone that stirs.
      if (!reduced) for (let i = 0; i < n; i++) if (poses[i].shake > .3) for (let j = 0; j < 7; j++) {
        const q = (t / 520 + j / 7) % 1, at = poses[i], x = at.x + (((j * 37) % 70) - 35) * at.size, y = at.y - (1 - q * q) * (50 + (j * 29) % 120) * at.size;
        this.glow(sp.glow.white, x, y, 4.2, (1 - q) * .5 * Math.min(1, poses[i].shake));
      }

      // The fires themselves, sparks over them.
      FIRE.forEach(([x, y], j) => {
        const f = reduced ? 0 : Math.sin(t / 87 + j * 2.3) * .5 + Math.sin(t / 211 + j) * .5;
        ctx.globalCompositeOperation = 'source-over';
        for (const [dx, size, ph] of [[-15, 1.06, 1], [15, .98, 2.4], [0, 1.6, 0]]) this.flame(x + dx, y - 5, size, 1 + .13 * f + (reduced ? 0 : .1 * Math.sin(t / 130 + ph * 3)), reduced ? 0 : Math.sin(t / 150 + ph + j * 2) * 6 + Math.sin(t / 63 + ph) * 2.4, gold);
        ctx.globalCompositeOperation = 'lighter';
        this.glow(sp.glow.warm, x, y - 34, 104 + 8 * f, .75);
        if (!reduced) for (let m = 0; m < 7; m++) { const q = (t / 1700 + m / 7 + j * .4) % 1; this.glow(sp.glow.ember, x + Math.sin(q * 6 + m * 2 + j) * 20, y - 30 - 130 * q, 4, (1 - q) * .85); }
      });
      // Dust in the moonbeam, fireflies, leaves from outside.
      for (const d of this.dust) {
        const q = reduced ? d.q : (d.q + t / 1000 * d.v) % 1, x = d.x * mix(110, 300, q) + (reduced ? 0 : Math.sin(t / 2300 + d.p) * 16);
        this.glow(sp.glow.blue, x, mix(-430, pool.y + 40, q), d.size * 3.4, Math.sin(Math.PI * q) * (reduced ? .4 : .4 + .3 * Math.sin(t / 800 + d.p)) * moon);
      }
      for (const f of this.flies) {
        const w = t / 1000 * f.v, on = reduced ? .5 : Math.pow(Math.max(0, Math.sin(t / 1400 + f.q)), 2);
        this.glow(sp.glow.warm, f.x + (reduced ? 0 : Math.sin(w * 3 + f.p) * f.rx), f.y + (reduced ? 0 : Math.sin(w * 5 + f.q) * f.ry), 11, on * .85 * (1 - rise));
      }
      ctx.globalCompositeOperation = 'source-over';
      if (!reduced) for (const l of this.leaves) {
        const q = (l.q + t / 1000 * l.v) % 1, sway = Math.sin(q * 15 + l.p), x = l.x + sway * 46, y = mix(-Y - 20, pool.y + pool.b * .5, q);
        ctx.save(); ctx.translate(x, y); ctx.rotate(sway * .9 + l.p); ctx.scale(1, .25 + .75 * Math.abs(Math.cos(q * 21 + l.p)));
        ctx.globalAlpha = Math.min(1, q * 12, (1 - q) * 9) * .9 * (1 - rise);
        ctx.fillStyle = '#5f9a8e'; ctx.beginPath(); ctx.moveTo(-l.size, 0); ctx.quadraticCurveTo(0, -l.size * .8, l.size, 0); ctx.quadraticCurveTo(0, l.size * .8, -l.size, 0); ctx.fill();
        ctx.restore();
      }
      // The ivy of the broken vault.
      this.vines.forEach((v, j) => {
        const c = this.creeper[j];
        ctx.save(); ctx.translate(v.x, -Y - 4); ctx.rotate(reduced ? 0 : Math.sin(t / 1900 + v.p) * .03 + Math.sin(t / 830 + v.p * 2) * .008);
        ctx.globalAlpha = 1; ctx.drawImage(c.canvas, -c.w / 2, 0, c.w, c.h);
        ctx.restore();
      });
      ctx.restore();
      this.banks(this.veil, 1 - .6 * rise, this.mistSprites.fog);      // mist close to the viewer

      ctx.globalCompositeOperation = 'lighter';
      if (finale && k >= 1) for (let i = 0; i < n; i++) {               // the places in the risen sign flare as the gold reaches them
        const p = this.place({x: s.geo.pts[i].sx, y: s.geo.pts[i].sy}), g = this.goldAt(i, ft);
        this.glow(this.tint[i].glow, p.x, p.y, 34 * u, .8 * (1 - g.hold) * swap); this.glow(sp.core, p.x, p.y, 3.6 * u, swap);
        if (g.flare > 0 || g.hold > 0) {
          this.glow(sp.glow.gold, p.x, p.y, (50 + 90 * g.flare) * u, Math.max(g.flare, g.hold * .8));
          if (!reduced) this.glow(sp.spikeGold, p.x, p.y, (60 + 120 * g.flare) * u, g.flare * .85);
        }
      }
      const swell = finale ? ease((ft - 5200) / 1500) : 0;
      if (swell > 0) { const c = this.px(0, RISEN.cy); this.glow(sp.soft.gold, c.x, c.y, 430 * u, .3 * swell); }
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      if (finale) this.goldSign(ft, p => this.place(p), .84);
      for (let i = 0; i < n; i++) this.label(i, this.anchors[i], {x: o.x + poses[i].x * u, y: o.y + (poses[i].y - SH * .8 * poses[i].size) * u}, ft);
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
    }

    destroy() { this.scene.title.style.top = ''; }
  }

  Scene.registerIntro('circle', {name: 'Круг призыва', label: 'Круг участников', create: scene => new CircleIntro(scene)});
})();
