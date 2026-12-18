/* Intro «Ткацкий стан»: a weaver's room by candlelight, a tall loom with bare warp. Every player owns a piece
   of the cloth. The room lives before anyone has come: a spinning wheel turns by itself, a cat plays with a
   ball of yarn, hanks sway under the ceiling, light runs over the warp, the candles bow in the draught.
   An arrival: a shuttle with thread of the player's colour flies in and weaves their piece pass
   by pass — the field in their colour and a rosette, which lies aside from the sign, so that it cannot be guessed. When the whole party is here, the parts of
   the campaign sign are embroidered in ivory over the cloth, each from its player's place outwards, one after
   another. The finale: the warp is cut, the loom sinks into the dark, the tapestry hangs on its rod and the
   sign is embroidered over in gold. */
(function () {
  'use strict';
  const Scene = window.RitualScene, Geo = window.RitualGeo, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng, canvas, beat} = kit;
  const T = Scene.timing, F = Scene.beats;
  const SCALE = .9, CY = -36;                                         // the sign on the cloth
  const COLS = 96, ROWS = 112, CW = 6, RH = 4.5;                       // the cloth: warp threads, weft rows, their pitch
  const X0 = -COLS * CW / 2, Y0 = CY - ROWS * RH / 2, WIDE = COLS * CW, TALL = ROWS * RH, YB = Y0 + TALL;
  const BEAM_TOP = -366, BEAM_BOTTOM = 292, POST = 330, FLOOR = 408;
  const SCONCES = [[-690, -330], [690, -330]];
  const WHEEL = {x: -464, y: FLOOR - 62, r: 50, top: FLOOR - 146}, CAT = {x: 474, y: FLOOR + 12};
  const WEAVE = 1750, PASSES = 9;                                      // one piece: how long it is woven and in how many passes
  const STITCH = 950;                                                  // a part of the sign: how long it is embroidered
  const IVORY = [238, 228, 198], LINEN = 'rgb(226,214,186)';
  const onCloth = p => ({x: p.x * SCALE, y: CY + (p.y + 2) * SCALE});
  const rgb = (c, k = 1) => `rgb(${Math.min(255, Math.round(c[0] * k))},${Math.min(255, Math.round(c[1] * k))},${Math.min(255, Math.round(c[2] * k))})`;

  function round(ctx, x, y, w, h, r) {
    r = Math.max(0, Math.min(r, w / 2, h / 2));
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  class LoomIntro extends kit.IntroBase {
    constructor(scene) {
      super(scene);
      this.signLead = T.charge + WEAVE;
      const n = scene.players.length, rand = rng(6577 + n);
      const stars = this.stars = scene.geo.pts.map(p => onCloth({x: p.sx, y: p.sy}));
      this.thread = scene.players.map((_, i) => HUES[i % HUES.length].map(v => Math.round(v * .6 + 12)));
      this.tint = scene.players.map((_, i) => ({glow: kit.glowSprite(HUES[i % HUES.length])}));
      // Whose is every stitch: the piece of a player is what lies nearest to their place in the sign.
      this.owner = new Uint8Array(COLS * ROWS);
      this.box = stars.map(() => ({c0: COLS, c1: -1, r0: ROWS, r1: -1}));
      for (let row = 0; row < ROWS; row++) for (let col = 0; col < COLS; col++) {
        const x = X0 + (col + .5) * CW, y = Y0 + (row + .5) * RH;
        let best = 0, near = Infinity;
        for (let i = 0; i < n; i++) { const d = (stars[i].x - x) ** 2 + (stars[i].y - y) ** 2; if (d < near) { near = d; best = i; } }
        this.owner[row * COLS + col] = best;
        const b = this.box[best];
        b.c0 = Math.min(b.c0, col); b.c1 = Math.max(b.c1, col); b.r0 = Math.min(b.r0, row); b.r1 = Math.max(b.r1, row);
      }
      // How far every stitch is from the lines of the sign.
      this.ink = new Float32Array(COLS * ROWS).fill(99);
      for (const line of Geo.lines(scene.geo, onCloth, 3)) for (const p of line) {
        const c = Math.floor((p.x - X0) / CW), r = Math.floor((p.y - Y0) / RH);
        for (let row = Math.max(0, r - 3); row <= Math.min(ROWS - 1, r + 3); row++) for (let col = Math.max(0, c - 3); col <= Math.min(COLS - 1, c + 3); col++) {
          const d = Math.hypot(X0 + (col + .5) * CW - p.x, Y0 + (row + .5) * RH - p.y), k = row * COLS + col;
          if (d < this.ink[k]) this.ink[k] = d;
        }
      }
      const cells = Geo.voronoi(stars, [{x: X0, y: Y0}, {x: X0 + WIDE, y: Y0}, {x: X0 + WIDE, y: YB}, {x: X0, y: YB}]), stitch = p => ({col: Math.floor((p.x - X0) / CW), row: Math.floor((p.y - Y0) / RH)});
      const open = (x, y) => Math.abs(x) < WIDE / 2 - 54 && Math.abs(y - CY) < TALL / 2 - 52;      // off the border of the cloth
      this.seat = Geo.marks(cells.map(poly => Geo.spots(poly, 34, open)), stars, Geo.lines(scene.geo, onCloth, 8), 3301 + n).map(stitch);
      this.marks = this.seat.map(p => ({x: X0 + (p.col + .5) * CW, y: Y0 + (p.row + .5) * RH}));      // the rosettes
      this.node = stars.map(stitch);                                                                   // the places in the sign
      // The shuttle of the left pieces comes from the left, of the right ones — from the right.
      this.first = this.box.map(b => (b.c0 + b.c1 + 1) / 2 < COLS / 2 ? 1 : -1);
      this.tassels = Array.from({length: COLS}, () => ({dx: (rand() - .5) * 3, len: 15 + rand() * 9}));
      this.motes = Array.from({length: 28}, () => ({x: (rand() * 2 - 1) * 780, y: (rand() * 2 - 1) * 420, v: 3 + rand() * 6, p: rand() * TAU, size: .6 + rand() * 1.1}));
      this.drop = 0;
      this.turn = 0;                                                  // of the spinning wheel
      const own = rng(4409), wool = this.thread.map(c => c.map(v => v * 1.02)).concat([[158, 146, 118], [126, 70, 46], [92, 88, 104]]);
      this.hanks = [-1, 1].flatMap(side => Array.from({length: 6}, (_, k) => ({x: side * (424 + k * 35 + own() * 8), len: 58 + own() * 34, color: wool[Math.floor(own() * wool.length)], p: own() * TAU, v: 1300 + own() * 700})));
      this.haze = Array.from({length: 5}, (_, k) => ({x: own() * 2400, y: -260 + own() * 560, w: 520 + own() * 300, h: 150 + own() * 80, v: (k % 2 ? 1 : -1) * (6 + own() * 8), a: .08 + own() * .06, p: own() * TAU}));
      this.sprites.dust = kit.mistSprite([232, 170, 108], 41);
    }

    // The wheel turns by itself; while somebody's piece is being woven it hurries.
    step(dt) {
      if (this.scene.reduced) return;
      const busy = this.scene.players.some((_, i) => { const age = this.age(i); return age > 0 && age < T.charge + WEAVE; });
      this.pace = mix(this.pace || .0011, busy ? .0052 : .0011 + .0005 * Math.sin(this.scene.time / 2300), Math.min(1, dt / 400));
      this.turn += dt * this.pace;
    }

    place(p) { const m = onCloth(p); return this.px(m.x, m.y + this.drop); }
    focus() { return this.place(this.scene.geo.focus); }
    lights() { return this.starsPx.map(p => ({x: p.x, y: p.y})); }

    layout() {
      const s = this.scene;
      this.o = this.px(0, 0);
      this.k = s.unit * s.ratio;
      this.starsPx = this.stars.map(p => this.px(p.x, p.y));
      this.marksPx = this.marks.map(p => this.px(p.x, p.y));
      this.anchors = this.columns(this.marks, POST + 172, CY - 222, CY + 200).map(a => ({...this.px(a.x, a.y), ux: a.ux, uy: a.uy}));
      s.title.style.top = 'calc(50% + var(--ru) * 332px)';      // the name of the campaign goes under the cloth
      this.back = this.paintBack();
      this.cloth = this.box.map((_, i) => this.paintPiece(i));
      this.signCloth = this.box.map((_, i) => this.paintPiece(i, true));
    }

    // ---- Painted once -------------------------------------------------------------------------------
    paintBack() {
      const s = this.scene, u = s.unit, sheet = this.sheet(), ctx = sheet.ctx, rand = rng(1933), n = s.players.length;
      const X = s.width / 2 / u + 2, Y = s.height / 2 / u + 2;
      ctx.save();
      ctx.translate(s.cx, s.cy); ctx.scale(u, u);
      ctx.lineJoin = 'round';
      // The wall of boards and the floor.
      ctx.fillStyle = '#120c08'; ctx.fillRect(-X, -Y, X * 2, Y * 2);
      for (let x = -X - rand() * 60; x < X;) {
        const w = 72 + rand() * 54, tone = 25 + rand() * 12, board = ctx.createLinearGradient(x, 0, x + w, 0);
        board.addColorStop(0, rgb([tone * 1.18, tone * .8, tone * .52])); board.addColorStop(1, rgb([tone * .96, tone * .64, tone * .4]));
        ctx.fillStyle = board; ctx.fillRect(x, -Y, w - 2.6, Y + FLOOR);
        ctx.strokeStyle = 'rgba(0,0,0,.2)'; ctx.lineWidth = .9;
        for (let j = 0; j < 6; j++) {
          const gx = x + 5 + rand() * (w - 12), gy = -Y + rand() * (Y + FLOOR), len = 90 + rand() * 260;
          ctx.beginPath(); ctx.moveTo(gx, gy); ctx.quadraticCurveTo(gx + (rand() - .5) * 9, gy + len / 2, gx + (rand() - .5) * 4, gy + len); ctx.stroke();
        }
        if (rand() < .45) {
          const kx = x + 14 + rand() * (w - 30), ky = -Y + rand() * (Y + FLOOR - 40);
          ctx.fillStyle = 'rgba(0,0,0,.34)'; ctx.beginPath(); ctx.ellipse(kx, ky, 4.5, 7.5, 0, 0, TAU); ctx.fill();
          ctx.beginPath(); ctx.ellipse(kx, ky, 8, 13, 0, 0, TAU); ctx.stroke();
        }
        x += w;
      }
      const floor = ctx.createLinearGradient(0, FLOOR, 0, FLOOR + 220);
      floor.addColorStop(0, '#22160c'); floor.addColorStop(1, '#0b0704');
      ctx.fillStyle = floor; ctx.fillRect(-X, FLOOR, X * 2, Y - FLOOR + 2);
      ctx.strokeStyle = 'rgba(0,0,0,.45)'; ctx.lineWidth = 1.4;
      for (let k = -30; k <= 30; k++) { ctx.beginPath(); ctx.moveTo(k * 78, FLOOR); ctx.lineTo(k * 78 + k * 30 * (Y - FLOOR) / 60, Y); ctx.stroke(); }
      ctx.fillStyle = '#0a0604'; ctx.fillRect(-X, FLOOR - 8, X * 2, 9);
      ctx.fillStyle = 'rgba(255,214,170,.06)'; ctx.fillRect(-X, FLOOR - 8, X * 2, 1.4);
      ctx.globalCompositeOperation = 'lighter';
      for (const [x, y] of SCONCES) {
        const fx = x + (x < 0 ? 32 : -32), pool = ctx.createRadialGradient(fx, y - 34, 6, fx, y - 10, 600);
        pool.addColorStop(0, 'rgba(255,170,90,.34)'); pool.addColorStop(.3, 'rgba(240,130,60,.13)'); pool.addColorStop(1, 'rgba(200,90,30,0)');
        ctx.fillStyle = pool; ctx.fillRect(-X, -Y, X * 2, Y * 2);
      }
      ctx.globalCompositeOperation = 'source-over';

      // The loom: its shadow, two posts, two beams.
      ctx.fillStyle = 'rgba(0,0,0,.3)'; round(ctx, -POST - 14, BEAM_TOP - 40, POST * 2 + 60, FLOOR - BEAM_TOP + 40, 12); ctx.fill();
      const timber = (x, y, w, h, upright) => {
        const g = upright ? ctx.createLinearGradient(x, 0, x + w, 0) : ctx.createLinearGradient(0, y, 0, y + h);
        g.addColorStop(0, '#6d4a26'); g.addColorStop(.35, '#553618'); g.addColorStop(1, '#2f1d0c');
        ctx.fillStyle = g; round(ctx, x, y, w, h, 4); ctx.fill();
        ctx.strokeStyle = 'rgba(0,0,0,.26)'; ctx.lineWidth = .9;
        for (let j = 0, count = Math.round(Math.max(w, h) / 26); j < count; j++) {
          const a = rand(), b = 4 + rand() * (Math.min(w, h) - 8), len = 30 + rand() * 80;
          ctx.beginPath();
          if (upright) { ctx.moveTo(x + b, y + a * h); ctx.lineTo(x + b + rand() - .5, Math.min(y + h, y + a * h + len)); } else { ctx.moveTo(x + a * w, y + b); ctx.lineTo(Math.min(x + w, x + a * w + len), y + b + rand() - .5); }
          ctx.stroke();
        }
        ctx.fillStyle = 'rgba(255,220,170,.1)'; ctx.fillRect(x + 2, y + 1, upright ? 1.6 : w - 4, upright ? h - 2 : 1.6);
      };
      for (const side of [-1, 1]) {
        timber(side * POST - 21, BEAM_TOP - 58, 42, FLOOR - BEAM_TOP + 58, true);
        timber(side * POST - 44, FLOOR - 24, 88, 24, false);          // the foot
        timber(side * POST - 27, BEAM_TOP - 70, 54, 16, false);       // the cap
      }
      timber(-POST - 21, -322, POST * 2 + 42, 9, false);              // the rod of the heddles
      for (const y of [BEAM_TOP, BEAM_BOTTOM]) {
        timber(-POST - 46, y - 19, POST * 2 + 92, 38, false);
        for (const side of [-1, 1]) {      // pegs that turn the beam
          ctx.fillStyle = '#2c1a0b'; ctx.beginPath(); ctx.arc(side * (POST + 46), y, 22, 0, TAU); ctx.fill();
          ctx.strokeStyle = '#6d4a26'; ctx.lineWidth = 3;
          for (let k = 0; k < 4; k++) { const a = k * Math.PI / 4 + .3; ctx.beginPath(); ctx.moveTo(side * (POST + 46) - Math.cos(a) * 20, y - Math.sin(a) * 20); ctx.lineTo(side * (POST + 46) + Math.cos(a) * 20, y + Math.sin(a) * 20); ctx.stroke(); }
          ctx.fillStyle = '#5a3a1c'; ctx.beginPath(); ctx.arc(side * (POST + 46), y, 6, 0, TAU); ctx.fill();
        }
        // linen wound on the beam
        const wound = ctx.createLinearGradient(0, y - 22, 0, y + 22);
        wound.addColorStop(0, '#d8cba6'); wound.addColorStop(.4, '#b9aa84'); wound.addColorStop(1, '#5c523c');
        ctx.fillStyle = wound; round(ctx, X0 - 6, y - 22, WIDE + 12, 44, 9); ctx.fill();
        ctx.strokeStyle = 'rgba(60,48,26,.4)'; ctx.lineWidth = .8;
        ctx.beginPath(); for (let col = 0; col <= COLS; col++) { ctx.moveTo(X0 + col * CW, y - 21); ctx.lineTo(X0 + col * CW, y + 21); } ctx.stroke();
      }
      // Loops of the heddles.
      ctx.strokeStyle = 'rgba(226,214,186,.4)'; ctx.lineWidth = .9;
      ctx.beginPath(); for (let col = 0; col < COLS; col += 2) { const x = X0 + (col + .5) * CW; ctx.moveTo(x, -313); ctx.lineTo(x + 2.5, -302); ctx.lineTo(x, -291); } ctx.stroke();

      // Behind the warp hangs a blank sheet the size of the cloth; over it — the bare warp.
      ctx.fillStyle = 'rgba(214,196,150,.07)'; ctx.fillRect(X0, Y0, WIDE, TALL);
      ctx.strokeStyle = 'rgba(214,196,150,.16)'; ctx.lineWidth = 1.2; ctx.strokeRect(X0 + 22, Y0 + 22, WIDE - 44, TALL - 44);
      ctx.globalAlpha = 1;
      for (const p of this.marks) {       // the places that wait for their weavers
        ctx.fillStyle = '#17100a'; ctx.strokeStyle = 'rgba(214,196,150,.4)'; ctx.lineWidth = 1.6;
        ctx.beginPath(); ctx.moveTo(p.x, p.y - 17); ctx.lineTo(p.x + 17, p.y); ctx.lineTo(p.x, p.y + 17); ctx.lineTo(p.x - 17, p.y); ctx.closePath(); ctx.fill(); ctx.stroke();
        ctx.fillStyle = 'rgba(214,196,150,.4)'; ctx.beginPath(); ctx.arc(p.x, p.y, 2.6, 0, TAU); ctx.fill();
      }
      ctx.lineCap = 'butt';
      for (let col = 0; col < COLS; col++) {
        const x = X0 + (col + .5) * CW;
        ctx.strokeStyle = col % 6 ? 'rgba(226,214,186,.42)' : 'rgba(240,230,204,.6)'; ctx.lineWidth = 1.1;
        ctx.beginPath(); ctx.moveTo(x, Y0); ctx.lineTo(x, YB); ctx.stroke();
      }

      // Candles on the wall, baskets of yarn on the floor.
      for (const [x, y] of SCONCES) {
        const side = x < 0 ? 1 : -1;
        ctx.fillStyle = 'rgba(0,0,0,.34)'; round(ctx, x - 9 - side * 5, y - 2, 18, 66, 5); ctx.fill();
        ctx.fillStyle = '#17120e'; round(ctx, x - 9, y - 6, 18, 62, 5); ctx.fill();
        ctx.strokeStyle = 'rgba(255,196,130,.3)'; ctx.lineWidth = 1.1; round(ctx, x - 8, y - 5, 16, 60, 4); ctx.stroke();
        ctx.fillStyle = 'rgba(255,196,130,.34)';
        for (const dy of [2, 48]) { ctx.beginPath(); ctx.arc(x, y + dy, 1.8, 0, TAU); ctx.fill(); }
        ctx.strokeStyle = '#17120e'; ctx.lineWidth = 4.6; ctx.lineCap = 'round';
        ctx.beginPath(); ctx.moveTo(x, y + 40); ctx.quadraticCurveTo(x + side * 30, y + 46, x + side * 32, y + 22); ctx.stroke();
        ctx.strokeStyle = 'rgba(255,196,130,.26)'; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(x + side * 4, y + 39); ctx.quadraticCurveTo(x + side * 27, y + 43, x + side * 30, y + 24); ctx.stroke();
        ctx.fillStyle = '#17120e'; ctx.beginPath(); ctx.ellipse(x + side * 32, y + 20, 14, 4.4, 0, 0, TAU); ctx.fill();
        ctx.fillStyle = 'rgba(255,196,130,.3)'; ctx.beginPath(); ctx.ellipse(x + side * 32, y + 19, 12, 2.2, 0, Math.PI, TAU); ctx.fill();
        const wax = ctx.createLinearGradient(x + side * 32 - 7, 0, x + side * 32 + 7, 0);
        wax.addColorStop(0, '#f6ecd0'); wax.addColorStop(1, '#b5a47c');
        ctx.fillStyle = wax; ctx.fillRect(x + side * 32 - 6.5, y - 22, 13, 41);
        ctx.fillStyle = '#1d140b'; ctx.fillRect(x + side * 32 - .8, y - 27, 1.6, 6);
      }
      // The stand of the spinning wheel and its distaff with wool.
      ctx.fillStyle = 'rgba(0,0,0,.4)'; ctx.beginPath(); ctx.ellipse(WHEEL.x, FLOOR + 10, 62, 8, 0, 0, TAU); ctx.fill();
      ctx.strokeStyle = '#3d260f'; ctx.lineWidth = 8; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(WHEEL.x - 40, FLOOR + 8); ctx.lineTo(WHEEL.x - 9, WHEEL.top); ctx.moveTo(WHEEL.x + 40, FLOOR + 8); ctx.lineTo(WHEEL.x + 9, WHEEL.top); ctx.moveTo(WHEEL.x - 30, WHEEL.top); ctx.lineTo(WHEEL.x + 30, WHEEL.top); ctx.stroke();
      ctx.strokeStyle = 'rgba(255,206,146,.22)'; ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.moveTo(WHEEL.x - 42, FLOOR + 5); ctx.lineTo(WHEEL.x - 12, WHEEL.top); ctx.moveTo(WHEEL.x - 30, WHEEL.top - 3); ctx.lineTo(WHEEL.x + 30, WHEEL.top - 3); ctx.stroke();
      ctx.strokeStyle = '#4a2f15'; ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(WHEEL.x + 25, WHEEL.top); ctx.lineTo(WHEEL.x + 25, WHEEL.top - 50); ctx.stroke();
      const tuft = ctx.createRadialGradient(WHEEL.x + 20, WHEEL.top - 46, 2, WHEEL.x + 25, WHEEL.top - 38, 26);
      tuft.addColorStop(0, '#d9ccaa'); tuft.addColorStop(1, '#6f6248');
      ctx.fillStyle = tuft; ctx.beginPath(); ctx.ellipse(WHEEL.x + 25, WHEEL.top - 36, 12, 23, 0, 0, TAU); ctx.fill();
      ctx.strokeStyle = 'rgba(70,56,32,.5)'; ctx.lineWidth = 1;
      for (let j = -2; j <= 2; j++) { ctx.beginPath(); ctx.moveTo(WHEEL.x + 25 + j * 3, WHEEL.top - 57); ctx.quadraticCurveTo(WHEEL.x + 25 + j * 6, WHEEL.top - 36, WHEEL.x + 25 + j * 2.6, WHEEL.top - 15); ctx.stroke(); }
      for (const side of [-1, 1]) {      // the rails for the hanks
        ctx.strokeStyle = '#3d260f'; ctx.lineWidth = 6; ctx.beginPath(); ctx.moveTo(side * 406, -432); ctx.lineTo(side * 624, -432); ctx.stroke();
        ctx.strokeStyle = 'rgba(255,206,146,.2)'; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(side * 406, -434.4); ctx.lineTo(side * 624, -434.4); ctx.stroke();
      }
      const yarns = this.thread.map(c => c.map(v => v * 1.15)).concat([[150, 138, 110], [120, 64, 40], [86, 80, 96]]);
      [-610, 610].forEach((bx, side) => {
        const by = FLOOR + 6;
        [[-34, -50, 22], [8, -56, 25], [42, -46, 20], [-12, -80, 21], [26, -86, 19]].forEach(([dx, dy, r], k) => {      // balls of yarn
          const c = yarns[(k * 2 + side) % yarns.length], ball = ctx.createRadialGradient(bx + dx - r * .3, by + dy - r * .35, 1, bx + dx, by + dy, r);
          ball.addColorStop(0, rgb(c, 1.3)); ball.addColorStop(1, rgb(c, .5));
          ctx.fillStyle = ball; ctx.beginPath(); ctx.arc(bx + dx, by + dy, r, 0, TAU); ctx.fill();
          ctx.strokeStyle = 'rgba(0,0,0,.2)'; ctx.lineWidth = 1;
          for (let j = -2; j <= 2; j++) { ctx.beginPath(); ctx.ellipse(bx + dx, by + dy, r, Math.max(1, Math.abs(j) * r * .36 + 1.5), k * .9 + .4, 0, TAU); ctx.stroke(); }
        });
        const wicker = ctx.createLinearGradient(bx - 70, 0, bx + 70, 0);       // the basket
        wicker.addColorStop(0, '#4a3016'); wicker.addColorStop(.5, '#7a5226'); wicker.addColorStop(1, '#3a2410');
        ctx.fillStyle = wicker;
        ctx.beginPath(); ctx.moveTo(bx - 72, by - 44); ctx.lineTo(bx + 72, by - 44); ctx.lineTo(bx + 58, by); ctx.lineTo(bx - 58, by); ctx.closePath(); ctx.fill();
        ctx.save(); ctx.clip();
        ctx.strokeStyle = 'rgba(0,0,0,.36)'; ctx.lineWidth = 1.6;
        for (let yy = by - 38; yy < by; yy += 8) { ctx.beginPath(); ctx.moveTo(bx - 76, yy); ctx.lineTo(bx + 76, yy); ctx.stroke(); }
        for (let xx = bx - 70; xx < bx + 74; xx += 13) { ctx.beginPath(); ctx.moveTo(xx, by - 44); ctx.lineTo(xx + (xx - bx) * -.12, by); ctx.stroke(); }
        ctx.restore();
        ctx.strokeStyle = '#8a5e2c'; ctx.lineWidth = 6; ctx.lineCap = 'round';
        ctx.beginPath(); ctx.moveTo(bx - 74, by - 45); ctx.lineTo(bx + 74, by - 45); ctx.stroke();
      });
      ctx.restore();
      const far = Math.hypot(s.width, s.height) / 2, dim = ctx.createRadialGradient(s.cx, s.cy, far * .42, s.cx, s.cy, far);
      dim.addColorStop(0, 'rgba(4,2,0,0)'); dim.addColorStop(1, 'rgba(4,2,0,.74)');
      ctx.fillStyle = dim; ctx.fillRect(0, 0, s.width, s.height);
      return sheet;
    }

    // The piece of player i, stitch by stitch: the border of the cloth, the field in the player's colour
    // with a small diamond pattern, a rosette on the player's place. With `sign` — only the player's part of
    // the sign in ivory with a dark edge, embroidered over the piece later.
    paintPiece(i, sign = false) {
      const k = this.k, b = this.box[i], cols = b.c1 - b.c0 + 1, rows = b.r1 - b.r0 + 1, base = this.thread[i], seat = this.seat[i], node = this.node[i];
      const c = canvas(Math.max(2, Math.ceil(cols * CW * k)), Math.max(2, Math.ceil(rows * RH * k))), ctx = c.getContext('2d');
      ctx.setTransform(k, 0, 0, k, 0, 0);
      for (let row = b.r0; row <= b.r1; row++) {
        const dye = 1 + (((row * 2654435761) >>> 0) % 100 / 100 - .5) * .09;       // yarn is never dyed evenly
        for (let col = b.c0; col <= b.c1; col++) {
          if (this.owner[row * COLS + col] !== i) continue;
          const x = (col - b.c0) * CW, y = (row - b.r0) * RH, d = this.ink[row * COLS + col];
          const side = Math.min(col, COLS - 1 - col), end = Math.min(row, ROWS - 1 - row), knot = Math.abs(col - seat.col) * CW + Math.abs(row - seat.row) * RH;
          const field = () => rgb(base, dye * (Math.abs((col % 10) - 5) + Math.abs((row % 12) - 6) <= 1 ? 1.24 : 1));
          const star = Math.abs(col - node.col) * CW + Math.abs(row - node.row) * RH;
          let color, ofSign = false;
          if (sign && star <= 21) { color = star <= 5 ? '#e2b44e' : star <= 15.5 ? rgb(IVORY, dye) : rgb(base, .46); ofSign = true; }
          else if (sign && d < 8.6) { color = d < 5.2 ? rgb(IVORY, dye * .98) : rgb(base, .5); ofSign = true; }
          else if (side === 0 || end === 0) color = '#2a1512';
          else if (side < 4 || end < 5) color = (side === 3 && end >= 4) || (end === 4 && side >= 3) ? '#b48a3c' : ((col >> 1) + (row >> 1)) % 2 ? '#7c2c24' : '#caa65c';
          else if (knot <= 6) color = rgb(base, .5);                                   // the rosette: a lighter yarn of the same colour, ivory is kept for the sign
          else if (knot <= 19.5) color = rgb(base.map(v => mix(v, 235, .42)), dye);
          else if (knot <= 25.5) color = rgb(base, .46);
          else color = field();
          if (sign && !ofSign) continue;
          ctx.fillStyle = color; ctx.fillRect(x, y, CW + .3, RH + .3);
          if ((col + row) & 1) {       // here the warp lies over the weft
            ctx.fillStyle = 'rgba(0,0,0,.14)'; ctx.fillRect(x, y, CW, RH);
            ctx.fillStyle = 'rgba(232,220,190,.13)'; ctx.fillRect(x + CW / 2 - .7, y, 1.4, RH);
          }
          ctx.fillStyle = 'rgba(255,255,255,.07)'; ctx.fillRect(x, y, CW, .8);
          ctx.fillStyle = 'rgba(0,0,0,.16)'; ctx.fillRect(x, y + RH - .8, CW, .8);
        }
      }
      // The cloth is not a board: soft folds across it, candlelight from above.
      ctx.globalCompositeOperation = 'source-atop';
      const fold = ctx.createLinearGradient(-b.c0 * CW, 0, (COLS - b.c0) * CW, 0);
      [[0, '0,0,0,.24'], [.05, '0,0,0,0'], [.2, '0,0,0,.09'], [.34, '255,232,196,.07'], [.5, '0,0,0,.08'], [.66, '255,232,196,.07'], [.8, '0,0,0,.09'], [.95, '0,0,0,0'], [1, '0,0,0,.24']]
        .forEach(([at, tone]) => fold.addColorStop(at, `rgba(${tone})`));
      ctx.fillStyle = fold; ctx.fillRect(0, 0, cols * CW, rows * RH);
      const fall = ctx.createLinearGradient(0, -b.r0 * RH, 0, (ROWS - b.r0) * RH);
      fall.addColorStop(0, 'rgba(255,226,180,.1)'); fall.addColorStop(.35, 'rgba(0,0,0,0)'); fall.addColorStop(1, 'rgba(0,0,0,.24)');
      ctx.fillStyle = fall; ctx.fillRect(0, 0, cols * CW, rows * RH);
      ctx.globalCompositeOperation = 'source-over';
      return c;
    }

    // Stitches [cA, cB) × [rA, rB) of the piece of player i (or of their part of the sign), laid where they belong.
    crop(i, cA, rA, cB, rB, sheet = this.cloth) {
      if (cB - cA <= 0 || rB - rA <= 0) return;
      const b = this.box[i], k = this.k;
      this.ctx.drawImage(sheet[i], (cA - b.c0) * CW * k, (rA - b.r0) * RH * k, (cB - cA) * CW * k, (rB - rA) * RH * k, X0 + cA * CW, Y0 + rA * RH, (cB - cA) * CW, (rB - rA) * RH);
    }

    shuttle(x, y, i, alpha) {
      const ctx = this.ctx, wood = ctx.createLinearGradient(0, y - 9, 0, y + 9);
      wood.addColorStop(0, '#d09a54'); wood.addColorStop(1, '#6a4420');
      ctx.globalAlpha = alpha;
      ctx.fillStyle = wood; ctx.strokeStyle = '#2f1a0a'; ctx.lineWidth = 1.3;
      ctx.beginPath(); ctx.moveTo(x - 29, y); ctx.quadraticCurveTo(x - 13, y - 9.5, x, y - 9.5); ctx.quadraticCurveTo(x + 13, y - 9.5, x + 29, y);
      ctx.quadraticCurveTo(x + 13, y + 9.5, x, y + 9.5); ctx.quadraticCurveTo(x - 13, y + 9.5, x - 29, y); ctx.fill(); ctx.stroke();
      ctx.fillStyle = rgb(this.thread[i], 1.35); round(ctx, x - 13, y - 4.4, 26, 8.8, 3.6); ctx.fill();
      ctx.strokeStyle = 'rgba(0,0,0,.25)'; ctx.lineWidth = .8;
      ctx.beginPath(); for (let dx = -9; dx <= 9; dx += 3.6) { ctx.moveTo(x + dx, y - 4); ctx.lineTo(x + dx + 1.4, y + 4); } ctx.stroke();
      ctx.globalAlpha = 1;
    }

    // ---- The room lives -------------------------------------------------------------------------------
    // 0…1: now and then a draught goes through the room.
    draught() {
      const b = beat(this.scene.time, 12000, 9);
      return this.scene.reduced || b.ms <= 0 || b.ms > 2200 ? 0 : Math.sin(Math.PI * b.ms / 2200);
    }

    // Shadows of the posts on the wall: they breathe with the flames.
    shadows(light) {
      const ctx = this.ctx;
      for (const side of [-1, 1]) {
        const x = side * (POST + 21), far = x + side * (62 + light * 22), g = ctx.createLinearGradient(x, 0, far, 0);
        g.addColorStop(0, 'rgba(0,0,0,.5)'); g.addColorStop(.6, 'rgba(0,0,0,.26)'); g.addColorStop(1, 'rgba(0,0,0,0)');
        ctx.fillStyle = g; ctx.fillRect(Math.min(x, far), BEAM_TOP + 22, Math.abs(far - x), BEAM_BOTTOM - BEAM_TOP - 46);
      }
    }

    hank(h, gust) {
      const ctx = this.ctx, t = this.scene.reduced ? 0 : this.scene.time;
      ctx.save();
      ctx.translate(h.x, -432); ctx.rotate(Math.sin(t / h.v + h.p) * .05 + gust * .16 * Math.sin(t / 310 + h.p));
      ctx.fillStyle = rgb(h.color, .62); ctx.beginPath(); ctx.moveTo(-4, -3); ctx.bezierCurveTo(-13, h.len * .4, -13, h.len * .96, 0, h.len); ctx.bezierCurveTo(13, h.len * .96, 13, h.len * .4, 4, -3); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = rgb(h.color, 1.02); ctx.lineWidth = 1.3; ctx.lineCap = 'round'; ctx.beginPath();
      for (const dx of [-8, -4.5, -1, 3, 6.5]) { ctx.moveTo(dx * .4, 0); ctx.quadraticCurveTo(dx * 1.5, h.len * .55, dx * .5, h.len * .95); }
      ctx.stroke();
      ctx.fillStyle = '#b9a77c'; ctx.fillRect(-6.5, h.len * .22, 13, 4);
      ctx.restore();
    }

    wheel() {
      const ctx = this.ctx, t = this.scene.reduced ? 0 : this.scene.time, {x, y, r, top} = WHEEL, a = this.turn;
      const sway = Math.sin(t / 420) * 4 + Math.sin(t / 1100) * 5;      // the yarn runs to the basket
      ctx.lineCap = 'round';
      ctx.strokeStyle = 'rgba(236,222,186,.72)'; ctx.lineWidth = 1.3;
      ctx.beginPath(); ctx.moveTo(x - 22, top); ctx.quadraticCurveTo(x - 60 + sway, top + 92 + sway, -572, FLOOR - 52); ctx.moveTo(x + 22, top - 22); ctx.quadraticCurveTo(x + 8, top - 8 + sway * .4, x - 12, top); ctx.stroke();
      ctx.strokeStyle = 'rgba(214,196,150,.5)'; ctx.lineWidth = 1.4;    // the drive band
      ctx.beginPath(); ctx.moveTo(x - r + 1, y - 6); ctx.lineTo(x - 7, top); ctx.moveTo(x + r - 1, y - 6); ctx.lineTo(x + 7, top); ctx.stroke();
      ctx.save(); ctx.translate(x, y); ctx.rotate(a);
      ctx.strokeStyle = '#7d542a'; ctx.lineWidth = 3.4; ctx.beginPath();
      for (let k = 0; k < 10; k++) { const q = k / 10 * TAU; ctx.moveTo(Math.cos(q) * 7, Math.sin(q) * 7); ctx.lineTo(Math.cos(q) * (r - 4), Math.sin(q) * (r - 4)); }
      ctx.stroke();
      ctx.fillStyle = '#b07b3e'; for (let k = 0; k < 10; k++) { const q = k / 10 * TAU; ctx.beginPath(); ctx.arc(Math.cos(q) * r * .56, Math.sin(q) * r * .56, 3.2, 0, TAU); ctx.fill(); }
      ctx.restore();
      ctx.strokeStyle = '#2c1a0b'; ctx.lineWidth = 9; ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.stroke();
      ctx.strokeStyle = '#7a5027'; ctx.lineWidth = 6; ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.stroke();
      ctx.strokeStyle = 'rgba(255,214,156,.5)'; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.arc(x, y, r + 2, Math.PI * 1.05, Math.PI * 1.62); ctx.stroke();
      ctx.fillStyle = '#8a5e2e'; ctx.beginPath(); ctx.arc(x, y, 8, 0, TAU); ctx.fill();
      ctx.save(); ctx.translate(x, top); ctx.rotate(a * 5);              // the bobbin spins much faster
      ctx.fillStyle = '#d8c9a0'; ctx.beginPath(); ctx.ellipse(0, 0, 11, 7, 0, 0, TAU); ctx.fill();
      ctx.strokeStyle = '#4a2f15'; ctx.lineWidth = 2.4; ctx.beginPath(); ctx.moveTo(-12, 0); ctx.lineTo(12, 0); ctx.stroke();
      ctx.restore();
    }

    // A cat that hits a ball of yarn from time to time; the ball rolls away over the floor and is drawn back.
    cat() {
      const s = this.scene, ctx = this.ctx, t = s.reduced ? 0 : s.time, b = beat(t, 8200, 23), ms = s.reduced ? -1 : b.ms, hit = ms > 0 && ms < 420 ? Math.sin(Math.PI * ms / 420) : 0;
      const q = ms - 170, way = q <= 0 || q > 5600 ? 0 : q < 1700 ? easeOut(q / 1700) : 1 - easeInOut((q - 1700) / 3900), off = way * (130 + b.rand() * 90), bx = CAT.x - 47 - off, by = CAT.y - 4 + way * 12;
      const wool = this.thread[0].map(v => v * 1.2), tail = Math.sin(t / 820) * 8 + Math.sin(t / 330) * 3 + hit * 8, look = -way * 3 - hit * 2;
      ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      ctx.fillStyle = 'rgba(0,0,0,.42)'; ctx.beginPath(); ctx.ellipse(CAT.x + 4, CAT.y + 2, 44, 6, 0, 0, TAU); ctx.ellipse(bx, by + 10, 12, 3, 0, 0, TAU); ctx.fill();
      ctx.strokeStyle = rgb(wool, .95); ctx.lineWidth = 1.5;             // the thread it unwinds
      ctx.beginPath(); ctx.moveTo(bx, by + 8); ctx.quadraticCurveTo((bx + CAT.x) / 2, CAT.y + 12 + Math.sin(off * .05) * 4, CAT.x - 4, CAT.y + 3); ctx.quadraticCurveTo(CAT.x + 40, CAT.y + 8, 560, FLOOR - 32); ctx.stroke();
      ctx.save(); ctx.translate(bx, by); ctx.rotate(-off / 11);
      const ball = ctx.createRadialGradient(-3, -4, 1, 0, 0, 12);
      ball.addColorStop(0, rgb(wool, 1.35)); ball.addColorStop(1, rgb(wool, .6));
      ctx.fillStyle = ball; ctx.beginPath(); ctx.arc(0, 0, 11, 0, TAU); ctx.fill();
      ctx.strokeStyle = 'rgba(0,0,0,.28)'; ctx.lineWidth = 1; for (const w of [2, 5.5, 9]) { ctx.beginPath(); ctx.ellipse(0, 0, 11, w, .5, 0, TAU); ctx.stroke(); }
      ctx.restore();
      ctx.save(); ctx.translate(CAT.x, CAT.y);
      const fur = ctx.createLinearGradient(-20, -70, 34, 0);
      fur.addColorStop(0, '#c07a3c'); fur.addColorStop(.5, '#8f5526'); fur.addColorStop(1, '#4a2a12');
      ctx.strokeStyle = '#7c481f'; ctx.lineWidth = 7.5;
      ctx.beginPath(); ctx.moveTo(22, -7); ctx.bezierCurveTo(46, -2, 52 + tail * .5, -18, 46 + tail, -38); ctx.stroke();
      ctx.fillStyle = fur;
      ctx.beginPath(); ctx.moveTo(-19, 0); ctx.bezierCurveTo(-17, -20, -22, -40, -8, -50); ctx.bezierCurveTo(14, -52, 34, -30, 31, -8); ctx.quadraticCurveTo(30, 0, 22, 0); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = 'rgba(60,30,10,.55)'; ctx.lineWidth = 2.6;       // stripes
      ctx.beginPath(); for (const [x, y] of [[13, -42], [21, -33], [26, -22]]) { ctx.moveTo(x, y); ctx.quadraticCurveTo(x - 7, y + 5, x - 9, y + 13); } ctx.stroke();
      ctx.strokeStyle = '#a8672f'; ctx.lineWidth = 7.5;                  // the paws
      ctx.beginPath(); ctx.moveTo(-8, -24); ctx.lineTo(-11, -3); ctx.moveTo(-13, -27); ctx.quadraticCurveTo(-20 - hit * 12, -22 - hit * 8, -18 - hit * 22, -3 - hit * 11); ctx.stroke();
      ctx.translate(-12 + look, -58 + Math.sin(t / 1300)); ctx.rotate(-.06 - way * .1);
      ctx.fillStyle = fur; ctx.beginPath(); ctx.ellipse(0, 0, 15, 13, 0, 0, TAU); ctx.fill();
      ctx.fillStyle = '#a8672f'; ctx.beginPath(); ctx.moveTo(-13, -5); ctx.lineTo(-12, -21); ctx.lineTo(-2, -11); ctx.moveTo(13, -5); ctx.lineTo(11, -21); ctx.lineTo(2, -11); ctx.fill();
      ctx.fillStyle = '#e2b482'; ctx.beginPath(); ctx.ellipse(-4, 5, 6.5, 4.6, 0, 0, TAU); ctx.fill();
      const wink = beat(t, 3700, 71), shut = !s.reduced && wink.ms > 0 && wink.ms < 170;
      ctx.fillStyle = shut ? '#5a3214' : '#d8f08a'; for (const x of [-9, 2]) { ctx.beginPath(); ctx.ellipse(x, -1.5, 2.6, shut ? .6 : 3, 0, 0, TAU); ctx.fill(); }
      if (!shut) { ctx.fillStyle = '#140b04'; for (const x of [-9.6, 1.4]) { ctx.beginPath(); ctx.ellipse(x, -1.5, 1, 2.5, 0, 0, TAU); ctx.fill(); } }
      ctx.fillStyle = '#5a2a1c'; ctx.beginPath(); ctx.arc(-5, 3, 1.5, 0, TAU); ctx.fill();
      ctx.restore();
    }

    // Light runs over the bare warp; from time to time a thread rings as if somebody touched it.
    shimmer(level) {
      const s = this.scene, ctx = this.ctx, t = s.time, a = BEAM_TOP + 22, z = BEAM_BOTTOM - 22;
      if (s.reduced || level <= 0) return;
      ctx.lineWidth = 1.5; ctx.lineCap = 'butt'; ctx.strokeStyle = 'rgb(255,238,200)';
      for (let col = 0; col < COLS; col++) {
        const on = Math.pow(Math.max(0, Math.sin(col * .075 - t / 1500)), 7) * .5 + Math.pow(Math.max(0, Math.sin(col * .052 + t / 2300 + 2)), 9) * .4;
        if (on < .02) continue;
        const x = X0 + (col + .5) * CW;
        ctx.globalAlpha = on * level; ctx.beginPath(); ctx.moveTo(x, a); ctx.lineTo(x, z); ctx.stroke();
      }
      const b = beat(t, 4200, 37);
      if (b.ms > 0 && b.ms < 1900) {
        const first = 6 + Math.floor(b.rand() * (COLS - 14)), y = mix(a, z, .3 + b.rand() * .4), fade = 1 - b.ms / 1900;
        for (let k = 0; k < 3; k++) {
          const x = X0 + (first + k + .5) * CW, swing = Math.sin(b.ms / 24 - k) * 11 * fade * fade;
          ctx.globalAlpha = .9 * fade * level; ctx.beginPath(); ctx.moveTo(x, a); ctx.quadraticCurveTo(x + swing, y, x, z); ctx.stroke();
        }
        ctx.globalCompositeOperation = 'lighter';
        for (const dir of [-1, 1]) this.glow(this.sprites.glow.warm, X0 + (first + 1.5) * CW, y + dir * easeOut(b.ms / 1900) * 230, 15, fade * level);
        ctx.globalCompositeOperation = 'source-over';
      }
      ctx.globalAlpha = 1;
    }

    // ---- The ceremony ---------------------------------------------------------------------------------
    arrive(i, t) {
      const s = this.scene;
      s.cue(t + 80, () => s.play(v => v.noise(v.ctx.currentTime, .9, .02, 'bandpass', 700, 2600, .4, 1.3)), true);      // the shuttle is on its way
      s.cue(t + T.charge, () => s.play(v => {
        const now = v.ctx.currentTime, pass = WEAVE / PASSES / 1000;
        v.duckMusic();
        v.tlink(i, .95, .03);
        for (let k = 0; k < PASSES; k++) {
          v.noise(now + k * pass, .16, .014, 'bandpass', k % 2 ? 2600 : 1400, k % 2 ? 1400 : 2600, .2, 1.6);      // the shuttle through the shed
          v.noise(now + k * pass + .15, .05, .04, 'lowpass', 1100, 280, .2);                                      // the batten
        }
      }));
      s.cue(t + T.charge + WEAVE, () => s.play(v => v.tlink(i, .5, 0, 1)), true);
      this.signCue(i, T.charge + WEAVE, () => s.play(v => {      // the needle through the cloth
        for (let k = 0; k < 6; k++) v.noise(v.ctx.currentTime + k * .15, .09, .009, 'bandpass', 2200 + (k % 2) * 700, 1500, .15, 2);
      }));
    }

    startFinale(t) {
      const s = this.scene;
      s.cue(t + F.morph, () => s.play(v => {
        const now = v.ctx.currentTime;
        for (let k = 0; k < 5; k++) v.noise(now + k * .16, .035, .05, 'bandpass', 5200, 2400, .15, 4);      // the shears
        v.noise(now + 1, .5, .05, 'lowpass', 300, 120, .3);                                                 // the cloth settles on its rod
        for (let k = 0; k < 6; k++) v.tlink(k * 2, .2, .7 + k * .32, 1);
      }), true);
    }

    draw(ft) {
      const s = this.scene, ctx = this.ctx, u = s.unit, t = s.time, reduced = s.reduced, finale = s.phase === 'finale';
      const n = s.players.length, sp = this.sprites, o = this.o, X = s.width / 2 / u + 2, Y = s.height / 2 / u + 2;
      const ages = s.players.map((_, i) => this.age(i));
      const cut = !finale ? 0 : reduced ? ease((ft - 1500) / 900) : easeInOut((ft - F.morph) / 1200);
      const dim = !finale ? 0 : ease((ft - F.morph - 200) / 1600);
      const drop = this.drop = !finale ? 0 : reduced ? 6 * cut : 6 * easeOut((ft - F.morph - 700) / 600);
      const flick = k => reduced ? 0 : Math.sin(t / 89 + k * 2.3) * .5 + Math.sin(t / 227 + k * 1.1) * .5;
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      ctx.drawImage(this.back.canvas, 0, 0, s.width, s.height);
      this.banks(this.haze, 1 - .7 * dim, sp.dust);
      ctx.globalAlpha = 1;

      const gust = this.draught();
      ctx.save();
      ctx.translate(o.x, o.y); ctx.scale(u, u);
      this.shadows(flick(2) * .5 + gust * Math.sin(t / 120));
      for (const h of this.hanks) this.hank(h, gust);
      this.wheel();
      this.cat();
      // The warp between the beams and the cloth: in the finale it is cut and wound away.
      if (cut < 1) {
        ctx.strokeStyle = 'rgba(226,214,186,.5)'; ctx.lineWidth = 1.1; ctx.lineCap = 'butt';
        ctx.beginPath();
        for (let col = 0; col < COLS; col++) {
          const x = X0 + (col + .5) * CW;
          ctx.moveTo(x, BEAM_TOP + 22); ctx.lineTo(x, mix(Y0, BEAM_TOP + 22, cut));
          ctx.moveTo(x, BEAM_BOTTOM - 22); ctx.lineTo(x, mix(YB, BEAM_BOTTOM - 22, cut));
        }
        ctx.stroke();
        this.shimmer(1 - cut);
      }
      ctx.globalCompositeOperation = 'lighter';
      for (let i = 0; i < n; i++) if (ages[i] < 0) {      // the places wait
        const p = this.marks[i], q = reduced ? .5 : .5 + .5 * Math.sin(t / 1000 - i * 1.1);
        this.glow(sp.glow.warm, p.x, p.y, 20 + 12 * q, .22 + .4 * q);
      }
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
      if (dim > 0) { ctx.globalAlpha = .8 * dim; ctx.fillStyle = '#050305'; ctx.fillRect(-X, -Y, X * 2, Y * 2); ctx.globalAlpha = 1; }
      ctx.translate(0, drop);
      if (cut > 0) {       // the tapestry hangs on the wall: a shadow, a rod on two cords
        ctx.globalAlpha = .45 * cut; ctx.fillStyle = '#000'; ctx.fillRect(X0 + 12, Y0 + 14, WIDE, TALL + 16);
        ctx.globalAlpha = cut;
        ctx.strokeStyle = 'rgb(150,126,84)'; ctx.lineWidth = 2; ctx.lineCap = 'round';
        ctx.beginPath(); ctx.moveTo(X0 + 40, Y0 - 9); ctx.lineTo(0, Y0 - 58); ctx.lineTo(-X0 - 40, Y0 - 9); ctx.stroke();
        ctx.fillStyle = '#2a1a0c'; ctx.beginPath(); ctx.arc(0, Y0 - 58, 5, 0, TAU); ctx.fill();
        const rod = ctx.createLinearGradient(0, Y0 - 14, 0, Y0 - 3);
        rod.addColorStop(0, '#8a5e2e'); rod.addColorStop(1, '#3a2410');
        ctx.fillStyle = rod; round(ctx, X0 - 26, Y0 - 14, WIDE + 52, 11, 5); ctx.fill();
        for (const x of [X0 - 26, -X0 + 26]) { ctx.beginPath(); ctx.arc(x, Y0 - 8.5, 8.5, 0, TAU); ctx.fill(); }
        ctx.strokeStyle = LINEN; ctx.lineWidth = 2.2;
        ctx.beginPath(); for (let col = 1; col < COLS; col += 3) { const x = X0 + (col + .5) * CW; ctx.moveTo(x, Y0 + 1); ctx.lineTo(x, Y0 - 15); } ctx.stroke();
        ctx.globalAlpha = 1;
      }
      // The cloth: what is woven lies still, the band being woven follows the shuttle.
      const shuttles = [];
      for (let i = 0; i < n; i++) {
        const age = ages[i], b = this.box[i];
        if (age < 0) continue;
        if (reduced) { ctx.globalAlpha = ease((age - 300) / 900); this.crop(i, b.c0, b.r0, b.c1 + 1, b.r1 + 1); ctx.globalAlpha = 1; continue; }
        const w = (age - T.charge) / WEAVE, first = this.first[i], y1 = Y0 + (b.r1 + .5) * RH;
        const edge = dir => X0 + (dir > 0 ? b.c0 : b.c1 + 1) * CW - dir * 34;       // where a pass starts
        if (w <= 0) {       // the shuttle flies in from its side of the room
          const q = easeInOut(clamp01(age / T.charge)), to = edge(first);
          shuttles.push({i, x: mix(-first * (X + 80), to, q), y: y1 + 70 * (1 - q) - Math.sin(Math.PI * q) * 60, alpha: clamp01(age / 200)});
          continue;
        }
        if (w >= 1) {
          this.crop(i, b.c0, b.r0, b.c1 + 1, b.r1 + 1);
          const out = (age - T.charge - WEAVE) / 500, last = (PASSES - 1) % 2 ? -first : first;
          if (out < 1) shuttles.push({i, x: edge(-last) + last * 70 * easeOut(out), y: Y0 + (b.r0 + .5) * RH - 26 * easeOut(out), alpha: 1 - out});
          continue;
        }
        const rows = b.r1 - b.r0 + 1, pass = Math.min(PASSES - 1, Math.floor(w * PASSES)), e = easeInOut(w * PASSES - pass), dir = pass % 2 ? -first : first;
        const low = b.r1 + 1 - Math.round(pass * rows / PASSES), high = b.r1 + 1 - Math.round((pass + 1) * rows / PASSES);
        const at = dir > 0 ? mix(b.c0, b.c1 + 1, e) : mix(b.c1 + 1, b.c0, e), y = Y0 + (low + high) / 2 * RH;
        this.crop(i, b.c0, low, b.c1 + 1, b.r1 + 1);
        if (dir > 0) this.crop(i, b.c0, high, at, low); else this.crop(i, at, high, b.c1 + 1, low);
        shuttles.push({i, x: mix(edge(dir), edge(-dir), e), y, alpha: 1, from: X0 + (dir > 0 ? b.c0 : b.c1 + 1) * CW, band: (low - high) * RH, at: X0 + at * CW, dir});
      }
      // The sign is embroidered over the woven cloth once the whole party is here, from each place outwards.
      for (let i = 0; i < n; i++) {
        const sa = this.signAge(i), b = this.box[i], p = this.stars[i];
        if (sa < 0) continue;
        const q = reduced ? ease((sa - this.signLead) / 600) : easeInOut((sa - this.signLead) / STITCH);
        if (q <= 0) continue;
        ctx.save();
        if (reduced) ctx.globalAlpha = q;
        else if (q < 1) {
          const reach = Math.hypot(Math.max(p.x - X0 - b.c0 * CW, X0 + (b.c1 + 1) * CW - p.x), Math.max(p.y - Y0 - b.r0 * RH, Y0 + (b.r1 + 1) * RH - p.y));
          ctx.beginPath(); ctx.arc(p.x, p.y, reach * q, 0, TAU); ctx.clip();
        }
        this.crop(i, b.c0, b.r0, b.c1 + 1, b.r1 + 1, this.signCloth);
        ctx.restore();
        if (q < 1 && !reduced) {
          ctx.globalCompositeOperation = 'lighter';
          this.glow(this.tint[i].glow, p.x, p.y, 40 + 60 * q, .7 * (1 - q));
          ctx.globalCompositeOperation = 'source-over';
        }
      }
      ctx.globalAlpha = 1;
      if (cut > 0) {       // fringe where the warp was cut
        ctx.globalAlpha = cut; ctx.strokeStyle = LINEN; ctx.lineWidth = 1.3; ctx.lineCap = 'round';
        ctx.beginPath();
        this.tassels.forEach((f, col) => { const x = X0 + (col + .5) * CW; ctx.moveTo(x, YB); ctx.lineTo(x + f.dx, YB + f.len * cut); });
        ctx.stroke();
        ctx.globalAlpha = 1;
      }
      // The shuttles, their thread, the sheen of the fresh weave.
      for (const sh of shuttles) {
        if (sh.band) {
          ctx.globalCompositeOperation = 'lighter';
          const x0 = Math.min(sh.from, sh.at), fresh = ctx.createLinearGradient(sh.from, 0, sh.at, 0);
          fresh.addColorStop(0, 'rgba(255,240,210,0)'); fresh.addColorStop(1, 'rgba(255,240,210,.34)');
          ctx.fillStyle = fresh; ctx.fillRect(x0, sh.y - sh.band / 2, Math.abs(sh.at - sh.from), sh.band);
          ctx.globalCompositeOperation = 'source-over';
          this.line([{x: sh.at, y: sh.y}, {x: sh.x - sh.dir * 12, y: sh.y}], 1.6, rgb(this.thread[sh.i], 1.4), 1);
        }
        ctx.globalCompositeOperation = 'lighter';
        this.glow(this.tint[sh.i].glow, sh.x, sh.y, 46, .65 * sh.alpha);
        ctx.globalCompositeOperation = 'source-over';
        this.shuttle(sh.x, sh.y, sh.i, sh.alpha);
      }
      ctx.globalCompositeOperation = 'lighter';
      // The rosettes of the players and their places in the sign.
      for (let i = 0; i < n; i++) {
        const age = ages[i], p = this.marks[i], star = this.stars[i], sewn = this.signAge(i) < 0 ? 0 : ease((this.signAge(i) - this.signLead) / 400);
        if (age < 0) continue;
        const since = age - T.charge - WEAVE, on = reduced ? ease((age - 600) / 600) : clamp01(since / 200 + 1), burst = reduced || since < 0 || since > T.settle ? 0 : 1 - easeOut(since / T.settle);
        const gold = finale ? this.goldAt(i, ft) : {flare: 0, hold: 0};
        if (on <= 0) continue;
        this.glow(this.tint[i].glow, p.x, p.y, 34 + 70 * burst, (.34 + .5 * burst + (reduced ? 0 : .06 * Math.sin(t / 700 + i * 2))) * on * (1 - gold.hold));
        if (burst > 0) { this.glow(sp.glow.warm, p.x, p.y, 30 + 60 * burst, burst * .8); this.glow(sp.spike, p.x, p.y, 50 + 170 * burst, burst * .8); }
        this.glow(this.tint[i].glow, star.x, star.y, 32, .34 * sewn * (1 - gold.hold));
        if (gold.flare > 0 || gold.hold > 0) {
          this.glow(sp.glow.gold, star.x, star.y, 46 + 90 * gold.flare, Math.max(gold.flare, gold.hold * .7));
          if (!reduced) this.glow(sp.spikeGold, star.x, star.y, 60 + 120 * gold.flare, gold.flare * .8);
        }
      }
      // In the finale light runs over the finished cloth.
      if (finale) {
        ctx.save();
        ctx.beginPath(); ctx.rect(X0, Y0, WIDE, TALL); ctx.clip();
        for (const start of [300, F.trace - 300]) {
          const q = (ft - start) / 1500;
          if (reduced || q <= 0 || q >= 1) continue;
          const x = mix(X0 - 260, X0 + WIDE + 80, q), band = ctx.createLinearGradient(x, 0, x + 180, 60);
          band.addColorStop(0, 'rgba(255,236,190,0)'); band.addColorStop(.5, `rgba(255,236,190,${(.3 * Math.sin(Math.PI * q)).toFixed(3)})`); band.addColorStop(1, 'rgba(255,236,190,0)');
          ctx.globalAlpha = 1; ctx.fillStyle = band; ctx.fillRect(X0, Y0, WIDE, TALL);
        }
        ctx.restore();
        this.glow(sp.soft.gold, 0, CY, 540, .17 * dim);
      }
      ctx.translate(0, -drop);
      // The candles; dust in their light.
      SCONCES.forEach(([x, y], k) => {
        const bow = gust * (3.4 + 2 * Math.sin(t / 90 + k)), f = flick(k + 5) + bow, fx = x + (x < 0 ? 32 : -32), fy = y - 34, level = (1 - .55 * dim) * (1 - .3 * gust);
        this.glow(sp.soft.ember, fx, fy, 350 + 26 * flick(k + 5), (.25 + .06 * flick(k + 5)) * level);
        this.glow(sp.glow.warm, fx, fy, 38 + 3 * f, .95 * level);
        ctx.globalAlpha = level; ctx.fillStyle = 'rgb(255,214,140)';
        ctx.beginPath(); ctx.moveTo(fx - 3.6, fy + 5); ctx.quadraticCurveTo(fx - 4.6 + f, fy - 4, fx + f * 1.6, fy - 15 - f); ctx.quadraticCurveTo(fx + 4.6 + f, fy - 4, fx + 3.6, fy + 5);
        ctx.quadraticCurveTo(fx, fy + 8.5, fx - 3.6, fy + 5); ctx.fill();
        this.glow(sp.core, fx + f * .5, fy + 1, 3.6, level);
      });
      const alive = (Math.min(1, s.lit.size / 3) * .4 + .8) * (1 - .5 * dim);
      for (const m of this.motes) {
        const x = m.x + (reduced ? 0 : Math.sin(t / 2800 + m.p) * 16), y = ((m.y - (reduced ? 0 : t / 1000 * m.v) + 420) % 840 + 840) % 840 - 420;
        this.glow(sp.glow.warm, x, y, m.size * 3, (reduced ? .16 : .1 + .12 * Math.sin(t / 1400 + m.p)) * alive);
      }
      ctx.restore();
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      if (finale) this.goldSign(ft, p => this.place(p), SCALE, true);
      for (let i = 0; i < n; i++) this.label(i, this.anchors[i], this.marksPx[i], ft);
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
    }

    destroy() { this.scene.title.style.top = ''; }
  }

  Scene.registerIntro('loom', {name: 'Ткацкий стан', label: 'Полотно участников', create: scene => new LoomIntro(scene)});
})();
