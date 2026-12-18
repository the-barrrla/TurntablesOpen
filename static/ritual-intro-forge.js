/* Intro «Кузница»: a forge in a dark hall under a mountain. Embers breathe under a closed mould, two falls of molten
   rock glow far away in the haze, a smith taps at his anvil and waits. On both sides hang the crucibles, one for every
   player. An arrival: the crucible glows with the player's colour and tips, the metal runs down its gutter into the
   mould. What is being cast nobody knows: the mould stays closed until the last one has poured. Then the smith strikes
   for real, the mould cracks and falls off — and the campaign sign glows in the frame. The finale: the crucibles give
   up their last light spark by spark and the sign turns gold. Silhouettes, haze and light only: no painted surfaces. */
(function () {
  'use strict';
  const Scene = window.RitualScene, Geo = window.RitualGeo, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng, canvas, beat} = kit;
  const T = Scene.timing, F = Scene.beats;
  const DY = -66, R = 306, MW = R, MH = R, SCALE = .88;                         // the mould, a great disc, and the sign in it
  const TIP_AT = 620, POUR_AT = 1000, FILL_AT = 1900, POUR_END = 2700;         // ms of an arrival
  const CRACK_AT = 1300, FALL_AT = 1750;                                       // ms on the clock of the sign; the smith swings before the crack
  const POT_X = 424, POST_X = 496, GROUND = 330;
  const rim = y => Math.sqrt(Math.max(0, (R + 8) * (R + 8) - (y - DY) * (y - DY)));                                   // how far the edge of the mould is at this height
  const SMITH = {x: -420, y: 336, s: 1.04};
  const inMould = p => ({x: p.x * SCALE, y: DY + (p.y + 2) * SCALE});
  const slab = (c, grow = 0) => { c.beginPath(); c.arc(0, DY, R + grow, 0, TAU); };

  class ForgeIntro extends kit.IntroBase {
    constructor(scene) {
      super(scene);
      const s = scene, n = s.players.length, rand = rng(5501 + n * 3);
      this.signLead = CRACK_AT; this.partings = true;
      this.stars = s.geo.pts.map(p => inMould({x: p.sx, y: p.sy}));
      this.inked = Geo.fragments(s.geo, inMould, 5);
      this.tint = s.players.map((_, i) => { const c = HUES[i % HUES.length], rgb = m => `rgb(${c.map(v => Math.round(mix(v, 255, m))).join(',')})`; return {c, glow: kit.glowSprite(c), soft: kit.softSprite(c), line: rgb(.16), hot: rgb(.7)}; });
      const rows = [Math.ceil(n / 2), Math.floor(n / 2)];
      this.pots = s.players.map((_, i) => {
        const right = i % 2, side = right ? 1 : -1, row = Math.floor(i / 2), y = DY + mix(-R + 62, R - 104, (row + .5) / rows[right]), z = rows[right] > 3 ? .84 : 1;
        return {side, y, z, x: side * POT_X, p: rand() * TAU};
      });
      // The shards of the mould: every one goes with the player whose part of the sign lies under it.
      const box = Array.from({length: 56}, (_, k) => ({x: R * Math.cos(k / 56 * TAU), y: DY + R * Math.sin(k / 56 * TAU)})), seeds = Array.from({length: 30}, () => { const d = Math.sqrt(rand()) * R * .96, an = rand() * TAU; return {x: d * Math.cos(an), y: DY + d * Math.sin(an)}; });
      this.shards = Geo.voronoi(seeds, box).map((poly, k) => {
        const c = Geo.centroid(poly), part = Geo.nearest(this.stars, c.x, c.y), star = this.stars[part];
        return {poly, c, part, at: Math.min(1, Math.hypot(c.x - star.x, c.y - star.y) / 260) * 520 + rand() * 160, spin: (rand() - .5) * 1.5, dx: (rand() - .5) * 90 + c.x * .14, k};
      }).filter(q => q.poly.length > 2);
      this.flames = Array.from({length: 19}, (_, k) => { const x = (k - 9) * 56 + (rand() - .5) * 26; return {x, y: 318, h: (66 + rand() * 74) * (1 - .45 * Math.pow(Math.abs(x) / 520, 2)), w: 30 + rand() * 14, p: rand() * TAU, v: .5 + rand() * .26}; });
      this.embers = Array.from({length: 64}, () => ({x: (rand() * 2 - 1) * 760, p: rand(), v: .025 + rand() * .06, w: rand() * TAU, s: .5 + rand() * .9, d: 1 + rand() * 2}));
      this.haze = [{x: -420, y: -250, r: 560, c: 'violet', a: .17, v: 12000}, {x: 360, y: -290, r: 600, c: 'indigo', a: .22, v: 14000}, {x: -520, y: 160, r: 520, c: 'ember', a: .16, v: 9000}, {x: 520, y: 170, r: 520, c: 'ember', a: .16, v: 10500}, {x: 0, y: 120, r: 620, c: 'ember', a: .17, v: 8000}].map(h => ({...h, p: rand() * TAU}));
      this.smoke = Array.from({length: 11}, (_, k) => ({x: rand() * 2200, y: -380 + k * 58 + rand() * 40, w: 560 + rand() * 520, h: 130 + rand() * 150, v: (k % 2 ? 1 : -1) * (7 + rand() * 8), a: .2 + rand() * .16, p: rand() * TAU}));
      this.low = Array.from({length: 5}, (_, k) => ({x: rand() * 2000, y: 290 + rand() * 50, w: 460 + rand() * 380, h: 60 + rand() * 40, v: (k % 2 ? 1 : -1) * (9 + rand() * 8), a: .2 + rand() * .14, p: rand() * TAU}));
      this.falls = [{x: -752, w: 15, top: -250, foot: 238}, {x: 716, w: 11, top: -300, foot: 214}].map(f => ({...f, drops: Array.from({length: 17}, () => ({p: rand(), v: .1 + rand() * .12, x: (rand() * 2 - 1) * .8, h: 30 + rand() * 60}))}));
      this.steam = Array.from({length: 22}, () => ({x: (rand() * 2 - 1) * 300, d: rand() * 900, r: 90 + rand() * 120, v: 130 + rand() * 160, p: rand() * TAU}));
      this.brown = kit.mistSprite([112, 70, 66], 4); this.dusk = kit.mistSprite([70, 62, 108], 5); this.white = kit.mistSprite([214, 206, 206], 6);
    }

    place(p) { const m = inMould(p); return this.px(m.x, m.y); }
    focus() { return this.place(this.scene.geo.focus); }
    lights() { return this.stars.map(p => this.px(p.x, p.y)); }

    layout() {
      const s = this.scene, u = s.unit;
      this.potsPx = this.pots.map(p => this.px(p.x, p.y));
      this.anchors = this.pots.map(p => ({...this.px(p.side * 546, p.y - 4), ux: p.side, uy: 0}));
      this.starsPx = this.stars.map(p => this.px(p.x, p.y));
      this.runs = this.inked.map(list => list.map(run => run.map(p => this.px(p.x, p.y))));
      this.beads = this.runs.map(list => list.flatMap(run => { const out = []; let left = 0; for (let k = 1; k < run.length; k++) { const a = run[k - 1], b = run[k], d = Math.hypot(b.x - a.x, b.y - a.y); for (; left < d; left += 9 * u) out.push({x: mix(a.x, b.x, left / d), y: mix(a.y, b.y, left / d)}); left -= d; } return out; }));      // points along the sign for its soft light
      s.title.style.top = 'calc(50% + var(--ru) * 396px)';
      s.title.style.textShadow = '0 0 calc(var(--ru) * 6px) rgba(8,5,8,.95), 0 0 calc(var(--ru) * 20px) rgba(8,5,8,.9)';
      this.hall = this.paintHall(); this.lid = this.paintLid(u * s.ratio); this.stand = this.paintStand(); this.pot = this.paintPot(u * s.ratio * 1.1);
    }

    // Columns far away: each row paler than the one in front of it; they go up into the dark.
    paintHall() {
      const {canvas: sheet, ctx} = this.sheet(), u = this.scene.unit, columns = [[[-330, 30], [-190, 26], [330, 30], [190, 26], [0, 26]], [[-590, 50], [590, 50]]], foot = [246, 292];
      columns.forEach((row, d) => {
        const top = this.px(0, -450).y, base = this.px(0, foot[d]).y, g = ctx.createLinearGradient(0, top, 0, base); g.addColorStop(0, d ? 'rgba(8,6,14,.2)' : 'rgba(22,16,30,.06)'); g.addColorStop(.5, d ? 'rgba(10,7,14,.86)' : 'rgba(34,21,32,.5)'); g.addColorStop(1, d ? 'rgba(13,8,12,.96)' : 'rgba(46,25,30,.72)'); ctx.fillStyle = g;
        for (const [x, w] of row) {
          const p = this.px(x, 0).x, half = w * u; ctx.beginPath(); ctx.moveTo(p - half * 2.1, 0); ctx.quadraticCurveTo(p - half, this.px(0, -330).y, p - half, this.px(0, -250).y); ctx.lineTo(p - half, base - 26 * u); ctx.lineTo(p - half * 1.5, base - 14 * u); ctx.lineTo(p - half * 1.5, base); ctx.lineTo(p + half * 1.5, base); ctx.lineTo(p + half * 1.5, base - 14 * u); ctx.lineTo(p + half, base - 26 * u); ctx.lineTo(p + half, this.px(0, -250).y); ctx.quadraticCurveTo(p + half, this.px(0, -330).y, p + half * 2.1, 0); ctx.closePath(); ctx.fill();
        }
      });
      return sheet;
    }

    // The closed mould: a smooth black slab, warm from below, with a hair of light along its edge.
    paintLid(k) {
      const c = canvas(Math.max(2, Math.ceil((MW + 4) * 2 * k)), Math.max(2, Math.ceil((MH + 4) * 2 * k))), ctx = c.getContext('2d'); ctx.scale(k, k); ctx.translate(MW + 4, MH + 4 - DY);
      const g = ctx.createLinearGradient(0, DY - MH, 0, DY + MH); g.addColorStop(0, '#0b0a13'); g.addColorStop(.55, '#0a070c'); g.addColorStop(1, '#170a08'); ctx.fillStyle = g; slab(ctx); ctx.fill();
      ctx.save(); ctx.clip(); const warm = ctx.createRadialGradient(0, DY + MH + 70, 20, 0, DY + MH + 70, 330); warm.addColorStop(0, 'rgba(255,112,44,.3)'); warm.addColorStop(.5, 'rgba(190,64,30,.09)'); warm.addColorStop(1, 'rgba(160,50,30,0)'); ctx.fillStyle = warm; ctx.fillRect(-MW, DY - MH, MW * 2, MH * 2);
      const cold = ctx.createRadialGradient(0, DY - MH - 130, 60, 0, DY - MH - 130, 420); cold.addColorStop(0, 'rgba(120,116,196,.17)'); cold.addColorStop(1, 'rgba(120,116,196,0)'); ctx.fillStyle = cold; ctx.fillRect(-MW, DY - MH, MW * 2, MH * 2); ctx.restore();
      return c;
    }

    // Black things in front of the light: the frame of the mould, the posts of the crucibles, the floor with the coals.
    paintStand() {
      const {canvas: sheet, ctx} = this.sheet(), u = this.scene.unit, o = this.px(0, 0), rand = rng(99); ctx.translate(o.x, o.y); ctx.scale(u, u); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      const BLACK = '#060409';
      // the frame on two feet
      ctx.strokeStyle = BLACK; ctx.lineWidth = 18; slab(ctx, 6); ctx.stroke(); ctx.fillStyle = BLACK;
      for (const side of [-1, 1]) { ctx.beginPath(); ctx.moveTo(side * 262, DY + 170); ctx.quadraticCurveTo(side * 250, DY + 290, side * 286, GROUND + 10); ctx.lineTo(side * 196, GROUND + 10); ctx.quadraticCurveTo(side * 206, DY + 320, side * 150, DY + 272); ctx.closePath(); ctx.fill(); }
      const edge = (x0, y0, x1, y1, stops) => { const g = ctx.createLinearGradient(x0, y0, x1, y1); stops.forEach(([at, v]) => g.addColorStop(at, v)); return g; };
      ctx.lineWidth = 1.3; ctx.strokeStyle = edge(0, DY - MH, 0, DY + MH, [[0, 'rgba(150,146,220,.5)'], [.45, 'rgba(160,110,120,.22)'], [1, 'rgba(255,150,76,.95)']]); slab(ctx, 15); ctx.stroke(); ctx.globalAlpha = .6; slab(ctx, -3); ctx.stroke(); ctx.globalAlpha = 1;
      // the posts: they come down from the dark, the crucibles sit on their arms
      for (const side of [-1, 1]) {
        ctx.strokeStyle = BLACK; ctx.lineWidth = 15; ctx.beginPath(); ctx.moveTo(side * POST_X, -480); ctx.lineTo(side * POST_X, GROUND + 8); ctx.stroke();
        ctx.lineWidth = 1.2; ctx.strokeStyle = edge(0, -450, 0, GROUND, [[0, 'rgba(150,146,220,.12)'], [.5, 'rgba(200,120,90,.3)'], [1, 'rgba(255,150,76,.85)']]); ctx.beginPath(); ctx.moveTo(side * (POST_X - 7.6), -450); ctx.lineTo(side * (POST_X - 7.6), GROUND); ctx.stroke();
      }
      for (const p of this.pots) { ctx.strokeStyle = BLACK; ctx.lineWidth = 8 * p.z; ctx.beginPath(); ctx.moveTo(p.side * POST_X, p.y - 4); ctx.lineTo(p.x, p.y - 4); ctx.moveTo(p.side * POST_X, p.y + 42 * p.z); ctx.lineTo(p.x + p.side * 26, p.y); ctx.stroke(); }
      // what is already forged: a barrel of blades by the right post
      ctx.save(); ctx.translate(404, GROUND + 6);
      const blades = c => {
        c.beginPath(); c.moveTo(-27, -62); c.quadraticCurveTo(-36, -30, -27, 2); c.lineTo(27, 2); c.quadraticCurveTo(36, -30, 27, -62); c.closePath(); c.fill();
        for (const [x, tilt, long, guard, knob] of [[-14, -.2, 66, 11, 3.6], [3, .04, 88, 13, 4.2], [17, .24, 58, 10, 3.4]]) { c.save(); c.translate(x, -58); c.rotate(tilt); c.fillRect(-2.6, -long + 22, 5.2, long - 20); c.beginPath(); c.roundRect(-guard, -long + 18, guard * 2, 4.4, 2); c.fill(); c.fillRect(-1.9, -long, 3.8, 20); c.beginPath(); c.arc(0, -long - 1, knob, 0, TAU); c.fill(); c.restore(); }
        c.beginPath(); c.arc(54, -28, 31, 0, TAU); c.fill();                                                                                // a round shield leans on it
      };
      for (const [dx, dy, color] of [[-1.3, -.7, 'rgba(224,118,58,.7)'], [0, 0, BLACK]]) { ctx.save(); ctx.translate(dx, dy); ctx.fillStyle = color; blades(ctx); ctx.restore(); }
      ctx.restore();
      // the floor: a black line of coals and flagstones, smooth, nothing on it
      const top = x => GROUND + 5 * Math.sin(x * .012) + 3 * Math.sin(x * .031 + 2) + 16 * Math.pow(Math.abs(x) / 800, 2);
      ctx.fillStyle = edge(0, GROUND, 0, 450, [[0, '#080509'], [1, '#030205']]); ctx.beginPath(); ctx.moveTo(-1100, 4000); for (let x = -1100; x <= 1100; x += 10) ctx.lineTo(x, top(x)); ctx.lineTo(1100, 4000); ctx.closePath(); ctx.fill();
      for (let k = 0; k < 92; k++) { const x = (rand() * 2 - 1) * 520, r = 8 + rand() * 15; ctx.beginPath(); ctx.ellipse(x, top(x) + 1, r, r * (.55 + rand() * .35), (rand() - .5) * .6, 0, TAU); ctx.fill(); }
      return sheet;
    }

    // A crucible, 120 × 120 units, its pivot at (60, 52); the lip looks to the left.
    paintPot(k) {
      const c = canvas(Math.max(2, Math.ceil(120 * k)), Math.max(2, Math.ceil(120 * k))), ctx = c.getContext('2d'); ctx.scale(k, k); ctx.translate(60, 52); ctx.lineJoin = 'round'; ctx.lineCap = 'round';
      const body = () => { ctx.beginPath(); ctx.moveTo(-52, -27); ctx.quadraticCurveTo(-42, -20, -36, -14); ctx.bezierCurveTo(-36, 22, -22, 42, 2, 42); ctx.bezierCurveTo(26, 42, 38, 22, 38, -24); ctx.closePath(); };
      const g = ctx.createLinearGradient(0, -26, 0, 42); g.addColorStop(0, '#0c0a12'); g.addColorStop(1, '#0b0607'); ctx.fillStyle = g; body(); ctx.fill();
      ctx.save(); ctx.clip(); const warm = ctx.createRadialGradient(0, 56, 4, 0, 56, 60); warm.addColorStop(0, 'rgba(255,120,50,.4)'); warm.addColorStop(1, 'rgba(255,100,40,0)'); ctx.fillStyle = warm; ctx.fillRect(-60, -40, 120, 100); ctx.restore();
      const rim = ctx.createLinearGradient(0, -26, 0, 42); rim.addColorStop(0, 'rgba(160,150,214,.5)'); rim.addColorStop(.5, 'rgba(200,120,90,.25)'); rim.addColorStop(1, 'rgba(255,150,80,.85)'); ctx.strokeStyle = rim; ctx.lineWidth = 1.2; body(); ctx.stroke();
      return c;
    }

    // ---- The ceremony -------------------------------------------------------------------------------------
    arrive(i, t) {
      const s = this.scene;
      s.cue(t + 200, () => s.play(v => v.noise(v.ctx.currentTime, .8, .02, 'lowpass', 240, 700, .4)), true);               // the fire takes the crucible
      s.cue(t + TIP_AT, () => s.play(v => { const now = v.ctx.currentTime; v.noise(now, .12, .03, 'bandpass', 900, 500, .4, 5); v.ping(330, now + .02, .012, .5, .5); }));
      s.cue(t + POUR_AT, () => s.play(v => {
        const now = v.ctx.currentTime;
        v.duckMusic(); v.noise(now, 1.5, .034, 'bandpass', 420, 1500, .5, 1.2); v.noise(now + .7, .9, .016, 'highpass', 3600, 2400, .6);
        v.boom(.75, .1); v.ping(146.8, now + .82, .05, 2, .8); v.tlink(i, .75, .9);
      }));
      if (i === s.players.length - 1) this.signCue(i, CRACK_AT - i * T.signStagger, () => s.play(v => { const now = v.ctx.currentTime; v.ping(587, now, .06, 1.6, .9); v.ping(1480, now, .024, .9, .9); v.boom(0, .14); }));      // the blow
      this.signCue(i, CRACK_AT, () => s.play(v => { const now = v.ctx.currentTime; v.noise(now, .1, .05, 'bandpass', 1500, 500, .5, 2); v.noise(now + .45, .5, .034, 'lowpass', 700, 160, .5); v.ping(659 * Math.pow(1.122, i % 5), now + .5, .03, 1.8, .9); }));
    }

    startFinale(t) {
      const s = this.scene;
      s.cue(t + 5000, () => s.play(v => v.noise(v.ctx.currentTime, 1.7, .04, 'highpass', 5200, 1500, .6)), true);          // the quench
    }

    // How high the hammer is (0 — on the anvil, 1 — over the head) and how long ago it struck.
    hammer(t, swing) {
      if (this.scene.reduced) return {up: 0, hit: -1};
      const stroke = (ms, rise, drop) => ms < 0 ? null : ms < rise ? {up: easeInOut(ms / rise), hit: -1} : ms < rise + drop ? {up: 1 - Math.pow((ms - rise) / drop, 2), hit: -1} : {up: 0, hit: ms - rise - drop};
      if (swing >= 0) return stroke(swing, CRACK_AT - 150, 150);
      const b = beat(t, 4200, 17), h = stroke(b.ms, 900, 170) || {up: 0, hit: -1};                                       // while he waits: a light tap now and then
      return {up: h.up * .62, hit: h.hit > 900 ? -1 : h.hit};
    }

    draw(ft) {
      const s = this.scene, ctx = this.ctx, u = s.unit, t = s.time, reduced = s.reduced, finale = s.phase === 'finale', sp = this.sprites, W = s.width, H = s.height, n = s.players.length;
      const wave = (v, p) => reduced ? .5 : .5 + .5 * Math.sin(t / v + p), ages = s.players.map((_, i) => this.age(i)), times = s.players.map((_, i) => this.signAge(i)), away = s.players.map((_, i) => this.parting(i, ft)), gold = away.reduce((m, a) => m + a.gold, 0) / n;
      const breath = reduced ? .6 : .5 + .36 * Math.sin(t / 1900) + .07 * Math.sin(t / 310), poured = ages.reduce((m, a) => m + (a < 0 ? 0 : ease((a - FILL_AT) / 900)), 0) / n;
      const open = reduced ? ease((Math.max(...times) - FALL_AT) / 800) : ease((Math.max(...times) - FALL_AT - 300) / 1800);

      // ---- The hall: one deep tone that warms towards the floor, haze, smoke, columns
      const back = ctx.createLinearGradient(0, this.px(0, -450).y, 0, this.px(0, 330).y); back.addColorStop(0, '#04040c'); back.addColorStop(.5, '#0c0914'); back.addColorStop(.82, '#231119'); back.addColorStop(1, '#4a2017');
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.fillStyle = back; ctx.fillRect(0, 0, W, H); ctx.globalCompositeOperation = 'lighter';
      for (const h of this.haze) { const p = this.px(h.x + (reduced ? 0 : 60 * Math.sin(t / h.v + h.p)), h.y + (reduced ? 0 : 30 * Math.cos(t / h.v * 1.3 + h.p))), r = h.r * u; ctx.globalAlpha = h.a * (h.c === 'ember' ? .7 + .5 * breath : .9); ctx.drawImage(sp.soft[h.c], p.x - r, p.y - r * .74, r * 2, r * 1.48); }
      this.drawFalls(t, reduced, wave);
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(this.hall, 0, 0, W, H);
      this.banks(this.smoke.slice(0, 6), .62, this.dusk); this.banks(this.smoke.slice(6), .8, this.brown);

      // ---- The embers under the mould
      ctx.globalCompositeOperation = 'lighter'; const bed = this.px(0, GROUND - 4); ctx.globalAlpha = .5 + .24 * breath; ctx.drawImage(sp.soft.ember, bed.x - 760 * u, bed.y - 210 * u, 1520 * u, 420 * u); ctx.globalAlpha = .62 + .3 * breath; ctx.drawImage(sp.soft.ember, bed.x - 560 * u, bed.y - 54 * u, 1120 * u, 108 * u); ctx.globalAlpha = .34 + .2 * breath; ctx.drawImage(sp.soft.gold, bed.x - 420 * u, bed.y - 26 * u, 840 * u, 52 * u);
      kit.blaze(s, ctx, (x, y) => this.px(x, y), this.flames, .42 + .16 * breath, gold * .3);

      // ---- The mould: closed; or the frame with the sign in it and what is left of the mould
      const cracked = times.some(v => v > CRACK_AT), gone = times.every(v => v > FALL_AT + (reduced ? 900 : 2600)), a = this.px(-MW - 4, DY - MH - 4), lw = (MW + 4) * 2 * u, lh = (MH + 4) * 2 * u;
      if (!cracked) {
        ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(this.lid, a.x, a.y, lw, lh);
        if (poured > 0) { ctx.globalCompositeOperation = 'lighter'; const c = this.px(0, DY), x = c.x, y0 = this.px(0, DY + MH).y, y1 = mix(y0, this.px(0, DY - MH).y, poured), g = ctx.createLinearGradient(0, y0, 0, y1 - 1); g.addColorStop(0, 'rgba(255,190,110,.9)'); g.addColorStop(1, 'rgba(255,110,50,0)'); ctx.globalAlpha = .6 + .3 * breath; ctx.strokeStyle = g; ctx.lineWidth = 1.4 * u; ctx.beginPath(); ctx.moveTo(x, y0); ctx.lineTo(x, y1); ctx.stroke(); ctx.globalAlpha = (.1 + .05 * breath) * poured; ctx.drawImage(sp.soft.ember, x - 240 * u, c.y - 190 * u, 480 * u, 460 * u); }      // the seam of the two halves: light comes through as the metal rises
      } else {
        const c = this.px(0, DY); ctx.globalCompositeOperation = 'source-over'; ctx.save(); const o = this.px(0, 0); ctx.translate(o.x, o.y); ctx.scale(u, u); slab(ctx); ctx.restore(); ctx.globalAlpha = .62; ctx.fillStyle = '#07050b'; ctx.fill();
        ctx.globalCompositeOperation = 'lighter'; this.glow(gold > .5 ? sp.soft.gold : sp.soft.ember, c.x, c.y, 330 * u, .12 * open + .12 * gold);
        times.forEach((v, i) => { if (v > CRACK_AT) this.drawPart(i, v - CRACK_AT, ft, wave, finale, away[i]); });
        if (!gone) this.drawShards(times, a, lw, lh);
      }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(this.stand, 0, 0, W, H);
      ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = .34 + .3 * breath; ctx.drawImage(sp.soft.ember, bed.x - 540 * u, bed.y - 14 * u, 1080 * u, 40 * u);

      // ---- The smith
      const first = Math.max(...times), tap = finale ? ft - F.trace + CRACK_AT : -1, blow = tap >= 0 ? tap : first >= 0 && first < CRACK_AT + 1500 ? first : -1;
      this.drawSmith(t, this.hammer(t, blow), blow >= 0, wave, sp);

      for (let i = 0; i < n; i++) this.drawPot(i, ages[i], t, wave, away[i].left);
      for (let i = 0; i < n; i++) this.spark({x: this.potsPx[i].x, y: this.potsPx[i].y - 22 * u}, this.starsPx[i], away[i].fly, this.tint[i], 60);

      // ---- The air
      ctx.globalCompositeOperation = 'lighter';
      for (const e of this.embers) { const q = reduced ? e.p : (e.p + t / 1000 * e.v) % 1, p = this.px(e.x * (1 - q * .2) + Math.sin(q * 7 * e.d + e.w) * 30, 320 - q * 800); this.glow(sp.glow.ember, p.x, p.y, (6.6 - 3.2 * q) * e.s * u, Math.sin(Math.PI * Math.pow(q, .6)) * (.55 + .45 * wave(380 + e.d * 200, e.w))); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; this.banks(this.low, .5, this.brown);
      const quench = finale && !reduced;
      if (quench) for (const c of this.steam) { const q = (ft - 4900 - c.d) / 2600; if (q <= 0 || q >= 1) continue; const p = this.px(c.x + Math.sin(q * 4 + c.p) * 36, 220 - q * (240 + c.v)), r = c.r * (.6 + 1.1 * q) * u; ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = .22 * Math.sin(Math.PI * q); ctx.drawImage(this.white, p.x - r * 1.3, p.y - r * .8, r * 2.6, r * 1.6); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
      if (finale) this.goldSign(ft, p => this.place(p), SCALE);
      for (let i = 0; i < n; i++) { const p = this.potsPx[i], pot = this.pots[i]; this.label(i, this.anchors[i], {x: p.x + pot.side * 46 * u, y: p.y - 4 * u}, ft); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // Molten rock falls far away in the haze.
    drawFalls(t, reduced, wave) {
      const ctx = this.ctx, u = this.scene.unit, sp = this.sprites;
      for (const f of this.falls) {
        const a = this.px(f.x, f.top), b = this.px(f.x, f.foot), w = f.w * u, g = ctx.createLinearGradient(0, a.y, 0, b.y); g.addColorStop(0, 'rgba(255,120,50,0)'); g.addColorStop(.25, 'rgba(255,122,52,.5)'); g.addColorStop(1, 'rgba(255,150,70,.75)');
        ctx.globalAlpha = .5; ctx.drawImage(sp.soft.ember, a.x - w * 8, a.y, w * 16, (b.y - a.y) * 1.16);
        for (const [m, k] of [[1.7, .16], [1, .34], [.4, .5]]) { ctx.globalAlpha = k * (.85 + .15 * wave(900, f.x)); ctx.fillStyle = g; ctx.fillRect(a.x - w * m / 2, a.y, w * m, b.y - a.y); }
        for (const d of f.drops) { const q = reduced ? d.p : (d.p + t / 1000 * d.v) % 1, y = mix(a.y, b.y, q * q * .7 + q * .3); ctx.globalAlpha = Math.min(1, q * 3) * .55; ctx.drawImage(sp.glow.gold, a.x + d.x * w * .4 - w * .5, y - d.h / 2 * u, w, d.h * u); }
        ctx.globalAlpha = .6 + .12 * wave(1300, f.x); ctx.drawImage(sp.soft.ember, b.x - 120 * u, b.y - 26 * u, 240 * u, 60 * u);
      }
    }

    // The mould in pieces: hot cracks, then every piece drops out of the frame.
    drawShards(times, a, lw, lh) {
      const ctx = this.ctx, s = this.scene, u = s.unit, reduced = s.reduced, o = this.px(0, 0);
      for (const q of this.shards) {
        const age = times[q.part] - FALL_AT - q.at, crack = clamp01((Math.max(...times) - CRACK_AT) / 420), fall = reduced ? 0 : Math.max(0, age), gone = reduced ? ease((times[q.part] - FALL_AT) / 700) : clamp01((fall - 520) / 420);
        if (gone >= 1) continue;
        const drop = fall / 1000, y = 1500 * drop * drop, x = q.dx * drop * 1.6, turn = q.spin * drop * 1.7;
        ctx.save(); ctx.translate(o.x + (q.c.x + x) * u, o.y + (q.c.y + y) * u); ctx.rotate(turn); ctx.scale(u, u); ctx.translate(-q.c.x, -q.c.y);
        ctx.beginPath(); q.poly.forEach((p, j) => j ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)); ctx.closePath();
        ctx.save(); ctx.clip(); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1 - gone; ctx.drawImage(this.lid, -MW - 4, DY - MH - 4, (MW + 4) * 2, (MH + 4) * 2); ctx.restore();
        if (crack > 0) { ctx.globalCompositeOperation = 'lighter'; ctx.lineJoin = 'round'; const hot = crack * (1 - gone) * (1 - .7 * clamp01(fall / 600)); ctx.globalAlpha = hot * .2; ctx.strokeStyle = 'rgb(255,96,24)'; ctx.lineWidth = 8; ctx.stroke(); ctx.globalAlpha = hot * .75; ctx.strokeStyle = 'rgb(255,178,92)'; ctx.lineWidth = 1.2; ctx.stroke(); }
        ctx.restore();
      }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // A part of the sign: metal that has not cooled yet.
    drawPart(i, age, ft, wave, finale, away) {
      const s = this.scene, u = s.unit, reduced = s.reduced, sp = this.sprites, tint = this.tint[i], on = ease(age / 500), g = finale ? this.goldAt(i, ft) : {flare: 0, hold: 0}, star = this.starsPx[i], level = on * (.9 + .1 * wave(900, i * 2)), flare = Math.max(g.flare, away.land >= 0 ? .8 * Math.pow(1 - clamp01(away.land / 1100), 2) : 0);
      this.ctx.globalCompositeOperation = 'lighter';
      for (const [share, wide, near, body, hot] of [[1 - away.gold, tint.soft, tint.glow, tint.line, tint.hot], [away.gold, sp.soft.gold, sp.glow.gold, 'rgb(255,176,76)', 'rgb(255,238,196)']]) {
        const k = level * share; if (k < .01) continue;
        for (const p of this.beads[i]) { this.glow(near, p.x, p.y, 26 * u, .14 * k); this.glow(wide, p.x, p.y, 64 * u, .045 * k); }
        for (const run of this.runs[i]) { this.line(run, 11 * u, body, .5 * k); this.line(run, 7 * u, body, .7 * k); this.line(run, 3 * u, hot, .95 * k); }
        this.glow(wide, star.x, star.y, 110 * u, 1.4 / this.stars.length * k);
      }
      if (flare > 0) { this.glow(sp.glow.gold, star.x, star.y, (60 + 110 * flare) * u, flare); if (!reduced) this.glow(sp.spikeGold, star.x, star.y, (70 + 140 * flare) * u, flare * .8); }
    }

    // The smith: a black figure against the fire. The same shapes are drawn twice — warm and shifted, then black —
    // so a thin edge of light stays around him.
    drawSmith(t, h, strong, wave, sp) {
      const ctx = this.ctx, u = this.scene.unit, reduced = this.scene.reduced, o = this.px(SMITH.x, SMITH.y), lean = .1 * h.up - .05 * (h.hit >= 0 ? Math.exp(-h.hit / 160) : 0), sigh = reduced ? 0 : Math.sin(t / 1700) * .9;
      const A = mix(1.12, -1.86, h.up), B = mix(-.2, -2.5, h.up), sh = {x: 5 - lean * 60, y: -119 + sigh}, hand = {x: sh.x + 60 * Math.cos(A), y: sh.y + 60 * Math.sin(A)}, elbow = {x: (sh.x + hand.x) / 2 - 15 * Math.sin(A) * (h.up > .5 ? -1 : 1) * .8, y: (sh.y + hand.y) / 2 + 15 * Math.cos(A) * .6}, head = {x: hand.x + 45 * Math.cos(B), y: hand.y + 45 * Math.sin(B)};
      const figure = c => {
        c.beginPath(); c.moveTo(-27, 0); c.lineTo(-21, -64); c.lineTo(0, -66); c.lineTo(-5, 0); c.closePath(); c.fill(); c.beginPath(); c.moveTo(11, 0); c.lineTo(2, -62); c.lineTo(22, -66); c.lineTo(31, 0); c.closePath(); c.fill(); c.beginPath(); c.ellipse(-12, -2, 18, 6, 0, 0, TAU); c.ellipse(25, -2, 18, 6, 0, 0, TAU); c.fill();
        c.save(); c.translate(0, -60); c.rotate(-lean); c.translate(0, 60);
        c.beginPath(); c.moveTo(-25, -52); c.bezierCurveTo(-32, -90, -38, -112, -26, -128 + sigh); c.bezierCurveTo(-10, -138 + sigh, 12, -137 + sigh, 24, -125 + sigh); c.bezierCurveTo(32, -108, 26, -84, 25, -52); c.closePath(); c.fill();
        c.beginPath(); c.moveTo(6, -100); c.lineTo(29, -92); c.lineTo(31, -34); c.lineTo(-2, -36); c.closePath(); c.fill();                       // the apron
        c.beginPath(); c.ellipse(6, -146 + sigh, 13.5, 15, .1, 0, TAU); c.fill(); c.beginPath(); c.moveTo(8, -144 + sigh); c.lineTo(20, -143 + sigh); c.quadraticCurveTo(24, -126 + sigh, 12, -116 + sigh); c.quadraticCurveTo(2, -124 + sigh, 2, -138 + sigh); c.closePath(); c.fill(); c.restore();
        c.lineCap = 'round'; c.lineJoin = 'round'; c.lineWidth = 13; c.beginPath(); c.moveTo(12, -114 + sigh); c.lineTo(34, -88); c.stroke(); c.lineWidth = 10; c.beginPath(); c.moveTo(34, -88); c.lineTo(56, -76); c.stroke(); c.lineWidth = 3.4; c.beginPath(); c.moveTo(52, -78); c.lineTo(80, -65); c.stroke();      // the arm with the tongs
        c.lineWidth = 16; c.beginPath(); c.moveTo(sh.x, sh.y); c.lineTo(elbow.x, elbow.y); c.stroke(); c.lineWidth = 12; c.beginPath(); c.moveTo(elbow.x, elbow.y); c.lineTo(hand.x, hand.y); c.stroke(); c.lineWidth = 4.4; c.beginPath(); c.moveTo(hand.x - 8 * Math.cos(B), hand.y - 8 * Math.sin(B)); c.lineTo(head.x, head.y); c.stroke();
        c.save(); c.translate(head.x, head.y); c.rotate(B); c.beginPath(); c.roundRect(-8, -15, 16, 30, 3); c.fill(); c.restore();
      };
      const anvil = c => { c.beginPath(); c.moveTo(62, -58); c.lineTo(112, -58); c.quadraticCurveTo(130, -57, 142, -50); c.quadraticCurveTo(120, -44, 110, -38); c.quadraticCurveTo(100, -30, 102, -22); c.lineTo(114, -14); c.lineTo(114, -8); c.lineTo(64, -8); c.lineTo(64, -14); c.lineTo(76, -22); c.quadraticCurveTo(78, -34, 66, -44); c.lineTo(50, -50); c.lineTo(50, -55); c.closePath(); c.fill(); c.beginPath(); c.roundRect(58, -10, 62, 18, 3); c.fill(); };
      ctx.save(); ctx.translate(o.x, o.y); ctx.scale(u * SMITH.s, u * SMITH.s); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = .8;
      for (const [dx, dy, color, a] of [[1.5, -.9, '#e0773a', .75], [0, 0, '#060409', 1]]) { ctx.save(); ctx.translate(dx, dy); ctx.globalAlpha = a; ctx.fillStyle = color; ctx.strokeStyle = color; anvil(ctx); figure(ctx); ctx.restore(); }
      ctx.restore(); ctx.globalCompositeOperation = 'lighter';
      const at = {x: o.x + 84 * SMITH.s * u, y: o.y - 62 * SMITH.s * u}; ctx.globalAlpha = .95; ctx.lineCap = 'round'; ctx.strokeStyle = '#ffb765'; ctx.lineWidth = 4.4 * u; ctx.beginPath(); ctx.moveTo(at.x - 7 * u, at.y + 1 * u); ctx.lineTo(at.x + 16 * u, at.y + 1 * u); ctx.stroke(); this.glow(sp.glow.ember, at.x + 4 * u, at.y, 30 * u, .6 + .1 * wave(700, 0));
      if (h.hit >= 0) {                                        // sparks of the blow
        const life = strong ? 1100 : 620, q = h.hit / life, size = strong ? 1 : .5; if (q < 1) {
          this.glow(sp.soft.gold, at.x, at.y - 46 * u, (strong ? 130 : 70) * u, Math.pow(1 - q, 3) * .7); this.glow(sp.spikeGold, at.x, at.y, (strong ? 150 : 46) * u, Math.pow(1 - q, 4));
          for (let j = 0; j < (strong ? 34 : 13); j++) { const own = rng(j * 31 + 7), an = -Math.PI * (.08 + .84 * own()), d = (60 + 190 * own()) * size * easeOut(q), p = {x: at.x + Math.cos(an) * d * u, y: at.y + (Math.sin(an) * d + 150 * size * q * q) * u}; this.glow(sp.glow.gold, p.x, p.y, (strong ? 6 : 4.4) * (1 - q * .5) * u, (1 - q) * .95); }
        }
      }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    drawPot(i, age, t, wave, left) {
      const s = this.scene, ctx = this.ctx, u = s.unit, reduced = s.reduced, sp = this.sprites, pot = this.pots[i], tint = this.tint[i], side = pot.side, z = pot.z, pivot = this.potsPx[i], dim = 1 - .85 * left;
      const heat = (age < 0 ? 0 : reduced ? ease((age - 300) / 700) : ease(age / 700)) * dim, tip = age < 0 ? 0 : reduced ? ease((age - 300) / 700) : easeInOut((age - TIP_AT) / 620) * (1 - .34 * easeInOut((age - POUR_END) / 900));
      const swing = reduced || age >= 0 ? 0 : Math.sin(t / 1500 + pot.p) * .035, angle = .86 * tip + swing, gate = rim(pot.y + 30), hole = this.px(side * gate, pot.y + 30), gutter = this.px(side * (POT_X - 36), pot.y + 8 + 6 * z), end = this.px(side * (gate + 4), pot.y + 29);
      const flow = age < 0 ? 0 : reduced ? ease((age - 700) / 700) : clamp01((age - POUR_AT) / (FILL_AT - POUR_AT)), pours = age > 0 && !reduced && age > POUR_AT && age < POUR_END + 300;
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.lineCap = 'round';
      this.line([gutter, end], 13 * z * u, '#060409', 1); this.line([{x: gutter.x, y: gutter.y + 6.6 * z * u}, {x: end.x, y: end.y + 6.6 * z * u}], 1.1 * u, '#c8764a', .6);
      if (flow > 0) {
        const head = {x: mix(gutter.x, end.x, clamp01((flow - .24) / .6)), y: mix(gutter.y, end.y, clamp01((flow - .24) / .6))}, glow = (reduced ? flow : 1) * (.78 + .12 * wave(900, i * 2)) * dim;
        ctx.globalCompositeOperation = 'lighter';
        if (flow > .24) { this.line([gutter, head], 20 * z * u, tint.line, .14 * glow); this.line([gutter, head], 6 * z * u, tint.line, .9 * glow); this.line([gutter, head], 2.4 * z * u, tint.hot, .9 * glow); }
        if (!reduced) for (let k = 0; k < 2; k++) { const q = (t / 1700 + k * .5 + i * .3) % 1; if (q < (flow - .24) / .6) this.glow(sp.glow.white, mix(gutter.x, end.x, q), mix(gutter.y, end.y, q), 8 * z * u, .6 * Math.sin(Math.PI * q) * dim); }      // the metal is still moving
        const on = reduced ? flow : ease((flow - .84) / .16), since = age - FILL_AT, flash = reduced || on <= 0 || since > T.settle ? 0 : 1 - easeOut(since / T.settle);
        if (on > 0) {
          this.glow(tint.soft, hole.x, hole.y, (92 + 130 * flash) * u, (.42 + .08 * wave(1300, i) + .4 * flash) * on * dim); this.glow(tint.glow, hole.x, hole.y, (30 + 44 * flash) * u, on * dim); this.glow(sp.core, hole.x, hole.y, (3.6 + 3 * flash) * u, on * dim);
          if (flash > 0) { this.glow(sp.spike, hole.x, hole.y, (50 + 120 * flash) * u, flash * .6); for (let j = 0; j < 14; j++) { const own = rng(i * 91 + j), an = -Math.PI / 2 + (own() - .5) * 2.6, d = (30 + 90 * own()) * easeOut(since / T.settle); this.glow(tint.glow, hole.x + Math.cos(an) * d * u, hole.y + (Math.sin(an) * d + 60 * Math.pow(since / T.settle, 2)) * u, 5 * u, flash); } }
        }
      }
      const reach = 56 * z, la = -.47 + angle, lip = {x: pivot.x - side * Math.cos(la) * reach * u, y: pivot.y + Math.sin(la) * reach * u};
      if (pours) {                                             // the stream from the lip
        const start = clamp01((age - POUR_AT) / 200), stop = clamp01((age - POUR_END) / 260), y0 = mix(lip.y, gutter.y, stop), y1 = mix(lip.y, gutter.y, start), wob = Math.sin(t / 60) * .7 * u;
        ctx.globalCompositeOperation = 'lighter'; const line = [{x: lip.x, y: y0}, {x: lip.x - side * 2 * u + wob * .4, y: mix(y0, y1, .5)}, {x: lip.x - side * 3 * u + wob, y: y1}];
        this.line(line, 16 * z * u, tint.line, .2); this.line(line, 6 * z * u, tint.line, 1); this.line(line, 2.6 * z * u, tint.hot, 1); this.glow(tint.glow, lip.x, gutter.y, 34 * z * u, .8 * start * (1 - stop));
      }
      ctx.globalCompositeOperation = 'lighter'; if (heat > 0) this.glow(tint.soft, pivot.x, pivot.y - 6 * u, 120 * z * u, heat * (.4 + .06 * wave(1100, i * 3)));
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.save(); ctx.translate(pivot.x, pivot.y); ctx.scale(side, 1); ctx.rotate(-angle); ctx.scale(z * u, z * u); ctx.drawImage(this.pot, -60, -52, 120, 120);
      if (heat > 0) {                                        // the metal inside lights the walls
        ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = heat * .34; ctx.drawImage(tint.glow, -44, -30, 88, 84); ctx.lineCap = 'round';
        for (const [w, color, a] of [[12, tint.line, .25], [5, tint.line, .9], [2, tint.hot, 1]]) { ctx.globalAlpha = heat * a; ctx.strokeStyle = color; ctx.lineWidth = w; ctx.beginPath(); ctx.moveTo(-42, -23); ctx.lineTo(35, -22); ctx.stroke(); }
      }
      ctx.restore(); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    destroy() { const t = this.scene.title.style; t.top = ''; t.textShadow = ''; }
  }

  Scene.registerIntro('forge', {name: 'Кузница', label: 'Тигли участников', create: scene => new ForgeIntro(scene)});
})();
