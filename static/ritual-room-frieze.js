/* Room «Вышитый фриз»: an embroiderer's workshop at night, a tall frame with dark cloth laced into it. The
   cloth is a frieze of registers, one for every player: the seal with the sign of what the player is doing
   and the name at its head, then a field for every division of the tutorial with the sign of the deeds of
   that part drawn in chalk, and a medallion with the campaign sign at the end. The light of the finale wakes
   a register, and a needle with thread of the player's colour sets to work: a finished division is a field of
   satin stitch in that colour with its sign in ivory. A fight makes the needle stab and strikes sparks, loot
   glitters on the cloth, at a rest the needle is left stuck in it. A ready player's medallion is filled and
   the campaign sign in it is sewn in gold. */
(function () {
  'use strict';
  const Scene = window.RitualScene, kit = Scene.kit;
  const {TAU, HUES, STEP_SVG, clamp01, ease, easeOut, mix, rng, canvas} = kit;
  const CW = 1340, MID = -20, ROOM = 536, FLOOR = 404;      // the width of the cloth, its middle, the height its registers may take; where the floor begins
  const DESIGN = ['hero', 'fight', 'loot', 'journal', 'star', 'world', 'dice', 'heart'];      // the signs of the fields when the host sends none
  const IVORY = [244, 234, 208], CHALK = [232, 216, 184], MOODS = {fight: [255, 150, 130], loot: [246, 206, 110], rest: [255, 180, 110]};
  const rgb = (c, k = 1, to = [0, 0, 0], w = 0) => `rgb(${c.map((v, j) => Math.round(Math.max(0, Math.min(255, mix(v * k, to[j], w))))).join(',')})`;
  const poly = (ctx, pts) => { ctx.beginPath(); ctx.moveTo(pts[0], pts[1]); for (let j = 2; j < pts.length; j += 2) ctx.lineTo(pts[j], pts[j + 1]); ctx.closePath(); ctx.fill(); };
  const oval = (ctx, x, y, rx, ry = rx, turn = 0) => { ctx.beginPath(); ctx.ellipse(x, y, rx, ry, turn, 0, TAU); ctx.fill(); };
  const ring = (x, y, r) => Array.from({length: 49}, (_, k) => ({x: x + Math.cos(k / 48 * TAU) * r, y: y + Math.sin(k / 48 * TAU) * r}));

  // The signs of the deeds as strokes a needle can follow: M, L, C, Q, Z of a path and O for a circle.
  const SIGNS = {};
  for (const [name, svg] of Object.entries(STEP_SVG)) {
    const ops = SIGNS[name] = [];
    for (const tag of svg.match(/<(path|circle)[^>]*>/g) || []) {
      if (tag.startsWith('<circle')) {
        const n = key => +(tag.match(new RegExp(` ${key}="([-\\d.]+)"`)) || [0, 0])[1];
        ops.push(['O', n('cx'), n('cy'), n('r')]);
        continue;
      }
      const tokens = ((tag.match(/ d="([^"]+)"/) || ['', ''])[1]).match(/[MLCQZ]|-?\d*\.?\d+/g) || [];
      for (let k = 0; k < tokens.length;) {
        const op = tokens[k++], need = {M: 2, L: 2, C: 6, Q: 4, Z: 0}[op];
        if (need === undefined) break;
        ops.push([op, ...tokens.slice(k, k + need).map(Number)]);
        k += need;
      }
    }
  }
  // The path of a sign in a square `size` around (x, y).
  function trace(ctx, ops, x, y, size) {
    const k = size / 64, X = v => x + (v - 32) * k, Y = v => y + (v - 32) * k;
    ctx.beginPath();
    for (const o of ops) {
      if (o[0] === 'M') ctx.moveTo(X(o[1]), Y(o[2]));
      else if (o[0] === 'L') ctx.lineTo(X(o[1]), Y(o[2]));
      else if (o[0] === 'C') ctx.bezierCurveTo(X(o[1]), Y(o[2]), X(o[3]), Y(o[4]), X(o[5]), Y(o[6]));
      else if (o[0] === 'Q') ctx.quadraticCurveTo(X(o[1]), Y(o[2]), X(o[3]), Y(o[4]));
      else if (o[0] === 'Z') ctx.closePath();
      else { ctx.moveTo(X(o[1]) + o[3] * k, Y(o[2])); ctx.arc(X(o[1]), Y(o[2]), o[3] * k, 0, TAU); }
    }
  }
  // The sign sewn in thread: a shadow under it, stitch after stitch, a gleam along the stitches.
  function sew(ctx, ops, x, y, size, color) {
    const w = size * .07;
    ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    ctx.globalAlpha = .62; ctx.strokeStyle = 'rgb(12,8,6)'; ctx.lineWidth = w + size * .034; trace(ctx, ops, x + size * .022, y + size * .034, size); ctx.stroke();
    ctx.globalAlpha = 1; ctx.strokeStyle = rgb(color, .7); ctx.lineWidth = w; trace(ctx, ops, x, y, size); ctx.stroke();
    ctx.lineCap = 'butt';
    if (ctx.setLineDash) ctx.setLineDash([size * .12, size * .026]);
    ctx.strokeStyle = rgb(color); ctx.lineWidth = w * .82; trace(ctx, ops, x, y, size); ctx.stroke();
    ctx.globalAlpha = .7; ctx.strokeStyle = 'rgb(255,255,255)'; ctx.lineWidth = w * .26; trace(ctx, ops, x - size * .01, y - size * .014, size); ctx.stroke();
    if (ctx.setLineDash) ctx.setLineDash([]);
    ctx.globalAlpha = 1;
  }
  // A small flower of four knots.
  function knot(ctx, x, y, r) {
    for (const [dx, dy] of [[0, -1], [1, 0], [0, 1], [-1, 0]]) {
      ctx.fillStyle = 'rgba(12,8,6,.5)'; oval(ctx, x + dx * r + .5, y + dy * r + .7, r * .54);
      ctx.fillStyle = rgb(IVORY); oval(ctx, x + dx * r, y + dy * r, r * .5);
    }
    ctx.fillStyle = 'rgb(226,182,92)'; oval(ctx, x, y, r * .46);
  }

  class FriezeRoom extends kit.RoomBase {
    constructor(scene) {
      super(scene, 'frieze');
      const rand = rng(5179 + scene.players.length);
      this.tint = scene.players.map((_, i) => kit.softSprite(HUES[i % HUES.length]));
      this.motes = Array.from({length: 26}, () => ({x: rand(), y: rand(), p: rand() * TAU, v: .006 + rand() * .01, s: .6 + rand() * .8}));
    }

    arrange() {
      const s = this.scene, u = s.unit, n = s.players.length, N = s.segments;
      const pitch = this.pitch = Math.min(112, ROOM / n), tall = n * pitch;
      this.top = MID - tall / 2; this.bottom = MID + tall / 2;
      this.rows = s.players.map((_, i) => this.top + (i + .5) * pitch);
      const seal = this.seal = {x: -CW / 2 + 46, r: Math.min(21, pitch * .29)};
      const badge = Math.min(pitch - 14, 94);                   // the medallion at the end of a register
      this.end = {x: CW / 2 - 22 - badge / 2, r: badge / 2};
      this.x0 = -CW / 2 + 286; this.x1 = this.end.x - badge / 2 - 14; this.cw = (this.x1 - this.x0) / N;
      const sent = s.options.trail, known = Array.isArray(sent) && sent.length > 0 && sent.every(name => SIGNS[name]);
      this.design = Array.from({length: N}, (_, j) => known ? sent[Math.min(sent.length - 1, Math.floor(j * sent.length / N))] : DESIGN[j % DESIGN.length]);
      this.motif = Math.min((pitch - 16) * .74, this.cw * .5);
      this.lamps = [-1, 1].map(side => ({x: side * 452, y: -394}));
      this.back = this.paintBack();
      this.strips = s.players.map((_, i) => this.paintStrip(i));
      this.anchors = this.rows.map(y => this.px(this.x0, y));
      this.root.classList.toggle('is-dense', pitch < 84);
      const size = seal.r * 1.26 * u;
      this.nodes.forEach((node, i) => {
        const card = this.px(-CW / 2 + 172, this.rows[i] - pitch / 2), at = this.px(seal.x, this.rows[i]);
        this.put(node.card, card.x, card.y, 196 * u);
        node.card.style.height = `${pitch * u}px`;
        this.put(node.icon, at.x, at.y - size / 2, size);
      });
    }

    // A gold thread laid on the cloth and sewn down with small stitches.
    gold(ctx, pts, width, alpha = 1) {
      this.line(pts.map(p => ({x: p.x + .7, y: p.y + .9})), width + .8, 'rgb(4,8,10)', .55 * alpha, ctx);
      this.line(pts, width, 'rgb(182,138,56)', alpha, ctx);
      if (ctx.setLineDash) ctx.setLineDash([width * 1.3, width * 1.7]);
      this.line(pts, width * .56, 'rgb(255,230,156)', .85 * alpha, ctx);
      if (ctx.setLineDash) ctx.setLineDash([]);
      ctx.globalAlpha = 1;
    }

    // ---- Painted once -------------------------------------------------------------------------------
    paintBack() {
      const s = this.scene, u = s.unit, sheet = this.sheet(), ctx = sheet.ctx, rand = rng(6113), n = s.players.length, N = s.segments, pitch = this.pitch;
      const X = s.width / 2 / u + 2, Y = s.height / 2 / u + 2, L = -CW / 2, R = CW / 2, POST = R + 33;
      const yT = this.top - 29, yB = this.bottom + 29, postTop = yT - 38;      // the rollers; the head of the posts
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      // The wall of the workshop: boards in the light of two lanterns.
      const wall = ctx.createLinearGradient(0, -Y, 0, FLOOR);
      wall.addColorStop(0, '#120c09'); wall.addColorStop(.5, '#22170f'); wall.addColorStop(1, '#150e0a');
      ctx.fillStyle = wall; ctx.fillRect(-X, -Y, X * 2, Y + FLOOR);
      for (let x = -X - rand() * 60; x < X;) {
        const w = 72 + rand() * 48;
        ctx.fillStyle = `rgba(${rand() < .5 ? '255,206,150' : '0,0,0'},${(.012 + rand() * .05).toFixed(3)})`; ctx.fillRect(x, -Y, w, Y + FLOOR);
        for (let g = 0; g < 8; g++) {
          const gx = x + 4 + rand() * (w - 8), grain = [];
          for (let y = -Y, drift = 0; y <= FLOOR; y += 60) { drift = drift * .7 + (rand() - .5) * 5; grain.push({x: gx + drift, y}); }
          this.line(grain, .7 + rand() * .8, rand() < .6 ? 'rgb(0,0,0)' : 'rgb(255,206,150)', .04 + rand() * .06, ctx);
        }
        if (rand() < .4) {
          const kx = x + 14 + rand() * (w - 28), ky = -Y + rand() * (Y + FLOOR - 40);
          ctx.globalAlpha = 1; ctx.fillStyle = 'rgba(0,0,0,.34)'; oval(ctx, kx, ky, 4 + rand() * 3, 7 + rand() * 5);
          ctx.strokeStyle = 'rgba(0,0,0,.2)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.ellipse(kx, ky, 9, 15, 0, 0, TAU); ctx.stroke();
        }
        ctx.globalAlpha = 1;
        ctx.fillStyle = 'rgba(0,0,0,.55)'; ctx.fillRect(x + w - 1.6, -Y, 1.6, Y + FLOOR);
        ctx.fillStyle = 'rgba(255,206,150,.05)'; ctx.fillRect(x + w, -Y, 1, Y + FLOOR);
        x += w;
      }
      for (const lamp of this.lamps) {
        const pool = ctx.createRadialGradient(lamp.x, lamp.y + 30, 10, lamp.x, lamp.y + 30, 620);
        pool.addColorStop(0, 'rgba(255,178,96,.3)'); pool.addColorStop(.35, 'rgba(255,170,90,.1)'); pool.addColorStop(1, 'rgba(255,170,90,0)');
        ctx.fillStyle = pool; ctx.fillRect(lamp.x - 620, lamp.y - 590, 1240, 1240);
      }
      // The floor.
      const floor = ctx.createLinearGradient(0, FLOOR, 0, Math.max(Y, FLOOR + 90));
      floor.addColorStop(0, '#21150d'); floor.addColorStop(1, '#070504');
      ctx.fillStyle = floor; ctx.fillRect(-X, FLOOR, X * 2, Math.max(2, Y - FLOOR));
      ctx.fillStyle = '#0c0806'; ctx.fillRect(-X, FLOOR - 10, X * 2, 10);
      ctx.fillStyle = 'rgba(255,206,150,.09)'; ctx.fillRect(-X, FLOOR - 10, X * 2, 1.2);
      ctx.fillStyle = 'rgba(0,0,0,.5)';
      for (let y = FLOOR + 12, step = 12; y < Y; y += step, step *= 1.5) ctx.fillRect(-X, y, X * 2, 1.6);
      for (let j = 0; j < 14; j++) { const x = (rand() * 2 - 1) * X; ctx.beginPath(); ctx.moveTo(x, FLOOR); ctx.lineTo(x * 1.5, Y); ctx.strokeStyle = 'rgba(0,0,0,.3)'; ctx.lineWidth = 1.2; ctx.stroke(); }
      // The frame: a bar by the floor, the two rollers.
      const wood = (y0, y1) => { const g = ctx.createLinearGradient(0, y0, 0, y1); g.addColorStop(0, '#96693a'); g.addColorStop(.3, '#6e4a28'); g.addColorStop(1, '#22140a'); return g; };
      ctx.fillStyle = 'rgba(0,0,0,.4)'; ctx.fillRect(-POST - 6, FLOOR - 18, POST * 2 + 12, 9);
      ctx.fillStyle = wood(FLOOR - 25, FLOOR - 15); ctx.fillRect(-POST - 6, FLOOR - 25, POST * 2 + 12, 10);
      for (const y of [yT, yB]) {
        ctx.fillStyle = 'rgba(0,0,0,.4)'; ctx.fillRect(-POST - 52, y - 5, POST * 2 + 104, 20);
        ctx.fillStyle = wood(y - 9, y + 9); ctx.fillRect(-POST - 54, y - 9, POST * 2 + 108, 18);
        for (const side of [-1, 1]) {
          ctx.fillStyle = wood(y - 12, y + 12); ctx.fillRect(side * (POST + 54) - (side < 0 ? 12 : 0), y - 12, 12, 24);
          ctx.fillStyle = '#2a190c'; oval(ctx, side * (POST + 66), y, 4, 12);
        }
      }
      // The cloth between the rollers.
      const cloth = ctx.createLinearGradient(0, yT, 0, yB);
      cloth.addColorStop(0, '#16303a'); cloth.addColorStop(.5, '#10242c'); cloth.addColorStop(1, '#0a181e');
      ctx.fillStyle = cloth; ctx.fillRect(L, yT, CW, yB - yT);
      ctx.save();
      ctx.beginPath(); ctx.rect(L, yT, CW, yB - yT); ctx.clip();
      for (const lamp of this.lamps) {
        const pool = ctx.createRadialGradient(lamp.x, yT - 60, 20, lamp.x, yT - 60, 700);
        pool.addColorStop(0, 'rgba(92,150,160,.34)'); pool.addColorStop(.5, 'rgba(70,120,130,.12)'); pool.addColorStop(1, 'rgba(70,120,130,0)');
        ctx.fillStyle = pool; ctx.fillRect(L, yT, CW, yB - yT);
      }
      ctx.lineWidth = .8;
      for (let d = -(yB - yT); d < CW; d += 3.2) {            // the twill of the cloth
        ctx.strokeStyle = 'rgba(170,214,222,.04)'; ctx.beginPath(); ctx.moveTo(L + d, yB); ctx.lineTo(L + d + (yB - yT), yT); ctx.stroke();
      }
      ctx.fillStyle = 'rgba(0,0,0,.07)';
      for (let y = yT; y < yB; y += 2.4) ctx.fillRect(L, y, CW, .8);
      for (let j = 0; j < 260; j++) {
        ctx.fillStyle = rand() < .5 ? 'rgba(150,200,210,.012)' : 'rgba(0,0,0,.035)';
        oval(ctx, L + rand() * CW, yT + rand() * (yB - yT), 30 + rand() * 70, 10 + rand() * 20, (rand() - .5) * .5);
      }
      for (let j = 0; j < 6; j++) {                           // slack folds
        const fx = L + 80 + rand() * (CW - 160), fw = 50 + rand() * 70, fold = ctx.createLinearGradient(fx - fw, 0, fx + fw, 0);
        fold.addColorStop(0, 'rgba(0,0,0,0)'); fold.addColorStop(.45, 'rgba(0,0,0,.08)'); fold.addColorStop(.62, 'rgba(160,210,220,.022)'); fold.addColorStop(1, 'rgba(0,0,0,0)');
        ctx.fillStyle = fold; ctx.fillRect(fx - fw, yT, fw * 2, yB - yT);
      }
      const sides = ctx.createLinearGradient(L, 0, R, 0);
      sides.addColorStop(0, 'rgba(0,0,0,.36)'); sides.addColorStop(.16, 'rgba(0,0,0,0)'); sides.addColorStop(.84, 'rgba(0,0,0,0)'); sides.addColorStop(1, 'rgba(0,0,0,.36)');
      ctx.fillStyle = sides; ctx.fillRect(L, yT, CW, yB - yT);
      ctx.restore();
      // The design in gold thread: the borders of the cloth, the lines between the registers.
      for (const side of [-1, 1]) {
        const edge = side < 0 ? this.top : this.bottom, y0 = edge + side * 4, y1 = edge + side * 15, wave = [];
        for (let x = L + 20; x <= R - 20; x += 3.5) wave.push({x, y: (y0 + y1) / 2 + Math.sin(x / 26 * TAU) * 3.1});
        this.line(wave, 1.2, 'rgb(214,170,82)', .85, ctx);
        ctx.globalAlpha = 1;
        for (let x = L + 20 + 6.5; x <= R - 20; x += 13) { ctx.fillStyle = 'rgba(4,8,10,.5)'; oval(ctx, x + .4, (y0 + y1) / 2 + .6, 1.5); ctx.fillStyle = rgb(IVORY, .94); oval(ctx, x, (y0 + y1) / 2, 1.3); }
        this.gold(ctx, [{x: L + 16, y: y0}, {x: R - 16, y: y0}], 1.5);
        this.gold(ctx, [{x: L + 16, y: y1}, {x: R - 16, y: y1}], 1.9);
      }
      for (let i = 1; i < n; i++) this.gold(ctx, [{x: L + 16, y: this.top + i * pitch}, {x: R - 16, y: this.top + i * pitch}], 1.4);
      for (const x of [L + 16, this.x0 - 8, this.x1 + 7, R - 16]) this.gold(ctx, [{x, y: this.top - 15}, {x, y: this.bottom + 15}], x < L + 20 || x > R - 20 ? 1.9 : 1.3);
      for (let i = 0; i <= n; i++) for (const x of [this.x0 - 8, this.x1 + 7]) {
        const y = this.top + i * pitch;
        ctx.fillStyle = 'rgb(4,8,10)'; poly(ctx, [x, y - 5.4, x + 5.4, y, x, y + 5.4, x - 5.4, y]);
        ctx.fillStyle = 'rgb(226,182,92)'; poly(ctx, [x, y - 4, x + 4, y, x, y + 4, x - 4, y]);
        ctx.fillStyle = 'rgb(255,236,170)'; poly(ctx, [x, y - 4, x + 4, y, x, y]);
      }
      // Every register: the seal at its head, the fields with their signs in chalk, the medallion.
      this.rows.forEach(y => {
        const seal = this.seal, end = this.end;
        ctx.fillStyle = 'rgba(3,8,10,.5)'; oval(ctx, seal.x, y, seal.r);
        this.gold(ctx, ring(seal.x, y, seal.r), 1.5);
        for (let j = 0; j < N; j++) {
          const x = this.x0 + j * this.cw + 4, w = this.cw - 8, top = y - pitch / 2 + 8, h = pitch - 16;
          ctx.strokeStyle = 'rgba(232,216,184,.17)'; ctx.lineWidth = 1;
          if (ctx.setLineDash) ctx.setLineDash([4, 3]);
          ctx.strokeRect(x + .5, top + .5, w - 1, h - 1);
          if (ctx.setLineDash) ctx.setLineDash([]);
          ctx.strokeStyle = 'rgba(232,216,184,.3)'; ctx.lineWidth = Math.max(1, this.motif * .036); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
          trace(ctx, SIGNS[this.design[j]], x + w / 2, y, this.motif); ctx.stroke();
        }
        ctx.fillStyle = 'rgba(3,8,10,.5)'; oval(ctx, end.x, y, end.r - 2);
        this.gold(ctx, ring(end.x, y, end.r - 2), 1.8);
        if (ctx.setLineDash) ctx.setLineDash([2.4, 3]);
        this.line(ring(end.x, y, end.r - 7.5), 1, rgb(IVORY), .34, ctx);
        if (ctx.setLineDash) ctx.setLineDash([]);
        for (const run of this.signPaths(end.x, y, end.r * 1.12)) this.line(run, 1.1, rgb(CHALK), .3, ctx);
        ctx.globalAlpha = 1;
      });
      // The cloth wound on the rollers, the tape along its sides.
      for (const y of [yT, yB]) {
        const roll = ctx.createLinearGradient(0, y - 12, 0, y + 12);
        roll.addColorStop(0, '#2f5560'); roll.addColorStop(.4, '#14303a'); roll.addColorStop(1, '#040c10');
        ctx.fillStyle = roll; ctx.fillRect(L + 3, y - 12, CW - 6, 24);
        ctx.fillStyle = 'rgba(0,0,0,.4)'; ctx.fillRect(L + 3, y + (y === yT ? 11 : -14), CW - 6, 3);
      }
      for (const side of [-1, 1]) {
        const x = side < 0 ? L : R - 10, tape = ctx.createLinearGradient(0, yT, 0, yB);
        tape.addColorStop(0, '#8e7d5c'); tape.addColorStop(1, '#4e4532');
        ctx.fillStyle = tape; ctx.fillRect(x, yT + 12, 10, yB - yT - 24);
        ctx.strokeStyle = 'rgba(30,22,12,.7)'; ctx.lineWidth = 1;
        for (let y = yT + 16; y < yB - 14; y += 5) { ctx.beginPath(); ctx.moveTo(x + 2, y); ctx.lineTo(x + 8, y + 2.4); ctx.stroke(); }
      }
      // The posts with their feet; the cord that laces the cloth to them.
      for (const side of [-1, 1]) {
        const x = side < 0 ? -POST - 30 : POST, post = ctx.createLinearGradient(x, 0, x + 30, 0);
        post.addColorStop(0, '#3a2413'); post.addColorStop(.34, '#8e6235'); post.addColorStop(.6, '#6a4625'); post.addColorStop(1, '#1e1209');
        ctx.fillStyle = 'rgba(0,0,0,.4)'; ctx.fillRect(x + 7, postTop + 6, 30, FLOOR - postTop - 6);
        ctx.fillStyle = post; ctx.fillRect(x, postTop, 30, FLOOR - postTop);
        for (let g = 0; g < 7; g++) { ctx.fillStyle = `rgba(0,0,0,${(.06 + rand() * .1).toFixed(2)})`; ctx.fillRect(x + 2 + rand() * 26, postTop, .9, FLOOR - postTop); }
        ctx.fillStyle = 'rgba(0,0,0,.34)';
        for (const dy of [10, 15, 44]) ctx.fillRect(x, postTop + dy, 30, 2.2);
        ctx.fillStyle = 'rgba(255,214,160,.14)';
        for (const dy of [12.2, 17.2, 46.2]) ctx.fillRect(x, postTop + dy, 30, 1);
        const ball = ctx.createRadialGradient(x + 11, postTop - 15, 1, x + 15, postTop - 10, 15);
        ball.addColorStop(0, '#b98a52'); ball.addColorStop(.5, '#724c28'); ball.addColorStop(1, '#22140a');
        ctx.fillStyle = post; ctx.fillRect(x + 8, postTop - 5, 14, 6);
        ctx.fillStyle = ball; oval(ctx, x + 15, postTop - 13, 12.5);
        for (const y of [yT, yB]) {                           // the roller goes through the post, a peg holds it
          ctx.fillStyle = 'rgba(0,0,0,.3)'; ctx.fillRect(x - 3, y - 17, 36, 34);
          ctx.fillStyle = post; ctx.fillRect(x - 3, y - 18, 36, 34);
          ctx.strokeStyle = 'rgba(0,0,0,.5)'; ctx.lineWidth = 1; ctx.strokeRect(x - 2.5, y - 17.5, 35, 33);
          ctx.fillStyle = '#1a0f07'; oval(ctx, x + 15, y - 1, 5.2); ctx.fillStyle = '#c59a62'; oval(ctx, x + 14.4, y - 1.8, 3.8); ctx.fillStyle = '#7a5630'; oval(ctx, x + 15, y - 1, 2.8);
        }
        const foot = ctx.createLinearGradient(0, FLOOR - 16, 0, FLOOR + 6);
        foot.addColorStop(0, '#8e6235'); foot.addColorStop(1, '#22140a');
        ctx.fillStyle = 'rgba(0,0,0,.5)'; oval(ctx, x + 15, FLOOR + 7, 70, 6);
        ctx.fillStyle = foot; poly(ctx, [x - 40, FLOOR + 6, x - 34, FLOOR - 10, x - 6, FLOOR - 16, x + 36, FLOOR - 16, x + 64, FLOOR - 10, x + 70, FLOOR + 6]);
        const inner = side < 0 ? x + 30 : x, edge = side < 0 ? L + 5 : R - 5, cord = [];
        for (let y = yT + 22, k = 0; y < yB - 16; y += 15, k++) {
          const at = k % 2 ? inner - side * 4 : edge;
          cord.push({x: at, y});
          ctx.fillStyle = k % 2 ? '#150c06' : '#1e170e'; oval(ctx, at, y, k % 2 ? 2.6 : 2);
        }
        this.line(cord.map(p => ({x: p.x + 1.2, y: p.y + 1.6})), 1.8, 'rgb(0,0,0)', .45, ctx);
        this.line(cord, 1.7, 'rgb(188,166,122)', 1, ctx);
        if (ctx.setLineDash) ctx.setLineDash([1.6, 2.2]);
        this.line(cord, 1.7, 'rgb(110,92,62)', .7, ctx);
        if (ctx.setLineDash) ctx.setLineDash([]);
        ctx.globalAlpha = 1;
      }
      // Baskets of yarn on the floor, the lanterns on their chains.
      for (const side of [-1, 1]) this.paintBasket(ctx, side * 544, FLOOR + 12, side, rand);
      for (const lamp of this.lamps) {
        const {x, y} = lamp;
        ctx.strokeStyle = '#070504'; ctx.lineWidth = 1.8;
        if (ctx.setLineDash) ctx.setLineDash([4.4, 2.6]);
        ctx.beginPath(); ctx.moveTo(x, -Y); ctx.lineTo(x, y - 34); ctx.stroke();
        if (ctx.setLineDash) ctx.setLineDash([]);
        ctx.lineWidth = 1.6; ctx.beginPath(); ctx.arc(x, y - 31, 3.4, 0, TAU); ctx.stroke();
        const glass = ctx.createRadialGradient(x, y + 2, 1, x, y + 2, 24);
        glass.addColorStop(0, 'rgba(255,214,140,.6)'); glass.addColorStop(1, 'rgba(255,170,80,.1)');
        ctx.fillStyle = glass; ctx.fillRect(x - 11, y - 20, 22, 38);
        ctx.fillStyle = '#e9dcc0'; ctx.fillRect(x - 2.6, y + 6, 5.2, 12);
        ctx.fillStyle = '#0b0806';
        poly(ctx, [x - 14, y - 20, x + 14, y - 20, x + 7, y - 28, x - 7, y - 28]);
        poly(ctx, [x - 14, y + 18, x + 14, y + 18, x + 10, y + 25, x - 10, y + 25]);
        for (const dx of [-12, -.9, 10.2]) ctx.fillRect(x + dx, y - 20, 1.8, 38);
        ctx.fillStyle = 'rgba(255,206,150,.3)'; ctx.fillRect(x - 14, y - 20, 28, 1); ctx.fillRect(x - 14, y + 18, 28, 1);
      }
      const dark = ctx.createRadialGradient(0, MID, 520, 0, MID, 1080);
      dark.addColorStop(0, 'rgba(0,0,0,0)'); dark.addColorStop(1, 'rgba(0,0,0,.62)');
      ctx.fillStyle = dark; ctx.fillRect(-X, -Y, X * 2, Y * 2);
      ctx.restore();
      return sheet;
    }

    // A wicker basket standing at (x, y) with balls of yarn of the players' colours in it.
    paintBasket(ctx, x, y, side, rand) {
      const top = y - 50, n = this.scene.players.length;
      [[-27, -4, 16], [3, -12, 18], [30, -3, 15], [-8, -26, 13]].forEach(([dx, dy, r], j) => {
        const c = HUES[((side < 0 ? 0 : 4) + j) % Math.max(1, Math.min(n, HUES.length))], bx = x + dx, by = top + dy;
        const ball = ctx.createRadialGradient(bx - r * .4, by - r * .5, 1, bx, by, r);
        ball.addColorStop(0, rgb(c, .9, [255, 255, 255], .2)); ball.addColorStop(.6, rgb(c, .6)); ball.addColorStop(1, rgb(c, .26));
        ctx.fillStyle = ball; oval(ctx, bx, by, r);
        ctx.save();
        ctx.beginPath(); ctx.arc(bx, by, r, 0, TAU); ctx.clip();
        ctx.lineWidth = .9;
        for (let k = -r; k < r; k += 2.6) {
          ctx.strokeStyle = 'rgba(255,255,255,.16)'; ctx.beginPath(); ctx.ellipse(bx + k, by - r * .3, r * 1.2, r * .8, .7 + j, 0, TAU); ctx.stroke();
          ctx.strokeStyle = 'rgba(0,0,0,.2)'; ctx.beginPath(); ctx.ellipse(bx - k * .6, by + k, r * 1.3, r * .7, -.5 + j, 0, TAU); ctx.stroke();
        }
        ctx.restore();
      });
      ctx.fillStyle = 'rgba(0,0,0,.5)'; oval(ctx, x, y + 2, 58, 6);
      const body = ctx.createLinearGradient(x - 50, 0, x + 50, 0);
      body.addColorStop(0, '#3a2714'); body.addColorStop(.4, '#8a6236'); body.addColorStop(1, '#2a1a0d');
      ctx.fillStyle = body; poly(ctx, [x - 50, top, x + 50, top, x + 40, y, x - 40, y]);
      ctx.save();
      ctx.beginPath(); ctx.moveTo(x - 50, top); ctx.lineTo(x + 50, top); ctx.lineTo(x + 40, y); ctx.lineTo(x - 40, y); ctx.closePath(); ctx.clip();
      for (let row = 0; row < 7; row++) for (let col = -7; col <= 7; col++) {
        const wx = x + col * 7.4 + (row % 2 ? 3.7 : 0), wy = top + 5 + row * 7;
        ctx.fillStyle = 'rgba(0,0,0,.34)'; ctx.fillRect(wx - 3.4, wy + 2.4, 6.8, 1.4);
        ctx.fillStyle = 'rgba(255,214,160,.16)'; ctx.fillRect(wx - 3, wy - 1.6, 6, 1.4);
      }
      ctx.fillStyle = 'rgba(0,0,0,.3)';
      for (let col = -6; col <= 6; col++) ctx.fillRect(x + col * 7.4 - .6, top, 1.2, 60);
      ctx.restore();
      const rim = ctx.createLinearGradient(0, top - 5, 0, top + 5);
      rim.addColorStop(0, '#b28650'); rim.addColorStop(1, '#4a3018');
      ctx.fillStyle = rim; ctx.fillRect(x - 54, top - 5, 108, 10);
      ctx.strokeStyle = 'rgba(0,0,0,.4)'; ctx.lineWidth = 1.2;
      for (let dx = -52; dx < 54; dx += 6) { ctx.beginPath(); ctx.moveTo(x + dx, top + 5); ctx.lineTo(x + dx + 4, top - 5); ctx.stroke(); }
      const c = HUES[(side < 0 ? 1 : 5) % Math.max(1, Math.min(n, HUES.length))];
      ctx.strokeStyle = rgb(c, .8); ctx.lineWidth = 1.5; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(x + 6 * side, top - 14); ctx.bezierCurveTo(x - 30 * side, top + 4, x - 66 * side, top + 20, x - 62 * side, y - 2); ctx.bezierCurveTo(x - 58 * side, y + 12, x - 84 * side, y + 2, x - 96 * side, y + 8); ctx.stroke();
    }

    // The register of player i sewn to the end: field after field in satin stitch, the signs in ivory.
    paintStrip(i) {
      const s = this.scene, k = s.unit * s.ratio, N = s.segments, cw = this.cw, pitch = this.pitch, c = HUES[i % HUES.length];
      const sheet = canvas(Math.max(1, Math.ceil(N * cw * k)), Math.max(1, Math.ceil(pitch * k))), ctx = sheet.getContext('2d');
      ctx.setTransform(k, 0, 0, k, 0, 0);
      for (let j = 0; j < N; j++) {
        const x = j * cw + 4, w = cw - 8, y = 8, h = pitch - 16, cx = x + w / 2, cy = pitch / 2, lean = j % 2 ? -1 : 1;
        const field = ctx.createLinearGradient(0, y, 0, y + h);
        field.addColorStop(0, rgb(c, .82)); field.addColorStop(1, rgb(c, .56));
        ctx.fillStyle = field; ctx.fillRect(x, y, w, h);
        ctx.save();
        ctx.beginPath(); ctx.rect(x, y, w, h); ctx.clip();
        ctx.lineWidth = .9;
        for (let d = -h; d < w + h; d += 2.6) {
          ctx.strokeStyle = 'rgba(255,255,255,.15)'; ctx.beginPath(); ctx.moveTo(x + d, lean > 0 ? y + h : y); ctx.lineTo(x + d + h * lean, lean > 0 ? y : y + h); ctx.stroke();
          ctx.strokeStyle = 'rgba(0,0,0,.17)'; ctx.beginPath(); ctx.moveTo(x + d + 1.3, lean > 0 ? y + h : y); ctx.lineTo(x + d + 1.3 + h * lean, lean > 0 ? y : y + h); ctx.stroke();
        }
        const sheen = ctx.createLinearGradient(x, 0, x + w, 0);
        sheen.addColorStop(0, 'rgba(0,0,0,.16)'); sheen.addColorStop(.3, 'rgba(255,255,255,.1)'); sheen.addColorStop(.62, 'rgba(255,255,255,0)'); sheen.addColorStop(1, 'rgba(0,0,0,.2)');
        ctx.fillStyle = sheen; ctx.fillRect(x, y, w, h);
        ctx.restore();
        ctx.strokeStyle = rgb(c, .3); ctx.lineWidth = 1.8; ctx.strokeRect(x + .9, y + .9, w - 1.8, h - 1.8);
        ctx.strokeStyle = 'rgba(244,234,208,.74)'; ctx.lineWidth = 1;
        if (ctx.setLineDash) ctx.setLineDash([3.2, 2.4]);
        ctx.strokeRect(x + 4.6, y + 4.6, w - 9.2, h - 9.2);
        if (ctx.setLineDash) ctx.setLineDash([]);
        sew(ctx, SIGNS[this.design[j]], cx, cy, this.motif, IVORY);
        const spare = (w - this.motif) / 2;
        if (spare > 26) for (const side of [-1, 1]) knot(ctx, cx + side * (this.motif / 2 + spare * .52), cy, Math.min(4.6, h * .09));
      }
      return sheet;
    }

    // ---- Every frame --------------------------------------------------------------------------------
    flame(ctx, x, y, size, sway) {
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; ctx.fillStyle = 'rgb(255,176,80)';
      ctx.beginPath(); ctx.moveTo(x - size * .5, y); ctx.quadraticCurveTo(x - size * .66 + sway, y - size * .9, x + sway * 1.7, y - size * 2); ctx.quadraticCurveTo(x + size * .66 + sway, y - size * .9, x + size * .5, y); ctx.quadraticCurveTo(x, y + size * .34, x - size * .5, y); ctx.fill();
      ctx.fillStyle = 'rgb(255,242,192)';
      ctx.beginPath(); ctx.moveTo(x - size * .25, y); ctx.quadraticCurveTo(x - size * .3 + sway * .6, y - size * .55, x + sway, y - size * 1.2); ctx.quadraticCurveTo(x + size * .3 + sway * .6, y - size * .55, x + size * .25, y); ctx.fill();
      ctx.globalCompositeOperation = 'lighter';
    }

    paint(ctx, t) {
      const s = this.scene, u = s.unit, sp = this.sprites, reduced = s.reduced, N = s.segments, pitch = this.pitch, cw = this.cw, L = -CW / 2, R = CW / 2;
      const left = this.leaving(), boost = left < 0 ? 0 : ease(left / 2200), seal = this.seal, end = this.end;
      const flick = j => reduced ? 0 : Math.sin(t / 89 + j * 2.3) * .5 + Math.sin(t / 227 + j * 1.1) * .5;
      ctx.drawImage(this.back.canvas, 0, 0, s.width, s.height);
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      // The lanterns, the dust in their light.
      ctx.globalCompositeOperation = 'lighter';
      this.lamps.forEach((lamp, j) => {
        const f = flick(j + 11), size = (5.4 + 1.6 * boost) * (1 + .08 * f);
        this.glow(sp.soft.ember, lamp.x, lamp.y, 250 + 60 * boost + 10 * f, .3 + .1 * boost);
        this.glow(sp.glow.warm, lamp.x, lamp.y - 2, size * 4.4, .8);
        this.flame(ctx, lamp.x, lamp.y + 6, size, f * 1.1);
        this.glow(sp.core, lamp.x, lamp.y + 3, size * .34, 1);
      });
      for (const m of this.motes) {
        const q = ((m.y + (reduced ? 0 : t / 1000 * m.v)) % 1 + 1) % 1, x = (m.x * 2 - 1) * 730 + (reduced ? 0 : Math.sin(t / 2300 + m.p) * 16);
        this.glow(sp.glow.warm, x, 330 - q * 780, 1.8 * m.s, .2 * Math.sin(Math.PI * q));
      }
      if (boost > 0) this.glow(sp.soft.gold, 0, MID, 940, .12 * boost);
      this.nodes.forEach((node, i) => {
        const y = this.rows[i], c = HUES[i % HUES.length], lit = this.lit(i), ready = this.readiness(i), level = this.level(i);
        ctx.globalCompositeOperation = 'source-over';
        if (lit < 1) {                                          // a register nobody has woken yet sleeps in the dark
          ctx.globalAlpha = .5 * (1 - lit); ctx.fillStyle = 'rgb(3,6,8)'; ctx.fillRect(L + 17, y - pitch / 2 + 1.5, CW - 34, pitch - 3); ctx.globalAlpha = 1;
        }
        if (lit <= 0) return;
        const fight = this.mood(i, 'fight') * (1 - ready), loot = this.mood(i, 'loot') * (1 - ready), rest = this.mood(i, 'rest') * (1 - ready);
        // the part of the frieze that is sewn; the seal takes the colour of the player
        const share = clamp01(level / N), strip = this.strips[i];
        if (share > 0) { ctx.globalAlpha = lit; ctx.drawImage(strip, 0, 0, Math.max(1, strip.width * share), strip.height, this.x0, y - pitch / 2, N * cw * share, pitch); }
        ctx.globalAlpha = lit; ctx.strokeStyle = rgb(c, .96); ctx.lineWidth = 1.7;
        if (ctx.setLineDash) ctx.setLineDash([3, 1.6]);
        ctx.beginPath(); ctx.arc(seal.x, y, seal.r - 3.6, 0, TAU); ctx.stroke();
        if (ctx.setLineDash) ctx.setLineDash([]);
        if (ready > 0) {
          for (const [x, r] of [[seal.x, seal.r - 2.4], [end.x, end.r - 4.6]]) {
            const fill = ctx.createLinearGradient(0, y - r, 0, y + r);
            fill.addColorStop(0, rgb(c, .8)); fill.addColorStop(1, rgb(c, .48));
            ctx.globalAlpha = ready * lit; ctx.fillStyle = fill; oval(ctx, x, y, r);
            ctx.strokeStyle = 'rgba(244,234,208,.7)'; ctx.lineWidth = 1;
            if (ctx.setLineDash) ctx.setLineDash([3, 2.4]);
            ctx.beginPath(); ctx.arc(x, y, r - 3.4, 0, TAU); ctx.stroke();
            if (ctx.setLineDash) ctx.setLineDash([]);
          }
          ctx.globalAlpha = ready * lit; knot(ctx, seal.x, y, seal.r * .3);
        }
        ctx.globalAlpha = 1;
        // where the needle works now: the chalk of that field is fresh, the mood colours it
        const cell = Math.min(N, node.to), fresh = ease((t - node.at - 250) / 700) * lit * (1 - ready) * (1 - boost);
        const cx = cell < N ? this.x0 + (cell + .5) * cw : end.x, beat = reduced ? .5 : .5 + .5 * Math.sin(t / 640 + i * 1.7);
        const tone = CHALK.map((v, k) => v + (MOODS.fight[k] - v) * fight + (MOODS.loot[k] - v) * loot + (MOODS.rest[k] - v) * rest);
        if (fresh > 0) {
          ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.strokeStyle = rgb(tone);
          if (cell < N) {
            ctx.globalAlpha = (.46 + .3 * beat) * fresh; ctx.lineWidth = Math.max(1.3, this.motif * .05);
            trace(ctx, SIGNS[this.design[cell]], cx, y, this.motif); ctx.stroke();
            ctx.globalAlpha = (.3 + .2 * beat) * fresh; ctx.lineWidth = 1.2; ctx.strokeRect(this.x0 + cell * cw + 4.5, y - pitch / 2 + 8.5, cw - 9, pitch - 17);
          } else for (const run of this.signPaths(end.x, y, end.r * 1.12)) this.line(run, 1.5, rgb(tone), (.4 + .3 * beat) * fresh);
          ctx.globalCompositeOperation = 'lighter';
          this.glow(sp.soft.warm, cx, y, Math.min(cw, pitch) * .9, (.1 + .06 * beat) * fresh);
        }
        ctx.globalCompositeOperation = 'lighter';
        // the needle on its thread at the edge of the sewn part
        const fx = this.x0 + level * cw + 1, calm = clamp01(1 - rest), speed = mix(1500, 400, fight);
        const cycle = reduced ? 0 : ((t / speed + i * .37) % 1 + 1) % 1, lift = Math.pow(Math.sin(Math.PI * cycle), 2) * calm;
        const show = lit * (1 - ready) * (1 - boost), lean = mix(.5, 1.22, calm), len = Math.max(34, Math.min(54, pitch * .6));
        const reach = level < N - .001 ? cw * .15 : 14 + end.r * .4, roam = reduced ? 0 : calm;
        const tip = {x: fx + reach + roam * Math.sin(t / 2300 + i * 1.3) * cw * .03 + lift * 3, y: y + roam * Math.sin(t / 1700 + i * 2.1) * (pitch - 30) * .2 - lift * 12};
        const eye = {x: tip.x + Math.cos(lean) * len, y: tip.y - Math.sin(lean) * len};
        if (fight > 0) {
          const stab = reduced ? 0 : Math.pow(1 - lift, 10);
          this.glow(sp.soft.red, cx, y, cw * .62, (.26 + .1 * beat) * fight * lit);
          this.glow(sp.spike, tip.x, tip.y, 44 * stab, .9 * stab * fight * lit);
          if (!reduced) for (let e = 0; e < 3; e++) {
            const q = ((t / 480 + e / 3 + i * .3) % 1 + 1) % 1;
            this.glow(sp.glow.red, tip.x + q * 26 * Math.cos(e * 2.1 + i), tip.y - q * 22 * Math.abs(Math.sin(e * 2.1 + 1)), 2.2, (1 - q) * .9 * fight * lit);
          }
        }
        if (loot > 0) {
          this.glow(sp.soft.gold, cx, y, cw * .6, (.2 + .08 * beat) * loot * lit);
          for (let e = 0; e < 4; e++) {
            const tw = reduced ? (e ? 0 : .5) : Math.pow(Math.max(0, Math.sin(t / 560 + e * 1.7 + i)), 6);
            this.glow(sp.spikeGold, cx + (e - 1.5) * cw * .2, y + (e % 2 ? .2 : -.2) * (pitch - 20), 26 * tw, tw * loot * lit);
          }
        }
        if (rest > 0) this.glow(sp.soft.ember, cx, y, cw * .6, (.2 + .1 * (reduced ? .5 : .5 + .5 * Math.sin(t / 1500 + i))) * rest * lit);
        if (show > 0) {
          const slack = {x: mix(fx, eye.x, .5) + 4, y: mix(y, eye.y, .5) + 8 + 10 * (1 - lift)};
          ctx.globalCompositeOperation = 'source-over'; ctx.lineCap = 'round';
          for (const [dx, dy, width, color, alpha] of [[1.6, 2.4, 2.8, 'rgb(0,0,0)', .42], [0, 0, 2, rgb(c, 1.04), 1], [-.3, -.5, .7, rgb(c, 1, [255, 255, 255], .6), .75]]) {
            ctx.globalAlpha = alpha * show; ctx.strokeStyle = color; ctx.lineWidth = width;
            ctx.beginPath(); ctx.moveTo(fx + dx, y + dy); ctx.quadraticCurveTo(slack.x + dx, slack.y + dy, eye.x - 2 + dx, eye.y + 2 + dy);
            ctx.quadraticCurveTo(eye.x + 9 + dx, eye.y + 9 + dy, eye.x + 6 + dx, eye.y + 19 + dy); ctx.stroke();
          }
          const nx = Math.sin(lean) * 1.8, ny = Math.cos(lean) * 1.8;
          ctx.globalAlpha = .4 * show; ctx.fillStyle = 'rgb(0,0,0)'; poly(ctx, [tip.x + 4, tip.y + 6, eye.x + 4 + nx, eye.y + 6 + ny, eye.x + 4 - nx, eye.y + 6 - ny]);
          ctx.globalAlpha = show; ctx.fillStyle = 'rgb(150,162,180)'; poly(ctx, [tip.x, tip.y, eye.x + nx, eye.y + ny, eye.x - nx, eye.y - ny]); oval(ctx, eye.x, eye.y, 1.8);
          ctx.strokeStyle = 'rgb(250,252,255)'; ctx.lineWidth = 1.1; ctx.beginPath(); ctx.moveTo(tip.x + 1, tip.y - .8); ctx.lineTo(eye.x - nx * .5, eye.y - ny * .5); ctx.stroke();
          ctx.strokeStyle = 'rgb(20,24,32)'; ctx.lineWidth = 1.1; ctx.beginPath(); ctx.moveTo(eye.x - Math.cos(lean) * 6.4, eye.y + Math.sin(lean) * 6.4); ctx.lineTo(eye.x - Math.cos(lean) * 2, eye.y + Math.sin(lean) * 2); ctx.stroke();
          ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'lighter';
          const glint = reduced ? 0 : Math.pow(Math.max(0, Math.sin(t / 760 + i * 2.1)), 14);
          this.glow(sp.spike, mix(tip.x, eye.x, .6), mix(tip.y, eye.y, .6), 20 * glint, glint * show);
          this.glow(this.tint[i], tip.x, tip.y, 34, .3 * show);
        }
        // the light that has just woken the register
        const since = this.landedFor(i);
        if (since >= 0 && since < 1500 && !reduced) {
          const fl = 1 - easeOut(since / 1500);
          this.glow(sp.glow.white, this.x0, y, 20 + 90 * fl, fl);
          this.glow(sp.spike, this.x0, y, 40 + 150 * fl, .8 * fl);
          this.glow(sp.soft.warm, mix(L, R, .5), y, 700, .1 * fl);
        }
        // a ready player: the campaign sign in the medallion is sewn in gold
        if (ready > 0) {
          const size = end.r * 1.12, pulse = 1 + (reduced ? 0 : .07 * Math.sin(t / 1500 + i)) + .3 * boost, run = Math.sin(Math.PI * ready);
          this.glow(sp.glow.gold, end.x, y, end.r * 1.9 * pulse, .42 * ready * lit);
          ctx.globalCompositeOperation = 'source-over';
          for (const part of this.signPaths(end.x, y, size)) this.line(part, size * .12, 'rgb(22,14,6)', .8 * ready * lit);
          for (const part of this.signPaths(end.x, y, size)) this.line(part, size * .074, 'rgb(246,200,98)', ready * lit);
          ctx.globalCompositeOperation = 'lighter';
          for (const part of this.signPaths(end.x, y, size)) this.line(part, size * .026, 'rgb(255,248,226)', .9 * ready * lit);
          if (run > .01 && !reduced) for (const dy of [-pitch / 2, pitch / 2]) {          // a gleam runs along the gold of the register
            this.glow(sp.spikeGold, mix(L + 16, R - 16, ready), y + dy, 60, .8 * run);
            this.glow(sp.soft.gold, mix(L + 16, R - 16, ready), y + dy, 130, .3 * run);
          }
          if (boost > 0) {
            this.glow(sp.spikeGold, end.x, y, end.r * 1.7 * boost, .5 * boost);
            if (!reduced) for (let e = 0; e < 3; e++) {
              const q = ((t / 1900 + e / 3 + i * .21) % 1 + 1) % 1;
              this.glow(sp.glow.gold, end.x + Math.sin(q * 7 + e * 2.3 + i) * 16, y - q * 70, 2.4, Math.sin(Math.PI * q) * .9 * boost);
              this.glow(sp.spikeGold, mix(L + 16, R - 16, ((t / 2600 + e / 3 + i * .13) % 1 + 1) % 1), y + (e % 2 ? -1 : 1) * pitch / 2, 34, .5 * boost);
            }
          }
        }
        ctx.globalAlpha = 1;
      });
      ctx.restore();
    }
  }

  Scene.registerRoom('frieze', {name: 'Вышитый фриз', create: scene => new FriezeRoom(scene)});
})();
