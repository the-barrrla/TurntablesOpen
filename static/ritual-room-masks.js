/* Room «Маски»: the moonlit hall of a masquerade — the Moon Palace of the tutorial. The hall is lost in haze, tall
   windows are narrow strips of moonlight, the floor mirrors them like still water. A mask of every player floats at
   eye level on a thin cane, and it is put together part by part as the player goes on: the outline is drawn with a
   line of the player's colour, the mask is filled with dark lacquer, gold filigree grows on its brow, small lights
   are set along its edge, two ribbons unroll from its temples, and at the end a warm light wakes in its eyes. A ready
   mask rises, a feather of light grows over it. The mood «rework» puts the eyes out and lets the ribbons hang.
   The shape of a mask belongs to the seat, never to the hero. When all are ready, thin rays go from the eyes of
   every mask to the great sign and the masks melt into the haze. */
(function () {
  'use strict';
  const Scene = window.RitualScene, kit = Scene.kit;
  const {TAU, HUES, clamp01, ease, easeInOut, easeOut, mix, rng} = kit;
  const FLOOR = 158, HANG = -58, PARTS = 6;            // the edge of the floor, the height of the masks, the parts of a mask
  const BX = 132, BT = 108, BB = 96;                   // the box of a mask in its own units: half the width, up, down
  const CHIME = [523.25, 587.33, 659.25, 783.99, 880, 1046.5, 1174.66, 1318.51];
  const tone = (c, k, w = 0) => `rgb(${c.map(v => Math.round(Math.min(255, mix(v * k, 255, w)))).join(',')})`;

  // A smooth line through the points; a point marked [x, y, 1] is a sharp corner.
  const spline = (pts, closed = true, steps = 7) => {
    const n = pts.length, out = [], at = k => pts[closed ? ((k % n) + n) % n : Math.max(0, Math.min(n - 1, k))], last = closed ? n : n - 1;
    for (let i = 0; i < last; i++) {
      const p1 = at(i), p2 = at(i + 1), p0 = p1[2] ? p1 : at(i - 1), p3 = p2[2] ? p2 : at(i + 2);
      for (let s = 0; s < steps; s++) {
        const t = s / steps, t2 = t * t, t3 = t2 * t;
        out.push([.5 * (2 * p1[0] + (p2[0] - p0[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (3 * p1[0] - p0[0] - 3 * p2[0] + p3[0]) * t3),
          .5 * (2 * p1[1] + (p2[1] - p0[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (3 * p1[1] - p0[1] - 3 * p2[1] + p3[1]) * t3)]);
      }
    }
    if (!closed) out.push([pts[n - 1][0], pts[n - 1][1]]);
    return out;
  };
  const flip = line => line.map(([x, y, s]) => [-x, y, s]);
  const both = lines => lines.flatMap(l => [l, flip(l)]);
  // The right half of an outline, from the top of the brow down to the chin → the whole closed outline.
  const whole = half => [...half, ...flip(half.slice(1, -1)).reverse()];
  const lens = (x, y, w, h, tilt) => {
    const pts = [], c = Math.cos(-tilt), s = Math.sin(-tilt), put = (a, b) => pts.push([x + a * c - b * s, y + a * s + b * c]);
    for (let k = 0; k <= 12; k++) { const q = k / 12 * 2 - 1; put(q * w, -h * (1 - q * q)); }
    for (let k = 11; k >= 1; k--) { const q = k / 12 * 2 - 1; put(q * w, h * .8 * (1 - q * q)); }
    return pts;
  };
  const ring = (x, y, r, many = 20) => Array.from({length: many + 1}, (_, k) => [x + Math.cos(k / many * TAU) * r, y + Math.sin(k / many * TAU) * r]);
  const rhomb = (x, y, w, h) => [[x, y - h], [x + w, y], [x, y + h], [x - w, y], [x, y - h]];
  const spark = (x, y, r, k = .36) => Array.from({length: 9}, (_, j) => { const a = -Math.PI / 2 + j * Math.PI / 4, q = j % 2 ? r * k : r; return [x + Math.cos(a) * q, y + Math.sin(a) * q]; });
  const crescent = (cx, cy, R, d, r) => {
    const x = (R * R - r * r + d * d) / (2 * d), y = Math.sqrt(R * R - x * x), a = Math.atan2(y, x), b = Math.atan2(y, x - d), pts = [];
    for (let k = 0; k <= 28; k++) { const q = mix(a, TAU - a, k / 28); pts.push([cx + Math.cos(q) * R, cy + Math.sin(q) * R]); }
    for (let k = 0; k <= 22; k++) { const q = mix(TAU - b, b, k / 22); pts.push([cx + d + Math.cos(q) * r, cy + Math.sin(q) * r]); }
    return pts;
  };
  // The gold of the brow and of the cheek, the same family for every shape: `b` — the height of the brow line,
  // `c` — the lowest point of the cheek curl, `o` — how far the ornament goes aside.
  const browCurl = (b, o) => spline([[6, b + 12], [.3 * o, b + 2], [.6 * o, b - 2], [.85 * o, b + 2], [.93 * o, b + 10], [.85 * o, b + 15], [.77 * o, b + 12], [.79 * o, b + 7]], false, 6);
  const cheekCurl = (c, o) => spline([[.3 * o, c - 6], [.5 * o, c], [.72 * o, c - 2], [.86 * o, c - 10], [.83 * o, c - 17], [.75 * o, c - 16], [.76 * o, c - 11]], false, 6);
  const leaf = (b, o) => spline([[12, b + 5], [.26 * o, b - 2], [.4 * o, b - 3.5]], false, 5);

  // Eight shapes, one for a seat. `half` — the right half of the outline; `eye` — x, y, half the width, half the
  // height, the tilt; `gold` — the lines of the filigree; `extra` — closed pieces behind the mask (a crescent, wings);
  // `temple` — where a ribbon is tied, `stick` — where the cane holds the mask, `plume` — where the feather grows.
  const SHAPES = [
    {name: 'коломбина', half: [[0, -34], [26, -42], [54, -48], [80, -44, 1], [90, -20], [84, 6], [68, 26], [46, 37], [26, 31], [16, 20], [9, 30], [0, 35]],
      eye: [36, -6, 21, 10.5, .14], gold: () => [rhomb(0, -22, 4.5, 8.5), ...both([browCurl(-32, 72), cheekCurl(28, 72), leaf(-32, 72)])], temple: [87, -14], stick: [44, 37], plume: [-16, -41]},
    {name: 'полумесяц', half: [[0, -28], [28, -36], [56, -38], [78, -30], [86, -10], [78, 12], [58, 26], [36, 30], [18, 22], [8, 26], [0, 28]],
      eye: [34, -6, 20, 10, .1], extra: [crescent(-50, -18, 56, 18, 49)], gold: () => [crescent(0, -19, 7.5, 3.4, 6), ...both([browCurl(-25, 66), cheekCurl(22, 66)]), ...[[-91, -30], [-97, -12], [-90, 6]].map(([x, y]) => spark(x, y, 4.6))], temple: [84, -12], stick: [38, 30], plume: [14, -37]},
    {name: 'солнце', half: [[0, -66, 1], [11, -42, 1], [25, -62, 1], [35, -41, 1], [50, -58, 1], [58, -39, 1], [75, -50, 1], [77, -31, 1], [95, -33, 1], [87, -15], [85, 5], [70, 24], [46, 34], [26, 28], [16, 18], [8, 26], [0, 30]],
      eye: [36, -6, 20, 10, .12], gold: () => [ring(0, -24, 6.2, 16), ...Array.from({length: 8}, (_, k) => { const a = k / 8 * TAU; return [[Math.cos(a) * 9, -24 + Math.sin(a) * 9], [Math.cos(a) * 13, -24 + Math.sin(a) * 13]]; }), ...both([browCurl(-27, 68), cheekCurl(25, 68)])], temple: [86, -12], stick: [44, 34], plume: [-30, -40]},
    {name: 'звезда', half: [[0, -72, 1], [14, -40, 1], [52, -58, 1], [62, -36, 1], [100, -26, 1], [80, -6], [82, 8], [66, 26], [44, 34], [26, 28], [16, 18], [8, 26], [0, 30]],
      eye: [36, -6, 20, 10, .12], gold: () => [spark(0, -25, 9), ...both([browCurl(-27, 66), cheekCurl(25, 66), spark(60, -46, 4.4)])], temple: [82, -4], stick: [44, 34], plume: [-26, -42]},
    {name: 'вольто', half: [[0, -76], [30, -72], [54, -54], [66, -22], [64, 10], [54, 40], [36, 62], [16, 76], [0, 80]],
      eye: [27, -14, 17, 8.5, .08], gold: () => [rhomb(0, -52, 4, 8), ...both([browCurl(-46, 54), cheekCurl(42, 50)]), spline([[-11, 52], [-5, 48.5], [0, 50.5], [5, 48.5], [11, 52]], false, 5), spline([[-11, 52], [0, 57.5], [11, 52]], false, 6), spline([[0, -4], [-2.5, 16], [0, 24]], false, 6)], temple: [65, -24], stick: [22, 74], plume: [-14, -73]},
    {name: 'домино', half: [[0, -30], [36, -37], [72, -34], [94, -16], [92, 8], [72, 26], [42, 30], [20, 22], [8, 26], [0, 28]],
      eye: [40, -5, 23, 9, .04], gold: () => [ring(0, -18, 3.6, 12), ...both([browCurl(-26, 78), cheekCurl(23, 76), ring(18, -24, 1.8, 8)])], temple: [93, -8], stick: [46, 30], plume: [-20, -34]},
    {name: 'крылатая', half: [[0, -32], [28, -40], [56, -42], [78, -34], [86, -14], [80, 8], [64, 26], [44, 35], [26, 29], [16, 19], [8, 27], [0, 31]],
      eye: [36, -6, 21, 10, .16], extra: both([spline([[56, -38], [70, -60], [102, -90, 1], [96, -66], [118, -74, 1], [106, -50], [124, -52, 1], [108, -34], [94, -20], [76, -24]], true, 5)]),
      gold: () => [rhomb(0, -21, 4.2, 8), ...both([browCurl(-29, 66), cheekCurl(26, 70), [[70, -44], [96, -80]], [[80, -40], [110, -68]], [[88, -34], [116, -51]]])], temple: [84, -8], stick: [42, 35], plume: [0, -34]},
    {name: 'арлекин', half: [[0, -50, 1], [18, -36], [52, -42], [84, -52, 1], [90, -18], [78, 12], [54, 40, 1], [32, 26], [16, 16], [8, 26], [0, 30]],
      eye: [36, -6, 21, 10, .2], gold: () => [rhomb(0, -30, 6, 11), ...both([rhomb(17, -27, 5, 7.5), rhomb(32, -30, 4.6, 6.6), rhomb(47, -32, 4.2, 6), rhomb(61, -33, 3.8, 5.4), rhomb(74, -34, 3.2, 4.6), cheekCurl(26, 70)])], temple: [88, -22], stick: [50, 38], plume: [-22, -38]}
  ];

  class MasksRoom extends kit.RoomBase {
    constructor(scene) {
      super(scene, 'masks');
      const rand = rng(4107);
      this.tint = scene.players.map((_, i) => { const c = HUES[i % HUES.length]; return {rgb: c, glow: kit.glowSprite(c), soft: kit.softSprite(c), deep: tone(c, .2), mid: tone(c, .62), light: tone(c, 1, .3), hot: tone(c, 1, .7)}; });
      this.masks = scene.players.map((_, i) => this.design(SHAPES[i % SHAPES.length], rng(611 + i * 53)));
      this.haze = [{x: -520, y: -150, r: 640, c: 'indigo', a: .5, v: 13000}, {x: 470, y: -110, r: 660, c: 'violet', a: .2, v: 15000}, {x: -40, y: 60, r: 820, c: 'indigo', a: .42, v: 10000}, {x: 300, y: -260, r: 520, c: 'teal', a: .16, v: 17000}].map(h => ({...h, p: rand() * TAU}));
      this.dust = Array.from({length: 90}, () => ({x: (rand() * 2 - 1) * 1000, y: rand(), v: .003 + rand() * .008, p: rand() * TAU, s: .5 + rand() * .9}));
      const bank = (many, y, dy, h, a, v) => Array.from({length: many}, (_, k) => ({x: rand() * 2600, y: y + (rand() - .5) * dy, w: 480 + rand() * 520, h: h * (.7 + rand() * .6), v: (k % 2 ? 1 : -1) * (v + rand() * v), a: a * (.7 + rand() * .6), p: rand() * TAU}));
      this.low = bank(7, FLOOR + 6, 30, 44, .5, 9); this.far = bank(5, 40, 120, 90, .32, 6);
      this.pale = kit.mistSprite([132, 150, 222], 17);
      this.shine = kit.canvas(2, 2);
    }

    // A shape in the units of a mask: the outline in two halves from the brow down, the eyes, the gold, the lights.
    design(shape, rand) {
      const out = spline(whole(shape.half)), half = out.length / 2, [ex, ey, ew, eh, tilt] = shape.eye;
      const right = out.slice(0, half + 1), left = [out[0], ...out.slice(half).reverse()];
      const eyes = [lens(ex, ey, ew, eh, tilt), lens(ex, ey, ew, eh, tilt).map(([x, y]) => [-x, y])];
      // lights along the upper edge: from temple to temple over the brow, a step inside the outline
      const upper = [...left.filter(p => p[1] < ey + 4).reverse(), ...right.filter(p => p[1] < ey + 4).slice(1)];
      let length = 0; const run = upper.map((p, k) => (length += k ? Math.hypot(p[0] - upper[k - 1][0], p[1] - upper[k - 1][1]) : 0));
      const gems = Array.from({length: 9}, (_, k) => { const at = length * (k + .5) / 9, j = Math.max(1, run.findIndex(d => d >= at)), q = (at - run[j - 1]) / Math.max(1e-6, run[j] - run[j - 1]), x = mix(upper[j - 1][0], upper[j][0], q), y = mix(upper[j - 1][1], upper[j][1], q), d = Math.hypot(x, y - ey) || 1; return {x: x - x / d * 6.5, y: y - (y - ey) / d * 6.5, p: rand() * TAU, big: k === 4}; });
      const order = [4, 3, 5, 2, 6, 1, 7, 0, 8];                  // the lights come on from the brow to the temples
      gems.forEach((g, k) => { g.n = order.indexOf(k); });
      return {shape, out, right, left, eyes, eye: [ex, ey, ew, eh], gold: shape.gold(), extra: shape.extra || [], gems, top: Math.min(...out.map(p => p[1])), key: '', body: kit.canvas(2, 2), sil: kit.canvas(2, 2), wave: rand() * TAU};
    }

    arrange() {
      const s = this.scene, n = s.players.length, u = s.unit, pitch = this.pitch = Math.min(244, 1500 / n), K = this.K = Math.min(1.12, (pitch - 34) / 186);
      this.xs = s.players.map((_, i) => (i - (n - 1) / 2) * pitch);
      this.ys = this.xs.map(x => HANG + 30 * Math.pow(x / 640, 2));
      this.anchors = this.xs.map((x, i) => this.px(x, this.ys[i]));
      this.masks.forEach(m => { m.key = ''; m.silKey = ''; });
      this.back = this.paintBack();
      this.nodes.forEach((node, i) => { const p = this.px(this.xs[i], 214); this.put(node.card, p.x, p.y, (pitch - 22) * u); const size = 30 * Math.max(.8, K) * u, q = this.px(this.xs[i], this.ys[i] - 128 * K); this.put(node.icon, q.x, q.y - size / 2, size); });
    }

    // ---- What is painted once: the hall, the windows, the floor ---------------------------------------------
    paintBack() {
      const s = this.scene, {canvas: sheet, ctx} = this.sheet(), u = s.unit, o = this.px(0, 0), X = s.width / 2 / u + 20, Y = s.height / 2 / u + 20;
      ctx.translate(o.x, o.y); ctx.scale(u, u);
      let g = ctx.createLinearGradient(0, -Y, 0, FLOOR); g.addColorStop(0, '#020208'); g.addColorStop(.55, '#05071a'); g.addColorStop(1, '#0b0f2c'); ctx.fillStyle = g; ctx.fillRect(-X, -Y, X * 2, Y + FLOOR);
      g = ctx.createLinearGradient(0, FLOOR, 0, Y); g.addColorStop(0, '#090c26'); g.addColorStop(.35, '#050716'); g.addColorStop(1, '#020208'); ctx.fillStyle = g; ctx.fillRect(-X, FLOOR, X * 2, Y - FLOOR);
      const wins = this.wins = [-770, -462, -154, 154, 462, 770], w = 12, base = FLOOR - 1, arch = -286, tip = -356;
      const lancet = (x, k = 1) => { const h = w * k; ctx.beginPath(); ctx.moveTo(x - h, base); ctx.lineTo(x - h, arch); ctx.quadraticCurveTo(x - h, arch - 48, x, tip); ctx.quadraticCurveTo(x + h, arch - 48, x + h, arch); ctx.lineTo(x + h, base); ctx.closePath(); };
      const oval = (x, y, rx, ry, color, alpha) => { const r = ctx.createRadialGradient(0, 0, 0, 0, 0, 1); r.addColorStop(0, `rgba(${color},${alpha})`); r.addColorStop(1, `rgba(${color},0)`); ctx.save(); ctx.translate(x, y); ctx.scale(rx, ry); ctx.fillStyle = r; ctx.beginPath(); ctx.arc(0, 0, 1, 0, TAU); ctx.fill(); ctx.restore(); };
      ctx.globalCompositeOperation = 'lighter';
      for (const x of wins) {
        // the haze around a window, the light in the air falling aside to the floor
        oval(x, -120, 150, 330, '104,128,236', .13);
        g = ctx.createLinearGradient(x, tip, x + 230, FLOOR + 70); g.addColorStop(0, 'rgba(150,176,255,.03)'); g.addColorStop(.6, 'rgba(120,146,240,.011)'); g.addColorStop(1, 'rgba(120,146,240,0)'); ctx.fillStyle = g;
        for (const d of [0, 9, 18, 27]) { ctx.beginPath(); ctx.moveTo(x - w + d * .15, tip + 40); ctx.lineTo(x + w - d * .15, tip + 40); ctx.lineTo(x + w + 290 - d * 1.6, FLOOR + 90); ctx.lineTo(x - w + 150 + d * 1.6, FLOOR + 90); ctx.closePath(); ctx.fill(); }
        // the window itself: a strip of moonlight with no frame, lost in the haze near the floor
        ctx.save(); ctx.shadowColor = 'rgba(120,150,255,.8)'; ctx.shadowBlur = 38 * u * s.ratio;
        g = ctx.createLinearGradient(0, tip, 0, base); g.addColorStop(0, 'rgba(216,228,255,.78)'); g.addColorStop(.4, 'rgba(158,182,252,.46)'); g.addColorStop(.8, 'rgba(112,134,226,.2)'); g.addColorStop(1, 'rgba(96,118,210,.1)'); ctx.fillStyle = g; lancet(x); ctx.fill(); ctx.restore();
        // the floor keeps it like still water: a long soft streak and a pool of light under the shaft
        ctx.save(); ctx.beginPath(); ctx.rect(-X, FLOOR, X * 2, Y); ctx.clip(); oval(x, FLOOR, 15, 210, '158,182,255', .3); oval(x, FLOOR, 46, 270, '120,146,240', .12); ctx.restore();
        oval(x + 214, FLOOR + 74, 180, 24, '150,176,255', .1);
      }
      g = ctx.createLinearGradient(0, FLOOR - 4, 0, FLOOR + 6); g.addColorStop(0, 'rgba(150,176,255,0)'); g.addColorStop(.45, 'rgba(150,176,255,.14)'); g.addColorStop(1, 'rgba(150,176,255,0)'); ctx.fillStyle = g; ctx.fillRect(-X, FLOOR - 4, X * 2, 10);
      // the corners of the hall are lost in the dark
      ctx.globalCompositeOperation = 'source-over'; g = ctx.createRadialGradient(0, -40, 380, 0, -40, 1040); g.addColorStop(0, 'rgba(1,1,6,0)'); g.addColorStop(1, 'rgba(1,1,6,.72)'); ctx.fillStyle = g; ctx.fillRect(-X, -Y, X * 2, Y * 2);
      return sheet;
    }

    // ---- A mask as it stands now, painted into a picture of its own; again only when it changes -------------
    begin(c, K) { const k = K * this.scene.ratio * this.scene.unit, w = Math.ceil(BX * 2 * k), h = Math.ceil((BT + BB) * k); if (c.width !== w || c.height !== h) { c.width = w; c.height = h; } const ctx = c.getContext('2d'); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over'; ctx.clearRect(0, 0, w, h); ctx.setTransform(k, 0, 0, k, BX * k, BT * k); ctx.lineCap = ctx.lineJoin = 'round'; return ctx; }
    trace(ctx, pts, q = 1) { const n = q >= 1 ? pts.length : Math.max(2, Math.ceil(pts.length * q)); ctx.moveTo(pts[0][0], pts[0][1]); for (let k = 1; k < n; k++) ctx.lineTo(pts[k][0], pts[k][1]); }
    face(ctx, m) { ctx.beginPath(); this.trace(ctx, m.out); ctx.closePath(); for (const e of m.eyes) { this.trace(ctx, e); ctx.closePath(); } }

    // The lacquered part of the mask in white: the moonlight runs over it.
    silhouette(m) {
      const key = String(this.K * this.scene.unit); if (m.silKey === key) return m.sil; m.silKey = key; const ctx = this.begin(m.sil, this.K); ctx.fillStyle = '#fff';
      for (const piece of m.extra) { ctx.beginPath(); this.trace(ctx, piece); ctx.closePath(); ctx.fill(); }
      this.face(ctx, m); ctx.fill('evenodd'); return m.sil;
    }

    picture(i, p, ready) {
      const m = this.masks[i], key = `${Math.round(p * 80)} ${Math.round(ready * 30)}`; if (m.key === key) return m.body; m.key = key;
      const ctx = this.begin(m.body, this.K), tint = this.tint[i], line = clamp01(p), fill = clamp01(p - 1), gold = clamp01(p - 2);
      const stroke = (pts, q, width, color, alpha) => { if (q <= 0 || alpha <= 0) return; ctx.globalAlpha = alpha; ctx.strokeStyle = color; ctx.lineWidth = width; ctx.beginPath(); this.trace(ctx, pts, q); ctx.stroke(); };
      // a breath on glass: the place of the mask before the first line
      ctx.strokeStyle = 'rgba(176,196,255,1)'; ctx.lineWidth = 1; ctx.globalAlpha = .26 * (1 - .8 * line); this.face(ctx, m); ctx.stroke(); for (const piece of m.extra) { ctx.beginPath(); this.trace(ctx, piece); ctx.closePath(); ctx.stroke(); }
      if (fill > 0) {
        // the lacquer comes down from the brow
        ctx.save(); ctx.beginPath(); ctx.rect(-BX, -BT, BX * 2, (BT + BB) * easeInOut(fill)); ctx.clip(); ctx.globalAlpha = 1;
        const g = ctx.createLinearGradient(-40, m.top, 30, 60); g.addColorStop(0, tone(tint.rgb, .3, .06)); g.addColorStop(.4, tone(tint.rgb, .13)); g.addColorStop(1, '#05060e'); ctx.fillStyle = g;
        for (const piece of m.extra) { ctx.beginPath(); this.trace(ctx, piece); ctx.closePath(); ctx.fill(); }
        this.face(ctx, m); ctx.fill('evenodd');
        ctx.save(); this.face(ctx, m); ctx.clip('evenodd'); ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = .3; ctx.drawImage(tint.soft, -110, m.top - 60, 150, 130); ctx.globalAlpha = .16; ctx.drawImage(this.sprites.soft.white, -70, m.top - 26, 90, 60); ctx.restore();
        ctx.restore();
      }
      // the outline: both sides at once, from the brow down; then the eyes
      for (const [width, color, alpha] of [[5.2, tint.mid, .34], [1.7, tint.light, 1]]) {
        for (const side of [m.right, m.left]) stroke(side, easeInOut(line * 1.35), width, color, alpha);
        for (const piece of m.extra) stroke([...piece, piece[0]], easeInOut(line * 1.35 - .1), width * .9, color, alpha);
        for (const e of m.eyes) stroke([...e, e[0]], easeInOut((line - .5) * 2), width * .8, color, alpha);
      }
      // the gold of the brow, line after line
      if (gold > 0) m.gold.forEach((pts, k) => { const q = easeInOut(gold * 1.7 - k / m.gold.length * .7); stroke(pts, q, 3.6, 'rgb(255,160,72)', .22); stroke(pts, q, 1.15, '#f3d08e', 1); });
      if (ready > 0) { for (const side of [m.right, m.left]) { stroke(side, 1, 6, 'rgb(255,170,80)', .3 * ready); stroke(side, 1, 1.5, '#ffe9bd', .85 * ready); } }
      ctx.globalAlpha = 1; return m.body;
    }

    // ---- Every frame ----------------------------------------------------------------------------------------
    paint(ctx, t) {
      const s = this.scene, u = s.unit, W = s.width, H = s.height, reduced = s.reduced, sp = this.sprites, n = s.players.length, wave = (v, p) => reduced ? .5 : .5 + .5 * Math.sin(t / v + p), left = this.leaving();
      ctx.drawImage(this.back, 0, 0, W, H); ctx.globalCompositeOperation = 'lighter';
      for (const h of this.haze) { const p = this.px(h.x + (reduced ? 0 : 60 * Math.sin(t / h.v + h.p)), h.y + (reduced ? 0 : 26 * Math.cos(t / h.v * 1.3 + h.p))), r = h.r * u; ctx.globalAlpha = h.a; ctx.drawImage(sp.soft[h.c], p.x - r, p.y - r * .7, r * 2, r * 1.4); }
      ctx.globalCompositeOperation = 'source-over'; this.banks(this.far, .7, this.pale); ctx.globalCompositeOperation = 'lighter';
      // dust in the moonlight
      for (const d of this.dust) { const f = reduced ? d.y : (d.y + t / 1000 * d.v) % 1, x = d.x + 26 * Math.sin(t / 5200 + d.p), p = this.px(x, mix(-380, FLOOR + 30, f)), near = Math.min(...this.wins.map(w => Math.abs(x - w - 60 - 170 * f))), a = (.1 + .55 * clamp01(1 - near / 70)) * Math.sin(Math.PI * f) * (.5 + .5 * wave(1700, d.p)); this.glow(sp.glow.white, p.x, p.y, 5 * d.s * u, a); }
      // in the end the masks melt into the haze one after another, each after its rays have reached the sign
      for (let i = 0; i < n; i++) this.drawMask(i, t, wave, left < 0 ? 1 : 1 - .86 * ease((left - 2300 - i * 220) / 1700));
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1; this.banks(this.low, .8, this.pale);
      if (left >= 0) this.drawLeave(left, wave);
    }

    part(i) { return this.level(i) / this.scene.segments * PARTS; }
    // Where the mask hangs now, in scene units, and how it leans.
    pose(i, t) {
      const reduced = this.scene.reduced, ready = this.readiness(i), m = this.masks[i];
      return {x: this.xs[i] + (reduced ? 0 : 3 * Math.sin(t / 2900 + m.wave)), y: this.ys[i] - 22 * ready + (reduced ? 0 : 5 * Math.sin(t / 1900 + m.wave * 2)), a: reduced ? 0 : .03 * Math.sin(t / 2500 + m.wave * 3)};
    }

    drawMask(i, t, wave, fade) {
      const lit = this.lit(i); if (lit <= 0) return;
      const ctx = this.ctx, s = this.scene, u = s.unit, K = this.K, sp = this.sprites, m = this.masks[i], tint = this.tint[i], node = this.nodes[i], reduced = s.reduced;
      const p = this.part(i), ready = this.readiness(i), rework = this.mood(i, 'rework'), pose = this.pose(i, t), o = this.px(pose.x, pose.y), k = K * u, all = lit * fade * (1 - .3 * rework);
      const line = clamp01(p), fill = clamp01(p - 1), gems = clamp01(p - 3), ribbon = clamp01(p - 4), eyes = clamp01(p - 5) * (1 - rework);
      const since = t - node.at, step = !reduced && since > 0 && since < 1400 && node.to > node.from ? Math.sin(Math.PI * since / 1400) : 0;
      // the light of the player behind the mask and its trace on the floor
      ctx.globalCompositeOperation = 'lighter';
      const halo = (.1 + .14 * line + .12 * ready + .05 * wave(2100, i) + .5 * step) * all; this.glow(tint.soft, o.x, o.y, (128 + 40 * step) * k, halo);
      const pool = this.px(pose.x, FLOOR + 62); ctx.globalAlpha = Math.min(1, (.1 + .2 * line + .16 * ready) * all); ctx.drawImage(tint.soft, pool.x - 78 * k, pool.y - 92 * u, 156 * k, 184 * u);
      ctx.globalCompositeOperation = 'source-over';
      // the cane: a thin dark line with a thread of light, lost in the mist below
      const [sx, sy] = m.shape.stick, hold = this.at(o, pose.a, k, sx, sy), foot = this.px(pose.x + sx * K + 6, FLOOR - 4), caneA = (.14 + .86 * line) * all;
      const cg = ctx.createLinearGradient(0, hold.y, 0, foot.y); cg.addColorStop(0, `rgba(196,208,255,${.7 * caneA})`); cg.addColorStop(.6, `rgba(150,166,236,${.26 * caneA})`); cg.addColorStop(1, 'rgba(150,166,236,0)');
      const dark = ctx.createLinearGradient(0, hold.y, 0, foot.y); dark.addColorStop(0, `rgba(3,4,10,${.9 * caneA})`); dark.addColorStop(.55, `rgba(3,4,10,${.6 * caneA})`); dark.addColorStop(1, 'rgba(3,4,10,0)');
      ctx.globalAlpha = 1; ctx.lineCap = 'butt'; ctx.strokeStyle = dark; ctx.lineWidth = 3 * k; ctx.beginPath(); ctx.moveTo(hold.x, hold.y); ctx.lineTo(foot.x, foot.y); ctx.stroke(); ctx.strokeStyle = cg; ctx.lineWidth = 1 * k; ctx.beginPath(); ctx.moveTo(hold.x - .8 * k, hold.y); ctx.lineTo(foot.x - .8 * k, foot.y); ctx.stroke(); ctx.lineCap = 'round';
      // the ribbons go behind the mask
      if (ribbon > 0) for (const side of [1, -1]) this.ribbon(i, t, o, pose.a, k, side, ribbon, rework, all);
      // the mask itself
      const img = this.picture(i, p, ready), w = BX * 2 * k, h = (BT + BB) * k;
      ctx.save(); ctx.translate(o.x, o.y); ctx.rotate(pose.a); ctx.globalAlpha = all; ctx.drawImage(img, -BX * k, -BT * k, w, h);
      if (fill > 0 && !reduced) this.sheen(i, t, k, fill * all, ready);
      ctx.globalCompositeOperation = 'lighter';
      // small lights along the edge, one after another
      if (gems > 0) for (const g of m.gems) { const q = easeOut(gems * 9 * 1.12 - g.n); if (q <= 0) continue; const v = (.55 + .45 * Math.pow(wave(900 + g.n * 70, g.p), 2)) * all, r = (g.big ? 1.5 : 1) * k; this.glow(ready > .5 ? sp.glow.gold : tint.glow, g.x * k, g.y * k, 9 * r * q, .8 * v * q); this.glow(sp.core, g.x * k, g.y * k, 1.9 * r * q, v * q); }
      // a warm light in the eye slits: the hero is with the Master; gold when the Master said yes
      if (eyes > 0 || ready > 0) {
        const glow = Math.max(eyes, ready) * (1 - rework) * all, v = .8 + .2 * wave(1300, i * 1.7), [ex, ey, ew, eh] = m.eye, gold = ready > .5;
        m.eyes.forEach((e, side) => {
          const x = (side ? -ex : ex) * k, y = ey * k, g = ctx.createRadialGradient(x, y, 0, x, y, ew * k);
          g.addColorStop(0, gold ? 'rgb(255,224,158)' : 'rgb(255,190,112)'); g.addColorStop(.55, gold ? 'rgb(246,170,70)' : 'rgb(226,118,52)'); g.addColorStop(1, gold ? 'rgb(170,92,30)' : 'rgb(128,52,26)');
          ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = Math.min(1, glow * v); ctx.fillStyle = g; ctx.beginPath(); e.forEach(([px, py], j) => ctx[j ? 'lineTo' : 'moveTo'](px * k, py * k)); ctx.closePath(); ctx.fill();
          ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = Math.min(1, .34 * glow * v); ctx.drawImage(gold ? sp.soft.gold : sp.soft.ember, x - ew * 2 * k, y - eh * 3.2 * k, ew * 4 * k, eh * 6.4 * k);
        });
      }
      if (ready > 0) this.plume(m, k, ready, wave, all);
      ctx.restore(); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }

    // A point of the mask (its own units) on the screen.
    at(o, a, k, x, y) { const c = Math.cos(a), s = Math.sin(a); return {x: o.x + (x * c - y * s) * k, y: o.y + (x * s + y * c) * k}; }

    // The moonlight runs over the lacquer now and then; a gold one when the mask is ready. Drawn in the frame of the mask.
    sheen(i, t, k, alpha, ready) {
      const m = this.masks[i], period = 9000, phase = ((t + m.wave * 1500 + i * 1300) % period) / 2400, node = this.nodes[i], once = node.readyAt === null ? -1 : (this.scene.time - node.readyAt - 250) / 1700;
      const q = once >= 0 && once < 1 ? once : phase < 1 ? phase : -1; if (q < 0) return;
      const sil = this.silhouette(m), c = this.shine; if (c.width !== sil.width || c.height !== sil.height) { c.width = sil.width; c.height = sil.height; }
      const sx = c.getContext('2d'), W = c.width, H = c.height, x = mix(-.2, 1.2, easeInOut(q)) * W, band = W * .11, gold = once >= 0 && once < 1;
      sx.setTransform(1, 0, 0, 1, 0, 0); sx.globalCompositeOperation = 'source-over'; sx.globalAlpha = 1; sx.clearRect(0, 0, W, H); sx.drawImage(sil, 0, 0); sx.globalCompositeOperation = 'source-in';
      const g = sx.createLinearGradient(x - band, H * .5 - band * .4, x + band, H * .5 + band * .4); g.addColorStop(0, 'rgba(255,255,255,0)'); g.addColorStop(.5, gold ? 'rgba(255,226,170,.6)' : 'rgba(206,222,255,.34)'); g.addColorStop(1, 'rgba(255,255,255,0)'); sx.fillStyle = g; sx.fillRect(0, 0, W, H);
      const ctx = this.ctx; ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = Math.min(1, alpha * Math.sin(Math.PI * q) * (gold ? 1 : .8)); ctx.drawImage(c, -BX * k, -BT * k, BX * 2 * k, (BT + BB) * k); ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = alpha;
    }

    // A silk ribbon from the temple: it unrolls, hangs on the still air of the hall and turns its other side now and then.
    ribbon(i, t, o, a, k, side, q, rework, alpha) {
      const ctx = this.ctx, m = this.masks[i], tint = this.tint[i], reduced = this.scene.reduced, [tx, ty] = m.shape.temple, long = (side > 0 ? 152 : 128) * easeOut(q), live = 1 - .85 * rework, many = 20, ph = m.wave + side * 1.3;
      const mid = Array.from({length: many + 1}, (_, n) => { const f = n / many, sway = reduced ? .4 : Math.sin(f * 3.3 - t / 1150 + ph), drift = reduced ? 0 : Math.sin(t / 3100 + ph); return [side * (tx + 1 + 13 * Math.sin(f * Math.PI * .6) * live + (10 * sway + 6 * drift) * f * live), ty + f * long * (.9 + .08 * rework) - 5 * Math.sin(f * Math.PI) * live]; });
      const edge = [[], []];
      mid.forEach(([x, y], n) => { const f = n / many, a0 = mid[Math.max(0, n - 1)], a1 = mid[Math.min(many, n + 1)], dx = a1[0] - a0[0], dy = a1[1] - a0[1], l = Math.hypot(dx, dy) || 1, twist = reduced ? .8 : Math.cos(f * 4.2 - t / 950 + ph), wide = 4.7 * (1 - .5 * f * f) * (.3 + .7 * Math.abs(twist)); edge[0].push(this.at(o, a, k, x - dy / l * wide, y + dx / l * wide)); edge[1].push(this.at(o, a, k, x + dy / l * wide, y - dx / l * wide)); });
      const first = edge[0][0], last = edge[0][many], g = ctx.createLinearGradient(first.x, first.y, last.x, last.y); g.addColorStop(0, tint.light); g.addColorStop(.45, tint.mid); g.addColorStop(1, tint.deep);
      const notch = this.at(o, a, k, mix(mid[many][0], mid[many - 2][0], .9), mix(mid[many][1], mid[many - 2][1], .9));       // a swallow tail
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = alpha * (1 - .5 * rework); ctx.fillStyle = g; ctx.beginPath(); edge[0].forEach((p, n) => ctx[n ? 'lineTo' : 'moveTo'](p.x, p.y)); ctx.lineTo(notch.x, notch.y); for (let n = many; n >= 0; n--) ctx.lineTo(edge[1][n].x, edge[1][n].y); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = tint.hot; ctx.lineWidth = .6 * k; ctx.globalAlpha = .5 * alpha * (1 - .7 * rework); ctx.beginPath(); edge[0].forEach((p, n) => ctx[n ? 'lineTo' : 'moveTo'](p.x, p.y)); ctx.stroke();
    }

    // The feather of a ready mask: a vane of light, its stem and its barbs, drawn in the frame of the mask.
    plume(m, k, ready, wave, alpha) {
      const ctx = this.ctx, [bx, by] = m.shape.plume, grow = easeOut(ready * 1.5), sway = this.scene.reduced ? 0 : 3 * (wave(2300, m.wave) - .5), many = 30;
      const stem = Array.from({length: many + 1}, (_, n) => { const f = n / many; return [bx - 30 * f * f - 10 * f + sway * f * f * 2.4, by - 112 * f + 12 * f * f]; }), shown = Math.max(2, Math.ceil(many * grow));
      const dir = n => { const a = stem[Math.max(0, n - 1)], b = stem[Math.min(many, n + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [(b[0] - a[0]) / l, (b[1] - a[1]) / l]; };
      const wide = f => 14.5 * Math.pow(Math.sin(Math.PI * Math.min(1, .04 + f * .98)), .62) * grow;
      const draw = (pts, width, color, a) => { ctx.strokeStyle = color; ctx.lineWidth = width * k; ctx.globalAlpha = Math.min(1, a * alpha); ctx.beginPath(); pts.forEach(([x, y], n) => ctx[n ? 'lineTo' : 'moveTo'](x * k, y * k)); ctx.stroke(); };
      // the vane: a soft body of light
      const vane = [[], []]; for (let n = 1; n <= shown; n++) { const [x, y] = stem[n], [ux, uy] = dir(n), w = wide(n / many); vane[0].push([x - uy * w, y + ux * w]); vane[1].push([x + uy * w, y - ux * w]); }
      const tip = stem[shown], g = ctx.createLinearGradient(bx * k, by * k, tip[0] * k, tip[1] * k); g.addColorStop(0, 'rgba(255,170,84,.1)'); g.addColorStop(.5, 'rgba(255,214,150,.3)'); g.addColorStop(1, 'rgba(255,240,206,.14)');
      ctx.globalAlpha = Math.min(1, ready * alpha); ctx.fillStyle = g; ctx.beginPath(); ctx.moveTo(stem[1][0] * k, stem[1][1] * k); vane[0].forEach(([x, y]) => ctx.lineTo(x * k, y * k)); ctx.lineTo(tip[0] * k, tip[1] * k); for (let n = vane[1].length - 1; n >= 0; n--) ctx.lineTo(vane[1][n][0] * k, vane[1][n][1] * k); ctx.closePath(); ctx.fill();
      ctx.lineCap = 'round';
      for (let n = 2; n < shown; n++) {
        const f = n / many, q = easeOut(ready * 2.4 - f * 1.3); if (q <= 0) continue;
        const [x, y] = stem[n], [ux, uy] = dir(n), long = wide(f) * 1.18 * q;
        for (const side of [1, -1]) { const ex = x + (ux * .55 - uy * side * .84) * long, ey = y + (uy * .55 + ux * side * .84) * long; draw([[x, y], [mix(x, ex, .6) + ux * 1.6, mix(y, ey, .6) + uy * 1.6], [ex, ey]], .75, n % 3 ? '#ffdca0' : '#fff3da', (.34 + .3 * (n % 2)) * q); }
      }
      draw(stem.slice(0, shown + 1), 3.2, 'rgb(255,170,84)', .28 * ready); draw(stem.slice(0, shown + 1), 1.1, '#fff0cf', ready);
      this.glow(this.sprites.glow.gold, tip[0] * k, tip[1] * k, 14 * k, .6 * ready * alpha * (.7 + .3 * wave(1100, m.wave)));
    }

    render(i, node, player, iconChanged) {
      const before = node.to; super.render(i, node, player, iconChanged);
      if (!this.root.hidden && node.to > before && !node.ready) this.scene.play(v => { const f = CHIME[i % CHIME.length], now = v.ctx.currentTime; v.ping(f, now, .045, 1.2, .6); v.ping(f * 2.005, now + .012, .018, .8, .6); v.ping(f * 2.76, now, .011, .5, .7); });
    }

    // All are ready: rays go from the eyes of every mask to the great sign of the hall, and the masks melt into the haze.
    drawLeave(left, wave) {
      const ctx = this.ctx, s = this.scene, u = s.unit, sp = this.sprites, c = this.px(0, -372), t = s.time; ctx.globalCompositeOperation = 'lighter'; ctx.lineCap = 'round';
      this.masks.forEach((m, i) => {
        const q = easeInOut((left - 500 - i * 130) / 1500); if (q <= 0) return; const pose = this.pose(i, t), o = this.px(pose.x, pose.y), k = this.K * u, out = 1 - ease((left - 3900) / 1500);
        for (const side of [1, -1]) { const from = this.at(o, pose.a, k, side * m.eye[0], m.eye[1]), head = {x: mix(from.x, c.x + side * 5 * u, q), y: mix(from.y, c.y, q)}; this.line([from, head], 2.6 * u, 'rgb(255,176,84)', .2 * out); this.line([from, head], .9 * u, 'rgb(255,240,206)', .75 * out); if (q < 1) this.glow(sp.glow.gold, head.x, head.y, 11 * u, .9); }
      });
      const k = ease((left - 1500) / 1800); if (k > 0) this.glow(sp.soft.gold, c.x, c.y, 330 * u, (.42 + .06 * wave(1300, 0)) * k);
      ctx.globalCompositeOperation = 'source-over'; ctx.globalAlpha = 1;
    }
  }
  MasksRoom.prototype.banks = kit.IntroBase.prototype.banks;

  Scene.registerRoom('masks', {name: 'Маски', create: scene => new MasksRoom(scene)});
})();
