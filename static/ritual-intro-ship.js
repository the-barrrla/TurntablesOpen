/* Intro «Корабль»: a quiet night at sea just before dawn. A black ship lies at anchor in front of a great moon, its
   sail furled, the water breathes and glitters, far away a storm flickers without a sound. Two mooring lines go from
   the yard to the posts in the water. An arrival: a small boat brings a light of the player's colour, the light climbs
   the line and stays there. When the last light is up, the sail comes down and the campaign sign shines on the cloth.
   The finale: the lights go over to the sign one by one, it turns gold, the sail fills and the day breaks.
   Silhouettes, haze and light only: no painted planks. */
(function () {
  'use strict';
  const Scene = window.RitualScene, Geo = window.RitualGeo, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng, beat} = kit;
  const T = Scene.timing, F = Scene.beats;
  const SCALE = .74, SY = -152;                                                // the sign on the sail
  const YARD = -342, HEM = 66, HORIZON = 128, WATER = 238;                     // the yard, the lower edge of the sail, the sea, the waterline of the ship
  const MOON = {x: 148, y: -196, r: 78}, POST = {x: 556, y: 96};
  const ROW = 820, CLIMB = 560, LIT_AT = ROW + CLIMB;                          // ms of an arrival: the boat comes, the light climbs, it stays
  const DROP_AT = 160, DROPPED = 1080, SHOW_AT = 1250, DRAW = 1300;            // ms on the clock of the sign: the sail comes down, then the sign
  const onSail = p => ({x: p.x * SCALE, y: SY + (p.y + 2) * SCALE});

  class ShipIntro extends kit.IntroBase {
    constructor(scene) {
      super(scene);
      const s = scene, n = s.players.length, rand = rng(1883 + n * 3);
      this.signLead = SHOW_AT; this.partings = true;
      this.stars = s.geo.pts.map(p => onSail({x: p.sx, y: p.sy}));
      this.inked = Geo.fragments(s.geo, onSail, 5);
      this.tint = s.players.map((_, i) => { const c = HUES[i % HUES.length], rgb = m => `rgb(${c.map(v => Math.round(mix(v, 255, m))).join(',')})`; return {c, glow: kit.glowSprite(c), soft: kit.softSprite(c), line: rgb(.2), hot: rgb(.72)}; });
      const rows = [Math.ceil(n / 2), Math.floor(n / 2)];
      this.lamps = s.players.map((_, i) => { const right = i % 2, row = Math.floor(i / 2), many = rows[right]; return {side: right ? 1 : -1, q: mix(.9, .16, many > 1 ? row / (many - 1) : .5), p: rand() * TAU}; });
      this.sky = Array.from({length: 170}, () => ({x: (rand() * 2 - 1) * 1300, y: -900 + Math.pow(rand(), .8) * 940, s: rand() < .14 ? 1.5 : .5 + rand() * .5, p: rand() * TAU, v: 700 + rand() * 2300}));
      this.glitter = Array.from({length: 260}, () => { const q = Math.pow(rand(), .75); return {q, x: (rand() + rand() - 1) * (70 + 230 * q), w: 5 + 30 * q * rand(), p: rand() * TAU, v: 260 + rand() * 900}; });
      this.swell = Array.from({length: 90}, () => { const q = Math.pow(rand(), .8); return {q, x: (rand() * 2 - 1) * 900, w: 30 + 130 * q, p: rand() * TAU, v: 1500 + rand() * 2600}; });
      this.shine = Array.from({length: 9}, (_, k) => ({q: (k + .5) / 9, p: rand() * TAU, v: 230 + rand() * 420, w: .6 + rand() * .8}));
      this.haze = [{x: -420, y: -260, r: 640, c: 'indigo', a: .28, v: 12000}, {x: 460, y: -120, r: 640, c: 'blue', a: .16, v: 14000}, {x: -200, y: 120, r: 620, c: 'violet', a: .16, v: 10000}].map(h => ({...h, p: rand() * TAU}));
      const bank = (many, y, dy, h, a, v) => Array.from({length: many}, (_, k) => ({x: rand() * 2600, y: y + (rand() - .5) * dy, w: 460 + rand() * 480, h: h * (.7 + rand() * .6), v: (k % 3 ? 1 : .6) * (v + rand() * v), a: a * (.7 + rand() * .6), p: rand() * TAU}));
      this.clouds = bank(8, -190, 330, 74, .5, 8); this.low = bank(6, 108, 40, 40, .5, 6); this.fog = bank(6, 250, 70, 44, .34, 11);
      this.cloud = kit.mistSprite([92, 92, 146], 21); this.pale = kit.mistSprite([150, 152, 206], 4);
    }

    place(p) { const m = onSail(p); return this.px(m.x, m.y); }
    focus() { return this.place(this.scene.geo.focus); }
    lights() { return this.stars.map(p => this.px(p.x, p.y)); }

    layout() {
      const s = this.scene;
      this.starsPx = this.stars.map(p => this.px(p.x, p.y));
      this.runs = this.inked.map((list, i) => list.map(run => { const pts = run.map(p => this.px(p.x, p.y)); return {pts, from: Geo.nearest(pts, this.starsPx[i].x, this.starsPx[i].y)}; }));
      this.anchors = this.lamps.map(l => { const p = this.rope(l.side, l.q, 0); return {...this.px(p.x + l.side * 74, p.y + 14), ux: l.side, uy: 0}; });
      s.title.style.top = 'calc(50% + var(--ru) * 372px)';
      s.title.style.textShadow = '0 0 calc(var(--ru) * 6px) rgba(8,8,20,.95), 0 0 calc(var(--ru) * 20px) rgba(8,8,20,.9)';
      this.hull = this.paintShip(); this.coast = this.paintCoast();
    }

    // A point of the mooring line: 0 — the end of the yard, 1 — the post. `turn` is the roll of the ship.
    rope(side, q, turn) {
      const a = this.rolled(side * 336, YARD + 4, turn), b = {x: side * POST.x, y: POST.y}, sag = 62 * 4 * q * (1 - q);
      return {x: mix(a.x, b.x, q) - side * sag * .42, y: mix(a.y, b.y, q) + sag * .5};
    }
    rolled(x, y, turn) { const c = Math.cos(turn), s = Math.sin(turn), dy = y - WATER; return {x: x * c - dy * s, y: WATER + x * s + dy * c}; }

    // Far land on the horizon: low hills in the haze.
    paintCoast() {
      const {canvas: sheet, ctx} = this.sheet(), base = this.px(0, HORIZON + 1).y;
      for (const [tone, high, seed] of [['rgba(54,48,84,.55)', 40, 1], ['rgba(32,30,58,.8)', 22, 5]]) { ctx.fillStyle = tone; ctx.beginPath(); ctx.moveTo(this.px(-1600, 0).x, base); for (let x = -1600; x <= 1600; x += 14) { const far = Math.pow(clamp01((Math.abs(x + 60) - 250) / 620), .8), y = HORIZON - high * far * (.55 + .3 * Math.sin(x * .009 + seed) + .15 * Math.sin(x * .027 + seed * 3)); ctx.lineTo(this.px(x, 0).x, this.px(0, y).y); } ctx.lineTo(this.px(1600, 0).x, base); ctx.closePath(); ctx.fill(); }
      return sheet;
    }

    // The ship from astern: the mast, the yard, the stern with its windows. Black, with a thin cold edge.
    paintShip() {
      const {canvas: sheet, ctx} = this.sheet(), u = this.scene.unit, o = this.px(0, 0); ctx.translate(o.x, o.y); ctx.scale(u, u); ctx.lineJoin = 'round'; ctx.lineCap = 'round';
      const stern = q => { q.beginPath(); q.moveTo(-150, 30); q.bezierCurveTo(-146, 62, -160, 84, -174, 106); q.bezierCurveTo(-180, 130, -168, 150, -160, 170); q.bezierCurveTo(-154, 204, -146, 226, -122, 250); q.lineTo(122, 250); q.bezierCurveTo(146, 226, 154, 204, 160, 170); q.bezierCurveTo(168, 150, 180, 130, 174, 106); q.bezierCurveTo(160, 84, 146, 62, 150, 30); q.quadraticCurveTo(0, 56, -150, 30); q.closePath(); q.fill(); };
      const rig = q => {
        q.fillRect(-7, -420, 14, 480); q.fillRect(-3, -446, 6, 30); q.beginPath(); q.moveTo(-30, -394); q.lineTo(30, -394); q.lineTo(22, -366); q.lineTo(-22, -366); q.closePath(); q.fill();                           // the mast and the crow's nest
        q.lineWidth = 11; q.beginPath(); q.moveTo(-300, YARD); q.lineTo(300, YARD); q.stroke(); q.lineWidth = 7; q.beginPath(); q.moveTo(-338, YARD + 1); q.lineTo(338, YARD + 1); q.stroke();
        q.lineWidth = 1.7; for (const k of [-1, 1]) { q.beginPath(); q.moveTo(0, -412); q.lineTo(k * 330, YARD - 3); q.moveTo(0, -412); q.lineTo(k * 170, YARD - 3); q.stroke(); }
      };
      const rail = q => { q.lineWidth = 4; q.beginPath(); q.moveTo(-154, 18); q.quadraticCurveTo(0, 42, 154, 18); q.stroke(); q.lineWidth = 2.6; for (let k = -7; k <= 7; k++) { const x = k * 20.4, y = 31 - 13 * Math.pow(x / 154, 2); q.beginPath(); q.moveTo(x, y); q.lineTo(x, y + 14); q.stroke(); } for (const x of [-150, 0, 150]) { const y = 30 - 12 * Math.pow(x / 150, 2); q.lineWidth = 3; q.beginPath(); q.moveTo(x, y); q.lineTo(x, y - 20); q.stroke(); q.beginPath(); q.roundRect(x - 6, y - 37, 12, 17, 3); q.fill(); q.beginPath(); q.moveTo(x - 7, y - 37); q.lineTo(x, y - 45); q.lineTo(x + 7, y - 37); q.closePath(); q.fill(); } };
      const captain = q => { q.save(); q.translate(-76, 26); q.beginPath(); q.moveTo(-13, 4); q.quadraticCurveTo(-13, -26, -9, -42); q.lineTo(9, -42); q.quadraticCurveTo(13, -26, 14, 4); q.closePath(); q.fill(); q.beginPath(); q.arc(0, -49, 7.4, 0, TAU); q.fill(); q.beginPath(); q.moveTo(-16, -52); q.quadraticCurveTo(0, -60, 16, -52); q.quadraticCurveTo(9, -66, 0, -64); q.quadraticCurveTo(-9, -66, -16, -52); q.fill(); q.restore(); };
      for (const [dx, dy, color] of [[1.2, -1.3, 'rgba(176,180,236,.6)'], [0, 0, '#06060f']]) { ctx.save(); ctx.translate(dx, dy); ctx.fillStyle = ctx.strokeStyle = color; rig(ctx); captain(ctx); rail(ctx); stern(ctx); ctx.restore(); }
      // windows of the cabin: warm, always alight
      for (let k = -2; k <= 2; k++) { const x = k * 44, y = 110 + 3 * Math.abs(k), g = ctx.createLinearGradient(0, y - 18, 0, y + 22); g.addColorStop(0, '#ffcf86'); g.addColorStop(1, '#c46a26'); ctx.fillStyle = g; ctx.beginPath(); ctx.moveTo(x - 12, y + 20); ctx.lineTo(x - 13, y - 8); ctx.quadraticCurveTo(x, y - 26, x + 13, y - 8); ctx.lineTo(x + 12, y + 20); ctx.closePath(); ctx.globalAlpha = .82; ctx.fill(); ctx.globalAlpha = 1; ctx.strokeStyle = '#06060f'; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(x, y - 20); ctx.lineTo(x, y + 20); ctx.moveTo(x - 13, y); ctx.lineTo(x + 13, y); ctx.stroke(); }
      ctx.strokeStyle = 'rgba(176,180,236,.22)'; ctx.lineWidth = 1.1; for (const [y, w] of [[78, 152], [146, 160], [166, 154]]) { ctx.beginPath(); ctx.moveTo(-w, y); ctx.quadraticCurveTo(0, y + 12, w, y); ctx.stroke(); }
      return sheet;
    }

    // ---- The ceremony -------------------------------------------------------------------------------------
    arrive(i, t) {
      const s = this.scene;
      for (let k = 0; k < 2; k++) s.cue(t + 60 + k * 420, () => s.play(v => v.noise(v.ctx.currentTime, .34, .018, 'bandpass', 420, 900, .5, 1.4)), true);      // the oars
      s.cue(t + ROW, () => s.play(v => v.noise(v.ctx.currentTime, .6, .011, 'bandpass', 260, 420, .6, 6)), true);               // the line creaks
      s.cue(t + LIT_AT, () => s.play(v => { const now = v.ctx.currentTime; v.duckMusic(); v.boom(.02, .07); v.ping(196, now, .03, .5, .7); v.ping(1318, now + .05, .012, .9, .9); v.tlink(i, .75, .1); }));
      this.signCue(i, SHOW_AT, () => s.play(v => v.ping(440 * Math.pow(1.122, [0, 2, 4, 7, 9][i % 5]), v.ctx.currentTime, .028, 2, 1)));
      if (i === s.players.length - 1) this.signCue(i, DROP_AT - i * T.signStagger, () => s.play(v => { const now = v.ctx.currentTime; v.noise(now, 1, .05, 'lowpass', 900, 260, .6); v.noise(now + .86, .25, .05, 'bandpass', 380, 160, .6, 1); v.boom(.88, .12); }));      // the sail comes down
    }

    startFinale(t) {
      const s = this.scene;
      s.cue(t + F.trace, () => s.play(v => { for (let k = 0; k < 2; k++) { v.ping(880, v.ctx.currentTime + k * .42, .04, 2.6, 1); v.ping(2217, v.ctx.currentTime + k * .42, .014, 1.4, 1); } }), true);        // two strokes of the bell
      s.cue(t + 5200, () => s.play(v => v.noise(v.ctx.currentTime, 1.5, .03, 'lowpass', 260, 900, .6)), true);               // the wind takes the sail
    }

    draw(ft) {
      const s = this.scene, ctx = this.ctx, u = s.unit, t = s.time, reduced = s.reduced, finale = s.phase === 'finale', sp = this.sprites, W = s.width, H = s.height, n = s.players.length;
      const wave = (v, p) => reduced ? .5 : .5 + .5 * Math.sin(t / v + p), ages = s.players.map((_, i) => this.age(i)), times = s.players.map((_, i) => this.signAge(i)), away = s.players.map((_, i) => this.parting(i, ft)), gold = away.reduce((m, a) => m + a.gold, 0) / n, dawn = finale ? ease((ft - 2600) / 3800) : 0;
      const woke = Math.max(...times), fall = reduced ? ease((woke - DROP_AT) / 600) : clamp01((woke - DROP_AT) / (DROPPED - DROP_AT)), down = woke < 0 ? 0 : reduced ? fall : fall >= 1 ? 1 + .03 * Math.exp(-(woke - DROPPED) / 300) * Math.sin((woke - DROPPED) / 80) : Math.pow(fall, 1.6);
      const turn = reduced ? 0 : .011 * Math.sin(t / 2500) + .004 * Math.sin(t / 1130 + 1), heave = reduced ? 0 : 3.4 * Math.sin(t / 2100 + .8);
      const full = img => { ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.drawImage(img, 0, 0, W, H); };

      // ---- The sky: deep blue, towards the horizon lilac; the day breaks in the finale
      const line = this.px(0, HORIZON).y, back = ctx.createLinearGradient(0, this.px(0, -450).y, 0, line); back.addColorStop(0, '#050817'); back.addColorStop(.5, '#0f1735'); back.addColorStop(.84, '#25294f'); back.addColorStop(1, '#43395c');
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.fillStyle = back; ctx.fillRect(0, 0, W, line + 1); ctx.globalCompositeOperation = 'lighter';
      for (const h of this.haze) { const p = this.px(h.x + (reduced ? 0 : 50 * Math.sin(t / h.v + h.p)), h.y + (reduced ? 0 : 24 * Math.cos(t / h.v * 1.3 + h.p))), r = h.r * u; ctx.globalAlpha = h.a; ctx.drawImage(sp.soft[h.c], p.x - r, p.y - r * .78, r * 2, r * 1.56); }
      for (const d of this.sky) { const p = this.px(d.x, d.y); if (p.y < 0 || p.y > line - 8 * u) continue; const low = 1 - .8 * clamp01((d.y + 60) / 180), k = (.35 + .65 * Math.pow(wave(d.v, d.p), 2)) * low * (1 - .7 * dawn); this.glow(sp.glow.white, p.x, p.y, 7.5 * d.s * u, .55 * k); this.glow(sp.core, p.x, p.y, 1.25 * d.s * u, k); }
      const m = this.px(MOON.x, MOON.y); this.glow(sp.soft.blue, m.x, m.y, 420 * u, .5 + .05 * wave(3100, 0)); this.glow(sp.soft.white, m.x, m.y, 170 * u, .5);
      const disc = ctx.createRadialGradient(m.x - 20 * u, m.y - 24 * u, 8 * u, m.x, m.y, MOON.r * u); disc.addColorStop(0, '#f4f2ff'); disc.addColorStop(.7, '#cfd2f4'); disc.addColorStop(1, '#a9aede'); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = .94; ctx.fillStyle = disc; ctx.beginPath(); ctx.arc(m.x, m.y, MOON.r * u, 0, TAU); ctx.fill();
      this.drawStorm(t, reduced, 1 - dawn);
      if (dawn > 0) { const c = this.px(-60, HORIZON); ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = .8 * dawn; ctx.drawImage(sp.soft.ember, c.x - 900 * u, c.y - 230 * u, 1800 * u, 460 * u); ctx.globalAlpha = .55 * dawn; ctx.drawImage(sp.soft.gold, c.x - 560 * u, c.y - 110 * u, 1120 * u, 220 * u); }
      ctx.globalCompositeOperation = 'source-over'; this.banks(this.clouds, .62, this.cloud); full(this.coast); this.banks(this.low, .5, this.cloud);

      this.drawSea(t, line, reduced, wave, ages, away, gold, dawn, turn, finale);

      // ---- The mooring lines, the posts, the ship, the sail with the sign
      this.drawLines(turn, finale ? ease((ft - 4700) / 900) : 0);
      const o = this.px(0, WATER); ctx.save(); ctx.translate(o.x, o.y + heave * u); ctx.rotate(turn); ctx.translate(-o.x, -o.y);
      this.drawPennant(t, reduced, finale); full(this.hull);
      ctx.globalCompositeOperation = 'lighter'; { const c = this.px(0, 112); ctx.globalAlpha = .34 + .05 * wave(1700, 0); ctx.drawImage(sp.soft.warm, c.x - 170 * u, c.y - 62 * u, 340 * u, 130 * u); for (const x of [-150, 0, 150]) { const p = this.px(x, 2 - 12 * Math.pow(x / 150, 2)); this.glow(sp.glow.warm, p.x, p.y, 22 * u, .75 + .1 * wave(900, x)); this.glow(sp.core, p.x, p.y, 2 * u, .9); } }
      this.drawSail(down, t, reduced, gold, dawn, wave);
      times.forEach((v, i) => { if (v > SHOW_AT) this.drawPart(i, v - SHOW_AT, ft, wave, finale, away[i]); });
      if (finale) this.goldSign(ft, p => this.place(p), SCALE);
      ctx.restore();

      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; this.banks(this.fog, .6, this.pale);
      const slack = finale ? ease((ft - 4700) / 900) : 0; for (let i = 0; i < n; i++) this.drawLamp(i, ages[i], t, wave, away[i], turn, slack);
      for (let i = 0; i < n; i++) { const l = this.lamps[i], a = this.rope(l.side, l.q, turn); this.spark(this.px(a.x, a.y + 14), this.starsPx[i], away[i].fly, this.tint[i], 40); }
      for (let i = 0; i < n; i++) { const l = this.lamps[i], a = this.rope(l.side, l.q, 0); this.label(i, this.anchors[i], this.px(a.x, a.y + 14), ft); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // A storm beyond the horizon: the clouds light up from inside, no sound comes from there.
    drawStorm(t, reduced, level) {
      if (reduced || level <= 0) return; const b = beat(t, 5200, 77); if (b.ms < 0 || b.ms > 900) return;
      const ctx = this.ctx, u = this.scene.unit, x = -760 + b.rand() * 420, k = level * Math.max(0, Math.exp(-b.ms / 130) + .8 * Math.exp(-Math.pow((b.ms - 260) / 70, 2)) + .4 * Math.exp(-Math.pow((b.ms - 430) / 120, 2))) * (.5 + .5 * b.rand()), p = this.px(x, HORIZON - 34);
      ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = Math.min(1, .8 * k); ctx.drawImage(this.sprites.soft.violet, p.x - 260 * u, p.y - 120 * u, 520 * u, 200 * u); ctx.globalAlpha = Math.min(1, .5 * k); ctx.drawImage(this.sprites.soft.white, p.x - 120 * u, p.y - 50 * u, 240 * u, 90 * u);
    }

    drawSea(t, line, reduced, wave, ages, away, gold, dawn, turn, finale) {
      const s = this.scene, ctx = this.ctx, u = s.unit, sp = this.sprites, W = s.width, H = s.height, at = (x, q) => this.px(x, HORIZON + 4 + (450 - HORIZON) * q);
      const g = ctx.createLinearGradient(0, line, 0, this.px(0, 450).y); g.addColorStop(0, '#3a3158'); g.addColorStop(.16, '#1d1f42'); g.addColorStop(.5, '#0c1029'); g.addColorStop(1, '#040614'); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.fillStyle = g; ctx.fillRect(0, line, W, H - line);
      ctx.globalCompositeOperation = 'lighter'; if (dawn > 0) { ctx.globalAlpha = .5 * dawn; ctx.drawImage(sp.soft.ember, this.px(-60, 0).x - 800 * u, line - 60 * u, 1600 * u, 260 * u); }
      const dash = (x, q, w, h, alpha, sprite) => { const p = at(x, q); if (alpha <= .01) return; ctx.globalAlpha = Math.min(1, alpha); ctx.drawImage(sprite, p.x - w * u, p.y - h * u, w * 2 * u, h * 2 * u); };
      for (const w of this.swell) dash(w.x + (reduced ? 0 : 26 * Math.sin(t / w.v + w.p)), w.q, w.w, 1.6 + 3 * w.q, .2 * Math.pow(wave(w.v * .6, w.p * 2), 2), sp.soft.blue);
      ctx.globalAlpha = .26; const path = at(MOON.x, .2); ctx.drawImage(sp.soft.blue, path.x - 190 * u, line - 20 * u, 380 * u, 330 * u);
      for (const d of this.glitter) dash(MOON.x + d.x + (reduced ? 0 : 7 * Math.sin(t / 900 + d.p)), d.q, d.w, 1.1 + 2.4 * d.q, .85 * Math.pow(wave(d.v, d.p), 3) * (1 - .55 * d.q), sp.glow.white);      // the path of the moon

      // ---- The ship upside down: a dark shape broken by the waves
      const strips = 46, ws = this.px(0, WATER + 2).y, squash = .42; ctx.globalCompositeOperation = 'source-over';
      for (let k = 0; k < strips; k++) { const q = k / strips, sy = (ws - (k + 1) * 14 * u), y = ws + k * 14 * squash * u, shift = reduced ? 0 : (2 + 9 * q) * Math.sin(t / 620 + k * .9) * u; if (sy < 0) break; ctx.globalAlpha = .62 * (1 - q * .75); ctx.drawImage(this.hull, 0, sy * s.ratio, W * s.ratio, 14 * u * s.ratio, shift, y, W, 14 * squash * u + 1); }
      ctx.globalCompositeOperation = 'lighter'; const column = (x, y0, sprite, level, w = 1) => { for (const c of this.shine) { const q = clamp01((y0 - HORIZON) / (450 - HORIZON)) + c.q * .5; dash(x + (reduced ? 0 : 9 * Math.sin(t / c.v / 2 + c.p)), q, (12 + 18 * c.q) * c.w * w, 2 + 3 * c.q, level * (1 - c.q * .8) * (.4 + .6 * wave(c.v, c.p)), sprite); } };
      for (const x of [-88, -44, 0, 44, 88]) column(x, WATER + 8, sp.glow.warm, .34, .6);
      this.lamps.forEach((l, i) => { const k = (ages[i] < LIT_AT ? 0 : ease((ages[i] - LIT_AT) / 500)) * (1 - .95 * away[i].left); if (k <= 0) return; const p = this.rope(l.side, l.q, turn); column(p.x, 274, this.tint[i].glow, .95 * k); });
      if (gold > 0) { column(0, WATER + 26, sp.glow.gold, .9 * gold, 4); column(-110, WATER + 40, sp.glow.gold, .5 * gold, 2.4); column(110, WATER + 40, sp.glow.gold, .5 * gold, 2.4); }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // Two lines from the yard to the posts; in the finale the ship lets them go.
    drawLines(turn, gone) {
      const ctx = this.ctx, u = this.scene.unit;
      for (const side of [-1, 1]) {
        const pts = Array.from({length: 25}, (_, k) => { const p = this.rope(side, k / 24, turn), q = this.px(p.x, p.y + gone * gone * 240 * (1 - k / 24)); return q; });
        ctx.globalCompositeOperation = 'source-over'; this.line(pts, 2.6 * u, '#080814', 1 - gone); this.line(pts.map(p => ({x: p.x, y: p.y - 1.2 * u})), .9 * u, '#a9aede', .45 * (1 - gone));
        for (const [x, top, w, lean] of [[POST.x, POST.y - 16, 10, -5], [POST.x + 44, POST.y + 74, 8, 6]]) {       // the posts in the water and their reflections
          const a = this.px(side * x, top), b = this.px(side * (x + lean), 300), w1 = w * u; ctx.globalAlpha = 1; ctx.fillStyle = 'rgba(169,174,222,.5)'; ctx.beginPath(); ctx.moveTo(a.x - w1 + 1.3 * u, a.y - 1.2 * u); ctx.lineTo(a.x + w1 + 1.3 * u, a.y - 1.2 * u); ctx.lineTo(b.x + w1 * 1.15 + 1.2 * u, b.y); ctx.lineTo(b.x - w1, b.y); ctx.closePath(); ctx.fill();
          const g = ctx.createLinearGradient(0, a.y, 0, b.y); g.addColorStop(0, '#07070f'); g.addColorStop(.85, '#07070f'); g.addColorStop(1, 'rgba(7,7,15,.0)'); ctx.fillStyle = '#07070f'; ctx.beginPath(); ctx.moveTo(a.x - w1, a.y); ctx.lineTo(a.x + w1, a.y); ctx.lineTo(b.x + w1 * 1.15, b.y); ctx.lineTo(b.x - w1 * 1.15, b.y); ctx.closePath(); ctx.fill();
          const r = ctx.createLinearGradient(0, b.y, 0, b.y + 80 * u); r.addColorStop(0, 'rgba(7,7,15,.8)'); r.addColorStop(1, 'rgba(7,7,15,0)'); ctx.fillStyle = r; ctx.fillRect(b.x - w1 * 1.15, b.y, w1 * 2.3, 80 * u);
        }
        const k = this.px(side * POST.x, POST.y + 4); ctx.strokeStyle = '#a9aede'; ctx.globalAlpha = .3; ctx.lineWidth = 1.3 * u; for (let j = 0; j < 3; j++) { ctx.beginPath(); ctx.ellipse(k.x, k.y + j * 4 * u, 11 * u, 2.6 * u, 0, .2, Math.PI - .2); ctx.stroke(); }
      }
      ctx.globalAlpha = 1;
    }

    drawPennant(t, reduced, finale) {
      const ctx = this.ctx, u = this.scene.unit, o = this.px(3, -440), pts = k => Array.from({length: 15}, (_, j) => { const q = j / 14; return {x: o.x + q * 96 * u, y: o.y + (k * (1 - q) * 8 + (reduced ? 3 * q : (finale ? 8 : 6) * q * Math.sin(t / (finale ? 190 : 300) - q * 5) + 7 * q)) * u}; }), a = pts(-1), b = pts(1).reverse();
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.fillStyle = '#07070f'; this.shape([...a, ...b]); ctx.fill(); this.line(a, u, '#a9aede', .5);
    }

    // The sail: a furled roll under the yard, then the whole cloth; the moon shines through it.
    drawSail(down, t, reduced, gold, dawn, wave) {
      const ctx = this.ctx, u = this.scene.unit, o = this.px(0, 0); ctx.save(); ctx.globalCompositeOperation = 'source-over'; ctx.translate(o.x, o.y); ctx.scale(u, u); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      const roll = 1 - clamp01(down * 1.5);
      if (down > 0) {
        const puff = (reduced ? .5 : .5 + .5 * Math.sin(t / 1500)) * 9 + 34 * dawn, hem = mix(YARD + 16, HEM, Math.min(1.04, down)), w0 = 312, w1 = 312 + 22 * Math.min(1, down), arch = (24 + puff) * Math.min(1, down);
        const cloth = () => { ctx.beginPath(); ctx.moveTo(-w0, YARD + 4); ctx.lineTo(w0, YARD + 4); ctx.quadraticCurveTo(w0 + 4 - 12 * down, (YARD + hem) / 2, w1, hem); ctx.quadraticCurveTo(0, hem - arch * 2, -w1, hem); ctx.quadraticCurveTo(-w0 - 4 + 12 * down, (YARD + hem) / 2, -w0, YARD + 4); ctx.closePath(); };
        const g = ctx.createLinearGradient(0, YARD, 0, HEM); g.addColorStop(0, '#12142c'); g.addColorStop(.6, '#0e1026'); g.addColorStop(1, '#171533'); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.fillStyle = g; cloth(); ctx.fill();
        ctx.save(); cloth(); ctx.clip(); const through = ctx.createRadialGradient(MOON.x, MOON.y, 10, MOON.x, MOON.y, 250); through.addColorStop(0, 'rgba(150,158,226,.34)'); through.addColorStop(.35, 'rgba(120,128,206,.2)'); through.addColorStop(1, 'rgba(90,96,170,0)'); ctx.fillStyle = through; ctx.fillRect(-360, YARD, 720, 460);
        if (dawn > 0) { const d = ctx.createLinearGradient(0, HEM, 0, YARD + 120); d.addColorStop(0, `rgba(196,112,60,${.34 * dawn})`); d.addColorStop(1, 'rgba(160,90,60,0)'); ctx.fillStyle = d; ctx.fillRect(-360, YARD, 720, 460); }
        ctx.strokeStyle = 'rgba(169,174,222,.1)'; ctx.lineWidth = 1; for (let k = -3; k <= 3; k++) { ctx.beginPath(); ctx.moveTo(k * 78, YARD); ctx.quadraticCurveTo(k * 83, (YARD + HEM) / 2, k * 82, HEM + 20); ctx.stroke(); } ctx.restore();
        const rim = ctx.createLinearGradient(0, YARD, 0, HEM); rim.addColorStop(0, 'rgba(190,194,244,.25)'); rim.addColorStop(1, 'rgba(190,194,244,.75)'); ctx.strokeStyle = rim; ctx.lineWidth = 1.4; cloth(); ctx.stroke();
      }
      if (roll > 0) {
        for (const [dx, dy, color, a] of [[1, -1.2, 'rgb(169,174,222)', .5], [0, 0, '#0a0a18', 1]]) { ctx.globalAlpha = a; ctx.fillStyle = color; ctx.beginPath(); ctx.moveTo(-308 + dx, YARD + 2 + dy); for (let k = 0; k < 9; k++) { const x0 = -308 + k * 68.4, x1 = x0 + 68.4; ctx.bezierCurveTo(x0 + 12 + dx, YARD + (10 + 26 * roll) + dy, x1 - 12 + dx, YARD + (10 + 26 * roll) + dy, x1 + dx, YARD + 8 + dy); } ctx.lineTo(308 + dx, YARD + dy); ctx.closePath(); ctx.fill(); }
        ctx.globalAlpha = .5 * roll; ctx.strokeStyle = 'rgb(169,174,222)'; ctx.lineWidth = 1.3; for (let k = 1; k < 9; k++) { const x = -308 + k * 68.4; ctx.beginPath(); ctx.moveTo(x, YARD - 6); ctx.lineTo(x, YARD + 12); ctx.stroke(); }
      }
      ctx.restore(); ctx.globalAlpha = 1;
      if (gold > 0) { const c = this.px(0, SY); ctx.globalCompositeOperation = 'lighter'; this.glow(this.sprites.soft.gold, c.x, c.y, 360 * u, .16 * gold); }
    }

    // A light on the line; before that — the boat that brings it.
    drawLamp(i, age, t, wave, away, turn, gone) {
      if (gone >= 1) return;
      const ctx = this.ctx, s = this.scene, u = s.unit, reduced = s.reduced, sp = this.sprites, l = this.lamps[i], tint = this.tint[i], r0 = this.rope(l.side, l.q, turn), r = {x: r0.x, y: r0.y + gone * gone * 240 * (1 - l.q)}, sway = reduced ? 0 : 2.4 * Math.sin(t / 1100 + l.p), p = this.px(r.x + sway, r.y + 15), hook = this.px(r.x, r.y), dim = 1 - .92 * away.left;
      ctx.globalCompositeOperation = 'source-over'; this.line([hook, {x: p.x, y: p.y - 6 * u}], 1.3 * u, '#0a0a18', 1 - gone); ctx.globalAlpha = 1 - gone; ctx.fillStyle = '#0a0a18'; ctx.beginPath(); ctx.arc(p.x, p.y, 7 * u, 0, TAU); ctx.fill(); ctx.strokeStyle = 'rgb(169,174,222)'; ctx.globalAlpha = .5 * (1 - gone); ctx.lineWidth = u; ctx.beginPath(); ctx.arc(p.x, p.y, 7 * u, Math.PI * 1.1, TAU * .98); ctx.stroke(); ctx.globalAlpha = 1;
      if (age < 0) return;
      if (!reduced && age < 3000) this.drawBoat(l.side, age, tint, t);
      if (!reduced && age > ROW && age < LIT_AT) {                                  // the light climbs the line from the post
        const q = easeInOut((age - ROW) / CLIMB), from = Math.max(0, q - .4), at = k => { const a = this.rope(l.side, mix(1, l.q, k), turn); return this.px(a.x, a.y + 4 * (1 - k) + 9 * k); }, h = at(q); ctx.globalCompositeOperation = 'lighter';
        for (let k = 0; k < 10; k++) { const m = (k + 1) / 10; this.line([at(mix(from, q, k / 10)), at(mix(from, q, m))], 2 * u * m, tint.hot, .7 * m * m); } this.glow(tint.soft, h.x, h.y, 60 * u, .6); this.glow(tint.glow, h.x, h.y, 20 * u, 1); this.glow(sp.core, h.x, h.y, 4 * u, 1);
      }
      const on = reduced ? ease((age - 500) / 800) : ease((age - LIT_AT) / 220), flash = reduced || age < LIT_AT ? 0 : Math.pow(1 - clamp01((age - LIT_AT) / T.settle), 2), k = on * dim * (.88 + .12 * wave(1200, l.p)); if (k <= 0) return;
      ctx.globalCompositeOperation = 'lighter'; this.glow(tint.soft, p.x, p.y, (96 + 110 * flash) * u, .6 * k + .4 * flash); this.glow(tint.glow, p.x, p.y, (32 + 36 * flash) * u, k); this.glow(tint.glow, p.x, p.y, 15 * u, k); this.glow(sp.core, p.x, p.y, (5 + 3 * flash) * u, k); if (flash > 0) this.glow(sp.spike, p.x, p.y, 130 * flash * u, flash * .8);
    }

    // A rowing boat: it comes to the post, waits a little and goes back into the dark.
    drawBoat(side, age, tint, t) {
      const ctx = this.ctx, u = this.scene.unit, sp = this.sprites, come = easeOut(age / ROW), back = easeInOut((age - 1500) / 1500), x = side * (mix(900, POST.x + 66, come) + 200 * back), y = 276 + 1.8 * Math.sin(t / 420), k = Math.min(1, age / 250) * (1 - back), lit = 1 - clamp01((age - ROW + 60) / 160), p = this.px(x, y); if (k <= 0) return;
      ctx.save(); ctx.translate(p.x, p.y); ctx.scale(u * side, u); ctx.globalCompositeOperation = 'source-over';
      for (const [dx, dy, color, a] of [[-.8, -1.3, 'rgb(169,174,222)', .55], [0, 0, '#06060f', 1]]) {
        ctx.globalAlpha = a * k; ctx.fillStyle = ctx.strokeStyle = color; ctx.save(); ctx.translate(dx, dy); ctx.beginPath(); ctx.moveTo(-52, -13); ctx.quadraticCurveTo(-44, 8, -24, 9); ctx.lineTo(26, 9); ctx.quadraticCurveTo(44, 7, 50, -11); ctx.quadraticCurveTo(0, 0, -52, -13); ctx.closePath(); ctx.fill();
        const row = Math.sin(age / 210) * (1 - come) * 2.2; ctx.beginPath(); ctx.moveTo(-2, -2); ctx.quadraticCurveTo(-1 + row * 3, -22, 4 + row * 4, -34); ctx.lineTo(18 + row * 4, -30); ctx.quadraticCurveTo(22, -14, 22, -2); ctx.closePath(); ctx.fill(); ctx.beginPath(); ctx.arc(9 + row * 5, -40, 7.4, 0, TAU); ctx.fill(); ctx.lineWidth = 2.6; ctx.lineCap = 'round'; ctx.beginPath(); ctx.moveTo(8 + row * 2, -24); ctx.lineTo(-8 - row * 9, 14); ctx.stroke(); ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(-44, -10); ctx.lineTo(-46, -34); ctx.stroke(); ctx.restore();
      }
      ctx.restore(); ctx.globalCompositeOperation = 'lighter'; const a = this.px(x - side * 46, y - 38); this.glow(tint.soft, a.x, a.y, 90 * u, .6 * k * lit); this.glow(tint.glow, a.x, a.y, 26 * u, k * lit); this.glow(sp.core, a.x, a.y, 4 * u, k * lit); ctx.globalAlpha = .6 * k * lit; ctx.drawImage(tint.soft, a.x - 70 * u, p.y + 2 * u, 140 * u, 22 * u);
    }

    // A part of the sign on the cloth: it lights up from the player's star outwards.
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

  Scene.registerIntro('ship', {name: 'Корабль', label: 'Огни участников', create: scene => new ShipIntro(scene)});
})();
