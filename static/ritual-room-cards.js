/* Room «Карты судьбы»: the warm dark of a fortune-teller's room, candles far away, a great wheel of stars turning slowly
   behind. A card lies in the air in front of every player, face down. The sign of what the player is doing glows in its
   middle, and every division of the tutorial draws one more gold ornament around it. In a fight claws flash across the
   card and it trembles, loot pours gold dust, a rest lights a candle under it. A ready player's card turns over: an
   arcanum of the player's colour under the campaign sign. When all are ready the spread opens like a fan and threads of
   light go up from the cards to the great sign. */
(function () {
  'use strict';
  const Scene = window.RitualScene, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng} = kit;
  const CW = 150, CH = 240, PAD = 10, MID = -22, FLOOR = 138;               // the card, its middle, the edge of the black glass below
  const tone = (c, k, w = 0) => `rgb(${c.map(v => Math.round(Math.min(255, mix(v * k, 255, w)))).join(',')})`;
  const arc = (x, y, r, a0 = 0, a1 = TAU, ry = r) => { const n = Math.max(6, Math.ceil(Math.abs(a1 - a0) * Math.max(r, ry) / 3)); return Array.from({length: n + 1}, (_, k) => [x + Math.cos(mix(a0, a1, k / n)) * r, y + Math.sin(mix(a0, a1, k / n)) * ry]); };
  const frame = (w, h, r) => [[0, -h], ...arc(w - r, -h + r, r, -Math.PI / 2, 0), ...arc(w - r, h - r, r, 0, Math.PI / 2), ...arc(-w + r, h - r, r, Math.PI / 2, Math.PI), ...arc(-w + r, -h + r, r, Math.PI, Math.PI * 1.5), [0, -h]];
  const four = list => list.flatMap(p => [[1, 1], [-1, 1], [1, -1], [-1, -1]].map(([a, b]) => p.map(([x, y]) => [x * a, y * b])));
  const two = list => list.flatMap(p => [1, -1].map(b => p.map(([x, y]) => [x, y * b])));
  const star = (x, y, r, k = .34, many = 4, turn = 0) => Array.from({length: many * 2 + 1}, (_, j) => { const a = turn - Math.PI / 2 + j * Math.PI / many, q = j % 2 ? r * k : r; return [x + Math.cos(a) * q, y + Math.sin(a) * q]; });
  // The back of a card: what every division of the tutorial adds, as lines in the units of the card.
  const BACK = [
    [arc(0, 0, 33)],
    [frame(68, 113, 9)],
    [frame(62, 107, 6), ...four([[[62, 92], [54, 99], [46, 107]]])],
    [arc(0, 0, 38), ...Array.from({length: 24}, (_, k) => { const a = k / 24 * TAU; return [[Math.cos(a) * 38, Math.sin(a) * 38], [Math.cos(a) * 41.5, Math.sin(a) * 41.5]]; })],
    Array.from({length: 16}, (_, k) => { const a = (k + .5) / 16 * TAU, r = k % 2 ? 50 : 56; return [[Math.cos(a - .07) * 43, Math.sin(a - .07) * 43], [Math.cos(a) * r, Math.sin(a) * r], [Math.cos(a + .07) * 43, Math.sin(a + .07) * 43]]; }),
    two([arc(0, 78, 12, .5, Math.PI - .5), [...arc(0, 78, 13, -.35, Math.PI + .35), ...arc(0, 71, 12.6, Math.PI - .12, .12)], star(0, 73, 5)]),
    four([arc(62, 107, 24, Math.PI, Math.PI * 1.5), arc(62, 107, 17, Math.PI, Math.PI * 1.5), ...[.2, .4, .6, .8].map(q => { const a = Math.PI * (1 + q / 2); return [[62 + Math.cos(a) * 17, 107 + Math.sin(a) * 17], [62 + Math.cos(a) * 30, 107 + Math.sin(a) * 30]]; })]),
    four([[...Array.from({length: 15}, (_, k) => { const q = k / 14; return [58 - 7 * Math.sin(q * Math.PI * 1.1) - 3 * q, 8 + q * 56]; }), ...arc(45, 64, 6, 0, Math.PI * 1.5)], [[52, 36], [44, 42], [38, 54]], arc(36, 58, 4, -.6, Math.PI * 1.4)]),
    [...four([star(28, 80, 5), star(40, 66, 3)]), ...two([star(0, 97, 4.4), [[-34, 100], [-12, 100]], [[12, 100], [34, 100]]]), arc(0, 0, 60, -.34, .34), arc(0, 0, 60, Math.PI - .34, Math.PI + .34)]
  ];
  const ROMAN = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII'];

  class CardsRoom extends kit.RoomBase {
    constructor(scene) {
      super(scene, 'cards');
      const rand = rng(3301);
      this.tint = scene.players.map((_, i) => { const c = HUES[i % HUES.length]; return {rgb: c, glow: kit.glowSprite(c), soft: kit.softSprite(c), ink: tone(c, .07), deep: tone(c, .17), dark: tone(c, .32), mid: tone(c, .62), light: tone(c, .98, .22), hot: tone(c, 1, .72)}; });
      this.deal = scene.players.map((_, i) => i % 8);
      this.haze = [{x: -420, y: -60, r: 640, c: 'red', a: .22, v: 12000}, {x: 460, y: -90, r: 660, c: 'violet', a: .24, v: 14000}, {x: 0, y: 130, r: 820, c: 'ember', a: .3, v: 9000}].map(h => ({...h, p: rand() * TAU}));
      this.candles = Array.from({length: 34}, (_, k) => { const far = rand(); return {x: (rand() * 2 - 1) * 1150, y: mix(96, -70, Math.pow(rand(), 1.6)), r: mix(9, 34, Math.pow(far, 2)), a: mix(.5, .16, far), p: rand() * TAU, v: 700 + rand() * 1500, warm: k % 5 ? 'ember' : 'gold'}; });
      this.dust = Array.from({length: 60}, () => ({x: (rand() * 2 - 1) * 1000, y: rand(), v: .004 + rand() * .01, p: rand() * TAU, s: .5 + rand() * .9}));
      const bank = (many, y, dy, h, a, v) => Array.from({length: many}, (_, k) => ({x: rand() * 2600, y: y + (rand() - .5) * dy, w: 480 + rand() * 520, h: h * (.7 + rand() * .6), v: (k % 2 ? 1 : -1) * (v + rand() * v), a: a * (.7 + rand() * .6), p: rand() * TAU}));
      this.smoke = bank(7, 128, 50, 50, .42, 9); this.pale = kit.mistSprite([190, 128, 112], 21);
      this.mirror = kit.canvas(2, 2); this.backs = scene.players.map(() => ({key: '', img: kit.canvas(2, 2)}));
    }

    arrange() {
      const s = this.scene, n = s.players.length, u = s.unit, pitch = this.pitch = Math.min(250, 1500 / n), K = this.K = Math.min(1.16, (pitch - 30) / CW);
      this.xs = s.players.map((_, i) => (i - (n - 1) / 2) * pitch);
      this.anchors = this.xs.map(x => this.px(x, MID)); this.backs.forEach(b => { b.key = ''; });
      this.wheel = this.paintWheel(); this.faces = s.players.map((_, i) => this.paintFace(i));
      this.nodes.forEach((node, i) => { const p = this.px(this.xs[i], 200); this.put(node.card, p.x, p.y, (pitch - 22) * u); const size = 40 * K * u, q = this.px(this.xs[i], MID); this.put(node.icon, q.x, q.y - size / 2, size); node.lift = null; });
    }

    // ---- What is painted once -----------------------------------------------------------------------------
    paintWheel() {
      const R = 330, k = this.scene.ratio * this.scene.unit, c = kit.canvas(Math.ceil(R * 2 * k), Math.ceil(R * 2 * k)), ctx = c.getContext('2d'); ctx.scale(k, k); ctx.translate(R, R); ctx.strokeStyle = ctx.fillStyle = '#e7b878'; ctx.lineWidth = 1;
      const ring = (r, w = 1) => { ctx.lineWidth = w; ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.stroke(); }; ring(326, 1.4); ring(318, .7); ring(276, 1); ring(196, .8); ring(190, .8); ring(92, 1);
      ctx.lineWidth = .9; ctx.beginPath(); for (let j = 0; j < 144; j++) { const a = j / 144 * TAU, r0 = j % 12 ? j % 4 ? 312 : 306 : 276; ctx.moveTo(Math.cos(a) * r0, Math.sin(a) * r0); ctx.lineTo(Math.cos(a) * 318, Math.sin(a) * 318); } ctx.stroke();
      ctx.beginPath(); for (const turn of [0, 1, 2]) for (let j = 0; j <= 4; j++) { const a = (turn * 30 + j * 90) / 360 * TAU; ctx[j ? 'lineTo' : 'moveTo'](Math.cos(a) * 276, Math.sin(a) * 276); } ctx.stroke(); ctx.beginPath(); for (let j = 0; j < 24; j++) { const a = j / 24 * TAU; ctx.moveTo(Math.cos(a) * 92, Math.sin(a) * 92); ctx.lineTo(Math.cos(a) * (j % 2 ? 130 : 190), Math.sin(a) * (j % 2 ? 130 : 190)); } ctx.stroke();
      const rand = rng(12); for (let j = 0; j < 12; j++) { const a = (j + .5) / 12 * TAU; const pts = Array.from({length: 4 + j % 3}, (_, q) => [Math.cos(a) * 297 + (rand() - .5) * 36 + (q - 2) * 7, Math.sin(a) * 297 + (rand() - .5) * 26]); ctx.lineWidth = .7; ctx.beginPath(); pts.forEach((p, q) => ctx[q ? 'lineTo' : 'moveTo'](p[0], p[1])); ctx.stroke(); ctx.beginPath(); for (const p of pts) { ctx.moveTo(p[0] + 2, p[1]); ctx.arc(p[0], p[1], 2, 0, TAU); } ctx.fill(); }
      return c;
    }

    card(c, K) { const k = K * this.scene.ratio * this.scene.unit; c.width = Math.ceil((CW + PAD * 2) * k); c.height = Math.ceil((CH + PAD * 2) * k); const ctx = c.getContext('2d'); ctx.scale(k, k); ctx.translate(CW / 2 + PAD, CH / 2 + PAD); ctx.lineJoin = ctx.lineCap = 'round'; return ctx; }
    body(ctx, r = 12) { const w = CW / 2, h = CH / 2; ctx.beginPath(); ctx.moveTo(-w + r, -h); ctx.arcTo(w, -h, w, h, r); ctx.arcTo(w, h, -w, h, r); ctx.arcTo(-w, h, -w, -h, r); ctx.arcTo(-w, -h, w, -h, r); ctx.closePath(); }
    gold(ctx, pts, q = 1, width = 1.15, alpha = 1) { const p = q >= 1 ? pts : pts.slice(0, Math.max(2, Math.ceil(pts.length * q))); for (const [w, color, a] of [[width * 3.4, 'rgb(255,158,70)', .2], [width, '#f1cd8c', 1]]) { ctx.lineWidth = w; ctx.strokeStyle = color; ctx.globalAlpha = a * alpha; ctx.beginPath(); p.forEach(([x, y], k) => ctx[k ? 'lineTo' : 'moveTo'](x, y)); ctx.stroke(); } ctx.globalAlpha = 1; }

    back(i) {
      const level = this.level(i) / this.scene.segments * 8, key = String(Math.round(level * 50)), b = this.backs[i]; if (b.key === key) return b.img; b.key = key; const ctx = this.card(b.img, this.K), tint = this.tint[i];
      this.body(ctx); const g = ctx.createLinearGradient(0, -CH / 2, 0, CH / 2); g.addColorStop(0, '#1c0f19'); g.addColorStop(.5, '#130a13'); g.addColorStop(1, '#0a060c'); ctx.fillStyle = g; ctx.fill(); ctx.save(); ctx.clip(); ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = .34; ctx.drawImage(tint.soft, -110, -110, 220, 220); ctx.restore(); ctx.strokeStyle = 'rgba(240,196,150,.42)'; ctx.lineWidth = 1; this.body(ctx); ctx.stroke();
      BACK.forEach((lines, k) => { const q = k ? easeInOut(clamp01(level - k + 1)) : 1; if (q > 0) for (const p of lines) this.gold(ctx, p, q, k === 1 ? 1.5 : 1.05, k ? .95 : .7); }); return b.img;
    }

    // An arcanum: a small landscape of the player's colour in an arch, all in silhouettes.
    paintFace(i) {
      const c = kit.canvas(2, 2), ctx = this.card(c, this.K), tint = this.tint[i], kind = this.deal[i], rand = rng(70 + i * 13), sp = this.sprites, w = 60, top = -103, low = 88;
      this.body(ctx); let g = ctx.createLinearGradient(0, -CH / 2, 0, CH / 2); g.addColorStop(0, '#191019'); g.addColorStop(1, '#0c070d'); ctx.fillStyle = g; ctx.fill(); ctx.strokeStyle = 'rgba(255,220,170,.75)'; ctx.lineWidth = 1.2; ctx.stroke();
      const window_ = () => { ctx.beginPath(); ctx.moveTo(-w, low); ctx.lineTo(-w, top + w); ctx.arc(0, top + w, w, Math.PI, 0); ctx.lineTo(w, low); ctx.closePath(); }; ctx.save(); window_(); ctx.clip();
      g = ctx.createLinearGradient(0, top, 0, low); g.addColorStop(0, tint.deep); g.addColorStop(.42, tint.dark); g.addColorStop(.74, tint.mid); g.addColorStop(1, tint.dark); ctx.fillStyle = g; ctx.fillRect(-w, top, w * 2, low - top); ctx.globalCompositeOperation = 'lighter';
      for (let k = 0; k < 26; k++) { const x = (rand() * 2 - 1) * w, y = mix(top, 10, rand()), r = .6 + rand() * 1.1; ctx.globalAlpha = .3 + rand() * .6; ctx.drawImage(sp.core, x - r * 2, y - r * 2, r * 4, r * 4); }
      const glow = (img, x, y, r, a) => { ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = a; ctx.drawImage(img, x - r, y - r, r * 2, r * 2); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over'; };
      const disc = (x, y, r) => { glow(tint.soft, x, y, r * 2.6, .95); glow(tint.glow, x, y, r * 1.8, .7); const d = ctx.createLinearGradient(0, y - r, 0, y + r); d.addColorStop(0, tint.hot); d.addColorStop(1, tint.light); ctx.fillStyle = d; ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill(); };
      const fill = (trace, color = tint.ink, rim = tint.light) => { if (rim) { ctx.save(); ctx.translate(0, -1); ctx.fillStyle = ctx.strokeStyle = rim; ctx.globalAlpha = .75; ctx.beginPath(); trace(ctx); ctx.fill(); ctx.restore(); } ctx.globalAlpha = 1; ctx.fillStyle = color; ctx.beginPath(); trace(ctx); ctx.fill(); };
      const land = (y, high, seed, color, rim, rough = 1) => fill(q => { q.moveTo(-w - 2, low + 4); for (let x = -w - 2; x <= w + 2; x += 2) q.lineTo(x, y - high * (.5 + .34 * Math.sin(x / 23 + seed) + .16 * Math.sin(x / 9 + seed * 2) + .05 * rough * Math.sin(x / 2.7 + seed))); q.lineTo(w + 2, low + 4); q.closePath(); }, color, rim);
      const peaks = (y, pts, color, rim) => fill(q => { q.moveTo(-w - 2, low + 4); q.lineTo(-w - 2, y); for (const [x, h] of pts) q.lineTo(x, y - h); q.lineTo(w + 2, y); q.lineTo(w + 2, low + 4); q.closePath(); }, color, rim);
      const water = (y, x0 = 0, width = 26) => { g = ctx.createLinearGradient(0, y, 0, low); g.addColorStop(0, tint.mid); g.addColorStop(1, tint.deep); ctx.fillStyle = g; ctx.fillRect(-w, y, w * 2, low - y); ctx.fillStyle = tint.hot; for (let k = 0; k < 15; k++) { const q = k / 14, l = (width * (1 - .4 * q)) * (.35 + rand() * .65); ctx.globalAlpha = .75 * (1 - q * .7); ctx.fillRect(x0 + (rand() - .5) * 14 - l / 2, y + 1.5 + q * (low - y - 4), l, 1); } ctx.globalAlpha = 1; };
      const haze = (y, a) => { ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = a; ctx.drawImage(tint.soft, -w * 1.5, y - 22, w * 3, 44); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over'; };
      const rays = (x, y, r0, r1, many, wide) => { ctx.globalCompositeOperation = 'lighter'; ctx.fillStyle = tint.light; ctx.globalAlpha = .3; ctx.beginPath(); for (let k = 0; k < many; k++) { const a = k / many * TAU - Math.PI / 2, r = k % 2 ? mix(r0, r1, .55) : r1; ctx.moveTo(x + Math.cos(a - wide) * r0, y + Math.sin(a - wide) * r0); ctx.lineTo(x + Math.cos(a) * r, y + Math.sin(a) * r); ctx.lineTo(x + Math.cos(a + wide) * r0, y + Math.sin(a + wide) * r0); } ctx.fill(); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over'; };
      if (kind === 0) {      // the Sword
        disc(0, -8, 33); rays(0, -8, 37, 86, 24, .045); land(52, 26, 1, tint.deep, tint.mid); haze(50, .5);
        ctx.save(); ctx.translate(4, 4); ctx.rotate(.3); fill(q => { q.moveTo(-6, -20); q.lineTo(6, -20); q.lineTo(4.6, 70); q.lineTo(-4.6, 70); q.closePath(); q.moveTo(-17, -32); q.quadraticCurveTo(-15, -23, -5, -25); q.lineTo(5, -25); q.quadraticCurveTo(15, -23, 17, -32); q.quadraticCurveTo(19, -18, 6, -18); q.lineTo(-6, -18); q.quadraticCurveTo(-19, -18, -17, -32); q.closePath(); q.rect(-2.6, -48, 5.2, 24); q.moveTo(5.4, -51); q.arc(0, -51, 5.4, 0, TAU); }); ctx.strokeStyle = tint.light; ctx.globalAlpha = .85; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(0, -15); ctx.lineTo(0, 64); ctx.stroke(); ctx.restore(); ctx.globalAlpha = 1; land(78, 24, 3.4, tint.ink, tint.light);
      } else if (kind === 1) {      // the Moon
        glow(tint.soft, 0, -20, 80, .95); glow(tint.glow, 0, -20, 52, .6); ctx.fillStyle = tint.hot; ctx.beginPath(); ctx.arc(0, -20, 31, -Math.PI * .62, Math.PI * .62); ctx.arc(-12.5, -20, 27.5, Math.PI * .56, -Math.PI * .56, true); ctx.closePath(); ctx.fill(); peaks(44, [[-52, 14], [-38, 26], [-22, 8], [-6, 18], [14, 4], [30, 22], [44, 34], [58, 16]], tint.deep, tint.mid); haze(44, .55); water(44, 6); fill(q => { q.moveTo(-64, 92); q.lineTo(-64, 66); q.quadraticCurveTo(-40, 62, -20, 76); q.quadraticCurveTo(10, 86, 30, 92); q.closePath(); }); fill(q => { for (const [x, h] of [[-50, 34], [-42, 44], [-34, 28]]) for (let k = 0; k < 4; k++) { const y = 70 - h * k / 4.4, r = 7 * (1 - k * .2); q.moveTo(x - r, y); q.lineTo(x, y - h * .42); q.lineTo(x + r, y); q.closePath(); } }, tint.ink, null);
      } else if (kind === 2) {      // the Tree
        disc(0, -22, 40); land(60, 14, 2, tint.deep, tint.mid); haze(56, .5); const limbs = []; const grow = (x, y, a, l, t2, d) => { const x1 = x + Math.cos(a) * l, y1 = y + Math.sin(a) * l; limbs.push([x, y, x1, y1, t2, d]); if (d < 6) for (const q of [-1, 1]) grow(x1, y1, a + q * (.34 + rand() * .22), l * (.74 + rand() * .1), t2 * .66, d + 1); }; grow(0, 70, -Math.PI / 2, 28, 7, 0);
        ctx.strokeStyle = tint.ink; for (let d = 0; d <= 6; d++) { ctx.beginPath(); for (const b of limbs) if (b[5] === d) { ctx.moveTo(b[0], b[1]); ctx.lineTo(b[2], b[3]); ctx.lineWidth = b[4]; } ctx.stroke(); } ctx.fillStyle = tint.ink; ctx.beginPath(); for (const b of limbs) if (b[5] > 3) { const r = 2 + rand() * 2.6; ctx.moveTo(b[2] + r, b[3]); ctx.arc(b[2], b[3], r, 0, TAU); } ctx.fill(); ctx.fillStyle = tint.light; ctx.globalAlpha = .8; ctx.beginPath(); for (const b of limbs) if (b[5] === 6 && rand() < .34) { ctx.moveTo(b[2] + 1.3, b[3] - 1); ctx.arc(b[2], b[3] - 1, 1.3, 0, TAU); } ctx.fill(); ctx.globalAlpha = 1; land(84, 18, .6, tint.ink, tint.light);
      } else if (kind === 3) {      // the Sun
        rays(0, 2, 34, 96, 32, .05); disc(0, 2, 30); peaks(58, [[-50, 10], [-34, 32], [-14, 12], [6, 24], [24, 8], [44, 30], [58, 14]], tint.deep, tint.mid); haze(56, .55); land(76, 18, 2.2, tint.dark, tint.mid); land(90, 20, 4.8, tint.ink, tint.light); ctx.strokeStyle = tint.ink; ctx.lineWidth = 1.5; ctx.beginPath(); for (const [x, y, r] of [[-30, -38, 6], [-17, -46, 5], [30, -30, 5]]) { ctx.moveTo(x - r, y - r * .5); ctx.quadraticCurveTo(x - r * .4, y - r * .6, x, y); ctx.quadraticCurveTo(x + r * .4, y - r * .6, x + r, y - r * .5); } ctx.stroke();
      } else if (kind === 4) {      // the Star
        glow(tint.soft, 0, -24, 84, .95); rays(0, -24, 8, 74, 8, .16); ctx.fillStyle = tint.hot; for (const [r, k, m, a] of [[38, .16, 4, 0], [22, .26, 4, Math.PI / 4]]) { ctx.beginPath(); star(0, -24, r, k, m, a).forEach(([x, y], j) => ctx[j ? 'lineTo' : 'moveTo'](x, y)); ctx.fill(); } glow(sp.core, 0, -24, 9, 1); for (const [x, y, r] of [[-38, -44, 6], [40, -38, 7], [-30, 8, 5], [34, 10, 5], [-46, -14, 4], [12, -72, 5]]) { ctx.fillStyle = tint.hot; ctx.beginPath(); star(x, y, r, .2).forEach(([a, b], j) => ctx[j ? 'lineTo' : 'moveTo'](a, b)); ctx.fill(); }
        peaks(62, [[-56, 18], [-36, 44], [-26, 30], [-10, 12], [12, 20], [30, 50], [40, 36], [56, 18]], tint.deep, tint.light); haze(62, .6); water(66, 0, 40); land(96, 18, 3, tint.ink, tint.light);
      } else if (kind === 5) {      // the Ship
        disc(8, -14, 36); water(50, 8, 44); fill(q => { q.moveTo(-32, 42); q.quadraticCurveTo(-20, 48, 0, 47); q.quadraticCurveTo(22, 47, 36, 36); q.lineTo(33, 48); q.quadraticCurveTo(26, 58, 10, 59); q.lineTo(-14, 59); q.quadraticCurveTo(-28, 57, -32, 42); q.closePath(); }); ctx.strokeStyle = tint.ink; ctx.lineWidth = 1.8; ctx.beginPath(); ctx.moveTo(-12, 48); ctx.lineTo(-12, -36); ctx.moveTo(12, 48); ctx.lineTo(12, -44); ctx.moveTo(34, 38); ctx.lineTo(50, 26); ctx.stroke(); const sail = (x, y, a, h) => fill(q => { q.moveTo(x - a, y); q.lineTo(x + a, y); q.quadraticCurveTo(x + a + 6, y + h * .55, x + a * .94, y + h); q.quadraticCurveTo(x, y + h * .8, x - a * .94, y + h); q.quadraticCurveTo(x - a + 6, y + h * .5, x - a, y); q.closePath(); }); sail(-12, -32, 9, 18); sail(-12, -11, 12.5, 26); sail(12, -39, 10, 20); sail(12, -16, 14, 30); fill(q => { q.moveTo(48, 27); q.lineTo(17, -28); q.quadraticCurveTo(28, 4, 24, 34); q.closePath(); }); haze(58, .35);
      } else if (kind === 6) {      // the Tower
        disc(-18, -32, 25); land(58, 24, 5, tint.deep, tint.mid); haze(54, .5); fill(q => { q.moveTo(-64, 92); q.lineTo(-20, 92); q.quadraticCurveTo(-8, 60, 4, 50); q.lineTo(4, -20); q.lineTo(0, -25); q.lineTo(0, -35); for (let k = 0; k < 4; k++) { q.lineTo(k * 9, -41); q.lineTo(k * 9 + 5, -41); q.lineTo(k * 9 + 5, -35); q.lineTo(k * 9 + 9, -35); } q.lineTo(36, -25); q.lineTo(32, -20); q.lineTo(32, 46); q.quadraticCurveTo(50, 56, 64, 80); q.lineTo(64, 92); q.closePath(); q.moveTo(8, -35); q.lineTo(18, -62); q.lineTo(28, -35); q.closePath(); }); for (const [x, y, r] of [[18, -8, 2.6], [12, 14, 2.2], [24, 32, 2.2]]) { glow(sp.glow.ember, x, y, 15, .9); ctx.fillStyle = '#ffdf9e'; ctx.beginPath(); ctx.moveTo(x - r, y + 5); ctx.lineTo(x - r, y - 3); ctx.arc(x, y - 3, r, Math.PI, 0); ctx.lineTo(x + r, y + 5); ctx.fill(); } land(96, 22, 2, tint.ink, tint.light);
      } else {      // the Gate
        glow(tint.soft, 0, 0, 84, 1); fill(q => { q.moveTo(-64, 92); q.lineTo(-64, 10); q.quadraticCurveTo(-52, -6, -44, -34); q.quadraticCurveTo(-28, -72, 0, -76); q.quadraticCurveTo(28, -72, 44, -34); q.quadraticCurveTo(52, -6, 64, 10); q.lineTo(64, 92); q.closePath(); }, tint.deep, tint.mid); g = ctx.createLinearGradient(0, -50, 0, 46); g.addColorStop(0, tint.light); g.addColorStop(1, tint.hot); ctx.fillStyle = g; ctx.beginPath(); ctx.moveTo(-19, 44); ctx.lineTo(-19, -20); ctx.arc(0, -20, 19, Math.PI, 0); ctx.lineTo(19, 44); ctx.fill(); glow(tint.glow, 0, 6, 66, .85); for (let k = 0; k < 7; k++) { const y = 44 + k * 7, a = 23 + k * 6.4; ctx.fillStyle = k % 2 ? tint.deep : tint.dark; ctx.fillRect(-a, y, a * 2, 7.4); ctx.fillStyle = tint.light; ctx.globalAlpha = .85 - k * .1; ctx.fillRect(-a, y, a * 2, 1); ctx.globalAlpha = 1; } for (const d of [-1, 1]) fill(q => { q.rect(d * 27 - 4, -22, 8, 66); q.rect(d * 27 - 6.5, -27, 13, 5.5); q.rect(d * 27 - 6.5, 40, 13, 5.5); });
      }
      ctx.globalCompositeOperation = 'multiply'; g = ctx.createRadialGradient(0, 0, 50, 0, 0, 118); g.addColorStop(0, '#fff'); g.addColorStop(1, '#6a5f74'); ctx.fillStyle = g; ctx.fillRect(-w, top, w * 2, low - top); ctx.restore();
      const line = (pts, width, a) => this.gold(ctx, pts, 1, width, a); line([[-w, low], [-w, top + w], ...arc(0, top + w, w, Math.PI, TAU), [w, low], [-w, low]], 1.5, 1); line(frame(69, 114, 9), 1, .9); for (const d of [-1, 1]) { line(star(d * 56, -101, 5), 1, 1); line(arc(d * 69, -114, 22, d > 0 ? Math.PI / 2 : 0, d > 0 ? Math.PI : Math.PI / 2), .9, .8); }
      ctx.fillStyle = '#f1cd8c'; ctx.font = '600 11px Georgia, "Times New Roman", serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(ROMAN[kind], 0, 101.5); for (const d of [-1, 1]) line([[d * 18, 101], [d * 52, 101]], .9, .8);
      // the campaign sign in a medallion at the head of the arch
      ctx.fillStyle = '#150c14'; ctx.beginPath(); ctx.arc(0, -86, 21, 0, TAU); ctx.fill(); ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = .28; ctx.drawImage(sp.soft.gold, -30, -116, 60, 60); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over'; line(arc(0, -86, 21), 1.3, 1); for (const p of this.signPaths(0, -86, 29)) { const q = p.map(v => [v.x, v.y]); line(q, 2.4, 1); ctx.strokeStyle = '#fff3d4'; ctx.lineWidth = 1.5; ctx.beginPath(); q.forEach(([x, y], k) => ctx[k ? 'lineTo' : 'moveTo'](x, y)); ctx.stroke(); }
      return c;
    }

    // ---- The frame ----------------------------------------------------------------------------------------
    paint(ctx, t) {
      const s = this.scene, u = s.unit, W = s.width, H = s.height, reduced = s.reduced, sp = this.sprites, n = s.players.length, wave = (v, p) => reduced ? .5 : .5 + .5 * Math.sin(t / v + p), left = this.leaving(), open = left < 0 ? 0 : easeInOut((left - 500) / 1500);
      const back = ctx.createLinearGradient(0, this.px(0, -450).y, 0, this.px(0, 450).y); back.addColorStop(0, '#07040a'); back.addColorStop(.36, '#190c16'); back.addColorStop(.62, '#34171d'); back.addColorStop(.7, '#170a10'); back.addColorStop(1, '#040206'); ctx.fillStyle = back; ctx.fillRect(0, 0, W, H); ctx.globalCompositeOperation = 'lighter';
      for (const h of this.haze) { const p = this.px(h.x + (reduced ? 0 : 50 * Math.sin(t / h.v + h.p)), h.y + (reduced ? 0 : 20 * Math.cos(t / h.v * 1.3 + h.p))), r = h.r * u; ctx.globalAlpha = h.a; ctx.drawImage(sp.soft[h.c], p.x - r, p.y - r * .6, r * 2, r * 1.2); }
      const c = this.px(0, MID), R = 330 * u; ctx.save(); ctx.translate(c.x, c.y); if (!reduced) ctx.rotate(t / 160000 * TAU + open * .5); ctx.globalAlpha = .13 + .03 * wave(3700, 1) + .2 * open; ctx.drawImage(this.wheel, -R, -R, R * 2, R * 2); ctx.restore();
      for (const q of this.candles) { const p = this.px(q.x, q.y), v = .72 + .28 * wave(q.v * .16, q.p) * wave(q.v * .41, q.p * 2), r = q.r * u; ctx.globalAlpha = q.a * v * .5; ctx.drawImage(sp.glow[q.warm], p.x - r * 2.6, p.y - r * 2.6, r * 5.2, r * 5.2); ctx.globalAlpha = q.a * v * .34; ctx.fillStyle = '#ffb877'; ctx.beginPath(); ctx.arc(p.x, p.y, r * .5, 0, TAU); ctx.fill(); }
      for (const d of this.dust) { const y = (d.y - (reduced ? 0 : t / 1000 * d.v)) % 1, p = this.px(d.x + (reduced ? 0 : 24 * Math.sin(t / 4200 + d.p)), mix(-420, 130, y < 0 ? y + 1 : y)); this.glow(sp.glow.gold, p.x, p.y, 5 * d.s * u, .5 * wave(1700, d.p)); this.glow(sp.core, p.x, p.y, 1 * d.s * u, .7 * wave(1700, d.p)); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; this.banks(this.smoke, .6, this.pale);
      if (left >= 0) this.drawThreads(left, t, wave);
      for (let i = 0; i < n; i++) this.drawCard(i, t, wave, open);
      this.drawGlass(t);
      for (let i = 0; i < n; i++) this.drawOver(i, t, wave);
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // Where a card hangs now: it breathes, trembles in a fight and takes its place in the fan at the end.
    place(i, t, open) {
      const reduced = this.scene.reduced, fight = this.mood(i, 'fight') * (1 - this.readiness(i)), x = this.xs[i], q = x / 800, jerk = fight * (reduced ? 0 : 1), since = this.landedFor(i), bump = reduced || since > 900 ? 0 : Math.sin(Math.PI * clamp01(since / 900)) * 6;
      return {x: x + jerk * 2.2 * Math.sin(t / 37 + i), y: MID + (reduced ? 0 : 4.6 * Math.sin(t / 1900 + i * 1.4)) + jerk * 1.6 * Math.sin(t / 29 + i * 2) + bump - open * (20 - 46 * q * q), a: (reduced ? 0 : .014 * Math.sin(t / 2600 + i * 2.2)) + jerk * .02 * Math.sin(t / 43 + i) + open * q * .13};
    }

    drawCard(i, t, wave, open) {
      const ctx = this.ctx, u = this.scene.unit, K = this.K, tint = this.tint[i], sp = this.sprites, lit = this.lit(i), ready = this.readiness(i), reduced = this.scene.reduced, node = this.nodes[i], at = this.place(i, t, open), p = this.px(at.x, at.y), home = this.px(this.xs[i], MID), turn = easeInOut(ready), w = (CW + PAD * 2) * K * u, h = (CH + PAD * 2) * K * u, side = turn < .5, wide = reduced ? 1 : Math.max(.02, Math.abs(Math.cos(Math.PI * turn))), since = this.landedFor(i), flash = reduced || since > 1500 ? 0 : Math.pow(1 - clamp01(since / 1500), 2), fight = this.mood(i, 'fight') * (1 - ready);
      const move = reduced ? '' : `translate(${(p.x - home.x).toFixed(1)}px,${(p.y - home.y).toFixed(1)}px) rotate(${at.a.toFixed(4)}rad) scaleX(${side ? wide.toFixed(3) : 0})`; if (move !== node.lift) { node.lift = move; node.icon.style.transform = move; }
      ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(at.a); ctx.globalCompositeOperation = 'lighter'; const halo = 1 + .06 * wave(1600, i); ctx.globalAlpha = (.16 + .3 * this.level(i) / this.scene.segments + .35 * ready) * lit + flash * .5; ctx.drawImage(tint.soft, -w * 1.05 * halo, -h * .82 * halo, w * 2.1 * halo, h * 1.64 * halo); if (fight > 0) { ctx.globalAlpha = .5 * fight * (.6 + .4 * wave(160, i)); ctx.drawImage(sp.soft.red, -w, -h * .8, w * 2, h * 1.6); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = mix(.4, 1, lit); ctx.scale(wide, 1 + .05 * (1 - wide)); ctx.drawImage(side ? this.back(i) : this.faces[i], -w / 2, -h / 2, w, h);
      ctx.globalCompositeOperation = 'lighter'; if (side) { const r = 30 * K * u; ctx.globalAlpha = (.34 + .1 * wave(1200, i * 2)) * lit * (1 - .4 * fight) + flash; ctx.drawImage(tint.glow, -r * (1.1 + flash), -r * (1.1 + flash), r * 2.2 * (1 + flash), r * 2.2 * (1 + flash)); }
      const swing = Math.sin(Math.PI * turn); if (swing > .02) { ctx.globalAlpha = .7 * swing; ctx.drawImage(tint.soft, -w * .8, -h * .7, w * 1.6, h * 1.4); }
      const beat = reduced ? 2 : ((t + i * 1370) % 8200) / 1500; if (beat < 1 && lit > .9) { ctx.beginPath(); const a = CW / 2 * K * u, b = CH / 2 * K * u; ctx.rect(-a, -b, a * 2, b * 2); ctx.clip(); ctx.rotate(.42); ctx.globalAlpha = .2 * Math.sin(Math.PI * beat); const x = mix(-a * 2.4, a * 2.4, beat); ctx.drawImage(sp.soft.warm, x - 26 * u, -b * 1.5, 52 * u, b * 3); }      // a gleam runs over the gold
      ctx.restore();
      const step = t - node.at; if (!reduced && side && step > 0 && step < 1400 && node.to > node.from) { const q = step / 1400; ctx.globalCompositeOperation = 'lighter'; this.glow(tint.soft, p.x, p.y, 150 * K * u * easeOut(q), .7 * (1 - q)); ctx.globalCompositeOperation = 'source-over'; }
      ctx.globalAlpha = 1;
    }

    // The black glass under the cards gives them back, weaker and weaker.
    drawGlass() {
      const s = this.scene, ctx = this.ctx, u = s.unit, r = s.ratio, W = s.width, H = s.height, y = this.px(0, FLOOR).y; if (y >= H) return;
      const g = ctx.createLinearGradient(0, y - 8 * u, 0, this.px(0, 420).y); g.addColorStop(0, 'rgba(24,10,15,0)'); g.addColorStop(.05, 'rgba(22,9,14,.92)'); g.addColorStop(.5, 'rgba(8,4,8,1)'); g.addColorStop(1, 'rgba(4,2,6,1)'); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.fillStyle = g; ctx.fillRect(0, y - 8 * u, W, H - y + 8 * u);
      const m = this.mirror, high = Math.min(y, 300 * u), mw = Math.ceil(W / 2), mh = Math.ceil(high / 2), rows = 18, snap = v => Math.round(v * r) / r; if (m.width !== mw || m.height !== mh) { m.width = mw; m.height = mh; } const c = m.getContext('2d'); c.globalCompositeOperation = 'copy'; c.drawImage(ctx.canvas, 0, (y - high) * r, W * r, high * r, 0, 0, mw, mh);
      ctx.save(); ctx.translate(0, y); ctx.scale(1, -1); ctx.globalCompositeOperation = 'lighter'; for (let k = 1; k < rows; k++) { const y0 = snap(high * .8 * k / rows), y1 = snap(high * .8 * (k + 1) / rows); ctx.globalAlpha = .3 * Math.pow(1 - k / rows, 1.6); ctx.drawImage(m, 0, mh * (1 - (k + 1) / rows), mw, mh / rows, 0, -y1, W, y1 - y0); } ctx.restore(); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
    }

    drawOver(i, t, wave) {
      const ctx = this.ctx, u = this.scene.unit, K = this.K, sp = this.sprites, reduced = this.scene.reduced, x = this.xs[i], ready = this.readiness(i); ctx.globalCompositeOperation = 'lighter';
      const fight = this.mood(i, 'fight') * (1 - ready), loot = this.mood(i, 'loot') * (1 - ready), rest = this.mood(i, 'rest') * (1 - ready);
      if (fight > 0) { const q = reduced ? .35 : (t / 1500 + i * .31) % 1, d = reduced ? 1 : Math.floor(t / 1500 + i * .31) % 2 ? 1 : -1, draw = clamp01(q / .12), fade = q < .12 ? 1 : Math.pow(1 - (q - .12) / .88, 1.5); for (let k = -1; k <= 1; k++) { const pts = []; for (let j = 0; j <= 8; j++) { const f = j / 8 * draw; pts.push(this.px(x + d * (mix(-44, 40, f) + k * 17) * K, MID + (mix(-62, 60, f) - Math.abs(k) * 5 + 10 * Math.sin(f * 3)) * K)); } this.line(pts, 6 * K * u, 'rgb(255,60,40)', .34 * fade * fight); this.line(pts, 2 * K * u, 'rgb(255,190,160)', fade * fight); } }      // claws
      if (loot > 0) for (let j = 0; j < 16; j++) { const f = reduced ? (j * .618) % 1 : (t / 2300 + j * .618 + i * .2) % 1, gx = x + (((j * .381) % 1) * 2 - 1) * 66 * K + 6 * Math.sin(t / 500 + j), p = this.px(gx, MID + mix(-138, 132, f) * K), a = loot * Math.sin(Math.PI * f) * (.5 + .5 * wave(130, j * 2)); this.glow(sp.glow.gold, p.x, p.y, (9 + j % 3 * 4) * K * u, .95 * a); this.glow(sp.core, p.x, p.y, 2 * K * u, a); }
      if (rest > 0) { const p = this.px(x, FLOOR + 12), v = .85 + .15 * wave(120, i) * wave(70, i * 3), h = 21 * K * u, w = 6 * K * u; this.glow(sp.soft.ember, p.x, p.y - h * 1.6, 120 * K * u, .8 * rest * v); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = rest; const g = ctx.createLinearGradient(0, p.y - h, 0, p.y); g.addColorStop(0, '#f3c995'); g.addColorStop(.4, '#8a5a44'); g.addColorStop(1, '#2a1518'); ctx.fillStyle = g; ctx.fillRect(p.x - w, p.y - h, w * 2, h); ctx.beginPath(); ctx.ellipse(p.x, p.y, w * 2.1, w * .5, 0, 0, TAU); ctx.fillStyle = '#1a0d11'; ctx.fill(); ctx.globalCompositeOperation = 'lighter'; const fy = p.y - h - 9 * K * u, lean = reduced ? 0 : Math.sin(t / 330 + i) * 1.4 * u; ctx.globalAlpha = rest; ctx.drawImage(sp.glow.ember, p.x - 11 * K * u + lean, fy - 20 * K * u * v, 22 * K * u, 38 * K * u * v); this.glow(sp.core, p.x + lean * .6, fy, 5 * K * u, rest * v); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // All are ready: a thread of light rises from every card to the great sign.
    drawThreads(left, t, wave) {
      const u = this.scene.unit, sp = this.sprites, reduced = this.scene.reduced, end = [0, -352], k = ease((left - 1200) / 900); if (k <= 0) return; this.ctx.globalCompositeOperation = 'lighter'; const c = this.px(0, -372); this.glow(sp.soft.gold, c.x, c.y, 340 * u, .5 * k);
      this.xs.forEach((x, i) => { const q = reduced ? 1 : easeInOut((left - 1200 - Math.abs(x) * .5) / 1300); if (q <= 0) return; const y0 = MID - 100 * this.K, mx = x * .86, my = -330, at = f => { const a = 1 - f; return this.px(a * a * x + 2 * a * f * mx + f * f * end[0], a * a * y0 + 2 * a * f * my + f * f * end[1]); }, pts = []; for (let j = 0; j <= 24; j++) pts.push(at(j / 24 * q)); const rgb = this.tint[i].rgb.join(','); this.line(pts, 5 * u, `rgb(${rgb})`, .26 * k); this.line(pts, 1.4 * u, '#ffe9c0', .8 * k); if (!reduced) for (let j = 0; j < 3; j++) { const f = (t / 1500 + j / 3 + i * .17) % 1; if (f < q) { const p = at(f); this.glow(this.tint[i].glow, p.x, p.y, 17 * u, k * Math.sin(Math.PI * f)); this.glow(sp.core, p.x, p.y, 2.4 * u, k * Math.sin(Math.PI * f)); } } });
      this.ctx.globalCompositeOperation = 'source-over'; this.ctx.globalAlpha = 1;
    }
  }
  CardsRoom.prototype.banks = kit.IntroBase.prototype.banks;

  Scene.registerRoom('cards', {name: 'Карты судьбы', create: scene => new CardsRoom(scene)});
})();
