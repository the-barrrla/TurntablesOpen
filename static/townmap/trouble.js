/* Беда и праздник: пожар, осада, наводнение, ярмарка поверх карты города. Сам город не меняется: событие — это {k — вид, v — сила 1…3,
   d — район или 0 (весь город), s — случайное число}, из него и города всегда получается одна и та же картина. Убрали событие — прежний вид.

   TOWNE.KINDS — названия; TOWNE.plan(w, ev) → что где случилось; TOWNE.under / over — рисуют под темнотой ночи и над ней (зовёт TOWNS.scene в draw.js);
   TOWNE.hits(w, ev) → {burnt, fire, wet} — номера домов, которые сгорели, горят, стоят в воде: их часы работы знает сервер (turntables/town_event.py). */
(() => {
  'use strict';
  const T = window.TOWN, { dist, lerp, clamp } = T, TAU = Math.PI * 2, E = (window.TOWNE = {});
  E.KINDS = {
    fire: { t: 'Пожар', ic: 'u-flame', v: ['Дома', 'Квартал', 'Весь район'] },
    siege: { t: 'Осада', ic: 'u-tower', v: ['Лагерь у ворот', 'С двух сторон', 'Кольцо и пролом'] },
    flood: { t: 'Наводнение', ic: 'u-water', v: ['У берега', 'По улицам', 'По крыши'] },
    fair: { t: 'Ярмарка', ic: 'u-celebrate', v: ['На площади', 'И на улицах', 'Весь город'] },
  };
  const memo = new WeakMap();
  E.plan = (w, ev) => { let m = memo.get(w); if (!m) memo.set(w, (m = new Map())); const k = JSON.stringify([ev.k, ev.v, ev.d, ev.s]); if (!m.has(k)) { if (m.size > 6) m.clear(); m.set(k, Object.assign({ k: ev.k, v: ev.v, burnt: new Set(), fire: new Set(), wet: new Set() }, PLAN[ev.k](w, ev, T.rand((ev.s * 7919 + ev.v * 31) | 0)))); } return m.get(k); };
  E.hits = (w, ev) => { const p = E.plan(w, ev); return { burnt: [...p.burnt], fire: [...p.fire], wet: [...p.wet] }; };

  const heart = b => T.mid(b.p), homes = (w, d) => { const L = d ? w.b.filter(b => b.d === d - 1) : w.b; return L.length ? L : w.b; };      // d хранится с единицы: 0 — весь город
  const blocks = (w, d) => (d ? w.blocks.filter(b => b.d === d - 1) : w.blocks);
  const hull = P => { P = P.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]); const half = L => { const q = []; for (const p of L) { while (q.length > 1 && (q[q.length - 1][0] - q[q.length - 2][0]) * (p[1] - q[q.length - 2][1]) - (q[q.length - 1][1] - q[q.length - 2][1]) * (p[0] - q[q.length - 2][0]) <= 0) q.pop(); q.push(p); } q.pop(); return q; }; return [...half(P), ...half(P.slice().reverse())]; };
  const inWater = (w, x, y, gap) => w.water.some(v => (v.k === 'river' ? T.near(v.p, x, y)[0] < v.w / 2 + gap : T.inside(v.p, x, y) || T.near(v.p, x, y, 1)[0] < gap));

  const PLAN = {
    fire(w, ev, r) {
      const L = homes(w, ev.d), c = heart(L[(r() * L.length) | 0]), all = !ev.d, n = Math.round([clamp(L.length * 0.08, 3, 9), clamp(L.length * (all ? 0.08 : 0.35), 8, 130), clamp(L.length * (all ? 0.3 : 0.85), 14, 420)][ev.v - 1]);
      const near = L.map(b => [dist(heart(b), c) * (0.82 + r() * 0.36), b]).sort((a, b) => a[0] - b[0]).slice(0, n), burnt = new Set(), fire = new Set(); near.forEach(([, b], i) => (i < n * 0.42 && r() > 0.15 ? burnt : fire).add(b.i));
      return { burnt, fire, wind: r() * TAU };
    },
    siege(w, ev, r) {
      const wall = w.walls.filter(v => !v.castle && v.loop).sort((a, b) => T.area(b.p) - T.area(a.p))[0], O = T.ccw(wall ? wall.p : T.soft(hull(w.b.length ? w.b.flatMap(b => b.p) : [[w.W * 0.4, w.H * 0.4], [w.W * 0.6, w.H * 0.4], [w.W * 0.5, w.H * 0.6]]), 1, 1)), C = T.center(O), loop = [...O, O[0]], len = T.len(loop);
      const gates = T.crossings(w).filter(g => g.wall && !g.wall.castle), a0 = gates.length ? (g => Math.atan2(g.y - C[1], g.x - C[0]))(gates[(r() * gates.length) | 0]) : r() * TAU, sides = ev.v === 1 ? [a0] : [a0, a0 + Math.PI * (0.75 + r() * 0.5)], wide = [0.55, 0.62, 9][ev.v - 1];
      const turn = a => Math.abs(((a % TAU) + TAU * 1.5) % TAU - Math.PI), here = a => sides.some(s => turn(a - s) < wide), free = (x, y, g) => x > 14 && y > 14 && x < w.W - 14 && y < w.H - 14 && !inWater(w, x, y, g) && !w.b.some(b => dist(heart(b), [x, y]) < 14 + g) && !T.inside(O, x, y);
      const out = (s, d) => { const q = T.at(loop, s), n = [Math.sin(q[2]), -Math.cos(q[2])], k = T.inside(O, q[0] + n[0] * 3, q[1] + n[1] * 3) ? -1 : 1; return [q[0] + n[0] * d * k, q[1] + n[1] * d * k, Math.atan2(-n[1] * k, -n[0] * k)]; };
      const roads = w.roads.map(T.lineOf), onRoad = (x, y, g) => roads.some((p, i) => T.near(p, x, y)[0] < w.roads[i].w / 2 + g), tents = [], camp = [], stakes = [], guns = [], fires = [];
      const near = 58 + r() * 8; let lastGun = -99, lastFire = -99;
      for (let s = 0; s < len; s += 7) { const q = out(s, near), a = Math.atan2(q[1] - C[1], q[0] - C[0]); if (!here(a)) continue; if (free(q[0], q[1], 2) && !onRoad(q[0], q[1], 3)) stakes.push(q); const g = out(s, near + 17); if (s - lastGun > 105 && free(g[0], g[1], 6) && !onRoad(g[0], g[1], 7)) { guns.push(g); lastGun = s; } }
      for (let s = 0; s < len; s += 11) for (let row = 0; row < 3 + ev.v; row++) {
        const q = out(s + (r() - 0.5) * 7, near + 38 + row * 14 + (r() - 0.5) * 6), a = Math.atan2(q[1] - C[1], q[0] - C[0]); if (!here(a) || r() < 0.16 + row * 0.07 || !free(q[0], q[1], 7) || onRoad(q[0], q[1], 7) || tents.some(t => dist(t, q) < 12) || guns.some(t => dist(t, q) < 16)) continue;
        if (row && s - lastFire > 46 && r() < 0.5) { fires.push([q[0], q[1]]); lastFire = s; } else tents.push([q[0], q[1], q[2] + (r() - 0.5) * 0.5, 0.9 + r() * 0.35]); camp.push([q[0], q[1], 11 + r() * 6]);
      }
      const big = tents.length ? tents[(tents.length / 2) | 0] : null; if (big) big[3] = 2.1;
      const L = w.b.map(b => [Math.min(...guns.map(g => dist(g, heart(b)))), b]).sort((a, b) => a[0] - b[0]), burnt = new Set(), fire = new Set();
      if (ev.v > 1 && guns.length) L.slice(0, ev.v === 2 ? 8 : 34).forEach(([, b]) => { if (r() < 0.55) (r() < 0.35 ? fire : burnt).add(b.i); });
      const gap = ev.v === 3 && wall && guns.length ? (() => { const g = guns[0], n = T.near(O, g[0], g[1], 1); return lerp(O[n[1]], O[(n[1] + 1) % O.length], n[2]); })() : null;
      return { tents, camp, stakes, guns, fires, burnt, fire, gap, gates, hue: ['#a8322a', '#2f5f8a', '#3f6b3c', '#4a3a5a'][(r() * 4) | 0], wall, wind: r() * TAU };
    },
    flood(w, ev, r) {
      const D = [], rise = [15, 36, 74][ev.v - 1], ns = T.noise((ev.s * 13 + 5) | 0), put = (x, y, q) => D.push([x, y, q * (0.72 + ns(x * 0.021, y * 0.021) * 0.6)]), mine = blocks(w, ev.d), close = (x, y) => !ev.d || mine.some(b => T.inside(b.p, x, y) || T.near(b.p, x, y, 1)[0] < 12), bank = ev.d ? Math.min(rise, 26) : rise;
      w.water.forEach(v => { const p = v.k === 'river' ? T.lineOf(v) : [...v.p, v.p[0]], L = T.len(p); for (let d = 0; d < L; d += 9) { const q = T.at(p, d); if (close(q[0], q[1])) put(q[0], q[1], (v.k === 'river' ? v.w / 2 : 0) + bank); } });
      if (ev.d) for (const b of mine) if (r() < [0.4, 0.75, 1][ev.v - 1]) { const B = T.box(b.p); for (let x = B[0]; x <= B[2]; x += 9) for (let y = B[1]; y <= B[3]; y += 9) if (T.inside(b.p, x, y)) put(x, y, 14); }
      if (!D.length) {                       // реки нет: паводок с низины
        const L = homes(w, ev.d), c = heart(L[(r() * L.length) | 0]), R = [70, 130, 230][ev.v - 1]; for (let x = -R; x <= R; x += 10) for (let y = -R; y <= R; y += 10) if (Math.hypot(x, y * 1.25) < R * (0.6 + ns(x * 0.013 + 9, y * 0.013) * 0.7)) put(c[0] + x, c[1] + y, 15);
      }
      const G = 40, grid = new Map(); D.forEach(q => { const k = ((q[0] / G) | 0) + ':' + ((q[1] / G) | 0); if (!grid.has(k)) grid.set(k, []); grid.get(k).push(q); });
      const wetAt = (x, y, more = 0) => { const i = (x / G) | 0, j = (y / G) | 0, n = Math.ceil((rise + 40) / G); for (let a = -n; a <= n; a++) for (let b = -n; b <= n; b++) for (const q of grid.get(i + a + ':' + (j + b)) || []) if (Math.hypot(q[0] - x, q[1] - y) < q[2] - more) return true; return false; };
      const wet = new Set(w.b.filter(b => { const c = heart(b); return wetAt(c[0], c[1], 1); }).map(b => b.i)), drift = [];
      w.roads.forEach((v, i) => { const p = T.lineOf(v), L = T.len(p); for (let d = 20; d < L; d += 46) { const q = T.at(p, d); if (r() < 0.5 && wetAt(q[0], q[1], 8) && !inWater(w, q[0], q[1], 4)) drift.push([q[0], q[1], q[2] + (r() - 0.5), r() < 0.38 ? 'boat' : r() < 0.5 ? 'barrel' : 'plank']); } });
      const waves = []; for (let i = 0; i < D.length; i += 5) { const q = D[i], a = r() * TAU, u = r() * q[2] * 0.8; waves.push([q[0] + Math.cos(a) * u, q[1] + Math.sin(a) * u]); }
      return { D, wet, drift, waves };
    },
    fair(w, ev, r) {
      const B = blocks(w, ev.d), yard = B.filter(b => b.k === 'market').sort((a, b) => T.area(b.p) - T.area(a.p))[0] || B.filter(b => ['park', 'temple'].includes(b.k)).sort((a, b) => T.area(b.p) - T.area(a.p))[0], H = homes(w, ev.d), c = yard ? T.center(yard.p) : T.mid(H.map(heart)), far = [130, 260, 1e9][ev.v - 1];
      const shape = yard ? yard.p : null, busy = (x, y, g) => w.b.some(b => dist(heart(b), [x, y]) < 60 && (T.inside(b.p, x, y) || T.near(b.p, x, y, 1)[0] < g)) || w.props.some(q => q.k !== 'stall' && Math.hypot(q.x - x, q.y - y) < g + (q.k === 'fountain' ? 9 : 5)) || inWater(w, x, y, g), tents = [], folk = [], rope = [], stalls = [];
      const R = shape ? Math.hypot(...T.box(shape).slice(2).map((v, i) => v - T.box(shape)[i])) / 2 : 95; const spotIn = () => { const a = r() * TAU, d = Math.sqrt(r()) * R; return [c[0] + Math.cos(a) * d, c[1] + Math.sin(a) * d]; };
      for (let i = 0, n = [4, 6, 9][ev.v - 1]; i < 700 && tents.length < n; i++) { const p = spotIn(), q = tents.length ? 8 + r() * 4 : 13; if (shape && !(T.inside(shape, p[0], p[1]) && T.near(shape, p[0], p[1], 1)[0] > q)) continue; if (busy(p[0], p[1], q + 1) || tents.some(t => dist(t, p) < t[2] + q + 3)) continue; tents.push([p[0], p[1], q, (r() * 5) | 0]); }
      for (let i = 0, n = [90, 190, 260][ev.v - 1]; i < n * 3 && folk.length < n; i++) { const p = spotIn(); if ((shape && !T.inside(shape, p[0], p[1])) || busy(p[0], p[1], 1) || tents.some(t => dist(t, p) < t[2] + 1)) continue; folk.push([p[0], p[1], (r() * 7) | 0]); }
      const G = [w.blocks.length ? 'main' : 'road', 'main']; let flip = 0;
      w.roads.forEach(v => { if (!G.includes(v.k) && !(ev.v === 3 && v.u)) return; const p = T.lineOf(v), L = T.len(p); for (let d = 10; d < L; d += 19) { const q = T.at(p, d); if (dist(q, c) > far || (ev.d && !B.some(b => T.near(b.p, q[0], q[1], 1)[0] < 16 || T.inside(b.p, q[0], q[1]))) || !w.b.some(b => dist(heart(b), q) < 34)) continue; const n = [-Math.sin(q[2]), Math.cos(q[2])], h = v.w / 2 + 5; rope.push([[q[0] + n[0] * h, q[1] + n[1] * h], [q[0] - n[0] * h, q[1] - n[1] * h], (d / 19) | 0]);
        if (ev.v > 1 && !inWater(w, q[0], q[1], 6)) { flip = !flip; const z = T.at(p, d + 9.5), m = (v.w / 2 - 2) * (flip ? 1 : -1); stalls.push({ k: 'stall', x: z[0] - Math.sin(z[2]) * m, y: z[1] + Math.cos(z[2]) * m, a: z[2] }); }
        for (let k = 0; k < ev.v * 3; k++) { const z = T.at(p, d + r() * 19), m = (r() - 0.5) * v.w * 0.8; folk.push([z[0] - Math.sin(z[2]) * m, z[1] + Math.cos(z[2]) * m, (r() * 7) | 0]); } } });
      /* от середины площади к краям — лучи флажков; у ворот — шатры приезжих */
      if (shape) { const n = 9, a0 = r(); for (let i = 0; i < n; i++) { const a = a0 + (i / n) * TAU, u = [Math.cos(a), Math.sin(a)]; let d = 0; while (d < 190 && T.inside(shape, c[0] + u[0] * (d + 4), c[1] + u[1] * (d + 4))) d += 3; if (d > 26) rope.push([[c[0] + u[0] * 8, c[1] + u[1] * 8], [c[0] + u[0] * d, c[1] + u[1] * d], i]); } }
      if (ev.v === 3) for (const g of T.crossings(w).filter(q => q.wall && !q.wall.castle)) { const o = T.center(g.wall.p), a = Math.atan2(g.y - o[1], g.x - o[0]); for (let i = 0; i < 26; i++) { const d = 26 + r() * 62, t = a + (r() - 0.5) * 1.5, x = g.x + Math.cos(t) * d, y = g.y + Math.sin(t) * d, q = 6 + r() * 4; if (x < 16 || y < 16 || x > w.W - 16 || y > w.H - 16 || busy(x, y, q) || tents.some(v => dist(v, [x, y]) < v[2] + q + 2) || w.roads.some(v => T.near(v.p, x, y)[0] < v.w / 2 + q) || T.inside(g.wall.p, x, y)) continue; tents.push([x, y, q, (r() * 5) | 0]); } }
      /* в деревне площадь мала: шатры встают на лугу вокруг неё */
      const woods = (x, y, g) => { for (let i = 0; i < w.trees.length; i += 3) if (Math.hypot(w.trees[i] - x, w.trees[i + 1] - y) < g) return true; return false; };
      if (!w.walls.length) for (let i = 0, n = tents.length + [3, 6, 12][ev.v - 1]; i < 900 && tents.length < n; i++) { const a = r() * TAU, d = (shape ? 24 : 12) + Math.sqrt(i / 900) * (60 + ev.v * 34), x = c[0] + Math.cos(a) * d, y = c[1] + Math.sin(a) * d, q = tents.length ? 6.5 + r() * 4 : 12; if (x < 20 || y < 20 || x > w.W - 20 || y > w.H - 20 || busy(x, y, q + 2) || woods(x, y, q + 5) || tents.some(v => dist(v, [x, y]) < v[2] + q + 3) || w.roads.some(v => T.near(v.p, x, y)[0] < v.w / 2 + q + 1)) continue; tents.push([x, y, q, (r() * 5) | 0]); for (let k = 0; k < 7; k++) { const b = r() * TAU, z = q + 2 + r() * 8, fx = x + Math.cos(b) * z, fy = y + Math.sin(b) * z; if (!busy(fx, fy, 1)) folk.push([fx, fy, (r() * 7) | 0]); } }
      const sky = []; if (ev.v > 1) for (let i = 0; i < [0, 4, 9][ev.v - 1]; i++) sky.push([c[0] + (r() - 0.5) * 330, c[1] + (r() - 0.5) * 230, 22 + r() * 26, (r() * 5) | 0]);
      return { tents, folk, rope, stalls, sky, c };
    },
  };

  /* ---------- краски под стиль ---------- */
  const FLAME = { ink: ['#b23a22', '#e5a184', '#f6f3ea'], parchment: ['#a8401c', '#d98a3c', '#f3d48a'] }, GAY = ['#c9402f', '#2f7f9a', '#e0a52e', '#4f8a45', '#8a4f9a'], COATS = ['#8a4b32', '#c9a24a', '#4a6a86', '#6b7a45', '#a8443a', '#efe2c4', '#5a4668'];
  const tone = (id, K, c) => (id === 'ink' ? K.blend(c, '#f6f3ea', 0.55) : id === 'parchment' ? K.blend(c, '#c79a5c', 0.42) : id === 'night' ? K.blend(c, '#1c2230', 0.35) : id === 'plan' ? K.blend(c, '#ffffff', 0.25) : c);
  const blob = (c, x, y, r, col) => { const g = c.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, col(1)); g.addColorStop(0.45, col(0.42)); g.addColorStop(1, col(0)); c.fillStyle = g; c.fillRect(x - r, y - r, r * 2, r * 2); };

  function charred(c, w, id, p, K, P, S) {
    const by = new Map(w.b.map(b => [b.i, b])), flat = id === 'ink' || id === 'plan';
    c.save(); c.globalAlpha = flat ? 0.12 : 0.2; for (const i of [...p.burnt, ...p.fire]) { const m = heart(by.get(i)); K.disc(c, m[0], m[1], 13, '#1d1512'); } c.restore();
    for (const i of p.burnt) { const b = by.get(i), r = T.rand(i * 31 + 3); for (const q of T.parts(b)) { K.poly(c, q, '#2a2320', P.ink, P.line); const m = T.mid(q); c.strokeStyle = '#5b4638'; c.lineWidth = 0.9; for (let k = 0; k < 3; k++) { const a = lerp(q[(r() * q.length) | 0], m, 0.25 + r() * 0.3), z = lerp(q[(r() * q.length) | 0], m, 0.25 + r() * 0.3); c.beginPath(); c.moveTo(a[0], a[1]); c.lineTo(z[0], z[1]); c.stroke(); } for (let k = 0; k < 4; k++) { const z = lerp(q[(r() * q.length) | 0], m, r() * 0.9); K.disc(c, z[0], z[1], 0.55, FLAME[id] ? FLAME[id][0] : '#e8662a'); } } }
    for (const i of p.fire) { const b = by.get(i); for (const q of T.parts(b)) K.roof(c, q, K.blend(K.hexOf(K.roofColor(b, P, w, id)), '#3b150a', 0.45), P, S, K.spin(i)); }
  }
  /* языки пламени и дым; stage — день, вечер или ночь */
  function blaze(c, w, id, p, K, stage) {
    const by = new Map(w.b.map(b => [b.i, b])), F = FLAME[id] || ['#dd4f1c', '#f59a2b', '#ffe48a'], dark = stage !== 'day' || id === 'night', L = [...p.fire].map(i => by.get(i)); if (!L.length && !p.burnt.size) return;
    c.save(); c.globalCompositeOperation = 'lighter'; for (const b of L) { const m = heart(b); blob(c, m[0], m[1], dark ? 34 : 22, a => `rgba(255,120,40,${a * (dark ? 0.55 : 0.3) * Math.min(1, 3.2 / Math.sqrt(L.length))})`); } c.restore();
    const tongue = (x, y, h, k, lean) => { c.beginPath(); c.moveTo(x - h * 0.34, y); c.bezierCurveTo(x - h * 0.5, y - h * 0.42, x - h * 0.06 + lean * 0.4, y - h * 0.5, x + lean, y - h); c.bezierCurveTo(x + h * 0.12 + lean * 0.4, y - h * 0.55, x + h * 0.52, y - h * 0.4, x + h * 0.34, y); c.quadraticCurveTo(x, y + h * 0.22, x - h * 0.34, y); c.closePath(); c.fillStyle = F[k]; c.fill(); };
    for (const b of L) { const r = T.rand(b.i * 13 + 1), m = heart(b), n = 2 + ((r() * 3) | 0); for (let k = 0; k < n; k++) { const z = lerp(b.p[(r() * b.p.length) | 0], m, 0.35 + r() * 0.5), h = 6 + r() * 6, lean = Math.cos(p.wind) * h * 0.28; tongue(z[0], z[1] + 1.5, h, 0, lean); tongue(z[0], z[1] + 1.2, h * 0.68, 1, lean * 0.7); tongue(z[0], z[1] + 0.8, h * 0.36, 2, lean * 0.4); } }
    const src = [...L, ...[...p.burnt].map(i => by.get(i))], step = Math.max(1, Math.ceil(src.length / 16)), tint = id === 'ink' ? '92,86,78' : dark ? '34,32,40' : '96,88,84';
    /* дым собираем отдельно, непрозрачными клубами, и кладём на карту разом: так он ровный */
    const A = c.getTransform(), cv = document.createElement('canvas'), z = 0.5; cv.width = Math.ceil(c.canvas.width * z); cv.height = Math.ceil(c.canvas.height * z); const s = cv.getContext('2d'); s.setTransform(A.a * z, 0, 0, A.d * z, A.e * z, A.f * z);
    for (let i = 0; i < src.length; i += step) { const m = heart(src[i]), r = T.rand(src[i].i * 7 + 2); for (let k = 0; k < 9; k++) { const d = 7 + k * 13, x = m[0] + Math.cos(p.wind) * d + (r() - 0.5) * (6 + k * 3), y = m[1] - 6 + Math.sin(p.wind) * d * 0.8 + (r() - 0.5) * (6 + k * 3); blob(s, x, y, 9 + k * 4.5, a => `rgba(${tint},${a * 0.62 * (1 - k / 9.5)})`); } }
    c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = dark ? 0.6 : 0.62; c.imageSmoothingQuality = 'high'; c.drawImage(cv, 0, 0, c.canvas.width, c.canvas.height); c.restore();
  }

  const UNDER = {
    fire: charred,
    siege(c, w, id, p, K, P, S) {
      const mud = id === 'ink' ? '#f6f3ea' : id === 'plan' ? '#e2ddd0' : K.blend(P.yard, P.edge, 0.22), cloth = id === 'night' ? '#8d8a86' : P.snow ? '#efe9dd' : '#eadfc4', hue = tone(id, K, p.hue);
      for (const q of p.camp) K.disc(c, q[0], q[1], q[2] + 1.2, id === 'ink' ? '#bdb7ab' : K.blend(mud, P.edge, 0.3)); for (const q of p.camp) K.disc(c, q[0], q[1], q[2], mud);
      charred(c, w, id, p, K, P, S);
      if (p.gap) { const r = T.rand(77); K.disc(c, p.gap[0], p.gap[1], p.wall.w * 1.7, mud); for (let i = 0; i < 26; i++) { const a = r() * TAU, d = Math.sqrt(r()) * p.wall.w * 2.4; K.disc(c, p.gap[0] + Math.cos(a) * d, p.gap[1] + Math.sin(a) * d, 0.9 + r() * 1.7, P.wall, P.wall2, 0.5); } }
      c.lineCap = 'round'; for (const q of p.stakes) { c.save(); c.translate(q[0], q[1]); c.rotate(q[2]); for (const s of [-2, 1.6]) { K.line(c, [[-2.6, s - 1.6], [2.8, s + 1.6]], P.ink, 1.5); K.line(c, [[-2.6, s + 1.6], [2.8, s - 1.6]], P.ink, 1.5); K.line(c, [[-2.6, s - 1.6], [2.8, s + 1.6]], P.wood, 0.9); K.line(c, [[-2.6, s + 1.6], [2.8, s - 1.6]], P.wood, 0.9); } c.restore(); }
      for (const t of p.tents) {
        c.save(); c.translate(t[0], t[1]); c.rotate(t[2]); const s = t[3], big = s > 2; c.fillStyle = P.shade; c.fillRect(-4 * s + 1.4, -3 * s + 1.8, 8 * s, 6 * s);
        if (big) { K.disc(c, 0, 0, 4.4 * s, cloth, P.ink, 0.6); for (let i = 0; i < 8; i += 2) { c.beginPath(); c.moveTo(0, 0); c.arc(0, 0, 4.4 * s, (i * TAU) / 8, ((i + 1) * TAU) / 8); c.closePath(); c.fillStyle = hue; c.fill(); } K.disc(c, 0, 0, 1.1, P.ink); K.poly(c, [[0, 0], [9, -3.4], [9, 2.6]], hue, P.ink, 0.5); }
        else { K.poly(c, [[-4 * s, -3 * s], [4 * s, -3 * s], [4 * s, 0], [-4 * s, 0]], cloth, P.ink, 0.45); K.poly(c, [[-4 * s, 0], [4 * s, 0], [4 * s, 3 * s], [-4 * s, 3 * s]], K.blend(cloth, '#5a4630', 0.3), P.ink, 0.45); K.poly(c, [[4 * s, -1 * s], [4 * s, 1 * s], [2.6 * s, 0]], hue); }
        c.restore();
      }
      for (const g of p.guns) { c.save(); c.translate(g[0], g[1]); c.rotate(g[2]); c.fillStyle = P.shade; c.fillRect(-7, -3.5, 16, 10); for (const y of [-4, 4]) K.poly(c, [[-7, y - 0.9], [8, y - 0.9], [8, y + 0.9], [-7, y + 0.9]], P.wood, P.ink, 0.5); for (const x of [-5, 1, 6]) K.poly(c, [[x - 0.8, -4], [x + 0.8, -4], [x + 0.8, 4], [x - 0.8, 4]], P.wood, P.ink, 0.45); K.line(c, [[-9, 0], [9, 0]], P.ink, 2.2); K.line(c, [[-9, 0], [9, 0]], P.wood, 1.4); K.disc(c, -9.5, 0, 2.2, P.wall, P.ink, 0.6); for (const x of [-5, 6]) for (const y of [-5.6, 5.6]) K.disc(c, x, y, 1.3, P.wood, P.ink, 0.5); c.restore(); }
      for (const f of p.fires) K.prop(c, { k: 'fire', x: f[0], y: f[1] }, P, id, S);
      for (const g of p.gates) { c.save(); c.translate(g.x, g.y); c.rotate(g.a); K.poly(c, [[-1.6, -g.w / 2], [1.6, -g.w / 2], [1.6, g.w / 2], [-1.6, g.w / 2]], '#4a3320', '#1d140c', 0.6); c.restore(); }
    },
    flood(c, w, id, p, K, P, S) {
      const A = c.getTransform(), cv = document.createElement('canvas'); cv.width = c.canvas.width; cv.height = c.canvas.height; const m = cv.getContext('2d'); m.setTransform(A); const muddy = id === 'ink' || id === 'plan' || id === 'night' ? P.water : K.blend(P.water, '#8a7a55', 0.24);
      for (const [q, col] of [[2.6, id === 'ink' ? P.ink : K.blend(P.foam, muddy, 0.25)], [1.6, muddy]]) { m.fillStyle = col; for (const d of p.D) { m.beginPath(); m.arc(d[0], d[1], d[2] + q - 1.6, 0, TAU); m.fill(); } }
      c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = id === 'ink' ? 0.9 : 0.84; c.drawImage(cv, 0, 0); c.restore();
      c.save(); c.strokeStyle = P.foam; c.lineCap = 'round'; c.lineWidth = 0.7; c.globalAlpha = 0.75; for (const q of p.waves) { c.beginPath(); c.moveTo(q[0] - 4, q[1]); c.quadraticCurveTo(q[0] - 2, q[1] - 1.4, q[0], q[1]); c.quadraticCurveTo(q[0] + 2, q[1] + 1.4, q[0] + 4, q[1]); c.stroke(); } c.restore();
      for (const b of w.b) if (p.wet.has(b.i)) for (const q of T.parts(b)) { c.save(); c.globalAlpha = 0.9; K.line(c, q, P.foam, 2.2, 1); c.restore(); K.roof(c, q, K.roofColor(b, P, w, id), P, S, K.spin(b.i * 7 + 3)); }
      if (p.v === 3) { c.save(); c.globalAlpha = 0.2; for (const b of w.b) if (p.wet.has(b.i)) for (const q of T.parts(b)) K.poly(c, q, muddy); c.restore(); }
      const cross = K.prep(w).cross; for (const v of w.walls) K.wall(c, v, P, cross.filter(g => g.wall === v), S);
      for (const q of p.drift) { if (q[3] === 'boat') { K.prop(c, { k: 'boat', x: q[0], y: q[1], a: q[2], s: 0.62 }, P, id, S); continue; } c.save(); c.translate(q[0], q[1]); c.rotate(q[2]); if (q[3] === 'plank') K.poly(c, [[-4, -0.8], [4, -0.8], [4, 0.8], [-4, 0.8]], P.wood, P.ink, 0.4); else { K.disc(c, 0, 0, 1.9, P.wood, P.ink, 0.5); K.line(c, [[-1.6, 0], [1.6, 0]], P.ink, 0.4); } c.restore(); }
    },
    fair(c, w, id, p, K, P, S) {
      const gay = GAY.map(q => tone(id, K, q)), coat = COATS.map(q => tone(id, K, q)), white = id === 'night' ? '#b9b3a4' : '#fff4dc';
      for (const s of p.stalls) K.prop(c, s, P, id, S);
      for (const f of p.folk) { K.disc(c, f[0] + 0.4, f[1] + 0.5, 1, P.shade); K.disc(c, f[0], f[1], 0.95, coat[f[2]], S > 1.6 ? P.ink : null, 0.25); }
      for (const t of p.tents) { K.disc(c, t[0] + 1.8, t[1] + 2.4, t[2], P.shade); K.disc(c, t[0], t[1], t[2], white, P.ink, 0.6); for (let i = 0; i < 12; i += 2) { c.beginPath(); c.moveTo(t[0], t[1]); c.arc(t[0], t[1], t[2], (i * TAU) / 12, ((i + 1) * TAU) / 12); c.closePath(); c.fillStyle = gay[t[3]]; c.fill(); } K.disc(c, t[0], t[1], t[2], null, P.ink, 0.6); K.disc(c, t[0], t[1], 1.1, gay[(t[3] + 2) % 5], P.ink, 0.4); K.poly(c, [[t[0], t[1]], [t[0] + 6, t[1] - 4.6], [t[0] + 5, t[1] - 0.8]], gay[(t[3] + 2) % 5], P.ink, 0.35); }
      for (const [a, b, n] of p.rope) { const m = lerp(a, b, 0.5), L = dist(a, b), k = Math.max(4, Math.round(L / 4)), sag = [m[0] + 1.4, m[1] + 2.6], at = t => { const u = lerp(a, sag, t), v = lerp(sag, b, t); return lerp(u, v, t); }; c.strokeStyle = P.ink; c.lineWidth = 0.5; c.beginPath(); c.moveTo(a[0], a[1]); c.quadraticCurveTo(sag[0], sag[1], b[0], b[1]); c.stroke(); for (let i = 0; i < k; i++) { const u = at((i + 0.15) / k), v = at((i + 0.85) / k), z = lerp(u, v, 0.5); K.poly(c, [u, v, [z[0] + 0.9, z[1] + 4.4]], gay[(i + n) % 5], id === 'ink' ? P.ink : 'rgba(40,24,12,.55)', 0.3); } }
    },
  };
  const OVER = {
    fire: blaze,
    siege(c, w, id, p, K, stage) { blaze(c, w, id, p, K, stage); const dark = stage !== 'day' || id === 'night'; if (!dark) return; c.save(); c.globalCompositeOperation = 'lighter'; for (const f of p.fires) blob(c, f[0], f[1], 26, a => `rgba(255,150,60,${a * 0.6})`); for (const t of p.tents) if (K.spin((t[0] * 7) | 0) < 0.3) blob(c, t[0], t[1], 10, a => `rgba(255,190,100,${a * 0.4})`); c.restore(); },
    flood() {},
    fair(c, w, id, p, K, stage) {
      if (stage === 'day' && id !== 'night') return; const RGB = ['255,110,80', '110,200,255', '255,205,90', '140,230,120', '220,140,255']; c.save(); c.globalCompositeOperation = 'lighter';
      for (const t of p.tents) blob(c, t[0], t[1], t[2] * 2.3, a => `rgba(255,190,100,${a * 0.5})`); for (const [a, b, n] of p.rope) for (const t of [0.15, 0.5, 0.85]) { const z = lerp(a, b, t); blob(c, z[0], z[1], 6.5, q => `rgba(${RGB[(n + t * 7) | 0 % 5] || RGB[n % 5]},${q * 0.6})`); }
      if (stage === 'night' || id === 'night') for (const f of p.sky) { const n = 18; for (let i = 0; i < n; i++) { const a = (i / n) * TAU, x = Math.cos(a), y = Math.sin(a), g = c.createLinearGradient(f[0] + x * f[2] * 0.2, f[1] + y * f[2] * 0.2, f[0] + x * f[2], f[1] + y * f[2]); g.addColorStop(0, `rgba(${RGB[f[3]]},0)`); g.addColorStop(1, `rgba(${RGB[f[3]]},.95)`); c.strokeStyle = g; c.lineWidth = 0.9; c.beginPath(); c.moveTo(f[0] + x * f[2] * 0.2, f[1] + y * f[2] * 0.2); c.lineTo(f[0] + x * f[2], f[1] + y * f[2]); c.stroke(); blob(c, f[0] + x * f[2], f[1] + y * f[2], 3.2, q => `rgba(${RGB[f[3]]},${q})`); } blob(c, f[0], f[1], f[2] * 1.3, q => `rgba(${RGB[f[3]]},${q * 0.22})`); }
      c.restore();
    },
  };
  E.under = (c, w, id, ev, S) => { const p = E.plan(w, ev), K = TOWNS.kit; UNDER[ev.k](c, w, id, p, K, TOWNS.PAL[id] || TOWNS.PAL.color, S); };
  E.over = (c, w, id, ev, stage) => { const p = E.plan(w, ev); OVER[ev.k](c, w, id, p, TOWNS.kit, stage); };
  E.dark = (w, ev) => { const p = E.plan(w, ev); return b => p.burnt.has(b.i) || p.fire.has(b.i) || (p.wet.has(b.i) && p.v > 1); };      // в этих домах ночью свет не горит
})();
