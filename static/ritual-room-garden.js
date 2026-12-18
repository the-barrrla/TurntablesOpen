/* Room «Сад отряда»: a quiet hill in the evening haze. The light of the finale falls into the ground as a seed, and a
   tree of the player's colour grows from it: with every division of the tutorial it gets higher and throws out new
   branches. The sign of what the player is doing floats over the crown. A fight is a gust of wind that tears at the
   leaves, loot hangs on the branches as golden fruit, a rest calls fireflies. A ready tree blossoms, the campaign sign
   over it. When all are ready the petals of the whole garden go up to the great sign in the sky. */
(function () {
  'use strict';
  const Scene = window.RitualScene, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng} = kit;
  const GROUND = 176, HIGH = 400, DEPTH = 6;                                   // the edge of the hill, the height of a grown tree, how many times a branch divides
  const hill = x => GROUND + 26 * Math.pow(x / 800, 2) + 5 * Math.sin(x / 130 + 1) + 2 * Math.sin(x / 37);
  const tone = (c, k, w = 0) => `rgb(${c.map(v => Math.round(Math.min(255, mix(v * k, 255, w)))).join(',')})`;

  class GardenRoom extends kit.RoomBase {
    constructor(scene) {
      super(scene, 'garden');
      const rand = rng(771);
      this.tint = scene.players.map((_, i) => { const c = HUES[i % HUES.length]; return {glow: kit.glowSprite(c), soft: kit.softSprite(c), deep: tone(c, .24), mid: tone(c, .5), light: tone(c, .86), hot: tone(c, 1, .45), petal: tone(c, 1, .72)}; });
      this.trees = scene.players.map((_, i) => this.grow(rng(9001 + i * 137), scene.players.length > 6 ? .8 : 1));
      this.sky = Array.from({length: 120}, () => ({x: (rand() * 2 - 1) * 1300, y: -900 + Math.pow(rand(), .8) * 900, s: .5 + rand() * .7, p: rand() * TAU, v: 800 + rand() * 2400}));
      this.haze = [{x: -460, y: -120, r: 620, c: 'teal', a: .34, v: 12000}, {x: 520, y: -80, r: 620, c: 'indigo', a: .42, v: 14000}, {x: 40, y: 150, r: 760, c: 'teal', a: .5, v: 9000}].map(h => ({...h, p: rand() * TAU}));
      const bank = (many, y, dy, h, a, v) => Array.from({length: many}, (_, k) => ({x: rand() * 2600, y: y + (rand() - .5) * dy, w: 460 + rand() * 500, h: h * (.7 + rand() * .6), v: (k % 2 ? 1 : -1) * (v + rand() * v), a: a * (.7 + rand() * .6), p: rand() * TAU}));
      this.far = bank(8, 110, 90, 70, .55, 8); this.near = bank(6, 196, 26, 26, .42, 12);
      this.pale = kit.mistSprite([126, 170, 178], 9);
      this.petals = Array.from({length: 120}, () => ({i: Math.floor(rand() * scene.players.length), x: rand() * 2 - 1, y: rand(), v: .05 + rand() * .05, p: rand() * TAU, s: .7 + rand() * .7, d: rand()}));
      this.flies = Array.from({length: 7}, () => ({a: rand() * TAU, r: .4 + rand() * .6, h: rand(), v: 900 + rand() * 900}));
    }

    // A tree in its own units: the root in 0,0, the height about 1. Every branch knows its depth, leaves hang at its end.
    grow(rand, dense) {
      const segs = [], leaves = [];
      const branch = (x, y, a, long, w, d, side) => {
        const bend = (rand() - .5) * .3 + side * .1, x1 = x + Math.cos(a + bend) * long, y1 = y + Math.sin(a + bend) * long, cx = x + Math.cos(a - bend * .6) * long * .5, cy = y + Math.sin(a - bend * .6) * long * .5; segs.push({x, y, cx, cy, x1, y1, w, d});
        const many = d === 0 ? 0 : Math.round((d < 3 ? 3 : 5.4) * dense); for (let k = 0; k < many; k++) { const r = (.016 + .06 * rand()) * (d > 3 ? 1.1 : .8), b = rand() * TAU; leaves.push({x: x1 + Math.cos(b) * r * 1.15, y: y1 + Math.sin(b) * r, d, a: rand() * TAU, s: .010 + rand() * .0085, k: rand(), p: rand() * TAU}); }
        if (d >= DEPTH - 1) return; const split = d === 0 ? 3 : rand() < .22 && d < 3 ? 3 : 2;
        for (let k = 0; k < split; k++) { const q = split === 1 ? 0 : k / (split - 1) * 2 - 1, spread = (d === 0 ? .56 : .46) + rand() * .16; branch(x1, y1, mix(a, -Math.PI / 2, .24) + q * spread + (rand() - .5) * .2, long * (d === 0 ? .7 : .76) * (.86 + rand() * .24) * (split === 3 && k === 1 ? 1.06 : 1), w * (split === 3 ? .6 : .68), d + 1, q); }
      };
      branch(0, 0, -Math.PI / 2 + (rand() - .5) * .12, .3, .03, 0, 0);
      const top = Math.min(...leaves.map(l => l.y)), spread = Math.max(...leaves.map(l => Math.abs(l.x))), wide = -top * (.42 + rand() * .05), q = wide / spread;      // a tall crown, not an umbrella
      for (const b of segs) { b.x *= q; b.cx *= q; b.x1 *= q; } for (const l of leaves) l.x *= q;
      leaves.forEach(l => { l.k = clamp01(.5 - l.y / top * .2 - l.x / wide * .24 + (l.k - .5) * .8); });      // the light comes from the upper left
      return {segs, leaves, top: -top, wide, flowers: leaves.filter((l, k) => l.d > 2 && k % 5 === 0), fruit: leaves.filter((l, k) => l.d > 2 && k % 23 === 5).slice(0, 9)};
    }

    arrange() {
      const s = this.scene, n = s.players.length, u = s.unit, pitch = this.pitch = Math.min(236, 1480 / n), K = this.K = Math.min(1, pitch / 210);
      this.xs = s.players.map((_, i) => (i - (n - 1) / 2) * pitch); this.feet = this.xs.map(x => hill(x) + 3);
      this.trees.forEach(t => { t.key = ''; }); this.size = this.trees.map(t => Math.min(HIGH * Math.min(1, K * 1.12) / t.top, pitch * .53 / t.wide));
      this.anchors = this.xs.map((x, i) => this.px(x, this.feet[i] - 8));
      this.back = this.paintBack(); this.ground = this.paintGround();
      this.nodes.forEach((node, i) => { const p = this.px(this.xs[i], 226); this.put(node.card, p.x, p.y, (pitch - 24) * u); const size = 33 * Math.max(.8, K) * u, q = this.px(this.xs[i], 0); this.put(node.icon, q.x, q.y - size / 2, size); node.lift = null; });
    }

    paintBack() {
      const {canvas: sheet, ctx} = this.sheet();
      for (const [base, high, color, seed] of [[96, 70, 'rgba(34,62,78,.7)', 2], [138, 60, 'rgba(19,38,52,.85)', 7]]) {
        ctx.fillStyle = color; ctx.beginPath(); ctx.moveTo(this.px(-1700, 0).x, this.px(0, 4000).y);
        for (let x = -1700; x <= 1700; x += 16) { const p = this.px(x, base - high * (.5 + .3 * Math.sin(x / 210 + seed) + .2 * Math.sin(x / 83 + seed * 2)) - (seed > 5 ? 7 * Math.abs(Math.sin(x / 9 + seed)) * (.5 + .5 * Math.sin(x / 61)) : 0)); ctx.lineTo(p.x, p.y); }
        ctx.lineTo(this.px(1700, 0).x, this.px(0, 4000).y); ctx.closePath(); ctx.fill();
      }
      return sheet;
    }

    paintGround() {
      const {canvas: sheet, ctx} = this.sheet(), u = this.scene.unit, o = this.px(0, 0), rand = rng(55); ctx.translate(o.x, o.y); ctx.scale(u, u); ctx.lineCap = 'round';
      const g = ctx.createLinearGradient(0, GROUND, 0, 450); g.addColorStop(0, '#0a171c'); g.addColorStop(.35, '#050c11'); g.addColorStop(1, '#020508'); ctx.fillStyle = g; ctx.beginPath(); ctx.moveTo(-1700, 4000); for (let x = -1700; x <= 1700; x += 10) ctx.lineTo(x, hill(x)); ctx.lineTo(1700, 4000); ctx.closePath(); ctx.fill();
      for (const [color, w, many, high] of [['rgba(150,200,196,.4)', 1, 260, 10], ['#08141a', 1.5, 520, 13]]) { ctx.strokeStyle = color; ctx.lineWidth = w; ctx.beginPath(); for (let k = 0; k < many; k++) { const x = (rand() * 2 - 1) * 1300, y = hill(x) + 2 + rand() * 3, h = high * (.4 + rand() * .8), lean = (rand() - .4) * h * .7; ctx.moveTo(x, y); ctx.quadraticCurveTo(x + lean * .2, y - h * .6, x + lean, y - h); } ctx.stroke(); }
      for (const x of this.xs) { const y = hill(x); ctx.fillStyle = '#071015'; ctx.beginPath(); ctx.ellipse(x, y + 6, 40 * this.K, 11, 0, Math.PI, TAU); ctx.fill(); ctx.strokeStyle = 'rgba(150,200,196,.3)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.ellipse(x, y + 6, 40 * this.K, 11, 0, Math.PI * 1.08, TAU * .96); ctx.stroke(); }      // the beds
      return sheet;
    }

    paint(ctx, t) {
      const s = this.scene, u = s.unit, W = s.width, H = s.height, reduced = s.reduced, sp = this.sprites, n = s.players.length, wave = (v, p) => reduced ? .5 : .5 + .5 * Math.sin(t / v + p), left = this.leaving(), dawn = left < 0 ? 0 : ease(left / 2600);
      const back = ctx.createLinearGradient(0, this.px(0, -450).y, 0, this.px(0, 190).y); back.addColorStop(0, '#040814'); back.addColorStop(.5, '#0a1a2c'); back.addColorStop(.85, '#17343f'); back.addColorStop(1, '#2b4d50'); ctx.fillStyle = back; ctx.fillRect(0, 0, W, H); ctx.globalCompositeOperation = 'lighter';
      for (const h of this.haze) { const p = this.px(h.x + (reduced ? 0 : 50 * Math.sin(t / h.v + h.p)), h.y + (reduced ? 0 : 24 * Math.cos(t / h.v * 1.3 + h.p))), r = h.r * u; ctx.globalAlpha = h.a; ctx.drawImage(sp.soft[h.c], p.x - r, p.y - r * .7, r * 2, r * 1.4); }
      if (dawn > 0) { const p = this.px(0, 130); ctx.globalAlpha = .5 * dawn; ctx.drawImage(sp.soft.ember, p.x - 1000 * u, p.y - 330 * u, 2000 * u, 660 * u); }
      for (const d of this.sky) { const p = this.px(d.x, d.y); if (p.y < 0) continue; const k = (.3 + .7 * Math.pow(wave(d.v, d.p), 2)) * (1 - .85 * clamp01((d.y + 330) / 330)) * (1 - .4 * dawn); if (k < .03) continue; this.glow(sp.glow.white, p.x, p.y, 7 * d.s * u, .5 * k); this.glow(sp.core, p.x, p.y, 1.2 * d.s * u, k); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(this.back, 0, 0, W, H); this.banks(this.far, .8, this.pale);
      for (let i = 0; i < n; i++) this.drawTree(i, t, wave);
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(this.ground, 0, 0, W, H);
      for (let i = 0; i < n; i++) this.drawFoot(i, t, wave);
      ctx.globalCompositeOperation = 'source-over'; this.banks(this.near, .5, this.pale);
      for (let i = 0; i < n; i++) this.drawOver(i, t, wave, dawn);
      if (left >= 0) this.drawLeave(left, t, wave);
    }

    // The wind leans a tree: the crown goes aside, the root stays. The light leaves move a little on their own.
    lean(i, t) {
      if (this.scene.reduced) return [0, 0]; const fight = this.mood(i, 'fight');
      return [.016 * Math.sin(t / 1700 + i * 1.3) + .008 * Math.sin(t / 730 + i * 2.1) + fight * (.1 + .05 * Math.sin(t / 310 + i) + .014 * Math.sin(t / 97 + i)), .007 * Math.sin(t / 610 + i * 1.9) + .004 * Math.sin(t / 290 + i) + fight * .022 * Math.sin(t / 118 + i * 2)];
    }

    // A tree as it stands now is drawn twice into pictures of its own — the branches with the dark leaves, and the light leaves
    // with the blossom — and again only when it grows.
    picture(i, g, ready) {
      const tree = this.trees[i], key = `${Math.round(g * 400)} ${Math.round(ready * 40)}`; if (tree.key === key) return tree; tree.key = key;
      const r = this.scene.ratio * this.scene.unit, k = this.size[i] * mix(.16, 1, Math.pow(g, .78)), K = k * r, w = Math.ceil((tree.wide * 1.12 + .06) * 2 * K) + 4, h = Math.ceil((tree.top * 1.06 + .06) * K) + 4, reveal = mix(.5, DEPTH + .6, Math.pow(g, .72)), tint = this.tint[i]; tree.k = k; tree.w = w / r; tree.h = h / r;
      const begin = name => { const c = tree[name] || (tree[name] = kit.canvas(2, 2)); if (c.width < w || c.height < h) { c.width = w; c.height = h; } const q = c.getContext('2d'); q.setTransform(1, 0, 0, 1, 0, 0); q.globalAlpha = 1; q.clearRect(0, 0, c.width, c.height); q.setTransform(K, 0, 0, K, w / 2, h - .03 * K); q.lineCap = 'round'; return q; };
      const dark = begin('dark'), light = begin('light'), thin = mix(2.2, 1, Math.pow(g, .5)), full = 1 / Math.pow(Math.max(.16, g), .28);
      for (let d = 0; d < DEPTH; d++) {
        const q = clamp01(reveal - d); if (q <= 0) break; let width = 0; dark.beginPath();
        for (const b of tree.segs) { if (b.d !== d) continue; width = b.w; dark.moveTo(b.x, b.y); dark.quadraticCurveTo(mix(b.x, b.cx, q), mix(b.y, b.cy, q), mix(b.x, b.x1, q), mix(b.y, b.y1, q)); }
        if (d === 0) { dark.strokeStyle = tint.light; dark.globalAlpha = .5; dark.lineWidth = width * thin * 1.12 + .004; dark.stroke(); dark.globalAlpha = 1; } dark.strokeStyle = '#050c10'; dark.lineWidth = width * mix(.7, 1, q) * thin; dark.stroke();
      }
      const each = (c, size, color, pick) => { c.fillStyle = color; c.beginPath(); for (const l of tree.leaves) { if (!pick(l)) continue; const a = clamp01((reveal - l.d - .55) * 1.8) * clamp01(1 - (reveal - l.d - 3.4) * .8); if (a <= .05) continue; const r1 = l.s * a * size * full; c.moveTo(l.x + r1 * 1.5 * Math.cos(l.a), l.y + r1 * 1.5 * Math.sin(l.a)); c.ellipse(l.x, l.y, r1 * 1.5, r1 * .82, l.a, 0, TAU); } c.fill(); };
      each(dark, 1.25, tint.deep, () => true); each(dark, 1.05, tint.mid, l => l.k > .42); each(light, .88, tint.light, l => l.k > .7); light.globalAlpha = .9; each(light, .62, tint.hot, l => l.k > .9);
      if (ready > 0) for (const [size, color] of [[1.05, tint.petal], [.42, '#fff6dc']]) { light.fillStyle = color; light.globalAlpha = .9; light.beginPath(); tree.flowers.forEach((l, j) => { const q = easeOut(ready * 2.2 - (j % 9) / 9 * 1.2); if (q <= 0) return; const r1 = .0115 * size * q; light.moveTo(l.x + r1, l.y); light.arc(l.x, l.y, r1, 0, TAU); }); light.fill(); }      // blossom
      return tree;
    }

    drawTree(i, t, wave) {
      const g = this.growth(i), lit = this.lit(i); if (g <= .004 || lit <= 0) return;
      const ctx = this.ctx, u = this.scene.unit, ready = this.readiness(i), tree = this.picture(i, g, ready), k = tree.k, tint = this.tint[i], sp = this.sprites, o = this.px(this.xs[i], this.feet[i]), [lean, own] = this.lean(i, t), at = l => ({x: o.x + (l.x - l.y * (lean + own)) * k * u, y: o.y + l.y * k * u});
      // a haze of the player's colour behind the crown, so that the branches read
      const r = .62 * Math.min(1, .3 + g) * k * u; ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = (.2 + .2 * ready + .05 * wave(1900, i)) * lit; ctx.drawImage(tint.soft, o.x - r, o.y - tree.top * .64 * k * u - r * .9, r * 2, r * 1.8); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = lit;
      const w = tree.w * u, h = tree.h * u, cw = tree.w * u * this.scene.ratio, ch = tree.h * u * this.scene.ratio;
      for (const [img, a] of [[tree.dark, lean], [tree.light, lean + own]]) { ctx.save(); ctx.transform(1, 0, -a, 1, o.x, o.y); ctx.drawImage(img, 0, 0, cw, ch, -w / 2, -h + .03 * k * u, w, h); ctx.restore(); }
      ctx.globalCompositeOperation = 'lighter';
      if (ready > 0) tree.flowers.forEach((l, j) => { if (j % 3) return; const p = at(l); this.glow(tint.glow, p.x, p.y, 15 * this.K * u, ready * (.2 + .45 * Math.pow(wave(900 + j * 31, j), 2))); });
      const loot = this.mood(i, 'loot') * ease(g * 3); if (loot > 0) tree.fruit.forEach((l, j) => { const p = at(l), y = p.y + 9 * this.K * u, q = easeOut(loot * 1.6 - j * .07), v = .75 + .25 * wave(700, j * 1.7); this.glow(sp.glow.gold, p.x, y, 21 * this.K * q * u, .6 * v * q); ctx.globalAlpha = Math.max(0, q); ctx.fillStyle = '#e8b04e'; ctx.beginPath(); ctx.arc(p.x, y, Math.max(0, 4.4 * this.K * q * u), 0, TAU); ctx.fill(); this.glow(sp.core, p.x - 1.2 * u, y - 1.2 * u, 2 * this.K * q * u, .5 * q); });
      const since = t - this.nodes[i].at; if (!this.scene.reduced && since > 0 && since < 1500 && this.nodes[i].to > this.nodes[i].from) { const q = since / 1500, p = {x: o.x, y: o.y - tree.top * k * u * easeOut(q)}; this.glow(tint.soft, p.x, p.y, 90 * this.K * u, .9 * Math.sin(Math.PI * q)); this.glow(tint.glow, p.x, p.y, 34 * this.K * u, Math.sin(Math.PI * q)); }      // the growth runs up the trunk
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    growth(i) { return this.level(i) / this.scene.segments; }
    crown(i) { const g = this.growth(i); return this.feet[i] - (g <= .004 ? 14 : this.trees[i].top * this.size[i] * mix(.16, 1, Math.pow(g, .78)) * Math.min(1, .5 + g)); }

    // The seed in the ground, the light on the grass, fireflies of a rest.
    drawFoot(i, t, wave) {
      const ctx = this.ctx, u = this.scene.unit, sp = this.sprites, tint = this.tint[i], lit = this.lit(i), since = this.landedFor(i), p = this.px(this.xs[i], this.feet[i] - 4), g = this.growth(i); if (lit <= 0) return; ctx.globalCompositeOperation = 'lighter';
      const flash = this.scene.reduced || since > 1600 ? 0 : Math.pow(1 - clamp01(since / 1600), 2); ctx.globalAlpha = (.34 + .12 * wave(1300, i)) * lit; ctx.drawImage(tint.soft, p.x - 96 * this.K * u, p.y - 9 * u, 192 * this.K * u, 34 * u);
      const seed = (1 - .75 * clamp01(g * 4)) * lit * (.75 + .25 * wave(800, i * 2)); this.glow(tint.soft, p.x, p.y, (60 + 90 * flash) * u, .6 * seed + .5 * flash); this.glow(tint.glow, p.x, p.y, (20 + 26 * flash) * u, seed); this.glow(sp.core, p.x, p.y, 4 * u, seed);
      const rest = this.mood(i, 'rest'); if (rest > 0) for (const f of this.flies) { const a = f.a + (this.scene.reduced ? 0 : t / f.v / 2), x = this.xs[i] + Math.cos(a) * 62 * this.K * f.r, y = this.feet[i] - 26 - 74 * this.K * f.h + 10 * Math.sin(a * 1.7), q = this.px(x, y), v = rest * (.35 + .65 * Math.pow(wave(f.v * .5, f.a), 2)); this.glow(sp.glow.ember, q.x, q.y, 17 * u, .95 * v); this.glow(sp.core, q.x, q.y, 2 * u, v); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // What floats over the tree: the sign of the activity, the sign of the campaign, petals, torn leaves.
    drawOver(i, t, wave, dawn) {
      const ctx = this.ctx, s = this.scene, u = s.unit, reduced = s.reduced, sp = this.sprites, tint = this.tint[i], ready = this.readiness(i), node = this.nodes[i], top = this.crown(i), y = top - 34 * Math.max(.8, this.K) + (reduced ? 0 : 3 * Math.sin(t / 1500 + i)), q = this.px(this.xs[i], y);
      const lift = Math.round((q.y - this.px(0, 0).y) * 2) / 2; if (lift !== node.lift) { node.lift = lift; node.icon.style.transform = `translateY(${lift}px)`; }
      if (this.lit(i) > 0 && ready < 1) { ctx.globalCompositeOperation = 'lighter'; this.glow(sp.soft.indigo, q.x, q.y, 46 * u, .5 * this.lit(i) * (1 - ready)); }
      if (ready > 0) { const k = ready * (1 - dawn); if (k > 0) this.drawSign(this.xs[i], y - 4, 44 * Math.max(.8, this.K), k, wave); if (!reduced) for (const p of this.petals) { if (p.i !== i) continue; const f = (p.y + t / 1000 * p.v) % 1, x = this.xs[i] + p.x * this.pitch * .4 + 22 * Math.sin(t / 1100 + p.p) + 20 * f, at = this.px(x, mix(top + 40, this.feet[i] + 4, f)), a = ready * (1 - dawn) * Math.sin(Math.PI * f) * .9; this.petal(at, 4.4 * p.s * this.K * u, t / 700 + p.p, tint.petal, a); } }
      const fight = reduced ? 0 : this.mood(i, 'fight') * (1 - ready) * ease(this.growth(i) * 4); if (fight > 0) { const h = this.feet[i] - top; for (let j = 0; j < 9; j++) { const f = (t / 1150 + j * .37 + i * .21) % 1, x = this.xs[i] + mix(-10, 108, f) * this.K, at = this.px(x, top + h * (.1 + .55 * ((j * .618) % 1)) + 26 * f * Math.sin(j * 2.1) + 8 * Math.sin(t / 160 + j)); this.petal(at, 4 * this.K * u, t / 130 + j, tint.light, fight * Math.sin(Math.PI * f)); } ctx.lineCap = 'round'; for (let j = 0; j < 4; j++) { const f = (t / 900 + j * .27 + i * .13) % 1, a = this.px(this.xs[i] + mix(-95, 70, f) * this.K, top + h * (.12 + .2 * j)), w = 46 * this.K * Math.sin(Math.PI * f) * u; this.line([{x: a.x - w, y: a.y + 3 * u}, a, {x: a.x + w, y: a.y - 2 * u}], 1.2 * u, '#cfe8e6', .3 * fight * Math.sin(Math.PI * f)); } }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    petal(p, r, a, color, alpha) { if (alpha <= .02) return; const ctx = this.ctx; ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = Math.min(1, alpha); ctx.fillStyle = color; ctx.beginPath(); ctx.ellipse(p.x, p.y, r * 1.3, r * (.35 + .5 * Math.abs(Math.sin(a))), a, 0, TAU); ctx.fill(); }

    drawSign(x, y, size, k, wave) {
      const u = this.scene.unit, sp = this.sprites, c = this.px(x, y); this.ctx.globalCompositeOperation = 'lighter'; this.glow(sp.soft.gold, c.x, c.y, size * 1.05 * u, (.42 + .06 * wave(1500, x)) * k);
      for (const pts of this.signPaths(x, y, size)) { const p = pts.map(q => this.px(q.x, q.y)); this.line(p, Math.max(1.2, size * .07) * u, 'rgb(255,176,84)', .42 * k); this.line(p, Math.max(1, size * .03) * u, 'rgb(255,238,200)', k); }
    }

    // All are ready: the petals go up to the great sign of the hall.
    drawLeave(left, t, wave) {
      const u = this.scene.unit, sp = this.sprites, reduced = this.scene.reduced, k = ease((left - 900) / 1800);
      if (!reduced) for (const p of this.petals) { const f = clamp01((left - 1400 * p.d) / 3600); if (f <= 0 || f >= 1) continue; const e = easeInOut(f), x0 = this.xs[p.i] + p.x * this.pitch * .4, y0 = mix(this.crown(p.i) + 20, this.feet[p.i] - 60, p.y), a = p.p + e * 5, r = 250 * Math.sin(Math.PI * Math.min(1, e * 1.15)) * .5, x = mix(x0, 0, e) + Math.cos(a) * r, y = mix(y0, -372, e) + Math.sin(a) * r * .35, at = this.px(x, y); this.petal(at, 5.2 * p.s * u, t / 400 + p.p, this.tint[p.i].petal, Math.min(1, 4 * f) * Math.min(1, 5 * (1 - f))); if (p.s > 1.1) { this.ctx.globalCompositeOperation = 'lighter'; this.glow(this.tint[p.i].glow, at.x, at.y, 17 * u, .7 * Math.sin(Math.PI * f)); } }
      if (k > 0) { const c = this.px(0, -372); this.ctx.globalCompositeOperation = 'lighter'; this.glow(sp.soft.gold, c.x, c.y, 360 * u, (.42 + .05 * wave(1300, 0)) * k); }
    }
  }
  GardenRoom.prototype.banks = kit.IntroBase.prototype.banks;

  Scene.registerRoom('garden', {name: 'Сад отряда', create: scene => new GardenRoom(scene)});
})();
