/* Room «Тени на стене»: a stone wall and a plinth before it. Every player has a candle of their colour and a
   small figure beside it; on the wall above stands the figure's shadow — the hero the player is becoming. The
   light of the finale lights the candle. With every division of the tutorial the flame grows and the shadow
   with it, and gains a cloak, a shield, a weapon, a helm. The sign in the niche above shows what the player is
   doing; when the player is ready, the shadow raises its weapon and the campaign sign glows in the niche. */
(function () {
  'use strict';
  const Scene = window.RitualScene, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeOut, mix, rng, canvas} = kit;
  const WALL = 100, LEDGE = 134, FRONT = 264, NICHE = -270, COURSE = -356;      // the foot of the wall, the edge of the plinth, its foot; the niches, the string course
  const FW = 330, FH = 500, FB = 20, SOFT = 4;                                   // the sheet a shadow is drawn on: width, height, room under the feet; how much smaller its blurred twin is
  const rgb = (c, k = 1, to = [0, 0, 0], w = 0) => `rgb(${c.map((v, j) => Math.round(Math.max(0, Math.min(255, mix(v * k, to[j], w))))).join(',')})`;

  // A limb: a tapered stroke with round joints.
  function limb(ctx, ax, ay, bx, by, wa, wb) {
    const dx = bx - ax, dy = by - ay, d = Math.hypot(dx, dy) || 1, nx = -dy / d, ny = dx / d;
    ctx.beginPath(); ctx.moveTo(ax + nx * wa, ay + ny * wa); ctx.lineTo(bx + nx * wb, by + ny * wb); ctx.lineTo(bx - nx * wb, by - ny * wb); ctx.lineTo(ax - nx * wa, ay - ny * wa); ctx.closePath(); ctx.fill();
    ctx.beginPath(); ctx.arc(ax, ay, wa, 0, TAU); ctx.fill();
    ctx.beginPath(); ctx.arc(bx, by, wb, 0, TAU); ctx.fill();
  }
  const poly = (ctx, pts) => { ctx.beginPath(); ctx.moveTo(pts[0], pts[1]); for (let j = 2; j < pts.length; j += 2) ctx.lineTo(pts[j], pts[j + 1]); ctx.closePath(); ctx.fill(); };

  // The hero as a black shape, feet at (0, 0), facing right. `kind`: 0 — a warrior with sword and round shield,
  // 1 — a mage with staff and book, 2 — a ranger with bow and quiver, 3 — a knight with spear and kite shield.
  // `gear` is how far each thing has grown in (0–1): cloak, off hand, weapon, head, the last touch.
  // `raise` lifts the weapon in salute, `jab` is a thrust in a fight.
  function hero(ctx, kind, gear, raise, jab) {
    const [cloak, off, weapon, head, last] = gear;
    ctx.fillStyle = '#000'; ctx.strokeStyle = '#000'; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    if (cloak > 0) {             // the cloak flows down the back and leaves the forward leg free
      const y = mix(-204, -16, cloak), w = mix(44, 74, cloak);
      ctx.beginPath(); ctx.moveTo(-32, -248);
      ctx.bezierCurveTo(-54, -206, -w + 6, mix(-248, y, .62), -w, y);
      ctx.quadraticCurveTo(-w * .66, y + 10, -w * .34, y - 3);
      ctx.quadraticCurveTo(-10, y + 9, 6, y - 5);
      ctx.lineTo(12, -248); ctx.closePath(); ctx.fill();
    }
    if (kind === 1 && last > 0) poly(ctx, [-27, -160, 27, -160, 27 + 21 * last, 0, -27 - 15 * last, 0]);      // the robe of a mage
    // legs and boots
    limb(ctx, -12, -154, -19, -84, 16, 12.5); limb(ctx, -19, -84, -22, -14, 12.5, 9.5);
    limb(ctx, 12, -154, 21, -84, 16, 12.5); limb(ctx, 21, -84, 25, -14, 12.5, 9.5);
    poly(ctx, [-33, 0, -6, 0, -8, -9, -14, -19, -31, -19]);
    poly(ctx, [15, 0, 47, 0, 45, -7, 33, -19, 16, -19]);
    // tunic and chest
    poly(ctx, [-27, -162, 27, -162, 33, -110, -33, -110]);
    ctx.beginPath(); ctx.moveTo(-25, -158); ctx.quadraticCurveTo(-31, -204, -39, -236); ctx.quadraticCurveTo(-39, -250, -22, -251);
    ctx.lineTo(24, -251); ctx.quadraticCurveTo(41, -250, 41, -236); ctx.quadraticCurveTo(33, -204, 27, -158); ctx.closePath(); ctx.fill();
    // neck, head, a nose to show where the hero looks
    limb(ctx, 2, -249, 3, -264, 9.5, 9);
    ctx.beginPath(); ctx.arc(4, -283, 21, 0, TAU); ctx.fill();
    poly(ctx, [22, -289, 30, -279, 22, -272]);
    // the off hand and what it holds
    limb(ctx, -35, -240, -52, -200, 11, 9); limb(ctx, -52, -200, -47, -164, 9, 8);
    if (off > 0) {
      ctx.save();
      if (kind === 0) { ctx.beginPath(); ctx.arc(-60, -180, 40 * off, 0, TAU); ctx.fill(); }
      else if (kind === 1) { ctx.translate(-52, -170); ctx.rotate(-.24); ctx.scale(off, off); ctx.fillRect(-19, -26, 38, 52); ctx.fillRect(-23, -22, 6, 44); }
      else if (kind === 2) {       // a quiver on the back, arrows over the shoulder
        ctx.translate(-22, -220); ctx.rotate(-.5); ctx.scale(off, off);
        ctx.fillRect(-10, -40, 20, 86);
        ctx.lineWidth = 3;
        for (const dx of [-6, 0, 6]) { ctx.beginPath(); ctx.moveTo(dx, -40); ctx.lineTo(dx, -74 - Math.abs(dx)); ctx.stroke(); poly(ctx, [dx - 5, -70 - Math.abs(dx), dx + 5, -70 - Math.abs(dx), dx, -86 - Math.abs(dx)]); }
      } else { ctx.translate(-60, -184); ctx.scale(off, off); ctx.beginPath(); ctx.moveTo(-31, -52); ctx.lineTo(31, -52); ctx.quadraticCurveTo(33, 20, 0, 70); ctx.quadraticCurveTo(-33, 20, -31, -52); ctx.fill(); }
      ctx.restore();
    }
    // the weapon hand: on the hip while it is empty, by the side with the weapon, raised in salute when ready
    const rest = [[60, -154], [64, -192], [62, -168], [66, -182]][kind], up = [[68, -290], [72, -252], [70, -286], [74, -250]][kind];
    const hx = mix(mix(30, rest[0], weapon), up[0], raise) + jab * 16, hy = mix(mix(-166, rest[1], weapon), up[1], raise) - jab * 10;
    const ex = (36 + hx) / 2 + mix(mix(24, 12, weapon), 14, raise), ey = (-240 + hy) / 2 + mix(mix(0, 6, weapon), 12, raise);
    limb(ctx, 36, -240, ex, ey, 11, 9); limb(ctx, ex, ey, hx, hy, 9, 8);
    if (weapon > 0) {
      ctx.save();
      ctx.translate(hx, hy);
      ctx.rotate(mix([Math.PI - .2, -.02, 0, -.02][kind], [.14, .24, -.4, .22][kind], raise) + jab * [-.5, .1, 0, .3][kind]);
      if (kind === 0) {            // a sword: at rest its point is by the ground
        poly(ctx, [-5.5, 0, 5.5, 0, 4, -118 * weapon, 0, -132 * weapon, -4, -118 * weapon]);
        ctx.fillRect(-19 * weapon, -4, 38 * weapon, 8); ctx.fillRect(-3.5, 0, 7, 22);
        ctx.beginPath(); ctx.arc(0, 25, 6, 0, TAU); ctx.fill();
      } else if (kind === 1) {     // a staff with a crook that holds an orb
        ctx.fillRect(-4, mix(0, -130, weapon), 8, mix(0, 320, weapon));
        ctx.lineWidth = 7; ctx.beginPath(); ctx.arc(8, -130 * weapon - 14, 16 * weapon, Math.PI * .75, Math.PI * 2.2); ctx.stroke();
        ctx.beginPath(); ctx.arc(8, -130 * weapon - 14, 8 * weapon * last, 0, TAU); ctx.fill();
      } else if (kind === 2) {     // a bow and its string
        const h = 116 * weapon;
        ctx.lineWidth = 7; ctx.beginPath(); ctx.moveTo(-4, -h); ctx.quadraticCurveTo(30 * weapon + 14, -h * .5, 6, 0); ctx.quadraticCurveTo(30 * weapon + 14, h * .5, -4, h); ctx.stroke();
        ctx.lineWidth = 1.8; ctx.beginPath(); ctx.moveTo(-4, -h); ctx.lineTo(-4, h); ctx.stroke();
      } else {                     // a spear, a pennant under its head
        ctx.fillRect(-3.5, mix(0, -160, weapon), 7, mix(0, 338, weapon));
        poly(ctx, [-9, -160 * weapon, 0, -160 * weapon - 30 * weapon, 9, -160 * weapon, 0, -160 * weapon + 8]);
        if (last > 0) poly(ctx, [3, -148 * weapon, 3 + 44 * last, -138 * weapon, 3, -122 * weapon]);
      }
      ctx.restore();
    }
    if (head > 0) {
      ctx.save();
      ctx.translate(4, -283);
      if (kind === 0) {            // a helm: a dome, a neck guard, a cheek piece, a crest over the top
        ctx.beginPath(); ctx.arc(0, -1, 24.5 * mix(.9, 1, head), Math.PI, TAU); ctx.fill();
        ctx.fillRect(-24.5, -2, 49, 8 * head);
        poly(ctx, [-24.5, 0, -14, 0, -17, 22 * head, -28, 27 * head]);
        poly(ctx, [12, 4, 22, 4, 20, 19 * head, 14, 22 * head]);
        ctx.beginPath(); ctx.arc(-2, 0, 24.5 + 15 * head, Math.PI * .98, Math.PI * 1.66); ctx.arc(0, -1, 23, Math.PI * 1.66, Math.PI * .98, true); ctx.closePath(); ctx.fill();
      } else if (kind === 1) {     // a pointed hat
        ctx.beginPath(); ctx.ellipse(0, -15, 44 * head, 8, -.08, 0, TAU); ctx.fill();
        ctx.beginPath(); ctx.moveTo(-24, -15); ctx.quadraticCurveTo(-8, mix(-18, -52, head), mix(-10, -30, head), mix(-20, -84, head)); ctx.quadraticCurveTo(10, mix(-18, -46, head), 24, -17); ctx.closePath(); ctx.fill();
      } else if (kind === 2) {     // a hood
        ctx.beginPath(); ctx.moveTo(21, 14); ctx.quadraticCurveTo(29, -20, 4, -27 * mix(.82, 1, head)); ctx.quadraticCurveTo(-20, -31, -27, -10);
        ctx.quadraticCurveTo(-30 - 10 * head, 8, -31, 30); ctx.lineTo(20, 32); ctx.closePath(); ctx.fill();
      } else {                     // a great helm with a plume
        poly(ctx, [-24, -26 * head, 24, -26 * head, 26, 22, -24, 22]);
        ctx.beginPath(); ctx.moveTo(2, -26 * head); ctx.quadraticCurveTo(-18, -26 - 38 * head, -48 * head, -30 * head - 4); ctx.quadraticCurveTo(-52 * head, -6, -38 * head, 10); ctx.quadraticCurveTo(-26, -22, 2, -26 * head); ctx.fill();
      }
      ctx.restore();
    }
    if (last > 0) {
      if (kind === 0) { for (const sx of [-38, 40]) { ctx.beginPath(); ctx.ellipse(sx, -246, 20 * last, 14 * last, sx < 0 ? -.3 : .3, 0, TAU); ctx.fill(); } }
      if (kind === 2) poly(ctx, [12, -306, 20, -310, 20 + 26 * last, -310 - 40 * last, 6 + 20 * last, -306 - 30 * last]);      // a feather in the hood
      if (kind === 3) { for (const sx of [-39, 41]) { ctx.beginPath(); ctx.ellipse(sx, -246, 21 * last, 15 * last, 0, 0, TAU); ctx.fill(); } }
    }
  }

  class ShadowsRoom extends kit.RoomBase {
    constructor(scene) {
      super(scene, 'shadows');
      const rand = rng(8087 + scene.players.length);
      this.tint = scene.players.map((_, i) => ({glow: kit.glowSprite(HUES[i % HUES.length]), soft: kit.softSprite(HUES[i % HUES.length])}));
      this.motes = Array.from({length: 30}, () => ({x: (rand() * 2 - 1) * 760, y: rand(), v: .01 + rand() * .014, p: rand() * TAU, s: .5 + rand()}));
      this.coins = Array.from({length: 5}, () => ({x: rand(), y: rand(), p: rand() * TAU}));
    }

    arrange() {
      const s = this.scene, n = s.players.length, u = s.unit;
      const pitch = Math.min(236, 1420 / n), K = this.K = Math.min(1, pitch / 204);
      this.pitch = pitch;
      this.xs = s.players.map((_, i) => (i - (n - 1) / 2) * pitch);
      this.dirs = this.xs.map(x => x <= 0 ? 1 : -1);      // the party looks to the middle of the wall
      // The gear comes at these divisions of the tutorial: cloak, off hand, weapon, head, the last touch.
      this.due = [1, 2, 3, 4, 5].map(j => Math.max(1, Math.ceil(j * s.segments / 6)));
      this.k = u * s.ratio;
      this.wall = this.paintWall();
      this.things = s.players.map((_, i) => this.paintThings(i));
      this.fig = canvas(Math.max(2, Math.ceil(FW * K * this.k)), Math.max(2, Math.ceil(FH * K * this.k)));
      this.blur = canvas(Math.max(2, Math.ceil(FW * K * this.k / SOFT)), Math.max(2, Math.ceil(FH * K * this.k / SOFT)));
      this.shade = canvas(Math.max(2, Math.ceil(s.width / 4)), Math.max(2, Math.ceil(s.height / 4)));
      this.flames = this.xs.map(x => ({x: x - 46 * K, y: WALL + 22 - 56 * K}));
      this.anchors = this.flames.map(f => this.px(f.x, f.y));
      this.nodes.forEach((node, i) => {
        const card = this.px(this.xs[i], LEDGE + 22), niche = this.px(this.xs[i], NICHE), size = 46 * K * u;
        this.put(node.card, card.x, card.y, (pitch - 14) * u);
        this.put(node.icon, niche.x, niche.y - size / 2, size);
      });
    }

    // ---- Painted once -------------------------------------------------------------------------------
    // The wall, the plinth and the floor as the candles see them; the dark is laid over every frame.
    paintWall() {
      const s = this.scene, u = s.unit, sheet = this.sheet(), ctx = sheet.ctx, rand = rng(1523), K = this.K;
      const X = s.width / 2 / u + 2, Y = s.height / 2 / u + 2;
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      ctx.fillStyle = '#33251a'; ctx.fillRect(-X, -Y, X * 2, Y + WALL);
      for (let y = WALL - 54; y > -Y - 54; y -= 54) {
        for (let x = -X - rand() * 110; x < X;) {
          const w = 96 + rand() * 78, tone = .8 + rand() * .36, stone = ctx.createLinearGradient(0, y, 0, y + 54);
          stone.addColorStop(0, rgb([134, 104, 72], tone)); stone.addColorStop(1, rgb([108, 82, 54], tone));
          ctx.fillStyle = stone; ctx.fillRect(x + 1.6, y + 1.6, w - 3.2, 50.8);
          ctx.fillStyle = 'rgba(255,232,190,.12)'; ctx.fillRect(x + 1.6, y + 1.6, w - 3.2, 1.6);
          ctx.fillStyle = 'rgba(0,0,0,.22)'; ctx.fillRect(x + 1.6, y + 50, w - 3.2, 2.4);
          for (let j = 0; j < 4; j++) {       // pits and chips
            ctx.fillStyle = rand() < .6 ? 'rgba(0,0,0,.1)' : 'rgba(255,232,190,.06)';
            ctx.beginPath(); ctx.ellipse(x + 6 + rand() * (w - 12), y + 6 + rand() * 42, 1 + rand() * 3, .8 + rand() * 1.8, rand() * 3, 0, TAU); ctx.fill();
          }
          if (rand() < .3) {                  // a worn patch
            const px = x + 14 + rand() * (w - 28), py = y + 12 + rand() * 30, patch = ctx.createRadialGradient(px, py, 1, px, py, 26);
            patch.addColorStop(0, rand() < .5 ? 'rgba(0,0,0,.12)' : 'rgba(255,226,180,.08)'); patch.addColorStop(1, 'rgba(0,0,0,0)');
            ctx.save(); ctx.beginPath(); ctx.rect(x + 1.6, y + 1.6, w - 3.2, 50.8); ctx.clip(); ctx.fillStyle = patch; ctx.fillRect(px - 26, py - 26, 52, 52); ctx.restore();
          }
          if (rand() < .2) {
            ctx.strokeStyle = 'rgba(0,0,0,.3)'; ctx.lineWidth = 1;
            const cx = x + 10 + rand() * (w - 20);
            ctx.beginPath(); ctx.moveTo(cx, y + 2); ctx.lineTo(cx + (rand() - .5) * 14, y + 20); ctx.lineTo(cx + (rand() - .5) * 18, y + 38); ctx.stroke();
          }
          x += w;
        }
      }
      // A string course above the niches.
      const course = ctx.createLinearGradient(0, COURSE, 0, COURSE + 24);
      course.addColorStop(0, '#a58460'); course.addColorStop(.3, '#8c6d4a'); course.addColorStop(1, '#5f4830');
      ctx.fillStyle = course; ctx.fillRect(-X, COURSE, X * 2, 24);
      ctx.fillStyle = 'rgba(255,232,190,.2)'; ctx.fillRect(-X, COURSE, X * 2, 1.6);
      const drop = ctx.createLinearGradient(0, COURSE + 24, 0, COURSE + 46);
      drop.addColorStop(0, 'rgba(0,0,0,.5)'); drop.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = drop; ctx.fillRect(-X, COURSE + 24, X * 2, 22);
      for (let x = -X - rand() * 200; x < X; x += 210 + rand() * 120) { ctx.fillStyle = 'rgba(0,0,0,.36)'; ctx.fillRect(x, COURSE, 1.6, 24); }
      // A round niche for the sign of every player.
      for (const x of this.xs) {
        const r = 34 * K, hole = ctx.createRadialGradient(x, NICHE - r * .3, r * .2, x, NICHE, r);
        hole.addColorStop(0, '#17100a'); hole.addColorStop(1, '#35281a');
        ctx.fillStyle = '#93744e'; ctx.beginPath(); ctx.arc(x, NICHE, r + 6.5 * K, 0, TAU); ctx.fill();
        ctx.strokeStyle = 'rgba(0,0,0,.4)'; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(x, NICHE, r + 6.5 * K, 0, TAU); ctx.stroke();
        ctx.fillStyle = hole; ctx.beginPath(); ctx.arc(x, NICHE, r, 0, TAU); ctx.fill();
        ctx.strokeStyle = 'rgba(0,0,0,.55)'; ctx.lineWidth = 2.6; ctx.beginPath(); ctx.arc(x, NICHE, r, Math.PI * 1.05, Math.PI * 1.95); ctx.stroke();
        ctx.strokeStyle = 'rgba(255,232,190,.28)'; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.arc(x, NICHE, r - 1, Math.PI * .1, Math.PI * .9); ctx.stroke();
      }
      // The plinth: its top, its face with the names, a moulding at its foot.
      const top = ctx.createLinearGradient(0, WALL, 0, LEDGE);
      top.addColorStop(0, '#6c5236'); top.addColorStop(.22, '#977a52'); top.addColorStop(1, '#b3946a');
      ctx.fillStyle = top; ctx.fillRect(-X, WALL, X * 2, LEDGE - WALL);
      ctx.fillStyle = 'rgba(0,0,0,.36)'; ctx.fillRect(-X, WALL, X * 2, 5);
      const face = ctx.createLinearGradient(0, LEDGE, 0, FRONT);
      face.addColorStop(0, '#7e6444'); face.addColorStop(.07, '#5f4a31'); face.addColorStop(1, '#3d2e1e');
      ctx.fillStyle = face; ctx.fillRect(-X, LEDGE, X * 2, FRONT - LEDGE);
      ctx.fillStyle = 'rgba(255,232,190,.22)'; ctx.fillRect(-X, LEDGE, X * 2, 1.8);
      for (let x = -X - rand() * 200; x < X;) {
        const w = 190 + rand() * 150;
        ctx.fillStyle = 'rgba(0,0,0,.36)'; ctx.fillRect(x, WALL + 5, 2, FRONT - WALL - 5);
        ctx.fillStyle = `rgba(${rand() < .5 ? '0,0,0' : '255,232,190'},${(.03 + rand() * .06).toFixed(3)})`; ctx.fillRect(x + 2, LEDGE + 2, w - 2, FRONT - LEDGE - 2);
        x += w;
      }
      const foot = ctx.createLinearGradient(0, FRONT - 16, 0, FRONT);
      foot.addColorStop(0, '#6a5338'); foot.addColorStop(.3, '#4c3a26'); foot.addColorStop(1, '#2c2015');
      ctx.fillStyle = foot; ctx.fillRect(-X, FRONT - 16, X * 2, 16);
      ctx.fillStyle = 'rgba(255,232,190,.16)'; ctx.fillRect(-X, FRONT - 16, X * 2, 1.4);
      ctx.fillStyle = 'rgba(0,0,0,.3)'; ctx.fillRect(-X, FRONT - 19, X * 2, 3);
      // The floor before the wall: flagstones that run to the one who looks.
      ctx.fillStyle = '#130e09'; ctx.fillRect(-X, FRONT, X * 2, Y - FRONT + 2);
      const far = FRONT - 400, deep = y => (y - far) / (FRONT - far);
      for (let y = FRONT, h = 24, row = 0; y < Y + 4; y += h, h *= 1.36, row++) {
        const s0 = deep(y), s1 = deep(y + h), fade = mix(1, .5, clamp01((y - FRONT) / (Y - FRONT)));
        for (let c = -9; c < 9; c++) {
          const x0 = (c + (row % 2) * .5) * 176, x1 = x0 + 176, tone = (.78 + rand() * .4) * fade;
          ctx.fillStyle = rgb([84, 64, 44], tone);
          poly(ctx, [x0 * s0 + 1.4, y + 1.2, x1 * s0 - 1.4, y + 1.2, x1 * s1 - 1.4, y + h - 1.2, x0 * s1 + 1.4, y + h - 1.2]);
          ctx.fillStyle = 'rgba(255,232,190,.07)';
          poly(ctx, [x0 * s0 + 1.4, y + 1.2, x1 * s0 - 1.4, y + 1.2, x1 * s0 - 1.4, y + 2.6, x0 * s0 + 1.4, y + 2.6]);
        }
      }
      const under = ctx.createLinearGradient(0, FRONT, 0, FRONT + 34);
      under.addColorStop(0, 'rgba(0,0,0,.8)'); under.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = under; ctx.fillRect(-X, FRONT, X * 2, 34);
      ctx.restore();
      return sheet;
    }

    // What stands on the plinth for player i: a candle of the player's colour in a brass saucer and a small figure.
    // Drawn around (0, 0) = the foot of the wall under the player's place, lit by the candle.
    paintThings(i) {
      const K = this.K, k = this.k, c = HUES[i % HUES.length], w = 190 * K, h = 150 * K;
      const sheet = canvas(Math.max(2, Math.ceil(w * k)), Math.max(2, Math.ceil(h * k))), ctx = sheet.getContext('2d');
      ctx.setTransform(k * K, 0, 0, k * K, w / 2 * k, 120 * K * k);
      // the candle
      const cx = -46, base = 22 / K;
      ctx.fillStyle = 'rgba(0,0,0,.4)'; ctx.beginPath(); ctx.ellipse(cx + 6, base + 3, 27, 7, 0, 0, TAU); ctx.fill();
      const brass = ctx.createLinearGradient(cx - 24, 0, cx + 24, 0);
      brass.addColorStop(0, '#6a4a16'); brass.addColorStop(.4, '#e0b85a'); brass.addColorStop(1, '#5a3c10');
      ctx.fillStyle = brass; ctx.beginPath(); ctx.ellipse(cx, base, 24, 7, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = '#4a3410'; ctx.beginPath(); ctx.ellipse(cx, base - 1.5, 17, 4.4, 0, 0, TAU); ctx.fill();
      const wax = ctx.createLinearGradient(cx - 9, 0, cx + 9, 0), pale = [255, 244, 222];
      wax.addColorStop(0, rgb(c, .62, pale, .3)); wax.addColorStop(.4, rgb(c, 1, pale, .46)); wax.addColorStop(1, rgb(c, .5, pale, .2));
      ctx.fillStyle = wax; ctx.fillRect(cx - 9, base - 50, 18, 49);
      ctx.beginPath(); ctx.ellipse(cx, base - 1, 9, 2.6, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = rgb(c, 1.1, pale, .62); ctx.beginPath(); ctx.ellipse(cx, base - 50, 9, 2.8, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = rgb(c, .9, pale, .4); ctx.beginPath(); ctx.moveTo(cx + 3, base - 49); ctx.quadraticCurveTo(cx + 12, base - 40, cx + 7, base - 28); ctx.quadraticCurveTo(cx + 4, base - 38, cx + 3, base - 49); ctx.fill();
      ctx.fillStyle = '#1d140b'; ctx.fillRect(cx - .9, base - 57, 1.8, 7);
      // the figure: a small painted pawn of the player's colour, lit from the candle's side
      const fx = 16, fb = 26 / K;
      ctx.fillStyle = 'rgba(0,0,0,.42)'; ctx.beginPath(); ctx.ellipse(fx + 8, fb + 2, 20, 6, 0, 0, TAU); ctx.fill();
      const paint = ctx.createLinearGradient(fx - 16, 0, fx + 16, 0);
      paint.addColorStop(0, rgb(c, 1.16)); paint.addColorStop(.5, rgb(c, .8)); paint.addColorStop(1, rgb(c, .36));
      ctx.fillStyle = paint;
      ctx.beginPath(); ctx.ellipse(fx, fb, 16, 5.4, 0, 0, TAU); ctx.fill();
      ctx.beginPath(); ctx.moveTo(fx - 16, fb); ctx.quadraticCurveTo(fx - 12, fb - 8, fx - 7, fb - 12); ctx.quadraticCurveTo(fx - 12, fb - 30, fx - 5, fb - 38); ctx.lineTo(fx + 5, fb - 38); ctx.quadraticCurveTo(fx + 12, fb - 30, fx + 7, fb - 12); ctx.quadraticCurveTo(fx + 12, fb - 8, fx + 16, fb); ctx.closePath(); ctx.fill();
      ctx.beginPath(); ctx.ellipse(fx, fb - 38, 8.6, 3, 0, 0, TAU); ctx.fill();
      ctx.beginPath(); ctx.arc(fx, fb - 48, 9.6, 0, TAU); ctx.fill();
      ctx.fillStyle = 'rgba(255,246,226,.5)'; ctx.beginPath(); ctx.ellipse(fx - 4, fb - 51, 2.6, 3.8, -.5, 0, TAU); ctx.fill();
      ctx.strokeStyle = 'rgba(255,246,226,.3)'; ctx.lineWidth = 1.4; ctx.beginPath(); ctx.moveTo(fx - 9.5, fb - 30); ctx.quadraticCurveTo(fx - 12, fb - 20, fx - 7.5, fb - 13); ctx.stroke();
      return sheet;
    }

    flame(ctx, x, y, size, sway, heat) {
      ctx.globalAlpha = 1; ctx.fillStyle = heat > 0 ? `rgb(255,${Math.round(mix(176, 110, heat))},${Math.round(mix(78, 50, heat))})` : 'rgb(255,176,78)';
      ctx.beginPath(); ctx.moveTo(x - size * .5, y); ctx.quadraticCurveTo(x - size * .66 + sway, y - size * .9, x + sway * 1.7, y - size * 2); ctx.quadraticCurveTo(x + size * .66 + sway, y - size * .9, x + size * .5, y); ctx.quadraticCurveTo(x, y + size * .34, x - size * .5, y); ctx.fill();
      ctx.fillStyle = 'rgb(255,240,186)';
      ctx.beginPath(); ctx.moveTo(x - size * .25, y); ctx.quadraticCurveTo(x - size * .3 + sway * .6, y - size * .55, x + sway, y - size * 1.2); ctx.quadraticCurveTo(x + size * .3 + sway * .6, y - size * .55, x + size * .25, y); ctx.fill();
    }

    paint(ctx, t) {
      const s = this.scene, u = s.unit, sp = this.sprites, reduced = s.reduced, n = s.players.length, N = s.segments, K = this.K, k = this.k;
      const left = this.leaving(), boost = left < 0 ? 0 : ease(left / 2200);
      const flick = j => reduced ? 0 : Math.sin(t / 89 + j * 2.3) * .5 + Math.sin(t / 227 + j * 1.1) * .5;
      const seen = s.players.map((_, i) => {
        const level = this.level(i), lit = this.lit(i), ready = this.readiness(i), share = level / N, f = flick(i);
        return {level, lit, ready, share, f, fight: this.mood(i, 'fight') * lit, loot: this.mood(i, 'loot') * lit, rest: this.mood(i, 'rest') * lit,
          power: lit * (.5 + .5 * share + .2 * ready + .4 * boost),
          grow: (.6 + .32 * share) * K * (1 + .045 * boost) * (1 + .012 * f + (reduced ? 0 : .01 * Math.sin(t / 2100 + i)))};
      });
      ctx.drawImage(this.wall.canvas, 0, 0, s.width, s.height);
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      // The shadows: each is drawn on a sheet of its own, sharp, and on a small one that blurs when stretched;
      // the two together give a dark heart with a soft edge.
      const fig = this.fig, blur = this.blur, kk = k * K;
      for (let i = 0; i < n; i++) {
        const w = seen[i], x = this.xs[i], dir = this.dirs[i];
        if (w.lit <= 0) continue;
        const gear = this.due.map(d => clamp01(w.level - d + 1)), jab = reduced ? 0 : w.fight * Math.pow(Math.max(0, Math.sin(t / 190 + i)), 3);
        for (const [sheet, scale] of [[fig, kk], [blur, kk / SOFT]]) {
          const fctx = sheet.getContext('2d');
          fctx.setTransform(1, 0, 0, 1, 0, 0); fctx.clearRect(0, 0, sheet.width, sheet.height);
          fctx.setTransform(scale, 0, 0, scale, FW / 2 * scale, (FH - FB) * scale);
          hero(fctx, i % 4, gear, Math.max(w.ready, boost * w.lit), jab);
        }
        const sway = reduced ? 0 : -(w.f * .016 + Math.sin(t / 1700 + i * 1.3) * .01), alpha = w.lit * (.8 + .14 * w.share);
        ctx.save();
        ctx.translate(x + 20 * K, WALL);
        ctx.transform(1, 0, sway, 1, 0, 0);
        ctx.scale(dir * w.grow / K, w.grow / K);
        ctx.globalAlpha = alpha * .74; ctx.drawImage(blur, -FW / 2 * K, -(FH - FB) * K, FW * K, FH * K);
        ctx.globalAlpha = alpha * .56; ctx.drawImage(fig, -FW / 2 * K, -(FH - FB) * K, FW * K, FH * K);
        ctx.restore();
      }
      ctx.restore();
      // The dark: everything the candles do not reach.
      const shade = this.shade, dctx = shade.getContext('2d'), q = shade.width / s.width;
      dctx.globalCompositeOperation = 'source-over'; dctx.globalAlpha = 1;
      dctx.fillStyle = 'rgba(5,3,4,.96)'; dctx.fillRect(0, 0, shade.width, shade.height);
      dctx.globalCompositeOperation = 'destination-out';
      const hole = (x, y, r, a) => { if (a <= 0 || r <= 0) return; const p = this.px(x, y); dctx.globalAlpha = Math.min(1, a); dctx.drawImage(sp.soft.white, (p.x - r * u) * q, (p.y - r * u) * q, r * 2 * u * q, r * 2 * u * q); };
      hole(0, -40, 1150, .08 + .3 * boost);
      for (let i = 0; i < n; i++) {
        const w = seen[i], f = this.flames[i], r = (250 + 190 * w.share + 40 * w.ready + 150 * boost) * K * (1 + .03 * w.f);
        hole(f.x + 30 * K, f.y - 60 * K, r, .86 * w.power);
        hole(f.x + 40 * K, f.y - 110 * K * (.5 + w.share), r * .62, .7 * w.power);
        hole(this.xs[i], LEDGE + 50, 190 * K, .5 * w.lit);
        hole(this.xs[i], NICHE, 70 * K, .5 * w.lit + .4 * w.ready);
        hole(this.xs[i], FRONT + 90, 230 * K, .3 * w.power);
      }
      ctx.globalAlpha = 1;
      ctx.drawImage(shade, 0, 0, s.width, s.height);
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      // The plinth: candles and figures, the flames.
      for (let i = 0; i < n; i++) {
        const w = seen[i], x = this.xs[i], f = this.flames[i], thing = this.things[i], dir = this.dirs[i];
        ctx.globalAlpha = .3 + .7 * w.lit;
        ctx.drawImage(thing, x - 95 * K, WALL - 120 * K, 190 * K, 150 * K);
        if (w.lit <= 0) continue;
        if (w.loot > 0) for (const c of this.coins) {       // coins at the foot of the figure
          const cx = x + (22 + c.x * 44) * K, cy = WALL + (18 + c.y * 12), tw = reduced ? .4 : Math.pow(Math.max(0, Math.sin(t / 700 + c.p + i)), 5);
          ctx.globalAlpha = w.loot; ctx.fillStyle = 'rgb(226,176,64)'; ctx.beginPath(); ctx.ellipse(cx, cy, 6.4 * K, 2.8 * K, 0, 0, TAU); ctx.fill();
          ctx.fillStyle = 'rgb(255,232,150)'; ctx.beginPath(); ctx.ellipse(cx - K, cy - .8 * K, 4 * K, 1.5 * K, 0, 0, TAU); ctx.fill();
          ctx.globalCompositeOperation = 'lighter';
          this.glow(sp.spikeGold, cx, cy - 2, 24 * tw * K, tw * w.loot);
          ctx.globalCompositeOperation = 'source-over';
        }
        const size = (6.4 + 5 * w.share + 2.4 * w.ready + 4 * boost - 2.2 * w.rest) * K * w.lit * (1 + .08 * w.f), heat = w.fight * (reduced ? .5 : .5 + .5 * Math.sin(t / 130 + i));
        ctx.globalCompositeOperation = 'lighter';
        this.glow(sp.soft.ember, f.x, f.y - size, 190 * K * (.6 + .4 * w.share) + 10 * w.f, .2 * w.power);
        this.glow(this.tint[i].soft, f.x + 30 * K, f.y - 80 * K, 250 * K, .1 * w.power);
        this.glow(sp.glow.warm, f.x, f.y - size * .8, size * 4.2, .8 * w.lit);
        this.flame(ctx, f.x, f.y, size, w.f * 1.4 * K + (reduced ? 0 : w.fight * Math.sin(t / 70 + i) * 1.6), heat);
        this.glow(sp.core, f.x + w.f * .6, f.y - size * .5, size * .36, w.lit);
        // moods: steel rings by the weapon, embers drift over a low fire
        if (w.fight > 0) {
          const clash = reduced ? 0 : Math.pow(Math.max(0, Math.sin(t / 190 + i)), 12), wx = x + 20 * K + dir * 96 * w.grow, wy = WALL - 200 * w.grow;
          this.glow(sp.soft.red, x, WALL - 120 * K, 230 * K, (.2 + .1 * heat) * w.fight);
          this.glow(sp.spike, wx, wy, 70 * clash * K, clash * w.fight);
          this.glow(sp.core, wx, wy, 4 * clash, clash * w.fight);
        }
        if (w.rest > 0) {
          this.glow(sp.soft.ember, f.x, f.y, 150 * K, (.3 + (reduced ? 0 : .08 * Math.sin(t / 1100 + i))) * w.rest);
          if (!reduced) for (let e = 0; e < 4; e++) {
            const qq = ((t / 3000 + e / 4 + i * .29) % 1 + 1) % 1;
            this.glow(sp.glow.warm, f.x + Math.sin(qq * 6 + e * 2.1) * 12, f.y - 8 - qq * 120, 3, Math.sin(Math.PI * qq) * .8 * w.rest);
          }
        }
        // the light that has just landed on the wick
        const since = this.landedFor(i);
        if (since >= 0 && since < 1500 && !reduced) {
          const fl = 1 - easeOut(since / 1500);
          this.glow(sp.glow.white, f.x, f.y - 6, 20 + 90 * fl, fl);
          this.glow(sp.spike, f.x, f.y - 6, 40 + 150 * fl, .8 * fl);
        }
        // ready: the campaign sign in the niche, in gold
        if (w.ready > 0) {
          const r = 34 * K, beat = 1 + (reduced ? 0 : .08 * Math.sin(t / 1500 + i)) + .3 * boost;
          this.glow(sp.glow.gold, x, NICHE, r * 2.5 * beat, .46 * w.ready);
          ctx.globalCompositeOperation = 'source-over';
          for (const run of this.signPaths(x, NICHE, r * 1.24)) this.line(run, r * .17, 'rgb(52,30,8)', .9 * w.ready);
          for (const run of this.signPaths(x, NICHE, r * 1.24)) this.line(run, r * .1, 'rgb(244,196,92)', w.ready);
          ctx.globalCompositeOperation = 'lighter';
          for (const run of this.signPaths(x, NICHE, r * 1.24)) this.line(run, r * .032, 'rgb(255,248,226)', .9 * w.ready);
          this.glow(sp.soft.gold, x, WALL - 150 * K, 280 * K, .1 * w.ready);
        }
        ctx.globalCompositeOperation = 'source-over';
      }
      // Dust in the candlelight.
      ctx.globalCompositeOperation = 'lighter';
      const alive = seen.reduce((sum, w) => sum + w.power, 0) / n;
      for (const m of this.motes) {
        const y = mix(WALL, -330, ((m.y + (reduced ? 0 : t / 1000 * m.v)) % 1 + 1) % 1), x = m.x + (reduced ? 0 : Math.sin(t / 2700 + m.p) * 20);
        this.glow(sp.glow.warm, x, y, m.s * 2.4, (reduced ? .12 : .08 + .1 * Math.sin(t / 1200 + m.p)) * Math.min(1, alive * 1.4));
      }
      ctx.restore();
    }
  }

  Scene.registerRoom('shadows', {name: 'Тени на стене', create: scene => new ShadowsRoom(scene)});
})();
