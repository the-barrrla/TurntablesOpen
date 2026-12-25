/* «Прибытие» на телевизоре: места, куда пришёл отряд. Рисунок — на холсте (static/scene-kit.js), название места пишет поверх static/tv-stage.js.
   Сцена 'arr-…' получает d.n — сколько героев в отряде: столько путников и входит в кадр с фонарём. Верх кадра пустой: там название.
   Ещё шесть мест берутся из заставок (static/scenes-savers.js): замок, пустыня, морское дно, острова, врата, горы. Список — turntables/stage.py. */
(function () {
'use strict';
const K = window.SceneKit, {W, H, TAU, S, SC, cl, smooth, mix, rng, rgba, tint, add, curve, poly, fog, sky, glow, nebula, stars, moon, wave, pine, ridge, grad, cloudBank, reflect, glints, motes, traveler, roofs, windows} = K;

/* отряд входит слева и останавливается: x0 — где стоит первый, dir — куда идёт */
function party(c, t, d, x0, fy, s, o = {}) {
  const n = Math.max(1, Math.min(8, d.n || 4)), walk = 1 - smooth(t / 5), dir = o.dir || 1, gap = (o.gap || 46) * s, lead = x0 - dir * 260 * walk * s;
  for (let i = n - 1; i >= 0; i--) { const X = lead - dir * i * gap, k = s * [1.04, .9, 1.1, .84, 1, .94, 1.06, .88][i], Y = fy(X) + 3 + 2.4 * s * Math.abs(Math.sin(t * 3.4 + i * 1.3)) * walk; traveler(c, X, Y, k, {col: o.col || '#04060f', staff: i % 3 === 1 ? 1 : 0, rim: o.rim, flip: dir < 0}); }
  const X = lead + dir * 26 * s, Y = fy(lead) - 50 * s; if (o.lamp !== 0) { glow(c, X, Y, 170 * s, [255, 180, 92], .8 + .1 * Math.sin(t * 7)); glow(c, X, fy(X) + 4, 130 * s, [255, 170, 80], .35, 20 * s); c.fillStyle = '#ffe2a6'; c.beginPath(); c.roundRect(X - 4 * s, Y - 6 * s, 8 * s, 12 * s, 2.5 * s); c.fill(); c.strokeStyle = o.col || '#04060f'; c.lineWidth = 2.2 * s; c.lineCap = 'round'; c.beginPath(); c.moveTo(X - dir * 20 * s, Y + 2 * s); c.lineTo(X + dir * 2 * s, Y - 19 * s); c.lineTo(X, Y - 6 * s); c.stroke(); }
}
function smoke(c, x, y, t, s = 1, col = [150, 150, 180], a = .3, lean = 40) { const m = K.mist(col); c.save(); for (let k = 0; k < 9; k++) { const q = (t * .07 + k / 9) % 1, w = (26 + 120 * q) * s; c.globalAlpha = a * Math.sin(Math.min(1, q * 3) * Math.PI / 2) * (1 - q); c.drawImage(m, x + lean * q * q * s + 8 * Math.sin(q * 6 + k) * s - w / 2, y - 190 * q * s - w / 2, w, w); } c.restore(); }
function birds(c, x, y, n, t, col, s = 1) { c.save(); c.strokeStyle = col; c.lineWidth = 2 * s; c.lineCap = 'round'; for (let k = 0; k < n; k++) { const X = x + (k * 37 % 210) * s + t * 7, Y = y + (k * 53 % 70) * s, f = 4 * Math.sin(t * 5 + k * 1.7) * s, w = 10 * s; c.beginPath(); c.moveTo(X - w, Y - f); c.quadraticCurveTo(X - w * .4, Y - 4 * s, X, Y); c.quadraticCurveTo(X + w * .4, Y - 4 * s, X + w, Y - f); c.stroke(); } c.restore(); }
function torch(c, x, y, s, t, col = [255, 160, 70]) { const f = 1 + .1 * Math.sin(t * 11 + x) + .06 * Math.sin(t * 27 + x); glow(c, x, y - 14 * s, 190 * s * f, col, .55); glow(c, x, y - 12 * s, 60 * s, tint(col, .4), .8); add(c, () => { c.fillStyle = rgba(tint(col, .35), .95); c.fill(curve([[x, y + 2 * s], [x - 8 * s, y - 8 * s], [x - 4 * s, y - 20 * s * f], [x + 2 * s * Math.sin(t * 5 + x), y - 34 * s * f, 1], [x + 5 * s, y - 19 * s * f], [x + 8 * s, y - 8 * s]])); }); }
function reeds(c, seed, n, t, col, spread = 380, h0 = 80, h1 = 190, base = H) { const r = rng(seed); c.strokeStyle = c.fillStyle = col; for (let k = 0; k < n; k++) { const right = k % 2, x = right ? W - Math.pow(r(), 1.5) * spread : Math.pow(r(), 1.5) * spread, h = mix(h0, h1, r()), b = (r() - .5) * 46 + 5 * Math.sin(t * .8 + k); c.lineWidth = 2.4; c.beginPath(); c.moveTo(x, base); c.quadraticCurveTo(x, base - h * .6, x + b, base - h); c.stroke(); if (k % 3 === 0) { c.save(); c.translate(x + b, base - h); c.rotate(b * .012); c.beginPath(); c.ellipse(0, -10, 3.4, 14, 0, 0, TAU); c.fill(); c.restore(); } } }
function deadTree(c, x, y, h, seed, lean = 0) { const r = rng(seed), go = (x0, y0, a, len, w, d) => { const x1 = x0 + Math.cos(a) * len, y1 = y0 + Math.sin(a) * len; c.lineWidth = w; c.beginPath(); c.moveTo(x0, y0); c.quadraticCurveTo(x0 + Math.cos(a + .3) * len * .5, y0 + Math.sin(a + .3) * len * .5, x1, y1); c.stroke(); if (d < 5) for (let k = 0; k < (d < 2 ? 3 : 2); k++) go(x1, y1, a + (r() - .5) * 1.7, len * (.55 + r() * .22), w * .62, d + 1); }; c.save(); c.lineCap = 'round'; c.strokeStyle = c.fillStyle; go(x, y, -Math.PI / 2 + lean, h * .36, h * .055, 0); c.restore(); }

/* 1. Порт на закате */
let portWin = [];
S('arr-port', {at: 7, vig: .4,
  back(c) {
    sky(c, [[0, '#101637'], [.4, '#4a4880'], [.7, '#c07a86'], [.92, '#ffc08a'], [1, '#ffd8a4']], 640); nebula(c, [160, 120, 220], .35, 3, 500, 150, 1600, 380); stars(c, 160, 300, 9); glow(c, 1130, 610, 620, [255, 190, 120], .75, 330);
    c.fillStyle = '#fff0cc'; c.beginPath(); c.arc(1130, 596, 62, 0, TAU); c.fill(); ridge(c, 0, 0, 1, '#a8647c', {fn: x => 604 - 60 * Math.exp(-Math.pow((x - 60) / 300, 2)) - 90 * Math.exp(-Math.pow((x - 1560) / 260, 2))}); fog(c, 596, 90, [255, 206, 180], .5, 8);
    const win = [], lay = (col, set) => { c.fillStyle = col; set.forEach(([x, y, w, h, f]) => { c.fillRect(x, y - h, w, h + 60); if (f === 1) c.fill(poly([[x - 5, y - h], [x + w / 2, y - h - w * .7], [x + w + 5, y - h]])); if (f === 2) c.fill(curve([[x - 4, y - h, 1], [x + w * .2, y - h - w * .5], [x + w / 2, y - h - w * 1.6, 1], [x + w * .8, y - h - w * .5], [x + w + 4, y - h, 1]])); if (f === 3) { c.beginPath(); c.arc(x + w / 2, y - h, w * .5, Math.PI, 0); c.fill(); c.fillRect(x + w / 2 - 1, y - h - w * .9, 2, w * .5); } if (h > 40) win.push([x + w * .3, y - h * .5], [x + w * .7, y - h * .75]); }); };
    lay('#6a4468', [[300, 610, 44, 90, 1], [340, 610, 34, 150, 2], [390, 610, 60, 110, 1], [440, 610, 80, 150, 3], [512, 610, 30, 190, 2], [560, 610, 56, 100, 1], [610, 610, 40, 140, 2], [660, 610, 60, 84, 1], [250, 610, 56, 66, 1]]);
    lay('#3b2a50', [[180, 640, 60, 60, 1], [232, 640, 46, 86, 1], [276, 640, 60, 70, 1], [330, 640, 40, 130, 2], [372, 640, 66, 84, 1], [430, 640, 50, 96, 1], [478, 640, 70, 70, 1], [540, 640, 44, 120, 2], [588, 640, 66, 80, 1], [648, 640, 54, 64, 1], [700, 640, 60, 50, 1], [756, 640, 46, 40, 1]]);
    c.fillStyle = '#3b2a50'; c.fillRect(120, 628, 760, 40); ridge(c, 0, 0, 1, '#3b2a50', {fn: x => x < 260 ? 640 - 70 * smooth((260 - x) / 260) : 720}); portWin = win.filter((_, i) => i % 3 !== 1);
    c.fillStyle = '#2a1f42'; c.fillRect(860, 648, 150, 18); c.fill(poly([[960, 650], [966, 540], [990, 540], [996, 650]])); c.fillRect(961, 522, 34, 20); c.fill(poly([[957, 524], [978, 500], [999, 524]]));
  },
  live(c, t, d) {
    windows(c, portWin, t, smooth(t / 3)); const a = t * .5, L = 420; add(c, () => { const g = c.createLinearGradient(978, 532, 978 + Math.cos(a) * L, 532 + Math.sin(a) * 30); g.addColorStop(0, 'rgba(255,230,170,.4)'); g.addColorStop(1, 'rgba(255,230,170,0)'); c.fillStyle = g; c.fill(poly([[978, 530], [978 + Math.cos(a) * L, 500 + Math.sin(a) * 30], [978 + Math.cos(a) * L, 560 + Math.sin(a) * 30]])); });
    glow(c, 978, 532, 130, [255, 220, 150], .9); fog(c, 640, 70, [255, 196, 176], .4, 12, t); reflect(c, 664, {t, a: .85, dark: [40, 26, 58], wob: 12}); glints(c, 1130, 672, 890, 210, [255, 214, 150], .7, 9, t, 150);
    const boat = (x, y, s, f) => { c.save(); c.translate(x, y + 3 * Math.sin(t + x)); c.scale(s * f, s); c.fillStyle = '#1c1433'; c.fill(curve([[-60, -14, 1], [62, -18, 1], [44, 10], [-44, 10]])); c.fillRect(-3, -120, 4, 108); c.fill(curve([[4, -116, 1], [52, -70], [58, -26, 1], [4, -26, 1]])); c.fill(curve([[-7, -104, 1], [-34, -62], [-42, -28, 1], [-7, -28, 1]])); c.restore(); }; boat(1290 - t * 2, 712, 1, 1); boat(1430 + t, 690, .55, -1); boat(800 + t * 2, 706, .5, 1);
    birds(c, 860, 340, 7, t, 'rgba(40,28,66,.8)'); const f = x => 850 - 92 * smooth((620 - x) / 640); ridge(c, 0, 0, 1, '#150e2a', {fn: f, rim: 'rgba(255,196,150,.35)'}); party(c, t, d, 420, f, 1.15, {col: '#0c0820', rim: 'rgba(255,206,160,.6)'});
  }});

/* 2. Древний лес */
S('arr-woods', {at: 7, vig: .6,
  back(c) {
    sky(c, [[0, '#06141a'], [.5, '#174246'], [.85, '#5b8f7c'], [1, '#b7cf9c']], 720); glow(c, 860, 560, 640, [210, 240, 170], .6, 420); const r = rng(5);
    const row = (n, col, w0, w1, y) => { c.fillStyle = col; for (let k = 0; k < n; k++) { const x = (k + r()) * W / n, w = mix(w0, w1, r()), gap = Math.abs(x - 860) < w * 1.6 + 40; if (gap) continue; c.fill(poly([[x - w * .5, -10], [x - w * .52, y - 90], [x - w * 1.1, y + 10], [x + w * 1.1, y + 10], [x + w * .52, y - 90], [x + w * .5, -10]])); if (r() < .6) { c.save(); c.strokeStyle = col; c.lineCap = 'round'; c.lineWidth = w * .2; const Y = 80 + r() * 260, q = r() < .5 ? -1 : 1; c.beginPath(); c.moveTo(x, Y + 60); c.quadraticCurveTo(x + q * w, Y + 30, x + q * w * 2.4, Y - 20); c.stroke(); c.restore(); } } };
    row(26, '#4f8478', 10, 20, 660); fog(c, 560, 360, [170, 220, 180], .5, 4); row(15, '#285552', 20, 38, 690); fog(c, 600, 300, [130, 196, 164], .5, 7); row(9, '#103033', 44, 78, 730); fog(c, 700, 160, [120, 180, 150], .45, 9);
    c.fillStyle = '#0a2226'; for (let k = 0; k < 40; k++) { const x = r() * W, s = 60 + r() * 90; c.globalAlpha = .9; c.beginPath(); c.ellipse(x, -10 + r() * 50, s * 1.3, s * .6, 0, 0, TAU); c.fill(); } c.globalAlpha = 1;
  },
  live(c, t, d) {
    add(c, () => { for (let k = 0; k < 6; k++) { const x = 560 + k * 130, a = .05 + .05 * Math.sin(t * .4 + k * 1.9), g = c.createLinearGradient(x, 0, x - 180, 740); g.addColorStop(0, `rgba(230,255,190,${a * 2})`); g.addColorStop(1, 'rgba(230,255,190,0)'); c.fillStyle = g; c.fill(poly([[x, -10], [x + 60, -10], [x - 90, 760], [x - 260, 760]])); } });
    fog(c, 690, 130, [170, 216, 176], .4, 12, t); const f = x => 800 - 26 * Math.sin(x * .004 + .8) + 60 * smooth((Math.abs(x - 860) - 500) / 300) * -1; ridge(c, 0, 0, 1, '#061416', {fn: f}); c.fillStyle = grad(c, 780, 900, 'rgba(196,226,150,.4)', 'rgba(196,226,150,0)'); c.fill(curve([[840, f(860) + 4, 1], [880, f(860) + 4, 1], [960, 850], [1080, 910, 1], [620, 910, 1], [790, 850]]));
    party(c, t, d, 850, f, .95, {col: '#030c0e', rim: 'rgba(216,246,180,.6)'}); motes(c, 34, 8, [220, 255, 170], .7, t, [200, 260, 1200, 520], 9);
    c.fillStyle = c.strokeStyle = '#020a0b'; c.lineCap = 'round'; const r = rng(9); for (let k = 0; k < 44; k++) { const s = k % 2, x = s ? W - Math.pow(r(), 1.4) * 460 : Math.pow(r(), 1.4) * 460, h = 50 + r() * 130, q = s ? -1 : 1; c.lineWidth = 3; c.beginPath(); c.moveTo(x, H); c.quadraticCurveTo(x + q * h * .2, H - h, x + q * h * .8, H - h * .9 + 4 * Math.sin(t + k)); c.stroke(); for (let z = 1; z < 7; z++) { const v = z / 7, X = x + q * h * (.1 + .7 * v * v), Y = H - h * (1.7 * v - .8 * v * v); c.lineWidth = 2; c.beginPath(); c.moveTo(X - 13 * (1 - v), Y + 7); c.lineTo(X, Y); c.lineTo(X + 13 * (1 - v), Y + 7); c.stroke(); } }
  }});

/* 3. Деревня */
let vilWin = [];
S('arr-village', {at: 7, vig: .45,
  back(c) {
    sky(c, [[0, '#0a1230'], [.45, '#2f3a72'], [.78, '#8a6a94'], [1, '#e8a488']], 640); nebula(c, [120, 120, 230], .3, 5, 700, 160, 1700, 420); stars(c, 260, 380, 19); moon(c, 330, 190, 40, [236, 232, 246], .8); ridge(c, 610, 110, 5, '#574a7c', {f: .004}); fog(c, 610, 130, [226, 176, 186], .5, 6); ridge(c, 652, 80, 15, '#33305e', {f: .006, tree: 26}); fog(c, 650, 110, [176, 150, 196], .5, 8);
    vilWin = []; const f = x => 706 - 34 * Math.sin(x * .0036 + .4), house = (x, w, h, s = 0) => { const y = f(x + w / 2) + 6; c.fillRect(x, y - h, w, h + 30); c.fill(poly([[x - w * .16, y - h + 2], [x + w * .12, y - h - w * .52], [x + w * .88, y - h - w * .52], [x + w * 1.16, y - h + 2]])); c.fillRect(x + w * .7, y - h - w * .74, w * .12, w * .4); vilWin.push([x + w * .3, y - h * .62], [x + w * .66, y - h * .62]); if (s) vilWin.push([x + w * .5, y - h - w * .2]); };
    ridge(c, 0, 0, 1, '#1a1a3c', {fn: f}); c.fillStyle = '#1a1a3c'; house(560, 70, 40); house(660, 84, 46, 1); house(770, 64, 40); house(980, 92, 50, 1); house(1096, 70, 42); house(1200, 78, 44); house(470, 58, 34);
    const Y = f(890); c.fillRect(868, Y - 150, 44, 170); c.fill(poly([[860, Y - 148], [890, Y - 262], [920, Y - 148]])); c.fillRect(889, Y - 288, 2.4, 30); c.fillRect(882, Y - 280, 16, 2.4); vilWin.push([890, Y - 126], [890, Y - 70]);
    const X = 1400, M = f(X); c.fill(poly([[X - 30, M + 10], [X - 20, M - 120], [X + 20, M - 120], [X + 30, M + 10]])); c.beginPath(); c.arc(X, M - 120, 21, Math.PI, 0); c.fill(); vilWin.push([X, M - 70]);
    for (let k = 0; k < 9; k++) { const x = [420, 540, 740, 850, 950, 1080, 1180, 1300, 1470][k]; pine(c, x, f(x) + 6, 50 + (k * 23 % 40)); }
  },
  live(c, t, d) {
    const f = x => 706 - 34 * Math.sin(x * .0036 + .4), X = 1400, M = f(X) - 122; c.save(); c.translate(X, M); c.rotate(t * .35); c.strokeStyle = c.fillStyle = '#141433'; for (let k = 0; k < 4; k++) { c.rotate(Math.PI / 2); c.lineWidth = 4; c.beginPath(); c.moveTo(0, 0); c.lineTo(0, -96); c.stroke(); c.globalAlpha = .85; c.fillRect(2, -94, 19, 70); c.globalAlpha = 1; } c.restore();
    windows(c, vilWin, t, smooth(t / 3)); smoke(c, 714, 580, t, .9, [190, 170, 200], .34); smoke(c, 1052, 590, t + 4, .9, [190, 170, 200], .34); smoke(c, 1252, 610, t + 8, .7, [190, 170, 200], .3); fog(c, 730, 80, [190, 160, 200], .4, 12, t);
    const g = x => 838 - 60 * smooth((700 - x) / 700) - 14 * Math.sin(x * .005); ridge(c, 0, 0, 1, '#0a0a20', {fn: g, rim: 'rgba(240,180,170,.25)'}); c.fillStyle = 'rgba(232,176,160,.16)'; c.fill(curve([[860, 745, 1], [900, 745, 1], [850, 790], [760, 822], [700, 850, 1], [560, 850, 1], [700, 806], [820, 782]]));
    c.fillStyle = '#060616'; for (const x of [90, 170, 1180, 1262, 1344, 1426, 1508]) { c.fillRect(x, g(x) - 34, 6, 40); } c.fillRect(60, g(130) - 26, 140, 4); c.fillRect(1160, g(1330) - 26, 380, 4); party(c, t, d, 470, g, 1.15, {col: '#050512', rim: 'rgba(250,196,180,.55)'}); motes(c, 12, 6, [255, 220, 150], .6, t, [500, 640, 800, 160], 7);
  }});

/* 4. Большой город */
let cityWin = [];
S('arr-city', {at: 7, vig: .5,
  back(c) {
    sky(c, [[0, '#070b20'], [.5, '#1c2a5c'], [.85, '#4f5c94'], [1, '#a98aa4']], 660); nebula(c, [90, 120, 230], .4, 7, 900, 180, 1800, 460); stars(c, 340, 440, 27);
    c.fillStyle = '#3b4a84'; const tw = (x, y, w, h, r) => { c.fillRect(x - w / 2, y - h, w, h + 40); c.fill(curve([[x - w * .7, y - h + 2, 1], [x - w * .2, y - h - r * .4], [x, y - h - r, 1], [x + w * .2, y - h - r * .4], [x + w * .7, y - h + 2, 1]])); }; c.fill(poly([[560, 620], [660, 470], [940, 470], [1040, 620]])); for (const [x, h, w, r] of [[800, 250, 50, 104], [730, 206, 36, 76], [872, 212, 36, 80], [676, 160, 30, 60], [930, 166, 30, 60], [636, 124, 28, 50], [968, 130, 28, 50]]) tw(x, 640, w, h, r); fog(c, 560, 200, [120, 136, 206], .5, 4);
    const a = roofs(c, 620, 21, '#26346a', 50, 100, x => 40 * Math.exp(-Math.pow((x - 800) / 420, 2))); fog(c, 610, 120, [110, 124, 196], .5, 5); cityWin = a.filter((_, i) => i % 2);
    c.fillStyle = '#101a40'; c.fillRect(-10, 610, W + 20, 200); for (let x = -8; x < W; x += 34) c.fillRect(x, 596, 20, 18); for (const x of [120, 420, 1180, 1480]) { c.fillRect(x - 44, 540, 88, 250); for (let k = 0; k < 4; k++) c.fillRect(x - 50 + k * 28, 524, 17, 20); cityWin.push([x, 580]); }
    c.fillStyle = '#0b1230'; for (const s of [-1, 1]) { const x = 800 + s * 118; c.fillRect(x - 54, 460, 108, 340); for (let k = 0; k < 5; k++) c.fillRect(x - 60 + k * 27, 444, 16, 20); cityWin.push([x - 16, 520], [x + 16, 520], [x, 566]); } c.fillRect(690, 520, 220, 280); for (let k = 0; k < 6; k++) c.fillRect(694 + k * 38, 506, 22, 18);
    const g = new Path2D(); g.moveTo(738, 800); g.lineTo(738, 660); g.quadraticCurveTo(742, 594, 800, 574); g.quadraticCurveTo(858, 594, 862, 660); g.lineTo(862, 800); g.closePath(); c.fillStyle = grad(c, 570, 800, '#ffce86', '#c06c4a'); c.fill(g); c.save(); c.clip(g); c.fillStyle = 'rgba(60,24,40,.7)'; for (const [x, h] of [[752, 70], [786, 100], [826, 84], [852, 60]]) { c.fillRect(x - 15, 760 - h, 30, 200); c.fill(poly([[x - 19, 760 - h], [x, 734 - h], [x + 19, 760 - h]])); } c.strokeStyle = '#0b1230'; c.lineWidth = 6; for (let k = 0; k < 6; k++) { c.beginPath(); c.moveTo(748 + k * 21, 560); c.lineTo(748 + k * 21, 628); c.stroke(); } c.beginPath(); c.moveTo(736, 616); c.lineTo(864, 616); c.stroke(); c.restore();
  },
  live(c, t, d) {
    windows(c, cityWin, t, smooth(t / 3)); glow(c, 800, 740, 420, [255, 176, 96], .6, 200); for (const s of [-1, 1]) { torch(c, 800 + s * 82, 660, .9, t); const x = 800 + s * 118; c.fillStyle = '#7c2434'; const q = 4 * Math.sin(t * 1.3 + s); c.fill(curve([[x - 19, 600, 1], [x + 19, 600, 1], [x + 19 + q, 700, 1], [x + q, 716, 1], [x - 19 + q, 700, 1]])); }
    fog(c, 780, 90, [130, 130, 190], .4, 12, t); const f = x => 800 + 14 * Math.sin(x * .004); ridge(c, 0, 0, 1, '#060a1c', {fn: f}); c.fillStyle = grad(c, 800, 900, 'rgba(255,180,100,.42)', 'rgba(255,180,100,0)'); c.fill(poly([[742, f(742)], [858, f(858)], [1120, 910], [480, 910]]));
    party(c, t, d, 700, x => 846 + (x - 700) * -.02, 1.2, {col: '#03050f', rim: 'rgba(255,200,130,.75)'}); birds(c, 980, 360, 6, t, 'rgba(14,20,50,.9)');
  }});

/* 5. Болото */
S('arr-swamp', {at: 7, vig: .6,
  back(c) {
    sky(c, [[0, '#040d10'], [.5, '#12302e'], [.85, '#3d6450'], [1, '#84986a']], 640); nebula(c, [90, 170, 120], .3, 6, 800, 260, 1700, 480); moon(c, 1180, 210, 58, [216, 228, 176], .9, 8); ridge(c, 622, 40, 6, '#2c5248', {f: .007, tree: 34}); fog(c, 600, 220, [140, 180, 130], .55, 4);
    c.fillStyle = '#123230'; deadTree(c, 300, 690, 420, 5, .08); deadTree(c, 1420, 690, 380, 12, -.1); c.fillStyle = '#163a36'; deadTree(c, 520, 670, 250, 8, -.05); fog(c, 640, 180, [120, 170, 130], .55, 7);
    c.fillStyle = '#081a1a'; const x = 950, y = 600; for (const q of [-76, -30, 30, 78]) c.fillRect(x + q - 3, y - 4, 7, 110); c.fillRect(x - 96, y - 8, 196, 9); c.fillRect(x - 62, y - 74, 124, 70); c.fill(curve([[x - 88, y - 70, 1], [x - 40, y - 116], [x - 6, y - 142, 1], [x + 44, y - 112], [x + 88, y - 66, 1]])); c.fillRect(x + 34, y - 138, 12, 34); c.fillRect(x - 130, y + 8, 40, 5); for (let k = 0; k < 6; k++) c.fillRect(x - 98 - k * 8, y + k * 15, 10, 4);
  },
  live(c, t, d) {
    const x = 950, y = 600; windows(c, [[x - 28, y - 48], [x + 24, y - 48]], t, 1); glow(c, x, y - 40, 170, [255, 190, 90], .45); smoke(c, x + 40, y - 136, t, .8, [150, 180, 150], .35, -50); for (let k = 0; k < 5; k++) { const X = 420 + k * 210 + 40 * Math.sin(t * .4 + k * 2), Y = 610 + 26 * Math.sin(t * .7 + k), a = .5 + .5 * Math.sin(t * .9 + k * 1.7); if (Math.abs(X - x) < 90) continue; glow(c, X, Y, 60, [150, 255, 170], .6 * a); glow(c, X, Y, 14, [230, 255, 220], a); }
    fog(c, 650, 100, [140, 186, 140], .5, 12, t, 9); reflect(c, 690, {t, a: .75, dark: [6, 20, 18], wob: 9}); glints(c, 1180, 696, 890, 130, [214, 230, 170], .5, 9, t, 90); fog(c, 700, 70, [150, 190, 146], .5, 15, -t, 9);
    const f = z => 852 - 70 * smooth((760 - z) / 800); ridge(c, 0, 0, 1, '#030c0c', {fn: f, rim: 'rgba(180,220,150,.25)'}); party(c, t, d, 480, f, 1.15, {col: '#020808', rim: 'rgba(200,236,170,.5)'}); reeds(c, 4, 70, t, '#020909', 460, 70, 190);
  }});

/* 6. Снежный перевал */
let snowWin = [];
S('arr-snow', {at: 7, vig: .4,
  back(c) {
    sky(c, [[0, '#040a20'], [.5, '#15305c'], [.85, '#4d78a4'], [1, '#a2c2d6']], 680); stars(c, 380, 500, 8); for (let k = 0; k < 4; k++) nebula(c, k % 2 ? [110, 150, 255] : [80, 240, 190], .3, 30 + k, 420 + k * 260, 180 + k * 26, 1300, 230, -.12);
    c.fillStyle = '#3f6a96'; c.fill(poly([[-10, 700], [120, 420], [220, 500], [380, 270], [520, 480], [660, 560], [960, 560], [1090, 400], [1220, 480], [1370, 250], [1500, 440], [1610, 380], [1610, 720], [-10, 720]])); c.fillStyle = 'rgba(224,240,255,.5)'; for (const [x, y, w] of [[120, 420, 46], [380, 270, 74], [1090, 400, 50], [1370, 250, 78]]) c.fill(poly([[x, y], [x + w * .62, y + w * .94], [x + w * .2, y + w * .7], [x - w * .1, y + w * 1.16], [x - w * .3, y + w * .7], [x - w * .56, y + w * .94]])); fog(c, 610, 220, [190, 216, 240], .6, 4);
    c.fillStyle = '#17335a'; snowWin = []; const tw = (x, y, w, h, r) => { c.fillRect(x - w / 2, y - h, w, h + 40); if (r) c.fill(poly([[x - w * .7, y - h + 2], [x, y - h - r], [x + w * .7, y - h + 2]])); else for (let k = 0; k < 4; k++) c.fillRect(x - w / 2 - 3 + k * w * .3, y - h - 10, w * .17, 12); snowWin.push([x, y - h * .7]); };
    c.fill(poly([[640, 700], [690, 560], [920, 556], [980, 700]])); c.fillRect(700, 500, 214, 100); for (let x = 702; x < 910; x += 20) c.fillRect(x, 490, 11, 12); tw(700, 580, 46, 128, 0); tw(914, 580, 46, 120, 0); tw(800, 580, 60, 190, 70); tw(760, 560, 30, 130, 44); tw(850, 560, 34, 150, 50); c.fillStyle = '#2b4d7c'; ridge(c, 690, 50, 14, '#2b4d7c', {f: .006}); fog(c, 690, 110, [180, 208, 236], .6, 7);
  },
  live(c, t, d) {
    windows(c, snowWin, t, smooth(t / 3)); glow(c, 806, 540, 150, [255, 180, 96], .3); fog(c, 700, 100, [200, 222, 244], .5, 12, t, 9); const g = x => 770 - 60 * smooth((x - 900) / 600) + 14 * Math.sin(x * .006); ridge(c, 0, 0, 1, '#6d94ba', {fn: g, tree: 0}); c.fillStyle = '#0e2342'; for (const [x, h] of [[1180, 90], [1240, 130], [1310, 100], [1390, 150], [1470, 120], [1550, 160]]) pine(c, x, g(x) + 10, h);
    const f = x => 842 - 80 * smooth((720 - x) / 760) - 10 * Math.sin(x * .007); ridge(c, 0, 0, 1, '#a9c6de', {fn: f}); c.fillStyle = grad(c, 760, 900, 'rgba(20,44,84,.1)', 'rgba(10,26,58,.88)'); c.fillRect(0, 740, W, 160); c.fillStyle = 'rgba(30,60,104,.5)'; for (let k = 0; k < 22; k++) { const x = 470 - k * 22; c.beginPath(); c.ellipse(x, f(x) + 9 + (k % 2) * 7, 7, 2.6, 0, 0, TAU); c.fill(); }
    party(c, t, d, 500, f, 1.15, {col: '#07142a', rim: 'rgba(230,244,255,.7)'}); const r = rng(5); c.fillStyle = 'rgba(240,248,255,.85)'; for (let k = 0; k < 190; k++) { const v = 34 + r() * 70, s = .8 + r() * 2.2, x = ((r() * W + t * v * .7 + 20 * Math.sin(t * .8 + k)) % (W + 40) + W + 40) % (W + 40) - 20, y = (r() * H + t * v) % (H + 20) - 10; c.globalAlpha = .35 + r() * .5; c.beginPath(); c.arc(x, y, s, 0, TAU); c.fill(); } c.globalAlpha = 1;
  }});

/* 7. Вход в подземелье */
S('arr-dungeon', {at: 7, vig: .7,
  back(c) {
    c.fillStyle = '#05060d'; c.fillRect(0, 0, W, H); nebula(c, [70, 90, 170], .3, 6, 800, 260, 1700, 560); glow(c, 800, 470, 700, [70, 110, 190], .5, 460);
    const w = wave(6, .012), v = wave(9, .02); c.fillStyle = '#121a34'; const a = [[-10, -10]]; for (let x = -10; x <= W + 10; x += 12) a.push([x, 330 - 250 * Math.exp(-Math.pow((x - 800) / 420, 2)) + 24 * w(x) + 240 * smooth((Math.abs(x - 800) - 380) / 300) - 90]); a.push([W + 10, -10]); c.fill(poly(a));
    // врата в скале
    const gate = (k, col) => { const p = new Path2D(); p.moveTo(800 - 190 * k, 760); p.lineTo(800 - 190 * k, 470); p.quadraticCurveTo(800 - 180 * k, 470 - 170 * k, 800, 470 - 230 * k); p.quadraticCurveTo(800 + 180 * k, 470 - 170 * k, 800 + 190 * k, 470); p.lineTo(800 + 190 * k, 760); p.closePath(); c.fillStyle = col; c.fill(p); }; gate(1.24, '#1e2b52'); gate(1.1, '#0e1530'); gate(1, grad(c, 240, 760, '#02030a', '#0a1c3c')); glow(c, 800, 700, 230, [80, 190, 255], .5, 170);
    add(c, () => { c.strokeStyle = 'rgba(120,200,255,.6)'; c.lineWidth = 2.4; for (let k = 0; k < 13; k++) { const q = Math.PI + (k + .5) / 13 * Math.PI, x = 800 + Math.cos(q) * 222, y = 476 + Math.sin(q) * 232; c.save(); c.translate(x, y); c.rotate(q + Math.PI / 2); c.beginPath(); [[[-7, 9], [0, -9], [7, 9]], [[-6, -8], [6, -8], [-6, 8], [6, 8]], [[0, -10], [0, 10], [7, 2]], [[-7, 0], [0, -9], [7, 0], [0, 9], [-7, 0]]][k % 4].forEach(([X, Y], i) => i ? c.lineTo(X, Y) : c.moveTo(X, Y)); c.stroke(); c.restore(); } });
    c.fillStyle = '#0a1024'; for (const s of [-1, 1]) { const x = 800 + s * 330; c.fill(poly([[x - 60, 770], [x - 50, 740], [x + 50, 740], [x + 60, 770]])); c.fill(curve([[x - 44, 744, 1], [x - 40, 620], [x - 52, 560], [x - 26, 520], [x - 24, 470], [x, 440], [x + 24, 470], [x + 26, 520], [x + 52, 560], [x + 40, 620], [x + 44, 744, 1]])); c.fillRect(x - 3 - s * 40, 470, 6, 280); }
    for (let k = 0; k < 7; k++) { c.fillStyle = ['#1a2648', '#161f3e', '#121a35', '#0f162d', '#0b1124', '#080c1b', '#050812'][k]; const y = 750 + k * 22, q = 210 + k * 80; c.fillRect(800 - q, y, q * 2, 170); }
  },
  live(c, t, d) {
    for (const s of [-1, 1]) { const x = 800 + s * 210; c.fillStyle = '#060a18'; c.fill(poly([[x - 22, 700], [x + 22, 700], [x + 12, 728], [x + 5, 730], [x + 8, 770], [x - 8, 770], [x - 5, 730], [x - 12, 728]])); torch(c, x, 698, 1.35, t, [110, 190, 255]); }
    glow(c, 800, 640, 260, [90, 190, 255], .22 + .1 * Math.sin(t * .8), 200); fog(c, 740, 120, [100, 150, 220], .5, 12, t); const x = K.mist([130, 180, 240]); for (let k = 0; k < 8; k++) { const q = (t * .07 + k / 8) % 1; c.globalAlpha = .34 * Math.sin(q * Math.PI); c.drawImage(x, 800 - 150 - 170 * q, 660 + 90 * q, 300 + 340 * q, 120); } c.globalAlpha = 1;
    motes(c, 26, 8, [150, 210, 255], .6, t, [560, 260, 480, 500], 14); const f = X => 868 + 0 * X; party(c, t, d, 800 + Math.min(8, d.n || 4) * 26, f, 1.25, {col: '#02030a', rim: 'rgba(130,200,255,.7)', gap: 52}); c.fillStyle = grad(c, 840, 900, 'rgba(2,3,10,0)', 'rgba(2,3,10,.9)'); c.fillRect(0, 840, W, 60);
  }});

/* 8. Руины */
S('arr-ruins', {at: 7, vig: .5,
  back(c) {
    sky(c, [[0, '#060a1e'], [.5, '#1d2b58'], [.85, '#57659a'], [1, '#b0a2ba']], 660); nebula(c, [110, 120, 240], .4, 8, 700, 190, 1700, 460); stars(c, 340, 460, 33); moon(c, 800, 420, 150, [232, 230, 246], .9, 7); ridge(c, 640, 60, 6, '#3d4a80', {f: .005}); fog(c, 620, 150, [160, 170, 220], .55, 5);
    const col = (x, y, h, w, broken) => { c.fillRect(x - w / 2, y - h, w, h); c.fillRect(x - w * .8, y - 12, w * 1.6, 14); if (broken) c.fill(poly([[x - w / 2, y - h + 2], [x - w * .3, y - h - 18], [x, y - h - 4], [x + w * .24, y - h - 26], [x + w / 2, y - h + 2]])); else { c.fillRect(x - w * .8, y - h - 10, w * 1.6, 12); } };
    c.fillStyle = '#24305f'; [[420, 300, 0], [520, 300, 0], [620, 190, 1], [980, 300, 0], [1080, 300, 0], [1180, 230, 1]].forEach(([x, h, b]) => col(x, 690, h, 30, b)); c.fillRect(390, 366, 170, 22); c.fill(poly([[380, 368], [560, 368], [470, 326]])); c.fillRect(950, 366, 170, 22); fog(c, 660, 130, [140, 150, 206], .55, 9);
    c.fillStyle = '#0f1738'; col(250, 760, 460, 54, 0); col(1350, 760, 480, 56, 0); col(1500, 760, 250, 52, 1); col(100, 760, 330, 50, 1); const p = new Path2D(); p.moveTo(214, 300); p.quadraticCurveTo(330, 120, 520, 150); p.lineTo(500, 192); p.quadraticCurveTo(360, 176, 286, 304); p.closePath(); c.fill(p); const q = new Path2D(); q.moveTo(1390, 280); q.quadraticCurveTo(1300, 140, 1160, 150); q.lineTo(1186, 186); q.quadraticCurveTo(1270, 186, 1318, 284); q.closePath(); c.fill(q);
    c.save(); c.translate(1010, 752); c.rotate(-.12); c.fillRect(-120, -26, 240, 46); c.restore(); c.fill(curve([[560, 760, 1], [590, 716], [650, 704], [700, 732], [730, 760, 1]]));
  },
  live(c, t, d) {
    c.strokeStyle = '#0b1230'; c.lineCap = 'round'; const r = rng(7); for (let k = 0; k < 16; k++) { const x = k < 8 ? 300 + k * 27 : 1180 + (k - 8) * 18, y = k < 8 ? 210 - k * 6 : 176 + (k - 8) * 8, l = 50 + r() * 120; c.lineWidth = 2.4; c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x + 6 * Math.sin(t * .6 + k), y + l * .6, x + 10 * Math.sin(t * .6 + k + .5), y + l); c.stroke(); }
    fog(c, 720, 110, [160, 170, 224], .5, 12, t, 9); const f = x => 812 - 20 * Math.sin(x * .005 + 1); ridge(c, 0, 0, 1, '#060a1e', {fn: f, rim: 'rgba(200,206,246,.3)'}); party(c, t, d, 860, f, 1.2, {col: '#03050f', rim: 'rgba(220,226,255,.65)'}); motes(c, 22, 9, [190, 210, 255], .55, t, [300, 400, 1000, 400], 8); birds(c, 560, 340, 7, t, 'rgba(12,18,48,.9)'); reeds(c, 14, 60, t, '#03050f', 360, 40, 120);
  }});

/* 9. Подгорный город */
S('arr-hall', {at: 7, vig: .6,
  back(c) {
    sky(c, [[0, '#0b0608'], [.5, '#2c1420'], [1, '#7a3420']], 760); glow(c, 800, 640, 800, [255, 130, 60], .7, 420); const pil = (x, w, col, lit) => { c.fillStyle = col; c.fillRect(x - w / 2, -10, w, 800); c.fill(poly([[x - w * .5, 60], [x - w * 1.5, -10], [x + w * 1.5, -10], [x + w * .5, 60]])); c.fill(poly([[x - w * .5, 700], [x - w * .8, 770], [x + w * .8, 770], [x + w * .5, 700]])); for (const y of [150, 330, 510]) { c.fillRect(x - w * .62, y, w * 1.24, w * .16); } if (lit) { add(c, () => { c.strokeStyle = `rgba(255,170,90,${lit})`; c.lineWidth = 2; for (const y of [210, 390, 570]) { c.beginPath(); c.moveTo(x, y); c.lineTo(x + w * .22, y + 30); c.lineTo(x, y + 60); c.lineTo(x - w * .22, y + 30); c.closePath(); c.moveTo(x, y + 14); c.lineTo(x, y + 46); c.stroke(); } }); } };
    for (const s of [-1, 1]) for (const x of [70, 150, 250]) pil(800 + s * (x + 60), 26 + x * .06, '#6a2f28'); fog(c, 420, 480, [230, 120, 70], .4, 4);
    c.fillStyle = '#4a2024'; const T = [[800, 330, 90], [730, 250, 60], [872, 260, 60], [680, 180, 50], [922, 190, 50]]; T.forEach(([x, h, w]) => { c.fillRect(x - w / 2, 690 - h, w, h); c.fill(poly([[x - w * .5, 692 - h], [x - w * .24, 690 - h - w * .5], [x + w * .24, 690 - h - w * .5], [x + w * .5, 692 - h]])); }); fog(c, 640, 160, [255, 140, 80], .45, 6);
    for (const s of [-1, 1]) { pil(800 + s * 420, 74, '#3a181e', .35); pil(800 + s * 640, 116, '#1d0c12', .5); } c.fillStyle = '#12070b'; c.fillRect(0, 716, W, 190);
  },
  live(c, t, d) {
    const w = []; [[800, 330], [730, 250], [872, 260], [680, 180], [922, 190]].forEach(([x, h]) => { for (let k = 0; k < 4; k++) w.push([x - 10, 710 - h + k * 38], [x + 10, 724 - h + k * 38]); }); windows(c, w, t, smooth(t / 3));
    add(c, () => { for (const s of [-1, 1]) { const x = 800 + s * 250, g = c.createLinearGradient(x - 16, 0, x + 16, 0); g.addColorStop(0, 'rgba(255,90,20,0)'); g.addColorStop(.5, `rgba(255,190,90,${.75 + .1 * Math.sin(t * 3 + s)})`); g.addColorStop(1, 'rgba(255,90,20,0)'); c.fillStyle = g; c.fillRect(x - 16, 330, 32, 400); for (let k = 0; k < 10; k++) glow(c, x + 8 * Math.sin(k * 3), 330 + ((k * 47 + t * 150) % 400), 18, [255, 210, 120], .5); } });
    c.fillStyle = '#ff8a3a'; c.fillRect(0, 730, W, 40); add(c, () => { const r = rng(8); for (let k = 0; k < 60; k++) { const x = (r() * W + t * 18) % W, y = 734 + r() * 32; c.fillStyle = `rgba(255,230,150,${.3 + .3 * Math.sin(t + k)})`; c.beginPath(); c.ellipse(x, y, 20 + r() * 50, 2 + r() * 2, 0, 0, TAU); c.fill(); } }); glow(c, 800, 748, 1000, [255, 120, 40], .5, 150);
    // мост к воротам
    c.fillStyle = grad(c, 768, 900, '#5a1a10', '#080305'); c.fillRect(0, 768, W, 140); c.fillStyle = '#0a0407'; c.fill(poly([[736, 716], [864, 716], [1180, 910], [420, 910]])); add(c, () => { c.strokeStyle = 'rgba(255,170,90,.55)'; c.lineWidth = 2.4; c.beginPath(); c.moveTo(736, 716); c.lineTo(420, 910); c.moveTo(864, 716); c.lineTo(1180, 910); c.stroke(); }); for (const s of [-1, 1]) for (const [q, k] of [[.12, .5], [.42, .9], [.86, 1.5]]) torch(c, 800 + s * mix(68, 372, q), mix(712, 900, q), k, t);
    party(c, t, d, 800 + Math.min(8, d.n || 4) * 24, () => 858, 1.2, {col: '#050203', rim: 'rgba(255,190,120,.8)', gap: 48, lamp: 0}); motes(c, 40, 6, [255, 170, 80], .8, t, [200, 200, 1200, 600], 40);
  }});

/* 10. Таверна у дороги */
S('arr-inn', {at: 7, vig: .6,
  back(c) {
    sky(c, [[0, '#04070f'], [.6, '#101c34'], [1, '#26365a']], 700); nebula(c, [70, 90, 160], .4, 5, 800, 240, 1800, 520); ridge(c, 640, 90, 6, '#131f3a', {f: .005, tree: 40}); fog(c, 640, 190, [90, 110, 160], .5, 4); c.fillStyle = '#0a1226'; ridge(c, 706, 30, 14, '#0a1226', {f: .006, tree: 60, x1: 460}); ridge(c, 706, 30, 14, '#0a1226', {f: .006, tree: 60, x0: 1260});
    // дом: два этажа, крутая крыша, крыльцо
    const x = 620, y = 740; c.fillStyle = '#0b0f1e'; c.fillRect(x, y - 190, 470, 200); c.fill(poly([[x - 40, y - 184], [x + 60, y - 336], [x + 410, y - 336], [x + 512, y - 184]])); c.fill(poly([[x + 150, y - 230], [x + 220, y - 370], [x + 290, y - 230]])); c.fillRect(x + 366, y - 392, 38, 90); c.fillRect(x + 470, y - 110, 110, 120); c.fill(poly([[x + 460, y - 106], [x + 480, y - 176], [x + 580, y - 176], [x + 606, y - 106]]));
    c.strokeStyle = '#1b2338'; c.lineWidth = 5; for (const X of [x + 4, x + 116, x + 232, x + 350, x + 466]) { c.beginPath(); c.moveTo(X, y - 188); c.lineTo(X, y); c.stroke(); } c.beginPath(); c.moveTo(x, y - 96); c.lineTo(x + 470, y - 96); c.stroke();
    const win = (X, Y, w, h) => { c.fillStyle = grad(c, Y, Y + h, '#ffdf9a', '#f09a48'); c.fillRect(X, Y, w, h); c.fillStyle = '#0b0f1e'; c.fillRect(X + w / 2 - 1.6, Y, 3.2, h); c.fillRect(X, Y + h * .45, w, 3); }; for (const X of [x + 34, x + 146, x + 268, x + 384]) win(X, y - 168, 48, 50); win(x + 34, y - 74, 58, 52); win(x + 384, y - 74, 58, 52); win(x + 146, y - 74, 50, 52); win(x + 200, y - 300, 40, 44); win(x + 500, y - 80, 40, 40);
    c.fillStyle = grad(c, y - 84, y, '#ffd48a', '#e88a40'); c.beginPath(); c.moveTo(x + 262, y + 6); c.lineTo(x + 262, y - 54); c.quadraticCurveTo(x + 292, y - 92, x + 322, y - 54); c.lineTo(x + 322, y + 6); c.fill(); c.fillStyle = '#0b0f1e'; c.fill(poly([[x + 262, y + 6], [x + 262, y - 54], [x + 282, y - 66], [x + 282, y + 6]]));
  },
  live(c, t, d) {
    const x = 620, y = 740, fl = .9 + .08 * Math.sin(t * 6); glow(c, x + 235, y - 70, 520, [255, 160, 70], .5 * fl, 260); glow(c, x + 292, y - 40, 180, [255, 200, 120], .5 * fl); smoke(c, x + 385, y - 392, t, 1.2, [130, 140, 180], .4, 80);
    c.strokeStyle = '#090d1a'; c.lineWidth = 6; c.beginPath(); c.moveTo(x - 60, y + 20); c.lineTo(x - 60, y - 170); c.lineTo(x - 130, y - 170); c.stroke(); c.save(); c.translate(x - 104, y - 168); c.rotate(.07 * Math.sin(t * 1.4)); c.lineWidth = 2; c.beginPath(); c.moveTo(-22, 0); c.lineTo(-22, 16); c.moveTo(22, 0); c.lineTo(22, 16); c.stroke(); c.fillStyle = '#0d1326'; c.beginPath(); c.roundRect(-36, 16, 72, 56, 8); c.fill(); c.strokeStyle = 'rgba(255,196,110,.9)'; c.lineWidth = 3; c.beginPath(); c.moveTo(-13, 32); c.lineTo(-11, 58); c.lineTo(9, 58); c.lineTo(11, 32); c.closePath(); c.moveTo(11, 37); c.quadraticCurveTo(24, 38, 22, 47); c.quadraticCurveTo(20, 53, 9, 52); c.stroke(); c.restore(); glow(c, x - 104, y - 124, 90, [255, 190, 110], .35);
    fog(c, 740, 90, [110, 124, 170], .4, 12, t); const f = X => 772 + 40 * smooth((Math.abs(X - 860) - 300) / 500); ridge(c, 0, 0, 1, '#04060e', {fn: f}); c.fillStyle = grad(c, 772, 900, 'rgba(255,176,90,.5)', 'rgba(255,176,90,0)'); c.fill(poly([[x + 262, 772], [x + 322, 772], [x + 520, 910], [x + 60, 910]])); for (let k = 0; k < 9; k++) { const X = 300 + k * 130 + (k * 47 % 60), Y = 826 + (k * 31 % 50); glow(c, X, Y, 70, [255, 170, 90], .16, 8); }
    party(c, t, d, 540, X => 846, 1.2, {col: '#02040a', rim: 'rgba(255,196,120,.55)'}); const r = rng(6); add(c, () => { c.strokeStyle = 'rgba(170,196,240,.3)'; c.lineWidth = 1.4; c.beginPath(); for (let k = 0; k < 220; k++) { const v = 900 + r() * 500, l = 22 + r() * 26, X = ((r() * (W + 200) - t * v * .14) % (W + 200) + W + 200) % (W + 200) - 100, Y = (r() * H + t * v) % (H + 60) - 40; c.moveTo(X, Y); c.lineTo(X - l * .14, Y + l); } c.stroke(); });
  }});

/* 11. Преисподняя */
S('arr-hell', {at: 7, vig: .5,
  back(c) {
    sky(c, [[0, '#0c0206'], [.5, '#3c0a14'], [.85, '#a8301c'], [1, '#ff8a3c']], 680); nebula(c, [255, 80, 40], .5, 5, 800, 240, 1900, 560, .1); nebula(c, [140, 20, 60], .5, 9, 500, 160, 1500, 420); glow(c, 800, 640, 760, [255, 110, 40], .6, 300);
    const spikes = (n, col, y, h0, h1, seed) => { const r = rng(seed); c.fillStyle = col; for (let k = 0; k < n; k++) { const x = (k + r()) * W / n, m = .35 + .9 * smooth((Math.abs(x - 800) - 200) / 460), h = mix(h0, h1, r()) * m, w = h * (.09 + r() * .08); c.fill(curve([[x - w * 1.5, y + 40, 1], [x - w * .6, y - h * .5], [x + (r() - .5) * w * 2, y - h, 1], [x + w * .7, y - h * .45], [x + w * 1.5, y + 40, 1]])); } };
    spikes(26, '#7c2018', 690, 120, 330, 3); fog(c, 620, 200, [255, 120, 60], .45, 4); c.fillStyle = '#430d12'; const tw = (x, h, w) => { c.fill(curve([[x - w, 720, 1], [x - w * .5, 700 - h * .6], [x - w * .62, 700 - h * .84], [x - w * .8, 700 - h, 1], [x - w * .3, 700 - h * .9], [x, 700 - h * 1.12, 1], [x + w * .3, 700 - h * .9], [x + w * .8, 700 - h, 1], [x + w * .62, 700 - h * .84], [x + w * .5, 700 - h * .6], [x + w, 720, 1]])); }; tw(800, 330, 70); tw(710, 220, 44); tw(892, 230, 46); tw(640, 140, 36); tw(960, 146, 36); fog(c, 670, 140, [255, 130, 60], .5, 6); spikes(16, '#1d060a', 760, 180, 420, 11);
  },
  live(c, t, d) {
    windows(c, [[800, 470], [790, 520], [812, 560], [710, 540], [892, 540], [712, 590], [890, 600]], t); const fl = Math.max(0, Math.sin(t * .9) * Math.sin(t * 2.3) - .5) * 1.6; if (fl > 0) glow(c, 1240, 160, 520, [255, 120, 90], fl, 300);
    c.strokeStyle = '#16040a'; c.lineCap = 'round'; for (const [x0, y0, x1, y1, k] of [[-20, 190, 730, 470, 1], [1620, 150, 880, 460, 2]]) { const n = 26; for (let i = 0; i < n; i++) { const q = i / n, sag = 90 * Math.sin(q * Math.PI) + 5 * Math.sin(t + q * 6 + k), x = mix(x0, x1, q), y = mix(y0, y1, q) + sag; c.save(); c.translate(x, y); c.rotate(Math.atan2(y1 - y0 + 90 * Math.PI * Math.cos(q * Math.PI), x1 - x0)); c.lineWidth = mix(7, 3, q); c.beginPath(); if (i % 2) c.ellipse(0, 0, mix(19, 10, q), mix(8, 4, q), 0, 0, TAU); else { c.moveTo(-mix(18, 9, q), 0); c.lineTo(mix(18, 9, q), 0); } c.stroke(); c.restore(); } }
    const f = x => 812 - 46 * smooth((Math.abs(x - 800) - 260) / 460); c.fillStyle = '#ff7a2a'; c.fillRect(0, 738, W, 90); add(c, () => { const r = rng(9); for (let k = 0; k < 50; k++) { const x = (r() * W + t * 14) % W, y = 742 + r() * 60; c.fillStyle = `rgba(255,226,140,${.3 + .3 * Math.sin(t * 1.2 + k)})`; c.beginPath(); c.ellipse(x, y, 24 + r() * 60, 2 + r() * 3, 0, 0, TAU); c.fill(); } }); fog(c, 740, 90, [255, 130, 60], .5, 12, t); ridge(c, 0, 0, 1, '#0a0205', {fn: f, rim: 'rgba(255,150,80,.6)'});
    party(c, t, d, 860, f, 1.2, {col: '#050103', rim: 'rgba(255,170,100,.8)', lamp: 0}); motes(c, 60, 6, [255, 150, 60], .9, t, [0, 120, W, 760], 60);
  }});
K.party = party; K.torch = torch; K.smoke = smoke;
})();
