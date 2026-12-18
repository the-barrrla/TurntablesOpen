/* Room «Подъём к перевалу»: a mountainside at night, the party climbs to the pass. Every player has a camp at
   the foot — a tent of their colour and a fire — and a path of their own that winds up the rock; a pennant
   stands at every division of the tutorial. The light of the finale lights the camp fire, and a climber with
   a torch sets out: the walked part of the path glows, the pennants passed take the player's colour. The sign
   of what the player is doing floats over the climber. A fight strikes sparks, loot glitters by the path, a
   rest lights a small fire on the ledge. A ready player stands on the ridge with the torch raised, the
   campaign sign over the head; the more of the party is up there, the higher burns the beacon of the pass. */
(function () {
  'use strict';
  const Scene = window.RitualScene, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeOut, mix, rng} = kit;
  const RIDGE = -215, GROUND = 166, START = 177, TENT = 190, STEPS = 10;      // the ridge of the pass, the edge of the camp ground, the first step of the paths, the foot of the tents; points of a path between two pennants
  const groundAt = x => GROUND + 8 * Math.sin(x / 58) + 5 * Math.sin(x / 23 + 1) + 2.4 * Math.sin(x / 9 + 2);
  const rgb = (c, k = 1, to = [0, 0, 0], w = 0) => `rgb(${c.map((v, j) => Math.round(Math.max(0, Math.min(255, mix(v * k, to[j], w))))).join(',')})`;
  const poly = (ctx, pts) => { ctx.beginPath(); ctx.moveTo(pts[0], pts[1]); for (let j = 2; j < pts.length; j += 2) ctx.lineTo(pts[j], pts[j + 1]); ctx.closePath(); ctx.fill(); };
  const oval = (ctx, x, y, rx, ry, turn = 0) => { ctx.beginPath(); ctx.ellipse(x, y, rx, ry, turn, 0, TAU); ctx.fill(); };
  // A smooth line through the points, `steps` pieces between two of them.
  function smooth(pts, steps) {
    const out = [];
    for (let j = 0; j < pts.length - 1; j++) {
      const a = pts[Math.max(0, j - 1)], b = pts[j], c = pts[j + 1], d = pts[Math.min(pts.length - 1, j + 2)];
      for (let k = 0; k < steps; k++) {
        const t = k / steps, t2 = t * t, t3 = t2 * t;
        out.push({
          x: .5 * (2 * b.x + (c.x - a.x) * t + (2 * a.x - 5 * b.x + 4 * c.x - d.x) * t2 + (3 * b.x - a.x - 3 * c.x + d.x) * t3),
          y: .5 * (2 * b.y + (c.y - a.y) * t + (2 * a.y - 5 * b.y + 4 * c.y - d.y) * t2 + (3 * b.y - a.y - 3 * c.y + d.y) * t3)
        });
      }
    }
    out.push(pts[pts.length - 1]);
    return out;
  }

  class PassRoom extends kit.RoomBase {
    constructor(scene) {
      super(scene, 'pass');
      const rand = rng(9241 + scene.players.length);
      this.tint = scene.players.map((_, i) => ({glow: kit.glowSprite(HUES[i % HUES.length]), soft: kit.softSprite(HUES[i % HUES.length])}));
      this.stars = Array.from({length: 22}, () => ({x: (rand() * 2 - 1) * 790, y: -440 + rand() * 210, p: rand() * TAU, s: .7 + rand() * .9}));
      this.flakes = Array.from({length: 46}, () => ({x: rand(), y: rand(), v: .03 + rand() * .04, p: rand() * TAU, s: .6 + rand() * .9}));
      this.mists = Array.from({length: 4}, (_, j) => ({x: rand(), y: -150 + j * 78 + rand() * 30, w: 520 + rand() * 360, v: .004 + rand() * .004}));
    }

    // The skyline: a broad saddle between two shoulders, a spire with the beacon on it.
    ridgeAt(x) {
      const edge = Math.max(0, (Math.abs(x) - 590) / 220);
      return RIDGE + 9 * Math.sin(x / 97 + 1) + 5 * Math.sin(x / 41 + 2) - 175 * Math.pow(edge, 1.3) - 42 * Math.exp(-Math.pow((x - this.beaconX) / 26, 2));
    }

    arrange() {
      const s = this.scene, n = s.players.length, u = s.unit, N = s.segments;
      const pitch = this.pitch = Math.min(190, 1300 / n), K = this.K = Math.min(1, pitch / 170);
      this.xs = s.players.map((_, i) => (i - (n - 1) / 2) * pitch);
      this.beaconX = n % 2 ? pitch / 2 : 0;                 // the spire stands between two paths
      this.beacon = {x: this.beaconX, y: this.ridgeAt(this.beaconX) - 30};
      // The paths: a pennant at every division, the line winds between them.
      const sway = Math.min(44, pitch * .27);
      this.marks = this.xs.map(x => Array.from({length: N + 1}, (_, j) => {
        const f = j / N, top = this.ridgeAt(x) + 2;
        return {x: x + (j === 0 ? -2 * K : j === N ? 0 : (j % 2 ? -1 : 1) * sway * (1 - .3 * f)), y: mix(START, top, f)};
      }));
      this.paths = this.marks.map(marks => smooth(marks, STEPS));
      this.fires = this.xs.map(x => ({x: x - 26 * K, y: TENT - 5 * K}));
      this.back = this.paintBack();
      this.anchors = this.fires.map(f => this.px(f.x, f.y));
      this.badge = 24 * K * u;
      this.nodes.forEach((node, i) => {
        const card = this.px(this.xs[i], TENT + 14);
        this.put(node.card, card.x, card.y, (pitch - 12) * u);
        this.put(node.icon, 0, 0, this.badge);
        node.iconAt = '';
      });
    }

    // Where the climber stands at a level of the tutorial, and which way the path runs there.
    spot(i, level) {
      const path = this.paths[i], at = clamp01(level / this.scene.segments) * (path.length - 1), a = Math.min(path.length - 2, Math.floor(at)), f = at - a;
      return {x: mix(path[a].x, path[a + 1].x, f), y: mix(path[a].y, path[a + 1].y, f), dir: path[a + 1].x >= path[a].x ? 1 : -1, at};
    }

    // ---- Painted once -------------------------------------------------------------------------------
    paintBack() {
      const s = this.scene, u = s.unit, sheet = this.sheet(), ctx = sheet.ctx, rand = rng(7307), K = this.K, n = s.players.length, pitch = this.pitch;
      const X = s.width / 2 / u + 2, Y = s.height / 2 / u + 2;
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      // The sky, its stars, the moon.
      const sky = ctx.createLinearGradient(0, -Y, 0, RIDGE + 40);
      sky.addColorStop(0, '#070b1c'); sky.addColorStop(.6, '#111a3c'); sky.addColorStop(1, '#24346a');
      ctx.fillStyle = sky; ctx.fillRect(-X, -Y, X * 2, Y * 2);
      for (let j = 0; j < 190; j++) {
        const x = (rand() * 2 - 1) * X, y = -Y + rand() * (Y + RIDGE + 20), r = .4 + rand() * rand() * 1.5;
        ctx.fillStyle = `rgba(${rand() < .3 ? '255,236,214' : '214,226,255'},${(.3 + rand() * .6).toFixed(2)})`; oval(ctx, x, y, r, r);
      }
      const mx = -612, my = -346, halo = ctx.createRadialGradient(mx, my, 10, mx, my, 240);
      halo.addColorStop(0, 'rgba(170,190,255,.34)'); halo.addColorStop(.3, 'rgba(120,146,230,.12)'); halo.addColorStop(1, 'rgba(120,146,230,0)');
      ctx.fillStyle = halo; ctx.fillRect(mx - 240, my - 240, 480, 480);
      const moon = ctx.createRadialGradient(mx - 8, my - 8, 2, mx, my, 30);
      moon.addColorStop(0, '#ffffff'); moon.addColorStop(.7, '#e4eaff'); moon.addColorStop(1, '#b6c4f0');
      ctx.fillStyle = moon; oval(ctx, mx, my, 28, 28);
      ctx.fillStyle = 'rgba(120,138,196,.3)'; oval(ctx, mx + 8, my - 6, 6, 5); oval(ctx, mx - 9, my + 8, 4.4, 3.6); oval(ctx, mx + 4, my + 12, 3, 2.4); oval(ctx, mx - 12, my - 9, 2.6, 2.2);
      // The mountain under its skyline.
      const ridge = [];
      for (let x = -X - 8; x <= X + 8; x += 8) ridge.push({x, y: this.ridgeAt(x) + (rand() - .5) * 7});
      const rock = () => { ctx.beginPath(); ctx.moveTo(-X - 8, Y); ridge.forEach(p => ctx.lineTo(p.x, p.y)); ctx.lineTo(X + 8, Y); ctx.closePath(); };
      const stone = ctx.createLinearGradient(0, RIDGE - 170, 0, GROUND);
      stone.addColorStop(0, '#4c5a8c'); stone.addColorStop(.45, '#313c66'); stone.addColorStop(1, '#151b33');
      ctx.fillStyle = stone; rock(); ctx.fill();
      ctx.save();
      rock(); ctx.clip();
      // every path climbs a buttress of its own: lit by the moon on the left, dark on the right
      const edges = Array.from({length: n + 1}, (_, j) => {
        const x = (j - n / 2) * pitch, line = [];
        for (let y = this.ridgeAt(x) - 20, dx = 0; y < GROUND + 30; y += 22 + rand() * 26) { dx = dx * .62 + (rand() - .5) * 42; line.push({x: x + dx, y}); }
        return line;
      });
      for (let j = 0; j < n; j++) {
        const a = edges[j], b = edges[j + 1], x0 = (j - n / 2) * pitch, face = ctx.createLinearGradient(x0, 0, x0 + pitch, 0);
        face.addColorStop(0, 'rgba(150,172,236,.17)'); face.addColorStop(.4, 'rgba(150,172,236,.02)'); face.addColorStop(.62, 'rgba(4,6,20,.04)'); face.addColorStop(1, 'rgba(4,6,20,.32)');
        ctx.fillStyle = face; ctx.beginPath(); ctx.moveTo(a[0].x, a[0].y); a.forEach(p => ctx.lineTo(p.x, p.y)); [...b].reverse().forEach(p => ctx.lineTo(p.x, p.y)); ctx.closePath(); ctx.fill();
      }
      for (const line of edges) { this.line(line, 2.2, 'rgb(6,8,22)', .5, ctx); this.line(line.map(p => ({x: p.x + 2.4, y: p.y + 1})), 1.2, 'rgb(170,190,246)', .16, ctx); }
      for (let j = 0; j < n * 2; j++) {        // smaller ribs on every face
        const x = (Math.floor(j / 2) - n / 2 + (j % 2 ? .7 : .32) + (rand() - .5) * .1) * pitch, line = [];
        for (let y = this.ridgeAt(x) + 30 + rand() * 60, dx = 0, low = GROUND - rand() * 120; y < low; y += 20 + rand() * 24) { dx = dx * .6 + (rand() - .5) * 30; line.push({x: x + dx, y}); }
        if (line.length < 2) continue;
        this.line(line, 1.4, 'rgb(6,8,22)', .26, ctx); this.line(line.map(p => ({x: p.x - 2, y: p.y})), 1, 'rgb(170,190,246)', .1, ctx);
      }
      for (const side of [-1, 1]) {            // the shoulders beyond the paths
        const x0 = side * n / 2 * pitch, far = ctx.createLinearGradient(x0, 0, side * X, 0);
        far.addColorStop(0, 'rgba(4,6,20,0)'); far.addColorStop(1, side < 0 ? 'rgba(150,172,236,.12)' : 'rgba(4,6,20,.4)');
        ctx.fillStyle = far; ctx.fillRect(Math.min(x0, side * X), -Y, Math.abs(side * X - x0), Y * 2);
      }
      // beds of rock, cracks, scree
      for (let j = 0; j < 16; j++) {
        const y = RIDGE + 30 + rand() * (GROUND - RIDGE - 40), line = [];
        for (let x = -X + rand() * 200, len = 160 + rand() * 420, x1 = x + len; x < x1; x += 30) line.push({x, y: y + Math.sin(x / 70 + j) * 6 + (rand() - .5) * 5});
        this.line(line, 1 + rand(), 'rgb(8,10,26)', .2, ctx);
      }
      for (let j = 0; j < 230; j++) {
        const x = (rand() * 2 - 1) * X, y = this.ridgeAt(x) + 10 + rand() * (GROUND - RIDGE + 40), lean = (rand() - .35) * 1.2, len = 10 + rand() * 34;
        const line = [{x, y}, {x: x + lean * len * .5 + (rand() - .5) * 5, y: y + len * .5}, {x: x + lean * len, y: y + len}];
        this.line(line, .8 + rand() * .8, 'rgb(6,8,22)', .16 + rand() * .2, ctx);
        if (rand() < .5) this.line(line.map(p => ({x: p.x - 1.6, y: p.y})), .8, 'rgb(176,194,246)', .1, ctx);
      }
      for (let j = 0; j < 260; j++) {
        const x = (rand() * 2 - 1) * X, y = mix(RIDGE + 60, GROUND + 10, Math.sqrt(rand()));
        ctx.fillStyle = rand() < .5 ? 'rgba(170,188,240,.14)' : 'rgba(4,6,18,.26)'; oval(ctx, x, y, 1 + rand() * 2.6, .7 + rand() * 1.3, rand() * 3);
      }
      // snow: a cap along the skyline, patches lower on the ledges
      ctx.fillStyle = '#b4c2e8';
      ctx.beginPath(); ctx.moveTo(ridge[0].x, ridge[0].y);
      ridge.forEach(p => ctx.lineTo(p.x, p.y));
      for (let j = ridge.length - 1; j >= 0; j--) { const p = ridge[j], deep = 12 + 26 * Math.abs(Math.sin(p.x / 31 + 2)) * (.5 + rand() * .7) + Math.max(0, Math.abs(p.x) - 590) * .16; ctx.lineTo(p.x + (rand() - .5) * 6, p.y + deep); }
      ctx.closePath(); ctx.fill();
      for (let j = 0; j < 80; j++) {
        const x = (rand() * 2 - 1) * X, f = Math.pow(rand(), 2.2), y = this.ridgeAt(x) + 34 + f * (GROUND - RIDGE - 70), w = (8 + rand() * 30) * (1 - f * .6);
        ctx.fillStyle = `rgba(176,192,234,${(.7 - f * .5).toFixed(2)})`;
        ctx.beginPath(); ctx.moveTo(x - w, y); ctx.quadraticCurveTo(x - w * .3, y - 3 - rand() * 3, x + w, y - 1); ctx.quadraticCurveTo(x + w * .2, y + 3 + rand() * 4, x - w, y); ctx.fill();
      }
      // the foot of the wall: shade, fans of scree under the gullies
      const foot = ctx.createLinearGradient(0, GROUND - 110, 0, GROUND + 14);
      foot.addColorStop(0, 'rgba(5,7,20,0)'); foot.addColorStop(1, 'rgba(5,7,20,.56)');
      ctx.fillStyle = foot; ctx.fillRect(-X, GROUND - 110, X * 2, 130);
      for (const line of edges) {
        const tip = line[line.length - 1], cx = tip.x + (rand() - .5) * 20, top = GROUND - 56 - rand() * 46, l = 46 + rand() * 34, r = 46 + rand() * 34;
        const fan = ctx.createLinearGradient(0, top, 0, GROUND + 14);
        fan.addColorStop(0, 'rgba(78,92,142,0)'); fan.addColorStop(.36, 'rgba(78,92,142,.34)'); fan.addColorStop(1, 'rgba(34,42,78,.74)');
        ctx.fillStyle = fan; ctx.beginPath(); ctx.moveTo(cx, top); ctx.quadraticCurveTo(cx - l * .3, GROUND - 20, cx - l, GROUND + 16); ctx.lineTo(cx + r, GROUND + 16); ctx.quadraticCurveTo(cx + r * .3, GROUND - 20, cx, top); ctx.fill();
        for (let e = 0; e < 26; e++) { const f = Math.sqrt(rand()), y = mix(top + 10, GROUND + 10, f), x = cx + (rand() * 2 - 1) * mix(4, Math.min(l, r), f) * .8; ctx.fillStyle = rand() < .5 ? 'rgba(176,192,240,.3)' : 'rgba(6,8,22,.4)'; oval(ctx, x, y, 1 + rand() * 2.4, .8 + rand() * 1.4, rand() * 3); }
      }
      const dusk = ctx.createLinearGradient(-X, 0, X, 0);           // the snow in the shade is blue
      dusk.addColorStop(0, 'rgba(20,28,70,0)'); dusk.addColorStop(1, 'rgba(20,28,70,.34)');
      ctx.fillStyle = dusk; ctx.fillRect(-X, -Y, X * 2, Y * 2);
      ctx.restore();
      this.line(ridge, 1.5, 'rgb(214,226,255)', .5, ctx);
      // The beacon on its spire.
      const b = this.beacon;
      ctx.save();
      ctx.translate(b.x, b.y); ctx.scale(1.36, 1.36);
      ctx.fillStyle = '#1a2038'; poly(ctx, [-12, 26, 12, 26, 9, 2, -9, 2]);
      ctx.fillStyle = 'rgba(170,190,246,.22)'; poly(ctx, [-12, 26, -6, 26, -5, 2, -9, 2]);
      ctx.strokeStyle = 'rgba(4,6,18,.5)'; ctx.lineWidth = 1;
      for (const dy of [10, 18]) { ctx.beginPath(); ctx.moveTo(-11, dy); ctx.lineTo(11, dy); ctx.stroke(); }
      ctx.fillStyle = '#05070f'; poly(ctx, [-2.4, 26, 2.4, 26, 2.4, 17, 0, 14.6, -2.4, 17]);
      ctx.fillStyle = '#0e1326'; poly(ctx, [-15, -6, 15, -6, 10, 3, -10, 3]);
      ctx.fillStyle = 'rgba(170,190,246,.3)'; ctx.fillRect(-15, -6, 30, 1.4);
      ctx.strokeStyle = '#2c1c10'; ctx.lineWidth = 2.6; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(-9, -7); ctx.lineTo(5, -14); ctx.moveTo(9, -7); ctx.lineTo(-5, -14); ctx.moveTo(0, -7); ctx.lineTo(0, -17); ctx.stroke();
      ctx.restore();
      // The paths with their ledges and pennants; nobody has walked them yet.
      this.paths.forEach((path, i) => {
        ctx.save();
        if (ctx.setLineDash) ctx.setLineDash([3.2, 5.4]);
        this.line(path, 1.7, 'rgb(190,204,246)', .46, ctx);
        ctx.restore();
        this.marks[i].forEach((m, j) => {
          if (!j) return;
          ctx.fillStyle = 'rgba(4,6,18,.5)'; oval(ctx, m.x + 1, m.y + 3, 12 * K, 3.4 * K);
          ctx.fillStyle = '#56628e'; oval(ctx, m.x, m.y + 1.4, 10.5 * K, 2.8 * K);
          ctx.fillStyle = 'rgba(200,214,250,.5)'; oval(ctx, m.x - 2, m.y + .6, 6 * K, 1.2 * K);
          this.pennant(ctx, m.x, m.y, j === this.marks[i].length - 1, 'rgb(98,110,150)', 1);
        });
      });
      // The camp ground and the camps.
      const ground = ctx.createLinearGradient(0, GROUND, 0, Y);
      ground.addColorStop(0, '#18203a'); ground.addColorStop(.3, '#0e1428'); ground.addColorStop(1, '#060914');
      ctx.fillStyle = ground; ctx.beginPath(); ctx.moveTo(-X, Y);
      for (let x = -X; x <= X + 6; x += 6) ctx.lineTo(x, groundAt(x));
      ctx.lineTo(X, Y); ctx.closePath(); ctx.fill();
      for (let j = 0; j < 120; j++) { const x = (rand() * 2 - 1) * X, y = GROUND + 8 + rand() * 90; ctx.fillStyle = rand() < .5 ? 'rgba(150,170,230,.1)' : 'rgba(0,0,0,.3)'; oval(ctx, x, y, 2 + rand() * 7, 1 + rand() * 2); }
      for (let j = 0; j < 22; j++) {                      // boulders along the foot of the wall
        const x = (rand() * 2 - 1) * X, w = 5 + rand() * 11, h = w * (.7 + rand() * .5), y = groundAt(x) + 3 + rand() * 8, lean = (rand() - .5) * w * .6;
        ctx.fillStyle = '#1a2140'; poly(ctx, [x - w, y, x - w * .7, y - h * .7, x - w * .1 + lean, y - h, x + w * .6 + lean, y - h * .8, x + w, y]);
        ctx.fillStyle = 'rgba(160,178,232,.2)'; poly(ctx, [x - w, y, x - w * .7, y - h * .7, x - w * .1 + lean, y - h, x - w * .2, y - h * .3]);
      }
      this.xs.forEach((x, i) => this.paintCamp(ctx, x, i));
      // Firs before the camps, the dark of the valley.
      for (let j = 0; j < 64; j++) {
        const x = -X + (j + rand() * .8) * (X * 2 / 62), h = 60 + rand() * 90 + 50 * Math.pow(Math.abs(x) / X, 2), foot = Y + 6 - rand() * 14, w = h * (.2 + rand() * .06);
        ctx.fillStyle = j % 3 ? '#05070f' : '#080c18';
        ctx.fillRect(x - 1.6, foot - h * .2, 3.2, h * .2);
        for (let t = 0; t < 5; t++) { const top = foot - h + t * h * .17, low = top + h * .34, half = w * (.34 + t * .17); poly(ctx, [x, top, x + half, low, x - half, low]); }
      }
      const valley = ctx.createLinearGradient(0, TENT + 70, 0, Y);
      valley.addColorStop(0, 'rgba(4,6,14,0)'); valley.addColorStop(1, 'rgba(4,6,14,.7)');
      ctx.fillStyle = valley; ctx.fillRect(-X, TENT + 70, X * 2, Y - TENT - 70);
      ctx.restore();
      return sheet;
    }

    // A pole with a pennant; the one on the ridge is taller.
    pennant(ctx, x, y, tall, color, alpha) {
      const K = this.K, h = (tall ? 22 : 15) * K;
      ctx.globalAlpha = alpha;
      ctx.strokeStyle = 'rgb(18,22,40)'; ctx.lineWidth = 1.5 * K; ctx.lineCap = 'round'; ctx.beginPath(); ctx.moveTo(x, y + 1); ctx.lineTo(x, y - h); ctx.stroke();
      ctx.fillStyle = color; poly(ctx, [x + .6, y - h, x + 10 * K, y - h + 3.2 * K, x + .6, y - h + 6.6 * K]);
      ctx.globalAlpha = 1;
    }

    // The camp of player i: a tent of the player's colour, stones and logs of a fire that is not lit yet.
    paintCamp(ctx, x, i) {
      const K = this.K, c = HUES[i % HUES.length], night = [16, 22, 44];
      ctx.save();
      ctx.translate(x + 8 * K, TENT); ctx.scale(K, K);
      ctx.fillStyle = 'rgba(0,0,0,.45)'; oval(ctx, 28, 2, 38, 5.4);
      ctx.fillStyle = rgb(c, .3, night, .4); poly(ctx, [24, -44, 58, 0, 40, 0]);
      ctx.fillStyle = rgb(c, .56, night, .24); poly(ctx, [24, -44, 40, 0, -6, 0]);
      ctx.fillStyle = '#060913'; poly(ctx, [22, -27, 29, 0, 10, 0]);
      ctx.strokeStyle = 'rgba(0,0,0,.5)'; ctx.lineWidth = 1.1; ctx.beginPath(); ctx.moveTo(24, -44); ctx.lineTo(40, 0); ctx.stroke();
      ctx.strokeStyle = rgb(c, .8, [255, 255, 255], .2); ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(23.4, -43); ctx.lineTo(-5, -.6); ctx.stroke();
      ctx.strokeStyle = '#1c1610'; ctx.lineWidth = 1.7; ctx.lineCap = 'round'; ctx.beginPath(); ctx.moveTo(20, -51); ctx.lineTo(27, -40); ctx.moveTo(28, -51); ctx.lineTo(21, -40); ctx.stroke();
      ctx.strokeStyle = 'rgba(180,196,240,.3)'; ctx.lineWidth = .8; ctx.beginPath(); ctx.moveTo(-6, 0); ctx.lineTo(-14, 3); ctx.moveTo(58, 0); ctx.lineTo(66, 3); ctx.stroke();
      ctx.translate(-14, 0);
      for (const [dx, dy, r] of [[-31, 0, 4], [-9, 1, 3.6], [-26, 3, 3.4], [-14, 4, 3.8], [-20, 5, 3.2]]) { ctx.fillStyle = '#3a4266'; oval(ctx, dx, dy, r, r * .7); ctx.fillStyle = 'rgba(190,204,246,.3)'; oval(ctx, dx - 1, dy - .8, r * .5, r * .3); }
      ctx.strokeStyle = '#2c1c10'; ctx.lineWidth = 3.4; ctx.beginPath(); ctx.moveTo(-28, -1); ctx.lineTo(-12, -6); ctx.moveTo(-28, -6); ctx.lineTo(-12, -1); ctx.stroke();
      ctx.restore();
    }

    // ---- Every frame --------------------------------------------------------------------------------
    flame(ctx, x, y, size, sway, gold) {
      ctx.globalAlpha = 1; ctx.fillStyle = gold > 0 ? `rgb(255,${Math.round(mix(170, 200, gold))},${Math.round(mix(74, 96, gold))})` : 'rgb(255,170,74)';
      ctx.beginPath(); ctx.moveTo(x - size * .5, y); ctx.quadraticCurveTo(x - size * .66 + sway, y - size * .9, x + sway * 1.7, y - size * 2); ctx.quadraticCurveTo(x + size * .66 + sway, y - size * .9, x + size * .5, y); ctx.quadraticCurveTo(x, y + size * .34, x - size * .5, y); ctx.fill();
      ctx.fillStyle = 'rgb(255,240,186)';
      ctx.beginPath(); ctx.moveTo(x - size * .25, y); ctx.quadraticCurveTo(x - size * .3 + sway * .6, y - size * .55, x + sway, y - size * 1.2); ctx.quadraticCurveTo(x + size * .3 + sway * .6, y - size * .55, x + size * .25, y); ctx.fill();
    }

    // The climber: a small figure in a cloak of the player's colour with a pack; returns where the torch burns.
    climber(ctx, x, y, dir, c, stride, raise, alpha) {
      const K = this.K;
      ctx.save();
      ctx.translate(x, y); ctx.scale(dir * K, K); ctx.globalAlpha = alpha;
      ctx.strokeStyle = '#0c1020'; ctx.lineWidth = 3.4; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(-1.6, -13); ctx.lineTo(-2 - stride * 4.4, 0); ctx.moveTo(1.6, -13); ctx.lineTo(2 + stride * 4.4, 0); ctx.stroke();
      ctx.fillStyle = '#4a3826'; ctx.fillRect(-11.4, -28, 6.4, 13);                          // the pack
      ctx.fillStyle = '#6a5236'; ctx.fillRect(-11.4, -30.4, 6.4, 3);
      ctx.fillStyle = rgb(c, .82); ctx.beginPath(); ctx.moveTo(-6, -30); ctx.quadraticCurveTo(-8.4, -18, -7.4, -11); ctx.lineTo(6.4, -11); ctx.quadraticCurveTo(6.6, -22, 4.4, -30); ctx.closePath(); ctx.fill();
      ctx.fillStyle = rgb(c, .44); ctx.beginPath(); ctx.moveTo(-6, -30); ctx.quadraticCurveTo(-8.4, -18, -7.4, -11); ctx.lineTo(-2, -11); ctx.quadraticCurveTo(-2.6, -22, -1.6, -30); ctx.closePath(); ctx.fill();
      ctx.fillStyle = '#e8cba6'; oval(ctx, .6, -34.4, 4.4, 4.6);
      ctx.fillStyle = rgb(c, .6); ctx.beginPath(); ctx.arc(-.2, -35, 5.2, Math.PI * .86, Math.PI * 1.94); ctx.quadraticCurveTo(-1, -37, -5, -31.6); ctx.closePath(); ctx.fill();     // the hood
      const hx = mix(9.6, 6.4, raise), hy = mix(-27, -41, raise);
      ctx.strokeStyle = rgb(c, .7); ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(3, -27); ctx.lineTo(hx, hy); ctx.stroke();
      ctx.strokeStyle = '#3a2a1a'; ctx.lineWidth = 1.8; ctx.beginPath(); ctx.moveTo(hx, hy + 2); ctx.lineTo(hx + 1.6, hy - 10); ctx.stroke();
      ctx.restore();
      return {x: x + dir * (hx + 1.6) * K, y: y + (hy - 11) * K};
    }

    paint(ctx, t) {
      const s = this.scene, u = s.unit, sp = this.sprites, reduced = s.reduced, n = s.players.length, N = s.segments, K = this.K;
      const X = s.width / 2 / u, left = this.leaving(), boost = left < 0 ? 0 : ease(left / 2200);
      const flick = j => reduced ? 0 : Math.sin(t / 89 + j * 2.3) * .5 + Math.sin(t / 227 + j * 1.1) * .5;
      const seen = s.players.map((_, i) => {
        const lit = this.lit(i), ready = this.readiness(i), level = this.level(i);
        return {lit, ready, level, f: flick(i), fight: this.mood(i, 'fight') * lit, loot: this.mood(i, 'loot') * lit, rest: this.mood(i, 'rest') * lit};
      });
      const up = seen.reduce((sum, w) => sum + w.ready, 0) / n;          // the share of the party that stands on the ridge
      ctx.drawImage(this.back.canvas, 0, 0, s.width, s.height);
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      ctx.globalCompositeOperation = 'lighter';
      for (const star of this.stars) this.glow(sp.glow.white, star.x, star.y, 3.4 * star.s, reduced ? .4 : .2 + .5 * Math.pow(.5 + .5 * Math.sin(t / 900 + star.p), 2));
      // The beacon of the pass: embers while the party climbs, a blaze when all are up.
      const b = this.beacon, fire = Math.max(up * .7, boost), bf = flick(9);
      if (fire > 0) {
        const size = (5 + 7 * fire + 3 * boost) * (1 + .1 * bf);
        this.glow(sp.soft.ember, b.x, b.y - 14, 120 + 240 * fire + 160 * boost, .2 + .22 * fire);
        this.glow(sp.glow.warm, b.x, b.y - 11 - size * .8, size * 3.2, .6 * Math.min(1, fire * 2));
        this.flame(ctx, b.x, b.y - 11, size, bf * 2.4, boost);
        ctx.globalCompositeOperation = 'lighter';
        this.glow(sp.core, b.x + bf, b.y - 11 - size * .5, size * .34, Math.min(1, fire * 2));
        if (boost > 0) {
          this.glow(sp.soft.gold, b.x, b.y, 520, .2 * boost);
          this.glow(sp.soft.gold, 0, RIDGE + 60, 1000, .07 * boost);
        }
        if (!reduced) for (let e = 0; e < 7; e++) {
          const q = ((t / 2100 + e / 7) % 1 + 1) % 1;
          this.glow(sp.glow.warm, b.x + Math.sin(q * 8 + e * 2.3) * (8 + 20 * q), b.y - 16 - q * (60 + 80 * fire), 2.6, Math.sin(Math.PI * q) * .9 * Math.min(1, fire * 1.6));
        }
      }
      ctx.globalCompositeOperation = 'source-over';
      const order = s.players.map((_, i) => i);
      for (const i of order) {
        const w = seen[i], x = this.xs[i], c = HUES[i % HUES.length], f = this.fires[i], path = this.paths[i], marks = this.marks[i], node = this.nodes[i];
        if (w.lit <= 0) { if (node.iconAt !== 'off') { node.icon.style.transform = 'translate(-999px, -999px)'; node.iconAt = 'off'; } continue; }
        // the camp fire, its light on the tent and the ground
        const camp = (6.4 + 1.4 * w.ready + 2 * boost) * K * w.lit * (1 + .09 * w.f);
        ctx.globalCompositeOperation = 'lighter';
        this.glow(sp.soft.ember, f.x, f.y - 6, 118 * K + 8 * w.f, .34 * w.lit);
        this.glow(this.tint[i].soft, x + 32 * K, TENT - 20 * K, 54 * K, .3 * w.lit);
        this.glow(sp.glow.warm, f.x, f.y - camp * .8, camp * 4, .8 * w.lit);
        this.flame(ctx, f.x, f.y, camp, w.f * 1.3 * K, 0);
        ctx.globalCompositeOperation = 'lighter';
        this.glow(sp.core, f.x + w.f * .5, f.y - camp * .5, camp * .34, w.lit);
        // the walked part of the path, the pennants passed
        const here = this.spot(i, w.level), reach = Math.floor(here.at), walked = path.slice(0, reach + 1);
        walked.push({x: here.x, y: here.y});
        if (walked.length > 1) {
          this.line(walked, 6.4 * K, 'rgb(255,176,84)', .16 * w.lit);
          ctx.globalCompositeOperation = 'source-over';
          this.line(walked, 2.3 * K, 'rgb(255,214,140)', .86 * w.lit);
        }
        ctx.globalCompositeOperation = 'source-over';
        for (let j = 1; j <= N; j++) {
          const on = clamp01(w.level - j + 1) * w.lit;
          if (on <= 0) break;
          this.pennant(ctx, marks[j].x, marks[j].y, j === N, rgb(c, 1.05), on);
          ctx.globalCompositeOperation = 'lighter';
          this.glow(this.tint[i].glow, marks[j].x + 4 * K, marks[j].y - 12 * K, 11 * K, .5 * on);
          ctx.globalCompositeOperation = 'source-over';
        }
        // the climber and the torch
        const moving = Math.abs(w.level - Math.round(w.level)) > .004, stride = moving && !reduced ? Math.sin(w.level * Math.PI * 6) : .25;
        const raise = Math.max(w.ready, boost), dir = raise > .5 ? 1 : here.dir, bob = moving && !reduced ? -Math.abs(Math.sin(w.level * Math.PI * 6)) * 1.6 * K : 0;
        const torch = this.climber(ctx, here.x, here.y + bob, dir, c, stride, raise, w.lit), tf = flick(i + 3);
        const size = (3.6 + 1.6 * raise + 1.2 * boost) * K * w.lit * (1 + .1 * tf);
        ctx.globalCompositeOperation = 'lighter';
        this.glow(sp.soft.ember, torch.x, torch.y, (74 + 30 * raise) * K + 6 * tf, (.34 + .14 * raise) * w.lit);
        this.glow(this.tint[i].soft, here.x, here.y - 18 * K, 46 * K, .16 * w.lit);
        this.glow(raise > 0 ? sp.glow.gold : sp.glow.warm, torch.x, torch.y - size * .8, size * 4.4, .85 * w.lit);
        this.flame(ctx, torch.x, torch.y, size, tf * K, raise);
        ctx.globalCompositeOperation = 'lighter';
        this.glow(sp.core, torch.x, torch.y - size * .5, size * .36, w.lit);
        // moods beside the climber: steel, gold, a small fire
        if (w.fight > 0) {
          const clash = reduced ? 0 : Math.pow(Math.max(0, Math.sin(t / 190 + i)), 12);
          this.glow(sp.soft.red, here.x, here.y - 16 * K, 70 * K, (.3 + (reduced ? 0 : .16 * Math.sin(t / 140 + i))) * w.fight);
          this.glow(sp.spike, here.x + dir * 15 * K, here.y - 20 * K, 44 * clash * K, clash * w.fight);
          this.glow(sp.core, here.x + dir * 15 * K, here.y - 20 * K, 3.4 * clash, clash * w.fight);
          if (!reduced) for (let e = 0; e < 3; e++) {
            const q = ((t / 520 + e / 3 + i * .3) % 1 + 1) % 1;
            this.glow(sp.glow.red, here.x + dir * (15 + q * 16 * Math.cos(e * 2.1)) * K, here.y - (20 + q * 14 * Math.sin(e * 2.1 + 1)) * K, 2, (1 - q) * .8 * w.fight);
          }
        }
        if (w.loot > 0) {
          ctx.globalCompositeOperation = 'source-over';
          ctx.globalAlpha = w.loot;
          const lx = here.x - dir * 17 * K, ly = here.y - 1;
          ctx.fillStyle = '#3c2a16'; ctx.fillRect(lx - 7 * K, ly - 8 * K, 14 * K, 8 * K);          // a small chest, its lid thrown back
          ctx.fillStyle = '#6a4a22'; poly(ctx, [lx - 7 * K, ly - 8 * K, lx + 7 * K, ly - 8 * K, lx + 5 * K, ly - 14 * K, lx - 9 * K, ly - 13 * K]);
          ctx.fillStyle = '#e6b848'; oval(ctx, lx, ly - 8.4 * K, 5.6 * K, 2 * K);
          ctx.fillStyle = '#d0a850'; ctx.fillRect(lx - 1 * K, ly - 8 * K, 2 * K, 8 * K);
          ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'lighter';
          for (let e = 0; e < 3; e++) {
            const tw = reduced ? (e ? 0 : .5) : Math.pow(Math.max(0, Math.sin(t / 620 + e * 2.1 + i)), 6);
            this.glow(sp.spikeGold, lx + (e - 1) * 6 * K, ly - (10 + e * 3) * K, 22 * tw * K, tw * w.loot);
          }
          this.glow(sp.soft.gold, lx, ly - 8 * K, 34 * K, .3 * w.loot);
        }
        if (w.rest > 0) {
          const rx = here.x - dir * 18 * K, ry = here.y - 1, rf = flick(i + 6), rs = 3.4 * K * w.rest * (1 + .1 * rf);
          this.glow(sp.soft.ember, rx, ry - 4, 52 * K, .4 * w.rest);
          this.glow(sp.glow.warm, rx, ry - rs, rs * 4, .8 * w.rest);
          this.flame(ctx, rx, ry, rs, rf * K, 0);
          ctx.globalCompositeOperation = 'lighter';
          if (!reduced) for (let e = 0; e < 3; e++) {
            const q = ((t / 2600 + e / 3 + i * .29) % 1 + 1) % 1;
            this.glow(sp.glow.warm, rx + Math.sin(q * 6 + e * 2.1) * 7, ry - 6 - q * 46, 2, Math.sin(Math.PI * q) * .8 * w.rest);
          }
        }
        // the light that has just landed on the camp fire
        const since = this.landedFor(i);
        if (since >= 0 && since < 1500 && !reduced) {
          const fl = 1 - easeOut(since / 1500);
          this.glow(sp.glow.white, f.x, f.y - 6, 20 + 90 * fl, fl);
          this.glow(sp.spike, f.x, f.y - 6, 40 + 150 * fl, .8 * fl);
        }
        // the sign of what the player is doing floats over the climber; a ready one carries the campaign sign
        const bx = here.x, by = here.y + bob - 66 * K, r = 17 * K, show = (1 - w.ready) * w.lit;
        ctx.globalCompositeOperation = 'source-over';
        if (show > 0) {
          ctx.globalAlpha = show * .92; ctx.fillStyle = 'rgb(10,13,30)';
          oval(ctx, bx, by, r, r); poly(ctx, [bx - 5 * K, by + r - 2 * K, bx + 5 * K, by + r - 2 * K, bx, by + r + 6 * K]);
          ctx.globalAlpha = show; ctx.strokeStyle = 'rgb(214,176,98)'; ctx.lineWidth = 1.3 * K; ctx.beginPath(); ctx.arc(bx, by, r - 1.4 * K, 0, TAU); ctx.stroke();
          ctx.globalAlpha = 1;
        }
        const at = this.px(bx, by), key = `${Math.round(at.x * 2) / 2},${Math.round((at.y - this.badge / 2) * 2) / 2}`;
        if (node.iconAt !== key) { node.icon.style.transform = `translate(${key.replace(',', 'px, ')}px)`; node.iconAt = key; }
        if (w.ready > 0) {
          const sy = here.y - 78 * K, sr = 19 * K, beat = 1 + (reduced ? 0 : .08 * Math.sin(t / 1500 + i)) + .3 * boost;
          ctx.globalCompositeOperation = 'lighter';
          this.glow(sp.glow.gold, here.x, sy, sr * 2.4 * beat, .5 * w.ready);
          ctx.globalCompositeOperation = 'source-over';
          for (const run of this.signPaths(here.x, sy, sr * 1.9)) this.line(run, sr * .24, 'rgb(20,14,10)', .8 * w.ready);
          for (const run of this.signPaths(here.x, sy, sr * 1.9)) this.line(run, sr * .14, 'rgb(246,200,98)', w.ready);
          ctx.globalCompositeOperation = 'lighter';
          for (const run of this.signPaths(here.x, sy, sr * 1.9)) this.line(run, sr * .05, 'rgb(255,248,226)', .9 * w.ready);
          if (!reduced) this.glow(sp.spikeGold, torch.x, torch.y - size, 34 * K * beat, .5 * w.ready);
        }
        ctx.globalCompositeOperation = 'source-over';
      }
      // Mist on the slope, snow in the wind near the ridge.
      ctx.globalCompositeOperation = 'lighter';
      for (const m of this.mists) {
        const x = ((m.x + (reduced ? 0 : t / 1000 * m.v)) % 1) * (X * 2 + m.w) - X - m.w / 2;
        ctx.globalAlpha = .055; ctx.drawImage(sp.soft.blue, x - m.w / 2, m.y - 34, m.w, 68);
      }
      ctx.globalAlpha = 1;
      for (const fl of this.flakes) {
        const q = ((fl.y + (reduced ? 0 : t / 1000 * fl.v)) % 1 + 1) % 1, x = ((fl.x + q * .12) % 1) * X * 2 - X + (reduced ? 0 : Math.sin(t / 1300 + fl.p) * 14), y = -450 + q * 330;
        this.glow(sp.glow.white, x, y, 1.9 * fl.s, .5 * Math.sin(Math.PI * q));
      }
      ctx.restore();
    }
  }

  Scene.registerRoom('pass', {name: 'Подъём к перевалу', create: scene => new PassRoom(scene)});
})();
