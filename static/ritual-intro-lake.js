/* Intro «Озеро перевозчика»: a black lake at night under wooded hills. The moon lies on the water in a broken path,
   mist crawls along the far shore, the ferryman waits in his boat with a lantern on the prow, and a paper boat with a
   candle floats for every player, still dark. An arrival: a spark leaves the ferryman's lantern, glides low over the
   water and lights the player's one. While somebody is missing the water is never still; when the last one is here it
   calms down — and shows in its reflection what the sky does not have: the campaign sign. The finale: the candles give
   their light to the sign one after another, and it turns to gold. */
(function () {
  'use strict';
  const Scene = window.RitualScene, Geo = window.RitualGeo, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng, canvas, beat} = kit;
  const T = Scene.timing, F = Scene.beats;
  const HZ = -196, LOW = 450, CY = 100, SCALE = .86;                         // the far shore, the near edge of the water, the sign in it
  const MOON = {x: 306, y: -352, r: 40}, BOAT = {x: -236, y: -128, s: .74};
  const LIT_AT = T.charge, DRAW_AT = 1500, DRAW_LEN = 1300;
  const near = y => (y - HZ) / (LOW - HZ);                                   // 0 — the far shore, 1 — at our feet
  const size = y => .36 + .84 * near(y);
  const onWater = p => ({x: p.x * SCALE, y: CY + p.y * SCALE});

  class LakeIntro extends kit.IntroBase {
    constructor(scene) {
      super(scene);
      const s = scene, n = s.players.length, rand = rng(4417 + n * 7);
      this.signLead = DRAW_AT; this.partings = true;
      this.stars = s.geo.pts.map(p => onWater({x: p.sx, y: p.sy}));
      this.inked = Geo.fragments(s.geo, onWater, 5);
      this.tint = s.players.map((_, i) => { const c = HUES[i % HUES.length], rgb = m => `rgb(${c.map(v => Math.round(mix(v, 255, m))).join(',')})`; return {c, glow: kit.glowSprite(c), soft: kit.softSprite(c), line: rgb(.34), hot: rgb(.8)}; });
      // The lanterns keep to the two sides of the lake, whatever the sign is.
      const left = Math.ceil(n / 2);
      this.lamps = s.players.map((_, i) => {
        const side = i % 2 ? 1 : -1, row = Math.floor(i / 2), rows = side < 0 ? left : n - left, q = (row + .5 + (side > 0 ? .18 : -.1)) / rows;
        const y = mix(-112, 372, Math.min(.97, Math.max(.03, q))), d = near(y);
        return {side, y, x: side * (322 + 128 * d + (rand() - .5) * 46), p: rand() * TAU, v: .8 + rand() * .5, turn: rand() < .5 ? 1 : -1};
      });
      this.glints = Array.from({length: 150}, () => { const d = Math.pow(rand(), 1.5); return {d, x: (rand() + rand() - 1) * (16 + 150 * d), w: 8 + rand() * 26, p: rand() * TAU, v: 600 + rand() * 900}; });
      this.fog = Array.from({length: 9}, (_, k) => ({x: rand() * 2200, y: k < 6 ? HZ - 6 + rand() * 46 : HZ + 60 + rand() * 120, w: 340 + rand() * 300, h: 30 + rand() * 34, v: (k % 2 ? 1 : -1) * (4 + rand() * 6), a: .34 + rand() * .26, p: rand() * TAU}));
      this.flies = Array.from({length: 13}, (_, k) => ({x: (k % 3 ? -1 : 1) * (560 + rand() * 220), y: 180 + rand() * 210, a: 18 + rand() * 46, p: rand() * TAU, v: 1600 + rand() * 1500}));
      this.reeds = Array.from({length: 46}, (_, k) => { const side = k % 3 === 2 ? 1 : -1; return {side, x: side * (812 - Math.pow(rand(), 1.6) * (side < 0 ? 300 : 210)), h: 90 + rand() * 170, lean: (rand() - .5) * 46, p: rand() * TAU, w: 2 + rand() * 2.6, head: rand() < .42}; }).sort((a, b) => a.h - b.h);
      this.sky = Array.from({length: 190}, () => ({x: (rand() * 2 - 1) * 1000, y: HZ - 34 - Math.pow(rand(), .8) * 300, a: .2 + rand() * .7, p: rand() * TAU, s: .6 + rand() * 1.1}));
      this.crest = this.paintCrest();
    }

    place(p) { const m = onWater(p); return this.px(m.x, m.y); }
    focus() { return this.place(this.scene.geo.focus); }
    lampAt(i) { const l = this.lamps[i]; return this.px(l.x, l.y - 34 * size(l.y)); }
    lights() { return this.lamps.map((_, i) => this.lampAt(i)); }

    // ---- What is painted once ----------------------------------------------------------------------------------
    // Crests of small waves seen from above: the rows of this picture go to the horizon one after another.
    paintCrest() {
      const w = 1024, h = 512, c = canvas(w, h), ctx = c.getContext('2d'), img = ctx.createImageData(w, h), px = img.data, f = kit.noiseField(512, 64, 2, 523), g = kit.noiseField(512, 8, 3, 911);
      for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i += 4) {
        const v = f[(y * 2 % 512) * 512 + (x >> 1)], gust = clamp01((g[y * 512 + (x >> 1)] - .36) * 3.4), r = clamp01((v - .56) * 4.6);
        px[i] = 150; px[i + 1] = 186; px[i + 2] = 246; px[i + 3] = r * gust * 230;
      }
      ctx.putImageData(img, 0, 0);
      return c;
    }

    layout() {
      const s = this.scene, u = s.unit;
      this.lampsPx = this.lamps.map(l => this.px(l.x, l.y));
      this.anchors = this.lamps.map(l => ({...this.px(l.x + l.side * (58 + 26 * near(l.y)), l.y - 26 * size(l.y)), ux: l.side, uy: 0}));
      s.title.style.top = 'calc(50% + var(--ru) * 384px)';        // the name of the campaign lies on the near water
      this.paintShore();
      const k = u * s.ratio * 1.25;
      this.dark = this.paintPaper(k, null);
      this.lit = this.tint.map(t => this.paintPaper(k, t.c));
      this.boat = this.paintBoat(u * s.ratio);
    }

    // The sky with the moon, the hills and the forest; then the same picture upside down — for the water.
    paintShore() {
      const s = this.scene, u = s.unit, {canvas: sheet, ctx} = this.sheet(), W = s.width, H = s.height, shore = this.px(0, HZ).y, moon = this.px(MOON.x, MOON.y);
      const sky = ctx.createLinearGradient(0, Math.min(0, shore - 260 * u), 0, shore);
      sky.addColorStop(0, '#050817'); sky.addColorStop(.5, '#0d1a38'); sky.addColorStop(.86, '#24406a'); sky.addColorStop(1, '#3f6184');
      ctx.fillStyle = sky; ctx.fillRect(0, 0, W, shore + 1);
      ctx.globalCompositeOperation = 'lighter';
      this.glow(this.sprites.soft.blue, moon.x, moon.y, 380 * u, .5, ctx); this.glow(this.sprites.soft.white, moon.x, moon.y, 150 * u, .34, ctx);
      const band = kit.mistSprite([126, 160, 214], 12);
      for (const [x, y, w, h, a] of [[-420, -300, 900, 70, .34], [260, -318, 700, 46, .5], [-60, -250, 1300, 60, .42], [520, -262, 620, 50, .36], [-700, -240, 700, 46, .4]]) { const p = this.px(x, y); ctx.globalAlpha = a; ctx.drawImage(band, p.x - w / 2 * u, p.y - h * u, w * u, h * 2 * u); }
      ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
      const disc = ctx.createRadialGradient(moon.x - 10 * u, moon.y - 12 * u, 2 * u, moon.x, moon.y, MOON.r * u);
      disc.addColorStop(0, '#fffdf2'); disc.addColorStop(.7, '#e6edff'); disc.addColorStop(1, '#b9cbf2');
      ctx.fillStyle = disc; ctx.beginPath(); ctx.arc(moon.x, moon.y, MOON.r * u, 0, TAU); ctx.fill();
      const craters = rng(5);
      ctx.save(); ctx.beginPath(); ctx.arc(moon.x, moon.y, MOON.r * u, 0, TAU); ctx.clip();
      for (let k = 0; k < 16; k++) {                          // the seas of the moon: soft spots, no edges
        const a = craters() * TAU, r = craters() * 30, q = (7 + craters() * 13) * u, x = moon.x + Math.cos(a) * r * u, y = moon.y + Math.sin(a) * r * u, g = ctx.createRadialGradient(x, y, 0, x, y, q);
        g.addColorStop(0, 'rgba(120,142,194,.34)'); g.addColorStop(1, 'rgba(120,142,194,0)'); ctx.fillStyle = g; ctx.fillRect(x - q, y - q, q * 2, q * 2);
      }
      ctx.restore();
      // three rows of hills, each darker and with a forest that can be told tree by tree
      const X = W / 2 / u + 40;
      for (const [seed, base, height, color, tree, step] of [[21, -14, 92, '#27456a', 0, 0], [34, -6, 60, '#152a47', 15, 9], [55, 3, 32, '#091629', 30, 15]]) {
        const r = rng(seed), waves = Array.from({length: 4}, (_, k) => ({f: (.0021 + k * .0026) * (.8 + r() * .5), p: r() * TAU, a: 1 / (k + 1.2)}));
        const ridge = x => HZ + base - height * (.5 + .5 * waves.reduce((v, w) => v + Math.sin(x * w.f + w.p) * w.a, 0) / 1.9) - height * .42 * Math.pow(Math.min(1, Math.abs(x) / 820), 2);
        ctx.fillStyle = color; ctx.beginPath(); ctx.moveTo(0, shore + 2 * u);
        for (let x = -X; x <= X; x += 8) { const p = this.px(x, ridge(x)); ctx.lineTo(p.x, p.y); }
        ctx.lineTo(W, shore + 2 * u); ctx.closePath(); ctx.fill();
        if (tree) for (let x = -X; x < X; x += step * (.5 + r())) {
          const h = tree * (.55 + r() * .9), p = this.px(x, ridge(x) + 3), w = h * .2 * u, hh = h * u;
          ctx.beginPath(); ctx.moveTo(p.x, p.y - hh);
          for (let k = 1; k <= 4; k++) { ctx.lineTo(p.x + w * k / 4 * 1.25, p.y - hh * (1 - k / 4)); ctx.lineTo(p.x + w * k / 4 * .6, p.y - hh * (1 - k / 4) - hh * .03); }
          for (let k = 4; k >= 1; k--) { ctx.lineTo(p.x - w * k / 4 * .6, p.y - hh * (1 - k / 4) - hh * .03); ctx.lineTo(p.x - w * k / 4 * 1.25, p.y - hh * (1 - k / 4)); }
          ctx.closePath(); ctx.fill();
        }
      }
      this.land = sheet;
      // the mirror: the shore upside down, darker towards us; `mirrorH` pixels of it start at the water line
      const mirror = this.sheet(), m = mirror.ctx, deep = H - shore;
      this.shoreY = shore; this.deep = Math.max(4, deep);
      const tone = m.createLinearGradient(0, 0, 0, this.deep);
      tone.addColorStop(0, '#1a3152'); tone.addColorStop(.3, '#0c1a33'); tone.addColorStop(1, '#040816');
      m.fillStyle = tone; m.fillRect(0, 0, W, this.deep);
      m.save(); m.globalAlpha = .8; m.translate(0, 0); m.scale(1, -1.55); m.drawImage(sheet, 0, -shore, W, H); m.restore();
      const end = Math.max(4, shore * 1.55), fade = m.createLinearGradient(0, 0, 0, end);      // the picture of the sky ends softly
      fade.addColorStop(0, 'rgba(7,14,32,.1)'); fade.addColorStop(.5, 'rgba(7,14,32,.4)'); fade.addColorStop(.97, 'rgba(7,14,32,1)'); fade.addColorStop(1, 'rgba(7,14,32,1)');
      m.fillStyle = fade; m.fillRect(0, 0, W, end);
      const foot = m.createLinearGradient(0, end, 0, Math.max(end + 1, this.deep));
      foot.addColorStop(0, 'rgb(7,14,32)'); foot.addColorStop(1, 'rgb(4,8,20)'); m.fillStyle = foot; m.fillRect(0, end - 1, W, Math.max(1, H - end + 2));
      this.mirror = mirror.canvas;
    }

    // A folded paper boat; 110 × 120 units, the water line at (55, 96), the wick at (55, 58). With a colour the paper is
    // lit from inside, without one it is only touched by the moon.
    paintPaper(k, color) {
      const c = canvas(Math.max(2, Math.ceil(110 * k)), Math.max(2, Math.ceil(120 * k))), ctx = c.getContext('2d'), tone = (q, a = 1) => `rgba(${(color || [58, 74, 116]).map(v => Math.round(q < 0 ? v * (1 + q) : mix(v, 255, q))).join(',')},${a})`;
      ctx.scale(k, k); ctx.translate(55, 96); ctx.lineJoin = 'round'; ctx.lineCap = 'round';
      const fold = (pts, paint) => { ctx.fillStyle = paint; ctx.beginPath(); pts.forEach(([x, y], j) => j ? ctx.lineTo(x, y) : ctx.moveTo(x, y)); ctx.closePath(); ctx.fill(); }, inside = (r, stops) => { const g = ctx.createRadialGradient(0, -36, 1, 0, -32, r); stops.forEach(([at, v]) => g.addColorStop(at, v)); return g; };
      // the sail: two halves, the far side of the hull, the near side of it
      fold([[0, -74], [-25, -24], [0, -20]], color ? inside(44, [[0, '#fffdf2'], [.3, tone(.66)], [1, tone(-.06)]]) : tone(.1));
      fold([[0, -74], [25, -24], [0, -20]], color ? inside(44, [[0, '#fff8e2'], [.26, tone(.5)], [1, tone(-.26)]]) : tone(-.3));
      fold([[-48, -34], [-22, -25], [22, -25], [48, -34], [26, -14], [-26, -14]], color ? tone(-.45) : tone(-.55));
      fold([[-48, -34], [-14, -17], [0, 1], [-27, 1]], color ? inside(52, [[0, tone(.72)], [.4, tone(.26)], [1, tone(-.24)]]) : tone(0));
      fold([[48, -34], [14, -17], [0, 1], [27, 1]], color ? inside(52, [[0, tone(.6)], [.4, tone(.12)], [1, tone(-.38)]]) : tone(-.34));
      fold([[-14, -17], [14, -17], [0, 1]], color ? inside(40, [[0, tone(.9)], [.5, tone(.4)], [1, tone(.04)]]) : tone(-.14));
      // the edges of the folds catch the light
      ctx.strokeStyle = color ? 'rgba(255,250,236,.7)' : 'rgba(160,188,240,.5)'; ctx.lineWidth = .9; ctx.beginPath(); ctx.moveTo(-48, -34); ctx.lineTo(-14, -17); ctx.lineTo(14, -17); ctx.lineTo(48, -34); ctx.moveTo(-25, -24); ctx.lineTo(0, -74); ctx.lineTo(25, -24); ctx.stroke();
      return c;
    }

    // The ferryman in his boat; 300 × 220 units, the water line at (150, 180); the lantern hangs at (256, 92).
    paintBoat(k) {
      const c = canvas(Math.max(2, Math.ceil(300 * k)), Math.max(2, Math.ceil(220 * k))), ctx = c.getContext('2d');
      ctx.scale(k, k); ctx.translate(150, 180); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      ctx.strokeStyle = '#050a16'; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(-104, -168); ctx.lineTo(-34, 14); ctx.stroke();      // the pole
      ctx.fillStyle = '#060b18'; ctx.beginPath(); ctx.moveTo(-132, -44); ctx.bezierCurveTo(-92, -14, -60, -17, 0, -17); ctx.bezierCurveTo(60, -17, 84, -20, 122, -62); ctx.bezierCurveTo(112, -12, 84, 8, 40, 9); ctx.lineTo(-56, 9); ctx.bezierCurveTo(-98, 8, -124, -14, -132, -44); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = 'rgba(140,176,236,.5)'; ctx.lineWidth = 1.8; ctx.beginPath(); ctx.moveTo(-130, -43); ctx.bezierCurveTo(-92, -14, -60, -17, 0, -17); ctx.bezierCurveTo(60, -17, 84, -20, 121, -60); ctx.stroke();
      // the cloak and the hood
      ctx.fillStyle = '#070d1c'; ctx.beginPath(); ctx.moveTo(-74, -14); ctx.bezierCurveTo(-70, -60, -72, -92, -58, -112); ctx.bezierCurveTo(-60, -132, -46, -144, -35, -140); ctx.bezierCurveTo(-24, -137, -21, -124, -26, -112); ctx.bezierCurveTo(-8, -92, -14, -52, -4, -14); ctx.closePath(); ctx.fill();
      ctx.lineWidth = 8; ctx.strokeStyle = '#070d1c'; ctx.beginPath(); ctx.moveTo(-46, -100); ctx.quadraticCurveTo(-64, -92, -76, -97); ctx.moveTo(-30, -96); ctx.quadraticCurveTo(-48, -74, -64, -66); ctx.stroke();
      ctx.lineWidth = 1.8; ctx.strokeStyle = 'rgba(255,186,104,.62)'; ctx.beginPath(); ctx.moveTo(-31, -138); ctx.bezierCurveTo(-22, -134, -21, -124, -26, -112); ctx.bezierCurveTo(-8, -92, -14, -52, -4, -18); ctx.stroke();
      // the post with the lantern
      ctx.strokeStyle = '#060b18'; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(98, -34); ctx.bezierCurveTo(100, -80, 92, -112, 108, -112); ctx.stroke();
      ctx.lineWidth = 1.6; ctx.beginPath(); ctx.moveTo(106, -112); ctx.lineTo(106, -100); ctx.stroke();
      ctx.fillStyle = '#ffdf9e'; ctx.beginPath(); ctx.roundRect(99, -98, 14, 19, 3); ctx.fill(); ctx.strokeStyle = '#1a1008'; ctx.lineWidth = 2; ctx.stroke(); ctx.beginPath(); ctx.moveTo(97, -99); ctx.lineTo(106, -106); ctx.lineTo(115, -99); ctx.closePath(); ctx.fillStyle = '#1a1008'; ctx.fill();
      ctx.beginPath(); ctx.moveTo(106, -97); ctx.lineTo(106, -80); ctx.lineWidth = 1.2; ctx.stroke();
      return c;
    }

    // ---- The ceremony -------------------------------------------------------------------------------------
    arrive(i, t) {
      const s = this.scene;
      s.cue(t + 150, () => s.play(v => v.noise(v.ctx.currentTime, 1, .012, 'bandpass', 1100, 3000, .6, 1.6)), true);
      s.cue(t + LIT_AT, () => s.play(v => {
        const now = v.ctx.currentTime;
        v.duckMusic(); v.boom(0, .07);
        v.ping(196, now, .05, 2.4, .9); v.ping(392, now + .02, .03, 1.8, .9, 'sine');
        for (let k = 0; k < 3; k++) v.ping(880 * Math.pow(1.26, k), now + .1 + k * .09, .012, .5, .9, 'sine');      // drops
        v.tlink(i, .7, .3);
      }));
      this.signCue(i, DRAW_AT, () => s.play(v => { const now = v.ctx.currentTime; v.ping(293.7 * Math.pow(1.122, i % 5), now, .022, 2.2, 1, 'sine'); v.noise(now, 1.1, .008, 'lowpass', 900, 300, .8); }));
    }

    startFinale(t) {
      const s = this.scene;
      s.cue(t + F.morph, () => s.play(v => v.pad([146.8, 220, 293.7, 370], 0, 1.4, 1.6, 2.4, .028)), true);
      s.cue(t + 2600, () => s.play(v => { for (let k = 0; k < 5; k++) v.ping([587, 740, 880, 1109, 1175][k], v.ctx.currentTime + k * .24, .014, 1.6, 1, 'sine'); }), true);
    }

    // How rough the water is: 1 — until the last one is here, 0 — a mirror.
    roughness() {
      const last = Math.max(...this.scene.players.map((_, i) => this.signAge(i)));
      const first = Math.max(0, last);
      return last < 0 ? 1 : 1 - easeInOut(first / 1900);
    }

    draw(ft) {
      const s = this.scene, ctx = this.ctx, u = s.unit, t = s.time, reduced = s.reduced, finale = s.phase === 'finale', sp = this.sprites, W = s.width, H = s.height, n = s.players.length;
      const tw = reduced ? 5200 : t, rough = this.roughness(), wave = .16 + .84 * rough, away = s.players.map((_, i) => this.parting(i, ft)), gold = away.reduce((m, a) => m + a.gold, 0) / n;
      const ages = s.players.map((_, i) => this.age(i)), shore = this.shoreY, deep = this.deep;
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
      ctx.drawImage(this.land, 0, 0, W, H);
      ctx.globalCompositeOperation = 'lighter';
      for (const q of this.sky) { const p = this.px(q.x, q.y); if (p.x > -9 && p.x < W + 9) this.glow(sp.glow.white, p.x, p.y, (2.2 + 2.4 * q.s) * u, q.a * (reduced ? .7 : .62 + .38 * Math.sin(t / 900 * q.s + q.p))); }
      const fall = beat(t, 9000, 5);
      if (!reduced && fall.ms > 0 && fall.ms < 900 && fall.rand() < .6) {      // now and then a star falls behind the hills
        const q = fall.ms / 900, x0 = -520 + fall.rand() * 700, y0 = -436 + fall.rand() * 40, a = this.px(x0 + q * 220, y0 + q * 80), b = this.px(x0 + Math.max(0, q - .3) * 220, y0 + Math.max(0, q - .3) * 80);
        this.line([b, a], 1.5 * u, 'rgb(220,234,255)', Math.sin(Math.PI * q) * .8); this.glow(sp.glow.white, a.x, a.y, 9 * u, Math.sin(Math.PI * q));
      }

      // ---- The water: the mirror in strips, every strip shifted by the waves that run from the horizon to us
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
      const ratio = this.mirror.width / W, crest = this.crest;
      const shift = d => (Math.sin(9 / (d + .05) + tw / 620) * .6 + Math.sin(23 / (d + .09) - tw / 410) * .4) * (1.6 + 15 * d) * wave * u;
      for (let y = 0; y < deep;) {
        const d = y / deep, h = Math.max(1.5, 1.5 + d * 4.5), dx = shift(d);
        ctx.drawImage(this.mirror, 0, y * ratio, this.mirror.width, Math.max(1, h * ratio), dx - 18 * u, shore + y, W + 36 * u, h + .6);
        y += h;
      }
      ctx.globalCompositeOperation = 'lighter';
      const dot = 1 / s.ratio, first = Math.ceil(shore * s.ratio) * dot;      // whole pixels of the screen: strips must not overlap
      for (let k = 1, y = first - shore + dot; y < deep;) {                   // crests: rows of the wave picture in perspective
        const d = y / deep, h = Math.max(1, Math.round((1.2 + d * 1.6) * s.ratio)) * dot, row = ((1 / (d + .07)) * 104 + tw / 48) % 511, span = mix(1010, 330, Math.sqrt(d)), from = 512 - span / 2 + Math.sin(tw / 5200) * 10;
        ctx.globalAlpha = (.1 + .26 * Math.sin(Math.PI * Math.min(1, .08 + d * .98))) * (.08 + .92 * rough);
        ctx.drawImage(crest, from, row, span, 1, 0, first + k * dot, W, h);
        y += h; k += Math.round(h / dot);
      }
      // the path of the moon
      const mx = this.px(MOON.x, 0).x;
      for (const g of this.glints) {
        const y = g.d, p = reduced ? .5 : Math.pow(.5 + .5 * Math.sin(t / g.v + g.p), 2), size2 = (.4 + 1.2 * g.d) * g.w * u;
        ctx.globalAlpha = p * (.42 + .5 * (1 - g.d)) * (.2 + .8 * rough);
        ctx.drawImage(sp.glow.white, mx + g.x * u * (.4 + .6 * rough) - size2, shore + y * deep * .96 + 3 * u - (2 + 4 * g.d) * u, size2 * 2, (4 + 8 * g.d) * u);
      }
      ctx.globalAlpha = .16 + .05 * rough; ctx.drawImage(sp.soft.blue, mx - 170 * u, shore - 30 * u, 340 * u, deep * .9);
      const disc = HZ + (HZ - MOON.y) * 1.55;                  // the moon in the water gathers into one disc as it calms
      this.glow(sp.soft.white, mx + shift(near(disc)) * .5, this.px(0, disc).y, 120 * u, .2 + .12 * (1 - rough)); this.glow(sp.glow.white, mx + shift(near(disc)), this.px(0, disc).y, 66 * u, .26 + .2 * (1 - rough));
      if (rough < 1) for (const q of this.sky) {               // a calm lake has stars of its own
        const y = HZ + (HZ - q.y) * 1.55 + 6, p = this.px(q.x, y); if (p.y < H && p.x > 0 && p.x < W) this.glow(sp.glow.white, p.x, p.y, (2 + 2 * q.s) * u, q.a * .5 * (1 - rough) * (reduced ? .8 : .7 + .3 * Math.sin(t / 700 + q.p)));
      }
      const fish = beat(t, 6400, 41);                          // a fish somewhere far from the lanterns
      if (!reduced && fish.ms > 0 && fish.ms < 2600) { const x = (fish.rand() * 2 - 1) * 250, y = -60 + fish.rand() * 380; this.rings(x, y, fish.ms / 2600, 60, 'rgb(170,200,255)', .34 * (.35 + .65 * rough)); }

      // ---- The sign in the reflection
      const bend = p => ({x: p.x + Math.sin(p.y / (17 * u) + tw / 520) * (2 + 24 * rough) * u + Math.sin(p.y / (6.4 * u) - tw / 310) * 9 * rough * u, y: p.y});
      for (let i = 0; i < n; i++) {
        const sa = this.signAge(i);
        if (sa < DRAW_AT) continue;
        const q = reduced ? 1 : easeInOut((sa - DRAW_AT) / DRAW_LEN), seen = ease((sa - DRAW_AT) / (reduced ? 700 : 900)), g = finale ? this.goldAt(i, ft) : {flare: 0, hold: 0}, tint = this.tint[i], star = this.px(this.stars[i].x, this.stars[i].y), at = bend(star), pulse = reduced ? .5 : .5 + .5 * Math.sin(t / 1100 + i * 2), got = away[i].gold, flare = Math.max(g.flare, away[i].land >= 0 ? .8 * Math.pow(1 - clamp01(away[i].land / 1100), 2) : 0);
        for (const [share, glow, color] of [[1 - got, tint.glow, tint.line], [got, sp.glow.gold, 'rgb(255,196,112)']]) {
          const level = seen * share * (1 - .5 * g.hold); if (level < .01) continue;
          for (const run of this.inked[i]) { const line = Geo.partial(run, q).map(p => bend(this.px(p.x, p.y))); this.line(line, 20 * u, color, .1 * level); this.line(line, 8 * u, color, .42 * level); this.line(line, 2.4 * u, 'rgb(255,255,255)', .85 * level); }
          this.glow(glow, at.x, at.y, (34 + 5 * pulse) * u, level);
        }
        this.glow(sp.core, at.x, at.y, 4.2 * u, seen);
        if (flare > 0) { this.glow(sp.glow.gold, at.x, at.y, (60 + 110 * flare) * u, flare); if (!reduced) this.glow(sp.spikeGold, at.x, at.y, (70 + 140 * flare) * u, flare * .8); }
        if (away[i].land >= 0 && away[i].land < 1700) this.rings(this.stars[i].x, this.stars[i].y, away[i].land / 1700, 66, 'rgb(255,214,150)', .5);
        if (sa - DRAW_AT < 1700) this.rings(this.stars[i].x, this.stars[i].y, clamp01((sa - DRAW_AT) / 1700), 74, tint.line, .5);
      }
      if (gold > 0) { const c = this.px(0, CY); ctx.globalAlpha = .34 * gold; ctx.drawImage(sp.soft.gold, c.x - 520 * u, c.y - 260 * u, 1040 * u, 520 * u); }

      // ---- The ferryman
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
      const bob = reduced ? 0 : Math.sin(t / 1500) * 1.8, rock = reduced ? 0 : Math.sin(t / 1900 + 1) * .016, b = this.px(BOAT.x, BOAT.y + bob), bs = BOAT.s * u;
      ctx.save(); ctx.translate(b.x, b.y); ctx.scale(1, -.62); ctx.globalAlpha = .5; ctx.drawImage(this.boat, -150 * bs, -180 * bs, 300 * bs, 220 * bs); ctx.restore();
      ctx.save(); ctx.translate(b.x, b.y); ctx.rotate(rock); ctx.globalAlpha = 1; ctx.drawImage(this.boat, -150 * bs, -180 * bs, 300 * bs, 220 * bs); ctx.restore();
      const wick = this.px(BOAT.x + 106 * BOAT.s, BOAT.y + bob - 88 * BOAT.s), fl = reduced ? 0 : Math.sin(t / 170) * .05 + Math.sin(t / 71) * .03;
      ctx.globalCompositeOperation = 'lighter';
      this.glow(sp.soft.warm, wick.x, wick.y, 84 * u, .4 + fl); this.glow(sp.glow.warm, wick.x, wick.y, 34 * u, .95); this.glow(sp.core, wick.x, wick.y, 3 * u, .9);
      this.streak(wick.x, b.y + 10 * u, 130, sp.glow.warm, .5 + fl, rough, 3, tw, .7);

      // ---- The lanterns
      for (let i = 0; i < n; i++) {
        const l = this.lamps[i], age = ages[i], k = size(l.y), base = this.px(l.x, l.y), lw = 55 * k * .92, dim = 1 - .78 * away[i].left;
        const on = age < 0 ? 0 : reduced ? ease((age - 400) / 700) : ease((age - LIT_AT) / 420), lit = on * dim, since = age - LIT_AT, flash = reduced || on <= 0 || since > 1500 ? 0 : 1 - easeOut(since / 1500), tint = this.tint[i];
        const sway = reduced ? 0 : Math.sin(t / 1300 * l.v + l.p), y = base.y + sway * 1.6 * k * u, x = base.x + (reduced ? 0 : Math.sin(t / 3100 + l.p) * 5 * u), tilt = reduced ? 0 : Math.sin(t / 1700 * l.v + l.p * 2) * .05;
        const breath = reduced ? .5 : .5 + .5 * Math.sin(t / 1400 + i * 2.3) + .08 * Math.sin(t / 113 + i);
        // on the water: the colour, the streak, the upside-down boat
        ctx.globalCompositeOperation = 'lighter';
        if (on > 0) {
          const spill = (150 + 90 * flash) * k * u; ctx.globalAlpha = Math.min(1, (.42 + .08 * breath + .4 * flash) * lit);
          ctx.drawImage(tint.soft, x - spill, y - spill * .3, spill * 2, spill * .62);
          this.streak(x, y + 4 * u, 190 * k, tint.glow, (.62 + .1 * breath) * lit, rough, i, tw, k);
        }
        ctx.globalCompositeOperation = 'source-over';
        ctx.save(); ctx.translate(x + shift(near(l.y)) * .4, y + 3 * u); ctx.scale(l.turn, -.8); ctx.globalAlpha = lit > .5 ? .4 : .62;
        ctx.drawImage(lit > .5 ? this.lit[i] : this.dark, -lw * u, -96 * k * .92 * u, lw * 2 * u, 120 * k * .92 * u); ctx.restore();
        // the boat itself
        ctx.save(); ctx.translate(x, y); ctx.rotate(tilt); ctx.scale(l.turn, 1);
        ctx.globalAlpha = 1; ctx.drawImage(this.dark, -lw * u, -96 * k * .92 * u, lw * 2 * u, 120 * k * .92 * u);
        if (lit > 0) { ctx.globalAlpha = lit; ctx.drawImage(this.lit[i], -lw * u, -96 * k * .92 * u, lw * 2 * u, 120 * k * .92 * u); }
        ctx.restore();
        ctx.globalCompositeOperation = 'lighter';
        const heart = {x: x + 38 * k * Math.sin(tilt) * u, y: y - 36 * k * u};
        if (lit > 0) {                                           // the candle
          const f = reduced ? 1 : 1 + .1 * Math.sin(t / 150 + i * 2) + .06 * Math.sin(t / 67 + i), lean = reduced ? 0 : Math.sin(t / 420 + i) * 2 * k;
          this.glow(tint.glow, heart.x, heart.y, (70 + 110 * flash) * k * u, (.5 + .1 * breath) * lit); this.glow(sp.glow.warm, heart.x + lean * u, heart.y - 3 * k * u, 24 * k * f * u, .85 * lit);
          ctx.globalAlpha = lit; ctx.drawImage(sp.core, heart.x + (lean - 4 * k) * u, heart.y - 14 * k * f * u, 8 * k * u, 20 * k * f * u);
        }
        if (age >= 0 && since > -80 && since < 2600) { this.rings(l.x, l.y, clamp01((since + 80) / 1900), 120 * k, tint.line, .6); this.rings(l.x, l.y, clamp01((since - 420) / 1900), 120 * k, tint.line, .4); }
        if (!reduced && age >= 0 && since < 60) {               // the spark from the ferryman's lantern
          const q = clamp01(age / LIT_AT);
          for (let j = 12; j >= 0; j--) {
            const f = easeInOut(clamp01(q - j * .02)), fx = mix(wick.x, heart.x, f), low = mix(BOAT.y, l.y, f), fy = mix(wick.y, heart.y, f) - Math.sin(Math.PI * f) * 34 * u, a = (1 - j / 13) * ease(age / 180);
            this.glow(tint.glow, fx, fy, (30 - j * 1.9) * (.6 + .5 * near(low)) * u, a * .95);
            if (!(j % 3)) { const ry = this.px(0, low).y + 8 * u; ctx.globalAlpha = a * .4; ctx.drawImage(tint.glow, fx - 22 * u, ry - 4 * u, 44 * u, 8 * u); }
            if (!j) this.glow(sp.core, fx, fy, 3.8 * u, 1);
          }
        }
      }

      for (let i = 0; i < n; i++) this.spark(this.lampAt(i), bend(this.px(this.stars[i].x, this.stars[i].y)), away[i].fly, this.tint[i], 46);

      // ---- The air: mist over the far shore, fireflies, the reeds in front
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
      this.banks(this.fog, .62 - .18 * (1 - rough));
      ctx.globalCompositeOperation = 'lighter';
      for (const f of this.flies) {
        const a = reduced ? 1 : t / f.v + f.p, p = this.px(f.x + Math.sin(a) * f.a, f.y + Math.sin(a * 1.7 + f.p) * f.a * .6), on = reduced ? .5 : Math.pow(.5 + .5 * Math.sin(t / (f.v * .42) + f.p * 3), 2);
        this.glow(sp.glow.gold, p.x, p.y, 13 * u, .75 * on); this.glow(sp.core, p.x, p.y, 1.5 * u, on);
      }
      ctx.globalCompositeOperation = 'source-over'; ctx.lineCap = 'round';
      const wind = reduced ? 0 : Math.sin(t / 2600) * 6 + Math.sin(t / 5300) * 5;
      for (const r of this.reeds) {
        const x = s.cx + r.x * u, y = Math.max(H, this.px(0, LOW).y) + 8 * u, tip = {x: x + (r.lean - r.side * 10 + wind * (r.h / 190) + (reduced ? 0 : Math.sin(t / 900 + r.p) * 3)) * u, y: y - r.h * u}, mid = {x: x + r.lean * .2 * u, y: y - r.h * .55 * u};
        ctx.globalAlpha = 1; ctx.strokeStyle = '#0b1730'; ctx.lineWidth = r.w * u; ctx.beginPath(); ctx.moveTo(x, y); ctx.quadraticCurveTo(mid.x, mid.y, tip.x, tip.y); ctx.stroke();
        ctx.globalAlpha = .3; ctx.strokeStyle = '#8fb0ea'; ctx.lineWidth = .8 * u; ctx.beginPath(); ctx.moveTo(x + r.w * .5 * u, y); ctx.quadraticCurveTo(mid.x + r.w * .5 * u, mid.y, tip.x, tip.y); ctx.stroke(); ctx.globalAlpha = 1; ctx.strokeStyle = '#0d1830';
        if (r.head) { const a = Math.atan2(tip.y - mid.y, tip.x - mid.x); ctx.lineWidth = 8 * u; ctx.beginPath(); ctx.moveTo(tip.x - Math.cos(a) * 26 * u, tip.y - Math.sin(a) * 26 * u); ctx.lineTo(tip.x, tip.y); ctx.stroke(); ctx.globalAlpha = .4; ctx.strokeStyle = '#7f9fd8'; ctx.lineWidth = 1.1 * u; ctx.beginPath(); ctx.moveTo(tip.x - Math.cos(a) * 26 * u + 3 * u, tip.y - Math.sin(a) * 26 * u); ctx.lineTo(tip.x + 3 * u, tip.y); ctx.stroke(); }
      }
      ctx.globalAlpha = 1;
      if (finale) this.goldSign(ft, p => this.place(p), SCALE);
      for (let i = 0; i < n; i++) { const l = this.lamps[i], p = this.lampsPx[i]; this.label(i, this.anchors[i], {x: p.x + l.side * 30 * size(l.y) * u, y: p.y - 26 * size(l.y) * u}, ft); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // The light of a lamp drawn out over the water towards us: dashes that slide apart on the waves.
    streak(x, y, long, sprite, alpha, rough, seed, t, k) {
      const ctx = this.ctx, u = this.scene.unit;
      for (let j = 0; j < 13; j++) {
        const q = j / 13, w = (40 - 18 * q) * k * (1 + .3 * Math.sin(t / 260 + j * 2.1 + seed)) * u, dx = (Math.sin(t / 420 + j * 1.35 + seed * 2) * (2 + 12 * q) + Math.sin(t / 230 - j * 2.2) * 4 * q) * (.12 + .88 * rough) * k * u;
        ctx.globalAlpha = Math.min(1, alpha * 1.5 * Math.pow(1 - q, 1.1));
        ctx.drawImage(sprite, x + dx - w, y + (long * q - 6) * u, w * 2, (17 + 9 * q) * Math.max(.5, k) * u);
      }
    }

    // A ring that spreads over the water: `q` 0…1, `r` — how far, in units.
    rings(x, y, q, r, color, alpha) {
      if (q <= 0 || q >= 1) return;
      const ctx = this.ctx, u = this.scene.unit, p = this.px(x, y), flat = .22 + .16 * near(y);
      ctx.globalAlpha = alpha * Math.pow(1 - q, 1.4); ctx.strokeStyle = color; ctx.lineWidth = (2.2 - 1.2 * q) * u;
      for (const k of [1, .62]) { const a = r * easeOut(q) * k * u; ctx.beginPath(); ctx.ellipse(p.x, p.y, a, a * flat, 0, 0, TAU); ctx.stroke(); }
    }

    destroy() { this.scene.title.style.top = ''; }
  }

  Scene.registerIntro('lake', {name: 'Озеро перевозчика', label: 'Кораблики участников', create: scene => new LakeIntro(scene)});
})();
