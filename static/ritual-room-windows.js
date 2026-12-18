/* Room «Стрельчатые окна»: a dark nave at night, a tall lancet window for every player. The light of the
   finale lands in the round eye at the top of the window. The glass below is set in row by row as the
   player goes through the tutorial, bottom to top; the eye shows what the player is doing right now.
   When the player is ready, the whole window blazes and the campaign sign stands in the eye in gold. */
(function () {
  'use strict';
  const Scene = window.RitualScene, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeOut, mix, rng, canvas} = kit;
  const TOP = -306, SILL = 150, FLOOR = 262, EDGE = 12;       // the apex of the glass, its sill, the floor; the stone moulding
  const NIGHT = [16, 20, 40], GOLD = [236, 190, 92], LEAD = '#06070c';
  const tone = (c, k = 1, to = NIGHT, w = 0) => `rgb(${c.map((v, j) => Math.round(Math.max(0, Math.min(255, mix(v * k, to[j], w))))).join(',')})`;

  // A lancet opening: half-width hw around x, straight up from the sill to the springing line, a pointed arch above.
  function lancet(ctx, x, hw, sill, spring) {
    ctx.beginPath();
    ctx.moveTo(x - hw, sill);
    ctx.lineTo(x - hw, spring);
    ctx.arc(x + hw, spring, 2 * hw, Math.PI, Math.PI * 4 / 3);
    ctx.arc(x - hw, spring, 2 * hw, -Math.PI / 3, 0);
    ctx.lineTo(x + hw, sill);
    ctx.closePath();
  }

  class WindowsRoom extends kit.RoomBase {
    constructor(scene) {
      super(scene, 'windows');
      const rand = rng(4421 + scene.players.length);
      this.tint = scene.players.map((_, i) => ({glow: kit.glowSprite(HUES[i % HUES.length]), soft: kit.softSprite(HUES[i % HUES.length])}));
      this.motes = Array.from({length: 46}, () => ({x: (rand() * 2 - 1) * 780, y: rand(), v: .006 + rand() * .01, p: rand() * TAU, s: .5 + rand()}));
      this.glints = Array.from({length: 7}, () => ({x: rand(), y: rand(), p: rand() * TAU, f: .7 + rand() * 1.1}));
    }

    arrange() {
      const s = this.scene, n = s.players.length, u = s.unit;
      const pitch = Math.min(250, 1310 / (n - 1)), hw = Math.min(95, (pitch - 40) / 2), spring = TOP + Math.sqrt(3) * hw;
      this.geo = {pitch, hw, spring, eye: {y: spring - .56 * hw, r: .5 * hw}, rows: s.segments, rowH: (SILL - spring) / s.segments};
      this.xs = s.players.map((_, i) => (i - (n - 1) / 2) * pitch);
      this.k = u * s.ratio;
      this.wall = this.paintWall();
      this.glass = s.players.map((_, i) => ({lit: this.paintGlass(i, true), dark: this.paintGlass(i, false)}));
      this.anchors = this.xs.map(x => this.px(x, this.geo.eye.y));
      this.nodes.forEach((node, i) => {
        const p = this.px(this.xs[i], SILL + 32), size = this.geo.eye.r * 1.22 * u, e = this.anchors[i];
        this.put(node.card, p.x, p.y, Math.min(pitch - 8, 2 * hw + 64) * u);
        this.put(node.icon, e.x, e.y - size / 2, size);
      });
    }

    // ---- Painted once -------------------------------------------------------------------------------
    paintWall() {
      const s = this.scene, u = s.unit, sheet = this.sheet(), ctx = sheet.ctx, rand = rng(977), g = this.geo, n = s.players.length;
      const X = s.width / 2 / u + 2, Y = s.height / 2 / u + 2;
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      // The wall: courses of ashlar, darker towards the vault.
      const wall = ctx.createLinearGradient(0, -Y, 0, FLOOR);
      wall.addColorStop(0, '#090b13'); wall.addColorStop(.5, '#171b29'); wall.addColorStop(1, '#11141e');
      ctx.fillStyle = wall; ctx.fillRect(-X, -Y, X * 2, Y + FLOOR);
      for (let y = FLOOR - 44; y > -Y - 44; y -= 44) {
        for (let x = -X - rand() * 90; x < X;) {
          const w = 84 + rand() * 62, shade = rand();
          ctx.fillStyle = shade < .5 ? `rgba(0,0,0,${(.04 + shade * .22).toFixed(3)})` : `rgba(150,170,220,${((shade - .5) * .08).toFixed(3)})`;
          ctx.fillRect(x, y, w, 44);
          ctx.fillStyle = 'rgba(190,205,240,.04)'; ctx.fillRect(x + 1.4, y + 1.6, w - 2.8, 1.2);
          ctx.fillStyle = 'rgba(0,0,0,.4)'; ctx.fillRect(x - .8, y, 1.6, 44);
          x += w;
        }
        ctx.fillStyle = 'rgba(0,0,0,.42)'; ctx.fillRect(-X, y - .9, X * 2, 1.8);
      }
      // Slender shafts between the windows, a ledge under the sills.
      const shaft = Math.max(8, Math.min(26, g.pitch - 2 * g.hw - 2 * EDGE - 6));
      for (let j = 0; j <= n; j++) {
        const x = (j - n / 2) * g.pitch, round = ctx.createLinearGradient(x - shaft / 2, 0, x + shaft / 2, 0);
        round.addColorStop(0, '#090b12'); round.addColorStop(.35, '#2b3148'); round.addColorStop(.62, '#1b2031'); round.addColorStop(1, '#07080d');
        ctx.fillStyle = round; ctx.fillRect(x - shaft / 2, -Y, shaft, Y + FLOOR);
        ctx.fillStyle = '#20263a';
        ctx.fillRect(x - shaft / 2 - 5, FLOOR - 24, shaft + 10, 24); ctx.fillRect(x - shaft / 2 - 4, g.spring - 7, shaft + 8, 13);
        ctx.fillStyle = 'rgba(200,214,250,.1)';
        ctx.fillRect(x - shaft / 2 - 5, FLOOR - 24, shaft + 10, 1.4); ctx.fillRect(x - shaft / 2 - 4, g.spring - 7, shaft + 8, 1.4);
      }
      // A blind arcade: a pointed rib over every bay, a round boss where two ribs meet the shaft.
      const bay = g.pitch / 2 - shaft / 2 - 1, ribAt = g.spring - 7;
      for (const x of this.xs) {
        ctx.strokeStyle = 'rgba(0,0,0,.45)'; ctx.lineWidth = 9; lancet(ctx, x + 2, bay, ribAt, ribAt); ctx.stroke();
        ctx.strokeStyle = '#232a3f'; ctx.lineWidth = 6; lancet(ctx, x, bay, ribAt, ribAt); ctx.stroke();
        ctx.strokeStyle = 'rgba(200,214,250,.16)'; ctx.lineWidth = 1.2; lancet(ctx, x, bay + 2.4, ribAt, ribAt); ctx.stroke();
        const top = ribAt - Math.sqrt(3) * bay;
        ctx.fillStyle = '#2a3148'; ctx.beginPath(); ctx.arc(x, top + 4, 7.5, 0, TAU); ctx.fill();
        ctx.fillStyle = 'rgba(200,214,250,.22)'; ctx.beginPath(); ctx.arc(x - 1.6, top + 2.4, 2.6, 0, TAU); ctx.fill();
      }
      const ledge = ctx.createLinearGradient(0, SILL + EDGE, 0, SILL + EDGE + 12);
      ledge.addColorStop(0, '#343b55'); ledge.addColorStop(.3, '#1f2436'); ledge.addColorStop(1, '#0b0d15');
      ctx.fillStyle = ledge; ctx.fillRect(-X, SILL + EDGE, X * 2, 12);
      ctx.fillStyle = 'rgba(0,0,0,.36)'; ctx.fillRect(-X, SILL + EDGE + 12, X * 2, 7);
      // The stone around every opening; the opening itself is black until its glass is drawn.
      for (const x of this.xs) {
        ctx.fillStyle = 'rgba(0,0,0,.32)'; lancet(ctx, x + 5, g.hw + EDGE + 3, SILL + EDGE, g.spring); ctx.fill();
        const stone = ctx.createLinearGradient(x - g.hw - EDGE, 0, x + g.hw + EDGE, 0);
        stone.addColorStop(0, '#3b4360'); stone.addColorStop(.5, '#262c42'); stone.addColorStop(1, '#141826');
        ctx.fillStyle = stone; lancet(ctx, x, g.hw + EDGE, SILL + EDGE, g.spring); ctx.fill();
        ctx.strokeStyle = 'rgba(206,220,255,.2)'; ctx.lineWidth = 1.3; lancet(ctx, x, g.hw + EDGE - 1, SILL + EDGE, g.spring); ctx.stroke();
        ctx.strokeStyle = 'rgba(0,0,0,.5)'; ctx.lineWidth = 5; lancet(ctx, x, g.hw + 2.5, SILL + 2.5, g.spring); ctx.stroke();
        ctx.fillStyle = '#020205'; lancet(ctx, x, g.hw, SILL, g.spring); ctx.fill();
      }
      // The floor: flagstones running away from the wall.
      const floor = ctx.createLinearGradient(0, FLOOR, 0, FLOOR + 210);
      floor.addColorStop(0, '#10131c'); floor.addColorStop(1, '#040509');
      ctx.fillStyle = floor; ctx.fillRect(-X, FLOOR, X * 2, Y - FLOOR + 2);
      ctx.strokeStyle = 'rgba(150,170,220,.075)'; ctx.lineWidth = 1.2;
      ctx.beginPath();
      for (let k = 1, y = FLOOR; y < Y; k++) { y += 12 + k * 9; ctx.moveTo(-X, y); ctx.lineTo(X, y); }
      for (let j = -40; j <= 40; j++) { ctx.moveTo(j * 92, FLOOR); ctx.lineTo(j * 92 * (1 + (Y - FLOOR) / 150), Y); }
      ctx.stroke();
      ctx.fillStyle = 'rgba(0,0,0,.5)'; ctx.fillRect(-X, FLOOR - 3, X * 2, 4);
      ctx.fillStyle = 'rgba(190,205,240,.09)'; ctx.fillRect(-X, FLOOR + 1, X * 2, 1.2);
      ctx.restore();
      const far = Math.hypot(s.width, s.height) / 2, dim = ctx.createRadialGradient(s.cx, s.cy, far * .5, s.cx, s.cy, far);
      dim.addColorStop(0, 'rgba(1,2,6,0)'); dim.addColorStop(1, 'rgba(1,2,6,.7)');
      ctx.fillStyle = dim; ctx.fillRect(0, 0, s.width, s.height);
      return sheet;
    }

    // The glass of window i, whole: `lit` — with the light behind it, otherwise as it looks in the dark.
    // The lower part is cut into rows (one per division of the tutorial), the head holds the round eye.
    paintGlass(i, lit) {
      const g = this.geo, k = this.k, hw = g.hw, base = HUES[i % HUES.length], rand = rng(311 + i * 53);
      const c = canvas(Math.max(2, Math.ceil((2 * hw + 2) * k)), Math.max(2, Math.ceil((SILL - TOP + 2) * k))), ctx = c.getContext('2d');
      ctx.setTransform(k, 0, 0, k, (hw + 1) * k, (1 - TOP) * k);
      lancet(ctx, 0, hw, SILL, g.spring); ctx.clip();
      ctx.fillStyle = LEAD; ctx.fillRect(-hw - 1, TOP - 1, 2 * hw + 2, SILL - TOP + 2);
      ctx.lineJoin = 'round';
      // One piece of glass: its colour is `c` scaled by `v`, leaning to gold by `warm` and to white by `pale`.
      const piece = (pts, v, warm = 0, pale = 0) => {
        const mixed = base.map((x, j) => mix(mix(x, GOLD[j], warm), 255, pale)), jitter = .9 + rand() * .2;
        if (lit) {
          const top = Math.min(...pts.map(p => p.y)), bottom = Math.max(...pts.map(p => p.y)), fill = ctx.createLinearGradient(0, top, 0, bottom);
          fill.addColorStop(0, tone(mixed, v * jitter)); fill.addColorStop(1, tone(mixed, v * jitter * .74));
          ctx.fillStyle = fill;
        } else ctx.fillStyle = tone(mixed, v * jitter * .5, NIGHT, .8);
        ctx.beginPath(); ctx.moveTo(pts[0].x, pts[0].y);
        for (let j = 1; j < pts.length; j++) ctx.lineTo(pts[j].x, pts[j].y);
        ctx.closePath(); ctx.fill();
        ctx.strokeStyle = LEAD; ctx.lineWidth = 2.5; ctx.stroke();
      };
      const P = (x, y) => ({x, y});
      // The rows: two halves, each cut by a diagonal, a narrow border of small panes along the jambs.
      const bw = Math.min(11, hw * .14), xl = -hw + bw, V = [.92, .58, .76, 1.02];
      for (let r = 0; r < g.rows; r++) {
        const y1 = SILL - r * g.rowH, y0 = y1 - g.rowH, ym = (y0 + y1) / 2, rise = g.rows > 1 ? r / (g.rows - 1) : 0, up = r % 2 === 0;
        const pale = .1 * rise, warm = r % 3 === 1 ? .5 : 0;
        piece(up ? [P(xl, y1), P(0, y1), P(0, y0)] : [P(xl, y0), P(0, y0), P(0, y1)], V[r % 4], 0, pale);
        piece(up ? [P(xl, y1), P(0, y0), P(xl, y0)] : [P(xl, y0), P(0, y1), P(xl, y1)], V[(r + 1) % 4], warm, pale);
        piece(up ? [P(-xl, y1), P(0, y1), P(0, y0)] : [P(-xl, y0), P(0, y0), P(0, y1)], V[(r + 2) % 4], 0, pale);
        piece(up ? [P(-xl, y1), P(0, y0), P(-xl, y0)] : [P(-xl, y0), P(0, y1), P(-xl, y1)], V[(r + 3) % 4], warm, pale);
        for (const side of [-1, 1]) {
          piece([P(side * hw, y1), P(side * -xl, y1), P(side * -xl, ym), P(side * hw, ym)], r % 2 ? .5 : .92, r % 2 ? 0 : .9);
          piece([P(side * hw, ym), P(side * -xl, ym), P(side * -xl, y0), P(side * hw, y0)], r % 2 ? .92 : .5, r % 2 ? .9 : 0);
        }
      }
      // The head: glass fanned around the eye, a gold ring, the dark eye itself.
      const ey = g.eye.y, er = g.eye.r, far = hw * 3;
      ctx.save();
      ctx.beginPath(); ctx.rect(-hw - 1, TOP - 1, 2 * hw + 2, g.spring - TOP + 1); ctx.clip();
      [[180, 225, .7, 0], [225, 270, .94, .55], [270, 315, .94, .55], [315, 360, .7, 0], [0, 90, .52, 0], [90, 180, .52, 0]].forEach(([a0, a1, v, warm]) => {
        const r0 = a0 * Math.PI / 180, r1 = a1 * Math.PI / 180;
        piece([P(0, ey), P(Math.cos(r0) * far, ey + Math.sin(r0) * far), P(Math.cos((r0 + r1) / 2) * far * 1.5, ey + Math.sin((r0 + r1) / 2) * far * 1.5), P(Math.cos(r1) * far, ey + Math.sin(r1) * far)], v, warm);
      });
      ctx.restore();
      ctx.fillStyle = LEAD; ctx.fillRect(-hw, g.spring - 1.6, 2 * hw, 3.2);
      ctx.beginPath(); ctx.arc(0, ey, er + 1.5, 0, TAU); ctx.fill();
      ctx.fillStyle = lit ? tone(GOLD, 1.05) : tone(GOLD, .34, NIGHT, .55);
      ctx.beginPath(); ctx.arc(0, ey, er - .6, 0, TAU); ctx.fill();
      ctx.fillStyle = LEAD; ctx.beginPath(); ctx.arc(0, ey, er * .86 + 1.2, 0, TAU); ctx.fill();
      const eye = ctx.createRadialGradient(0, ey, 1, 0, ey, er * .86);
      if (lit) { eye.addColorStop(0, '#39428f'); eye.addColorStop(1, '#141a48'); } else { eye.addColorStop(0, '#0e1226'); eye.addColorStop(1, '#070916'); }
      ctx.fillStyle = eye; ctx.beginPath(); ctx.arc(0, ey, er * .86, 0, TAU); ctx.fill();
      // What makes it glass: uneven thickness, bubbles, a soft light in the middle — or the sheen of the dark.
      for (let j = 0; j < 260; j++) {
        const x = (rand() * 2 - 1) * hw, y = TOP + rand() * (SILL - TOP), r = .5 + rand() * 1.3;
        ctx.fillStyle = rand() < .5 ? `rgba(255,255,255,${lit ? .13 : .03})` : `rgba(0,0,0,${lit ? .1 : .16})`;
        ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill();
      }
      if (lit) {
        ctx.globalCompositeOperation = 'lighter';
        const glow = ctx.createRadialGradient(0, (g.spring + SILL) / 2, 4, 0, (g.spring + SILL) / 2, (SILL - TOP) * .6);
        glow.addColorStop(0, 'rgba(255,250,235,.1)'); glow.addColorStop(1, 'rgba(255,250,235,0)');
        ctx.fillStyle = glow; ctx.fillRect(-hw, TOP, 2 * hw, SILL - TOP);
      } else {
        const sheen = ctx.createLinearGradient(-hw, TOP, hw, SILL);
        sheen.addColorStop(.25, 'rgba(160,185,255,0)'); sheen.addColorStop(.45, 'rgba(160,185,255,.07)'); sheen.addColorStop(.6, 'rgba(160,185,255,0)');
        ctx.fillStyle = sheen; ctx.fillRect(-hw, TOP, 2 * hw, SILL - TOP);
      }
      return c;
    }

    // A horizontal strip of the lit glass of window i (y0…y1 in scene units) laid over the dark one.
    strip(ctx, i, y0, y1, alpha) {
      if (alpha <= 0 || y1 <= y0) return;
      const g = this.geo, k = this.k, sheet = this.glass[i].lit, sy = (y0 - TOP + 1) * k, sh = (y1 - y0) * k;
      ctx.globalAlpha = Math.min(1, alpha);
      ctx.drawImage(sheet, 0, sy, sheet.width, sh, this.xs[i] - g.hw - 1, y0, 2 * g.hw + 2, y1 - y0);
    }

    paint(ctx, t) {
      const s = this.scene, u = s.unit, g = this.geo, sp = this.sprites, reduced = s.reduced, n = s.players.length;
      const hw = g.hw, rows = g.rows, left = this.leaving(), boost = left < 0 ? 0 : ease(left / 1300);
      const wave = k => reduced ? 0 : Math.sin(t / 1700 + k * 1.9);
      ctx.drawImage(this.wall.canvas, 0, 0, s.width, s.height);
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      const seen = s.players.map((_, i) => ({level: this.level(i), lit: this.lit(i), ready: this.readiness(i)}));
      // The glass: dark first, then the lit rows over it.
      for (let i = 0; i < n; i++) {
        const x = this.xs[i], w = seen[i], dark = this.glass[i].dark;
        ctx.globalAlpha = 1;
        ctx.drawImage(dark, x - hw - 1, TOP - 1, 2 * hw + 2, SILL - TOP + 2);
        if (w.lit <= 0) continue;
        this.strip(ctx, i, TOP - 1, g.spring, w.lit * Math.min(1, mix(.5, .86, w.level / rows) + w.ready));
        for (let r = 0; r < rows; r++) this.strip(ctx, i, SILL - (r + 1) * g.rowH, SILL - r * g.rowH, clamp01(w.level - r) * w.lit);
      }
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < n; i++) {
        const x = this.xs[i], w = seen[i], tint = this.tint[i], share = w.level / rows * w.lit, shine = share + .5 * w.ready + .4 * boost * w.lit;
        if (w.lit <= 0) continue;
        // The light breathes, a new row flashes as it is set in, the ready window blazes.
        const extra = .05 + .04 * wave(i) + .1 * w.ready + .12 * boost;
        this.strip(ctx, i, SILL - Math.min(rows, w.level) * g.rowH, SILL, extra * w.lit);
        this.strip(ctx, i, TOP - 1, g.spring, (.03 + .1 * w.ready + .12 * boost) * w.lit);
        const part = w.level - Math.floor(w.level);
        if (part > 0 && part < 1 && !reduced) {
          const y = SILL - (Math.floor(w.level) + .5) * g.rowH, flash = Math.sin(Math.PI * part);
          this.glow(sp.glow.white, x, y, hw * 1.5, .55 * flash);
          this.glow(tint.glow, x, y, hw * 2.4, .7 * flash);
        }
        // What the window throws into the nave: a halo on the stone, a shaft of colour, a pool on the floor.
        this.glow(tint.soft, x, mix(SILL, g.spring, Math.min(1, w.level / rows) / 2), hw * (1.7 + 1.5 * share), .2 * shine + .08 * w.lit);
        this.glow(tint.soft, x, g.eye.y, hw * 1.6, (.16 + .1 * w.ready) * w.lit);
        if (shine > 0) {
          const fall = ctx.createLinearGradient(0, SILL, 0, FLOOR + 96), c = HUES[i % HUES.length].join(',');
          fall.addColorStop(0, `rgba(${c},${(.1 * Math.min(1.6, shine)).toFixed(3)})`); fall.addColorStop(1, `rgba(${c},0)`);
          ctx.globalAlpha = 1; ctx.fillStyle = fall;
          ctx.beginPath(); ctx.moveTo(x - hw, SILL); ctx.lineTo(x + hw, SILL); ctx.lineTo(x + hw + 70, FLOOR + 96); ctx.lineTo(x - hw + 14, FLOOR + 96); ctx.closePath(); ctx.fill();
          ctx.globalAlpha = Math.min(1, .5 * shine);
          ctx.drawImage(tint.soft, x + 30 - hw * 1.7, FLOOR + 22, hw * 3.4, 96);
        }
      }
      // Moods behind the glass: steel flashing, coins glinting, a fire at the sill.
      for (let i = 0; i < n; i++) {
        const x = this.xs[i], on = seen[i].lit, fight = this.mood(i, 'fight') * on, loot = this.mood(i, 'loot') * on, rest = this.mood(i, 'rest') * on;
        if (fight + loot + rest <= 0) continue;
        ctx.save();
        lancet(ctx, x, hw, SILL, g.spring); ctx.clip();
        if (fight > 0) {
          const pulse = reduced ? .5 : .5 + .5 * Math.sin(t / 230 + i), clash = reduced ? 0 : Math.pow(Math.max(0, Math.sin(t / 620 + i * 1.3)), 24);
          ctx.globalAlpha = (.16 + .14 * pulse) * fight; ctx.fillStyle = 'rgb(255,58,36)'; ctx.fillRect(x - hw, TOP, 2 * hw, SILL - TOP);
          this.glow(sp.soft.red, x, SILL - 40, hw * 2.2, (.4 + .2 * pulse) * fight);
          this.glow(sp.glow.white, x + Math.sin(i * 3.1) * hw * .4, mix(g.spring, SILL, .45), hw * 1.2, .6 * clash * fight);
        }
        if (loot > 0) for (const gl of this.glints) {
          const tw = reduced ? .4 : Math.pow(Math.max(0, Math.sin(t / 1000 * gl.f + gl.p + i)), 6), gx = x + (gl.x * 2 - 1) * hw * .78, gy = mix(g.spring, SILL - 12, gl.y);
          this.glow(sp.spikeGold, gx, gy, 34 * tw, tw * loot);
          this.glow(sp.glow.gold, gx, gy, 20 * tw, .8 * tw * loot);
        }
        if (rest > 0) {
          const breath = reduced ? .5 : .5 + .5 * Math.sin(t / 900 + i * 2.1);
          this.glow(sp.soft.ember, x, SILL - 6, hw * 2.3, (.5 + .16 * breath) * rest);
          this.glow(sp.glow.warm, x, SILL - 4, hw * (.8 + .1 * breath), .34 * rest);
          if (!reduced) for (let e = 0; e < 4; e++) {
            const q = ((t / 2600 + e / 4 + i * .37) % 1 + 1) % 1;
            this.glow(sp.glow.warm, x + Math.sin(q * 5 + e * 2.2) * hw * .4, SILL - 10 - q * 130, 3.2, Math.sin(Math.PI * q) * .8 * rest);
          }
        }
        ctx.restore();
      }
      // The eye: the light that has just landed, and the gold sign of a ready player.
      for (let i = 0; i < n; i++) {
        const x = this.xs[i], w = seen[i], since = this.landedFor(i), ey = g.eye.y, er = g.eye.r;
        if (since >= 0 && since < 1500 && !reduced) {
          const f = 1 - easeOut(since / 1500);
          this.glow(sp.glow.white, x, ey, er * (1.2 + 3 * f), f);
          this.glow(sp.spike, x, ey, er * (2 + 5 * f), .8 * f);
        }
        if (w.ready <= 0) continue;
        const beat = 1 + .1 * wave(i + 4) + .5 * boost;
        this.glow(sp.glow.gold, x, ey, er * 2.3 * beat, .5 * w.ready);
        if (!reduced) this.glow(sp.spikeGold, x, ey, er * 3.4 * beat, .4 * w.ready);
        ctx.globalCompositeOperation = 'source-over';
        for (const run of this.signPaths(x, ey, er * 1.16)) { this.line(run, er * .16, 'rgb(60,34,8)', .9 * w.ready); }
        for (const run of this.signPaths(x, ey, er * 1.16)) { this.line(run, er * .095, 'rgb(244,196,92)', w.ready); }
        ctx.globalCompositeOperation = 'lighter';
        for (const run of this.signPaths(x, ey, er * 1.16)) { this.line(run, er * .03, 'rgb(255,248,226)', .9 * w.ready); }
      }
      // Leaving: a wave of light runs along the nave.
      if (left >= 0 && !reduced) {
        for (let i = 0; i < n; i++) {
          const q = (left - 500 - i * 150) / 1100;
          if (q <= 0 || q >= 1) continue;
          this.glow(sp.glow.gold, this.xs[i], mix(SILL, TOP, q), hw * 2.6, Math.sin(Math.PI * q) * .7);
        }
      }
      // Dust in the light of the windows.
      const alive = seen.reduce((sum, w) => sum + w.lit * (.3 + w.level / rows), 0) / n;
      for (const m of this.motes) {
        const y = mix(FLOOR + 40, TOP - 60, ((m.y + (reduced ? 0 : t / 1000 * m.v)) % 1 + 1) % 1), x = m.x + (reduced ? 0 : Math.sin(t / 3100 + m.p) * 22);
        this.glow(sp.glow.white, x, y, m.s * 2.6, (reduced ? .12 : .08 + .1 * Math.sin(t / 1300 + m.p)) * Math.min(1, .25 + alive));
      }
      ctx.restore();
    }
  }

  Scene.registerRoom('windows', {name: 'Стрельчатые окна', create: scene => new WindowsRoom(scene)});
})();
