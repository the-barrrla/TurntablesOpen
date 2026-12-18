/* Intro «Разорванная карта»: a table by candlelight and an old map torn into one piece per player. The
   tears run between the players' places in the campaign sign, marked on the map as small rings. The table
   lives before anyone has come: moonlight falls on it through a window and leaves stir in it, a compass looks
   for its north, a watch ticks, a moth goes round the candles, and the places of the missing pieces glimmer
   on the mat one after another. An arrival:
   the player's piece flies in and slaps onto the table, a wax seal is put on it. The seals lie aside from the
   sign, so that nobody can guess it from them. When the whole party
   is here, sparks of the players' colours ink their parts of the sign, one after another. The finale: the
   pieces draw together, gold runs along the tears, and the sign is traced in gold over the ink. */
(function () {
  'use strict';
  const Scene = window.RitualScene, Geo = window.RitualGeo, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng, canvas, beat} = kit;
  const T = Scene.timing, F = Scene.beats;
  const HW = 318, HH = 246, SCALE = .9, CY = -30;      // half-sizes of the map, size of the sign on it, centre of the map
  const GAP = 9;                                       // how far apart the pieces lie until the finale
  const INK = [58, 34, 16];
  const CANDLES = [[-604, -366], [604, -366]];
  const COMPASS = [612, 338], WATCH = [462, 388];      // what lies on the table beside the mat, with the ink and the quill
  const rgb = (c, a = 1) => `rgba(${Math.round(c[0])},${Math.round(c[1])},${Math.round(c[2])},${a})`;
  const backOut = n => { n = clamp01(n) - 1; return 1 + 2.7 * n * n * n + 1.7 * n * n; };
  const onMap = p => ({x: p.x * SCALE, y: (p.y + 2) * SCALE});
  const partial = Geo.partial;

  function round(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r); ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  // Moonlight through a window of six panes, and a twig whose shadow stirs in it. Small pictures: the softness
  // comes from stretching them.
  function windowSprite() {
    const c = canvas(128), ctx = c.getContext('2d');
    for (let x = 0; x < 2; x++) for (let y = 0; y < 3; y++) for (let k = 0; k < 4; k++) {
      ctx.fillStyle = 'rgba(118,160,255,.3)'; ctx.fillRect(12 + x * 54 + k * 1.1, 8 + y * 38 + k * 1.1, 49 - k * 2.2, 33 - k * 2.2);
    }
    return c;
  }
  function twigSprite(seed) {
    const c = canvas(128), ctx = c.getContext('2d'), rand = rng(seed);
    ctx.strokeStyle = ctx.fillStyle = '#000'; ctx.lineCap = 'round';
    for (const [x0, y0, x1, y1, w] of [[128, 8, 30, 70, 3.4], [92, 30, 70, 104, 2.4], [70, 45, 18, 34, 2], [110, 18, 108, 80, 2]]) {
      ctx.lineWidth = w; ctx.beginPath(); ctx.moveTo(x0, y0); ctx.quadraticCurveTo((x0 + x1) / 2 + 6, (y0 + y1) / 2 - 8, x1, y1); ctx.stroke();
      for (let k = 1; k < 9; k++) {
        const q = k / 8, x = mix(x0, x1, q), y = mix(y0, y1, q), a = Math.atan2(y1 - y0, x1 - x0) + (k % 2 ? 1 : -1) * (.6 + rand() * .7), l = 7 + rand() * 7;
        ctx.save(); ctx.translate(x, y); ctx.rotate(a); ctx.beginPath(); ctx.moveTo(0, 0); ctx.quadraticCurveTo(l * .5, -l * .36, l, 0); ctx.quadraticCurveTo(l * .5, l * .36, 0, 0); ctx.fill(); ctx.restore();
      }
    }
    return c;
  }

  // A wax seal seen from above, in the colour of the seat.
  function sealSprite(hue) {
    const c = canvas(96), ctx = c.getContext('2d');
    ctx.translate(48, 48);
    ctx.beginPath();
    for (let k = 0; k <= 40; k++) {
      const a = k / 40 * TAU, r = 36 + Math.sin(a * 5 + hue[0]) * 2.2 + Math.sin(a * 9 + hue[1]) * 1.4;
      if (k) ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r); else ctx.moveTo(Math.cos(a) * r, Math.sin(a) * r);
    }
    ctx.closePath();
    const wax = ctx.createRadialGradient(-10, -12, 4, 0, 0, 40);
    wax.addColorStop(0, rgb(hue.map(v => mix(v, 255, .45)))); wax.addColorStop(.45, rgb(hue.map(v => v * .86))); wax.addColorStop(1, rgb(hue.map(v => v * .42)));
    ctx.fillStyle = wax; ctx.fill();
    ctx.strokeStyle = rgb(hue.map(v => v * .36), .85); ctx.lineWidth = 3;
    ctx.beginPath(); ctx.arc(0, 0, 24, 0, TAU); ctx.stroke();
    ctx.strokeStyle = rgb(hue.map(v => mix(v, 255, .5)), .55); ctx.lineWidth = 1.4;
    ctx.beginPath(); ctx.arc(-.8, -1, 24, 0, TAU); ctx.stroke();
    ctx.fillStyle = rgb(hue.map(v => v * .34), .92);
    ctx.beginPath();
    for (let k = 0; k < 8; k++) { const a = k / 8 * TAU - Math.PI / 2, r = k % 2 ? 4.6 : 14; if (k) ctx.lineTo(Math.cos(a) * r, Math.sin(a) * r); else ctx.moveTo(Math.cos(a) * r, Math.sin(a) * r); }
    ctx.closePath(); ctx.fill();
    ctx.fillStyle = 'rgba(255,255,255,.46)';
    ctx.beginPath(); ctx.ellipse(-13, -18, 8, 3.6, -.6, 0, TAU); ctx.fill();
    return c;
  }

  class MapIntro extends kit.IntroBase {
    constructor(scene) {
      super(scene);
      this.signLead = T.charge + 250;
      const n = scene.players.length, rand = rng(2203 + n);
      const torn = this.torn = Geo.torn(scene.geo, HW, HH, SCALE);
      const open = (x, y) => Math.abs(x) < HW - 50 && Math.abs(y) < HH - 50 && Math.hypot(x - HW + 86, y - HH + 84) > 74;      // off the frame and the compass rose
      this.marks = Geo.marks(torn.pieces.map(piece => Geo.spots(piece.poly, 34, open)), torn.stars, torn.lines, 4211 + n);
      this.inked = Geo.fragments(scene.geo, onMap, 6);       // every player's part of the sign: a few lines running from their place
      const f = onMap(scene.geo.focus);
      // How a piece lies until the finale (a little apart from the others, a little askew) and where it flies in from.
      this.rest = torn.pieces.map(piece => {
        const d = Math.hypot(piece.x, piece.y) || 1, gap = GAP * (.75 + rand() * .5);
        return {
          dx: piece.x / d * gap, dy: piece.y / d * gap, rot: (rand() - .5) * .07,
          from: Math.atan2(piece.y, piece.x || .01) + (rand() - .5) * .5, spin: (rand() < .5 ? -1 : 1) * (.7 + rand() * .7),
          far: Math.hypot(piece.x - f.x, piece.y - f.y) / (HW * 2)
        };
      });
      // Gold runs along a tear from its end nearer to the heart of the sign.
      this.seams = torn.seams.map(seam => {
        const first = seam.line[0], last = seam.line[seam.line.length - 1], mid = seam.line[seam.line.length >> 1];
        const flip = Math.hypot(last.x - f.x, last.y - f.y) < Math.hypot(first.x - f.x, first.y - f.y);
        return {a: seam.a, b: seam.b, line: flip ? seam.line.slice().reverse() : seam.line, far: Math.hypot(mid.x - f.x, mid.y - f.y) / (HW * 2)};
      });
      this.tint = scene.players.map((_, i) => ({glow: kit.glowSprite(HUES[i % HUES.length]), ink: rgb(HUES[i % HUES.length]), seal: sealSprite(HUES[i % HUES.length])}));
      this.moon = {canvas: canvas(192), light: windowSprite(), twigs: [twigSprite(71), twigSprite(72)]};
      this.moon.ctx = this.moon.canvas.getContext('2d');
      this.sprites.smoke = kit.mistSprite([206, 176, 140], 51);
      this.needle = {a: -Math.PI / 2, v: 0};
      const own = rng(977);
      this.smoke = Array.from({length: 8}, (_, k) => ({x: own() * 2400, y: -400 + k * 110 + own() * 40, w: 260 + own() * 260, h: 70 + own() * 60, v: (k % 2 ? 1 : -1) * (7 + own() * 10), a: .1 + own() * .1, p: own() * TAU}));
      this.motes = Array.from({length: 70}, () => ({x: rand(), y: rand(), v: .004 + rand() * .01, p: rand() * TAU, size: .6 + rand() * 1.2}));
    }

    place(p) { const m = onMap(p); return {x: this.c.x + m.x * this.scene.unit, y: this.c.y + m.y * this.scene.unit}; }
    focus() { return this.place(this.scene.geo.focus); }
    lights() { return this.torn.stars.map(p => ({x: this.c.x + p.x * this.scene.unit, y: this.c.y + p.y * this.scene.unit})); }

    layout() {
      this.c = this.px(0, CY);
      this.scene.title.style.top = 'calc(50% + var(--ru) * 300px)';      // the name of the campaign goes under the mat
      this.anchors = this.columns(this.marks.map(p => ({x: p.x, y: p.y + CY})), HW + 172, CY - 214, CY + 196).map(a => ({...this.px(a.x, a.y), ux: a.ux, uy: a.uy}));
      this.back = this.paintTable();
      const map = this.paintMap();
      this.cuts = this.torn.pieces.map(piece => this.paintPiece(piece, map));
    }

    // ---- Painted once -------------------------------------------------------------------------------
    paintTable() {
      const s = this.scene, u = s.unit, W = s.width, H = s.height, sheet = this.sheet(), ctx = sheet.ctx, cx = s.cx, cy = s.cy;
      ctx.fillStyle = '#120c08'; ctx.fillRect(0, 0, W, H);
      const plank = 150 * u;
      for (let k = Math.floor(-cy / plank) - 1; cy + k * plank + 34 * u < H; k++) {
        const y = cy + k * plank + 34 * u, rand = rng(881 + k * 17), tone = 19 + rand() * 9;
        const wood = ctx.createLinearGradient(0, y, 0, y + plank);
        wood.addColorStop(0, rgb([tone * 1.3, tone * .84, tone * .5])); wood.addColorStop(.5, rgb([tone * 1.5, tone * .98, tone * .58])); wood.addColorStop(1, rgb([tone * 1.14, tone * .74, tone * .44]));
        ctx.fillStyle = wood; ctx.fillRect(0, y, W, plank);
        for (let j = 0; j < 54; j++) {       // grain
          const gy = y + rand() * plank, x0 = rand() * W * 1.2 - W * .2, len = (220 + rand() * 760) * u, wave = (rand() - .5) * 8 * u;
          ctx.strokeStyle = rand() < .62 ? `rgba(0,0,0,${(.05 + rand() * .13).toFixed(3)})` : `rgba(255,190,120,${(.014 + rand() * .03).toFixed(3)})`;
          ctx.lineWidth = (.6 + rand() * 1.7) * u;
          ctx.beginPath(); ctx.moveTo(x0, gy); ctx.bezierCurveTo(x0 + len * .3, gy + wave, x0 + len * .7, gy - wave, x0 + len, gy + wave * .4); ctx.stroke();
        }
        if (rand() < .6) {                   // a knot
          const kx = rand() * W, ky = y + plank * (.3 + rand() * .4);
          for (let r = 2.5; r < 19; r += 3.2) {
            ctx.strokeStyle = 'rgba(0,0,0,.13)'; ctx.lineWidth = 1.1 * u;
            ctx.beginPath(); ctx.ellipse(kx, ky, r * 1.8 * u, r * u, 0, 0, TAU); ctx.stroke();
          }
        }
        ctx.fillStyle = 'rgba(0,0,0,.62)'; ctx.fillRect(0, y, W, 2.2 * u);
        ctx.fillStyle = 'rgba(255,190,120,.04)'; ctx.fillRect(0, y + 2.2 * u, W, 1.2 * u);
      }
      // A leather mat in the middle of the table: this is where the map is laid out.
      const mx = this.c.x - (HW + 44) * u, my = this.c.y - (HH + 32) * u, mw = (HW + 44) * 2 * u, mh = (HH + 32) * 2 * u, mat = rng(431);
      ctx.save();
      ctx.shadowColor = 'rgba(0,0,0,.75)'; ctx.shadowBlur = 24 * u * s.ratio; ctx.shadowOffsetY = 8 * u * s.ratio;
      const leather = ctx.createLinearGradient(0, my, 0, my + mh);
      leather.addColorStop(0, '#30201a'); leather.addColorStop(1, '#1e130f');
      ctx.fillStyle = leather; round(ctx, mx, my, mw, mh, 16 * u); ctx.fill();
      ctx.restore();
      for (let j = 0; j < 1500; j++) {
        ctx.fillStyle = j % 3 ? `rgba(0,0,0,${(.08 + mat() * .12).toFixed(3)})` : `rgba(255,200,150,${(.02 + mat() * .03).toFixed(3)})`;
        ctx.beginPath(); ctx.arc(mx + 4 * u + mat() * (mw - 8 * u), my + 4 * u + mat() * (mh - 8 * u), (.5 + mat() * 1.3) * u, 0, TAU); ctx.fill();
      }
      if (ctx.setLineDash) ctx.setLineDash([7 * u, 6 * u]);
      ctx.strokeStyle = 'rgba(226,196,140,.38)'; ctx.lineWidth = 1.3 * u; round(ctx, mx + 7 * u, my + 7 * u, mw - 14 * u, mh - 14 * u, 11 * u); ctx.stroke();
      if (ctx.setLineDash) ctx.setLineDash([]);
      ctx.strokeStyle = 'rgba(214,168,88,.4)'; ctx.lineWidth = 1.6 * u; round(ctx, mx + 17 * u, my + 17 * u, mw - 34 * u, mh - 34 * u, 6 * u); ctx.stroke();
      ctx.strokeStyle = 'rgba(214,168,88,.16)'; ctx.lineWidth = u; round(ctx, mx + 22 * u, my + 22 * u, mw - 44 * u, mh - 44 * u, 4 * u); ctx.stroke();
      // The light of the candles pools in the middle; the corners are lost in the dark.
      const pool = ctx.createRadialGradient(this.c.x, this.c.y, 0, this.c.x, this.c.y, 780 * u);
      pool.addColorStop(0, 'rgba(255,176,96,.15)'); pool.addColorStop(1, 'rgba(255,176,96,0)');
      ctx.fillStyle = pool; ctx.fillRect(0, 0, W, H);
      const dark = ctx.createRadialGradient(cx, cy, 380 * u, cx, cy, 1020 * u);
      dark.addColorStop(0, 'rgba(0,0,0,0)'); dark.addColorStop(1, 'rgba(0,0,0,.78)');
      ctx.fillStyle = dark; ctx.fillRect(0, 0, W, H);
      for (const [x, y] of CANDLES) this.paintCandle(ctx, cx + x * u, cy + y * u, u);
      this.paintQuill(ctx, cx - 612 * u, cy + 352 * u, u);
      this.paintCompass(ctx, cx + COMPASS[0] * u, cy + COMPASS[1] * u, u);
      this.paintWatch(ctx, cx + WATCH[0] * u, cy + WATCH[1] * u, u);
      return sheet;
    }

    // A candle seen from above: a brass dish, a stub of wax, a pool of melted wax around the wick.
    paintCandle(ctx, x, y, u) {
      const shade = ctx.createRadialGradient(x + 8 * u, y + 12 * u, 20 * u, x + 8 * u, y + 12 * u, 74 * u);
      shade.addColorStop(0, 'rgba(0,0,0,.6)'); shade.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = shade; ctx.fillRect(x - 80 * u, y - 80 * u, 170 * u, 180 * u);
      const dish = ctx.createRadialGradient(x - 10 * u, y - 12 * u, 4 * u, x, y, 44 * u);
      dish.addColorStop(0, '#b8893e'); dish.addColorStop(.55, '#6e4b1d'); dish.addColorStop(1, '#2c1c0a');
      ctx.fillStyle = dish; ctx.beginPath(); ctx.arc(x, y, 43 * u, 0, TAU); ctx.fill();
      ctx.strokeStyle = 'rgba(255,214,140,.4)'; ctx.lineWidth = 1.4 * u; ctx.beginPath(); ctx.arc(x, y, 41 * u, 0, TAU); ctx.stroke();
      ctx.strokeStyle = 'rgba(0,0,0,.5)'; ctx.lineWidth = 2 * u; ctx.beginPath(); ctx.arc(x, y, 33 * u, 0, TAU); ctx.stroke();
      const wax = ctx.createRadialGradient(x, y, 3 * u, x, y, 22 * u);
      wax.addColorStop(0, '#fff3c9'); wax.addColorStop(.4, '#f0deb0'); wax.addColorStop(1, '#b79a66');
      ctx.fillStyle = wax; ctx.beginPath(); ctx.arc(x, y, 21 * u, 0, TAU); ctx.fill();
      ctx.fillStyle = '#2a1a0c'; ctx.beginPath(); ctx.arc(x, y, 1.8 * u, 0, TAU); ctx.fill();
    }

    // A compass in a brass case and a watch on a chain, bottom right; the needle and the hands are drawn live.
    paintCompass(ctx, x, y, u) {
      ctx.save();
      ctx.translate(x, y); ctx.scale(u, u);
      const shade = ctx.createRadialGradient(8, 12, 40, 8, 12, 88);
      shade.addColorStop(0, 'rgba(0,0,0,.66)'); shade.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = shade; ctx.fillRect(-90, -90, 190, 200);
      const brass = ctx.createLinearGradient(-50, -56, 44, 60);
      brass.addColorStop(0, '#f2cd84'); brass.addColorStop(.4, '#a5762e'); brass.addColorStop(.75, '#5f3f15'); brass.addColorStop(1, '#8d6427');
      ctx.fillStyle = brass; ctx.beginPath(); ctx.arc(0, 0, 60, 0, TAU); ctx.fill();
      ctx.strokeStyle = 'rgba(0,0,0,.55)'; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(0, 0, 49, 0, TAU); ctx.stroke();
      ctx.strokeStyle = 'rgba(255,236,190,.5)'; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(0, 0, 57.5, 3.2, 5.2); ctx.stroke();
      const dial = ctx.createRadialGradient(-10, -14, 4, 0, 0, 50);
      dial.addColorStop(0, '#f0e2bd'); dial.addColorStop(.7, '#d2bb85'); dial.addColorStop(1, '#94773f');
      ctx.fillStyle = dial; ctx.beginPath(); ctx.arc(0, 0, 48, 0, TAU); ctx.fill();
      for (let k = 0; k < 32; k++) {
        const a = k / 32 * TAU, r = k % 8 === 0 ? 33 : k % 4 === 0 ? 37 : 41;
        ctx.strokeStyle = rgb(INK, .7); ctx.lineWidth = k % 8 === 0 ? 2 : 1;
        ctx.beginPath(); ctx.moveTo(Math.cos(a) * r, Math.sin(a) * r); ctx.lineTo(Math.cos(a) * 45, Math.sin(a) * 45); ctx.stroke();
      }
      for (let k = 0; k < 8; k++) {
        const a = k / 8 * TAU - Math.PI / 2, long = k % 2 ? 15 : 28, side = k % 2 ? 3 : 4.6;
        ctx.fillStyle = rgb(INK, k % 2 ? .3 : .5);
        ctx.beginPath(); ctx.moveTo(Math.cos(a) * long, Math.sin(a) * long); ctx.lineTo(Math.cos(a + Math.PI / 2) * side, Math.sin(a + Math.PI / 2) * side); ctx.lineTo(Math.cos(a - Math.PI / 2) * side, Math.sin(a - Math.PI / 2) * side); ctx.closePath(); ctx.fill();
      }
      ctx.restore();
    }

    paintWatch(ctx, x, y, u) {
      ctx.save();
      ctx.translate(x, y); ctx.scale(u, u);
      const shade = ctx.createRadialGradient(5, 8, 24, 5, 8, 58);
      shade.addColorStop(0, 'rgba(0,0,0,.6)'); shade.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = shade; ctx.fillRect(-60, -60, 130, 130);
      for (let k = 0; k < 22; k++) {                // the chain
        const q = k / 21, cx = -34 - q * 122, cy = -22 + Math.sin(q * 5.4) * 17 + q * 12;
        ctx.strokeStyle = 'rgba(0,0,0,.5)'; ctx.lineWidth = 3.2; ctx.beginPath(); ctx.ellipse(cx + 1, cy + 2, 3.8, 2.4, k % 2 ? .9 : -.5, 0, TAU); ctx.stroke();
        ctx.strokeStyle = k % 2 ? '#c79a4b' : '#8d6728'; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.ellipse(cx, cy, 3.8, 2.4, k % 2 ? .9 : -.5, 0, TAU); ctx.stroke();
      }
      const gold = ctx.createLinearGradient(-28, -32, 26, 34);
      gold.addColorStop(0, '#ffe2a0'); gold.addColorStop(.45, '#b98a3a'); gold.addColorStop(1, '#6a4818');
      ctx.fillStyle = gold;
      ctx.beginPath(); ctx.arc(-29, -19, 6.4, 0, TAU); ctx.fill();
      ctx.beginPath(); ctx.arc(0, 0, 35, 0, TAU); ctx.fill();
      ctx.fillStyle = '#efe5cb'; ctx.beginPath(); ctx.arc(0, 0, 28.6, 0, TAU); ctx.fill();
      ctx.strokeStyle = 'rgba(0,0,0,.5)'; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(0, 0, 28.6, 0, TAU); ctx.stroke();
      for (let k = 0; k < 12; k++) {
        const a = k / 12 * TAU;
        ctx.strokeStyle = '#2b2017'; ctx.lineWidth = k % 3 ? 1.2 : 2.4;
        ctx.beginPath(); ctx.moveTo(Math.cos(a) * (k % 3 ? 23.5 : 21), Math.sin(a) * (k % 3 ? 23.5 : 21)); ctx.lineTo(Math.cos(a) * 26.4, Math.sin(a) * 26.4); ctx.stroke();
      }
      ctx.restore();
    }

    // An inkwell and a quill, bottom left: the sign on the map is about to be inked again.
    paintQuill(ctx, x, y, u) {
      ctx.save();
      ctx.translate(x, y); ctx.scale(u, u);
      const shade = ctx.createRadialGradient(6, 9, 14, 6, 9, 52);
      shade.addColorStop(0, 'rgba(0,0,0,.6)'); shade.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = shade; ctx.fillRect(-60, -60, 130, 130);
      const glass = ctx.createRadialGradient(-10, -11, 2, 0, 0, 33);
      glass.addColorStop(0, '#6c7a9c'); glass.addColorStop(.4, '#232a3e'); glass.addColorStop(1, '#090b12');
      ctx.fillStyle = glass; ctx.beginPath(); ctx.arc(0, 0, 32, 0, TAU); ctx.fill();
      ctx.strokeStyle = 'rgba(0,0,0,.7)'; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.arc(0, 0, 32, 0, TAU); ctx.stroke();
      ctx.strokeStyle = 'rgba(184,202,250,.5)'; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(0, 0, 29, 3.3, 5.1); ctx.stroke();
      ctx.strokeStyle = 'rgba(255,190,110,.32)'; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(0, 0, 28, .5, 1.5); ctx.stroke();      // a candle in the glass
      ctx.strokeStyle = '#7a5a26'; ctx.lineWidth = 6.4; ctx.beginPath(); ctx.arc(0, 0, 18.4, 0, TAU); ctx.stroke();
      ctx.strokeStyle = 'rgba(255,228,164,.75)'; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(-.5, -.7, 19.6, 3.4, 5.2); ctx.stroke();
      ctx.strokeStyle = 'rgba(0,0,0,.45)'; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.arc(0, 0, 21.2, .3, 2.3); ctx.stroke();
      ctx.fillStyle = '#030408'; ctx.beginPath(); ctx.arc(0, 0, 15.2, 0, TAU); ctx.fill();
      ctx.fillStyle = 'rgba(160,180,240,.4)'; ctx.beginPath(); ctx.ellipse(-5, -6.4, 5.4, 2.2, -.6, 0, TAU); ctx.fill();
      // the quill lies beside it
      ctx.translate(58, 22); ctx.rotate(.32);
      ctx.fillStyle = 'rgba(0,0,0,.42)';
      ctx.beginPath(); ctx.moveTo(4, 9); ctx.quadraticCurveTo(80, -14, 176, 12); ctx.quadraticCurveTo(84, 36, 4, 9); ctx.fill();
      const vane = ctx.createLinearGradient(0, -22, 0, 22);
      vane.addColorStop(0, '#efe6d2'); vane.addColorStop(.5, '#cfc3a8'); vane.addColorStop(1, '#8f846c');
      ctx.fillStyle = vane;
      ctx.beginPath(); ctx.moveTo(26, 0); ctx.quadraticCurveTo(86, -30, 172, -3); ctx.quadraticCurveTo(92, 26, 26, 0); ctx.fill();
      ctx.strokeStyle = 'rgba(70,58,40,.3)'; ctx.lineWidth = .7;
      for (let k = 0; k < 22; k++) {
        const bx = 34 + k * 6.2, reach = 15 * Math.sin(Math.PI * (k + 1.5) / 25);
        ctx.beginPath(); ctx.moveTo(bx, 0); ctx.lineTo(bx + 9, -reach); ctx.moveTo(bx, 0); ctx.lineTo(bx + 9, reach * .82); ctx.stroke();
      }
      ctx.strokeStyle = '#f6efdf'; ctx.lineWidth = 1.8; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(-6, 0); ctx.lineTo(170, -2); ctx.stroke();
      ctx.fillStyle = '#14100b'; ctx.beginPath(); ctx.moveTo(-18, 0); ctx.lineTo(-2, -2.6); ctx.lineTo(-2, 2.6); ctx.closePath(); ctx.fill();
      ctx.restore();
    }

    // The whole map, untorn: parchment, a frame, a rose with its rhumbs, hills and woods, and the sign in faded ink.
    paintMap() {
      const s = this.scene, k = s.unit * s.ratio, mw = HW + 8, mh = HH + 8, torn = this.torn;
      const c = canvas(Math.max(2, Math.ceil(mw * 2 * k)), Math.max(2, Math.ceil(mh * 2 * k))), ctx = c.getContext('2d'), rand = rng(5501);
      ctx.setTransform(c.width / (mw * 2), 0, 0, c.height / (mh * 2), c.width / 2, c.height / 2);
      const paper = ctx.createRadialGradient(-70, -50, 40, 0, 0, HW * 1.3);
      paper.addColorStop(0, '#f1e3bf'); paper.addColorStop(.6, '#e3d0a1'); paper.addColorStop(1, '#c6aa74');
      ctx.fillStyle = paper; ctx.fillRect(-mw, -mh, mw * 2, mh * 2);
      for (let j = 0; j < 48; j++) {      // stains of years
        const x = (rand() * 2 - 1) * mw, y = (rand() * 2 - 1) * mh, r = 18 + rand() * 95;
        const stain = ctx.createRadialGradient(x, y, 0, x, y, r);
        stain.addColorStop(0, `rgba(122,84,40,${(.03 + rand() * .07).toFixed(3)})`); stain.addColorStop(1, 'rgba(122,84,40,0)');
        ctx.fillStyle = stain; ctx.fillRect(x - r, y - r, r * 2, r * 2);
      }
      for (let j = 0; j < 620; j++) {     // fibres
        const x = (rand() * 2 - 1) * mw, y = (rand() * 2 - 1) * mh, a = rand() * TAU, len = 3 + rand() * 11;
        ctx.strokeStyle = j % 3 ? `rgba(110,80,40,${(.05 + rand() * .08).toFixed(3)})` : `rgba(255,250,235,${(.08 + rand() * .1).toFixed(3)})`;
        ctx.lineWidth = .5;
        ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + Math.cos(a) * len, y + Math.sin(a) * len); ctx.stroke();
      }
      for (const [x0, y0, x1, y1] of [[-HW * .34, -mh, -HW * .34, mh], [HW * .33, -mh, HW * .33, mh], [-mw, HH * .04, mw, HH * .04]]) {      // the map was folded
        ctx.strokeStyle = 'rgba(90,60,30,.17)'; ctx.lineWidth = 1.3; ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
        ctx.strokeStyle = 'rgba(255,250,235,.3)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(x0 + 1.4, y0 + 1.4); ctx.lineTo(x1 + 1.4, y1 + 1.4); ctx.stroke();
      }
      const ink = a => rgb(INK, a), fx = HW - 22, fy = HH - 22;
      ctx.strokeStyle = ink(.72); ctx.lineWidth = 2.2; ctx.strokeRect(-fx, -fy, fx * 2, fy * 2);
      ctx.lineWidth = .9; ctx.strokeRect(-fx + 7, -fy + 7, fx * 2 - 14, fy * 2 - 14);
      ctx.fillStyle = ink(.6);
      for (let x = -fx, j = 0; x < fx - 1; x += (fx * 2) / 28, j++) if (j % 2) { ctx.fillRect(x, -fy, fx * 2 / 28, 7); ctx.fillRect(x, fy - 7, fx * 2 / 28, 7); }
      for (let y = -fy, j = 0; y < fy - 1; y += (fy * 2) / 22, j++) if (j % 2) { ctx.fillRect(-fx, y, 7, fy * 2 / 22); ctx.fillRect(fx - 7, y, 7, fy * 2 / 22); }
      ctx.save();
      ctx.beginPath(); ctx.rect(-fx + 7, -fy + 7, fx * 2 - 14, fy * 2 - 14); ctx.clip();
      const rx = HW - 86, ry = HH - 84;      // the compass rose, bottom right
      ctx.strokeStyle = ink(.11); ctx.lineWidth = .7;
      for (let j = 0; j < 16; j++) { const a = j / 16 * TAU; ctx.beginPath(); ctx.moveTo(rx, ry); ctx.lineTo(rx + Math.cos(a) * 900, ry + Math.sin(a) * 900); ctx.stroke(); }
      const far = (x, y, d) => !torn.lines.some(line => line.some(p => Math.abs(p.x - x) < d && Math.abs(p.y - y) < d)) && Math.hypot(x - rx, y - ry) > 78;
      ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      for (let j = 0, made = 0; j < 400 && made < 9; j++) {      // hills
        const x = (rand() * 2 - 1) * (fx - 60), y = (rand() * 2 - 1) * (fy - 44);
        if (!far(x, y, 44)) continue;
        made++;
        for (let m = 0, count = 3 + Math.floor(rand() * 3); m < count; m++) {
          const hx = x + (m - count / 2) * 15 + rand() * 5, hy = y + Math.sin(m * 1.7) * 5, h = 10 + rand() * 7;
          ctx.strokeStyle = ink(.5); ctx.lineWidth = 1.2;
          ctx.beginPath(); ctx.moveTo(hx - 9, hy); ctx.lineTo(hx, hy - h); ctx.lineTo(hx + 9, hy); ctx.stroke();
          ctx.strokeStyle = ink(.3); ctx.lineWidth = .7;
          for (let q = 1; q < 4; q++) { ctx.beginPath(); ctx.moveTo(hx + q * 2, hy - h + q * 3.2); ctx.lineTo(hx + q * 2 + 2.4, hy - 1); ctx.stroke(); }
        }
      }
      for (let j = 0, made = 0; j < 400 && made < 8; j++) {      // woods
        const x = (rand() * 2 - 1) * (fx - 50), y = (rand() * 2 - 1) * (fy - 40);
        if (!far(x, y, 36)) continue;
        made++;
        for (let m = 0, count = 4 + Math.floor(rand() * 5); m < count; m++) {
          const tx = x + (rand() - .5) * 46, ty = y + (rand() - .5) * 26;
          ctx.strokeStyle = ink(.46); ctx.lineWidth = 1;
          ctx.beginPath(); ctx.arc(tx, ty - 5, 4.2, 0, TAU); ctx.stroke();
          ctx.beginPath(); ctx.moveTo(tx, ty - .8); ctx.lineTo(tx, ty + 3.4); ctx.stroke();
        }
      }
      for (let j = 0, made = 0; j < 300 && made < 7; j++) {      // water
        const x = (rand() * 2 - 1) * (fx - 50), y = (rand() * 2 - 1) * (fy - 30);
        if (!far(x, y, 30)) continue;
        made++;
        ctx.strokeStyle = ink(.34); ctx.lineWidth = .9;
        for (let m = 0; m < 3; m++) {
          const wx = x + (m - 1) * 9 + rand() * 4, wy = y + m * 7;
          ctx.beginPath(); ctx.moveTo(wx - 12, wy); ctx.quadraticCurveTo(wx - 6, wy - 5, wx, wy); ctx.quadraticCurveTo(wx + 6, wy + 5, wx + 12, wy); ctx.stroke();
        }
      }
      ctx.restore();
      ctx.fillStyle = '#e9d8ab'; ctx.beginPath(); ctx.arc(rx, ry, 40, 0, TAU); ctx.fill();
      ctx.strokeStyle = ink(.7); ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(rx, ry, 38, 0, TAU); ctx.stroke();
      ctx.lineWidth = .8; ctx.beginPath(); ctx.arc(rx, ry, 31, 0, TAU); ctx.stroke();
      for (let j = 0; j < 8; j++) {
        const a = j / 8 * TAU - Math.PI / 2, long = j % 2 ? 22 : 46, side = j % 2 ? 5 : 7.5;
        ctx.beginPath();
        ctx.moveTo(rx + Math.cos(a) * long, ry + Math.sin(a) * long);
        ctx.lineTo(rx + Math.cos(a + Math.PI / 2) * side, ry + Math.sin(a + Math.PI / 2) * side);
        ctx.lineTo(rx + Math.cos(a - Math.PI / 2) * side, ry + Math.sin(a - Math.PI / 2) * side);
        ctx.closePath();
        ctx.fillStyle = j ? ink(j % 2 ? .3 : .12) : ink(.78); ctx.fill();
        ctx.strokeStyle = ink(.7); ctx.lineWidth = .9; ctx.stroke();
      }
      // Nothing on the map tells of the sign: it is inked only when everyone is here.
      ctx.globalAlpha = 1;
      return c;
    }

    // One piece of the map with its own shadow: the sheet is the size of the piece, drawn in the units of the map.
    paintPiece(piece, map) {
      const s = this.scene, k = s.unit * s.ratio, m = 18, b = piece.box, mw = HW + 8, mh = HH + 8;
      const w = Math.max(2, Math.ceil((b.x1 - b.x0 + m * 2) * k)), h = Math.max(2, Math.ceil((b.y1 - b.y0 + m * 2) * k));
      const c = canvas(w, h), ctx = c.getContext('2d');
      ctx.setTransform(k, 0, 0, k, (m - b.x0) * k, (m - b.y0) * k);
      ctx.lineJoin = 'round';
      ctx.save();
      ctx.shadowColor = 'rgba(0,0,0,.62)'; ctx.shadowBlur = 7 * k; ctx.shadowOffsetX = 2 * k; ctx.shadowOffsetY = 3.4 * k;
      ctx.fillStyle = '#1b130b'; this.shape(piece.poly, ctx); ctx.fill();
      ctx.restore();
      ctx.save();
      this.shape(piece.poly, ctx); ctx.clip();
      ctx.drawImage(map, -mw, -mh, mw * 2, mh * 2);
      ctx.strokeStyle = 'rgba(96,62,28,.16)'; ctx.lineWidth = 22; this.shape(piece.poly, ctx); ctx.stroke();      // darker towards the tear
      ctx.strokeStyle = 'rgba(96,62,28,.2)'; ctx.lineWidth = 8; this.shape(piece.poly, ctx); ctx.stroke();
      ctx.restore();
      ctx.strokeStyle = 'rgba(255,248,228,.78)'; ctx.lineWidth = 1.3; this.shape(piece.poly, ctx); ctx.stroke();    // the pale fibres of the tear
      return {canvas: c, x: b.x0 - m - piece.x, y: b.y0 - m - piece.y, w: w / k, h: h / k};
    }

    // ---- The ceremony ---------------------------------------------------------------------------------
    arrive(i, t) {
      const s = this.scene;
      s.cue(t + 80, () => s.play(v => v.noise(v.ctx.currentTime, .95, .03, 'bandpass', 500, 1900, .3, .7)), true);       // the sheet in the air
      s.cue(t + T.charge, () => s.play(v => {
        const now = v.ctx.currentTime;
        v.duckMusic();
        v.noise(now, .1, .13, 'lowpass', 700, 220, .12);             // it slaps onto the table
        v.noise(now + .01, .32, .03, 'highpass', 2400, 5200, .35);
        v.tlink(i, .9, .17);
      }));
      this.signCue(i, T.charge + 320, () => s.play(v => {           // the quill scratches
        for (let k = 0; k < 5; k++) v.noise(v.ctx.currentTime + k * .2, .14, .011, 'bandpass', 3200 + k * 260, 2300, .15, 2.4);
      }));
    }

    startFinale(t) {
      const s = this.scene;
      s.cue(t + F.morph, () => s.play(v => {
        v.noise(v.ctx.currentTime, 1.5, .028, 'bandpass', 900, 320, .3);       // paper slides over wood
        for (let k = 0; k < 6; k++) v.tlink(k * 2 + 1, .2, .7 + k * .3, 1);       // gold runs along the tears
      }), true);
    }

    // The needle has a weight of its own: it swings past and comes back. Until the party is here it looks for its
    // north; a new piece draws it, and in the finale it points at the heart of the sign.
    step(dt) {
      const s = this.scene, t = s.time, nd = this.needle, finale = s.phase === 'finale';
      let want = -Math.PI / 2 + Math.sin(t / 2700) * .22 + Math.sin(t / 1130 + 1) * .09, pull = 14;
      const b = beat(t, 9000, 13);
      if (b.ms > 0 && b.ms < 1700) want += (b.rand() - .5) * 4.4;
      for (let i = 0; i < s.players.length; i++) { const age = this.age(i), p = this.torn.pieces[i]; if (age >= 0 && age < 2600) { want = Math.atan2(CY + p.y - COMPASS[1], p.x - COMPASS[0]); pull = 34; } }
      if (finale) { want = Math.atan2(CY - COMPASS[1], -COMPASS[0]); pull = 26; }
      const d = Math.min(.05, dt / 1000), off = Math.atan2(Math.sin(want - nd.a), Math.cos(want - nd.a));
      nd.v += (off * pull - nd.v * 2.1) * d;
      nd.a += nd.v * d;
      if (s.reduced) { nd.a = want; nd.v = 0; }
    }

    // A draught passes through the room now and then: 0–1 and where to.
    draught() {
      const s = this.scene, b = beat(s.time, 13000, 29);
      return s.reduced || b.ms < 0 || b.ms > 1600 ? 0 : Math.sin(Math.PI * b.ms / 1600);
    }

    // Where the pieces of those who have not come yet will lie: thin lines on the leather, one of them glimmers.
    places(ages) {
      const s = this.scene, t = s.time, ctx = this.ctx, u = s.unit, torn = this.torn, empty = ages.map((_, i) => i).filter(i => ages[i] < T.charge);
      if (!empty.length) return;
      const b = beat(t, 3400, 41), chosen = s.reduced || s.phase !== 'gathering' ? -1 : empty[Math.floor(b.rand() * empty.length)], glim = b.ms > 0 && b.ms < 2200 ? Math.sin(Math.PI * b.ms / 2200) : 0;
      ctx.save();
      ctx.translate(this.c.x, this.c.y); ctx.scale(u, u);
      for (const i of empty) {
        const piece = torn.pieces[i], near = ages[i] < 0 ? 0 : ages[i] / T.charge, k = i === chosen && ages[i] < 0 ? glim : 0, loop = piece.poly.concat([piece.poly[0]]), mark = this.marks[i];
        if (near > 0 || k > 0) { ctx.globalAlpha = .07 * k + .16 * near; ctx.fillStyle = near > 0 ? this.tint[i].ink : 'rgb(240,204,140)'; this.shape(piece.poly, ctx); ctx.fill(); }
        this.line(loop, 1.3, 'rgb(232,200,142)', .17 + .5 * k + .5 * near);
        ctx.globalAlpha = .26 + .6 * k + .6 * near; ctx.strokeStyle = 'rgb(232,200,142)'; ctx.lineWidth = 1.3; ctx.beginPath(); ctx.arc(mark.x, mark.y, 8.5 + 3 * k, 0, TAU); ctx.stroke();
        if (k > 0) {                      // a spark runs along the tear
          ctx.globalCompositeOperation = 'lighter';
          for (let j = 0; j < 7; j++) { const p = piece.poly[(Math.floor(b.ms / 2200 * piece.poly.length) + piece.poly.length * 2 - j) % piece.poly.length]; this.glow(this.sprites.glow.warm, p.x, p.y, 17 - j * 1.6, k * (1 - j / 7) * .8, ctx); }
          ctx.globalCompositeOperation = 'source-over';
        }
      }
      ctx.restore();
      ctx.globalAlpha = 1;
    }

    // Moonlight from the window lies across the table; the leaves outside stir in it.
    // On the pale parchment it must be weaker than on the wood, so it is laid twice: under the pieces and over them.
    moonlight(level, gust, over = false) {
      const s = this.scene, t = s.reduced ? 0 : s.time, ctx = this.ctx, u = s.unit, m = this.moon, q = m.ctx;
      if (level <= .01) return;
      if (!over) { q.globalCompositeOperation = 'source-over'; q.globalAlpha = 1; q.clearRect(0, 0, 192, 192); q.drawImage(m.light, 0, 0, 192, 192); }
      q.globalCompositeOperation = 'destination-out';
      if (!over) m.twigs.forEach((twig, k) => {
        q.save(); q.translate(k ? 190 : 200, k ? 110 : -6); q.rotate((k ? .35 : 0) + Math.sin(t / 1500 + k * 2) * .06 + Math.sin(t / 610 + k) * .025 + gust * .16 * Math.sin(t / 190 + k));
        q.globalAlpha = k ? .72 : .86; q.drawImage(twig, -196, -8, 200, 200); q.restore();
      });
      const p = this.px(-250 + Math.sin(t / 21000) * 34, 20), cloud = s.reduced ? .85 : .74 + .18 * Math.sin(t / 4300) + .08 * Math.sin(t / 1900 + 2);
      ctx.save();
      ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = level * cloud;
      ctx.translate(p.x, p.y); ctx.transform(1, .16, -.52, 1, 0, 0); ctx.scale(u, u);
      ctx.drawImage(m.canvas, -330, -400, 660, 800);
      ctx.restore();
    }

    // The needle of the compass and the hands of the watch.
    instruments(gold) {
      const s = this.scene, ctx = this.ctx, u = s.unit, t = s.reduced ? 0 : s.time, hand = (len, w, color, a, tail = 0) => {
        ctx.strokeStyle = color; ctx.lineWidth = w; ctx.beginPath(); ctx.moveTo(-Math.cos(a) * tail, -Math.sin(a) * tail); ctx.lineTo(Math.cos(a) * len, Math.sin(a) * len); ctx.stroke();
      };
      ctx.save();
      ctx.translate(s.cx + COMPASS[0] * u, s.cy + COMPASS[1] * u); ctx.scale(u, u);
      for (const [dx, dy, red, pale] of [[2.4, 3.6, 'rgba(30,16,4,.36)', 'rgba(30,16,4,.36)'], [0, 0, gold > .5 ? '#f3b23c' : '#c4361f', '#e9edf6']]) {
        ctx.save(); ctx.translate(dx, dy); ctx.rotate(this.needle.a);
        ctx.fillStyle = red; ctx.beginPath(); ctx.moveTo(37, 0); ctx.lineTo(0, -5.4); ctx.lineTo(0, 5.4); ctx.closePath(); ctx.fill();
        ctx.fillStyle = pale; ctx.beginPath(); ctx.moveTo(-35, 0); ctx.lineTo(0, -5.4); ctx.lineTo(0, 5.4); ctx.closePath(); ctx.fill();
        ctx.restore();
      }
      ctx.fillStyle = '#8a6224'; ctx.beginPath(); ctx.arc(0, 0, 4.4, 0, TAU); ctx.fill();
      ctx.fillStyle = 'rgba(255,255,255,.16)'; ctx.beginPath(); ctx.ellipse(-15, -20, 22, 11, -.7, 0, TAU); ctx.fill();      // the glass
      ctx.restore();
      ctx.save();
      ctx.translate(s.cx + WATCH[0] * u, s.cy + WATCH[1] * u); ctx.scale(u, u); ctx.lineCap = 'round';
      const tick = t / 1000, snap = Math.floor(tick) + Math.min(1, (tick % 1) * 9), jolt = (tick % 1) * 9 < 1.6 ? Math.sin((tick % 1) * 9 * 3) * .05 : 0;
      hand(13.5, 2.6, '#2b2017', 5.1 + tick / 43200 * TAU); hand(20, 1.8, '#2b2017', .35 + tick / 3600 * TAU);
      hand(23, 1, '#b5391f', snap / 60 * TAU - Math.PI / 2 + jolt, 6);
      ctx.fillStyle = '#b5391f'; ctx.beginPath(); ctx.arc(0, 0, 1.8, 0, TAU); ctx.fill();
      ctx.fillStyle = 'rgba(255,255,255,.2)'; ctx.beginPath(); ctx.ellipse(-9, -12, 13, 6.4, -.7, 0, TAU); ctx.fill();
      ctx.restore();
    }

    // A moth goes round one candle, then crosses the table to the other.
    moth(level) {
      const s = this.scene, t = s.time, ctx = this.ctx, u = s.unit, P = 17000;
      if (s.reduced || level <= 0) return;
      const at = time => {
        const slot = Math.floor(time / P), q = easeInOut(((time % P) - P + 4200) / 4200), a = CANDLES[slot % 2], b = CANDLES[(slot + 1) % 2];
        const r = 62 + 20 * Math.sin(time / 730) + 12 * Math.sin(time / 310), w = time / 410 + Math.sin(time / 900) * .8, far = Math.sin(Math.PI * q);
        return {x: mix(a[0], b[0], q) + Math.cos(w) * r * (1 + far * .5), y: mix(a[1], b[1], q) + 10 + Math.sin(w) * r * .9 + far * 300};
      };
      const p = at(t), n = at(t + 40), turn = Math.atan2(n.y - p.y, n.x - p.x) + Math.PI / 2, flap = .35 + .65 * Math.abs(Math.sin(t / 34)), near = CANDLES.reduce((best, c) => Math.hypot(c[0] - p.x, c[1] - p.y) < Math.hypot(best[0] - p.x, best[1] - p.y) ? c : best);
      const d = Math.hypot(near[0] - p.x, near[1] - p.y) || 1, shade = {x: p.x + (p.x - near[0]) / d * 26, y: p.y + (p.y - near[1]) / d * 26 + 8};      // the shadow runs away from the flame
      for (const [q, k, wing, body, a] of [[shade, 1.7, '#000', '#000', .34], [p, 1, '#c9ab7c', '#5d4526', .95]]) {
        ctx.save(); ctx.translate(s.cx + q.x * u, s.cy + q.y * u); ctx.rotate(turn); ctx.scale(u * k * 1.5, u * k * 1.5); ctx.globalAlpha = a * level;
        ctx.fillStyle = wing;
        for (const side of [-1, 1]) { ctx.save(); ctx.scale(side * flap, 1); ctx.beginPath(); ctx.moveTo(0, -4); ctx.quadraticCurveTo(13, -12, 14, -2); ctx.quadraticCurveTo(12, 5, 8, 10); ctx.quadraticCurveTo(3, 7, 0, 3); ctx.fill(); ctx.restore(); }
        ctx.fillStyle = body; ctx.beginPath(); ctx.ellipse(0, 0, 1.8, 6.4, 0, 0, TAU); ctx.fill();
        ctx.restore();
      }
      ctx.globalAlpha = 1;
    }

    // Where a piece is now: {x, y} of its middle in the units of the map, its turn, its size, how high it is.
    pose(i, ft) {
      const s = this.scene, age = this.age(i);
      if (age < 0) return null;
      const piece = this.torn.pieces[i], rest = this.rest[i], reduced = s.reduced;
      let apart = 1;
      if (s.phase === 'finale') apart = 1 - (reduced ? ease((ft - 1200) / 1500) : easeInOut((ft - F.morph - rest.far * 500) / 1500));
      const x = piece.x + rest.dx * apart, y = piece.y + rest.dy * apart, rot = rest.rot * apart;
      if (reduced) return {x, y, rot, sc: 1, alpha: ease((age - 200) / 800), lift: 0};
      if (age < T.charge) {
        const q = age / T.charge, left = 1 - easeOut(q), far = left * 1180, bend = Math.sin(Math.PI * q) * 110 * rest.spin * left;
        const cos = Math.cos(rest.from), sin = Math.sin(rest.from);
        return {x: x + cos * far - sin * bend, y: y + sin * far + cos * bend, rot: rot + rest.spin * left * 1.15, sc: 1 + .34 * left, alpha: clamp01(q * 7), lift: left};
      }
      const since = age - T.charge;
      return {x, y, rot: rot + rest.spin * .022 * Math.exp(-since / 150) * Math.cos(since / 62), sc: 1, alpha: 1, lift: 0};
    }

    // A point of the map as it is on the screen while its piece is at `pose`.
    at(pose, piece, p) {
      const u = this.scene.unit, dx = (p.x - piece.x) * pose.sc, dy = (p.y - piece.y) * pose.sc, cos = Math.cos(pose.rot), sin = Math.sin(pose.rot);
      return {x: this.c.x + (pose.x + dx * cos - dy * sin) * u, y: this.c.y + (pose.y + dx * sin + dy * cos) * u};
    }

    drawPiece(i, pose) {
      const s = this.scene, ctx = this.ctx, u = s.unit, cut = this.cuts[i];
      ctx.save();
      ctx.translate(this.c.x + pose.x * u, this.c.y + pose.y * u);
      ctx.rotate(pose.rot);
      ctx.scale(pose.sc * u, pose.sc * u);
      ctx.globalAlpha = pose.alpha;
      if (pose.lift > .01) {      // in the air: the shadow falls far from the piece
        ctx.shadowColor = 'rgba(0,0,0,.5)'; ctx.shadowBlur = 30 * pose.lift * u * s.ratio;
        ctx.shadowOffsetX = 34 * pose.lift * u * s.ratio; ctx.shadowOffsetY = 56 * pose.lift * u * s.ratio;
      }
      ctx.drawImage(cut.canvas, cut.x, cut.y, cut.w, cut.h);
      ctx.restore();
    }

    draw(ft) {
      const s = this.scene, ctx = this.ctx, u = s.unit, t = s.time, reduced = s.reduced, finale = s.phase === 'finale';
      const n = s.players.length, c = this.c, sp = this.sprites, torn = this.torn;
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      ctx.drawImage(this.back.canvas, 0, 0, s.width, s.height);
      const rise = finale ? ease((ft - 300) / 3800) : 0;
      const ages = s.players.map((_, i) => this.age(i)), signs = s.players.map((_, i) => this.signAge(i)), poses = s.players.map((_, i) => this.pose(i, ft));
      const stars = poses.map((pose, i) => pose ? this.at(pose, torn.pieces[i], torn.stars[i]) : null), seals = poses.map((pose, i) => pose ? this.at(pose, torn.pieces[i], this.marks[i]) : null);
      const inked = signs.map(sa => sa < 0 ? 0 : reduced ? ease((sa - 600) / 900) : ease((sa - T.charge - 250) / 1250));

      const gust = this.draught();
      this.places(ages);
      this.instruments(rise);
      this.moonlight(.34 * (1 - .9 * rise), gust);
      ctx.globalCompositeOperation = 'source-over';
      // The pieces: those on the table first, the one in the air over them.
      const order = poses.map((_, i) => i).filter(i => poses[i]).sort((a, b) => poses[a].lift - poses[b].lift || ages[b] - ages[a]);
      for (const i of order) this.drawPiece(i, poses[i]);

      // The player's part of the sign is inked anew, from their place outwards — once the whole party is here.
      const tips = [];
      for (const i of order) {
        if (inked[i] <= 0) continue;
        for (const run of this.inked[i]) {
          const pts = partial(run, inked[i]).map(p => this.at(poses[i], torn.pieces[i], p));
          this.line(pts, 4.6 * u, rgb(INK), .9 * poses[i].alpha);
          if (inked[i] < 1 && !reduced) tips.push([i, pts[pts.length - 1]]);
        }
        const r = 9 * u * Math.min(1, inked[i] * 4), p = stars[i];      // the player's place in the sign
        ctx.globalAlpha = poses[i].alpha;
        ctx.fillStyle = rgb(INK); ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, TAU); ctx.fill();
        ctx.fillStyle = this.tint[i].ink; ctx.beginPath(); ctx.arc(p.x, p.y, r * .62, 0, TAU); ctx.fill();
      }
      ctx.globalAlpha = 1;
      // While the sign is gilded the map goes dim, so the gold is the brightest thing on the table.
      const quiet = !finale ? 0 : reduced ? ease((ft - 2700) / 600) : ease((ft - F.trace + 600) / 900);
      if (quiet > 0) {
        ctx.save();
        ctx.translate(c.x, c.y); ctx.scale(u, u);
        ctx.fillStyle = rgb([46, 26, 8], .4 * quiet);
        for (const piece of torn.pieces) { this.shape(piece.poly, ctx); ctx.fill(); }
        ctx.restore();
      }
      // The seals of the players.
      for (const i of order) {
        const since = ages[i] - T.charge - 140, pop = reduced ? ease((ages[i] - 500) / 600) : backOut(since / 460);
        if (pop <= 0) continue;
        const r = 20 * u * pop * poses[i].sc, p = seals[i];
        ctx.save();
        ctx.shadowColor = 'rgba(0,0,0,.55)'; ctx.shadowBlur = 5 * u * s.ratio; ctx.shadowOffsetY = 2 * u * s.ratio;
        ctx.drawImage(this.tint[i].seal, p.x - r, p.y - r, r * 2, r * 2);
        ctx.restore();
      }

      this.moonlight(.11 * (1 - .9 * rise), gust, true);
      ctx.globalCompositeOperation = 'source-over';
      this.banks(this.smoke, .9 - .5 * rise, sp.smoke);
      this.moth(1 - rise);
      ctx.globalCompositeOperation = 'lighter';
      // Candlelight: two flames that never burn quite evenly; a draught bends them and takes half of their light.
      CANDLES.forEach(([x, y], k) => {
        const f = reduced ? 0 : Math.sin(t / 97 + k * 2.3) * .4 + Math.sin(t / 241 + k) * .4 + Math.sin(t / 53 + k * 4) * .2, p = {x: s.cx + x * u, y: s.cy + y * u}, low = 1 - .5 * gust;
        const lean = reduced ? {x: 0, y: 0} : {x: (Math.sin(t / 310 + k * 2) * 3 + gust * 13) * u, y: (Math.cos(t / 370 + k) * 3 - gust * 3) * u};
        this.glow(sp.soft.ember, p.x, p.y, (560 + 34 * f) * u, (.2 + .045 * f) * low + .08 * rise);
        this.glow(sp.soft.gold, p.x, p.y, (230 + 16 * f) * u, (.2 + .05 * f) * low);
        this.glow(sp.glow.warm, p.x, p.y, (74 + 9 * f) * u, .9 * low);
        for (let j = 0; j < 5; j++) this.glow(j < 2 ? sp.core : sp.glow.warm, p.x + lean.x * j * .5, p.y + lean.y * j * .5, (j < 2 ? 7 - j : 24 - j * 3) * (1 + .1 * f) * u, .95 - j * .13);
      });
      if (rise > 0) this.glow(sp.soft.gold, c.x, c.y, HW * 1.7 * u, .2 * rise);
      // Dust in the light.
      for (const d of this.motes) {
        const x = ((d.x + (reduced ? 0 : t / 1000 * d.v)) % 1) * s.width, y = (d.y + (reduced ? 0 : Math.sin(t / 5200 + d.p) * .03)) * s.height;
        this.glow(sp.glow.warm, x, y, d.size * 3 * u, reduced ? .22 : .16 + .16 * Math.sin(t / 1300 + d.p));
      }
      // A piece lands: dust flies from under its edges, and the tears it shares with its neighbours catch the light.
      for (const i of order) {
        const since = ages[i] - T.charge;
        if (reduced || since < 0 || since > 800) continue;
        const piece = torn.pieces[i], e = easeOut(since / 800), mid = this.at(poses[i], piece, piece);
        for (let k = 0; k < 14; k++) {
          const p = this.at(poses[i], piece, piece.poly[Math.floor(k * piece.poly.length / 14)]), d = Math.hypot(p.x - mid.x, p.y - mid.y) || 1;
          this.glow(sp.soft.warm, p.x + (p.x - mid.x) / d * (4 + 36 * e) * u, p.y + (p.y - mid.y) / d * (4 + 36 * e) * u, (10 + 28 * e) * u, (1 - since / 800) * .17);
        }
      }
      for (const seam of this.seams) {
        const A = poses[seam.a], B = poses[seam.b];
        if (!A || !B || A.lift > 0 || B.lift > 0) continue;
        const since = Math.min(ages[seam.a], ages[seam.b]) - T.charge, flash = reduced || since > 1500 ? 0 : 1 - since / 1500;
        const ox = (A.x - torn.pieces[seam.a].x + B.x - torn.pieces[seam.b].x) / 2, oy = (A.y - torn.pieces[seam.a].y + B.y - torn.pieces[seam.b].y) / 2;
        const pts = seam.line.map(p => ({x: c.x + (p.x + ox) * u, y: c.y + (p.y + oy) * u}));
        const gold = !finale ? 0 : reduced ? ease((ft - 1500) / 1500) : easeInOut((ft - F.morph - 500 - seam.far * 800) / 1300);
        this.line(pts, 7 * u, 'rgb(255,190,110)', (.05 + .3 * flash) * (1 - gold));
        this.line(pts, 2 * u, 'rgb(255,226,170)', (.1 + .5 * flash) * (1 - gold));
        if (gold <= 0) continue;
        const run = partial(pts, gold), tip = run[run.length - 1];
        ctx.globalCompositeOperation = 'source-over';      // gold in a mended tear is metal: a dark edge, a gold body
        this.line(run, 5.4 * u, 'rgb(78,44,10)', .8);
        this.line(run, 3.2 * u, 'rgb(230,166,48)', 1);
        ctx.globalCompositeOperation = 'lighter';
        this.line(run, 10 * u, 'rgb(255,186,100)', .12);
        this.line(run, 1 * u, 'rgb(255,247,226)', .85);
        if (gold < 1 && !reduced) { this.glow(sp.glow.gold, tip.x, tip.y, 30 * u, .9); this.glow(sp.core, tip.x, tip.y, 2.6 * u, 1); }
      }
      // The sparks that ink the sign, and the light of the seals.
      for (const [i, p] of tips) { this.glow(this.tint[i].glow, p.x, p.y, 26 * u, .95); this.glow(sp.core, p.x, p.y, 2.4 * u, 1); }
      for (const i of order) {
        const since = ages[i] - T.charge - 140, p = seals[i], star = stars[i], lead = (signs[i] - T.charge + 250) / 500;
        if (!reduced && since < 0) continue;
        if (!reduced && signs[i] > 0 && lead > 0 && lead < 1) for (let j = 0; j < 8; j++) {      // a spark leaves the seal for the player's place in the sign
          const q = easeInOut(clamp01(lead - j * .03));
          this.glow(this.tint[i].glow, mix(p.x, star.x, q), mix(p.y, star.y, q), (24 - j * 2) * u, 1 - j / 8);
        }
        const on = reduced ? ease((ages[i] - 500) / 600) : 1, burst = reduced || since > 900 ? 0 : 1 - easeOut(since / 900);
        const pulse = reduced ? 1 : 1 + .08 * Math.sin(t / 900 + i * 1.3), gold = finale ? this.goldAt(i, ft) : {flare: 0, hold: 0};
        this.glow(this.tint[i].glow, p.x, p.y, (52 + 80 * burst) * u * pulse, (.5 + .4 * burst) * on * (1 - gold.hold));
        if (burst > 0) { this.glow(sp.spike, p.x, p.y, (50 + 170 * burst) * u, burst * .85); this.glow(sp.glow.white, p.x, p.y, 40 * burst * u, burst); }
        this.glow(this.tint[i].glow, star.x, star.y, 34 * u * pulse, .6 * inked[i] * (1 - gold.hold));
        if (gold.flare > 0 || gold.hold > 0) {
          this.glow(sp.glow.gold, star.x, star.y, (56 + 96 * gold.flare) * u, Math.max(gold.flare, gold.hold * .9));
          if (!reduced) this.glow(sp.spikeGold, star.x, star.y, (70 + 130 * gold.flare) * u, gold.flare * .85);
        }
      }
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
      if (finale) this.goldSign(ft, p => this.place(p), SCALE, true);
      for (let i = 0; i < n; i++) this.label(i, this.anchors[i], seals[i] || this.anchors[i], ft);
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = 1;
    }
  }

  Scene.registerIntro('map', {name: 'Разорванная карта', label: 'Карта участников', create: scene => new MapIntro(scene)});
})();
