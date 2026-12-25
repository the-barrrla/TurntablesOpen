/* Рисование плана: PLAN.paint(этаж, план, {C, dark}) → холст. C — точек на клетку.
   dark — доля темноты: на поле её гуще делает само поле (туман и свет), поэтому картинка поля светлее, чем в редакторе.
   Два вида: 'color' — камень, вода, тени и свет факелов, который упирается в стены; 'old' — бумага, перо и штриховка.
   Чего игрокам видеть нельзя (потайные двери, ловушки, клад, враги), на картинке нет: это рисует редактор поверх, а на поле — само поле.
   Поверхности — P.FLOORS, местность вокруг (для дорог, домов, кораблей) — P.GROUNDS: соседние файлы дописывают свои. */
(() => {
  'use strict';
  const P = window.PLAN, TAU = Math.PI * 2, { clamp } = P;
  const mk = (w, h) => { const m = document.createElement('canvas'); m.width = Math.max(1, Math.round(w)); m.height = Math.max(1, Math.round(h)); return [m, m.getContext('2d')]; };
  P.mk = mk;
  const INK = '#1c1814', PAPER = '#fffdf6', SHEET = '#f3ecda';

  /* ---------- краски ---------- */
  P.SKINS = {
    mix: { floor: 'stone', p: ['#6f665b', '#776d61', '#675e54', '#7d7367'], edge: '#8b8073', rock: '#211c19', dim: 0.5 },
    crypt: { floor: 'stone', p: ['#61645c', '#696c63', '#595d56', '#70736a'], edge: '#7d8076', rock: '#1a1c1a', dim: 0.54 },
    prison: { floor: 'stone', p: ['#5d5a57', '#65625f', '#54524f', '#6c6965'], edge: '#787470', rock: '#19181a', dim: 0.52 },
    temple: { floor: 'marble', p: ['#9a907c', '#a79c86', '#8b8270', '#b3a88f'], edge: '#b0a48a', rock: '#241e18', dim: 0.46 },
    mine: { floor: 'dirt', p: ['#6b5239', '#745a40', '#5f4832', '#7d6247'], edge: '#80664a', rock: '#1f1712', dim: 0.52 },
    lair: { floor: 'dirt', p: ['#5f5a45', '#66614b', '#55513e', '#6d6850'], edge: '#7d7558', rock: '#1a1a14', dim: 0.5 },
    cave: { floor: 'dirt', p: ['#5f5a4b', '#646050', '#595544', '#6a6554'], edge: '#8a8069', rock: '#1b1917', dim: 0.52 },
    road: { floor: 'dirt', p: ['#6b5239', '#745a40', '#5f4832', '#7d6247'], edge: '#8f887b', rock: '#1f1712', dim: 0 },
  };
  P.skin = plan => P.SKINS[plan.theme] || P.SKINS[plan.kind] || P.SKINS.mix;

  /* ---------- пути ---------- */
  const len = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  /* частые точки сглаживаем (неровный камень), дальние углы оставляем острыми */
  P.path = (loops, C) => {
    const p = new Path2D();
    for (const l of loops) { const n = l.length; let on = 0; for (let i = 0; i < n; i++) { const a = l[(i + n - 1) % n], q = l[i], b = l[(i + 1) % n], soft = len(a, q) < 0.9 && len(q, b) < 0.9, m = [(q[0] + b[0]) / 2, (q[1] + b[1]) / 2]; if (!on) { p.moveTo(((a[0] + q[0]) / 2) * C, ((a[1] + q[1]) / 2) * C); on = 1; } if (soft) p.quadraticCurveTo(q[0] * C, q[1] * C, m[0] * C, m[1] * C); else { p.lineTo(q[0] * C, q[1] * C); p.lineTo(m[0] * C, m[1] * C); } } p.closePath(); }
    return p;
  };
  P.shape = (s, C) => { const p = new Path2D(); if (s.t === 'rect') p.rect(s.x * C, s.y * C, s.w * C, s.h * C); else if (s.t === 'round') p.arc(s.x * C, s.y * C, s.r * C, 0, TAU); else if (s.t === 'poly') { s.p.forEach((q, i) => (i ? p.lineTo(q[0] * C, q[1] * C) : p.moveTo(q[0] * C, q[1] * C))); p.closePath(); } else for (let i = 0; i < s.c.length; i += 2) p.rect(s.c[i] * C - 0.5, s.c[i + 1] * C - 0.5, C + 1, C + 1); return p; };
  /* пятно из клеток с мягким неровным краем: вода, провал */
  /* край пятна из клеток; под открытым небом пятно у края карты продолжается за край, иначе там была бы кромка */
  P.ring = (f, cells, salt = 0, e = 0.6) => {
    const g = f.base === 'rock' ? 0 : 2, more = (v, n) => (!g ? [v] : v === 0 ? [-2, -1, 0] : v === n - 1 ? [v, v + 1, v + 2] : [v]), c = []; for (let i = 0; i < cells.length; i += 2) for (const x of more(cells[i], f.W)) for (const y of more(cells[i + 1], f.H)) c.push(x + g, y + g);
    return P.trace(P.mask({ W: f.W + 2 * g, H: f.H + 2 * g, seed: (f.seed || 1) + salt, areas: [{ s: { t: 'cells', c }, r: 1 }], cut: [] }), e).map(p => (g ? p.map(q => [q[0] - g, q[1] - g]) : p));
  };
  P.pool = (f, cells, C, salt) => P.path(P.ring(f, cells, salt), C);

  /* ---------- поверхности: рисуют весь прямоугольник, лишнее срезает вызвавший ---------- */
  const spots = (c, W, H, R, n, cols, a, b, al) => { for (let i = 0; i < n; i++) { c.globalAlpha = al * (0.4 + R() * 0.6); c.fillStyle = cols[(R() * cols.length) | 0]; const r = a + R() * (b - a); c.beginPath(); c.ellipse(R() * W, R() * H, r, r * (0.45 + R() * 0.5), R() * 3, 0, TAU); c.fill(); } c.globalAlpha = 1; };
  P.spots = spots;
  P.FLOORS = {
    stone(c, b, C, R, p) {
      for (let y = b[1]; y < b[3]; y++) for (let x = b[0]; x < b[2]; x++) {
        const X = x * C, Y = y * C, n = R(), cut = n < 0.2 ? [[0, 0, 0.5, 1], [0.5, 0, 0.5, 1]] : n < 0.38 ? [[0, 0, 1, 0.5], [0, 0.5, 1, 0.5]] : [[0, 0, 1, 1]];
        for (const [u, v, w, h] of cut) { c.fillStyle = p[(R() * p.length) | 0]; c.fillRect(X + u * C, Y + v * C, w * C, h * C); c.fillStyle = 'rgba(255,245,225,.09)'; c.fillRect(X + u * C + C * 0.04, Y + v * C + C * 0.04, w * C - C * 0.08, C * 0.035); c.strokeStyle = 'rgba(20,14,10,.5)'; c.lineWidth = C * 0.045; c.strokeRect(X + u * C, Y + v * C, w * C, h * C); }
        if (n > 0.88) { c.strokeStyle = 'rgba(15,10,8,.55)'; c.lineWidth = C * 0.03; c.beginPath(); c.moveTo(X + R() * C, Y); c.lineTo(X + (0.2 + R() * 0.6) * C, Y + C * (0.3 + R() * 0.3)); c.lineTo(X + R() * C, Y + C); c.stroke(); }
      }
      const W = (b[2] - b[0]) * C, H = (b[3] - b[1]) * C; c.save(); c.translate(b[0] * C, b[1] * C); spots(c, W, H, R, ((b[2] - b[0]) * (b[3] - b[1])) | 0, ['#000', '#fff3dc', '#241c12'], C * 0.05, C * 0.9, 0.09); c.restore();
    },
    marble(c, b, C, R, p) { for (let y = b[1]; y < b[3]; y++) for (let x = b[0]; x < b[2]; x++) { const X = x * C, Y = y * C; c.fillStyle = (x + y) % 2 ? p[(R() * 2) | 0] : p[2 + ((R() * 2) | 0)]; c.fillRect(X, Y, C, C); c.strokeStyle = 'rgba(60,45,25,.4)'; c.lineWidth = C * 0.03; c.strokeRect(X, Y, C, C); if (R() < 0.3) { c.strokeStyle = 'rgba(255,250,235,.22)'; c.lineWidth = C * 0.025; c.beginPath(); c.moveTo(X + R() * C, Y + C * 0.05); c.quadraticCurveTo(X + R() * C, Y + C * 0.5, X + R() * C, Y + C * 0.95); c.stroke(); } } },
    dirt(c, b, C, R, p) { const w = b[2] - b[0], h = b[3] - b[1], W = w * C, H = h * C; c.fillStyle = p[0]; c.fillRect(b[0] * C, b[1] * C, W, H); c.save(); c.translate(b[0] * C, b[1] * C); spots(c, W, H, R, w * h * 4, [...p, '#2e2a20', '#9b937a'], C * 0.08, C * 0.75, 0.2); spots(c, W, H, R, w * h * 0.8, ['#3c372b', '#8d866f'], C * 0.03, C * 0.09, 0.9); c.restore(); },
    wood(c, b, C, R, p) { for (let y = b[1]; y < b[3]; y += 0.5) { let x = b[0] - R() * 3; while (x < b[2]) { const l = 2 + R() * 3; c.fillStyle = p[(R() * p.length) | 0]; c.fillRect(x * C, y * C, l * C, C * 0.5); c.strokeStyle = 'rgba(35,18,8,.6)'; c.lineWidth = C * 0.03; c.strokeRect(x * C, y * C, l * C, C * 0.5); c.strokeStyle = 'rgba(40,20,8,.16)'; c.beginPath(); for (let k = 0; k < 2; k++) { const v = y + 0.12 + R() * 0.28; c.moveTo((x + 0.1) * C, v * C); c.lineTo((x + l - 0.1) * C, (v + R() * 0.04) * C); } c.stroke(); c.fillStyle = 'rgba(20,10,4,.5)'; for (const u of [0.1, l - 0.1]) { c.beginPath(); c.arc((x + u) * C, (y + 0.25) * C, C * 0.025, 0, TAU); c.fill(); } x += l; } } },
    brick(c, b, C, R, p) { for (let y = b[1] * 3; y < b[3] * 3; y++) for (let x = b[0] - (y % 2 ? 0.33 : 0); x < b[2]; x += 0.66) { c.fillStyle = p[(R() * p.length) | 0]; c.fillRect(x * C, (y / 3) * C, 0.66 * C, C / 3); c.strokeStyle = 'rgba(16,14,10,.5)'; c.lineWidth = C * 0.03; c.strokeRect(x * C, (y / 3) * C, 0.66 * C, C / 3); } },
    grass(c, b, C, R, p) { const w = b[2] - b[0], h = b[3] - b[1], W = w * C, H = h * C; c.fillStyle = p[0]; c.fillRect(b[0] * C, b[1] * C, W, H); c.save(); c.translate(b[0] * C, b[1] * C); spots(c, W, H, R, w * h * 2, p, C * 0.2, C * 1.3, 0.35); c.lineCap = 'round'; for (let i = 0; i < w * h * 5; i++) { c.strokeStyle = p[(R() * p.length) | 0]; c.globalAlpha = 0.75; c.lineWidth = C * 0.035; const x = R() * W, y = R() * H; c.beginPath(); c.moveTo(x, y); c.lineTo(x + (R() - 0.5) * C * 0.14, y - C * (0.1 + R() * 0.12)); c.stroke(); } c.globalAlpha = 1; c.restore(); },
  };
  const WOOD = ['#8a6038', '#926740', '#815833', '#996d44'];
  P.FLOORP = { wood: WOOD, stone: P.SKINS.mix.p, marble: P.SKINS.temple.p, dirt: P.SKINS.mine.p, brick: ['#63604f', '#6b6756', '#5a5748', '#716c5a'], grass: ['#5d6b3a', '#66753f', '#536134', '#728247'], hay: ['#a08546', '#ab9050', '#957a3e', '#b59a58'] };
  P.FLOORS.hay = P.FLOORS.grass;
  P.GROUNDS = {
    rock(c, W, H, C, R, sk) { c.fillStyle = sk.rock; c.fillRect(0, 0, W, H); spots(c, W, H, R, 1500, ['#ffebd2', '#000', '#000'], C * 0.15, C * 1.4, 0.055); },
    ground(c, W, H, C, R) { P.FLOORS.grass(c, [0, 0, Math.ceil(W / C), Math.ceil(H / C)], C, R, P.FLOORP.grass); },
  };

  /* ---------- свет: из каждого источника — видимый кусок, дальше стены ---------- */
  P.sight = (x, y, r, walls) => {
    const near = walls.filter(w => P.seg(x, y, w[0], w[1], w[2], w[3])[0] < r), A = []; for (let i = 0; i < 28; i++) A.push((i * TAU) / 28); for (const w of near) for (const k of [0, 2]) { const a = Math.atan2(w[k + 1] - y, w[k] - x); A.push(a - 1e-4, a, a + 1e-4); }
    return A.map(a => (a + TAU) % TAU).sort((a, b) => a - b).map(a => { const ux = Math.cos(a), uy = Math.sin(a); let d = r; for (const [ax, ay, bx, by] of near) { const sx = bx - ax, sy = by - ay, det = ux * sy - uy * sx; if (Math.abs(det) < 1e-9) continue; const t = ((ax - x) * sy - (ay - y) * sx) / det, u = ((ax - x) * uy - (ay - y) * ux) / det; if (t > 0 && t < d && u > -1e-6 && u < 1 + 1e-6) d = t; } return [x + ux * d, y + uy * d]; });
  };
  function light(c, f, C, dim, walls) {
    const S = Math.min(C, 11), [n, k] = mk(f.W * S, f.H * S), [m, g] = mk(f.W * S, f.H * S); k.fillStyle = `rgba(8,10,24,${dim})`; k.fillRect(0, 0, n.width, n.height); k.globalCompositeOperation = 'destination-out'; g.globalCompositeOperation = 'lighter';
    const block = walls.filter(w => w[4] === 'wall' || w[4] === 'secret').concat(f.doors.filter(d => !['arch', 'grate', 'window'].includes(d.k)).map(P.ends));
    for (const q of f.lights) {
      const p = P.sight(q.x, q.y, q.r, block), one = (t, stops) => { const e = t.createRadialGradient(q.x * S, q.y * S, 0, q.x * S, q.y * S, q.r * S); stops.forEach(([a, b]) => e.addColorStop(a, b)); t.fillStyle = e; t.beginPath(); p.forEach((v, i) => (i ? t.lineTo(v[0] * S, v[1] * S) : t.moveTo(v[0] * S, v[1] * S))); t.closePath(); t.fill(); };
      one(k, [[0, 'rgba(0,0,0,.95)'], [0.45, 'rgba(0,0,0,.7)'], [1, 'rgba(0,0,0,0)']]); one(g, [[0, (q.c || '#ffb45e') + 'b0'], [0.55, (q.c || '#ffb45e') + '48'], [1, (q.c || '#ffb45e') + '00']]);
    }
    c.imageSmoothingEnabled = true; c.imageSmoothingQuality = 'high'; const W = f.W * C, H = f.H * C; c.drawImage(n, 0, 0, W, H); c.globalCompositeOperation = 'soft-light'; c.drawImage(m, 0, 0, W, H); c.globalCompositeOperation = 'lighter'; c.globalAlpha = 0.13; c.drawImage(m, 0, 0, W, H); c.globalAlpha = 1; c.globalCompositeOperation = 'source-over';
  }
  function flame(c, x, y, C, col) { const r = C * 0.36, g = c.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, '#fff6d6'); g.addColorStop(0.32, col || '#ffc04a'); g.addColorStop(1, (col || '#ff8a2a') + '00'); c.fillStyle = g; c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill(); }

  /* ---------- лестницы, двери, внутренние стены ---------- */
  function ladder(c, q, C, pen) {            // люк наверху и скобы в стене: видно светлый круг и перекладины
    c.save(); c.translate((q.x + q.w / 2) * C, (q.y + q.h / 2) * C); c.scale(C, C); const g = c.createRadialGradient(0, 0, 0.05, 0, 0, 0.46); g.addColorStop(0, pen ? PAPER : '#f4f1dc'); g.addColorStop(1, pen ? PAPER : '#a7b3c4'); if (!pen) { c.shadowColor = 'rgba(200,215,255,.8)'; c.shadowBlur = C * 0.5; } c.beginPath(); c.arc(0, 0, 0.44, 0, TAU); c.fillStyle = g; c.fill(); c.shadowColor = 'transparent'; c.lineWidth = 0.07; c.strokeStyle = pen ? INK : '#2a2620'; c.stroke();
    c.strokeStyle = pen ? INK : '#4a3520'; c.lineWidth = 0.075; c.beginPath(); for (const x of [-0.18, 0.18]) { c.moveTo(x, -0.38); c.lineTo(x, 0.38); } for (let y = -0.26; y < 0.3; y += 0.17) { c.moveTo(-0.18, y); c.lineTo(0.18, y); } c.stroke(); c.restore();
  }
  function stair(c, q, C, pen, wood) {
    if (q.v === 'ladder') return ladder(c, q, C, pen);
    c.save(); c.translate(q.x * C, q.y * C); const w = q.w * C, h = q.h * C, n = Math.max(4, Math.round((q.h / 2) * 6)), up = q.d === 'up';
    if (!pen) { c.shadowColor = 'rgba(0,0,0,.6)'; c.shadowBlur = C * 0.2; } c.fillStyle = pen ? PAPER : '#7d7367'; c.fillRect(0, 0, w, h); c.shadowColor = 'transparent';
    for (let i = 0; i < n; i++) { const t = i / (n - 1), y = (h * i) / n; if (!pen) { const v = up ? 176 - t * 60 : 130 - t * 112; c.fillStyle = `rgb(${v | 0},${(v * (wood ? 0.74 : 0.92)) | 0},${(v * (wood ? 0.46 : 0.82)) | 0})`; c.fillRect(0, y, w, h / n + 1); c.fillStyle = 'rgba(0,0,0,.35)'; c.fillRect(0, y + h / n - C * 0.05, w, C * 0.05); } else { const s = up ? 0 : t * w * 0.28; c.strokeStyle = INK; c.lineWidth = C * 0.05; c.beginPath(); c.moveTo(s, y); c.lineTo(w - s, y); c.stroke(); } }
    c.strokeStyle = pen ? INK : '#17110d'; c.lineWidth = C * 0.07; c.strokeRect(0, 0, w, h); c.restore();
  }
  P.door = (c, d, C, pen) => {
    c.save(); c.translate(d.x * C, d.y * C); c.rotate(d.a || 0); c.scale(C, C); const w = d.w || 1, st = pen ? INK : '#0f0b08'; c.lineWidth = 0.06; c.strokeStyle = st;
    if (d.k === 'grate') { c.strokeStyle = pen ? INK : '#8b919c'; c.lineWidth = 0.07; c.beginPath(); c.moveTo(-w / 2, 0); c.lineTo(w / 2, 0); for (let i = -w / 2 + 0.12; i < w / 2; i += 0.19) { c.moveTo(i, -0.13); c.lineTo(i, 0.13); } c.stroke(); }
    else if (d.k !== 'arch' && d.k !== 'secret' && d.k !== 'window') {
      if (!pen) { c.shadowColor = 'rgba(0,0,0,.6)'; c.shadowBlur = 0.2 * C; } c.fillStyle = pen ? PAPER : d.k === 'lock' ? '#6b4522' : '#a06f38'; c.beginPath(); c.rect(-w / 2, -0.15, w, 0.3); c.fill(); c.shadowColor = 'transparent'; c.stroke();
      if (!pen) { c.fillStyle = '#3a2412'; for (const u of [-w / 2 + 0.16, w / 2 - 0.22]) c.fillRect(u, -0.15, 0.07, 0.3); } if (w > 1.4) { c.beginPath(); c.moveTo(0, -0.15); c.lineTo(0, 0.15); c.stroke(); }
      if (d.k === 'lock') { c.fillStyle = pen ? INK : '#e6bb55'; c.beginPath(); c.arc(0, 0, 0.1, 0, TAU); c.fill(); }
    }
    c.restore();
  };
  /* глухой кусок на месте потайной двери: выглядит стеной */
  const plug = (d, C) => { const p = new Path2D(), c = Math.cos(d.a || 0), s = Math.sin(d.a || 0), w = (d.w || 1) / 2 + 0.02, h = 0.2, q = (u, v) => [(d.x + u * c - v * s) * C, (d.y + u * s + v * c) * C]; [q(-w, -h), q(w, -h), q(w, h), q(-w, h)].forEach((v, i) => (i ? p.lineTo(v[0], v[1]) : p.moveTo(v[0], v[1]))); p.closePath(); return p; };
  function inner(c, f, C, pen, sk) {         // стены, проведённые отрезками: у дома — все
    const L = []; for (const w of f.walls) for (const s of P.minus(w, f.doors.filter(d => d.k !== 'secret'))) L.push([...s, w[4] || 'wall']); f.doors.forEach(d => { if (d.k === 'window') L.push([...P.ends(d), 'window']); }); if (!L.length) return;
    const run = (kinds, col, w, sh) => { const Z = L.filter(q => kinds.includes(q[4])); if (!Z.length) return; c.save(); if (sh && !pen) { c.shadowColor = 'rgba(0,0,0,.65)'; c.shadowBlur = C * 0.28; c.shadowOffsetX = C * 0.08; c.shadowOffsetY = C * 0.14; } c.strokeStyle = col; c.lineWidth = w * C; c.lineCap = 'square'; c.beginPath(); Z.forEach(q => { c.moveTo(q[0] * C, q[1] * C); c.lineTo(q[2] * C, q[3] * C); }); c.stroke(); c.restore(); };
    const t = f.thick || 0.3; run(['wall', 'window', 'secret'], pen ? INK : '#1a120c', t + 0.08, 1); run(['wall', 'secret'], pen ? '#6a6052' : f.wallc || sk.edge, t - 0.02); run(['low'], pen ? INK : '#2a1c10', 0.24, 1); run(['low'], pen ? PAPER : f.lowc || '#8a6236', 0.14);
    run(['window'], pen ? PAPER : '#a9d3dc', t - 0.1); run(['grate'], pen ? INK : '#8b919c', 0.1, 1);
  }

  /* ---------- вода, провалы, завалы ---------- */
  function wet(c, f, C, R, pen) {
    const W = f.W * C, H = f.H * C, can = f.canals?.length ? P.canalCells(f) : 0, z = f.ground === 'sea' ? { ...f.zones, deep: null } : !can ? f.zones : { ...f.zones, ...Object.fromEntries(['water', 'deep', 'rough'].map(k => [k, P.flat(P.pairs(f.zones[k] || []).filter(q => !can.has(q[1] * f.W + q[0])))])) }, waves = (p, n, col) => { c.save(); c.clip(p); c.strokeStyle = col; c.lineWidth = C * 0.05; c.lineCap = 'round'; c.beginPath(); for (let i = 0; i < n; i++) { const x = R() * W, y = R() * H, l = C * (0.35 + R() * 0.35); c.moveTo(x, y); c.quadraticCurveTo(x + l / 2, y - l * 0.35, x + l, y); } c.stroke(); c.restore(); };
    if (z.rough?.length && !pen) { const p = P.pool(f, z.rough, C, 3); c.save(); c.clip(p); c.fillStyle = f.roughc || 'rgba(30,24,18,.35)'; c.fillRect(0, 0, W, H); c.restore(); }
    if (z.ice?.length) { const p = P.pool(f, z.ice, C, 21); if (pen) { c.lineWidth = C * 0.05; c.strokeStyle = INK; c.stroke(p); c.save(); c.clip(p); c.globalAlpha = 0.5; } else { c.save(); c.shadowColor = 'rgba(70,100,130,.6)'; c.shadowBlur = C * 0.4; c.fillStyle = 'rgba(158,196,216,.92)'; c.fill(p); c.restore(); c.save(); c.clip(p); P.spots(c, W, H, R, f.W * f.H * 0.4, ['#e9f6fb', '#7fa9c0'], C * 0.3, C * 1.6, 0.16); } c.strokeStyle = pen ? INK : 'rgba(250,254,255,.75)'; c.lineWidth = C * 0.035; c.beginPath(); P.pairs(z.ice).forEach(q => { if (R() > 0.3) return; let x = (q[0] + R()) * C, y = (q[1] + R()) * C, a = R() * TAU; c.moveTo(x, y); for (let k = 0; k < 3; k++) { a += (R() - 0.5) * 1.2; x += Math.cos(a) * C * 0.6; y += Math.sin(a) * C * 0.6; c.lineTo(x, y); } }); c.stroke(); c.restore(); }
    if (z.water?.length) { const p = P.pool(f, z.water, C, 5); if (pen) { c.save(); c.clip(p); c.strokeStyle = INK; c.lineWidth = C * 0.03; c.globalAlpha = 0.75; c.beginPath(); for (let y = 0; y < H; y += C * 0.34) for (let x = 0; x < W; x += C * 1.2) { const o = R() * C; c.moveTo(x + o, y); c.quadraticCurveTo(x + o + C * 0.25, y - C * 0.12, x + o + C * 0.5, y); } c.stroke(); c.restore(); c.strokeStyle = INK; c.lineWidth = C * 0.05; c.stroke(p); } else { c.lineWidth = C * 0.22; c.strokeStyle = 'rgba(40,32,20,.45)'; c.stroke(p); c.fillStyle = f.waterc || 'rgba(38,92,110,.8)'; c.fill(p); waves(p, f.W * f.H * 0.5, 'rgba(180,225,235,.38)'); if (f.surf) { c.save(); c.clip(p); for (const [w, a] of [[2.6, 0.12], [1.3, 0.16], [0.45, 0.6]]) { c.lineWidth = w * C; c.strokeStyle = `rgba(255,255,250,${a})`; c.stroke(p); } c.restore(); } c.lineWidth = C * 0.05; c.strokeStyle = 'rgba(200,235,240,.35)'; c.stroke(p); } }
    if (z.deep?.length) { const p = P.pool(f, z.deep, C, 9); if (pen) { c.save(); c.clip(p); c.fillStyle = 'rgba(28,24,20,.2)'; c.fillRect(0, 0, W, H); c.restore(); } else { c.save(); c.shadowColor = 'rgba(8,30,44,.9)'; c.shadowBlur = C * 0.6; c.fillStyle = f.deepc || 'rgba(14,48,66,.72)'; c.fill(p); c.restore(); waves(p, f.W * f.H * 0.3, 'rgba(150,205,225,.25)'); } }
    if (can) P.canals(c, f, C, R, pen);
    if (z.pit?.length) { const p = P.pool(f, z.pit, C, 13); if (pen) { c.save(); c.clip(p); c.fillStyle = INK; c.fillRect(0, 0, W, H); c.restore(); } else { c.fillStyle = '#050406'; c.fill(p); c.save(); c.clip(p); for (const [w, col] of [[0.9, 'rgba(70,58,46,.5)'], [0.5, 'rgba(96,82,66,.7)'], [0.2, 'rgba(140,124,102,.9)']]) { c.lineWidth = w * C; c.strokeStyle = col; c.stroke(p); } c.restore(); c.lineWidth = C * 0.06; c.strokeStyle = '#0c0907'; c.stroke(p); } }
  }

  /* ---------- целиком ---------- */
  P.paint = (f, plan, o = {}) => {
    const C = o.C || 40, W = f.W * C, H = f.H * C, [cv, c] = mk(W, H), R = P.rand((f.seed || 1) + 9), pen = (o.look || plan.look) === 'old' ? { ink: INK, paper: PAPER } : 0, sk = P.skin(plan), E = P.edge(f), path = P.path(E.fine, C), rock = f.base === 'rock', walls = P.walls(f), plugs = f.doors.filter(d => d.k === 'secret' && rock).map(d => plug(d, C)), flat = f.things.filter(q => PLANT.FLAT.has(q.k)), solid = f.things.filter(q => !PLANT.FLAT.has(q.k)).sort((a, b) => (a.k === 'tree') - (b.k === 'tree') || a.y - b.y);
    if (pen) return old();
    (P.GROUNDS[f.ground] || P.GROUNDS[rock ? 'rock' : 'ground'])(c, W, H, C, R, sk, f, plan); P.pave?.(c, W, H, C, R, f);
    const floor = (t, a, clip) => { const k = a ? a.f : f.floor || sk.floor, b = a ? P.box(a.s).map((v, i) => clamp(i < 2 ? Math.floor(v) : Math.ceil(v), 0, i % 2 ? f.H : f.W)) : [0, 0, f.W, f.H]; t.save(); t.clip(clip); (P.FLOORS[k] || P.FLOORS.stone)(t, b, C, R, !a && !f.floor ? sk.p : P.FLOORP[k] || sk.p); t.restore(); };
    if (rock) {                              // камень вокруг: тень, кладка по краю, тёмная линия
      c.lineJoin = 'round'; for (const [w, col] of sk.floor === 'dirt' ? [[2.6, 'rgba(120,105,80,.16)'], [1.9, 'rgba(120,105,80,.2)'], [1.2, 'rgba(0,0,0,.35)'], [0.85, sk.edge]] : [[1.5, 'rgba(0,0,0,.32)'], [1.05, 'rgba(0,0,0,.5)'], [0.72, sk.edge]]) { c.lineWidth = w * C; c.strokeStyle = col; c.stroke(path); }
      if (sk.floor !== 'dirt') { c.save(); c.setLineDash([C * 0.05, C * 0.62]); c.lineWidth = C * 0.7; c.strokeStyle = 'rgba(20,14,10,.5)'; c.stroke(path); c.restore(); } c.lineWidth = C * 0.72; c.strokeStyle = 'rgba(0,0,0,.18)'; c.stroke(path); c.lineWidth = C * 0.16; c.strokeStyle = '#120d0a'; c.stroke(path);
    }
    if (f.areas.length) { if (rock || f.floor) floor(c, null, path); f.areas.forEach(a => { if (a.f) floor(c, a, a.r && a.s.t === 'cells' ? P.pool(f, a.s.c, C, a.i) : P.shape(a.s, C)); }); }
    c.save(); if (rock) c.clip(path); else if (f.low) c.clip(P.shape({ t: 'poly', p: P.pairs(f.hull[0].p) }, C)); wet(c, f, C, R, 0); flat.forEach(q => PLANT.draw(c, q, C, 0)); P.cliffs?.(c, f, C, R, 0); P.roofs?.(c, f, C, R, 0); f.stairs.forEach(q => stair(c, q, C, 0, f.stairc)); solid.forEach(q => PLANT.draw(c, q, C, 0));
    if (rock) { c.shadowColor = 'rgba(0,0,0,.9)'; c.shadowBlur = C * 0.42; c.shadowOffsetX = C * 0.1; c.shadowOffsetY = C * 0.2; c.lineWidth = C * 0.14; c.strokeStyle = '#120d0a'; c.stroke(path); c.stroke(path); } c.restore();
    plugs.forEach(p => { c.save(); c.shadowColor = 'rgba(0,0,0,.8)'; c.shadowBlur = C * 0.3; c.fillStyle = sk.edge; c.fill(p); c.restore(); c.lineWidth = C * 0.07; c.strokeStyle = '#120d0a'; c.stroke(p); }); inner(c, f, C, 0, sk); f.doors.forEach(d => P.door(c, d, C, 0));
    if (P.OVER?.[plan.kind]) P.OVER[plan.kind](c, f, C, R, plan);
    const dim = plan.dark === 0 ? 0 : (f.dim ?? sk.dim) * (o.dark ?? 1); if (dim > 0) light(c, f, C, dim, walls); f.lights.forEach(q => { if (!q.h) flame(c, q.x * C, q.y * C, C, q.c); }); return cv;

    function old() {
      c.fillStyle = SHEET; c.fillRect(0, 0, W, H); spots(c, W, H, R, 260, ['#d9c79a', '#fff8e6'], C * 0.4, C * 3, 0.12); const { m, W: mw, H: mh } = E.mask, on = (x, y) => { const X = (x / C) * P.Q | 0, Y = (y / C) * P.Q | 0; return X >= 0 && Y >= 0 && X < mw && Y < mh && m[Y * mw + X]; }, st = C * 0.42;
      if (rock) { c.strokeStyle = INK; c.lineWidth = Math.max(0.8, C * 0.045); c.lineCap = 'round'; for (let y = -st; y < H + st; y += st) for (let x = -st; x < W + st; x += st) { const px = x + R() * st, py = y + R() * st; let near = on(px, py); for (let k = 0; k < 16 && !near; k++) { const a = (k * TAU) / 8, r = C * (k < 8 ? 0.45 : 0.85); near = on(px + Math.cos(a) * r, py + Math.sin(a) * r); } if (!near) continue; const a = R() * Math.PI, l = C * (0.28 + R() * 0.12); c.save(); c.translate(px, py); c.rotate(a); c.beginPath(); for (let k = -1.5; k <= 1.5; k++) { c.moveTo(-l + R() * 3, k * C * 0.13); c.lineTo(l - R() * 3, k * C * 0.13); } c.stroke(); c.restore(); } c.lineJoin = 'round'; c.lineWidth = C * 0.24; c.strokeStyle = INK; c.stroke(path); }
      if (f.areas.length) { c.fillStyle = PAPER; c.fill(path); }
      c.save(); if (rock) c.clip(path); c.strokeStyle = 'rgba(40,30,20,.24)'; c.lineWidth = 1; c.setLineDash([C * 0.08, C * 0.17]); c.beginPath(); for (let x = 1; x < f.W; x++) { c.moveTo(x * C, 0); c.lineTo(x * C, H); } for (let y = 1; y < f.H; y++) { c.moveTo(0, y * C); c.lineTo(W, y * C); } c.stroke(); c.setLineDash([]); if (!rock) { P.PENS?.[f.ground]?.(c, f, C, R); f.areas.forEach(a => { if (a.k === 'patch') { c.strokeStyle = INK; c.lineWidth = C * 0.05; c.stroke(a.r && a.s.t === 'cells' ? P.pool(f, a.s.c, C, a.i) : P.shape(a.s, C)); } }); if (f.ground && !P.PENS?.[f.ground]) { c.lineWidth = Math.max(0.7, C * 0.04); c.beginPath(); for (let i = 0; i < f.W * f.H * 0.12; i++) { const x = R() * W, y = R() * H; for (const [u, v] of [[-0.12, 0.16], [0, 0.24], [0.12, 0.16]]) { c.moveTo(x, y); c.lineTo(x + u * C, y - v * C); } } c.stroke(); P.roadsPen?.(c, f, C); } } wet(c, f, C, R, pen); flat.forEach(q => PLANT.draw(c, q, C, pen)); P.cliffs?.(c, f, C, R, pen); P.roofs?.(c, f, C, R, pen); f.stairs.forEach(q => stair(c, q, C, pen)); solid.forEach(q => PLANT.draw(c, q, C, pen)); c.restore();
      plugs.forEach(p => { c.fillStyle = INK; c.fill(p); }); inner(c, f, C, pen, sk); f.doors.forEach(d => P.door(c, d, C, pen)); P.OVER?.[plan.kind]?.(c, f, C, R, plan, pen);
      c.font = `700 ${C * 0.9}px Alegreya, Georgia, serif`; c.textAlign = 'center'; c.textBaseline = 'middle'; c.lineWidth = C * 0.2; c.lineJoin = 'round'; let no = 0; f.areas.forEach(a => { if (a.k !== 'room') return; no++; const b = P.box(a.s), r = a.s.t === 'rect', q = [r ? b[0] + 0.85 : (b[0] + b[2]) / 2, b[3] - (r ? 0.7 : 0.9)], [X, Y] = (r || P.has(a.s, q[0], q[1] + 0.5) ? q : P.mid(a.s)).map(v => v * C); c.strokeStyle = PAPER; c.strokeText(no, X, Y); c.fillStyle = INK; c.fillText(no, X, Y); });
      return cv;
    }
  };
})();
