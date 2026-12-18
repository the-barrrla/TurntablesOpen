/* Room «Строим замок»: a narrow island on a still lake after sunset. Where the light of a player falls, a foundation is
   laid, and with every division of the tutorial the tower gets a floor whose windows light up in the player's colour. A
   little crane and a mason with a lantern work on top. A fight — burning arrows fly at the tower, loot — an open chest
   shines at its foot, a rest — a campfire. A ready tower gets its roof and a flag with the campaign sign. When all are
   ready, walls rise between the towers and join them into one castle. */
(function () {
  'use strict';
  const Scene = window.RitualScene, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng} = kit;
  const GROUND = 152, SHORE = 174, FLOORS = 8;
  const tone = (c, k, w = 0) => `rgb(${c.map(v => Math.round(Math.min(255, mix(v * k, 255, w)))).join(',')})`;
  const rise = x => GROUND + 5 * Math.sin(x / 170 + 2) + 2 * Math.sin(x / 41);
  // Every tower is built in its own way: half-width, the roof, a turret on the side, windows in a row.
  const PLANS = [{w: 42, roof: 'cone', h: 92, turret: 1, two: 0}, {w: 48, roof: 'crown', h: 46, turret: 0, two: 1}, {w: 38, roof: 'cone', h: 116, turret: 0, two: 0}, {w: 47, roof: 'tent', h: 70, turret: -1, two: 1}, {w: 40, roof: 'cone', h: 100, turret: -1, two: 0}, {w: 46, roof: 'crown', h: 56, turret: 1, two: 1}, {w: 39, roof: 'tent', h: 84, turret: 0, two: 0}, {w: 44, roof: 'cone', h: 90, turret: 1, two: 1}];

  class CastleRoom extends kit.RoomBase {
    constructor(scene) {
      super(scene, 'castle');
      const rand = rng(4217);
      this.tint = scene.players.map((_, i) => { const c = HUES[i % HUES.length]; return {glow: kit.glowSprite(c), soft: kit.softSprite(c), dark: tone(c, .2), mid: tone(c, .55), light: tone(c, .95, .1), pane: tone(c, 1, .55)}; });
      this.sky = Array.from({length: 90}, () => ({x: (rand() * 2 - 1) * 1300, y: -900 + Math.pow(rand(), .9) * 860, s: .5 + rand() * .6, p: rand() * TAU, v: 900 + rand() * 2400}));
      this.haze = [{x: 0, y: 130, r: 900, c: 'ember', a: .5, v: 11000}, {x: -560, y: -40, r: 620, c: 'violet', a: .34, v: 13000}, {x: 560, y: -70, r: 640, c: 'indigo', a: .4, v: 15000}].map(h => ({...h, p: rand() * TAU}));
      const bank = (many, y, dy, h, a, v) => Array.from({length: many}, (_, k) => ({x: rand() * 2600, y: y + (rand() - .5) * dy, w: 460 + rand() * 520, h: h * (.7 + rand() * .6), v: (k % 2 ? 1 : -1) * (v + rand() * v), a: a * (.7 + rand() * .6), p: rand() * TAU}));
      this.far = bank(8, 96, 70, 62, .5, 7); this.near = bank(6, SHORE + 6, 14, 22, .5, 10); this.pale = kit.mistSprite([188, 150, 160], 12);
      this.glints = Array.from({length: 90}, () => { const q = Math.pow(rand(), 1.5); return {x: (rand() * 2 - 1) * mix(700, 1200, q), y: SHORE + 8 + q * 330, w: 8 + rand() * 26, p: rand() * TAU, v: 500 + rand() * 900, warm: rand()}; });
      this.birds = Array.from({length: 7}, (_, k) => ({x: (k % 2 ? 1 : -1) * Math.ceil(k / 2) * 15 + rand() * 5, y: Math.ceil(k / 2) * 8 + rand() * 4, p: rand() * TAU}));
      this.mirror = kit.canvas(2, 2);
    }

    arrange() {
      const s = this.scene, n = s.players.length, u = s.unit, pitch = this.pitch = Math.min(226, 1470 / n), K = this.K = Math.min(1, pitch / 206);
      this.xs = s.players.map((_, i) => (i - (n - 1) / 2) * pitch); this.feet = this.xs.map(rise);
      this.anchors = this.xs.map((x, i) => this.px(x, this.feet[i] - 10));
      this.back = this.paintBack(); this.ground = this.paintGround();
      this.nodes.forEach((node, i) => { const p = this.px(this.xs[i], SHORE + 52); this.put(node.card, p.x, p.y, (pitch - 20) * u); const size = 33 * Math.max(.8, K) * u, q = this.px(this.xs[i], 0); this.put(node.icon, q.x, q.y - size / 2, size); node.lift = null; });
    }

    paintBack() {
      const {canvas: sheet, ctx} = this.sheet();
      for (const [base, high, top, seed] of [[120, 190, 'rgba(70,48,82,.75)', 4], [142, 110, 'rgba(38,28,56,.9)', 9]]) {
        const a = this.px(0, base - high), b = this.px(0, SHORE), g = ctx.createLinearGradient(0, a.y, 0, b.y); g.addColorStop(0, top); g.addColorStop(1, seed > 5 ? 'rgba(52,34,58,.9)' : 'rgba(112,70,88,.5)'); ctx.fillStyle = g; ctx.beginPath(); ctx.moveTo(this.px(-1700, 0).x, b.y);
        for (let x = -1700; x <= 1700; x += 14) { const ridge = Math.abs(((x / (seed > 5 ? 270 : 410) + seed * .37) % 1 + 1) % 1 - .5) * 2, p = this.px(x, base - high * (.28 + .5 * Math.pow(ridge, 1.3) * (.6 + .4 * Math.sin(x / 530 + seed)) + .07 * Math.sin(x / 47 + seed) + .03 * Math.sin(x / 17))); ctx.lineTo(p.x, p.y); }
        ctx.lineTo(this.px(1700, 0).x, b.y); ctx.closePath(); ctx.fill();
      }
      return sheet;
    }

    paintGround() {
      const {canvas: sheet, ctx} = this.sheet(), u = this.scene.unit, o = this.px(0, 0), rand = rng(91); ctx.translate(o.x, o.y); ctx.scale(u, u);
      const edge = () => { ctx.beginPath(); ctx.moveTo(-1700, SHORE); for (let x = -1700; x <= 1700; x += 9) ctx.lineTo(x, rise(x) + 1.6 * Math.sin(x / 11) + (Math.abs(x) > 830 ? Math.min(SHORE - GROUND + 6, (Math.abs(x) - 830) * .12) : 0)); ctx.lineTo(1700, SHORE); ctx.closePath(); };
      ctx.save(); ctx.translate(0, -1.2); edge(); ctx.fillStyle = 'rgba(226,164,150,.4)'; ctx.fill(); ctx.restore(); edge(); ctx.fillStyle = '#07070f'; ctx.fill();
      ctx.fillStyle = '#07070f'; ctx.beginPath(); for (let k = 0; k < 70; k++) { const x = (rand() * 2 - 1) * 900, y = rise(x) + 3, r = 3 + rand() * 7; ctx.moveTo(x + r, y); ctx.ellipse(x, y, r * 1.5, r, 0, 0, TAU); } ctx.fill();      // bushes and stones
      return sheet;
    }

    floorHigh() { return 35 * Math.min(1, .5 + .5 * this.K); }
    height(i) { return 16 + this.level(i) / this.scene.segments * FLOORS * this.floorHigh(); }

    paint(ctx, t) {
      const s = this.scene, u = s.unit, W = s.width, H = s.height, reduced = s.reduced, sp = this.sprites, n = s.players.length, wave = (v, p) => reduced ? .5 : .5 + .5 * Math.sin(t / v + p), left = this.leaving(), dawn = left < 0 ? 0 : ease(left / 2600);
      const shore = this.px(0, SHORE).y, back = ctx.createLinearGradient(0, this.px(0, -450).y, 0, shore); back.addColorStop(0, '#070818'); back.addColorStop(.45, '#161634'); back.addColorStop(.76, '#3b2848'); back.addColorStop(.93, '#744657'); back.addColorStop(1, '#8c5a58'); ctx.fillStyle = back; ctx.fillRect(0, 0, W, shore + 1); ctx.globalCompositeOperation = 'lighter';
      for (const h of this.haze) { const p = this.px(h.x + (reduced ? 0 : 46 * Math.sin(t / h.v + h.p)), h.y + (reduced ? 0 : 16 * Math.cos(t / h.v * 1.3 + h.p))), r = h.r * u; ctx.globalAlpha = h.a * (h.c === 'ember' ? .8 + .9 * dawn : 1); ctx.drawImage(sp.soft[h.c], p.x - r, p.y - r * .5, r * 2, r); }
      for (const d of this.sky) { const p = this.px(d.x, d.y); if (p.y < 0) continue; const k = (.3 + .7 * Math.pow(wave(d.v, d.p), 2)) * (1 - clamp01((d.y + 360) / 340)) * (1 - .4 * dawn); if (k < .03) continue; this.glow(sp.glow.white, p.x, p.y, 7 * d.s * u, .45 * k); this.glow(sp.core, p.x, p.y, 1.2 * d.s * u, k); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(this.back, 0, 0, W, H); this.banks(this.far, .75, this.pale); this.flock(t);
      if (left >= 0) this.drawWalls(left, t, wave);
      for (let i = 0; i < n; i++) this.drawTower(i, t, wave);
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(this.ground, 0, 0, W, H);
      for (let i = 0; i < n; i++) this.drawFoot(i, t, wave);
      this.drawLake(t, wave, shore, dawn);
      ctx.globalCompositeOperation = 'source-over'; this.banks(this.near, .55, this.pale);
      for (let i = 0; i < n; i++) this.drawOver(i, t, wave, dawn);
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    flock(t) {      // a wedge of birds crosses the sky once in a while
      if (this.scene.reduced) return; const q = (t % 34000) / 26000; if (q > 1) return; const ctx = this.ctx, u = this.scene.unit, x = mix(-1000, 1000, q), y = -190 + 40 * Math.sin(q * 5); ctx.strokeStyle = 'rgba(14,12,28,.85)'; ctx.lineWidth = 1.6 * u; ctx.beginPath();
      for (const b of this.birds) { const p = this.px(x - Math.abs(b.x), y + b.x * .8), f = Math.sin(t / 170 + b.p) * 4; ctx.moveTo(p.x - 7 * u, p.y - f * u); ctx.quadraticCurveTo(p.x - 2 * u, p.y - 2 * u, p.x, p.y); ctx.quadraticCurveTo(p.x + 2 * u, p.y - 2 * u, p.x + 7 * u, p.y - f * u); } ctx.stroke();
    }

    // The silhouette of a body with the afterglow on its edge: first the bright shape shifted to the light, then the dark one.
    solid(trace, fill, dx, rim = 'rgba(238,172,150,.6)') { const ctx = this.ctx; ctx.save(); ctx.translate(dx, -.6); ctx.beginPath(); trace(ctx); ctx.fillStyle = rim; ctx.fill(); ctx.restore(); ctx.beginPath(); trace(ctx); ctx.fillStyle = fill; ctx.fill(); }

    drawTower(i, t, wave) {
      const lit = this.lit(i); if (lit <= 0) return;
      const ctx = this.ctx, u = this.scene.unit, K = this.K, plan = PLANS[i % PLANS.length], w = plan.w * K, fh = this.floorHigh(), level = this.level(i) / this.scene.segments * FLOORS, ready = this.readiness(i), tint = this.tint[i], sp = this.sprites, o = this.px(this.xs[i], this.feet[i] + 4), reduced = this.scene.reduced, side = this.xs[i] > 10 ? -1 : 1, fight = this.mood(i, 'fight') * (1 - ready), full = Math.floor(level + .001), part = level - full, top = -(20 + level * fh), slim = y => w * mix(1.1, .9, clamp01(-y / (20 + FLOORS * fh)));      // the shaft narrows towards the top
      ctx.save(); ctx.translate(o.x, o.y); ctx.scale(u, u); ctx.globalAlpha = lit; const ink = ctx.createLinearGradient(-w * side * -1, 0, w * side * -1, 0); ink.addColorStop(0, '#181527'); ink.addColorStop(.5, '#0d0c18'); ink.addColorStop(1, '#090912');
      ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = (.18 + .16 * ready) * lit; ctx.drawImage(tint.soft, -w * 3, top - 70, w * 6, -top + 110); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = lit;
      if (plan.turret) {      // a small turret leans out of the wall at the fifth floor
        const q = clamp01((level - 4.6) / 1.6), r = w * .4, x = plan.turret * (slim(-(20 + 5.4 * fh)) + r * .3), y0 = -(20 + 4.4 * fh), h = 2.1 * fh * q; if (q > 0) { this.solid(c => { c.moveTo(x - plan.turret * r, y0 + r * 1.5); c.quadraticCurveTo(x + plan.turret * r * .6, y0 + r * .9, x + plan.turret * r, y0); c.lineTo(x + plan.turret * r, y0 - h); c.lineTo(x - plan.turret * r, y0 - h); c.closePath(); }, ink, 1.1 * side); const cap = ease((level - 6.3) / .9); if (cap > 0) this.solid(c => { c.moveTo(x - r * 1.3, y0 - h); c.quadraticCurveTo(x - r * .35, y0 - h - 22 * K * cap, x, y0 - h - 50 * K * cap); c.quadraticCurveTo(x + r * .35, y0 - h - 22 * K * cap, x + r * 1.3, y0 - h); c.closePath(); }, '#0a0914', 1.1 * side); if (q > .9) this.pane(x + plan.turret * r * .3, y0 - h * .55, 3.2 * K, 11 * K, tint, (q - .9) * 10 * lit * .9, t, i + 5, fight); }
      }
      // the foundation and the shaft; the course being laid is higher on one side
      const yl = -(20 + (full + Math.min(1, part * 1.7)) * fh), yr = -(20 + (full + clamp01(part * 1.7 - .7)) * fh);
      this.solid(c => { c.moveTo(-w * 1.22, 6); c.lineTo(-w * 1.2, -14); c.lineTo(-slim(-20), -20); c.lineTo(-slim(yl), yl); c.lineTo(0, yl); c.lineTo(0, yr); c.lineTo(slim(yr), yr); c.lineTo(slim(-20), -20); c.lineTo(w * 1.2, -14); c.lineTo(w * 1.22, 6); c.closePath(); }, ink, 1.3 * side);
      const body = y => Math.min(0, y) >= top - .5;
      ctx.globalAlpha = .22 * lit; ctx.fillStyle = '#b98f9c'; for (let f = 1; f <= full; f++) if (f % 3 === 0) { const y = -(20 + f * fh); ctx.fillRect(-slim(y), y, slim(y) * 2, 1.1); } ctx.globalAlpha = lit;
      for (let f = 0; f < FLOORS; f++) {      // windows: a floor that is laid lights up
        const a = ease((level - f - .55) / .45); if (a <= 0) break; const y = -(20 + (f + .5) * fh); if (!body(y - 8)) break; const big = f === 0 ? 1.25 : 1, xs = f === 0 ? [0] : plan.two ? (f % 3 === 2 ? [-.4, .4] : f % 3 === 0 ? [0] : []) : [[0, .42, 0, -.42][(f + i) % 4]];      // the windows follow the winding stairs
        for (const k of xs) this.pane(k * w, y, (f === 0 ? 7 : 4.6) * K, (f === 0 ? 20 : 15) * K * big, tint, a * lit, t, i * 3 + f * 1.7 + k, fight);
      }
      const build = lit * (1 - ready) * clamp01((FLOORS + .2 - level) * 2 + .6);
      if (build > 0 && ready < .5) this.drawWorks(i, t, w, yl, yr, K, build, reduced, tint);
      if (ready > 0) this.drawRoof(i, t, w, top, K, ready, plan, ink, side, tint, lit);
      ctx.restore();
      const since = t - this.nodes[i].at; if (!reduced && since > 0 && since < 1500 && this.nodes[i].to > this.nodes[i].from) { const q = since / 1500, y = o.y + top * u * easeOut(q); ctx.globalCompositeOperation = 'lighter'; this.glow(tint.soft, o.x, y, 92 * K * u, .8 * Math.sin(Math.PI * q)); this.glow(tint.glow, o.x, y, 34 * K * u, .8 * Math.sin(Math.PI * q)); }      // the new light runs up the stairs
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    pane(x, y, r, h, tint, a, t, p, fight) {
      const ctx = this.ctx, flick = this.scene.reduced ? 1 : .86 + .14 * Math.sin(t / 620 + p * 2.3) * Math.sin(t / 270 + p); a *= flick; ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = .55 * a; ctx.drawImage(tint.glow, x - h * 1.5, y - h * 1.5, h * 3, h * 3); if (fight > 0) { ctx.globalAlpha = fight * a * .6; ctx.drawImage(this.sprites.glow.red, x - h * 1.7, y - h * 1.7, h * 3.4, h * 3.4); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = Math.min(1, a); ctx.beginPath(); ctx.moveTo(x - r, y + h / 2); ctx.lineTo(x - r, y - h / 2 + r); ctx.arc(x, y - h / 2 + r, r, Math.PI, 0); ctx.lineTo(x + r, y + h / 2); ctx.closePath(); const g = ctx.createLinearGradient(0, y - h / 2, 0, y + h / 2); g.addColorStop(0, tint.light); g.addColorStop(1, tint.pane); ctx.fillStyle = g; ctx.fill(); ctx.restore();
    }

    // The crane on the top course, a stone on its rope and a mason with a lantern.
    drawWorks(i, t, w, yl, yr, K, a, reduced, tint) {
      const ctx = this.ctx, dir = i % 2 ? -1 : 1, yc = dir > 0 ? yr : yl, x = dir * w * .62, h = 44 * K, arm = 58 * K, tilt = reduced ? 0 : .05 * Math.sin(t / 2300 + i * 2), cycle = reduced ? .45 : ((t / 7600 + i * .31) % 1), lift = easeInOut(cycle < .7 ? cycle / .7 : (1 - cycle) / .3), sway = reduced ? 0 : 3.2 * Math.sin(t / 620 + i) * (1 - .5 * lift);
      ctx.save(); ctx.globalAlpha = a; ctx.strokeStyle = '#0b0a14'; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      const tipx = x + dir * Math.cos(.42 + tilt) * arm, tipy = yc - h - Math.sin(.42 + tilt) * arm * .75, tail = [x - dir * 22 * K, yc - h + 6 * K];
      for (const [color, dx, lw] of [['rgba(238,172,150,.5)', .9, 0], ['#0b0a14', 0, 0]]) { ctx.strokeStyle = color; ctx.save(); ctx.translate(dx, -dx * .6); ctx.lineWidth = 3.4 * K + lw; ctx.beginPath(); ctx.moveTo(x, yc + 4); ctx.lineTo(x, yc - h - 4 * K); ctx.moveTo(tail[0], tail[1]); ctx.lineTo(x, yc - h); ctx.lineTo(tipx, tipy); ctx.stroke(); ctx.lineWidth = 1.5 * K; ctx.beginPath(); ctx.moveTo(x - dir * 12 * K, yc); ctx.lineTo(x, yc - h * .62); ctx.moveTo(x, yc - h - 14 * K); ctx.lineTo(tipx, tipy); ctx.moveTo(x, yc - h - 14 * K); ctx.lineTo(tail[0], tail[1]); ctx.moveTo(x, yc - h - 14 * K); ctx.lineTo(x, yc - h); ctx.stroke(); ctx.restore(); }
      const by = mix(Math.min(-26, yc + 130 * K), tipy + 24 * K, lift), bx = tipx + sway; ctx.strokeStyle = 'rgba(10,9,18,.9)'; ctx.lineWidth = 1.1; ctx.beginPath(); ctx.moveTo(tipx, tipy); ctx.lineTo(bx, by); ctx.stroke(); if (cycle < .72 || reduced) { ctx.fillStyle = 'rgba(238,172,150,.5)'; ctx.fillRect(bx - 7 * K + 1, by - .8, 14 * K, 11 * K); ctx.fillStyle = '#0b0a14'; ctx.fillRect(bx - 7 * K, by, 14 * K, 11 * K); }
      const mx = -dir * w * (.35 + .3 * (reduced ? 0 : Math.sin(t / 2900 + i * 1.7))), my = dir > 0 ? yl : yr, hit = reduced ? 0 : Math.max(0, Math.sin(t / 210 + i)) * 2; ctx.fillStyle = '#0b0a14'; ctx.beginPath(); ctx.ellipse(mx, my - 7 * K, 3.8 * K, 8 * K, 0, 0, TAU); ctx.moveTo(mx + 3 * K, my - 17 * K + hit * .3); ctx.arc(mx, my - 17 * K + hit * .3, 3.1 * K, 0, TAU); ctx.fill();
      ctx.globalCompositeOperation = 'lighter'; const lx = mx + 8 * K, ly = my - 8 * K; ctx.globalAlpha = a * .9; ctx.drawImage(this.sprites.glow.ember, lx - 15 * K, ly - 15 * K, 30 * K, 30 * K); ctx.drawImage(this.sprites.core, lx - 2 * K, ly - 2 * K, 4 * K, 4 * K); ctx.restore();
    }

    drawRoof(i, t, w, top, K, ready, plan, ink, side, tint, lit) {
      const ctx = this.ctx, reduced = this.scene.reduced, band = ease(ready / .35), up = easeOut((ready - .18) / .5), open = ease((ready - .55) / .45), b = w * 1.14, by = top - 13 * K * band; ctx.globalAlpha = lit;
      this.solid(c => { c.moveTo(-w * .9, top + 9 * K); c.lineTo(-b, top); c.lineTo(-b, by); if (plan.roof === 'crown') for (let k = 0; k < 5; k++) { const x0 = mix(-b, b, k / 5), x1 = mix(-b, b, (k + .56) / 5); c.lineTo(x0, by - 11 * K * up); c.lineTo(x1, by - 11 * K * up); c.lineTo(x1, by); if (k < 4) c.lineTo(mix(-b, b, (k + 1) / 5), by); } c.lineTo(b, by); c.lineTo(b, top); c.lineTo(w * .9, top + 9 * K); c.closePath(); }, ink, 1.3 * side);
      let peak = by; const h = plan.h * K * up;
      if (up > 0) {
        if (plan.roof === 'crown') { const r = w * .5; this.solid(c => { c.moveTo(-r, by + 2); c.lineTo(-r, by - h * .62); c.lineTo(-r * 1.25, by - h * .62); c.quadraticCurveTo(-r * .3, by - h * .9, 0, by - h * 1.5); c.quadraticCurveTo(r * .3, by - h * .9, r * 1.25, by - h * .62); c.lineTo(r, by - h * .62); c.lineTo(r, by + 2); c.closePath(); }, '#0b0a16', 1.3 * side); peak = by - h * 1.5; if (up > .7) this.pane(0, by - h * .3, 3.6 * K, 12 * K, tint, (up - .7) / .3 * lit, t, i, 0); }
        else { const r = b * 1.02, bow = plan.roof === 'tent' ? .62 : .42; this.solid(c => { c.moveTo(-r, by + 1); c.quadraticCurveTo(-r * bow, by - h * .42, 0, by - h); c.quadraticCurveTo(r * bow, by - h * .42, r, by + 1); c.closePath(); }, '#0b0a16', 1.4 * side); peak = by - h; if (up > .7) this.pane(0, by - h * .24, 3 * K, 9 * K, tint, (up - .7) / .3 * lit, t, i, 0); }
      }
      if (open <= 0) return;
      // the flag
      const pole = 46 * K * ease(open * 2), y0 = peak - pole, len = 66 * K * ease((open - .25) / .75), high = 31 * K, wind = reduced ? () => 1.5 : q => Math.sin(t / 260 - q * 4.6 + i) * 5 * q * K; ctx.strokeStyle = '#1a1626'; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(0, peak + 4); ctx.lineTo(0, y0); ctx.stroke(); ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = .5 * open * lit; ctx.drawImage(tint.soft, -20 * K, y0 - 40 * K, 110 * K, 110 * K); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = lit;
      if (len > 2) { const line = []; for (let k = 0; k <= 10; k++) line.push([k / 10 * len, wind(k / 10)]); const g = ctx.createLinearGradient(0, 0, len, 0); g.addColorStop(0, tint.mid); g.addColorStop(.45, tint.light); g.addColorStop(1, tint.mid); ctx.fillStyle = g; ctx.beginPath(); line.forEach(([x, y], k) => ctx[k ? 'lineTo' : 'moveTo'](x, y0 + y)); ctx.lineTo(len * .84, y0 + high / 2 + wind(.84)); line.slice().reverse().forEach(([x, y]) => ctx.lineTo(x, y0 + high + y)); ctx.closePath(); ctx.fill();
        ctx.strokeStyle = '#fff3d6'; ctx.lineWidth = 1.7 * K; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.globalAlpha = clamp01((open - .6) / .4) * lit; ctx.beginPath(); for (const pts of this.signPaths(len * .4, high / 2, 24 * K)) pts.forEach((p, k) => ctx[k ? 'lineTo' : 'moveTo'](p.x, y0 + p.y + wind(clamp01(p.x / len)))); ctx.stroke(); }
      ctx.globalAlpha = 1;
    }

    // The lamp on the foundation, the campfire of a rest, the chest of a loot.
    drawFoot(i, t, wave) {
      const ctx = this.ctx, u = this.scene.unit, sp = this.sprites, tint = this.tint[i], lit = this.lit(i), K = this.K, since = this.landedFor(i), y = this.feet[i], p = this.px(this.xs[i], y - 10), reduced = this.scene.reduced; if (lit <= 0) return; const side = i % 2 ? 1 : -1;
      const flash = reduced || since > 1600 ? 0 : Math.pow(1 - clamp01(since / 1600), 2), early = 1 - .8 * clamp01(this.level(i) / this.scene.segments * 5); ctx.globalCompositeOperation = 'lighter'; this.glow(tint.soft, p.x, p.y, (66 + 90 * flash) * u, .7 * early * lit + .5 * flash); this.glow(tint.glow, p.x, p.y, (19 + 24 * flash) * u, early * lit * (.8 + .2 * wave(700, i))); this.glow(sp.core, p.x, p.y, 4 * u, early * lit);
      const rest = this.mood(i, 'rest'), loot = this.mood(i, 'loot');
      if (rest > 0) { const x = this.xs[i] + side * 78 * K, f = this.px(x, rise(x) - 4), q = .8 + .2 * wave(140, i) * wave(90, i * 2); this.glow(sp.soft.ember, f.x, f.y - 6 * u, 80 * K * u, .85 * rest * q); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = rest; ctx.fillStyle = '#07070f'; for (const d of [-1, 1]) { const g = this.px(x + d * 21 * K, rise(x) - 1); ctx.beginPath(); ctx.ellipse(g.x, g.y - 6 * K * u, 6 * K * u, 9 * K * u, d * -.25, 0, TAU); ctx.moveTo(g.x, g.y); ctx.arc(g.x - d * 2.4 * K * u, g.y - 17 * K * u, 4.1 * K * u, 0, TAU); ctx.fill(); } ctx.globalCompositeOperation = 'lighter'; for (let j = 0; j < 4; j++) { const r = ((reduced ? j * .25 : t / 620 + j * .25) % 1), w = (9 - 7 * r) * K * u; ctx.globalAlpha = rest * Math.sin(Math.PI * Math.min(1, r + .2)) * .9; ctx.drawImage(sp.glow.ember, f.x + Math.sin(j * 2.2 + t / 300) * 2.4 * u - w, f.y - r * 24 * K * u - w * 1.3, w * 2, w * 2.6); } this.glow(sp.core, f.x, f.y, 5 * K * u, .9 * rest); }
      if (loot > 0) { const x = this.xs[i] - side * 76 * K, f = this.px(x, rise(x)), w = 15 * K * u, h = 11 * K * u, q = .85 + .15 * wave(500, i); this.glow(sp.soft.gold, f.x, f.y - h, 74 * K * u, .85 * loot * q); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = loot; ctx.fillStyle = '#ffd584'; ctx.beginPath(); ctx.ellipse(f.x, f.y - h, w * .86, 5 * K * u, 0, Math.PI, TAU); ctx.fill(); ctx.fillStyle = '#0a0812'; ctx.fillRect(f.x - w, f.y - h, w * 2, h + 2 * u); ctx.beginPath(); ctx.moveTo(f.x - w, f.y - h - 5 * K * u); ctx.quadraticCurveTo(f.x - w * .9, f.y - h * 2.7, f.x + w * .1, f.y - h * 2.75); ctx.quadraticCurveTo(f.x + w, f.y - h * 2.6, f.x + w, f.y - h - 9 * K * u); ctx.closePath(); ctx.fill(); ctx.globalCompositeOperation = 'lighter'; this.glow(sp.glow.gold, f.x, f.y - h * 1.2, 24 * K * u, .9 * loot * q); if (!reduced) for (let j = 0; j < 7; j++) { const r = (t / 1500 + j * .173) % 1, gx = f.x + Math.sin(j * 2.4) * 22 * K * r * u, gy = f.y - h - r * 62 * K * u; this.glow(sp.glow.gold, gx, gy, 8 * K * u, loot * Math.sin(Math.PI * r)); this.glow(sp.core, gx, gy, 1.6 * u, loot * Math.sin(Math.PI * r)); } }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // The lake: what stands on the shore, turned over, squeezed and broken by the ripples.
    drawLake(t, wave, shore, dawn) {
      const s = this.scene, ctx = this.ctx, u = s.unit, W = s.width, H = s.height, r = s.ratio, sp = this.sprites; if (shore >= H) return;
      const g = ctx.createLinearGradient(0, shore, 0, this.px(0, 450).y); g.addColorStop(0, '#5b3a4c'); g.addColorStop(.12, '#31233f'); g.addColorStop(.45, '#12122a'); g.addColorStop(1, '#05060f'); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.fillStyle = g; ctx.fillRect(0, shore, W, H - shore);
      const m = this.mirror, high = Math.min(shore, 430 * u), mw = Math.ceil(W / 2), mh = Math.ceil(high / 2); if (m.width !== mw || m.height !== mh) { m.width = mw; m.height = mh; } const c = m.getContext('2d'); c.globalCompositeOperation = 'copy'; c.drawImage(ctx.canvas, 0, (shore - high) * r, W * r, high * r, 0, 0, mw, mh);
      const rows = 26, squeeze = .62, snap = v => Math.round(v * r) / r; ctx.save(); ctx.translate(0, shore); ctx.scale(1, -1); for (let k = 0; k < rows; k++) { const a = k / rows, dst = high * squeeze, sway = s.reduced ? 0 : Math.sin(t / 900 + k * 1.15) * (.6 + 5 * a) * u; ctx.globalAlpha = .62 * Math.pow(1 - a, 1.25); const y0 = snap(dst * k / rows), y1 = snap(dst * (k + 1) / rows); ctx.drawImage(m, 0, mh * (1 - (k + 1) / rows), mw, mh / rows, sway, -y1, W, y1 - y0); } ctx.restore();
      ctx.globalCompositeOperation = 'lighter'; for (const q of this.glints) { const p = this.px(q.x, q.y); if (p.y > H) continue; const a = Math.pow(wave(q.v, q.p), 3) * (1 - clamp01((q.y - SHORE) / 360)) * (.34 + .3 * dawn); if (a < .02) continue; ctx.globalAlpha = a; ctx.fillStyle = q.warm > .35 ? '#f0a88c' : '#a6a4e0'; ctx.fillRect(p.x - q.w * u / 2, p.y, q.w * u, 1.1 * u); }
      ctx.globalAlpha = .35; ctx.fillStyle = '#f2b39c'; ctx.fillRect(0, shore - .5 * u, W, .9 * u); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    drawOver(i, t, wave, dawn) {
      const ctx = this.ctx, s = this.scene, u = s.unit, reduced = s.reduced, sp = this.sprites, ready = this.readiness(i), node = this.nodes[i], K = this.K, top = this.feet[i] - this.height(i), y = top - (this.lit(i) > 0 ? 92 : 30) * Math.max(.8, K) + (reduced ? 0 : 3 * Math.sin(t / 1500 + i)), q = this.px(this.xs[i], y);
      const lift = Math.round((q.y - this.px(0, 0).y) * 2) / 2; if (lift !== node.lift) { node.lift = lift; node.icon.style.transform = `translateY(${lift}px)`; }
      const fight = this.mood(i, 'fight') * (1 - ready); if (fight <= 0) return; ctx.globalCompositeOperation = 'lighter';
      for (let j = 0; j < 4; j++) {      // burning arrows out of the dusk
        const f = reduced ? .3 + j * .16 : (t / 1500 + j * .27 + i * .13) % 1, d = j % 2 ? 1 : -1, at = v => ({x: this.xs[i] + d * mix(116, 30, v) * K, y: mix(this.feet[i] - 20, top + 26 + j * 22, v) - 4 * 62 * K * v * (1 - v)}), a = at(f), b = at(Math.max(0, f - .12)), p = this.px(a.x, a.y), o = this.px(b.x, b.y), k = fight * Math.min(1, f * 6) * (f > .9 ? (1 - f) * 10 : 1); this.line([o, p], 1.6 * u, '#ff9a58', .7 * k); this.glow(sp.glow.red, p.x, p.y, 17 * K * u, .9 * k); this.glow(sp.core, p.x, p.y, 2.3 * u, k); if (f > .86) this.glow(sp.glow.ember, p.x, p.y, 34 * K * u, fight * Math.sin(Math.PI * (f - .86) / .14)); }
    }

    // All are ready: the walls rise and make one castle of the towers.
    drawWalls(left, t, wave) {
      const ctx = this.ctx, u = this.scene.unit, sp = this.sprites, n = this.xs.length, reduced = this.scene.reduced, K = this.K, high = 92 * K, o = this.px(0, 0), mid = Math.abs(n % 2 ? -1 : n / 2 - 1), reach = this.pitch * .62, lights = [];
      ctx.save(); ctx.translate(o.x, o.y); ctx.scale(u, u); ctx.beginPath(); ctx.rect(-1700, -900, 3400, 900 + GROUND + 8); ctx.clip();
      for (let k = -1; k < n; k++) {
        const a = k < 0 ? this.xs[0] - reach : this.xs[k], b = k === n - 1 ? this.xs[n - 1] + reach : this.xs[k + 1], c = (a + b) / 2, far = Math.abs(c) / 800, q = reduced ? 1 : easeOut((left - 1000 - 800 * far) / 1200); if (q <= 0) continue; const outer = k < 0 || k === n - 1, gate = k === mid, h = high * (outer ? .7 : gate ? 1.32 : 1), y = GROUND + 8 + (h + 20) * (1 - q), top = y - h, teeth = Math.max(3, Math.round((b - a) / (22 * K)));
        this.solid(g => { g.moveTo(a, y + 30); g.lineTo(a, top); for (let j = 0; j < teeth; j++) { const x0 = mix(a, b, j / teeth), x1 = mix(a, b, (j + .55) / teeth); g.lineTo(x0, top - 9 * K); g.lineTo(x1, top - 9 * K); g.lineTo(x1, top); g.lineTo(mix(a, b, (j + 1) / teeth), top); } g.lineTo(b, y + 30); g.closePath(); }, '#0c0b17', 1);
        const arch = (x, w, hh, color) => { ctx.fillStyle = color; ctx.beginPath(); ctx.moveTo(x - w, y); ctx.lineTo(x - w, y - hh + w); ctx.arc(x, y - hh + w, w, Math.PI, 0); ctx.lineTo(x + w, y); ctx.closePath(); ctx.fill(); }; const w = gate ? 21 * K : 8 * K, hh = gate ? 66 * K : 30 * K, shine = ease((left - 1900 - 600 * far) / 900); ctx.globalAlpha = mix(.25, 1, shine); arch(c, w, hh, '#ffb765'); ctx.globalAlpha = 1; lights.push([c, y - hh * .5, (gate ? 92 : 48) * K, shine]); for (const e of [.26, .74]) lights.push([mix(a, b, e), top - 12 * K, 24 * K, shine * .9]);
      }
      ctx.restore(); ctx.globalCompositeOperation = 'lighter'; for (const [x, y, r, a] of lights) { const p = this.px(x, y), v = .8 + .2 * wave(230, x); this.glow(sp.glow.ember, p.x, p.y, r * u, a * v * .9); if (r < 40 * K) this.glow(sp.core, p.x, p.y, 2.6 * u, a); } ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }
  }
  CastleRoom.prototype.banks = kit.IntroBase.prototype.banks;

  Scene.registerRoom('castle', {name: 'Строим замок', create: scene => new CastleRoom(scene)});
})();
