/* Рисует город и деревню (данные — town.js). Стиль — только краски и приёмы: одно и то же поселение мгновенно меняет вид.

   TOWNS.paint(ctx, w, стиль, {S, x0, y0, x1, y1, ox, oy, labels}) — кусок карты x0…x1 в масштабе S точек на шаг; ox, oy — какая точка карты в углу холста
   TOWNS.picture(w, стиль) → холст 3200 × 2000 с рамкой: его видят игроки
   TOWNS.fresh(w) — поселение изменилось: мосты, ворота и плавные линии посчитать заново */
(() => {
  'use strict';
  const T = window.TOWN, { dist, lerp, mid, clamp } = T, TAU = Math.PI * 2, D = (window.TOWNS = {});
  D.LIST = [['color', 'Цветной'], ['parchment', 'Пергамент'], ['ink', 'Тушь'], ['wards', 'По районам'], ['night', 'Ночь'], ['winter', 'Зима'], ['plan', 'Простой план']];
  D.FONTS = { color: ['Alegreya', '700'], parchment: ['Kurale', '400'], ink: ['Old Standard TT', '700'], wards: ['PT Sans', '700'], night: ['Cormorant SC', '700'], winter: ['Alegreya', '700'], plan: ['Nunito', '800'] };
  D.fonts = (id, w) => { const [f, b] = D.FONTS[id] || D.FONTS.color; return Promise.race([Promise.all([window.MapFonts && w ? MapFonts.need([w.o.font, ...w.names.map(n => n.f), ...w.wards.map(n => n.f)]) : 0, document.fonts.load(`${b} 30px "${f}"`, 'ЯжfgЁ09'), document.fonts.load(`italic ${b} 30px "${f}"`, 'Яж'), document.fonts.load('700 30px "PT Sans"', '019 футов')]).catch(() => 0), new Promise(q => setTimeout(q, 3000))]); };

  const PAL = {
    color: { land: '#a8b56f', land2: '#96a861', street: '#d9c79f', yard: '#c4b084', green: '#9fae68', plaza: '#e0d0ab', road: '#d6c08f', edge: '#9a8252', water: '#6aa5b8', deep: '#4f8ca4', shore: '#e2d3a4', foam: '#cfe6e4', ink: '#33261a', wall: '#a39a86', wall2: '#6f6655', wood: '#8a6440', bridge: '#c9bda0', text: '#2f2014', halo: 'rgba(247,238,214,.92)', shade: 'rgba(38,28,18,.3)', line: .5, tree: ['#5f7f3c', '#7d9b4c', '#46632d'], roofs: ['#b4593f', '#a64c38', '#c06b48', '#9c5b40', '#b3734f'], poor: ['#9a7b56', '#8d6d4b', '#a8875e', '#7f6549'], rich: ['#6d7a8a', '#5f6c7e', '#8a5a4a', '#7b8794'], field: { wheat: '#d8bd67', plow: '#a98a5b', green: '#9db25c', pasture: '#b0bd77', garden: '#8fa556', yard: '#b8ae78', orchard: '#a2b266' } },
    parchment: { paper: 1, land: '#e9d8b0', land2: '#dcc797', street: '#efe1bf', yard: '#dfcca0', green: '#e2d1a5', plaza: '#f0e4c5', road: '#efe1bf', edge: '#8d6f45', water: '#cdbf96', deep: '#b7a67b', shore: '#6b5132', foam: '#8f7a52', ink: '#4a3420', wall: '#c9b183', wall2: '#4a3420', wood: '#8a6a42', bridge: '#e6d5ab', text: '#3c2814', halo: 'rgba(238,223,185,.95)', shade: 'rgba(74,52,32,.22)', line: .75, flat: 1, hatch: 1, tree: ['#c3b17f', '#dccb9b', '#5a4327'], roofs: ['#cba877', '#c29c69', '#d3b283'], poor: ['#cdb68a', '#c4ab7c'], rich: ['#b98a63', '#b07f58'], field: { wheat: '#e4cf98', plow: '#d8c08d', green: '#dfcd9d', pasture: '#e6d5ab', garden: '#d9c591', yard: '#e2d0a4', orchard: '#deca99' } },
    ink: { land: '#f6f3ea', land2: '#f6f3ea', street: '#f6f3ea', yard: '#f6f3ea', green: '#f6f3ea', plaza: '#f6f3ea', road: '#f6f3ea', edge: '#26221d', water: '#e4e6e2', deep: '#d3d7d3', shore: '#26221d', foam: '#7f8480', ink: '#1f1b17', wall: '#f6f3ea', wall2: '#1f1b17', wood: '#5b534a', bridge: '#f6f3ea', text: '#1f1b17', halo: 'rgba(246,243,234,.96)', shade: 'rgba(31,27,23,.85)', line: .7, flat: 1, sharp: 1, tree: ['#f6f3ea', '#f6f3ea', '#26221d'], roofs: ['#f6f3ea', '#ece8dc'], poor: ['#ece8dc'], rich: ['#dcd7c9'], field: { wheat: '#f6f3ea', plow: '#f6f3ea', green: '#f6f3ea', pasture: '#f6f3ea', garden: '#f6f3ea', yard: '#f6f3ea', orchard: '#f6f3ea' } },
    wards: { land: '#e8ecdc', land2: '#dfe5d0', street: '#fbf9f3', yard: '#eee8da', green: '#d3e0bd', plaza: '#fff7dc', road: '#fdfbf5', edge: '#c3baa5', water: '#a9cfe0', deep: '#93bfd4', shore: '#7ba8bd', foam: '#d3e8f0', ink: '#4b4438', wall: '#7c7363', wall2: '#4b4438', wood: '#8a7458', bridge: '#fdfbf5', text: '#2f2a22', halo: 'rgba(255,255,255,.92)', shade: 'rgba(60,50,35,.12)', line: .35, flat: 1, byWard: 1, tree: ['#a9c48c', '#bcd3a1', '#86a56a'], roofs: ['#b9ad97'], poor: ['#b9ad97'], rich: ['#b9ad97'], field: { wheat: '#efe6bd', plow: '#e6d9bf', green: '#d9e4bf', pasture: '#dfe8cb', garden: '#cfe0b4', yard: '#e6e2cd', orchard: '#d3e2ba' } },
    night: { land: '#1d2a2c', land2: '#182325', street: '#33363c', yard: '#272b32', green: '#1f2e2c', plaza: '#3d3c3e', road: '#38383b', edge: '#15191d', water: '#16293d', deep: '#101f31', shore: '#2c4358', foam: '#3d5f7c', ink: '#0c0f14', wall: '#4b5059', wall2: '#22262d', wood: '#453a31', bridge: '#44464c', text: '#f3dfae', halo: 'rgba(10,13,20,.9)', shade: 'rgba(0,0,0,.42)', line: .4, lit: 1, tree: ['#1e3230', '#29423e', '#142322'], roofs: ['#3a3d4a', '#343744', '#424452', '#3d3a44'], poor: ['#35343a', '#2f2f36', '#3c3940'], rich: ['#3c4559', '#343d52', '#464e62'], field: { wheat: '#2f3630', plow: '#2a2c2b', green: '#22322d', pasture: '#243330', garden: '#1f2f2a', yard: '#2a312f', orchard: '#22322d' } },
    winter: { land: '#e4e9ec', land2: '#d5dde3', street: '#c9cbca', yard: '#dbe0e2', green: '#e6ebee', plaza: '#d5d5d2', road: '#cfcdc6', edge: '#a7aeb3', water: '#a9c4d3', deep: '#8fb0c3', shore: '#f4f8fa', foam: '#e6f1f6', ink: '#33302e', wall: '#a9a9a6', wall2: '#64625f', wood: '#7a6552', bridge: '#d8d8d4', text: '#26292d', halo: 'rgba(244,247,249,.93)', shade: 'rgba(52,66,88,.26)', line: .5, snow: 1, tree: ['#6f8579', '#dfe8ea', '#4f665c'], roofs: ['#a35a47', '#97503f', '#ab6a52'], poor: ['#8b745e', '#7d6853'], rich: ['#66727f', '#7a5a50'], field: { wheat: '#ebeae2', plow: '#dcdbd6', green: '#e6ebea', pasture: '#e8edef', garden: '#dfe6e4', yard: '#e3e6e6', orchard: '#e4eaea' } },
    plan: { land: '#eef0ea', land2: '#e9ece4', street: '#ffffff', yard: '#e9e6de', green: '#d6e6c8', plaza: '#fffdf4', road: '#ffffff', edge: '#cfcabd', water: '#b5d8ea', deep: '#b5d8ea', shore: '#9cc6da', foam: '#cde5f1', ink: '#8b857a', wall: '#6b655b', wall2: '#6b655b', wood: '#9a8b76', bridge: '#ffffff', text: '#3a362f', halo: 'rgba(255,255,255,.95)', shade: 'rgba(0,0,0,0)', line: .3, flat: 1, tree: ['#bcd8a8', '#bcd8a8', '#bcd8a8'], roofs: ['#cbc4b6'], poor: ['#cbc4b6'], rich: ['#bdb5a5'], field: { wheat: '#f1ecd2', plow: '#ece6d6', green: '#e0ecd4', pasture: '#e6efdc', garden: '#d9e8cb', yard: '#ebe9df', orchard: '#dbe9cd' } },
  };
  D.PAL = PAL;
  const HUES = ['#e7a977', '#8fb7d6', '#d98f8f', '#a8c789', '#c5a3d1', '#e3c56c', '#8cc7bd', '#d7a0bd', '#b3a78c', '#9fb0e0', '#d9b08c', '#a6cf9e', '#e09a6b', '#b7bcc7'];
  D.HUES = HUES;
  const SPECIAL = { temple: '#d8c9a0', castle: '#8f8b86', hall: '#5f7a94', tavern: '#c8843c', inn: '#c8843c', mage: '#6c5a9b', guard: '#7a6f63', bank: '#8d9a62', manor: '#7a5b52', smith: '#5c5653', stage: '#a3566b', bath: '#6f9aa3', book: '#5e7f76', guild: '#a0793d', heal: '#7fa27a', ruin: '#9a9282' };

  /* ---------- краски ---------- */
  const hex = c => { const n = parseInt(c.slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255]; };
  const tint = (c, k) => { const v = hex(c), t = k < 0 ? 0 : 255, q = Math.abs(k); return `rgb(${v.map(x => Math.round(x + (t - x) * q)).join()})`; };
  const blend = (a, b, k) => { const u = hex(a), v = hex(b); return '#' + u.map((x, i) => Math.round(x + (v[i] - x) * k).toString(16).padStart(2, '0')).join(''); };
  const memo = new Map(), shade = (c, k) => { const q = c + Math.round(k * 40); let v = memo.get(q); if (!v) memo.set(q, (v = tint(c, Math.round(k * 40) / 40))); return v; };
  const spin = i => { let n = Math.imul(i + 17, 2654435761 | 0); n ^= n >>> 15; return ((n >>> 0) % 1000) / 1000; };       // у каждого дома свой постоянный «случай»

  /* ---------- посчитанное один раз ---------- */
  const PREP = new WeakMap();
  D.fresh = w => PREP.delete(w);
  const prep = w => { let q = PREP.get(w); if (!q) { q = { cross: T.crossings(w), roads: w.roads.map(T.lineOf), water: w.water.map(v => (v.k === 'river' ? T.lineOf(v) : v.p)) }; PREP.set(w, q); } return q; };
  D.prep = prep;

  const path = (c, p, shut) => { c.moveTo(p[0][0], p[0][1]); for (let i = 1; i < p.length; i++) c.lineTo(p[i][0], p[i][1]); if (shut) c.closePath(); };
  const poly = (c, p, fill, stroke, lw) => { c.beginPath(); path(c, p, 1); if (fill) { c.fillStyle = fill; c.fill(); } if (stroke) { c.strokeStyle = stroke; c.lineWidth = lw; c.stroke(); } };
  const line = (c, p, col, lw, shut) => { c.strokeStyle = col; c.lineWidth = lw; c.beginPath(); path(c, p, shut); c.stroke(); };
  const disc = (c, x, y, r, fill, stroke, lw) => { c.beginPath(); c.arc(x, y, r, 0, TAU); if (fill) { c.fillStyle = fill; c.fill(); } if (stroke) { c.strokeStyle = stroke; c.lineWidth = lw; c.stroke(); } };

  /* ---------- крыши ---------- */
  const LX = -0.55, LY = -0.83;
  const face = (c, q, col, base, sx, sy) => { const n = Math.hypot(sx, sy) || 1; c.fillStyle = shade(col, base + ((sx * LX + sy * LY) / n) * 0.2); c.beginPath(); path(c, q, 1); c.fill(); };
  function roof(c, p, col, P, px, seed) {
    const n = p.length, m = mid(p);
    if (P.flat) { c.fillStyle = col; c.beginPath(); path(c, p, 1); c.fill(); }
    let ridge = null;
    if (n === 4) {
      const a = dist(p[0], p[1]) + dist(p[2], p[3]), b = dist(p[1], p[2]) + dist(p[3], p[0]), q = a >= b ? p : [p[1], p[2], p[3], p[0]], hip = Math.min(0.42, (0.5 * Math.min(a, b)) / Math.max(a, b)) * (seed < 0.35 ? 0.05 : 0.8), e = lerp(q[3], q[0], 0.5), f = lerp(q[1], q[2], 0.5), A = lerp(e, f, hip), B = lerp(f, e, hip);
      ridge = [A, B, q];
      if (!P.flat) {
        const s = (u, v) => { const z = lerp(u, v, 0.5); return [z[0] - m[0], z[1] - m[1]]; };
        /* зимой солнечный скат подтаял */
        { const snow = (u, v) => { if (!P.snow) return col; const z = s(u, v); return blend(col, '#f2f6f8', z[0] + z[1] > 0 ? 0.32 : 0.93); }; face(c, [q[0], q[1], B, A], snow(q[0], q[1]), 0, ...s(q[0], q[1])); face(c, [q[2], q[3], A, B], snow(q[2], q[3]), 0, ...s(q[2], q[3])); if (hip > 0.06) { face(c, [q[1], q[2], B], snow(q[1], q[2]), -0.03, ...s(q[1], q[2])); face(c, [q[3], q[0], A], snow(q[3], q[0]), -0.03, ...s(q[3], q[0])); } }
      }
      if (px > 2.2 && !P.flat) {             // черепица видна, только когда подошли близко
        c.strokeStyle = P.snow ? 'rgba(90,110,130,.18)' : 'rgba(0,0,0,.13)'; c.lineWidth = 0.35; c.beginPath();
        for (const [u, v, x, y] of [[q[0], q[1], B, A], [q[2], q[3], A, B]]) for (let k = 1; k < 4; k++) { const g = lerp(u, y, k / 4), h = lerp(v, x, k / 4); c.moveTo(g[0], g[1]); c.lineTo(h[0], h[1]); }
        c.stroke();
      }
    } else if (!P.flat) for (let i = 0; i < n; i++) { const u = p[i], v = p[(i + 1) % n], z = lerp(u, v, 0.5); face(c, [u, v, m], P.snow ? '#f2f6f8' : col, 0, z[0] - m[0], z[1] - m[1]); }
    if (P.hatch && px > 0.7) {               // пергамент: тень штрихом на южном скате
      const q = ridge ? (mid([ridge[2][0], ridge[2][1]])[1] + mid([ridge[2][0], ridge[2][1]])[0] > mid([ridge[2][2], ridge[2][3]])[1] + mid([ridge[2][2], ridge[2][3]])[0] ? [ridge[2][0], ridge[2][1], ridge[1], ridge[0]] : [ridge[2][2], ridge[2][3], ridge[0], ridge[1]]) : null;
      if (q) { c.strokeStyle = 'rgba(74,52,32,.42)'; c.lineWidth = 0.4; c.beginPath(); const L = dist(q[0], q[1]), k = Math.max(3, Math.round(L / 2.1)); for (let i = 1; i < k; i++) { const u = lerp(q[0], q[1], i / k), v = lerp(q[3], q[2], i / k); c.moveTo(u[0], u[1]); c.lineTo(v[0], v[1]); } c.stroke(); }
    }
    if (px > 0.55) { c.strokeStyle = P.ink; c.lineWidth = P.line; c.globalAlpha = P.flat ? 1 : 0.75; c.beginPath(); path(c, p, 1); if (ridge && !P.byWard && px > 0.8) { c.moveTo(...ridge[0]); c.lineTo(...ridge[1]); if (dist(ridge[0], lerp(ridge[2][3], ridge[2][0], 0.5)) > 0.8) for (const [u, v] of [[ridge[2][0], ridge[0]], [ridge[2][3], ridge[0]], [ridge[2][1], ridge[1]], [ridge[2][2], ridge[1]]]) { c.moveTo(...u); c.lineTo(...v); } } c.stroke(); c.globalAlpha = 1; }
  }
  const roofColor = (b, P, w, id) => {
    const s = spin(b.i); if (P.byWard) { const c = HUES[(b.d ?? 13) % HUES.length]; return b.k === 'house' ? shadeHex(c, (s - 0.5) * 0.14) : blend(c, '#5c3c22', 0.42); }
    if (b.k !== 'house' && b.k !== 'barn' && SPECIAL[b.k] && id !== 'ink') { const c = SPECIAL[b.k]; return id === 'night' ? blend(c, '#262a38', 0.62) : id === 'parchment' ? blend(c, '#caa671', 0.55) : id === 'plan' ? blend(c, '#cbc4b6', 0.35) : c; }
    const kind = b.g, L = b.k === 'barn' || kind === 'poor' ? P.poor : kind === 'rich' ? P.rich : P.roofs; return shadeHex(L[(s * L.length) | 0], (spin(b.i * 3 + 1) - 0.5) * 0.12);
  };
  const shadeHex = (c, k) => blend(c, k < 0 ? '#000000' : '#ffffff', Math.abs(k));

  /* ---------- деревья: спрайты ---------- */
  const SPR = new Map();
  function sprite(id, P, k) {
    const key = id + k; if (SPR.has(key)) return SPR.get(key); const cv = document.createElement('canvas'); cv.width = cv.height = 72; const c = cv.getContext('2d'), r = T.rand(k * 97 + 5), R = 24; c.translate(34, 34); c.lineJoin = 'round';
    const blob = (x, y, q, n, wob) => { c.beginPath(); const L = Array.from({ length: n }, (_, i) => { const a = (i / n) * TAU, z = q * (1 - wob / 2 + r() * wob); return [x + Math.cos(a) * z, y + Math.sin(a) * z]; }); L.forEach((v, i) => { const u = L[(i + 1) % n], m = lerp(v, u, 0.5); i ? c.quadraticCurveTo(v[0], v[1], m[0], m[1]) : c.moveTo(...lerp(L[n - 1], v, 0.5)) || c.quadraticCurveTo(v[0], v[1], m[0], m[1]); }); c.closePath(); };
    if (P.sharp || P.paper) { c.fillStyle = P.sharp ? 'rgba(31,27,23,.8)' : P.shade; blob(4, 5, R, 9, 0.2); c.fill(); c.fillStyle = P.tree[0]; c.strokeStyle = P.tree[2]; c.lineWidth = 2.6; blob(0, 0, R, 9, 0.24); c.fill(); c.stroke(); c.lineWidth = 1.6; c.beginPath(); c.arc(2, 3, R * 0.55, 0.1, 1.7); c.stroke(); }
    else { if (id !== 'plan') { c.fillStyle = P.shade; blob(6, 7, R, 9, 0.2); c.fill(); } c.fillStyle = id === 'plan' || P.byWard ? P.tree[0] : P.tree[2]; blob(0, 0, R, 10, 0.22); c.fill(); if (id !== 'plan') { c.fillStyle = P.tree[0]; blob(-2, -3, R * 0.82, 9, 0.25); c.fill(); c.fillStyle = P.tree[1]; blob(-6, -8, R * 0.5, 8, 0.35); c.fill(); } }
    SPR.set(key, cv); return cv;
  }

  /* ---------- мелочи на улицах ---------- */
  function prop(c, q, P, id, px) {
    c.save(); c.translate(q.x, q.y); c.rotate(q.a || 0); const s = q.s || 1, ink = P.ink, L = P.line;
    const box = (x, y, w, h, f) => { c.fillStyle = f; c.fillRect(x, y, w, h); if (px > 0.7) { c.strokeStyle = ink; c.lineWidth = L * 0.8; c.strokeRect(x, y, w, h); } };
    const st = P.wall, wd = P.wood;
    if (q.k === 'well') { disc(c, 1, 1.4, 4.4, P.shade); disc(c, 0, 0, 4.2, st, ink, L); disc(c, 0, 0, 2.5, P.deep, ink, L * 0.7); c.strokeStyle = wd; c.lineWidth = 1.3; c.beginPath(); c.moveTo(-5.4, 0); c.lineTo(5.4, 0); c.stroke(); }
    else if (q.k === 'fountain') { disc(c, 1.5 * s, 2 * s, 8.4 * s, P.shade); disc(c, 0, 0, 8 * s, st, ink, L); disc(c, 0, 0, 6.3 * s, P.water, ink, L * 0.7); disc(c, 0, 0, 2.6 * s, st, ink, L * 0.8); disc(c, 0, 0, 1.2 * s, P.foam); }
    else if (q.k === 'stall') { const w = 8, h = 5.4, col = P.flat ? [P.plaza, P.edge] : id === 'night' ? ['#6b5b45', '#4a4038'] : [['#c9543f', '#4f7f8c', '#c99a3a', '#6b8a4a'][(Math.abs(q.x * 7 + q.y * 3) | 0) % 4], '#f0e6cd']; c.fillStyle = P.shade; c.fillRect(-w / 2 + 1, -h / 2 + 1.3, w, h); for (let i = 0; i < 4; i++) { c.fillStyle = col[i % 2]; c.fillRect(-w / 2 + (i * w) / 4, -h / 2, w / 4, h); } if (px > 0.7) { c.strokeStyle = ink; c.lineWidth = L * 0.8; c.strokeRect(-w / 2, -h / 2, w, h); } }
    else if (q.k === 'pier') { c.fillStyle = P.shade; c.fillRect(-6, -2.4, s + 7, 7.4); box(-6, -3.4, s + 6, 6.8, P.flat && !P.paper ? P.street : wd); if (px > 0.8) { c.strokeStyle = ink; c.globalAlpha = 0.45; c.lineWidth = 0.35; c.beginPath(); for (let x = -3; x < s; x += 3) { c.moveTo(x, -3.4); c.lineTo(x, 3.4); } c.stroke(); c.globalAlpha = 1; } }
    else if (q.k === 'boat') { c.scale(s, s); c.fillStyle = P.shade; const hull = (x, y) => { c.beginPath(); c.moveTo(-11 + x, -3 + y); c.quadraticCurveTo(4 + x, -4.6 + y, 12 + x, y); c.quadraticCurveTo(4 + x, 4.6 + y, -11 + x, 3 + y); c.closePath(); }; hull(1.2, 1.6); c.fill(); hull(0, 0); c.fillStyle = P.flat && !P.paper ? P.street : blend(P.wood, '#000000', 0.12); c.fill(); c.strokeStyle = ink; c.lineWidth = L; c.stroke(); c.lineWidth = 1.1; c.beginPath(); c.moveTo(1, -5.6); c.lineTo(1, 5.6); c.stroke(); disc(c, 1, 0, 1, ink); }
    else if (q.k === 'pond') { c.beginPath(); c.ellipse(0, 0, 13 * s, 8.6 * s, 0, 0, TAU); c.fillStyle = P.water; c.fill(); c.strokeStyle = P.shore; c.lineWidth = 1.4; c.stroke(); c.strokeStyle = ink; c.globalAlpha = 0.5; c.lineWidth = L * 0.7; c.stroke(); c.globalAlpha = 1; }
    else if (q.k === 'tomb') { c.fillStyle = P.shade; c.fillRect(-0.7, -1.1, 3, 3.6); box(-1.3, -1.9, 2.6, 3.6, st); }
    else if (q.k === 'wheel') { box(-5.5, -2, 11, 4, wd); c.strokeStyle = ink; c.lineWidth = 0.5; c.beginPath(); for (let x = -4; x < 5; x += 2) { c.moveTo(x, -2); c.lineTo(x, 2); } c.stroke(); }
    else if (q.k === 'sails') { for (let i = 0; i < 4; i++) { c.save(); c.rotate((i * Math.PI) / 2); box(2, -0.5, 14, 1, wd); c.globalAlpha = 0.85; box(4.5, 0.5, 11, 3.4, P.flat ? P.plaza : id === 'night' ? '#5a5a60' : '#efe6d0'); c.restore(); } disc(c, 0, 0, 2, wd, ink, L); }
    else if (q.k === 'hay') { disc(c, 1, 1.4, 4, P.shade); disc(c, 0, 0, 3.8, P.field.wheat, ink, L); disc(c, 0, 0, 1.4, null, ink, L * 0.6); }
    else if (q.k === 'statue') { box(-3, -3, 6, 6, st); disc(c, 0, 0, 1.9, P.wall2, ink, L * 0.7); }
    else if (q.k === 'fire') { disc(c, 0, 0, 3.4, st, ink, L); disc(c, 0, 0, 2, '#d9742c'); disc(c, 0, 0, 1, '#f7cf6a'); }
    else if (q.k === 'cart') { box(-5, -2.6, 8, 5.2, wd); c.strokeStyle = ink; c.lineWidth = 0.9; c.beginPath(); c.moveTo(3, -1.6); c.lineTo(8, -1); c.moveTo(3, 1.6); c.lineTo(8, 1); c.stroke(); }
    c.restore();
  }

  /* ---------- стены ---------- */
  function wall(c, v, P, cross, px) {
    const p = v.p, W = v.w, shut = v.loop; c.lineJoin = 'round'; c.lineCap = 'butt';
    if (v.k === 'wood') { c.fillStyle = P.shade; const L = T.len(p, shut), q = shut ? [...p, p[0]] : p; const at = []; for (let d = 0; d < L; d += 3.4) { const z = T.at(q, d); if (!cross.some(g => dist([g.x, g.y], z) < g.w / 2 + 2)) at.push(z); } for (const z of at) disc(c, z[0] + 1, z[1] + 1.4, 2, P.shade); for (const z of at) disc(c, z[0], z[1], 1.9, P.wood, P.ink, P.line * 0.8); return; }
    c.save(); c.translate(W * 0.3, W * 0.42); line(c, p, P.shade, W, shut); c.restore();
    line(c, p, P.wall2, W, shut); line(c, p, P.wall, W - Math.max(1.3, P.line * 2.6), shut);
    if (px > 0.6 && !P.byWard) { c.setLineDash([2.6, 2.6]); c.strokeStyle = P.wall2; c.globalAlpha = 0.55; c.lineWidth = W * 0.26; c.beginPath(); path(c, p, shut); c.stroke(); c.setLineDash([]); c.globalAlpha = 1; }
    const tower = (x, y, r) => { disc(c, x + r * 0.35, y + r * 0.45, r, P.shade); disc(c, x, y, r, P.wall, P.wall2, Math.max(1, P.line * 1.8)); if (!P.flat) disc(c, x - r * 0.18, y - r * 0.22, r * 0.52, shadeHex(P.wall, 0.16)); else if (px > 0.8) disc(c, x, y, r * 0.55, null, P.wall2, P.line); };
    const R = W * 0.86, q = shut ? [...p, p[0]] : p, L = T.len(q), near = z => cross.some(g => dist([g.x, g.y], z) < g.w / 2 + W * 2.1), done = [];
    p.forEach(z => { if (!near(z) && !done.some(d => dist(d, z) < W * 3)) { done.push(z); tower(z[0], z[1], R); } });
    if (!v.castle) for (let d = 0; d < L; d += 12) { const z = T.at(q, d); if (!near(z) && !done.some(e => dist(e, z) < 62)) { done.push(z); tower(z[0], z[1], R * 0.85); } }
    for (const g of cross) {                 // ворота: проезд и две башни по бокам
      const nx = Math.cos(g.b), ny = Math.sin(g.b), h = g.w / 2 + W * 0.75; c.save(); c.translate(g.x, g.y); c.rotate(g.a); c.fillStyle = P.street; c.fillRect(-W * 0.9, -g.w / 2, W * 1.8, g.w); c.restore();
      tower(g.x + nx * h, g.y + ny * h, R * 1.08); tower(g.x - nx * h, g.y - ny * h, R * 1.08); line(c, [[g.x + nx * h, g.y + ny * h], [g.x - nx * h, g.y - ny * h]], P.wall2, W * 0.42); line(c, [[g.x + nx * h, g.y + ny * h], [g.x - nx * h, g.y - ny * h]], P.wood, W * 0.2);
      tower(g.x + nx * h, g.y + ny * h, R * 0.9); tower(g.x - nx * h, g.y - ny * h, R * 0.9);
    }
  }

  function field(c, f, P, id, px) {
    const col = P.field[f.k] || P.field.green; c.save(); c.beginPath(); path(c, f.p, 1); c.fillStyle = col; c.fill(); if (id === 'plan') { c.restore(); return; }
    c.clip(); const m = mid(f.p), B = T.box(f.p), R = Math.hypot(B[2] - B[0], B[3] - B[1]) / 2 + 4, gap = f.k === 'garden' ? 4.2 : f.k === 'plow' ? 4 : f.k === 'wheat' ? 5.5 : 8;
    if (!['pasture', 'yard', 'orchard'].includes(f.k) && px > 0.35) { c.translate(m[0], m[1]); c.rotate(f.a || 0); c.strokeStyle = P.flat ? P.ink : shadeHex(col, f.k === 'plow' ? -0.22 : -0.14); c.globalAlpha = P.sharp ? 0.55 : P.paper ? 0.35 : P.byWard ? 0.12 : 0.75; c.lineWidth = f.k === 'garden' ? 1.6 : P.flat ? 0.5 : 1.2; if (f.k === 'garden' && !P.flat) { c.strokeStyle = shadeHex(P.tree[0], 0.05); c.setLineDash([2.2, 1.4]); } c.beginPath(); for (let y = -R; y < R; y += gap) { c.moveTo(-R, y); c.lineTo(R, y); } c.stroke(); }
    c.restore(); c.globalAlpha = P.sharp ? 0.8 : 0.55; line(c, f.p, P.flat ? P.edge : shadeHex(col, -0.34), f.k === 'garden' || f.k === 'yard' || f.k === 'orchard' ? 0.7 : 1.1, 1); c.globalAlpha = 1;
  }

  /* ---------- вся карта ---------- */
  D.paint = (c, w, id, o) => {
    const P = PAL[id] || PAL.color, S = o.S, X0 = o.x0 ?? 0, Y0 = o.y0 ?? 0, X1 = o.x1 ?? w.W, Y1 = o.y1 ?? w.H, G = prep(w), px = S, m = 26;
    const vis = b => b[2] > X0 - m && b[0] < X1 + m && b[3] > Y0 - m && b[1] < Y1 + m, seen = p => vis(T.box(p));
    c.save(); c.setTransform(S, 0, 0, S, -(o.ox ?? X0) * S, -(o.oy ?? Y0) * S); c.beginPath(); c.rect(X0, Y0, X1 - X0, Y1 - Y0); c.clip(); c.lineJoin = 'round';
    c.fillStyle = P.land; c.fillRect(X0, Y0, X1 - X0, Y1 - Y0);
    if (P.land !== P.land2) { const ns = T.noise(w.seed + 5), st = 46; c.fillStyle = P.land2; for (let gx = Math.floor(X0 / st) - 2; gx * st < X1 + st * 2; gx++) for (let gy = Math.floor(Y0 / st) - 2; gy * st < Y1 + st * 2; gy++) { const v = ns(gx * 0.43, gy * 0.43); if (v < 0.52) continue; const x = (gx + ns(gx, gy) * 0.9) * st, y = (gy + ns(gy + 40, gx) * 0.9) * st; c.globalAlpha = (v - 0.5) * 0.9; c.beginPath(); c.ellipse(x, y, st * (0.7 + v), st * (0.4 + v * 0.6), v * 5, 0, TAU); c.fill(); } c.globalAlpha = 1; }
    for (const f of w.fields) if (seen(f.p)) field(c, f, P, id, px);

    /* вода */
    c.lineCap = 'round';
    const pool = (v, i) => {
      const p = G.water[i], rv = v.k === 'river'; if (!seen(rv ? p : v.p) && !rv) return;
      const both = (col, lw, f) => { if (rv) line(c, p, col, v.w + lw); else { if (f) poly(c, p, col); if (lw > 0) line(c, p, col, lw * 2, 1); } };
      if (!P.flat) { both(P.shore, 5.5, 1); both(shadeHex(P.shore, -0.2), 1.6, 1); } else both(P.shore, P.byWard ? 1.6 : 2.2, 1);
      both(P.water, 0, 1);
      if (rv) { line(c, p, P.deep, v.w * 0.52); if (px > 0.5 && id !== 'plan') { c.setLineDash([9, 17]); c.globalAlpha = 0.7; line(c, p, P.foam, 0.8); c.setLineDash([14, 23]); c.lineDashOffset = 11; c.save(); c.translate(0, v.w * 0.2); line(c, p, P.foam, 0.6); c.restore(); c.setLineDash([]); c.lineDashOffset = 0; c.globalAlpha = 1; } }
      else { c.save(); c.beginPath(); path(c, p, 1); c.clip(); if (id !== 'plan') for (let k = 0; k < (P.flat ? 4 : 3); k++) { c.globalAlpha = P.flat ? 0.5 - k * 0.1 : 0.35 - k * 0.08; line(c, p, P.flat ? P.foam : P.foam, P.flat ? 0.9 : 1.6, 1); if (P.flat) { c.globalAlpha = 0.45 - k * 0.1; for (const d of [(k + 1) * 11]) { line(c, p, P.foam, d + 1, 1); line(c, p, P.water, d, 1); } } } c.restore(); c.globalAlpha = 1; if (!P.flat) deepen(c, p, P, X0, Y0, X1, Y1); }
    }; w.water.forEach(pool);

    /* дороги снаружи, мощёная земля, кварталы */
    const lay = (k, col, extra) => w.roads.forEach((v, i) => { if (seen(G.roads[i]) && k(v)) line(c, G.roads[i], col, v.w + extra); });
    c.lineCap = 'butt'; c.globalAlpha = P.flat ? 1 : 0.55; lay(() => 1, P.edge, P.flat ? 1.5 : 2.4); c.globalAlpha = 1;
    for (const p of w.ground) poly(c, p, P.street);
    c.lineCap = 'round'; lay(() => 1, P.road, 0);
    if (!P.flat && px > 0.6) { c.globalAlpha = 0.3; c.setLineDash([5, 7]); w.roads.forEach((v, i) => { if (v.k === 'road' || (v.k === 'lane' && !w.ground.length)) { c.save(); c.translate(0.6, v.w * 0.17); line(c, G.roads[i], P.edge, 0.7); c.translate(-0.6, -v.w * 0.34); line(c, G.roads[i], P.edge, 0.7); c.restore(); } }); c.setLineDash([]); c.globalAlpha = 1; }
    for (const q of w.blocks) if (seen(q.p)) { const col = q.k === 'market' ? (T.SIZES[w.size]?.homes && !P.byWard ? P.road : P.plaza) : ['park', 'grave', 'rich', 'temple'].includes(q.k) ? P.green : P.yard; poly(c, q.p, P.byWard && q.d !== undefined && q.k !== 'market' ? blend(HUES[q.d % HUES.length], '#ffffff', 0.62) : col); if (q.k === 'market' && !P.flat && px > 0.5 && !T.SIZES[w.size]?.homes) paving(c, q.p, P); if (!P.flat && q.k !== 'market') { c.globalAlpha = 0.25; line(c, q.p, P.edge, 0.8, 1); c.globalAlpha = 1; } }
    c.lineCap = 'round'; lay(v => v.u, P.edge, P.flat ? 1.5 : 2.4); lay(v => v.u, P.road, 0);                       // улица, проведённая рукой, ложится поверх дворов
    /* река и озеро внутри города — поверх дворов и площадей: у реки каменные берега */
    if (w.blocks.length || w.ground.length) w.water.forEach((v, i) => {
      if (v.k === 'lake') { c.lineCap = 'round'; return pool(v, i); } if (v.k !== 'river') return; const p = G.water[i], stone = w.ground.length && !P.flat;
      line(c, p, stone ? shadeHex(P.wall, -0.1) : P.shore, v.w + (P.flat ? 2.2 : stone ? 4.4 : 5)); line(c, p, P.water, v.w); line(c, p, P.deep, v.w * 0.52); if (px > 0.5 && id !== 'plan') { c.setLineDash([9, 17]); c.globalAlpha = 0.7; line(c, p, P.foam, 0.8); c.setLineDash([]); c.globalAlpha = 1; }
    });
    w.props.forEach(q => { if (q.k === 'pier' || q.k === 'boat') prop(c, q, P, id, px); });
    for (const g of G.cross) if (!g.wall) bridge(c, g, P, px);

    /* предметы, дома, стены, деревья */
    for (const q of w.props) if (q.k !== 'pier' && q.k !== 'boat' && q.k !== 'sails' && q.x > X0 - m && q.x < X1 + m && q.y > Y0 - m && q.y < Y1 + m) prop(c, q, P, id, px);
    const on = w.b.filter(b => { const q = b.p[0]; return q[0] > X0 - 90 && q[0] < X1 + 90 && q[1] > Y0 - 90 && q[1] < Y1 + 90; }), dx = P.sharp ? 1.3 : 2.1, dy = P.sharp ? 1.6 : 2.7;
    if (id !== 'plan') { c.fillStyle = P.shade; c.beginPath(); for (const b of on) for (const p of T.parts(b)) { const h = b.k === 'temple' || b.k === 'castle' || b.k === 'mage' ? 1.9 : 1, q = T.ccw(p); for (let i = 0; i < q.length; i++) { const u = q[i], v = q[(i + 1) % q.length]; if ((v[0] - u[0]) * dy - (v[1] - u[1]) * dx < 0) { c.moveTo(u[0], u[1]); c.lineTo(u[0] + dx * h, u[1] + dy * h); c.lineTo(v[0] + dx * h, v[1] + dy * h); c.lineTo(v[0], v[1]); c.closePath(); } } } c.fill(); }
    for (const b of on) { const col = roofColor(b, P, w, id); for (const p of T.parts(b)) roof(c, p, col, P, px, spin(b.i * 7 + 3)); if (b.k === 'ruin') { c.globalAlpha = 0.6; poly(c, T.inset(b.p, 1.6) || b.p, P.yard); c.globalAlpha = 1; } }
    if (P.lit) lights(c, w, on, G, P, px);
    for (const v of w.walls) if (seen(v.p)) wall(c, v, P, G.cross.filter(g => g.wall === v), px);
    for (const q of w.props) if (q.k === 'sails') prop(c, q, P, id, px);
    for (let i = 0; i < w.trees.length; i += 3) { const x = w.trees[i], y = w.trees[i + 1], r = w.trees[i + 2]; if (x < X0 - 12 || x > X1 + 12 || y < Y0 - 12 || y > Y1 + 12) continue; const k = r * 3; c.drawImage(sprite(id, P, (Math.abs(x * 13 + y * 7) | 0) % 6), x - k * 0.472, y - k * 0.472, k, k); }
    if (o.labels !== 0) labels(c, w, P, id, G, px, o);
    c.restore();
  };
  function deepen(c, p, P, X0, Y0, X1, Y1) { c.save(); c.beginPath(); path(c, p, 1); c.clip(); c.shadowColor = 'transparent'; const n = 5; for (let k = n; k > 0; k--) { c.globalAlpha = 0.16; line(c, p, P.foam, k * 7, 1); } c.globalAlpha = 0.35; c.strokeStyle = P.foam; c.lineWidth = 0.9; c.beginPath(); const s = 34; for (let x = Math.floor(X0 / s) * s; x < X1; x += s) for (let y = Math.floor(Y0 / s) * s; y < Y1; y += s) { const u = x + spin((x * 7 + y * 3) | 0) * s, v = y + spin((x * 5 + y * 11) | 0) * s; c.moveTo(u - 5, v); c.quadraticCurveTo(u - 2.5, v - 2.6, u, v); c.quadraticCurveTo(u + 2.5, v - 2.6, u + 5, v); } c.stroke(); c.restore(); c.globalAlpha = 1; }
  function paving(c, p, P) { c.save(); c.beginPath(); path(c, p, 1); c.clip(); const B = T.box(p); c.strokeStyle = P.edge; c.globalAlpha = 0.16; c.lineWidth = 0.5; c.beginPath(); for (let y = B[1], k = 0; y < B[3]; y += 4.5, k++) { c.moveTo(B[0], y); c.lineTo(B[2], y); for (let x = B[0] + (k % 2) * 4; x < B[2]; x += 8) { c.moveTo(x, y); c.lineTo(x, y + 4.5); } } c.stroke(); c.restore(); }
  function bridge(c, g, P, px) { c.save(); c.translate(g.x, g.y); c.rotate(g.a); const l = g.l, w = g.w + 2.4, wood = g.k === 'lane' || g.k === 'path'; c.fillStyle = P.shade; c.fillRect(-l / 2 + 1, -w / 2 + 2.2, l, w); c.fillStyle = wood && !P.flat ? P.wood : P.bridge; c.fillRect(-l / 2, -w / 2, l, w); c.strokeStyle = P.ink; if (px > 0.6) { c.globalAlpha = 0.3; c.lineWidth = 0.4; c.beginPath(); for (let x = -l / 2 + 2.6; x < l / 2; x += 2.6) { c.moveTo(x, -w / 2); c.lineTo(x, w / 2); } c.stroke(); c.globalAlpha = 1; } c.lineWidth = Math.max(0.8, P.line * 1.7); c.strokeStyle = P.flat ? P.ink : P.wall2; c.beginPath(); c.moveTo(-l / 2, -w / 2); c.lineTo(l / 2, -w / 2); c.moveTo(-l / 2, w / 2); c.lineTo(l / 2, w / 2); c.stroke(); c.restore(); }
  /* вечер и ночь поверх дневной карты: темнота, огни в окнах, стража у закрытых ворот, светлые подписи */
  const DARK = { dusk: ['#d3a48e', 0.55], night: ['#445388', 1] };
  D.dim = (c, w, id, S, stage, at = [0, 0], out) => {      // at — какая точка картинки в углу холста: крупный кусок для телевизора
    const P = PAL[id] || PAL.color, G = prep(w), [col, k] = DARK[stage]; c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.globalCompositeOperation = 'multiply'; c.fillStyle = col; c.fillRect(0, 0, c.canvas.width, c.canvas.height); c.restore();
    c.save(); c.setTransform(S, 0, 0, S, -at[0], -at[1]);
    if (stage === 'night') for (const g of G.cross) if (g.wall) { c.save(); c.translate(g.x, g.y); c.rotate(g.a); c.fillStyle = '#4a3320'; c.fillRect(-1.6, -g.w / 2, 3.2, g.w); c.strokeStyle = '#1d140c'; c.lineWidth = 0.6; c.strokeRect(-1.6, -g.w / 2, 3.2, g.w); for (const s of [-1, 1]) { const y = s * (g.w / 2 - 1.5); c.strokeStyle = '#d8c79a'; c.lineWidth = 0.6; c.beginPath(); c.moveTo(9, y + s * 1.8); c.lineTo(4.4, y + s * 1.8); c.stroke(); disc(c, 7, y, 1.9, '#8fa0b8', '#12161f', 0.6); disc(c, 7, y, 0.8, '#dfe6f0'); } c.restore(); }
    lights(c, w, out ? w.b.filter(b => !out(b)) : w.b, G, P, S, k); c.restore();
  };
  /* подписи отдельно от карты: ночью светлые, поверх воды и дыма */
  const names = (c, w, id, S, stage, at) => { const P = PAL[id] || PAL.color; c.save(); c.setTransform(S, 0, 0, S, -at[0], -at[1]); labels(c, w, stage === 'day' ? P : { ...P, flat: 1, text: stage === 'night' ? '#f4e8c8' : '#2f1d14', halo: stage === 'night' ? '#141a2c' : '#f3d9b8' }, id, prep(w), S, {}); c.restore(); };
  /* ночь: окна и фонари */
  function lights(c, w, on, G, P, px, power = 1) {
    c.save(); c.globalCompositeOperation = 'lighter'; c.globalAlpha = power; const glow = (x, y, r, a) => { const g = c.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, `rgba(255,190,96,${a})`); g.addColorStop(0.35, `rgba(240,150,60,${a * 0.35})`); g.addColorStop(1, 'rgba(220,120,40,0)'); c.fillStyle = g; c.fillRect(x - r, y - r, r * 2, r * 2); };
    for (const b of on) { const s = spin(b.i * 11 + 5), busy = b.k === 'tavern' || b.k === 'inn' || b.k === 'temple' || b.k === 'castle' || b.k === 'hall'; if (s > 0.3 && !busy) continue; const i = (s * 97) % b.p.length | 0, u = b.p[i], v = b.p[(i + 1) % b.p.length], m = mid(b.p), q = lerp(u, v, 0.3 + s), e = [q[0] + (q[0] - m[0]) * 0.08, q[1] + (q[1] - m[1]) * 0.08]; glow(e[0], e[1], busy ? 24 : 11, busy ? 0.8 : 0.5); c.fillStyle = 'rgba(255,221,150,.95)'; c.fillRect(e[0] - 0.9, e[1] - 0.9, 1.8, 1.8); }
    w.roads.forEach((v, k) => { if (v.k !== 'main') return; const L = T.len(G.roads[k]); for (let d = 14; d < L; d += 34) { const q = T.at(G.roads[k], d), s = d % 68 > 34 ? 1 : -1; glow(q[0] - Math.sin(q[2]) * s * v.w * 0.45, q[1] + Math.cos(q[2]) * s * v.w * 0.45, 17, 0.55); } });
    for (const g of G.cross) if (g.wall) glow(g.x, g.y, 26, 0.6);
    for (const q of w.props) if (q.k === 'fountain' || q.k === 'stall' || q.k === 'fire') glow(q.x, q.y, q.k === 'stall' ? 9 : 26, 0.35);
    c.restore();
  }

  /* ---------- подписи ---------- */
  const text = (c, s, x, y, size, P, font, o = {}) => { c.save(); c.translate(x, y); if (o.a) c.rotate(o.a); c.font = `${o.it ? 'italic ' : ''}${font[1]} ${size}px "${font[0]}", serif`; c.textAlign = 'center'; c.textBaseline = 'middle'; if ('letterSpacing' in c) c.letterSpacing = (o.sp || 0) * size + 'px'; c.lineJoin = 'round'; c.strokeStyle = o.halo || P.halo; c.lineWidth = size * 0.24; if (o.halo !== '') c.strokeText(s, 0, 0); c.fillStyle = o.col || P.text; c.fillText(s, 0, 0); if (font[1] === '400') { c.strokeStyle = o.col || P.text; c.lineWidth = size * 0.035; c.strokeText(s, 0, 0); } c.restore(); };
  D.text = text;
  D.labelSize = w => clamp(w.W / 92, 10, 26);
  D.clearNames = (w, pins) => {              // названия районов отходят от вывесок: pins — точки [x, y]; рядом со своим местом, туда, где свободно
    const z = D.labelSize(w), r = w.W * 0.013, done = [];
    for (const q of w.wards) {
      if (!q.t || q.off) continue; const hw = q.t.length * z * 0.3, hh = z * 0.6; let best = null;
      for (let i = -6; i <= 6; i++) for (let j = -4; j <= 4; j++) {
        const x = q.x + j * z * 1.3, y = q.y + i * z * 0.8; let cost = Math.hypot(j * 1.3, i * 0.8) * 0.22;
        for (const p of pins) { const u = hw + r - Math.abs(p[0] - x), v = hh + r - Math.abs(p[1] - y); if (u > 0 && v > 0) cost += 1 + Math.min(u, v) / z; }
        for (const n of done) if (Math.abs(n[0] - x) < n[2] + hw && Math.abs(n[1] - y) < 2.2 * hh) cost += 4;
        if (!best || cost < best[0]) best = [cost, x, y];
      }
      q.x = Math.round(best[1]); q.y = Math.round(best[2]); done.push([q.x, q.y, hw]);
    }
  };
  let small = 1;                             // во сколько раз мельче обычного подписи: на крупном куске карты они иначе закрывают дома
  const mine = (c, q, draw) => (q.f && window.MapFonts ? MapFonts.pen(c, q.f, draw) : draw());      // у подписи свой шрифт (f), цвет (ink) и обводка (halo)
  function labels(c, w, P, id, G, px, o) {
    if (window.MapFonts) MapFonts.dress(c, w.o.font);
    const F = D.FONTS[id] || D.FONTS.color, base = D.labelSize(w) * small;
    w.roads.forEach((v, i) => { if (!v.t) return; const L = T.len(G.roads[i]), q = T.at(G.roads[i], L * (v.at ?? 0.5)); let a = q[2]; if (Math.cos(a) < 0) a += Math.PI; text(c, v.t, q[0], q[1], base * 0.62, P, F, { a, it: 1 }); });
    for (const q of w.wards) if (q.t && !q.off) mine(c, q, () => text(c, q.t, q.x, q.y, base * (q.s || 1), P, F, { sp: 0.05, col: q.ink, halo: q.halo }));
    for (const q of w.names) if (q.t) mine(c, q, () => text(c, q.t, q.x, q.y, base * (q.s || 1), P, F, { a: q.a, it: q.k === 'water', halo: q.halo, col: q.ink || (q.k === 'water' && !P.flat ? shadeHex(P.deep, id === 'night' ? 0.55 : -0.45) : undefined) }));
  }
  /* рамка, название, шкала */
  D.decor = (c, w, id, W, H, at = [0, 0], dark) => {      // at — какая точка картинки в углу холста: редактор рисует и кусок; dark — ночная картинка
    const nt = id === 'night' || dark, P = dark ? PAL.night : PAL[id] || PAL.color, F = D.FONTS[id] || D.FONTS.color, k = W / 1600, lite = id === 'plan' || id === 'wards'; if (window.MapFonts) MapFonts.dress(c, w.o.font); c.save(); c.setTransform(1, 0, 0, 1, -at[0], -at[1]);
    if (!lite) { const g = c.createRadialGradient(W / 2, H / 2, H * 0.55, W / 2, H / 2, W * 0.66); g.addColorStop(0, 'rgba(40,24,8,0)'); g.addColorStop(1, nt ? 'rgba(4,6,12,.55)' : id === 'ink' ? 'rgba(40,24,8,.07)' : 'rgba(60,36,12,.3)'); c.fillStyle = g; c.fillRect(0, 0, W, H); c.strokeStyle = P.ink; c.lineWidth = 7 * k; c.strokeRect(3.5 * k, 3.5 * k, W - 7 * k, H - 7 * k); c.lineWidth = 1.4 * k; c.strokeStyle = nt ? '#8a7748' : P.ink; c.strokeRect(13 * k, 13 * k, W - 26 * k, H - 26 * k); }
    const s = 40 * k, t = w.veil ? '' : (w.title || '').trim(); if (t) { c.font = `${F[1]} ${s}px "${F[0]}", serif`; const tw = Math.min(c.measureText(t).width, W * 0.7), x = W / 2, y = 52 * k, h = s * 1.5, pw = tw + s * 1.6; c.fillStyle = nt ? '#171a24' : lite ? 'rgba(255,255,255,.94)' : id === 'ink' ? '#f6f3ea' : '#efe0b9'; c.strokeStyle = nt ? '#8a7748' : P.ink; c.lineWidth = 2.2 * k; c.beginPath(); if (lite) c.roundRect(x - pw / 2, y - h / 2, pw, h, 12 * k); else { const e = s * 0.55; c.moveTo(x - pw / 2 - e, y - h / 2); c.lineTo(x + pw / 2 + e, y - h / 2); c.lineTo(x + pw / 2 + e * 0.35, y); c.lineTo(x + pw / 2 + e, y + h / 2); c.lineTo(x - pw / 2 - e, y + h / 2); c.lineTo(x - pw / 2 - e * 0.35, y); c.closePath(); } c.fill(); c.stroke(); c.fillStyle = nt ? '#f0d9a0' : P.text; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(t, x, y + s * 0.04, W * 0.7); }
    const S = W / w.W, nice = [50, 100, 200, 300, 500, 1000, 2000].filter(v => (v / T.FT) * S < W * 0.17).pop() || 50, L = (nice / T.FT) * S, x = 40 * k, y = H - 40 * k; c.lineWidth = 7 * k; c.strokeStyle = P.halo; c.beginPath(); c.moveTo(x, y); c.lineTo(x + L, y); c.stroke(); c.lineWidth = 2.6 * k; c.strokeStyle = P.text; c.beginPath(); c.moveTo(x, y - 7 * k); c.lineTo(x, y); c.lineTo(x + L, y); c.lineTo(x + L, y - 7 * k); c.moveTo(x + L / 2, y - 4 * k); c.lineTo(x + L / 2, y); c.stroke();
    text(c, `${nice} футов`, x + L / 2, y - 21 * k, 17 * k, P, ['PT Sans', '700']); c.restore();
  };
  /* город как он есть сейчас: время суток и беда или праздник (static/townmap/trouble.js); o — {S, x0, y0, x1, y1, look, ev} */
  D.kit = { poly, line, disc, path, roof, roofColor, shadeHex, blend, spin, prop, wall, prep, hexOf: v => (v[0] === '#' ? v : '#' + v.match(/\d+/g).slice(0, 3).map(n => (+n).toString(16).padStart(2, '0')).join('')) };
  D.scene = (c, w, id, o) => {
    const S = o.S, x0 = o.x0 ?? 0, y0 = o.y0 ?? 0, x1 = o.x1 ?? w.W, y1 = o.y1 ?? w.H, at = [x0 * S, y0 * S], stage = o.look === 'day' || (PAL[id] || {}).lit ? 'day' : o.look, ev = o.ev && window.TOWNE ? o.ev : null;
    const on = f => { c.save(); c.setTransform(S, 0, 0, S, -at[0], -at[1]); c.lineJoin = 'round'; f(); c.restore(); };
    D.paint(c, w, id, { S, x0, y0, x1, y1, labels: 0 }); if (ev) on(() => TOWNE.under(c, w, id, ev, S)); if (stage !== 'day') D.dim(c, w, id, S, stage, at, ev && TOWNE.dark(w, ev)); if (ev) on(() => TOWNE.over(c, w, id, ev, stage)); names(c, w, id, S, stage, at);
  };
  /* крупный кусок r = [x0, y0, x1, y1] в долях карты, шириной W точек — для подлёта на телевизоре */
  D.closeup = async (w, id, r, W = 2560, look = 'day', ev) => {
    await D.fonts(id, w); const x0 = r[0] * w.W, y0 = r[1] * w.H, x1 = r[2] * w.W, y1 = r[3] * w.H, S = W / (x1 - x0), at = [x0 * S, y0 * S], cv = document.createElement('canvas'); cv.width = W; cv.height = Math.round((y1 - y0) * S);
    const c = cv.getContext('2d'), day = look === 'day' || (PAL[id] || {}).lit; small = 0.5; try { D.scene(c, w, id, { S, x0, y0, x1, y1, look, ev }); } finally { small = 1; } if (w.o.decor !== 0) D.decor(c, w, id, w.W * S, w.H * S, at, !day && look === 'night'); return cv;
  };
  /* готовая картинка; look — day | dusk | night, у ночного стиля вид всегда один */
  D.picture = async (w, id, W = 3200, look = 'day', ev) => { await D.fonts(id, w); const cv = document.createElement('canvas'); cv.width = W; cv.height = Math.round((W * w.H) / w.W); const c = cv.getContext('2d'); const day = look === 'day' || (PAL[id] || {}).lit; D.scene(c, w, id, { S: W / w.W, look, ev }); if (w.o.decor !== 0) D.decor(c, w, id, cv.width, cv.height, [0, 0], !day && look === 'night'); return cv; };
})();
