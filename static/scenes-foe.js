/* «Появление врага» на телевизоре (static/tv-stage.js): тьма, в ней загораются глаза, за спиной вспыхивает свет, силуэт поднимается — и имя.
   Сцена 'foe' собирается из трёх частей: место (PLACES), цвет света (HUES) и облик (FOES — static/foes-art.js).
     d = {look, place, hue, eye, opt}    что кому подходит, решает сервер: turntables/foe_looks.py
   Облик рисует себя слоями в своих координатах: (0, 0) — земля под ним, вверх — минус, рост до 560. У каждого слоя кромка света
   от вспышки за спиной. Глаза рисуются последними: они видны и в темноте. */
(function () {
'use strict';
const K = window.SceneKit; if (!K) return;
const {W, H, TAU, S, mix, mist, cl, smooth, rng, cv, rgba, tint, add, curve, poly, fog, sky, glow, nebula, stars, moon, ridge, grad, cloudBank, reflect, motes, roofs, windows} = K;
const FOES = {}, GROUND = 716, SLAM = 2.7;

/* ---------- рисование тела ---------- */
const half = pts => curve([...pts, ...pts.slice().reverse().filter(p => p[0] !== 0).map(([x, y, k]) => [-x, y, k])]);      // правая половина сверху вниз → весь контур
function both(c, f) { f(1); c.save(); c.scale(-1, 1); f(-1); c.restore(); }
function spine(pts) { const n = pts.length - 1; return u => { const s = Math.max(0, Math.min(n - 1e-6, u * n)), i = s | 0, f = s - i, p = k => pts[Math.max(0, Math.min(n, k))], a = p(i - 1), b = p(i), d = p(i + 1), e = p(i + 2), h = k => .5 * (2 * b[k] + (d[k] - a[k]) * f + (2 * a[k] - 5 * b[k] + 4 * d[k] - e[k]) * f * f + (3 * b[k] - a[k] - 3 * d[k] + e[k]) * f * f * f); return [h(0), h(1)]; }; }
function limb(c, pts, w0, w1, o = {}) {              // шея, лапа, рог, щупальце: толщина от w0 к w1; o.w(u) — своя
  const at = spine(pts), N = o.n || (pts.length - 1) * 8, L = [], R = [];
  for (let q = 0; q <= N; q++) { const u = q / N, p = at(u), a = at(Math.max(0, u - .012)), b = at(Math.min(1, u + .012)), l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, w = (o.w ? o.w(u) : mix(w0, w1, u)) / 2, nx = -(b[1] - a[1]) / l * w, ny = (b[0] - a[0]) / l * w; L.push([p[0] + nx, p[1] + ny]); R.push([p[0] - nx, p[1] - ny]); }
  c.fill(poly([...L, ...R.reverse()]));
  if (!o.flat) { c.beginPath(); c.arc(pts[0][0], pts[0][1], w0 / 2, 0, TAU); c.fill(); if (w1 > 3) { const e = pts[pts.length - 1]; c.beginPath(); c.arc(e[0], e[1], w1 / 2, 0, TAU); c.fill(); } }
}
const dot = (c, x, y, r, ry = r) => { c.beginPath(); c.ellipse(x, y, r, ry, 0, 0, TAU); c.fill(); };
function claws(c, x, y, s, dir = 1, n = 3) { for (let k = 0; k < n; k++) { const a = (k - (n - 1) / 2) * .42; limb(c, [[x, y], [x + dir * s * .5 * Math.cos(a) + s * .3 * Math.sin(a), y + s * .42], [x + dir * s * .3 * Math.cos(a) + s * .62 * Math.sin(a), y + s]], Math.abs(s) * .3, 0, {n: 6}); } }
function batwing(c, s = 1, f = 0) {                  // перепончатое крыло справа; f — взмах
  c.save(); c.scale(s, s); const y = v => v - f;
  c.fill(curve([[30, -230, 1], [120, -390], [244, y(-486), 1], [420, y(-520) - f * .4], [620, y(-424) - f, 1], [560, y(-330) - f * .4, 0], [628, y(-214), 1], [524, y(-212), 0], [500, -120, 1], [398, -152, 0], [330, -70, 1], [214, -124, 0], [60, -60, 1]]));
  limb(c, [[40, -220], [128, -384], [244, y(-484)]], 46, 18); limb(c, [[244, y(-484)], [254, y(-520)], [246, y(-552)]], 16, 0); c.restore();
}
function bones(c, s = 1, f = 0) { c.save(); c.scale(s, s); for (const [x, y] of [[612, -420 - 2 * f], [620, -216 - f], [496, -124], [328, -76]]) { c.beginPath(); c.moveTo(244, -484 - f); c.quadraticCurveTo((244 + x) / 2 + 20, (y - 484) / 2 - 40 - f, x, y); c.stroke(); } c.restore(); }

/* ---------- слой со светом из-за спины: тонкая кромка, мягкий свет внутрь от краёв, пятна объёма, шероховатость ---------- */
/* Рисуем не на весь экран, а только в прямоугольнике, где стоит слой (slot.box, раз в несколько кадров ищется по крошечной копии), и один раз
   готовим то, что от кадра к кадру не меняется: свет кромки и шероховатость. Так сцена успевает и без видеокарты — в Firefox и на телевизоре. */
let buf = null, pace = Infinity, cost = 0;            // pace — сколько слоёв за кадр рисуется заново; не успеваем — меньше, остальные берутся готовыми
const DRY = cv(1, 1).getContext('2d');
const TAPS = [[0, 0], [1, .4], [-.4, 1], [-1, -.4], [.4, -1]], TINY = 8, EVERY = 5, PAD = 44;
const plain = b => { b.setTransform(1, 0, 0, 1, 0, 0); b.globalAlpha = 1; b.globalCompositeOperation = 'source-over'; };
function buffers(w, h) {
  if (buf && buf.w === w && buf.h === h) return buf;
  const x = (a, b, o) => cv(a, b).getContext('2d', o); buf = {w, h, a: x(w, h), b: x(w, h), e: x(w, h), half: x(w / 2, h / 2), s: x(w / 4, h / 4), t: x(w / 4, h / 4), tiny: x(W / TINY, H / TINY, {willReadFrequently: true}), rim: null, tex: null, key: ''}; return buf;
}
function lights(B, P) {                              // свет кромки и шероховатость этого цвета — готовыми картинками
  const key = P.light.join(); if (B.key === key) return; B.key = key; const q = B.w / W, r = cv(B.w, B.h), x = r.getContext('2d'), g = x.createRadialGradient(800, 400, 60, 800, 430, 780);
  g.addColorStop(0, rgba(tint(P.light, .5))); g.addColorStop(.5, rgba(P.light, .8)); g.addColorStop(1, rgba(P.light, .1)); x.scale(q, q); x.fillStyle = g; x.fillRect(0, 0, W, H); B.rim = r;
  const m = cv(B.w, B.h), y = m.getContext('2d'), tex = mist(P.light.map(v => v * .8)); y.scale(q, q); for (const [u, v, k, l] of [[180, 60, 700, 380], [640, 180, 760, 420], [300, 380, 1000, 380]]) y.drawImage(tex, u, v, k, l); B.tex = m;
}
function boxOf(B, q) {                               // где на холсте a стоит слой: [x, y, ширина, высота] в точках, с запасом на движение; null — его не видно
  const {half, s: sm, tiny: x} = B, w = x.canvas.width, h = x.canvas.height; for (const [to, from] of [[half, B.a], [sm, half], [x, sm]]) { plain(to); to.clearRect(0, 0, to.canvas.width, to.canvas.height); to.drawImage(from.canvas, 0, 0, to.canvas.width, to.canvas.height); }
  const px = x.getImageData(0, 0, w, h).data; let x0 = w, y0 = h, x1 = -1, y1 = -1; for (let j = 0, i = 3; j < h; j++) for (let u = 0; u < w; u++, i += 4) if (px[i]) { if (u < x0) x0 = u; if (u > x1) x1 = u; if (j < y0) y0 = j; y1 = j; }
  if (x1 < 0) return null; const s = TINY * q, p = PAD * q, L = Math.max(0, Math.floor((x0 * s - p) / 4) * 4), T = Math.max(0, Math.floor((y0 * s - p) / 4) * 4);
  return [L, T, Math.min(B.w, Math.ceil(((x1 + 1) * s + p) / 4) * 4) - L, Math.min(B.h, Math.ceil(((y1 + 1) * s + p) / 4) * 4) - T];
}
function soften(src, dst, r, x, y, w, h) { plain(dst); dst.clearRect(x, y, w, h); dst.globalCompositeOperation = 'lighter'; dst.globalAlpha = 1 / TAPS.length; for (const [a, b] of TAPS) dst.drawImage(src.canvas, x, y, w, h, x + a * r, y + b * r, w, h); }
/* own — своё имя слоя: нужно, если порядок слоёв меняется по ходу сцены (кружащие мечи); такой слой всегда рисуется заново.
   draw вызывается ровно раз за кадр, даже когда слой берётся готовым (тогда — вхолостую): внутри него облики двигают свой случайный ряд и ставят глаза. */
function comp(screen, draw, P, far = 0, rimK = 1, forms = null, slot = {}, fresh = true) {      // forms: [x, y, r, сила, ry] — где тело ловит свет, в координатах облика
  const w = screen.canvas.width, h = screen.canvas.height, q = w / W, m = screen.getTransform(), B = buffers(w, h), {a, b, e} = B, ink = x => { x.fillStyle = x.strokeStyle = '#000'; x.lineCap = x.lineJoin = 'round'; draw(x); }; lights(B, P);
  if (slot.w !== w) { slot.w = w; slot.left = -1; slot.pic = null; slot.at = null; }
  const show = () => { if (!slot.box) return; const [X, Y, bw, bh] = slot.box, k = m.a / slot.at.a; screen.save(); plain(screen); screen.setTransform(k, 0, 0, k, m.e - k * slot.at.e, m.f - k * slot.at.f); screen.drawImage(slot.pic.canvas, X, Y, bw, bh, X, Y, bw, bh); screen.restore(); };
  if (!fresh && slot.at) { DRY.save(); ink(DRY); DRY.restore(); return show(); }
  const look = --slot.left < 0 || !slot.box; plain(a); if (look) a.clearRect(0, 0, w, h); else a.clearRect(...slot.box); a.setTransform(m); a.save(); ink(a); a.restore();
  if (look) { slot.box = boxOf(B, q); slot.left = EVERY; } if (!slot.box) { slot.at = null; return; }
  const [X, Y, bw, bh] = slot.box, x4 = X / 4, y4 = Y / 4, w4 = Math.ceil(bw / 4), h4 = Math.ceil(bh / 4), put = (x, src, dx = 0, dy = 0) => x.drawImage(src, X, Y, bw, bh, X + dx, Y + dy, bw, bh);
  let c = screen; if (pace < Infinity) { slot.pic = slot.pic || cv(w, h).getContext('2d'); slot.at = {a: m.a, e: m.e, f: m.f}; c = slot.pic; plain(c); c.clearRect(X - 4, Y - 4, bw + 8, bh + 8); }
  // мягкая тень тела: вчетверо меньше, размыта и сдвинута вниз на 9 и на 20 — ею вырезается середина, свет остаётся у верхних краёв
  plain(B.half); B.half.clearRect(X / 2, Y / 2, bw / 2, bh / 2); B.half.drawImage(a.canvas, X, Y, bw, bh, X / 2, Y / 2, bw / 2, bh / 2); plain(B.s); B.s.clearRect(x4, y4, w4, h4); B.s.drawImage(B.half.canvas, X / 2, Y / 2, bw / 2, bh / 2, x4, y4, bw / 4, bh / 4);
  soften(B.s, B.t, 1.7 * q, x4, y4, w4, h4); soften(B.t, B.s, 2.3 * q, x4, y4, w4, h4);
  plain(B.t); B.t.clearRect(x4, y4, w4, h4); B.t.globalAlpha = .55; B.t.drawImage(B.s.canvas, x4, y4, w4, h4, x4, y4 + 5 * q, w4, h4); B.t.globalAlpha = 1; B.t.drawImage(B.s.canvas, x4, y4, w4, h4, x4, y4 + 2.25 * q, w4, h4);
  plain(e); e.save(); e.beginPath(); e.rect(X, Y, bw, bh); e.clip(); e.clearRect(X, Y, bw, bh); put(e, a.canvas); e.globalCompositeOperation = 'source-in'; put(e, B.rim);
  c.save(); plain(c); const lit = Math.min(1, rimK * P.lit);
  for (const [x, y, k] of [[0, -2.4, 1], [-1.5, -.8, .55], [1.5, -.8, .55]]) { c.globalAlpha = lit * k; put(c, e.canvas, x * q, y * q); }
  const near = 1 - Math.min(1, far * .6), body = k => rgba(P.body.map((v, i) => mix(v * k, P.light[i], .035 + far * .2)));
  plain(b); b.clearRect(X, Y, bw, bh); put(b, a.canvas); b.globalCompositeOperation = 'source-atop'; b.fillStyle = grad(b, 100 * q, 760 * q, body(1.5), body(.5)); b.fillRect(X, Y, bw, bh);
  b.globalAlpha = .16 * near * P.lit; put(b, B.tex);
  if (forms) { b.setTransform(m); for (const [x, y, rr, k, ry] of forms) { b.globalAlpha = Math.min(1, k * P.lit); b.drawImage(K.halo(P.light), x - rr, y - (ry || rr), rr * 2, (ry || rr) * 2); } }
  e.globalCompositeOperation = 'destination-out'; e.drawImage(B.t.canvas, x4, y4, w4, h4, X, Y, w4 * 4, h4 * 4); e.restore();
  c.globalAlpha = 1; put(c, b.canvas); c.globalCompositeOperation = 'lighter'; c.globalAlpha = Math.min(1, .95 * Math.sqrt(rimK) * P.lit * near); put(c, e.canvas); c.restore();
  if (c !== screen) show();
}
/* шерсть, лохмотья, гребень: клинья вдоль линии; len(u) — длина, lean — наклон по ходу */
function fringe(c, pts, len, n, o = {}) {
  const f = spine(pts), r = rng(o.seed || 3), side = o.side || 1; const p = new Path2D();
  for (let k = 0; k < n; k++) { const u = (k + .5) / n, a = f(Math.max(0, u - .55 / n)), b = f(Math.min(1, u + .55 / n)), d = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, tx = (b[0] - a[0]) / d, ty = (b[1] - a[1]) / d, L = (typeof len === 'function' ? len(u) : len) * (.6 + r() * .7), x = (a[0] + b[0]) / 2, y = (a[1] + b[1]) / 2, l = (o.lean == null ? .7 : o.lean) * L;
    p.moveTo(a[0] - tx * 2, a[1] - ty * 2); p.quadraticCurveTo(x + ty * side * L * .5 + tx * l * .2, y - tx * side * L * .5 + ty * l * .2, x + ty * side * L + tx * l, y - tx * side * L + ty * l); p.quadraticCurveTo(x + ty * side * L * .3 + tx * l * .5, y - tx * side * L * .3 + ty * l * .5, b[0] + tx * 2, b[1] + ty * 2); p.lineTo((a[0] + b[0]) / 2 - ty * side * 12, (a[1] + b[1]) / 2 + tx * side * 12); p.closePath(); }
  c.fill(p);
}

/* ---------- цвет света ---------- */
const HUES = {
  acid: [112, 226, 112], fire: [255, 124, 46], ice: [140, 206, 255], poison: [128, 214, 140], gold: [255, 198, 104], blood: [240, 66, 60], arcane: [172, 118, 255], sea: [64, 186, 200],
  shadow: [128, 140, 200], holy: [255, 230, 176], storm: [116, 160, 255], earth: [222, 160, 92], fey: [136, 232, 186], bone: [186, 208, 178], night: [104, 128, 226], rose: [255, 130, 170]
};
const EYES = {amber: [255, 196, 70], red: [255, 62, 44], white: [226, 238, 255], green: [130, 255, 120], violet: [206, 130, 255], blue: [120, 200, 255], gold: [255, 226, 130]};

/* ---------- места: back рисуется один раз, mid — за врагом, front — перед ним ---------- */
const col = (P, k, a = 1) => rgba(P.light.map(v => v * k), a);
const trunks = (c, n, seed, fill, w0, w1) => { const r = rng(seed); c.fillStyle = fill; for (let k = 0; k < n; k++) { const x = r() * W, w = w0 + r() * w1; if (Math.abs(x - 800) < 250) continue; c.fill(poly([[x - w, 900], [x - w * .6, 300], [x - w * .5, -10], [x + w * .5, -10], [x + w * .7, 300], [x + w * 1.2, 900]])); for (let q = 0; q < 3; q++) { const y = 60 + r() * 330, d = r() < .5 ? -1 : 1; limb(c, [[x, y + 40], [x + d * 50, y - 10], [x + d * (90 + r() * 60), y - 60 - r() * 40]], w * .5, 1, {n: 8, flat: 1}); } } };
const grass = (c, P, t, seed, n, fn, h0, h1) => { const r = rng(seed); c.strokeStyle = '#010204'; c.lineCap = 'round'; for (let k = 0; k < n; k++) { const x = r() * W, h = h0 + r() * h1, y = fn(x) + 4; c.lineWidth = 1.6 + r() * 1.4; c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x, y - h * .6, x + (r() - .5) * 26 + 5 * Math.sin(t * 1.1 + x * .01), y - h); c.stroke(); } };
const PLACES = {
  forest: {back(c, P) { trunks(c, 34, 4, col(P, .16), 6, 12); fog(c, 520, 420, P.light.map(v => v * .5), .5, 4); trunks(c, 18, 9, col(P, .08), 12, 18); fog(c, 640, 240, P.light.map(v => v * .55), .5, 5); }, front(c, P, t) { ridge(c, 0, 0, 1, '#010204', {fn: x => 846 - 90 * smooth((Math.abs(x - 800) - 480) / 300)}); grass(c, P, t, 3, 90, x => 850 - 90 * smooth((Math.abs(x - 800) - 480) / 300), 20, 60); }},
  swamp: {back(c, P) { trunks(c, 22, 14, col(P, .13), 5, 12); fog(c, 520, 380, P.light.map(v => v * .5), .55, 4); }, water: 1, front(c, P, t) { const r = rng(3); c.strokeStyle = '#010204'; for (let k = 0; k < 70; k++) { const s = k % 2, x = s ? W - r() * 340 : r() * 340, h = 110 + r() * 190; c.lineWidth = 2.6; c.beginPath(); c.moveTo(x, H); c.quadraticCurveTo(x, H - h * .6, x + (r() - .5) * 60 + 5 * Math.sin(t + k), H - h); c.stroke(); if (k % 5 === 0) { c.fillStyle = '#010204'; dot(c, x + (r() - .5) * 8, H - h, 5, 20); } } }},
  cave: {back(c, P) { const w = K.wave(6, .012), v = K.wave(9, .02); c.fillStyle = col(P, .11); const p = [[-10, -10]]; for (let x = -10; x <= W + 10; x += 14) p.push([x, 110 + 60 * w(x) + 200 * smooth((Math.abs(x - 800) - 380) / 420) + (x % 84 < 14 ? 60 + 70 * Math.abs(v(x)) : 0)]); p.push([W + 10, -10]); c.fill(poly(p)); fog(c, 420, 480, P.light.map(q => q * .5), .4, 4); c.fillStyle = col(P, .055); const u = [[-10, -10]]; for (let x = -10; x <= W + 10; x += 20) u.push([x, 40 + 40 * v(x) + 330 * smooth((Math.abs(x - 800) - 560) / 260) + (x % 100 < 20 ? 70 : 0)]); u.push([W + 10, -10]); c.fill(poly(u)); }, front(c, P) { c.fillStyle = '#010203'; const r = rng(7); ridge(c, 0, 0, 1, '#010203', {fn: x => 850 - 130 * smooth((Math.abs(x - 800) - 520) / 260)}); for (let k = 0; k < 16; k++) { const s = k % 2 ? 1 : -1, x = 800 + s * (470 + r() * 340), h = 50 + r() * 130, w = 14 + r() * 20; c.fill(poly([[x - w, 900], [x, 860 - h], [x + w, 900]])); } }},
  peaks: {back(c, P) { stars(c, 200, 460, 8); c.fillStyle = col(P, .2); c.fill(poly([[-10, 700], [150, 380], [260, 470], [420, 250], [560, 480], [690, 420], [820, 560], [940, 400], [1080, 470], [1230, 230], [1400, 460], [1500, 360], [1610, 480], [1610, 720], [-10, 720]])); fog(c, 600, 260, P.light.map(v => v * .6), .6, 4); ridge(c, 690, 90, 12, col(P, .1), {f: .008}); fog(c, 680, 150, P.light.map(v => v * .6), .5, 6); }, front(c) { ridge(c, 0, 0, 1, '#010204', {fn: x => 850 - 100 * smooth((Math.abs(x - 800) - 500) / 280) - (x % 60 < 30 ? 8 : 0)}); }},
  desert: {back(c, P) { stars(c, 260, 520, 18); moon(c, 1240, 170, 46, tint(P.light, .5), .7); ridge(c, 640, 90, 5, col(P, .22), {f: .003}); fog(c, 640, 140, P.light.map(v => v * .7), .4, 4); ridge(c, 704, 70, 15, col(P, .12), {f: .0035}); }, front(c, P, t) { fog(c, 730, 90, P.light.map(v => v * .8), .3, 8, t * 9, 9); ridge(c, 0, 0, 1, '#030203', {fn: x => 830 - 60 * Math.pow(Math.sin(x * .0021 + .6), 2) + 30 * Math.exp(-Math.pow((x - 800) / 300, 2))}); }},
  crypt: {back(c, P) { c.fillStyle = col(P, .1); c.fillRect(0, 0, W, 740); for (const x of [150, 470, 1130, 1450]) { c.fillStyle = col(P, .22); const p = new Path2D(); p.moveTo(x - 96, 720); p.lineTo(x - 96, 330); p.quadraticCurveTo(x - 90, 190, x, 130); p.quadraticCurveTo(x + 90, 190, x + 96, 330); p.lineTo(x + 96, 720); p.closePath(); c.fill(p); } const p = new Path2D(); p.moveTo(570, 730); p.lineTo(570, 260); p.quadraticCurveTo(590, 40, 800, -40); p.quadraticCurveTo(1010, 40, 1030, 260); p.lineTo(1030, 730); p.closePath(); c.fillStyle = col(P, .32); c.fill(p); fog(c, 560, 380, P.light.map(v => v * .5), .5, 4); c.fillStyle = col(P, .05); for (const x of [310, 1290]) { c.fillRect(x - 34, 0, 68, 740); c.fillRect(x - 52, 690, 104, 50); c.fillRect(x - 50, 0, 100, 30); } }, front(c) { ridge(c, 0, 0, 1, '#010204', {fn: () => 846}); c.fillStyle = '#010204'; for (const [x, h, l] of [[130, 150, -.06], [250, 110, .04], [1370, 120, -.03], [1490, 160, .07]]) { c.save(); c.translate(x, 860); c.rotate(l); c.beginPath(); c.moveTo(-40, 0); c.lineTo(-40, -h); c.arc(0, -h, 40, Math.PI, 0); c.lineTo(40, 0); c.fill(); c.restore(); } }},
  city: {back(c, P) { stars(c, 180, 380, 28); roofs(c, 600, 5, col(P, .2), 70, 150); fog(c, 580, 220, P.light.map(v => v * .5), .5, 4); const w = roofs(c, 690, 12, col(P, .1), 60, 130, x => 120 * smooth((Math.abs(x - 800) - 300) / 400)); windows(c, w.filter((_, i) => i % 3 === 0), 0, .8); fog(c, 690, 120, P.light.map(v => v * .5), .4, 7); }, front(c, P) { ridge(c, 0, 0, 1, '#010204', {fn: () => 850}); c.fillStyle = '#010204'; for (const s of [-1, 1]) { const x = 800 + s * 640; c.fillRect(x - 4, 560, 8, 320); c.fill(poly([[x - 18, 560], [x - 13, 516], [x + 13, 516], [x + 18, 560]])); c.fillRect(x - 22, 510, 44, 7); glow(c, x, 540, 120, [255, 176, 86], .7); glow(c, x, 540, 34, [255, 226, 160], .9); } }},
  sea: {back(c, P) { nebula(c, P.light.map(v => v * .6), .4, 3, 800, 200, 1700, 460, .1); fog(c, 300, 340, P.light.map(v => v * .4), .5, 5); ridge(c, 640, 24, 5, col(P, .1), {f: .012}); }, water: 1, waves: 1, front(c, P, t) { for (let k = 0; k < 3; k++) { const y = 800 + k * 38; ridge(c, 0, 0, 1, ['#04080c', '#020508', '#010304'][k], {fn: x => y - 16 * Math.sin(x * (.007 - k * .001) + t * (1 + k * .3) + k * 2) - 7 * Math.sin(x * .017 - t * 1.3), rim: col(P, .5, .35 - k * .1)}); } }},
  ice: {back(c, P) { stars(c, 260, 520, 8); for (let k = 0; k < 3; k++) nebula(c, k % 2 ? [120, 160, 255] : [90, 230, 200], .22, 30 + k, 500 + k * 300, 190 + k * 30, 1300, 240, -.12); c.fillStyle = col(P, .3); c.fill(poly([[-10, 700], [90, 450], [170, 520], [300, 330], [400, 520], [520, 450], [640, 600], [980, 590], [1090, 430], [1200, 510], [1330, 300], [1450, 500], [1530, 420], [1610, 540], [1610, 720], [-10, 720]])); fog(c, 650, 200, tint(P.light, .3), .5, 4); ridge(c, 706, 40, 15, col(P, .17), {f: .006}); }, front(c, P, t) { ridge(c, 0, 0, 1, '#030609', {fn: x => 850 - 70 * smooth((Math.abs(x - 800) - 480) / 280)}); const r = rng(5); c.fillStyle = 'rgba(232,244,255,.7)'; for (let k = 0; k < 130; k++) { const v = 40 + r() * 80, x = ((r() * 1800 + t * v * 1.2) % 1800) - 100, y = (r() * 1000 + t * v) % 960 - 30, s = .8 + r() * 2.2; c.globalAlpha = .3 + r() * .6; dot(c, x, y, s); } c.globalAlpha = 1; }},
  abyss: {back(c, P) { nebula(c, [255, 90, 40], .3, 5, 800, 260, 1700, 600, .1); c.fillStyle = col(P, .14); const r = rng(8); for (let k = 0; k < 24; k++) { const x = r() * W, h = 120 + r() * 300 + 200 * smooth((Math.abs(x - 800) - 300) / 400), w = 20 + r() * 40; c.fill(curve([[x - w, 740, 1], [x - w * .4, 720 - h * .6], [x + (r() - .5) * 40, 720 - h, 1], [x + w * .5, 720 - h * .5], [x + w, 740, 1]])); } fog(c, 620, 260, [255, 110, 50], .4, 5); }, front(c, P, t) { const r = rng(9); c.fillStyle = '#050102'; c.fillRect(0, 800, W, 100); add(c, () => { c.lineCap = c.lineJoin = 'round'; for (let k = 0; k < 12; k++) { let x = r() * W, y = 806 + r() * 80; const a = .5 + .4 * Math.sin(t * 1.3 + k); c.strokeStyle = `rgba(255,${110 + r() * 60 | 0},40,${a})`; c.lineWidth = 2 + r() * 3; c.beginPath(); c.moveTo(x, y); for (let q = 0; q < 5; q++) { x += 26 + r() * 40; y += (r() - .5) * 11; c.lineTo(x, y); } c.stroke(); glow(c, x - 100, y, 170, [255, 100, 30], .6 * a, 34); } }); motes(c, 34, 6, [255, 140, 60], .9, t, [100, 160, 1400, 680], 60); }},
  astral: {back(c, P) { nebula(c, P.light, .5, 3, 700, 260, 1900, 700, -.2); nebula(c, [90, 110, 255], .35, 13, 1000, 420, 1700, 600, .3); stars(c, 620, 900, 9, 0, 1.2); const r = rng(6); for (let k = 0; k < 9; k++) { const x = k % 2 ? 60 + r() * 380 : 1160 + r() * 380, y = 120 + r() * 520, s = 18 + r() * 60; c.fillStyle = col(P, .14); c.fill(curve([[x - s, y, 1], [x - s * .4, y - s * .2], [x + s * .6, y - s * .16], [x + s, y + s * .04, 1], [x + s * .4, y + s * .5], [x + s * .05, y + s * 1.1, 1], [x - s * .5, y + s * .5]])); } }, front(c, P, t) { cloudBank(c, 880, 80, 5, 'rgba(6,5,16,.96)', '#010104', t, 6); }},
  field: {back(c, P) { stars(c, 300, 560, 48); moon(c, 330, 170, 52, tint(P.light, .6), .8); ridge(c, 650, 80, 6, col(P, .2), {f: .004}); fog(c, 650, 160, P.light.map(v => v * .6), .5, 5); ridge(c, 700, 40, 16, col(P, .11), {f: .006, tree: 22}); }, front(c, P, t) { const f = x => 838 - 40 * smooth((Math.abs(x - 800) - 400) / 400); ridge(c, 0, 0, 1, '#010204', {fn: f}); grass(c, P, t, 6, 240, f, 24, 70); }},
  sky: {back(c, P) { stars(c, 300, 600, 38); nebula(c, P.light, .3, 6, 800, 300, 1800, 560, -.1); cloudBank(c, 640, 90, 4, col(P, .32), col(P, .1)); }, front(c, P, t) { cloudBank(c, 820, 96, 9, 'rgba(10,12,26,.97)', '#02030a', t, 14); }}
};

/* ---------- сцена ---------- */
function palette(d) { const light = HUES[d.hue] || HUES.shadow; return {light, body: light.map(v => v * .035), eye: EYES[d.eye] || EYES.amber, lit: 1}; }
function eyeAt(c, e, P, a, t) {                      // глаз: свечение, веко-миндалина, зрачок
  const [x, y, r, tilt = .2, o = {}] = e, k = o.col ? EYES[o.col] || o.col : P.eye, bl = o.wide ? 1 : ((t * .9 + (o.p || 0)) % 5.3 < .14 && t > 4 ? .1 : 1);
  glow(c, x, y, r * 6.4, k, .5 * a); glow(c, x, y, r * 2.4, k, .7 * a); c.save(); c.translate(x, y); c.rotate(tilt); c.scale(1, bl); c.globalAlpha *= a;
  c.fillStyle = rgba(tint(k, .5)); c.beginPath(); if (o.wide) c.arc(0, 0, r, 0, TAU); else { c.moveTo(-r * 1.25, 0); c.quadraticCurveTo(0, -r * 1.05, r * 1.25, 0); c.quadraticCurveTo(0, r * .8, -r * 1.25, 0); } c.fill();
  if (r > 5 && o.pupil !== 0) { c.fillStyle = 'rgba(20,4,0,.92)'; c.beginPath(); c.ellipse(0, 0, o.round ? r * .4 : r * .17, o.round ? r * .4 : r * .72, 0, 0, TAU); c.fill(); } c.restore();
}
const SLOTS = new WeakMap();                         // сцена → её слои по порядку: где каждый стоит
S('foe', {at: 7, vig: .75,
  back(c, d) { const P = palette(d), L = P.light; sky(c, [[0, rgba(L.map(v => v * .025))], [.5, rgba(L.map(v => v * .12))], [1, rgba(L.map(v => v * .3))]], 740); c.fillStyle = grad(c, 700, 860, rgba(L.map(v => v * .2)), rgba(L.map(v => v * .015))); c.fillRect(0, 700, W, 200); glow(c, 800, 470, 760, L, .42, 470); (PLACES[d.place] || PLACES.field).back(c, P); },
  live(c, t, d) {
    const P = palette(d), pl = PLACES[d.place] || PLACES.field, F = FOES[d.look] || FOES.eyes, o = d.opt || {}, lit = smooth((t - 1.25) / 1.3), rise = 1 - smooth((t - 1.25) / 1.5), hit = Math.max(0, 1 - Math.abs(t - SLAM) * (t < SLAM ? 9 : 1.5)), eyes = [];
    const sh = t > SLAM ? 11 * Math.exp(-(t - SLAM) * 5) : 0; c.save(); c.translate(Math.sin(t * 71) * sh, Math.cos(t * 83) * sh * .7); P.lit = .35 + .65 * lit + hit * .4;
    glow(c, 800, 420, 620, P.light, .34 * lit + .3 * hit, 420); glow(c, 800, 380, 300, tint(P.light, .4), .34 * lit + .55 * hit);
    fog(c, 600, 300, P.light.map(v => v * .55), .34, 31, t * 1.6);
    c.save(); c.translate(800, GROUND + (F.low || 0) + rise * 84); const k = (o.size || 1) * (F.size || 1) * mix(.95, 1, 1 - rise) * (1 + hit * .02); c.scale(k, k);
    const slots = SLOTS.get(d) || SLOTS.set(d, []).get(d), many = slots.length, turn = slots.turn = (slots.turn || 0) + 1, began = performance.now(); let nth = 0;
    const g = {o, P, layer: (f, far, rim, forms, own) => { const i = nth++, id = own == null ? i : own, n = hit > .3 ? Math.max(2, pace) : pace; comp(c, f, P, far, rim, forms, slots[id] || (slots[id] = {}), own != null || n >= many || ((i - turn * n) % many + many) % many < n); }, glow: (x, y, r, q, a = 1, ry) => glow(c, x, y, r, q || P.light, a * (.25 + .75 * lit), ry), eye: (...e) => eyes.push(e), line: (f, a = .3, w = 2) => { c.save(); c.globalCompositeOperation = 'lighter'; c.globalAlpha *= a * lit; c.strokeStyle = c.fillStyle = rgba(P.light); c.lineWidth = w; c.lineCap = 'round'; f(c); c.restore(); }, raw: f => { c.save(); f(c, lit); c.restore(); }, mist: (y, h, a, seed) => { c.save(); c.setTransform(c.canvas.width / W, 0, 0, c.canvas.height / H, 0, 0); fog(c, GROUND + y, h, P.light.map(v => v * .6), a, seed, t * 2, 8); c.restore(); }};
    F.draw(g, t, o); c.restore();
    cost = cost * .8 + (performance.now() - began) * .2; if (pace > 1 && turn > 5 && cost > 11) { pace = pace > 2 ? 2 : 1; cost = 0; slots.turn = 0; }
    if (pl.water) { fog(c, 712, 120, P.light.map(v => v * .7), .5, 14, t, 8); reflect(c, 736, {t, a: .55, dark: P.body.map(v => v * .8), wob: 16}); if (t > SLAM - .1) { const q = t - SLAM + .1; c.strokeStyle = rgba(P.light, .4 * Math.exp(-q * .8)); for (let z = 0; z < 3; z++) { c.lineWidth = 2; c.beginPath(); c.ellipse(800, 770, 160 + q * 230 + z * 60, 14 + q * 18 + z * 5, 0, 0, TAU); c.stroke(); } } } else fog(c, 742, 130, P.light.map(v => v * .6), .5, 14, t * 1.4, 8);
    if (pl.front) pl.front(c, P, t);
    motes(c, 26, 7, tint(P.light, .3), .5 * lit, t, [200, 160, 1200, 620], 20);
    c.fillStyle = grad(c, 640, 900, 'rgba(0,1,3,0)', 'rgba(0,1,3,.92)'); c.fillRect(-20, 640, W + 40, 280);
    if (lit < 1) { c.fillStyle = `rgba(0,0,2,${.985 * (1 - lit)})`; c.fillRect(-20, -20, W + 40, H + 40); }
    // глаза видны и в темноте
    c.save(); c.translate(800, GROUND + (F.low || 0) + rise * 84); c.scale(k, k); eyes.forEach((e, i) => { const a = smooth((t - .45 - (i >> 1) * (eyes.length > 6 ? 1.1 / eyes.length : .12)) / .5) * (1 + hit * .5); if (a > 0) eyeAt(c, e, P, Math.min(1.2, a), t); }); c.restore();
    if (t > SLAM && t < SLAM + 2.6) { const q = t - SLAM, r = rng(12); for (let z = 0; z < 46; z++) { const a = r() * TAU, v = 260 + r() * 620, e = 1 - Math.exp(-q * (1.6 + r())), R = 190 + v * e, x = 800 + Math.cos(a) * R, y = 430 + Math.sin(a) * R * .7 + 70 * q * q; glow(c, x, y, (3 + r() * 7) * (1 - q / 2.6) * 2.4, tint(P.light, .4), smooth(q / .12) * (1 - q / 2.6)); } }
    if (hit > .02) { c.fillStyle = rgba(tint(P.light, .5), .3 * hit * hit); c.fillRect(-20, -20, W + 40, H + 40); }
    c.restore();
  }});
FOES.eyes = {draw(g, t) { const r = rng(5); g.layer(c => { for (let k = 0; k < 7; k++) { const x = -360 + k * 120 + r() * 40, h = 120 + r() * 160; c.fill(curve([[x - 70, 0, 1], [x - 50, -h * .7], [x, -h], [x + 50, -h * .7], [x + 70, 0, 1]])); } }, .3); const e = rng(8); for (let k = 0; k < 14; k++) { const x = -380 + k * 58 + e() * 20, y = -60 - e() * 230 + 4 * Math.sin(t + k), s = 5 + e() * 6; g.eye(x - s * 1.8, y, s, .25, {p: k}); g.eye(x + s * 1.8, y, s, -.25, {p: k}); } }};
window.FoeKit = {FOES, PLACES, HUES, EYES, SLAM, half, both, limb, fringe, spine, dot, claws, batwing, bones, comp, pace: v => v ? (cost = 0, pace = v) : pace};
})();
