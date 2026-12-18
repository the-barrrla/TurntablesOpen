/* Intro «Витраж»: a dark round window in a stone wall. Every player owns the panes around their
   place in the campaign sign, but nothing in the window tells of the sign: the panes are cut at random and the
   players' jewels sit aside from it. The night outside is alive before anyone has come:
   rain runs down the glass, bare branches sway behind it, clouds pass over the moon, lightning lights the
   panes now and then, a bird flies by; inside, votive candles burn under the window. An arrival: light comes up behind the player's
   jewel, the panes catch colour one after another, a shaft of coloured light falls into the dusty air.
   When the whole party is here, the window is cut anew along the sign, the leading on it grows heavy and dark,
   and the sign shows. The finale: the sun rises behind the window, the colours burn out to gold from the heart of the
   sign, and the sign itself is traced in molten gold along the heavy lead. */
(function () {
  'use strict';
  const Scene = window.RitualScene, Geo = window.RitualGeo, kit = Scene.kit;
  const {TAU, HUES, ease, easeInOut, easeOut, mix, rng, canvas, beamSprite, beat} = kit;
  const T = Scene.timing, F = Scene.beats;
  const R = 300, SCALE = .88, CY = -34;      // radius of the window, size of the sign in it, centre of the window
  const SPREAD = 3.2;                        // ms per unit of distance: how fast colour runs from pane to pane
  const BEAM = 1.96;                         // the light falls down and to the left
  const GOLD = [[226, 150, 50], [240, 180, 84], [250, 212, 132], [204, 120, 38]];
  const rgb = (c, a = 1) => `rgba(${Math.round(c[0])},${Math.round(c[1])},${Math.round(c[2])},${a})`;

  class GlassIntro extends kit.IntroBase {
    constructor(scene) {
      super(scene);
      const n = scene.players.length, rand = rng(4051 + n);
      this.glass = Geo.glass(scene.geo, R, SCALE);                  // cut along the sign
      this.plain = Geo.glass(scene.geo, R, SCALE, true);            // and as it is until the whole party is here
      // Every player's part of the window: where its middle is and how large it is.
      this.parts = scene.players.map((_, i) => {
        let x = 0, y = 0, area = 0;
        for (const c of this.plain.cells) if (c.owner === i) { x += c.x * c.area; y += c.y * c.area; area += c.area; }
        const star = this.glass.stars[i];
        return area ? {x: x / area, y: y / area, r: Math.sqrt(area / Math.PI)} : {x: star.x, y: star.y, r: 40};
      });
      this.tint = scene.players.map((_, i) => {
        const hue = HUES[i % HUES.length], narrow = this.parts[i].r * .86 / (this.parts[i].r * .86 + 170);
        return {glow: kit.glowSprite(hue), soft: kit.softSprite(hue), beam: beamSprite(hue, narrow, i), sun: beamSprite([255, 214, 150], narrow, i)};
      });
      this.dust = Array.from({length: 96}, (_, k) => ({owner: k % n, q: rand(), w: rand() * 2 - 1, v: .012 + rand() * .02, p: rand() * TAU, size: .7 + rand() * 1.3}));
      this.half = R + 14;
      // The night behind the window and the candles under it.
      const own = rng(8123);
      this.drops = Array.from({length: 34}, () => ({x: (own() * 2 - 1) * R * .97, v: 1 / (5 + own() * 9), q: own(), p: own() * TAU, size: 1.5 + own() * 1.7}));
      this.streaks = Array.from({length: 44}, () => ({x: (own() * 2.3 - 1.15) * R, v: 1.1 + own() * .8, q: own(), len: 26 + own() * 40}));
      this.motes = Array.from({length: 44}, () => ({q: own(), w: own() * 2 - 1, v: .01 + own() * .018, p: own() * TAU, size: .7 + own() * 1.2}));
      this.haze = Array.from({length: 7}, (_, k) => ({x: own() * 2400, y: 300 + own() * 120, w: 300 + own() * 240, h: 60 + own() * 40, v: (k % 2 ? 1 : -1) * (6 + own() * 9), a: .16 + own() * .14, p: own() * TAU}));
      this.candles = [];
      for (const side of [-1, 1]) for (const [y, from, to, count] of [[356, 470, 792, 5], [404, 392, 790, 7]]) for (let k = 0; k < count; k++) {
        this.candles.push({x: side * (mix(from, to, (k + .5) / count) + (own() - .5) * 26), y, h: 16 + own() * 46, w: 7 + own() * 4, k: .5 + own() * .16, p: own() * TAU});
      }
      this.sprites.moonbeam = beamSprite([150, 184, 250], .42, 2);
    }

    place(p) { return {x: this.c.x + p.x * SCALE * this.scene.unit, y: this.c.y + (p.y + 2) * SCALE * this.scene.unit}; }
    focus() { return this.place(this.scene.geo.focus); }
    lights() { return this.stars.map(p => ({x: p.x, y: p.y})); }

    layout() {
      const s = this.scene, u = s.unit;
      this.c = this.px(0, CY);
      this.stars = this.glass.stars.map(p => ({x: this.c.x + p.x * u, y: this.c.y + p.y * u}));
      this.jewels = this.plain.marks.map(p => ({x: this.c.x + p.x * u, y: this.c.y + p.y * u}));
      this.anchors = this.columns(this.plain.marks.map(p => ({x: p.x, y: p.y + CY})), R + 178, CY - 236, CY + 216)
        .map(a => ({...this.px(a.x, a.y), ux: a.ux, uy: a.uy}));
      s.title.style.top = 'calc(50% + var(--ru) * 318px)';      // the name of the campaign goes under the window
      this.back = this.paintWall();
      const colour = cell => {
        const k = .66 + .5 * cell.shade;
        let c = HUES[cell.owner % HUES.length].map(v => Math.min(255, v * k));
        if (cell.tone > .86) c = c.map((v, j) => mix(v, [255, 240, 205][j], .4));       // a pale pane now and then
        else if (cell.tone < .16) c = c.map(v => v * .62);                               // and a deep one
        return c;
      };
      this.full = this.paintGlass(colour);
      this.first = this.paintGlass(colour, this.plain.cells);
      this.gold = this.paintGlass(cell => GOLD[Math.min(3, Math.floor(cell.tone * 4))].map(v => Math.min(255, v * (.8 + .3 * cell.shade))));
      this.lead = this.paintLead(this.glass.cells);
      this.early = this.paintLead(this.plain.cells);
      this.heavy = this.paintLead(null);
      this.mask = this.square();
      this.pale = this.paintGlass(cell => [92, 116, 178].map(v => v * (.34 + .8 * cell.shade)), this.plain.cells);
      this.trees = [this.paintTree(R * .62, R * 1.16, -Math.PI / 2 - .2, 21), this.paintTree(-R * .98, R * .98, -Math.PI / 2 + .5, 34)];
    }

    // A bare tree outside the window: black twigs against the moonlit glass. It sways about its root.
    paintTree(x, y, angle, seed) {
      const sheet = this.square(), ctx = sheet.ctx, rand = rng(seed);
      ctx.strokeStyle = '#02030a'; ctx.lineCap = 'round';
      const grow = (x0, y0, a, len, w, depth) => {
        const bend = (rand() - .5) * .5, x1 = x0 + Math.cos(a) * len, y1 = y0 + Math.sin(a) * len;
        ctx.lineWidth = w;
        ctx.beginPath(); ctx.moveTo(x0, y0); ctx.quadraticCurveTo(x0 + Math.cos(a + bend) * len * .5, y0 + Math.sin(a + bend) * len * .5, x1, y1); ctx.stroke();
        if (depth <= 0) return;
        for (let k = 0, forks = depth > 3 ? 2 : 2 + (rand() < .4 ? 1 : 0); k < forks; k++) grow(x1, y1, a + (k - (forks - 1) / 2) * (.62 + rand() * .3) + (rand() - .5) * .3, len * (.66 + rand() * .18), w * .62, depth - 1);
      };
      grow(x, y, angle, R * .56, 17, 6);
      return {...sheet, x, y};
    }

    // A sheet the size of the window, drawn in the units of the window: (0, 0) is its centre.
    square() {
      const s = this.scene, size = Math.max(2, Math.ceil(this.half * 2 * s.unit * s.ratio)), k = size / (this.half * 2);
      const c = canvas(size), ctx = c.getContext('2d');
      ctx.setTransform(k, 0, 0, k, size / 2, size / 2);
      return {canvas: c, ctx};
    }

    stampSquare(sheet) {
      const h = this.half * this.scene.unit;
      this.ctx.drawImage(sheet.canvas, this.c.x - h, this.c.y - h, h * 2, h * 2);
    }

    // The wall, the carved frame and the window as it is at night, before anyone has come.
    paintWall() {
      const s = this.scene, u = s.unit, W = s.width, H = s.height, sheet = this.sheet(), ctx = sheet.ctx, cx = this.c.x, cy = this.c.y;
      const wall = ctx.createLinearGradient(0, 0, 0, H);
      wall.addColorStop(0, '#0c0e19'); wall.addColorStop(.62, '#090a13'); wall.addColorStop(1, '#040509');
      ctx.fillStyle = wall; ctx.fillRect(0, 0, W, H);
      // Courses of dressed stone: the joints barely catch the light, no two blocks are of one tone.
      const course = 66 * u;
      for (let k = Math.floor(-cy / course) - 1; cy + k * course < H; k++) {
        const y = cy + k * course, rand = rng(613 + k * 31);
        ctx.fillStyle = 'rgba(0,0,0,.36)'; ctx.fillRect(0, y, W, 1.5 * u);
        ctx.fillStyle = 'rgba(150,166,212,.03)'; ctx.fillRect(0, y + 1.5 * u, W, u);
        for (let x = cx - Math.ceil(cx / (150 * u) + 1) * 150 * u - (k & 1 ? 74 * u : 0); x < W;) {
          const w = (126 + rand() * 48) * u, tone = rand();
          ctx.fillStyle = tone < .5 ? `rgba(0,0,0,${(.1 * tone).toFixed(3)})` : `rgba(150,166,212,${(.034 * (tone - .5)).toFixed(3)})`;
          ctx.fillRect(x, y, w, course);
          ctx.fillStyle = 'rgba(0,0,0,.32)'; ctx.fillRect(x, y, 1.5 * u, course);
          ctx.fillStyle = 'rgba(150,166,212,.024)'; ctx.fillRect(x + 1.5 * u, y, u, course);
          x += w;
        }
      }
      // Night light around the opening and the shadow the frame throws on the wall.
      const halo = ctx.createRadialGradient(cx, cy, R * u, cx, cy, (R + 300) * u);
      halo.addColorStop(0, 'rgba(70,92,160,.16)'); halo.addColorStop(1, 'rgba(70,92,160,0)');
      ctx.fillStyle = halo; ctx.fillRect(0, 0, W, H);
      const shade = ctx.createRadialGradient(cx, cy + 10 * u, (R + 20) * u, cx, cy + 10 * u, (R + 74) * u);
      shade.addColorStop(0, 'rgba(0,0,0,.62)'); shade.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = shade; ctx.fillRect(0, 0, W, H);
      // Two steps of stone under the window, on both sides of it; the candles stand on them.
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      const X = s.width / 2 / u + 2, Y = s.height / 2 / u + 2;
      for (const [top, from] of [[356, 436], [404, 352]]) for (const side of [-1, 1]) {
        const face = ctx.createLinearGradient(0, top, 0, top + 52);
        face.addColorStop(0, '#2a2226'); face.addColorStop(.2, '#1a1720'); face.addColorStop(1, '#0a0a11');
        ctx.fillStyle = 'rgba(0,0,0,.5)'; ctx.fillRect(side > 0 ? from - 10 : -X, top - 5, X - from + 10, 10);
        ctx.fillStyle = face; ctx.fillRect(side > 0 ? from : -X, top, X - from, Y - top);
        ctx.fillStyle = 'rgba(255,196,130,.2)'; ctx.fillRect(side > 0 ? from : -X, top, X - from, 1.4);
        ctx.fillStyle = 'rgba(0,0,0,.42)';
        for (let x = from + 92; x < X; x += 118) ctx.fillRect(side * x, top + 3, 1.6, 47);
      }
      for (const c of this.candles) {
        const wax = ctx.createLinearGradient(c.x - c.w, 0, c.x + c.w, 0), top = c.y - c.h;
        wax.addColorStop(0, '#4a3a34'); wax.addColorStop(.45, '#a58a70'); wax.addColorStop(1, '#3a2d2c');
        ctx.fillStyle = 'rgba(0,0,0,.4)'; ctx.beginPath(); ctx.ellipse(c.x, c.y + 1, c.w * 1.7, 3.4, 0, 0, TAU); ctx.fill();
        ctx.fillStyle = wax; ctx.beginPath(); ctx.ellipse(c.x, c.y, c.w * 1.35, 2.8, 0, 0, TAU); ctx.fill();      // run wax at the foot
        ctx.fillRect(c.x - c.w, top, c.w * 2, c.h);
        for (const [dx, len] of [[-.7, .42], [.1, .24], [.66, .56]]) { ctx.beginPath(); ctx.ellipse(c.x + dx * c.w, top + c.h * len * .6, c.w * .3, c.h * len * .6, 0, 0, TAU); ctx.fill(); }
        const hot = ctx.createLinearGradient(0, top, 0, top + 20);
        hot.addColorStop(0, 'rgba(255,206,130,.85)'); hot.addColorStop(1, 'rgba(255,150,70,0)');
        ctx.fillStyle = hot; ctx.fillRect(c.x - c.w, top, c.w * 2, Math.min(20, c.h));
        ctx.fillStyle = '#ffdf9e'; ctx.beginPath(); ctx.ellipse(c.x, top, c.w, 2.4, 0, 0, TAU); ctx.fill();
        ctx.strokeStyle = '#1a1010'; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.moveTo(c.x, top); ctx.lineTo(c.x, top - 5); ctx.stroke();
      }
      ctx.restore();
      // The frame: a ring of stone with two mouldings and a row of studs.
      const stone = ctx.createRadialGradient(cx, cy, (R - 2) * u, cx, cy, (R + 36) * u);
      stone.addColorStop(0, '#07080f'); stone.addColorStop(.28, '#1c2031'); stone.addColorStop(.62, '#272c40'); stone.addColorStop(1, '#10121c');
      ctx.fillStyle = stone;
      ctx.beginPath(); ctx.arc(cx, cy, (R + 36) * u, 0, TAU); ctx.arc(cx, cy, (R - 2) * u, 0, TAU, true); ctx.fill();
      for (const [r, width, color] of [[R + 35, 2.2, 'rgba(0,0,0,.7)'], [R + 31, 1.1, 'rgba(176,190,232,.13)'], [R + 11, 2.2, 'rgba(0,0,0,.55)'], [R + 8, 1.1, 'rgba(176,190,232,.2)']]) {
        ctx.strokeStyle = color; ctx.lineWidth = width * u;
        ctx.beginPath(); ctx.arc(cx, cy, r * u, 0, TAU); ctx.stroke();
      }
      for (let k = 0; k < 28; k++) {
        const a = (k + .5) / 28 * TAU, x = cx + Math.cos(a) * (R + 21) * u, y = cy + Math.sin(a) * (R + 21) * u;
        ctx.fillStyle = '#090a12'; ctx.beginPath(); ctx.arc(x, y, 4 * u, 0, TAU); ctx.fill();
        ctx.fillStyle = '#2b3148'; ctx.beginPath(); ctx.arc(x - .7 * u, y - .9 * u, 2.7 * u, 0, TAU); ctx.fill();
        ctx.fillStyle = 'rgba(190,204,240,.3)'; ctx.beginPath(); ctx.arc(x - 1.3 * u, y - 1.5 * u, .9 * u, 0, TAU); ctx.fill();
      }
      // Dark glass: every pane is of its own depth, and the moon lies on the upper left of the window.
      ctx.save();
      ctx.translate(cx, cy); ctx.scale(u, u);
      for (const cell of this.plain.cells) {
        const v = 9 + 15 * cell.shade;
        ctx.fillStyle = rgb([v * .72, v * .86, v * 1.52]);
        this.shape(cell.poly, ctx); ctx.fill();
      }
      ctx.beginPath(); ctx.arc(0, 0, R, 0, TAU); ctx.clip();
      const moon = ctx.createRadialGradient(-R * .42, -R * .5, 0, -R * .42, -R * .5, R * 1.25);
      moon.addColorStop(0, 'rgba(132,160,236,.2)'); moon.addColorStop(1, 'rgba(132,160,236,0)');
      ctx.fillStyle = moon; ctx.fillRect(-R, -R, R * 2, R * 2);
      ctx.restore();
      return sheet;
    }

    // The whole window alight: hand-made glass, brighter in the middle of every pane, with streaks and seeds.
    paintGlass(color, cells = this.glass.cells) {
      const sheet = this.square(), ctx = sheet.ctx, rand = rng(977);
      for (const cell of cells) {
        const c = color(cell), r = Math.sqrt(cell.area / Math.PI) * 1.7;
        const grad = ctx.createRadialGradient(cell.x - r * .16, cell.y - r * .2, 0, cell.x, cell.y, r);
        grad.addColorStop(0, rgb(c.map(v => mix(v, 255, .24))));
        grad.addColorStop(.5, rgb(c));
        grad.addColorStop(1, rgb(c.map(v => v * .58)));
        ctx.fillStyle = grad;
        this.shape(cell.poly, ctx); ctx.fill();
      }
      ctx.save();
      ctx.beginPath(); ctx.arc(0, 0, R, 0, TAU); ctx.clip();
      ctx.lineCap = 'round';
      for (let k = 0; k < 260; k++) {
        const a = rand() * TAU, d = Math.sqrt(rand()) * R, x = Math.cos(a) * d, y = Math.sin(a) * d;
        const dir = (k % 3 ? .9 : -.5) + (rand() - .5) * .5, len = 10 + rand() * 46;
        ctx.strokeStyle = k % 4 ? `rgba(255,255,255,${(.03 + rand() * .06).toFixed(3)})` : `rgba(0,0,0,${(.04 + rand() * .07).toFixed(3)})`;
        ctx.lineWidth = .6 + rand() * 2.2;
        ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + Math.cos(dir) * len, y + Math.sin(dir) * len); ctx.stroke();
      }
      for (let k = 0; k < 150; k++) {
        const a = rand() * TAU, d = Math.sqrt(rand()) * R;
        ctx.fillStyle = `rgba(255,255,255,${(.06 + rand() * .12).toFixed(3)})`;
        ctx.beginPath(); ctx.arc(Math.cos(a) * d, Math.sin(a) * d, .5 + rand() * 1.3, 0, TAU); ctx.fill();
      }
      const rim = ctx.createRadialGradient(0, 0, R * .5, 0, 0, R);
      rim.addColorStop(0, 'rgba(4,5,12,0)'); rim.addColorStop(1, 'rgba(4,5,12,.46)');
      ctx.fillStyle = rim; ctx.fillRect(-R, -R, R * 2, R * 2);
      ctx.restore();
      return sheet;
    }

    // The leading: thin cames between the panes `cells`, a setting for every jewel. Without panes — the heavy cames
    // along the sign (with the settings over them), which come only when the whole party is here.
    paintLead(cells) {
      const sheet = this.square(), ctx = sheet.ctx, heavy = !cells;
      ctx.lineJoin = 'round'; ctx.lineCap = 'round';
      ctx.strokeStyle = '#04050a'; ctx.lineWidth = 2.6;
      if (!heavy) for (const cell of cells) { this.shape(cell.poly, ctx); ctx.stroke(); }
      if (heavy) for (const line of this.glass.lead) this.line(line, 6.6, '#05060b', 1, ctx);
      if (heavy) for (const line of this.glass.lead) this.line(line, 1.1, 'rgb(156,170,210)', .22, ctx);
      ctx.globalAlpha = 1;
      for (const p of heavy ? this.glass.stars : this.plain.marks) {
        ctx.fillStyle = '#05060b'; ctx.beginPath(); ctx.arc(p.x, p.y, 12, 0, TAU); ctx.fill();
        ctx.fillStyle = '#121624'; ctx.beginPath(); ctx.arc(p.x, p.y, 7.4, 0, TAU); ctx.fill();
        ctx.strokeStyle = 'rgba(156,170,210,.3)'; ctx.lineWidth = .9;
        ctx.beginPath(); ctx.arc(p.x, p.y, 9.8, 0, TAU); ctx.stroke();
      }
      if (heavy) return sheet;
      ctx.strokeStyle = '#04050a'; ctx.lineWidth = 8;
      ctx.beginPath(); ctx.arc(0, 0, R, 0, TAU); ctx.stroke();
      return sheet;
    }

    arrive(i, t) {
      const s = this.scene;
      s.cue(t + T.charge, () => s.play(v => {
        v.duckMusic();
        v.tlink(i);
        // the panes ring one after another as the colour spreads
        for (let k = 1; k <= 4; k++) v.tlink(i + k * 2, .2 - k * .03, .14 + k * .14, 1);
        v.noise(v.ctx.currentTime + .05, 1, .016, 'highpass', 4200, 9000, .6);
      }));
    }

    startFinale(t) {
      const s = this.scene;
      s.cue(t + F.morph + 200, () => s.play(v => { for (let k = 0; k < 6; k++) v.tlink(k * 3, .26, k * .3, k % 2); }), true);
    }

    // How much light a pane lets through, 0–1.
    bright(cell, ft) {
      const s = this.scene, age = this.age(cell.owner);
      if (age < 0) return 0;
      let b;
      if (s.reduced) b = ease((age - 300) / 900);
      else {
        b = ease((age - T.charge - cell.far * SPREAD) / 560);
        if (b < 1 && cell.far < 48) b = Math.max(b, .24 * ease(age / T.charge));      // the light is coming: the panes at the jewel warm up first
        b *= .87 + .13 * Math.sin(s.time / 2600 + cell.x * .013 + cell.y * .009 + cell.shade * 3);      // clouds pass behind the window
      }
      return s.phase === 'finale' ? mix(b, 1, ease(ft / 1500)) : b;
    }

    // How far a pane has burnt out to gold in the finale: the gold spreads from the heart of the sign.
    gilded(cell, ft) {
      const s = this.scene, f = s.geo.focus;
      if (s.reduced) return ease((ft - 1200) / 1500);
      const far = Math.hypot(cell.x - f.x * SCALE, cell.y - (f.y + 2) * SCALE) / (R * 2);
      return easeInOut((ft - F.morph - far * 1500) / 1100);
    }

    // Paints the panes `amount` lets through with the glass of `sheet`.
    panes(sheet, amount, cells = this.glass.cells) {
      const m = this.mask.ctx, h = this.half;
      m.globalCompositeOperation = 'source-over';
      m.globalAlpha = 1;
      m.clearRect(-h, -h, h * 2, h * 2);
      m.fillStyle = '#fff';
      let any = false;
      for (const cell of cells) {
        const a = amount(cell);
        if (a <= .004) continue;
        m.globalAlpha = Math.min(1, a);
        this.shape(cell.poly, m); m.fill();
        any = true;
      }
      if (!any) return;
      m.globalCompositeOperation = 'source-in';
      m.globalAlpha = 1;
      m.drawImage(sheet.canvas, -h, -h, h * 2, h * 2);
      this.stampSquare(this.mask);
    }

    // The shaft of light from a player's part of the window; `gilt` turns its colour to the gold of the finale.
    beam(i, level, gilt) {
      const s = this.scene, u = s.unit, ctx = this.ctx, part = this.parts[i], n = s.players.length;
      const a = BEAM + (i - (n - 1) / 2) * .03 + (s.reduced ? 0 : Math.sin(s.time / 5200 + i * 1.7) * .016);
      const dx = Math.cos(a), dy = Math.sin(a), ox = this.c.x + part.x * u, oy = this.c.y + part.y * u, len = 940 * u;
      const w0 = part.r * .86 * u, w1 = (part.r * .86 + 170) * u;
      ctx.save();
      ctx.translate(ox, oy);
      ctx.rotate(a - Math.PI / 2);
      for (const [sprite, share] of [[this.tint[i].beam, 1 - gilt], [this.tint[i].sun, gilt]]) {
        if (share <= 0) continue;
        ctx.globalAlpha = Math.min(1, level * share * .5 * Math.min(1, 5 / n));      // a large party: thinner shafts, or the window drowns in them
        ctx.drawImage(sprite, -w1, 0, w1 * 2, len);
      }
      ctx.restore();
      return {ox, oy, dx, dy, len, w0, w1};
    }

    // How much light the night gives now: clouds pass over the moon; now and then lightning strikes far away.
    sky() {
      const s = this.scene, t = s.time;
      if (s.reduced) return {moon: .8, flash: 0};
      const b = beat(t, 15000, 5), f = b.ms < 0 ? 0 : b.ms < 150 ? 1 - b.ms / 150 : b.ms < 900 ? .75 * (1 - (b.ms - 150) / 750) : 0;
      return {moon: .7 + .2 * Math.sin(t / 3900) + .1 * Math.sin(t / 1700 + 1), flash: s.phase === 'finale' ? 0 : f * f};
    }

    // What is seen through the glass that is still dark. Units of the window.
    night(dark, sky) {
      const s = this.scene, ctx = this.ctx, t = s.reduced ? 0 : s.time, u = s.unit, h = this.half, wind = Math.sin(t / 2100) * .6 + Math.sin(t / 830) * .25 + Math.sin(t / 5300) * .5;
      ctx.save();
      ctx.translate(this.c.x, this.c.y); ctx.scale(u, u);
      ctx.beginPath(); ctx.arc(0, 0, R - 2, 0, TAU); ctx.clip();
      ctx.globalAlpha = Math.min(1, (.34 * sky.moon + .9 * sky.flash) * dark); ctx.drawImage(this.pale.canvas, -h, -h, h * 2, h * 2);
      ctx.globalCompositeOperation = 'lighter';
      this.glow(this.sprites.soft.blue, -R * .3, -R * .36, R * .95, (.34 * sky.moon + .3 * sky.flash) * dark);
      this.glow(this.sprites.glow.white, -R * .3, -R * .36, R * .3, .34 * sky.moon * dark);      // the moon itself, blurred by the glass
      ctx.globalCompositeOperation = 'source-over';
      if (!s.reduced) {
        // a bird flies past
        const b = beat(t, 21000, 3), q = b.ms / 2600;
        if (q > 0 && q < 1) {
          const dir = b.rand() < .5 ? -1 : 1, y0 = (b.rand() * .9 - .6) * R, x = dir * mix(-R * 1.2, R * 1.2, q), y = y0 - Math.sin(q * Math.PI) * 40, flap = Math.sin(b.ms / 75) * 24, k = 1.1;
          ctx.globalAlpha = .9 * dark; ctx.fillStyle = '#02030a';
          ctx.beginPath(); ctx.moveTo(x - 46 * k, y - flap); ctx.quadraticCurveTo(x - 20 * k, y - 12 - flap * .4, x, y - 4); ctx.quadraticCurveTo(x + 20 * k, y - 12 - flap * .4, x + 46 * k, y - flap);
          ctx.quadraticCurveTo(x + 18 * k, y + 2, x + 7, y + 7); ctx.lineTo(x - dir * 20, y + 11); ctx.lineTo(x - 7, y + 7); ctx.quadraticCurveTo(x - 18 * k, y + 2, x - 46 * k, y - flap); ctx.fill();
        }
      }
      this.trees.forEach((tree, k) => {
        ctx.save(); ctx.translate(tree.x, tree.y); ctx.rotate(wind * (k ? .034 : .045)); ctx.translate(-tree.x, -tree.y);
        ctx.globalAlpha = .82 * dark; ctx.drawImage(tree.canvas, -h, -h, h * 2, h * 2);
        ctx.restore();
      });
      if (!s.reduced) {
        ctx.strokeStyle = 'rgb(176,200,255)'; ctx.lineWidth = 1.1; ctx.globalAlpha = (.2 + .4 * sky.flash) * dark;      // rain outside
        ctx.beginPath();
        for (const r of this.streaks) { const q = (r.q + t / 1000 * r.v) % 1, y = mix(-R - 60, R + 20, q), x = r.x - q * 60; ctx.moveTo(x, y); ctx.lineTo(x - r.len * .1, y + r.len); }
        ctx.stroke();
      }
      ctx.restore();
      ctx.globalAlpha = 1;
    }

    // Drops run down the glass: they cling, gather and run on, each with a wet trail behind it.
    rain(level, sky) {
      const s = this.scene, ctx = this.ctx, t = s.reduced ? 0 : s.time / 1000, u = s.unit;
      if (level <= 0) return;
      ctx.save();
      ctx.translate(this.c.x, this.c.y); ctx.scale(u, u);
      ctx.beginPath(); ctx.arc(0, 0, R - 5, 0, TAU); ctx.clip();
      ctx.globalCompositeOperation = 'lighter'; ctx.lineCap = 'round';
      for (const d of this.drops) {
        const q = (d.q + t * d.v) % 1, run = q + Math.sin(q * 34 + d.p) * .026, at = r => ({x: d.x + Math.sin(r * 23 + d.p) * 5, y: mix(-R - 10, R + 10, r)}), head = at(run);
        ctx.strokeStyle = 'rgb(190,210,255)'; ctx.lineWidth = d.size * .8; ctx.globalAlpha = (.14 + .2 * sky.flash) * level;
        ctx.beginPath(); ctx.moveTo(head.x, head.y);
        for (let k = 1; k <= 6; k++) { const p = at(run - k * .026); ctx.lineTo(p.x, p.y); }
        ctx.stroke();
        this.glow(this.sprites.glow.white, head.x, head.y, d.size * 3.2, (.6 + .4 * sky.flash) * level);
        this.glow(this.sprites.core, head.x - d.size * .3, head.y - d.size * .3, d.size * .8, .8 * level);
      }
      ctx.restore();
      ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
    }

    // The candles under the window. A draught runs along them now and then, and they bow to every arrival.
    votives(gilt) {
      const s = this.scene, t = s.time, u = s.unit, ctx = this.ctx, sp = this.sprites, still = s.reduced, b = beat(t, 12000, 9);
      let bow = 0;
      if (!still) for (let i = 0; i < s.players.length; i++) { const since = this.age(i) - T.charge; if (since > 0 && since < 900) bow = Math.max(bow, Math.sin(Math.PI * since / 900)); }
      ctx.globalCompositeOperation = 'lighter';
      for (const side of [-1, 1]) {
        const f = still ? 0 : Math.sin(t / 97 + side) * .5 + Math.sin(t / 233 + side * 2) * .5, p = this.px(side * 610, 356);
        this.glow(sp.soft.ember, p.x, p.y, (420 + 14 * f) * u, .34 + .035 * f - .1 * bow);
        this.glow(sp.soft.gold, p.x, p.y, (210 + 8 * f) * u, .12 + .02 * f);
      }
      for (const c of this.candles) {
        const p = this.px(c.x, c.y - c.h - 4), draught = still || b.ms < 0 ? 0 : Math.max(0, 1 - Math.abs(b.ms - 600 - (c.x + 800) * 1.1) / 480);
        const power = still ? 1 : (1 + .1 * Math.sin(t / 118 + c.p) + .08 * Math.sin(t / 61 + c.p * 3)) * (1 - .42 * draught) * (1 - .4 * bow);
        const sway = still ? 0 : (Math.sin(t / 420 + c.p) * 1.6 + Math.sin(t / 139 + c.p * 2) * 1 + draught * 11) * u;
        this.glow(sp.glow.warm, p.x, p.y - 12 * u, 46 * u * power, .7);
        ctx.globalCompositeOperation = 'source-over';
        this.flame(p.x, p.y, c.k * u, power, sway, gilt);
        ctx.globalCompositeOperation = 'lighter';
      }
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
    }

    draw(ft) {
      const s = this.scene, ctx = this.ctx, u = s.unit, t = s.time, reduced = s.reduced, finale = s.phase === 'finale';
      const n = s.players.length, c = this.c, sp = this.sprites, cells = this.plain.cells;
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      ctx.drawImage(this.back.canvas, 0, 0, s.width, s.height);

      const ages = s.players.map((_, i) => this.age(i));
      const level = ages.map(age => age < 0 ? 0 : reduced ? ease((age - 300) / 900) : ease((age - T.charge) / 1300));
      const gilt = finale ? (reduced ? ease((ft - 1200) / 1500) : ease((ft - F.morph) / F.morphLength)) : 0;
      const rise = finale ? ease((ft - 300) / 3800) : 0;
      // While the sign is being drawn the glass goes quiet, so the gold line is the brightest thing in the room.
      const quiet = finale ? (reduced ? ease((ft - 2700) / 600) : ease((ft - F.trace + 600) / 900)) : 0, hush = 1 - .6 * quiet;

      const lit = level.reduce((sum, v) => sum + v, 0) / n, dark = (1 - rise), sky = this.sky();
      if (dark > 0 && lit < 1) this.night(dark, sky);
      // `heavy` — how far the window has been cut anew along the sign.
      const heavy = s.reduced ? this.revealed(600) : easeInOut(this.revealed(1800));
      if (heavy < 1) this.panes(this.first, cell => this.bright(cell, ft) * hush, cells);
      if (heavy > 0) this.panes(this.full, cell => this.bright(cell, ft) * hush * heavy * (gilt > 0 ? 1 - this.gilded(cell, ft) : 1));
      if (gilt > 0) this.panes(this.gold, cell => this.gilded(cell, ft) * hush);
      ctx.save();
      ctx.translate(c.x, c.y); ctx.scale(u, u);
      if (!reduced) {
        // a pane flares as the colour reaches it
        ctx.globalCompositeOperation = 'lighter';
        ctx.fillStyle = '#fff3dc';
        for (const cell of cells) {
          const since = ages[cell.owner] - T.charge - cell.far * SPREAD;
          if (since < 0 || since >= 480) continue;
          ctx.globalAlpha = (1 - since / 480) * .5;
          this.shape(cell.poly, ctx); ctx.fill();
        }
        // the moon slides over the glass that is still dark
        const dark = 1 - s.lit.size / n;
        if (dark > 0) {
          ctx.beginPath(); ctx.arc(0, 0, R, 0, TAU); ctx.clip();
          const x = ((t / 16000) % 1 * 3.4 - 1.7) * R;
          this.glow(sp.soft.blue, x, -R * .2 + x * .3, R * .8, .13 * dark, ctx);
        }
      }
      ctx.restore();
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      if (heavy < 1) { ctx.globalAlpha = 1 - heavy; this.stampSquare(this.early); }
      if (heavy > 0) { ctx.globalAlpha = heavy; this.stampSquare(this.lead); this.stampSquare(this.heavy); }
      ctx.globalAlpha = 1;

      this.rain(dark, sky);

      ctx.globalCompositeOperation = 'lighter';
      // Moonlight falls into the room while there are dark panes for it, and dust turns in it.
      const moonlight = (.5 * sky.moon + .8 * sky.flash) * (1 - .75 * lit) * dark;
      if (moonlight > .01) {
        const len = 900 * u, w = R * 1.36 * u, dx = Math.cos(BEAM), dy = Math.sin(BEAM);
        ctx.save(); ctx.translate(c.x, c.y); ctx.rotate(BEAM - Math.PI / 2); ctx.globalAlpha = Math.min(1, 1.1 * moonlight); ctx.drawImage(sp.moonbeam, -w, -R * .35 * u, w * 2, len); ctx.restore();
        this.glow(sp.soft.blue, c.x, c.y, R * 1.7 * u, .12 * moonlight + .2 * sky.flash * dark);
        for (const d of this.motes) {
          const q = reduced ? d.q : (d.q + t / 1000 * d.v) % 1, along = q * len * .8, side = (d.w + (reduced ? 0 : Math.sin(t / 2300 + d.p) * .1)) * mix(R * .6, R * 1.1, q) * u;
          this.glow(sp.glow.blue, c.x + dx * along + dy * side, c.y + dy * along - dx * side, d.size * 4 * u, Math.min(1, moonlight * 1.7) * Math.sin(Math.PI * q) * (reduced ? .5 : .5 + .4 * Math.sin(t / 760 + d.p)));
        }
      }
      // The sun comes up behind the window.
      if (rise > 0) {
        this.glow(sp.soft.gold, c.x, c.y + (1 - rise) * R * .55 * u, R * 1.3 * u, .2 * rise * (1 - quiet));
        this.glow(sp.soft.ember, c.x, c.y, R * 2.5 * u, .2 * rise * (1 - .5 * quiet));
      }
      // Colour spills onto the stone and falls into the room.
      const beams = [];
      for (let i = 0; i < n; i++) {
        if (level[i] <= 0) { beams.push(null); continue; }
        const part = this.parts[i];
        this.glow(this.tint[i].soft, c.x + part.x * u, c.y + part.y * u, (part.r * 2.2 + 70) * u, .2 * level[i] * (1 - gilt));
        this.glow(sp.soft.gold, c.x + part.x * u, c.y + part.y * u, (part.r * 2.2 + 70) * u, .07 * level[i] * gilt * (1 - quiet));
        const breath = reduced ? 1 : .86 + .14 * Math.sin(t / 1900 + i * 2.1);
        beams.push(this.beam(i, level[i] * breath * (1 - .45 * gilt) * (1 - .5 * quiet), gilt));
      }
      // Dust turns in the shafts.
      for (const d of this.dust) {
        const b = beams[d.owner];
        if (!b) continue;
        const q = reduced ? d.q : (d.q + t / 1000 * d.v) % 1, along = q * b.len * .82;
        const side = (d.w + (reduced ? 0 : Math.sin(t / 2300 + d.p) * .12)) * mix(b.w0, b.w1, q) * .8;
        const a = level[d.owner] * Math.sin(Math.PI * q) * (reduced ? .4 : .34 + .3 * Math.sin(t / 760 + d.p));
        this.glow(gilt > .5 ? sp.glow.gold : this.tint[d.owner].glow, b.ox + b.dx * along + b.dy * side, b.oy + b.dy * along - b.dx * side, d.size * 3.4 * u, a);
      }
      // The jewels of the players.
      for (let i = 0; i < n; i++) {
        const age = ages[i], star = this.jewels[i];
        if (age < 0) continue;
        if (age < T.charge && !reduced) {
          const k = age / T.charge, grow = k * k * k;
          this.glow(this.tint[i].glow, star.x, star.y, (26 + 90 * grow) * u, .2 + .6 * grow);
          this.glow(sp.glow.white, star.x, star.y, (9 + 30 * grow) * u, .3 + .7 * grow);
          continue;
        }
        const since = age - T.charge, burst = reduced ? 0 : since < T.settle ? 1 - easeOut(since / T.settle) : 0;
        const pulse = reduced ? 1 : 1 + .07 * Math.sin(t / 900 + i * 1.3), on = reduced ? level[i] : 1;
        const gold = finale ? this.goldAt(i, ft) : {flare: 0, hold: 0};
        this.glow(this.tint[i].glow, star.x, star.y, (48 + 100 * burst) * u * pulse, (.8 + .2 * burst) * on * (1 - gold.hold) * (1 - .6 * heavy));
        this.glow(sp.glow.white, star.x, star.y, (17 + 32 * burst) * u, .9 * on * (1 - .7 * heavy));      // the sign must outshine them
        this.glow(sp.core, star.x, star.y, (4.6 + 4.4 * burst) * u, on * (1 - .5 * heavy));
        if (burst > 0) this.glow(sp.spike, star.x, star.y, (64 + 200 * burst) * u, burst * .9);
        // Once the sign is out, a spark goes from the jewel to the player's place in it and stays there.
        if (heavy <= 0) continue;
        const place = this.stars[i], way = reduced ? 1 : easeInOut(heavy * 1.5), there = reduced ? heavy : ease((heavy - .6) / .3);
        if (way < 1) { const x = mix(star.x, place.x, way), y = mix(star.y, place.y, way); this.glow(this.tint[i].glow, x, y, 30 * u, .9); this.glow(sp.core, x, y, 3 * u, 1); }
        this.glow(this.tint[i].glow, place.x, place.y, 44 * u * pulse, .8 * there * (1 - gold.hold));
        this.glow(sp.glow.white, place.x, place.y, 16 * u, .9 * there);
        this.glow(sp.core, place.x, place.y, 4.4 * u, there);
        if (gold.flare > 0 || gold.hold > 0) {
          this.glow(sp.glow.gold, place.x, place.y, (52 + 96 * gold.flare) * u, Math.max(gold.flare, gold.hold * .9));
          if (!reduced) this.glow(sp.spikeGold, place.x, place.y, (70 + 130 * gold.flare) * u, gold.flare * .85);
        }
      }
      this.votives(gilt);
      this.banks(this.haze, .9);
      if (finale) this.goldSign(ft, p => this.place(p), SCALE);
      for (let i = 0; i < n; i++) this.label(i, this.anchors[i], this.jewels[i], ft);
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
    }

    destroy() { this.scene.title.style.top = ''; }
  }

  Scene.registerIntro('glass', {name: 'Витраж', label: 'Витраж участников', create: scene => new GlassIntro(scene)});
})();
