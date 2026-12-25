/* Набор для нарисованных сцен: небо, звёзды, луна, дымка, хребты, облака, вода, свечение, силуэты — и проигрыватель.
   Кадр 1600 × 900, рисуется на холсте; сцена целиком зависит от времени t, поэтому идёт сколько угодно и не «перематывается».
     SceneKit.S(id, {at, vig, back(c, d), live(c, t, d)})   back рисуется один раз, live — каждый кадр; at — секунда для неподвижного кадра
     new SceneKit.Player(host)   .play(id, {fade, data, still})  .stop(fade)   — новая сцена проявляется поверх прежней
   Кто пользуется: заставки телевизора (scenes-savers.js) и другие файлы scenes-*.js. Наброски — docs/proposals/tv-ideas.
   «Меньше движения» — неподвижный кадр. Не успевает рисовать — сам снижает чёткость, потом частоту. */
(function () {
'use strict';
const W = 1600, H = 900, TAU = Math.PI * 2, SC = {};
const mix = (a, b, k) => a + (b - a) * k, cl = v => Math.max(0, Math.min(1, v)), smooth = v => { v = cl(v); return v * v * (3 - 2 * v); };
const rng = s => () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const cv = (w, h) => Object.assign(document.createElement('canvas'), {width: Math.ceil(w), height: Math.ceil(h)});
const rgba = (c, a = 1) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a})`, tint = (c, k) => c.map(v => k < 0 ? v * (1 + k) : mix(v, 255, k));
const HUES = [[255, 92, 104], [104, 156, 255], [92, 224, 150], [250, 196, 86], [186, 118, 255], [74, 218, 222]];
const GOLD = [255, 214, 140];
const add = (c, f) => { c.save(); c.globalCompositeOperation = 'lighter'; f(); c.restore(); };

/* гладкая линия через точки; [x, y, 1] — острый угол */
function curve(pts, closed = true) {
  const p = new Path2D(), n = pts.length, at = i => closed ? pts[(i % n + n) % n] : pts[cl(i / (n - 1)) * (n - 1)] || pts[Math.max(0, Math.min(n - 1, i))];
  p.moveTo(pts[0][0], pts[0][1]);
  for (let i = 0; i < (closed ? n : n - 1); i++) {
    const a = at(i - 1), b = at(i), d = at(i + 1), e = at(i + 2), k = 1 / 6;
    const b1 = b[2] ? b : [b[0] + (d[0] - a[0]) * k, b[1] + (d[1] - a[1]) * k], d1 = d[2] ? d : [d[0] - (e[0] - b[0]) * k, d[1] - (e[1] - b[1]) * k];
    p.bezierCurveTo(b1[0], b1[1], d1[0], d1[1], d[0], d[1]);
  }
  if (closed) p.closePath();
  return p;
}
const poly = pts => { const p = new Path2D(); pts.forEach(([x, y], i) => i ? p.lineTo(x, y) : p.moveTo(x, y)); p.closePath(); return p; };

/* шум: одна картинка на все сцены */
const NOISE = (() => {
  const w = 512, h = 256, out = new Float32Array(w * h); let amp = 1, sum = 0;
  for (const cell of [128, 64, 32, 16, 8]) {
    const r = rng(cell * 7 + 1), gw = w / cell, gh = h / cell, g = Array.from({length: gw * gh}, r);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const X = x / cell, Y = y / cell, i = X | 0, j = Y | 0, u = smooth(X - i), v = smooth(Y - j), q = (a, b) => g[(b % gh) * gw + a % gw];
      out[y * w + x] += amp * mix(mix(q(i, j), q(i + 1, j), u), mix(q(i, j + 1), q(i + 1, j + 1), u), v);
    }
    sum += amp; amp *= .55;
  }
  return out.map(v => v / sum);
})();
const mistCache = {};
function mist(col, hard = 0) {                       // клок дымки: шум, растворённый к краям
  const key = col.join() + hard; if (mistCache[key]) return mistCache[key];
  const c = cv(512, 256), x = c.getContext('2d'), im = x.createImageData(512, 256);
  for (let j = 0, i = 0; j < 256; j++) for (let k = 0; k < 512; k++, i++) {
    const dx = (k - 256) / 256, dy = (j - 128) / 128, d = cl(1 - (dx * dx + dy * dy)), v = cl((NOISE[i] - .3 - hard) * 2.6);
    im.data[i * 4] = col[0]; im.data[i * 4 + 1] = col[1]; im.data[i * 4 + 2] = col[2]; im.data[i * 4 + 3] = 255 * v * d * d;
  }
  x.putImageData(im, 0, 0); return mistCache[key] = c;
}
function fog(c, y, h, col, a, seed, t = 0, many = 7) {
  const r = rng(seed), m = mist(col);
  c.save();
  for (let k = 0; k < many; k++) {
    const w = 620 + r() * 700, v = (k % 2 ? 1 : -1) * (5 + r() * 9), x = ((r() * 2600 + v * t) % 2600 + 2600) % 2600 - 700, yy = y + (r() - .5) * h * .7;
    c.globalAlpha = a * (.55 + r() * .45); c.drawImage(m, x - w / 2, yy - h / 2, w, h);
  }
  c.restore();
}
function sky(c, stops, y = H) { const g = c.createLinearGradient(0, 0, 0, y); stops.forEach(([k, v]) => g.addColorStop(k, v)); c.fillStyle = g; c.fillRect(0, 0, W, y); }
const GLOW = new Map();
function halo(col) {                                  // пятно света нужного цвета; цвета округляются, чтобы набор не рос
  const q = col.map(v => Math.max(0, Math.min(255, Math.round(v / 8) * 8))), key = q.join(); let s = GLOW.get(key);
  if (!s) {
    s = cv(256, 256); const x = s.getContext('2d'), g = x.createRadialGradient(128, 128, 0, 128, 128, 128);
    g.addColorStop(0, rgba(q, 1)); g.addColorStop(.35, rgba(q, .38)); g.addColorStop(.7, rgba(q, .09)); g.addColorStop(1, rgba(q, 0)); x.fillStyle = g; x.fillRect(0, 0, 256, 256);
    if (GLOW.size > 220) GLOW.delete(GLOW.keys().next().value); GLOW.set(key, s);
  }
  return s;
}
function glow(c, x, y, r, col, a = 1, ry = r) {
  if (a <= .004 || r <= 0) return; const was = c.globalAlpha, op = c.globalCompositeOperation;
  c.globalCompositeOperation = 'lighter'; c.globalAlpha = was * Math.min(1, a); c.drawImage(halo(col), x - r, y - ry, r * 2, ry * 2); c.globalAlpha = was; c.globalCompositeOperation = op;
}
function nebula(c, col, a, seed, x = W / 2, y = 260, w = 1700, h = 700, turn = -.25) {
  const r = rng(seed); c.save(); c.globalCompositeOperation = 'lighter'; c.translate(x, y); c.rotate(turn);
  for (let k = 0; k < 5; k++) { const q = .45 + r() * .5; c.globalAlpha = a * (.35 + r() * .5); c.drawImage(mist(k % 2 ? col : tint(col, .25)), -w / 2 + (r() - .5) * w * .5, -h / 2 + (r() - .5) * h * .3, w * q, h * q); }
  c.restore();
}
function stars(c, n, yMax, seed, t = 0, k = 1) {
  const r = rng(seed); c.save(); c.globalCompositeOperation = 'lighter';
  for (let i = 0; i < n; i++) {
    const x = r() * W, y = Math.pow(r(), 1.2) * yMax, s = (.5 + Math.pow(r(), 5) * 1.9) * k, a = (.25 + r() * .65) * (1 - y / yMax * .7), p = r() * TAU, tw = .75 + .25 * Math.sin(t * (.6 + r()) + p);
    c.fillStyle = `rgba(${r() < .2 ? '255,226,196' : '206,222,255'},${a * tw})`; c.beginPath(); c.arc(x, y, s, 0, TAU); c.fill();
    if (s > 1.9 * k) glow(c, x, y, 15 * k, [180, 206, 255], .5 * tw);
  }
  c.restore();
}
function star(c, x, y, r, col = [255, 240, 208], a = 1) {              // яркая звезда с лучами
  glow(c, x, y, r * 7, col, .5 * a); c.save(); c.globalCompositeOperation = 'lighter'; c.fillStyle = rgba(tint(col, .7), a); c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill();
  for (const q of [0, Math.PI / 2]) { c.save(); c.translate(x, y); c.rotate(q); const g = c.createLinearGradient(-r * 9, 0, r * 9, 0); g.addColorStop(0, rgba(col, 0)); g.addColorStop(.5, rgba(tint(col, .5), a)); g.addColorStop(1, rgba(col, 0)); c.fillStyle = g; c.fillRect(-r * 9, -r * .16, r * 18, r * .32); c.restore(); }
  c.restore();
}
function moon(c, x, y, r, col = [226, 234, 255], halo = 1, seed = 5) {
  glow(c, x, y, r * 7, col.map(v => v * .55), .5 * halo); glow(c, x, y, r * 2.6, col, .42 * halo);
  const g = c.createRadialGradient(x - r * .3, y - r * .3, r * .1, x, y, r); g.addColorStop(0, rgba(tint(col, .7))); g.addColorStop(.7, rgba(col)); g.addColorStop(1, rgba(tint(col, -.16)));
  c.save(); c.fillStyle = g; c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill(); c.clip();
  const q = rng(seed);
  for (let k = 0; k < 30; k++) { const a = q() * TAU, d = Math.sqrt(q()) * r * .9, s = r * (.08 + q() * .26), X = x + Math.cos(a) * d, Y = y + Math.sin(a) * d, m = c.createRadialGradient(X, Y, 0, X, Y, s); m.addColorStop(0, rgba(tint(col, -.34), .24)); m.addColorStop(1, rgba(tint(col, -.42), 0)); c.fillStyle = m; c.fillRect(X - s, Y - s, s * 2, s * 2); }
  c.restore();
}
const wave = (seed, f = .004) => { const r = rng(seed), w = Array.from({length: 5}, (_, k) => [f * Math.pow(1.9, k) * (.8 + r() * .4), r() * TAU, Math.pow(.5, k)]); return x => w.reduce((v, [q, p, a]) => v + Math.sin(x * q + p) * a, 0) / 1.9; };
function pine(c, x, y, h) {
  const w = h * .2; c.beginPath(); c.moveTo(x, y - h);
  for (let k = 1; k <= 5; k++) { c.lineTo(x + w * k / 5 * 1.2, y - h * (1 - k / 5)); c.lineTo(x + w * k / 5 * .55, y - h * (1 - k / 5) - h * .03); }
  for (let k = 5; k >= 1; k--) { c.lineTo(x - w * k / 5 * .55, y - h * (1 - k / 5) - h * .03); c.lineTo(x - w * k / 5 * 1.2, y - h * (1 - k / 5)); }
  c.closePath(); c.fill();
}
function ridge(c, y, amp, seed, fill, o = {}) {      // хребет; o.tree — высота леса, o.rim — цвет кромки
  const f = o.fn || (() => { const w = wave(seed, o.f || .004); return x => y - amp * (.5 + .5 * w(x)); })(), r = rng(seed + 9);
  const p = new Path2D(); p.moveTo(-10, H + 10); for (let x = -10; x <= W + 10; x += 5) p.lineTo(x, f(x)); p.lineTo(W + 10, H + 10); p.closePath();
  c.fillStyle = fill; c.fill(p);
  if (o.rim) { c.save(); c.strokeStyle = o.rim; c.lineWidth = o.rimW || 2; c.stroke(p); c.restore(); c.fillStyle = fill; }
  if (o.tree) for (let x = o.x0 || 0; x < (o.x1 || W); x += o.tree * (.24 + r() * .3)) pine(c, x, f(x) + 4, o.tree * (.5 + r() * .9));
  return f;
}
function grad(c, y0, y1, a, b) { const g = c.createLinearGradient(0, y0, 0, y1); g.addColorStop(0, a); g.addColorStop(1, b); return g; }
function cloudBank(c, y, size, seed, top, low, t = 0, v = 4) {         // море облаков: пухлый край, свет сверху
  const r = rng(seed), many = Math.ceil(W / size) + 6, step = size * 1.05, off = ((v * t) % step + step) % step, items = Array.from({length: many * 2}, (_, i) => [((i / 2 | 0) - 2) * step + (r() - .5) * size, (r() - .4) * size * .5, size * (.5 + r() * .55)]);
  c.save(); c.fillStyle = grad(c, y - size, y + size * 1.7, top, low); c.beginPath();
  for (const [x, dy, q] of items) { c.moveTo(x + off + q, y + dy); c.arc(x + off, y + dy, q, 0, TAU); }
  c.rect(-20, y, W + 40, H - y + 20); c.fill(); c.restore();
}
let copyCv = null;
function mirror(src) { if (!copyCv) copyCv = cv(W / 2, H / 2); const x = copyCv.getContext('2d'); x.globalCompositeOperation = 'copy'; x.drawImage(src, 0, 0, W / 2, H / 2); return copyCv; }
function reflect(c, y0, o = {}) {                    // вода: перевёрнутая копия полосами, темнее к нам
  const {a = .75, k = 1, wob = 7, dark = [4, 8, 22], t = 0, y1 = H} = o, copy = mirror(c.canvas);
  c.save(); c.fillStyle = rgba(dark); c.fillRect(0, y0, W, y1 - y0); c.globalAlpha = a;
  for (let y = y0; y < y1; y += 3) { const d = y - y0, src = y0 - d * k - 3; if (src < 0) break; const n = d / (y1 - y0), dx = Math.sin(d * .32 + t * 1.4) * wob * n + Math.sin(d * .11 - t) * wob * .7 * n; c.drawImage(copy, 0, src / 2, W / 2, 1.5 * k, dx, y, W, 3.4); }
  c.globalAlpha = 1; c.fillStyle = grad(c, y0, y1, rgba(dark, .12), rgba(dark, .86)); c.fillRect(0, y0, W, y1 - y0); c.restore();
}
function glints(c, x, y0, y1, w, col, a, seed, t = 0, n = 90) {       // лунная дорожка
  const r = rng(seed); c.save(); c.globalCompositeOperation = 'lighter';
  for (let i = 0; i < n; i++) { const d = Math.pow(r(), 1.3), y = mix(y0, y1, d), q = (r() + r() - 1) * w * (.25 + d), len = (6 + r() * 30) * (.4 + d), s = .4 + .6 * Math.abs(Math.sin(t * (.5 + r()) + r() * TAU)); c.fillStyle = rgba(col, a * s * (1 - d * .55)); c.beginPath(); c.ellipse(x + q, y, len, .8 + d * 1.2, 0, 0, TAU); c.fill(); }
  c.restore();
}
function motes(c, n, seed, col, a, t = 0, box = [0, 0, W, H], up = 12) {
  const r = rng(seed); for (let i = 0; i < n; i++) { const s = 1 + r() * 2, v = up * (.4 + r()), x = box[0] + r() * box[2] + Math.sin(t * .5 + i) * 16, y = box[1] + (((r() * box[3] - v * t) % box[3]) + box[3]) % box[3]; glow(c, x, y, s * 5, col, a * (.4 + .6 * Math.abs(Math.sin(t * .8 + i * 1.7)))); }
}
function vig(c, a = .6, x = W / 2, y = H * .46) { const g = c.createRadialGradient(x, y, 380, x, y, 1080); g.addColorStop(0, 'rgba(0,0,6,0)'); g.addColorStop(1, `rgba(0,0,6,${a})`); c.fillStyle = g; c.fillRect(0, 0, W, H); }
const GRAIN = (() => { const c = cv(256, 256), x = c.getContext('2d'), im = x.createImageData(256, 256), r = rng(3); for (let i = 0; i < 65536; i++) { const v = r() * 255; im.data.set([v, v, v, 11], i * 4); } x.putImageData(im, 0, 0); return c; })();
function grain(c) { c.save(); c.globalCompositeOperation = 'overlay'; c.fillStyle = c.createPattern(GRAIN, 'repeat'); c.fillRect(0, 0, W, H); c.restore(); }
/* знак кампании — тот же, что в превью ритуала */
const SIGN = [[[-98, -92], [-52, -82], [-14, -42], [0, 6], [0, 104]], [[98, -92], [52, -82], [14, -42], [0, 6]]], SIGN_STARS = [[-98, -92], [98, -92], [-33, -64], [33, -64], [0, 6], [0, 56], [0, 104]];
function sign(c, x, y, s, a = 1, col = GOLD, w = 5) {
  if (a <= 0) return; c.save(); c.translate(x, y); c.scale(s, s); c.lineCap = 'round'; c.globalCompositeOperation = 'lighter';
  for (const [k, q] of [[5, .1], [2.4, .22], [1, .95]]) { c.strokeStyle = rgba(k === 1 ? tint(col, .55) : col, a * q); c.lineWidth = w * k; for (const l of SIGN) c.stroke(curve(l, false)); }
  c.restore(); glow(c, x, y, 230 * s, col, .28 * a); SIGN_STARS.forEach(([p, q], i) => star(c, x + p * s, y + q * s, (i < 2 || i > 5 ? 3.2 : 4) * s, col, a));
}
/* путник в плаще: точка опоры внизу, s — рост 100 */
function traveler(c, x, y, s, o = {}) {
  c.save(); c.translate(x, y); c.scale(s * (o.flip ? -1 : 1), s); c.fillStyle = o.col || '#04060f';
  c.fill(curve([[-19, 0, 1], [-17, -34], [-14, -60], [-9, -74], [-10, -88], [-2, -98], [7, -94], [10, -84], [8, -75], [14, -60], [18, -34], [23, 0, 1]]));
  if (o.staff !== 0) { c.strokeStyle = c.fillStyle; c.lineWidth = 3; c.lineCap = 'round'; c.beginPath(); c.moveTo(28, 2); c.lineTo(25, -104); c.moveTo(12, -58); c.lineTo(26, -52); c.stroke(); }
  if (o.rim) { c.strokeStyle = o.rim; c.lineWidth = 1.6; c.stroke(curve([[7, -94], [10, -84], [8, -75], [14, -60], [18, -34], [23, 0]], false)); }
  c.restore();
}
/* крыши города: дома внахлёст, разной ширины, с трубами; возвращает места окон */
function roofs(c, y, seed, col, h0 = 40, h1 = 80, bump = null) {
  const r = rng(seed), win = []; c.fillStyle = col;
  for (let x = -30; x < W + 30;) {
    const w = 44 + r() * 60, h = mix(h0, h1, r()) + (bump ? bump(x) : 0), top = y - h, k = r(); c.fillRect(x - 6, y - h0 * .7, w + 12, H);
    if (k < .55) c.fill(poly([[x - 6, H], [x - 6, top], [x + w / 2, top - w * (.34 + r() * .2)], [x + w + 6, top], [x + w + 6, H]]));
    else if (k < .85) c.fill(poly([[x, H], [x - 5, top], [x + 10, top - w * .3], [x + w - 10, top - w * .3], [x + w + 5, top], [x + w, H]]));
    else { c.fillRect(x + w * .25, top - 40, w * .5, H); c.fill(poly([[x + w * .18, top - 38], [x + w / 2, top - 38 - w * .8], [x + w * .82, top - 38]])); }
    if (r() < .5) c.fillRect(x + w * .68, top - w * .34, 7, 24);
    for (let q = 0; q < 3; q++) if (r() < .55) win.push([x + 10 + r() * (w - 20), top + 12 + r() * (h * .6)]);
    x += w * (.62 + r() * .3);
  }
  return win;
}
function windows(c, list, t = 0, a = 1) { list.forEach(([x, y], i) => { const q = a * (.8 + .2 * Math.sin(t + i * 2)); c.fillStyle = `rgba(255,204,118,${q})`; c.fillRect(x - 2.5, y, 5, 7); glow(c, x, y + 3, 22, [255, 176, 86], .36 * q); }); }

/* ---------- сцены и проигрыватель ---------- */
function S(id, o) { SC[id] = o; }
const memos = {};
function memo(id, draw, w = W, h = H) { if (!memos[id]) { memos[id] = cv(w, h); draw(memos[id].getContext('2d')); } return memos[id]; }        // картинка, которая рисуется один раз
function paint(c, id, t, d, back) {                   // один кадр; back — готовая подложка этой сцены
  const s = SC[id]; c.setTransform(c.canvas.width / W, 0, 0, c.canvas.height / H, 0, 0); c.globalAlpha = 1; c.globalCompositeOperation = 'source-over';
  if (!s.back) c.clearRect(0, 0, W, H); else if (back) c.drawImage(back, 0, 0, W, H); else s.back(c, d);
  if (s.live) s.live(c, t, d); if (s.vig !== 0) vig(c, s.vig || .5); if (!s.noGrain) grain(c);
}
const sysRM = window.matchMedia ? matchMedia('(prefers-reduced-motion: reduce)') : {matches: false};
const reduced = () => sysRM.matches || document.documentElement.classList.contains('fx-reduced');
class Player {
  constructor(host, o = {}) { this.host = host; this.fps = o.fps || 30; this.q = o.quality || 1; this.layers = []; this.raf = 0; this.slow = 0; this.tick = this.tick.bind(this); }
  play(id, o = {}) {
    if (!SC[id]) return null;
    const el = cv(W * this.q, H * this.q), fade = o.fade == null ? 2 : o.fade, L = {id, el, d: o.data || {}, t: o.from || 0, still: !!o.still, c: el.getContext('2d'), gone: 0};
    el.className = 'scene-cv'; el.setAttribute('aria-hidden', 'true'); el.style.transition = 'opacity ' + (reduced() ? 0 : fade) + 's ease-in-out'; el.style.opacity = this.layers.length || o.fadeIn ? 0 : 1;
    this.backdrop(L); this.host.appendChild(el); this.draw(L);
    this.layers.forEach(x => { if (!x.gone) x.gone = performance.now() + fade * 1000 + 120; }); this.layers.push(L);
    void el.offsetWidth; el.style.opacity = 1; if (!this.raf) { this.last = 0; this.raf = requestAnimationFrame(this.tick); }
    return L;
  }
  backdrop(L) { const s = SC[L.id]; if (!s.back) return; L.back = cv(L.el.width, L.el.height); const x = L.back.getContext('2d'); x.scale(L.back.width / W, L.back.height / H); s.back(x, L.d); }
  draw(L) { const s = SC[L.id]; paint(L.c, L.id, reduced() || L.still ? (s.at || 5) : L.t, L.d, L.back); L.drawn = true; }
  tick(now) {
    this.raf = requestAnimationFrame(this.tick); if (this.last && now - this.last < 1000 / this.fps - 3) return;
    const dt = this.last ? Math.min(.1, (now - this.last) / 1000) : 0; this.last = now;
    this.layers = this.layers.filter(L => { if (L.gone && now > L.gone) { L.el.remove(); L.back = null; return false; } return true; });
    if (!this.layers.length) { cancelAnimationFrame(this.raf); this.raf = 0; return; }
    const still = reduced(), t0 = performance.now();
    this.layers.forEach(L => { L.t += dt; if (!(still || L.still) || !L.drawn) this.draw(L); });
    const spent = performance.now() - t0; this.slow = this.slow * .95 + spent * .05;
    if (this.layers.length === 1 && this.layers[0].t > 3 && this.slow > 700 / this.fps) this.lighter();
  }
  lighter() {                                         // телевизор не успевает: чёткость 1 → 0,75 → 0,55, затем реже кадры
    this.slow = 0; if (this.q > .56) this.q = this.q > .8 ? .75 : .55; else { this.fps = Math.max(15, this.fps - 6); return; }
    this.layers.forEach(L => { L.el.width = W * this.q; L.el.height = H * this.q; this.backdrop(L); this.draw(L); });
  }
  stop(fade = .9) { this.layers.forEach(L => { L.gone = performance.now() + fade * 1000; L.el.style.transition = 'opacity ' + fade + 's ease'; L.el.style.opacity = 0; }); }
  clear() { cancelAnimationFrame(this.raf); this.raf = 0; this.layers.forEach(L => L.el.remove()); this.layers = []; }
}
window.SceneKit = {W, H, TAU, SC, S, mix, cl, smooth, rng, cv, rgba, tint, HUES, GOLD, add, curve, poly, mist, fog, sky, halo, glow, nebula, stars, star, moon, wave, pine, ridge, grad, cloudBank,
  reflect, glints, motes, vig, grain, sign, SIGN, SIGN_STARS, traveler, roofs, windows, memo, paint, reduced, Player};
})();
