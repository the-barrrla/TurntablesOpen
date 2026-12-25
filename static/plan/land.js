/* Земля под открытым небом: чем покрыта, дороги, скалы. Рисует, считает стены скал и умеет править рукой; строит местность wild.js.
   Дописывает этажу поля:
     ground: 'wild', land: {g, s}     — покров (P.LANDS) и время года: summer | autumn | winter
     turf: [{g, s, c: [x, y, …]}]     — пятна другого покрова (трава у моря, оазис)
     roads: [{i, p: [[x, y], …], w, k}] — дороги: точки, ширина в клетках, вид dirt | trail | stone | logs
     solid: [x, y, …]                 — клетки сплошной скалы: не пройти и не увидеть насквозь
     light: bright | dim | dark       — какой свет поставить на поле */
(() => {
  'use strict';
  const P = window.PLAN, { clamp } = P, TAU = Math.PI * 2, INK = '#1c1814', PAPER = '#fffdf6';
  const rgb = s => [1, 3, 5].map(i => parseInt(s.slice(i, i + 2), 16));

  /* p — от тёмного к светлому, tuft — стебли, road — дорога, cliff — скала, bits — цветы, листья, камешки */
  const GRASS = {
    summer: { p: ['#46582e', '#56693a', '#677945', '#7a8a52'], tuft: ['#3b4e27', '#6f8448', '#8b9a5e'], road: '#a08a5e', cliff: '#7a7468', bits: ['#e9e2b6', '#d9a8bd', '#cdb65e'], few: 0.05 },
    autumn: { p: ['#574a29', '#6a5930', '#7d6a39', '#917b45'], tuft: ['#4b3e22', '#8f7b43', '#a88f50'], road: '#8d7149', cliff: '#756c5f', bits: ['#b5652a', '#c98a36', '#9c4426', '#d2a445'], few: 0.9 },
    winter: { p: ['#b2bfcb', '#c5d0da', '#d6dfe5', '#e6ebee'], tuft: ['#8f8d76', '#a6a48e'], road: '#a7a49b', cliff: '#7f8894', top: '#dfe6eb', bits: ['#f6fafc', '#a9bccb'], few: 0.25, thin: 0.25 },
  };
  P.LANDS = {
    grass: GRASS,
    mud: { summer: { p: ['#2d3625', '#39422b', '#474f33', '#565d3c'], tuft: ['#28311f', '#63703f', '#7c8650'], road: '#5f5237', cliff: '#575345', bits: ['#8d8f58', '#3a4a2c'], few: 0.2 } },
    sand: { summer: { p: ['#b18e56', '#c19e64', '#cfad74', '#dcbe88'], tuft: ['#8d7a45', '#a4915a'], road: '#d3b57e', cliff: '#a9693f', top: '#bb7c4c', bits: ['#8f6f42', '#ecd9ae', '#a5835a'], few: 0.35, thin: 0.05, wave: 1 } },
    beach: { summer: { p: ['#b69d70', '#c4ac7f', '#d1bb90', '#ddcca6'], tuft: ['#8a8a56', '#a3a06c'], road: '#cbb389', cliff: '#8b8171', bits: ['#f3ead0', '#a58a64', '#d9b8a0'], few: 0.5, thin: 0.03, wave: 0.6 } },
    snow: { summer: { p: ['#afbfcf', '#c6d3de', '#d9e2e9', '#ebf0f3'], tuft: ['#8f8d76'], road: '#aab6c0', cliff: '#75808e', top: '#e4ebf0', bits: ['#ffffff', '#a9bccb'], few: 0.3, thin: 0.03, wave: 0.7 } },
    rock: { summer: { p: ['#55504a', '#635d55', '#726b61', '#82796d'], tuft: ['#5f6a40', '#7a8350'], road: '#93897a', cliff: '#6a6359', bits: ['#8f867a', '#4a443d', '#a39a8c'], few: 1.6, thin: 0.12 } },
  };
  P.landOf = q => { const L = P.LANDS[q?.g] || GRASS; return L[q?.s] || L.summer; };

  /* ---------- линия дороги: плавная, точки через четверть клетки ---------- */
  P.dense = p => {
    if (p.length < 3) { const [a, b = a] = p, n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) * 4)); return Array.from({ length: n + 1 }, (_, i) => [a[0] + ((b[0] - a[0]) * i) / n, a[1] + ((b[1] - a[1]) * i) / n]); }
    const out = [], at = i => p[clamp(i, 0, p.length - 1)];
    for (let i = 0; i < p.length - 1; i++) { const [a, b, c, d] = [at(i - 1), at(i), at(i + 1), at(i + 2)], n = Math.max(1, Math.ceil(Math.hypot(c[0] - b[0], c[1] - b[1]) * 4)); for (let k = 0; k < n; k++) { const t = k / n, t2 = t * t, t3 = t2 * t; out.push([0, 1].map(j => 0.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t2 + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t3))); } } out.push(p[p.length - 1]); return out;
  };
  P.roadAt = (f, x, y, more = 0) => { let best = null, d0 = 1e9; for (const q of f.roads || []) { const L = P.dense(q.p); for (let i = 1; i < L.length; i++) { const d = P.seg(x, y, L[i - 1][0], L[i - 1][1], L[i][0], L[i][1])[0] - q.w / 2; if (d < d0) { d0 = d; best = q; } } } return d0 <= more ? best : null; };

  /* ---------- покров ---------- */
  function base(W, H, C, f, G, salt) {        // мягкие пятна: крупный, средний и мелкий шум, четыре краски
    const S = 6, w = f.W * S, h = f.H * S, [m, k] = P.mk(w, h), d = k.createImageData(w, h), sd = (f.seed || 1) + salt, a = P.noise(sd), b = P.noise(sd + 5), e = P.noise(sd + 11), p = G.p.map(rgb);
    for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i += 4) { const u = x / S, v = y / S, t = clamp((a(u / 9, v / 9) * 0.5 + b(u / 2.6, v / 2.6) * 0.3 + e(u / 0.7, v / 0.7) * 0.2 - 0.5) * 2 + 0.5, 0, 0.999) * 3, j = t | 0, r = t - j; for (let q = 0; q < 3; q++) d.data[i + q] = p[j][q] + (p[j + 1][q] - p[j][q]) * r; d.data[i + 3] = 255; }
    k.putImageData(d, 0, 0); return m;
  }
  function cover(c, W, H, C, R, f, G, salt) {
    c.imageSmoothingEnabled = true; c.imageSmoothingQuality = 'high'; c.drawImage(base(W, H, C, f, G, salt), 0, 0, W, H); const n = f.W * f.H, thin = G.thin ?? 1; c.lineCap = 'round';
    if (G.wave) { for (let i = 0; i < n * 0.5 * G.wave; i++) { const x = R() * W, y = R() * H, l = C * (1 + R() * 2.4), d = (R() - 0.5) * C * 0.5; for (const [o, col] of [[0, 'rgba(255,255,245,.2)'], [C * 0.09, 'rgba(70,50,30,.13)']]) { c.strokeStyle = col; c.lineWidth = C * 0.07; c.beginPath(); c.moveTo(x, y + o); c.bezierCurveTo(x + l * 0.3, y - C * 0.28 + o, x + l * 0.7, y + d + C * 0.16 + o, x + l, y + d + o); c.stroke(); } } }
    for (let i = 0; i < n * 1.5 * thin; i++) { const x = R() * W, y = R() * H, s = C * (0.09 + R() * 0.11); c.strokeStyle = G.tuft[(R() * G.tuft.length) | 0]; c.globalAlpha = 0.55 + R() * 0.35; c.lineWidth = C * 0.032; c.beginPath(); for (const [u, v] of [[-0.7, 0.8], [0, 1.15], [0.7, 0.85]]) { c.moveTo(x + u * s * 0.35, y); c.lineTo(x + u * s, y - v * s); } c.stroke(); }
    for (let i = 0; i < n * G.few; i++) { c.globalAlpha = 0.5 + R() * 0.5; c.fillStyle = G.bits[(R() * G.bits.length) | 0]; const r = C * (0.03 + R() * 0.055); c.beginPath(); c.ellipse(R() * W, R() * H, r, r * (0.5 + R() * 0.5), R() * 3, 0, TAU); c.fill(); } c.globalAlpha = 1;
  }

  /* ---------- дороги ---------- */
  const trace = (c, L, C, w, col, a = 1) => { c.globalAlpha = a; c.strokeStyle = col; c.lineWidth = w * C; c.beginPath(); L.forEach((q, i) => (i ? c.lineTo(q[0] * C, q[1] * C) : c.moveTo(q[0] * C, q[1] * C))); c.stroke(); c.globalAlpha = 1; };
  const side = (L, i, off) => { const a = L[Math.max(0, i - 1)], b = L[Math.min(L.length - 1, i + 1)], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [L[i][0] - ((b[1] - a[1]) / l) * off, L[i][1] + ((b[0] - a[0]) / l) * off, Math.atan2(b[1] - a[1], b[0] - a[0])]; };
  function road(c, q, C, R, G) {
    const L = P.dense(q.p), w = q.w, col = G.road, soft = q.k === 'trail'; c.lineCap = 'butt'; c.lineJoin = 'round';
    if (q.k === 'logs') {                     // гать: брёвна поперёк
      trace(c, L, C, w + 0.5, '#1c1a10', 0.35); let z = 0; for (let i = 1; i < L.length; i++) { z += Math.hypot(L[i][0] - L[i - 1][0], L[i][1] - L[i - 1][1]); if (z < 0.3) continue; z = 0; const [x, y, a] = side(L, i, (R() - 0.5) * 0.25); c.save(); c.translate(x * C, y * C); c.rotate(a + (R() - 0.5) * 0.12); c.fillStyle = ['#6b5232', '#7a5f3a', '#5d472b', '#846843'][(R() * 4) | 0]; c.strokeStyle = '#1f150b'; c.lineWidth = C * 0.035; const l = (w * 0.5 + R() * 0.16) * C; c.beginPath(); c.roundRect(-C * 0.14, -l, C * 0.28, 2 * l, C * 0.1); c.fill(); c.stroke(); c.strokeStyle = 'rgba(255,230,180,.18)'; c.beginPath(); c.moveTo(-C * 0.05, -l * 0.9); c.lineTo(-C * 0.05, l * 0.9); c.stroke(); c.restore(); } return;
    }
    trace(c, L, C, w + 0.9, '#2c2012', soft ? 0.1 : 0.16); trace(c, L, C, w + 0.4, col, soft ? 0.35 : 0.5);
    c.fillStyle = col; for (let i = 0; i < L.length; i++) for (const k of [-1, 1]) { const [x, y] = side(L, i, k * (w / 2 - 0.12)); c.globalAlpha = soft ? 0.35 : 0.75; c.beginPath(); c.ellipse(x * C, y * C, C * (0.12 + R() * 0.3), C * (0.1 + R() * 0.18), R() * 3, 0, TAU); c.fill(); } c.globalAlpha = 1;
    trace(c, L, C, w - 0.1, col, soft ? 0.75 : 1);
    if (q.k === 'stone') {                    // мощёная: камни рядами поперёк
      trace(c, L, C, w - 0.05, '#5b5348', 1); let z = 0; const n = Math.max(3, Math.round(w / 0.42)); for (let i = 1, r = 0; i < L.length; i++) { z += Math.hypot(L[i][0] - L[i - 1][0], L[i][1] - L[i - 1][1]); if (z < 0.36) continue; z = 0; r++; for (let k = 0; k < n; k++) { if (R() < 0.05) continue; const [x, y, a] = side(L, i, ((k + 0.5 + (r % 2 ? 0.25 : -0.25)) / n - 0.5) * w * 0.96), g = 118 + R() * 46; c.save(); c.translate(x * C, y * C); c.rotate(a); c.fillStyle = `rgb(${g | 0},${(g * 0.95) | 0},${(g * 0.86) | 0})`; c.beginPath(); c.roundRect(-C * 0.155, -((w / n) * C) / 2 + C * 0.03, C * 0.31, (w / n) * C - C * 0.06, C * 0.07); c.fill(); c.restore(); } } trace(c, L, C, w * 0.4, '#fff3d8', 0.07); return;
    }
    trace(c, L, C, w * 0.6, '#fff0cc', 0.13); if (w > 1.4 && !soft) for (const k of [-0.24, 0.24]) for (let i = 2; i < L.length - 2;) { const m = 3 + ((R() * 14) | 0); c.globalAlpha = 0.18 + R() * 0.22; c.strokeStyle = '#33230f'; c.lineWidth = C * (0.09 + R() * 0.07); c.lineCap = 'round'; c.beginPath(); for (let j = i; j < Math.min(L.length, i + m); j++) { const [x, y] = side(L, j, k * w + (R() - 0.5) * 0.03); c[j === i ? 'moveTo' : 'lineTo'](x * C, y * C); } c.stroke(); i += m + ((R() * 4) | 0); } c.globalAlpha = 1;
    for (let i = 0; i < L.length * 0.8; i++) { const [x, y] = side(L, (R() * L.length) | 0, (R() - 0.5) * w * 1.05); c.fillStyle = R() < 0.5 ? 'rgba(50,38,22,.4)' : 'rgba(255,244,214,.4)'; c.beginPath(); c.arc(x * C, y * C, C * (0.02 + R() * 0.04), 0, TAU); c.fill(); }
  }
  P.GROUNDS.wild = (c, W, H, C, R, sk, f) => {
    cover(c, W, H, C, R, f, P.landOf(f.land), 0);
    (f.turf || []).forEach((t, i) => { if (!t.c.length) return; const [m, k] = P.mk(W, H), [z, q] = P.mk(W / 4, H / 4); cover(k, W, H, C, R, f, P.landOf(t), 40 + i); q.filter = `blur(${Math.max(1, C * 0.09)}px)`; q.fillStyle = '#000'; q.fill(P.pool(f, t.c, C / 4, 60 + i)); k.globalCompositeOperation = 'destination-in'; k.drawImage(z, 0, 0, W, H); c.drawImage(m, 0, 0); });
    (f.roads || []).forEach(q => road(c, q, C, R, P.landOf(f.land)));
  };

  /* ---------- скалы ---------- */
  const inside = ([a, b, c, d], W, H) => { let u = 0, v = 1; const x = c - a, y = d - b; for (const [p, q] of [[-x, a], [x, W - a], [-y, b], [y, H - b]]) { if (!p) { if (q < 0) return null; } else if (p < 0) u = Math.max(u, q / p); else v = Math.min(v, q / p); } return v - u > 1e-3 ? [a + x * u, b + y * u, a + x * v, b + y * v] : null; };
  P.cliffWalls = f => { if (!f.solid?.length) return []; const out = []; for (const p of P.ring(f, f.solid, 17, 1.7)) p.forEach((a, i) => { const s = inside([...a, ...p[(i + 1) % p.length]], f.W, f.H); if (s) out.push([...s, 'wall']); }); return out; };
  P.cliffs = (c, f, C, R, pen) => {
    if (!f.solid?.length) return; const W = f.W * C, H = f.H * C, p = P.pool(f, f.solid, C, 17), G = P.landOf(f.land), cells = P.pairs(f.solid);
    if (pen) { c.save(); c.fillStyle = PAPER; c.fill(p); c.clip(p); c.strokeStyle = INK; for (const [w, a] of [[1.5, 0.16], [0.9, 0.3]]) { c.lineWidth = w * C; c.globalAlpha = a; c.stroke(p); } c.globalAlpha = 0.8; c.lineWidth = C * 0.045; c.beginPath(); cells.forEach(q => { if (R() < 0.35) { const x = (q[0] + R()) * C, y = (q[1] + R()) * C; c.moveTo(x, y); c.lineTo(x + C * (0.2 + R() * 0.3), y + C * (0.3 + R() * 0.3)); } }); c.stroke(); c.restore(); c.lineWidth = C * 0.14; c.strokeStyle = INK; c.stroke(p); return; }
    const top = rgb(G.top || G.cliff), low = rgb(G.cliff), mix = (t, k = 1) => `rgb(${[0, 1, 2].map(i => clamp((low[i] + (top[i] - low[i]) * t) * k, 0, 255) | 0).join(',')})`;
    c.save(); c.shadowColor = 'rgba(10,8,14,.75)'; c.shadowBlur = C * 0.9; c.shadowOffsetX = C * 0.3; c.shadowOffsetY = C * 0.5; c.fillStyle = mix(0, 0.6); c.fill(p); c.restore();
    c.save(); c.clip(p); c.fillStyle = mix(1, G.top ? 1 : 1.12); c.fillRect(0, 0, W, H); P.spots(c, W, H, R, cells.length * 2, ['#000', '#fff4de', '#2c241a'], C * 0.15, C * 1.1, 0.08);
    c.lineJoin = 'round'; for (const [w, t, k, a] of [[3.4, 0.7, 0.98, 0.45], [2.5, 0.3, 0.92, 0.6], [1.7, 0, 0.8, 0.85], [1.05, 0, 1.12, 0.9], [0.5, 0, 0.62, 0.95]]) { c.globalAlpha = a; c.lineWidth = w * C; c.strokeStyle = mix(t, k); c.stroke(p); } c.globalAlpha = 1;
    const S = new Set(cells.map(q => q[1] * 1000 + q[0])), deep = q => [[1, 0], [-1, 0], [0, 1], [0, -1]].every(d => S.has((q[1] + d[1]) * 1000 + q[0] + d[0]));
    cells.forEach(q => { if (R() > 0.4) return; const x = (q[0] + R()) * C, y = (q[1] + R()) * C, l = C * (0.4 + R() * 0.7), a = R() * TAU, in_ = deep(q); for (const [o, col] of [[0, in_ && G.top ? 'rgba(90,100,115,.35)' : 'rgba(18,12,8,.5)'], [C * 0.05, 'rgba(255,244,222,.22)']]) { c.strokeStyle = col; c.lineWidth = C * 0.05; c.beginPath(); c.moveTo(x + o, y + o); c.lineTo(x + Math.cos(a) * l * 0.5 + o, y + Math.sin(a) * l * 0.5 + o); c.lineTo(x + Math.cos(a + 0.6) * l + o, y + Math.sin(a + 0.6) * l + o); c.stroke(); } }); c.restore();
    c.lineWidth = C * 0.09; c.strokeStyle = '#1a130d'; c.stroke(p);
  };
  P.roadsPen = (c, f, C) => { const L = (f.roads || []).map(q => [q, P.dense(q.p)]); c.save(); c.lineJoin = 'round'; c.lineCap = 'butt'; L.forEach(([q, l]) => trace(c, l, C, q.w + 0.09, INK)); L.forEach(([q, l]) => trace(c, l, C, q.w - 0.04, PAPER)); L.forEach(([q, l]) => { if (q.k === 'stone' || q.k === 'logs') { c.setLineDash([C * 0.05, C * (q.k === 'logs' ? 0.25 : 0.4)]); trace(c, l, C, q.w - 0.1, INK, q.k === 'logs' ? 0.9 : 0.35); c.setLineDash([]); } else if (q.w > 1.4) { c.setLineDash([C * 0.5, C * 0.3]); for (const k of [-0.22, 0.22]) trace(c, l.map((_, i) => side(l, i, k * q.w)), C, 0.04, INK, 0.5); c.setLineDash([]); } }); c.restore(); };

  /* ---------- покрытия-заплаты: поле, пашня, старый пол ---------- */
  const rows = (cols, base_, step) => (c, b, C, R) => { c.fillStyle = base_; c.fillRect(b[0] * C, b[1] * C, (b[2] - b[0]) * C, (b[3] - b[1]) * C); for (let y = b[1]; y < b[3]; y += step) { c.fillStyle = base_ === '#d3dce3' ? 'rgba(92,76,60,.34)' : 'rgba(0,0,0,.2)'; c.fillRect(b[0] * C, (y + step * 0.66) * C, (b[2] - b[0]) * C, step * 0.34 * C); if (!cols) continue; for (let x = b[0]; x < b[2]; x += 0.13) { c.fillStyle = cols[(R() * cols.length) | 0]; const h = step * (0.5 + R() * 0.35); c.beginPath(); c.ellipse((x + R() * 0.1) * C, (y + step * 0.36) * C, C * 0.045, h * C * 0.5, (R() - 0.5) * 0.6, 0, TAU); c.fill(); } } };
  P.FLOORS.crop = rows(['#d2ab4f', '#c49a40', '#e0bf6a', '#a98235'], '#8f7034', 0.5); P.FLOORS.green = rows(['#5f7f3a', '#769a48', '#4e6b31', '#8aab58'], '#4a4a2a', 0.62); P.FLOORS.plough = rows(null, '#5f4830', 0.4); P.FLOORS.snowy = rows(null, '#d3dce3', 0.4);
  P.FLOORS.ruin = (c, b, C, R) => { P.FLOORS.stone(c, b, C, R, ['#7f786a', '#8a8374', '#736c5f', '#958d7d']); for (let i = 0; i < (b[2] - b[0]) * (b[3] - b[1]) * 0.9; i++) { c.fillStyle = ['#4f6034', '#5f7040', '#6d7d4a'][(R() * 3) | 0]; c.globalAlpha = 0.35 + R() * 0.45; c.beginPath(); c.ellipse((b[0] + R() * (b[2] - b[0])) * C, (b[1] + R() * (b[3] - b[1])) * C, C * (0.1 + R() * 0.45), C * (0.08 + R() * 0.22), R() * 3, 0, TAU); c.fill(); } c.globalAlpha = 1; };
  Object.assign(P.FLOORP, { crop: [], green: [], plough: [], snowy: [], ruin: [] });

  /* ---------- правка рукой ---------- */
  /* какое дерево растёт на этой земле */
  P.treeOf = f => { const { g, s } = f.land || {}; return g === 'snow' ? 'fir' : g === 'sand' ? 'palm' : g === 'rock' ? 'pine' : g === 'mud' ? 'moss' : s === 'autumn' ? 'autumn' : s === 'winter' ? 'fir' : ''; };
  P.setSeason = (f, s) => {                  // листва, хвоя и кусты меняются вместе с землёй
    f.land.s = s; const leaf = { summer: '', autumn: 'autumn', winter: 'bare' }, need = { summer: 'pine', autumn: 'pine', winter: 'fir' }, bush = { summer: '', autumn: 'autumn', winter: 'snow' }; f.things.forEach(q => { const v = q.k === 'bush' ? bush[s] : q.k !== 'tree' ? null : ['pine', 'fir'].includes(q.v) ? need[s] : ['palm', 'dead', 'moss'].includes(q.v) ? null : leaf[s]; if (v === null) return; if (v) q.v = v; else delete q.v; });
    f.areas.forEach(a => { if (s === 'winter' && ['crop', 'green', 'plough'].includes(a.f)) { a.f0 = a.f; a.f = 'snowy'; } else if (s !== 'winter' && a.f === 'snowy') { a.f = a.f0 || 'plough'; delete a.f0; } });
  };
  P.setTime = (f, t) => { f.light = { day: 'bright', dusk: 'dim', night: 'dark' }[t]; f.dim = f.yard || f.sky ? { day: 0, dusk: 0.3, night: 0.56 }[t] : { day: 0, dusk: 0.36, night: 0.66 }[t]; f.lights = f.lights.filter(q => !q.lamp); if (t !== 'day') f.things.forEach(q => { if (q.k === 'lantern' && !f.lights.some(z => Math.hypot(z.x - q.x, z.y - q.y) < 0.7)) f.lights.push({ i: P.next(f), x: q.x, y: q.y, r: 6, c: '#ffb45e', h: 1, lamp: 1 }); }); };          // стемнело — фонари зажглись
  P.timeOf = f => ({ dim: 'dusk', dark: 'night' })[f.light] || 'day';
  P.addRoad = (f, pts, k, w) => { const p = P.slim(pts, 0.35).map(q => [Math.round(q[0] * 10) / 10, Math.round(q[1] * 10) / 10]), out = (a, b) => { const n = a.slice(); [f.W, f.H].forEach((m, i) => { if (a[i] < 1.2 && b[i] > a[i]) n[i] = -1.5; else if (a[i] > m - 1.2 && b[i] < a[i]) n[i] = m + 1.5; }); return n; }; if (p.length > 1) { p[0] = out(p[0], p[1]); p[p.length - 1] = out(p[p.length - 1], p[p.length - 2]); } const q = { i: P.next(f), p, w, k }; (f.roads = f.roads || []).push(q); return q; };
  const keyed = c => new Map(c.map(q => [q[1] * 1000 + q[0], q]));
  P.addSolid = (f, c) => { const m = keyed(P.pairs(f.solid || [])); c.forEach(q => m.set(q[1] * 1000 + q[0], q)); f.solid = P.flat([...m.values()]); const on = keyed(c); f.things = f.things.filter(q => !on.has(Math.floor(q.y) * 1000 + Math.floor(q.x))); for (const k in f.zones) f.zones[k] = P.flat(P.pairs(f.zones[k]).filter(q => !on.has(q[1] * 1000 + q[0]))); };
  P.clearLand = (f, c) => { const on = keyed(c), out = q => !on.has(Math.floor(q.y) * 1000 + Math.floor(q.x)); f.solid = P.flat(P.pairs(f.solid || []).filter(q => !on.has(q[1] * 1000 + q[0]))); f.things = f.things.filter(q => q.k === 'bridge' || out(q)); f.lights = f.lights.filter(out); };
  P.addWood = (f, c, R, v) => { const on = keyed(c), L = f.things.filter(q => q.k === 'tree' || q.k === 'bush'); let n = 0; for (let t = 0; t < c.length * 5; t++) { const q = c[(R() * c.length) | 0], x = q[0] + R(), y = q[1] + R(), s = 0.95 + R() * 0.75; if (!on.has(Math.floor(y) * 1000 + Math.floor(x)) || P.solidAt(f, x, y) || P.roadAt(f, x, y, s * 0.55) || L.some(t2 => Math.hypot(t2.x - x, t2.y - y) < (t2.s + s) * 0.55)) continue; const o = { k: 'tree', x: Math.round(x * 10) / 10, y: Math.round(y * 10) / 10, a: 0, s: Math.round(s * 100) / 100, v }; f.things.push(o); L.push(o); n++; } return n; };
  P.solidAt = (f, x, y) => { const X = Math.floor(x), Y = Math.floor(y), s = f.solid || []; for (let i = 0; i < s.length; i += 2) if (s[i] === X && s[i + 1] === Y) return true; return false; };
})();
