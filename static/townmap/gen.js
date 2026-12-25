/* Генератор города и деревни. Всё держится на сетке ячеек (диаграмма Вороного): по её рёбрам идут улицы, река, берег и стена,
   поэтому они никогда не спорят друг с другом. Ячейка внутри города — квартал, его режут на участки; снаружи — поле, луг или лес.

   TOWN.make({size, seed, water: none|river|lake|coast, wall: 1, castle: 1, name}) → поселение (см. town.js). Одно и то же число — одно и то же место. */
(() => {
  'use strict';
  const T = window.TOWN, { rand, pick, mix, dist, lerp, area, mid, center, inset, cut, clamp } = T, TAU = Math.PI * 2;
  /* размер: название, ячеек, поперечник ячейки, ворот, сколько домов в деревне */
  const rural = s => !!T.SIZES[s].homes;
  T.rural = rural;

  /* ---------- сетка ячеек ---------- */
  function mesh(pts, W, H, M) {
    const V = [], grid = new Map(), cells = [], box = [[-M, -M], [W + M, -M], [W + M, H + M], [-M, H + M]];
    const vert = q => { const gx = Math.floor(q[0]), gy = Math.floor(q[1]); for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) for (const k of grid.get((gx + i) * 100003 + gy + j) || []) if (dist(V[k], q) < 0.6) return k; V.push([q[0], q[1]]); const key = gx * 100003 + gy; grid.has(key) ? grid.get(key).push(V.length - 1) : grid.set(key, [V.length - 1]); return V.length - 1; };
    pts.forEach((p, i) => {
      let q = box, far = 1e9;
      const near = pts.map((o, j) => [dist(o, p), o, j]).filter(e => e[2] !== i).sort((a, b) => a[0] - b[0]);
      for (const [d, o] of near) { if (d > far * 2) break; const m = lerp(p, o, 0.5); q = cut(q, m, [m[0] - (o[1] - p[1]), m[1] + (o[0] - p[0])]); far = Math.max(...q.map(v => dist(v, p))); }
      cells.push({ i, v: q.map(vert) });
    });
    return { V, cells };
  }
  function weld(g, lim) {                    // короткие рёбра схлопнуть: иначе у кварталов огрызки углов
    const to = g.V.map((_, i) => i), root = i => (to[i] === i ? i : (to[i] = root(to[i])));
    for (const c of g.cells) for (let k = 0; k < c.v.length; k++) { const a = root(c.v[k]), b = root(c.v[(k + 1) % c.v.length]); if (a !== b && dist(g.V[a], g.V[b]) < lim) { g.V[a] = lerp(g.V[a], g.V[b], 0.5); to[b] = a; } }
    for (const c of g.cells) { const v = c.v.map(root); c.v = v.filter((q, i) => q !== v[(i + 1) % v.length]); }
    return link(g);
  }
  function link(g) {                         // рёбра и соседи заново
    g.cells = g.cells.filter(c => c.v.length > 2);
    g.cells.forEach((c, i) => { c.i = i; });
    const E = new Map(); g.adj = g.V.map(() => []);
    for (const c of g.cells) c.v.forEach((a, k) => { const b = c.v[(k + 1) % c.v.length], key = Math.min(a, b) * 1e5 + Math.max(a, b); let e = E.get(key); if (!e) { e = { a, b, c: [] }; E.set(key, e); g.adj[a].push(e); g.adj[b].push(e); } e.c.push(c); });
    for (const c of g.cells) { c.e = c.v.map((a, k) => { const b = c.v[(k + 1) % c.v.length]; return E.get(Math.min(a, b) * 1e5 + Math.max(a, b)); }); c.n = c.e.map(e => e.c.find(o => o !== c)).filter(Boolean); }
    g.E = [...E.values()]; g.poly = c => c.v.map(i => g.V[i]);
    return g;
  }
  /* мостам нужны вершины, где улица подходит с обоих берегов; в сетке у вершины три ребра, поэтому короткое ребро реки стягиваем в точку */
  function fords(g, line, ok, gap) {
    const V = g.V, side = i => { const v = line[i], e = g.adj[v].find(q => ![line[i - 1], line[i + 1]].includes(q.a === v ? q.b : q.a)); if (!e) return 0; const o = V[e.a === v ? e.b : e.a], a = V[line[i - 1]], b = V[line[i + 1]]; return Math.sign((b[0] - a[0]) * (o[1] - V[v][1]) - (b[1] - a[1]) * (o[0] - V[v][0])); };
    const L = []; for (let i = 1; i < line.length - 2; i++) if (side(i) * side(i + 1) < 0) { const m = lerp(V[line[i]], V[line[i + 1]], 0.5), s = ok(m); if (s) L.push([dist(V[line[i]], V[line[i + 1]]) * s, line[i], line[i + 1], m]); }
    const at = []; for (const [, a, b, m] of L.sort((x, y) => x[0] - y[0])) if (at.every(q => dist(q, m) > gap && !q.v.includes(a) && !q.v.includes(b))) at.push(Object.assign(m, { v: [a, b] }));
    for (const m of at) { const [a, b] = m.v; V[a] = [m[0], m[1]]; for (const c of g.cells) if (c.v.includes(b)) { c.v = c.v.map(v => (v === b ? a : v)); c.v = c.v.filter((v, i) => v !== c.v[(i + 1) % c.v.length]); } line = line.filter(v => v !== b); }
    if (at.length) link(g); return line;
  }
  /* кратчайший путь по рёбрам: cost(ребро, из, в) — бесконечность, если нельзя */
  function route(g, from, goal, cost) {
    const D = new Map([[from, 0]]), prev = new Map(), heap = [[0, from]], done = new Set();
    while (heap.length) {
      let k = 0; for (let i = 1; i < heap.length; i++) if (heap[i][0] < heap[k][0]) k = i;
      const [d, v] = heap.splice(k, 1)[0]; if (done.has(v)) continue; done.add(v);
      if (goal(v)) { const out = [v]; let q = v; while (prev.has(q)) { q = prev.get(q); out.push(q); } return out.reverse(); }
      for (const e of g.adj[v]) { const o = e.a === v ? e.b : e.a; if (done.has(o)) continue; const c = d + cost(e, v, o); if (c < (D.get(o) ?? 1e15) && c < 1e15) { D.set(o, c); prev.set(o, v); heap.push([c, o]); } }
    }
    return null;
  }

  /* ---------- участки ---------- */
  function lots(p, min, r, o, out = []) {
    const a = area(p); if (a < min * (0.85 + r() * 0.95)) { out.push(p); return out; }
    let k = 0, L = 0; p.forEach((u, i) => { const d = dist(u, p[(i + 1) % p.length]); if (d > L) { L = d; k = i; } });
    const u = p[k], v = p[(k + 1) % p.length], t = 0.5 + (r() - 0.5) * o.mess, m = lerp(u, v, t), ang = Math.atan2(v[1] - u[1], v[0] - u[0]) + Math.PI / 2 + (a > min * 5 ? (r() - 0.5) * o.mess * 0.5 : 0), q = [m[0] + Math.cos(ang), m[1] + Math.sin(ang)];
    const gap = a > min * o.alley ? o.gap : 0, one = cut(p, m, q, gap / 2), two = cut(p, q, m, gap / 2);
    if (one.length < 3 || two.length < 3) { out.push(p); return out; }
    lots(one, min, r, o, out); return lots(two, min, r, o, out);
  }
  const slim = p => { let s = 0; p.forEach((q, i) => { s += dist(q, p[(i + 1) % p.length]); }); return area(p) / (s * s); };
  /* квартал → дома. Вид квартала решает, как тесно, как крупно и сколько дворов */
  const HOW = {
    trade: { min: 200, mess: 0.4, alley: 9, gap: 4, yard: 0.75, gone: 0.03 }, craft: { min: 150, mess: 0.55, alley: 9, gap: 3.6, yard: 0.6, gone: 0.06 }, poor: { min: 88, mess: 0.85, alley: 6, gap: 2.8, yard: 0.3, gone: 0.1 },
    rich: { min: 430, mess: 0.35, alley: 3, gap: 5, yard: 1, gone: 0.08, green: 1 }, temple: { min: 230, mess: 0.4, alley: 6, gap: 4, yard: 0.9, gone: 0.1, green: 1 }, market: { min: 190, mess: 0.4, alley: 8, gap: 4, yard: 0.7, gone: 0.02 },
    port: { min: 260, mess: 0.4, alley: 5, gap: 4.5, yard: 0.5, gone: 0.08 }, guard: { min: 420, mess: 0.2, alley: 3, gap: 7, yard: 1, gone: 0.15 }, suburb: { min: 130, mess: 0.8, alley: 3, gap: 5, yard: 1, gone: 0.35, green: 1 },
  };
  T.HOW = HOW;
  /* → {b: [контуры домов], green: [дворы под деревья]} */
  T.fill = (p, kind, r) => {
    const h = HOW[kind] || HOW.craft, res = { b: [], green: [] }; p = T.ccw(p);
    for (const lot of lots(p, h.min, r, h)) {
      const a = area(lot), edge = lot.some((u, i) => { const m = lerp(u, lot[(i + 1) % lot.length], 0.5); return T.near(p, m[0], m[1], true)[0] < 0.8; });
      if (a < h.min * 0.28 || slim(lot) < 0.032 || (!edge && r() < h.yard) || r() < h.gone) { if (a > 40) res.green.push(lot); continue; }
      let q = lot;
      if (h.green) { const d = 2 + r() * 3.5; q = inset(lot, d); if (!q || area(q) < 45) { res.green.push(lot); continue; } if (area(lot) > 300) res.green.push(lot); }
      else if (r() < 0.5) q = inset(lot, lot.map(() => (r() < 0.35 ? 0.8 + r() * 1.6 : 0.15))) || lot;
      if (q.length > 5) q = q.filter((v, i) => i % 2 || dist(v, q[(i + 1) % q.length]) > 3);
      res.b.push(q);
    }
    return res;
  };

  /* ---------- вода ---------- */
  function river(g, W, H, C, off, r, ns, sea) {
    let ang = (r() - 0.5) * 1.1 + (r() < 0.5 ? 0 : Math.PI / 2 * (r() < 0.6 ? 0.5 : 1)); if (sea) ang = sea.a;
    const ux = Math.cos(ang), uy = Math.sin(ang), O = [C[0] - uy * off, C[1] + ux * off];
    const away = v => { const x = g.V[v][0] - O[0], y = g.V[v][1] - O[1], s = x * ux + y * uy; return Math.abs(-x * uy + y * ux + (ns(s / 190 + 7, 3) - 0.5) * 130); };
    const out = v => { const [x, y] = g.V[v]; return x < -4 || y < -4 || x > W + 4 || y > H + 4; };
    const side = s => { let best = -1, d = 1e9; g.V.forEach((q, i) => { if (!out(i) || !g.adj[i].length) return; const k = ((q[0] - O[0]) * ux + (q[1] - O[1]) * uy) * s; if (k < 0) return; const e = away(i) - k * 0.02; if (e < d) { d = e; best = i; } }); return best; };
    const a = side(-1), wet = sea && new Set(g.E.filter(e => e.c.length === 2 && e.c[0].sea !== e.c[1].sea).flatMap(e => [e.a, e.b])), b = sea ? -1 : side(1);
    if (a < 0 || (!sea && b < 0)) return null;
    return route(g, a, v => (sea ? wet.has(v) : v === b), (e, u, v) => (e.c.some(c => c.sea) ? 1e15 : dist(g.V[u], g.V[v]) * (0.7 + away(v) / 55)));
  }

  /* ---------- поселение ---------- */
  T.make = (o = {}) => {
    const S = T.SIZES[o.size] || T.SIZES.village, size = T.SIZES[o.size] ? o.size : 'village', seed = o.seed || 1, r = rand(seed * 7 + 13), ns = T.noise(seed), land = rural(size);
    const water = o.water || 'none', rad = Math.sqrt((S.cells * S.step * S.step * 0.87) / Math.PI), H = Math.round((rad * (land ? 2.2 : 2.55) + (land ? 175 : 210)) / 10) * 10, W = Math.round(H * 1.6), M = S.step * 1.6;
    const w = Object.assign(T.blank(W, H), { size, seed, o: { water, wall: o.wall ? 1 : 0, castle: o.castle ? 1 : 0 } });
    const anyA = pick([0, Math.PI, Math.PI / 2, -Math.PI / 2, 0.5, 2.6], r), seaA = Number.isFinite(o.sea) ? o.sea : anyA, C = [W * (0.5 + (r() - 0.5) * 0.08), H * (0.515 + (r() - 0.5) * 0.05)];
    if (water === 'coast') { C[0] -= Math.cos(seaA) * W * 0.07; C[1] -= Math.sin(seaA) * H * 0.07; }

    /* сетка: в городе ячейки мельче, к краю карты крупнее */
    let pts = [C.slice()];
    for (let k = 0, miss = 0; k < 40000 && miss < 1600; k++) { const p = [-M + r() * (W + 2 * M), -M + r() * (H + 2 * M)], d = dist(p, C) / rad, need = S.step * 0.86 * (d < 1.15 ? 1 : 1 + Math.min(land ? 0.35 : 0.75, (d - 1.15) * 0.9)); if (pts.every(q => dist(p, q) > need)) { pts.push(p); miss = 0; } else miss++; }
    let g = mesh(pts, W, H, M);
    for (let k = 0; k < 2; k++) { pts = g.cells.map(c => center(c.v.map(i => g.V[i]))); g = mesh(pts, W, H, M); }
    weld(g, S.step * 0.16);
    const V = g.V, P = c => g.poly(c), mids = g.cells.map(c => center(P(c))), fixed = new Set();
    g.cells.forEach((c, i) => { c.c = mids[i]; c.r = dist(c.c, C); });

    /* море и озеро — целые ячейки */
    const sx = Math.cos(seaA), sy = Math.sin(seaA);
    if (water === 'coast') { const d = land ? Math.max(rad * 0.62, S.step * 0.95) : rad * 0.78; g.cells.forEach(c => { const s = (c.c[0] - C[0]) * sx + (c.c[1] - C[1]) * sy, t = -(c.c[0] - C[0]) * sy + (c.c[1] - C[1]) * sx; c.sea = s > d + (ns(t / 260, 9) - 0.5) * S.step * (land ? 1.3 : 2.2); });
      const part = (from, k) => { const got = new Set(from), q = [...from]; while (q.length) for (const o2 of q.pop().n) if (!got.has(o2) && !!o2.sea === k) { got.add(o2); q.push(o2); } return got; }, start = g.cells.slice().sort((a, b) => a.r - b.r), far = g.cells.slice().sort((a, b) => (b.c[0] * sx + b.c[1] * sy) - (a.c[0] * sx + a.c[1] * sy))[0];      // ни островков, ни луж: одна суша и одно море
      start[0].sea = false; far.sea = true; const dry0 = part([start[0]], false); g.cells.forEach(c => { if (!c.sea && !dry0.has(c)) c.sea = true; }); const wet0 = part([far], true); g.cells.forEach(c => { if (c.sea && !wet0.has(c)) c.sea = false; }); }
    if (water === 'lake') { const a = r() * TAU, d = rad * (land ? 0.8 : 1.05), L = [C[0] + Math.cos(a) * d * 1.25, C[1] + Math.sin(a) * d * 0.95], n = land ? 2 + (size === 'large') + (r() < 0.5) : 3 + Math.round(S.cells / 14); g.cells.slice().sort((p, q) => dist(p.c, L) - dist(q.c, L)).slice(0, n).forEach(c => { if (c.r > S.step * 0.6) c.sea = true; }); }
    const wet = e => e.c.length === 2 && !!e.c[0].sea !== !!e.c[1].sea;
    const loops = edges => {                 // рёбра → замкнутые контуры и ломаные
      const at = new Map(), out = []; edges.forEach(e => { for (const v of [e.a, e.b]) at.has(v) ? at.get(v).push(e) : at.set(v, [e]); }); const used = new Set();
      const walk = (v, e) => { const line = [v]; while (e && !used.has(e)) { used.add(e); v = e.a === v ? e.b : e.a; line.push(v); e = at.get(v).find(q => !used.has(q)); } return line; };
      for (const [v, L] of at) if (L.length === 1 && !used.has(L[0])) out.push(walk(v, L[0]));
      for (const e of edges) if (!used.has(e)) { const l = walk(e.a, e); if (l[0] === l[l.length - 1]) l.pop(); out.push(Object.assign(l, { loop: 1 })); }
      return out;
    };
    const ease = (line, k, n = 1, loop) => { for (; n--; ) { const was = line.map(i => V[i].slice()); line.forEach((v, i) => { if (fixed.has(v) || (!loop && (!i || i === line.length - 1))) return; const m = lerp(was[(i + line.length - 1) % line.length], was[(i + 1) % line.length], 0.5); V[v] = lerp(was[i], m, k); }); } };
    let shore = g.E.filter(wet); loops(shore).forEach(l => { ease(l, 0.6, 3, l.loop); l.forEach(v => fixed.add(v)); });

    /* река */
    const rw = land ? 17 : 15 + Math.sqrt(S.cells) * 1.5, wetEdge = new Set(), isRiver = e => wetEdge.has(Math.min(e.a, e.b) * 1e5 + Math.max(e.a, e.b)); let stream = null;
    if (water === 'river' || (water === 'coast' && r() < 0.55 && !land)) {
      stream = river(g, W, H, C, (land ? S.step * (0.5 + r() * 0.4) : rad * (0.2 + r() * 0.45)) * (r() < 0.5 ? 1 : -1), r, ns, water === 'coast' ? { a: seaA } : null);
      if (stream) stream = fords(g, stream, m => { const d = dist(m, C) / rad; return d < 1.15 ? 1 : d < 2.2 ? 4 : 0; }, land ? S.step * 1.1 : S.step * 1.5);
      if (stream) { ease(stream, 0.6, 3); stream.forEach((v, i) => { fixed.add(v); if (i) wetEdge.add(Math.min(v, stream[i - 1]) * 1e5 + Math.max(v, stream[i - 1])); }); w.water.push({ k: 'river', p: T.round(stream.map(v => V[v])), w: Math.round(rw) }); }
    }
    shore = g.E.filter(wet);
    const onRiver = new Set(stream || []), bridged = new Set();

    /* какие ячейки — поселение: растём от середины */
    const core = g.cells.filter(c => !c.sea).sort((a, b) => a.r - b.r)[0], town = new Set([core]), edgeOut = c => P(c).some(q => q[0] < 30 || q[1] < (land ? 30 : H * 0.075) || q[0] > W - 30 || q[1] > H - 30);
    const want = S.cells; let rim = [core];
    while (town.size < want) { const next = new Map(); for (const c of town) c.n.forEach((o, i) => { if (!o.sea && !town.has(o) && !edgeOut(o)) next.set(o, 0); }); if (!next.size) break; let best = null, d = 1e9; for (const c of next.keys()) { const k = c.r * (0.88 + ns(c.i * 3.7, 1.3) * 0.24) - c.n.filter(o => town.has(o)).length * S.step * 0.16; if (k < d) { d = k; best = c; } } town.add(best); }
    for (const c of g.cells) if (!town.has(c) && !c.sea && c.n.length && c.n.every(o => town.has(o))) town.add(c);
    const inTown = e => e.c.filter(c => town.has(c)).length, ang = v => Math.atan2(V[v][1] - C[1], V[v][0] - C[0]), gapA = (a, b) => Math.abs(((a - b + TAU * 1.5) % TAU) - Math.PI), round = () => loops(g.E.filter(e => inTown(e) === 1)).sort((a, b) => b.length - a.length)[0] || [];
    let ring = round(), gates = [];
    if (!land) {                             // ворота: ребро границы, у которого с одного конца улица внутрь, с другого наружу, стягиваем в точку
      const third = v => { const L = g.adj[v].map(inTown); return L.includes(2) ? (L.includes(0) ? 3 : 1) : L.includes(0) ? 2 : 0; }, L = [];
      ring.forEach((a, i) => { const b = ring[(i + 1) % ring.length]; if (fixed.has(a) || fixed.has(b)) return; const e = g.adj[a].find(q => q.a === b || q.b === b); if (!e || (third(a) | third(b)) !== 3 || e.c.some(c => c.v.length < 5)) return; L.push([dist(V[a], V[b]) * (0.7 + r() * 0.6), a, b, Math.atan2((V[a][1] + V[b][1]) / 2 - C[1], (V[a][0] + V[b][0]) / 2 - C[0])]); });
      L.sort((x, y) => x[0] - y[0]); const got = []; for (const lim of [1.15, 0.8, 0.55]) for (const q of L) if (got.length < S.ends && got.every(z => gapA(z[3], q[3]) > lim && ![z[1], z[2]].some(v => v === q[1] || v === q[2]))) got.push(q);
      for (const [, a, b] of got) { V[a] = lerp(V[a], V[b], 0.5); for (const c of g.cells) if (c.v.includes(b)) { c.v = c.v.map(v => (v === b ? a : v)); c.v = c.v.filter((v, i) => v !== c.v[(i + 1) % c.v.length]); } gates.push(a); }
      link(g); ring = round();
    }
    const border = g.E.filter(e => inTown(e) === 1), walled = !!o.wall && ring.length > 3;
    if (walled) { ease(ring, 0.45, 2, 1); }

    /* площадь, ворота, дороги */
    const plaza = core, heart = new Set(plaza.v), streets = new Map(), isStreet = e => streets.has(e), roadsOut = [];
    const lay = (path, k) => {               // путь по вершинам → улица; то, что уже улица, второй раз не кладём
      if (!path) return; let run = [path[0]];
      const flush = () => { if (run.length > 1) roadsOut.push({ k, v: run }); };
      for (let i = 1; i < path.length; i++) { const e = g.adj[path[i]].find(q => q.a === path[i - 1] || q.b === path[i - 1]); if (isStreet(e)) { flush(); run = [path[i]]; } else { streets.set(e, k); run.push(path[i]); } }
      flush(); path.forEach((v, i) => { if (onRiver.has(v) && i && i < path.length - 1) bridged.add(v); });
    };
    const step = (extra = () => 1) => (e, u, v) => { if (isRiver(e) || e.c.some(c => c.sea) || e.c.length < 2) return 1e15; return dist(V[u], V[v]) * (isStreet(e) ? (land ? 0.8 : 0.45) : 1) * extra(e) + (onRiver.has(v) ? (bridged.has(v) ? 15 : land ? 60 : rad * 0.7) : 0); };
    const outside = v => { const [x, y] = V[v]; return x < -6 || y < -6 || x > W + 6 || y > H + 6; };
    if (land) {
      const flow = stream && [V[stream[0]], V[stream[stream.length - 1]]], base = flow ? Math.atan2(flow[1][1] - flow[0][1], flow[1][0] - flow[0][0]) + Math.PI / 2 + (r() - 0.5) * 0.5 : r() * TAU;      // деревня: дорога насквозь (через реку) и пара отростков
      for (let k = 0; k < S.ends; k++) { const a = base + (k === 1 ? Math.PI : (k * TAU) / S.ends) + (r() - 0.5) * 0.7; const from = plaza.v.find(v => !onRiver.has(v) && g.adj[v].some(e => e.c.length === 2 && !e.c.some(c => c.sea))) ?? plaza.v[0];
        const goals = []; V.forEach((q, i) => { if (outside(i) && !onRiver.has(i) && g.adj[i].some(e => e.c.length === 2) && !g.adj[i].some(e => e.c.some(c => c.sea))) goals.push([gapA(Math.atan2(q[1] - C[1], q[0] - C[0]), a), i]); });
        let way = null; for (const [, goal] of goals.sort((x, y) => x[0] - y[0]).slice(0, 12)) if ((way = route(g, from, v => v === goal, step()))) break;
        lay(way, k < 2 ? 'road' : 'lane'); }
    } else {
      gates.forEach(v => fixed.add(v));
      for (const v of gates) {
        lay(route(g, v, q => heart.has(q), step(e => (inTown(e) === 2 ? 1 : inTown(e) === 1 ? 30 : 1e9))), 'main');
        const a = ang(v); lay(route(g, v, q => outside(q) && gapA(Math.atan2(V[q][1] - C[1], V[q][0] - C[0]), a) < 0.9, step(e => (inTown(e) ? 200 : 1))) || route(g, v, outside, step(e => (inTown(e) ? 200 : 1))), 'road');
      }
    }
    for (const s of roadsOut) { ease(s.v, 0.5, 2); }

    /* отступы кварталов от улиц, стены и воды */
    const ww = land ? 5 : 7 + Math.sqrt(S.cells) * 0.25, castleK = !land && o.castle, wideOf = k => T.wide[k] + (k === 'main' && S.cells > 40 ? 3 : 0);
    const pad = (c, e) => (e.c.some(q => q.sea) ? (land ? 12 : 9) : isRiver(e) ? rw / 2 + (land ? 7 : 5) : isStreet(e) ? wideOf(streets.get(e)) / 2 + (land ? 1 : 0.6) : walled && inTown(e) === 1 ? ww / 2 + 4.5 : land ? 2 : inTown(e) === 2 ? 2.5 : 3);
    const blockOf = (c, more = 0) => { const p = P(c), q = T.ccw(p) === p ? c.e : c.e.slice().reverse(); const d = (T.ccw(p) === p ? c.e : c.e.map((_, i) => c.e[(2 * c.e.length - 2 - i) % c.e.length])).map(e => pad(c, e) + more); return inset(p, d); };

    /* чем занят квартал */
    const cityCells = [...town], byR = cityCells.slice().sort((a, b) => a.r - b.r), touch = (c, o2) => c.n.includes(o2), rimCell = c => c.e.some(e => inTown(e) === 1), atGate = c => c.v.some(v => gates.includes(v));
    const dry = c => !c.e.some(e => isRiver(e));
    plaza.k = 'market';
    if (!land) {
      const free = () => cityCells.filter(c => !c.k), take = (k, n, score) => { for (let i = 0; i < n; i++) { const c = free().map(q => [score(q), q]).filter(q => q[0] > -1e8).sort((a, b) => b[0] - a[0])[0]; if (c) c[1].k = k; } }, n = S.cells;
      if (castleK) take('castle', 1, c => (rimCell(c) && !atGate(c) && dry(c) ? slim(P(c)) * 900 + (touch(c, plaza) && n > 14 ? -60 : 0) + (c.e.some(e => e.c.some(q => q.sea)) ? 12 : 0) + r() * 6 : -1e9));
      take('temple', 1 + (n > 90), c => (touch(c, plaza) || n > 90 ? slim(P(c)) * 800 : -500) - c.r * 0.3);
      const castle = cityCells.find(c => c.k === 'castle');
      if (water === 'coast' || water === 'lake') take('port', Math.max(1, Math.round(n / 14)), c => (c.e.some(e => e.c.some(q => q.sea)) ? -c.r : -1e9));
      else if (stream) take('port', Math.max(1, Math.round(n / 30)), c => (dry(c) ? -1e9 : -Math.abs(c.r - rad * 0.55)));
      take('trade', Math.round(n * 0.14), c => (touch(c, plaza) ? 200 : 0) - c.r + (c.e.some(isStreet) ? 40 : 0));
      take('rich', Math.round(n * 0.14), c => (castle ? -dist(c.c, castle.c) : -c.r) + (rimCell(c) ? -50 : 0) + r() * 40);
      if (n > 20) take('guard', 1 + (n > 90), c => (atGate(c) ? 100 : 0) + (rimCell(c) ? 40 : 0) + r() * 60 - (castle ? dist(c.c, castle.c) * 0.1 : 0));
      if (n > 20) take('park', 1 + (n > 50) + (n > 100), c => (cityCells.some(q => q.k === 'rich' && touch(c, q)) ? 60 : 0) + r() * 60 - (c.e.some(isStreet) ? 40 : 0));
      if (n > 20) take('grave', 1 + (n > 90), c => (rimCell(c) ? 60 : 0) + c.r * 0.2 + r() * 40);
      take('poor', Math.round(n * 0.27), c => (rimCell(c) ? 60 : 0) + c.r * 0.6 + r() * 70 + (c.n.some(q => q.k === 'rich') ? -90 : 0));
      free().forEach(c => { c.k = 'craft'; });
      w.ground.push(...loops(border).filter(l => l.loop).map(l => T.round(l.map(v => V[v]))));
    }

    /* районы: соседние кварталы одного нрава вокруг нескольких середин */
    if (!land) {
      const count = { town: 3, city: 6, big: 9, mega: 14 }[size], seeds = [plaza]; cityCells.filter(c => c.k === 'castle' || c.k === 'port').slice(0, 2).forEach(c => seeds.push(c));
      while (seeds.length < count) { const q = cityCells.map(c => [Math.min(...seeds.map(s => dist(s.c, c.c))) * (0.8 + r() * 0.4), c]).sort((a, b) => b[0] - a[0])[0][1]; if (seeds.includes(q)) break; seeds.push(q); }
      const own = seeds.map(s => { s.d = seeds.indexOf(s); return [s]; }); let more = true;
      while (more) { more = false; own.forEach((L, d) => { const q = L.flatMap(c => c.n.filter((o2, i) => town.has(o2) && o2.d === undefined && !c.e.some(e => isRiver(e) && e.c.includes(o2)))).sort((a, b) => dist(a.c, seeds[d].c) - dist(b.c, seeds[d].c))[0]; if (q) { q.d = d; L.push(q); more = true; } }); }
      cityCells.forEach(c => { if (c.d === undefined) { const q = seeds.map((s, i) => [dist(s.c, c.c), i]).sort((a, b) => a[0] - b[0])[0]; c.d = q[1]; own[q[1]].push(c); } });
      const used = new Set(); own.forEach((L, d) => { const by = {}; L.forEach(c => { by[c.k] = (by[c.k] || 0) + (c === seeds[d] ? 1.5 : 1); }); const k = L.some(c => c === plaza) ? 'market' : L.some(c => c.k === 'castle') ? 'castle' : L.some(c => c.k === 'port') ? 'port' : Object.entries(by).sort((a, b) => b[1] - a[1])[0][0], m = mid(L.map(c => c.c)), at = L.slice().sort((a, b) => dist(a.c, m) - dist(b.c, m))[0]; w.wards.push({ id: d, t: T.wardName(k, r, used, L.some(c => c.v.some(v => onRiver.has(v)))), x: Math.round((m[0] + at.c[0]) / 2), y: Math.round(k === 'market' ? Math.min(...P(plaza).map(q => q[1])) - 4 : k === 'castle' ? L.find(c => c.k === 'castle').c[1] - 34 : (m[1] + at.c[1]) / 2) }); });
    }

    /* постройки */
    let id = 1; const add = (p, k = 'house', x) => { const b = { i: id++, p: T.round(p), k }; if (x) b.x = x.map(T.round); w.b.push(b); return b; }, tree = (x, y, s) => w.trees.push(Math.round(x * 10) / 10, Math.round(y * 10) / 10, Math.round(s * 10) / 10);
    const grove = (p, n, s = 5) => { const B = T.box(p); for (let i = 0, k = 0; i < n && k < n * 8; k++) { const x = B[0] + r() * (B[2] - B[0]), y = B[1] + r() * (B[3] - B[1]); if (T.inside(p, x, y)) { tree(x, y, s * (0.7 + r() * 0.7)); i++; } } };
    const church = (x, y, ang, k, big) => { const L = 34 * k, B = 13 * k, c = Math.cos(ang), s = Math.sin(ang), at = (u, v) => [x + u * c - v * s, y + u * s + v * c]; const apse = [...at(L / 2 + B * 0.18, 0)], nave = T.rect(x, y, L, B, ang), cross = T.rect(...at(L * 0.16, 0), B * 0.92, B * 2.15, ang), tow = T.rect(...at(-L / 2 - B * 0.1, 0), B * 0.86, B * 0.86, ang), end = Array.from({ length: 6 }, (_, i) => { const a = ang - Math.PI / 2 + (Math.PI * i) / 5; return [at(L / 2, 0)[0] + Math.cos(a) * B * 0.42, at(L / 2, 0)[1] + Math.sin(a) * B * 0.42]; }); return add(nave, 'temple', big ? [cross, end, T.rect(...at(-L / 2, -B * 0.42), B * 0.62, B * 0.62, ang), T.rect(...at(-L / 2, B * 0.42), B * 0.62, B * 0.62, ang)] : [cross, tow]); };

    if (land) countryside(); else for (const c of cityCells) quarter(c);

    function quarter(c) {
      const p = blockOf(c); if (!p || area(p) < 200) return; const blk = { p: T.round(p), k: c.k, d: c.d }; w.blocks.push(blk);
      if (c.k === 'market' && c === plaza) {
        const m = center(p), R = Math.sqrt(area(p) / Math.PI); w.props.push({ k: size === 'town' ? 'well' : 'fountain', x: m[0], y: m[1], a: 0, s: size === 'town' ? 1 : 1.25 });
        for (let q = 0, n = Math.round(R * 0.55); q < n; q++) { const a = (q / n) * TAU + r() * 0.2, d = R * (0.45 + (q % 2) * 0.2); const x = m[0] + Math.cos(a) * d, y = m[1] + Math.sin(a) * d; if (T.inside(inset(p, 7) || p, x, y)) w.props.push({ k: 'stall', x, y, a: a + Math.PI / 2, s: 1 }); }
        return;
      }
      if (c.k === 'castle') return fort(c, p);
      if (c.k === 'park' || c.k === 'grave') {
        const m = center(p); if (c.k === 'park') { grove(p, Math.round(area(p) / 230), 6); w.props.push({ k: 'pond', x: m[0], y: m[1], a: r() * 3, s: 1.2 }); w.trees = w.trees.filter((_, i, L) => { const k = i - (i % 3); return dist([L[k], L[k + 1]], m) > 19; }); }
        else { const q = inset(p, 7) || p, a = r() * 3; const B = T.box(q); for (let x = B[0]; x < B[2]; x += 8) for (let y = B[1]; y < B[3]; y += 10) { const u = m[0] + (x - m[0]) * Math.cos(a) - (y - m[1]) * Math.sin(a), v = m[1] + (x - m[0]) * Math.sin(a) + (y - m[1]) * Math.cos(a); if (T.inside(q, u, v) && dist([u, v], m) > 15 && r() < 0.8) w.props.push({ k: 'tomb', x: u, y: v, a, s: 1 }); } add(T.rect(m[0], m[1], 15, 10, a), 'temple'); grove(p, 7, 5); }
        return;
      }
      let hole = null;
      if (c.k === 'temple') { const m = center(p), B = Math.sqrt(area(p)), a = T.angle({ p }), k = clamp(B / 62, 0.8, 1.7), ch = church(m[0], m[1], a, k, size !== 'town'); hole = inset(p, 0) && T.rect(m[0], m[1], 34 * k + 34, 28 * k + 24, a); ch.big = 1; grove(hole, 8, 4.5); w.trees = w.trees.filter((_, i, L) => { const q = i - (i % 3); return !T.parts(ch).some(e => T.inside(e, L[q], L[q + 1]) || T.near(e, L[q], L[q + 1], true)[0] < 5); }); }
      const f = T.fill(p, c.k, r);
      for (const q of f.b) if (!hole || !T.hits(q, hole)) add(q).d = c.d;
      for (const q of f.green) if (r() < (HOW[c.k].green ? 0.9 : 0.3)) { const m = mid(q); if (!hole || !T.inside(hole, ...m)) { const t = HOW[c.k].green ? 1 + ((r() * 3) | 0) : 1; for (let i = 0; i < t; i++) { const v = lerp(m, pick(q, r), r() * 0.8); if (!w.b.slice(-60).some(b => T.inside(b.p, ...v) || T.near(b.p, ...v, true)[0] < 2)) tree(...v, 3 + r() * 2.4); } } }
    }
    function fort(c, p) {
      const q = inset(p, 2) || p, m = center(q), R = Math.min(...q.map((u, i) => T.seg(m[0], m[1], u, q[(i + 1) % q.length])[0])), a = T.angle({ p: q }) + (r() < 0.5 ? 0 : Math.PI / 2);
      w.walls.push({ k: 'stone', p: T.round(q), loop: 1, w: ww * 0.9, castle: 1 });
      const s = clamp(R * 0.62, 17, 44), keep = T.rect(m[0], m[1], s * 1.25, s, a), co = Math.cos(a), si = Math.sin(a), at = (u, v) => [m[0] + u * co - v * si, m[1] + u * si + v * co], tw = s * 0.34;
      const k = add(keep, 'castle', [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([u, v]) => { const e = at(u * s * 0.625, v * s * 0.5); return Array.from({ length: 8 }, (_, i) => [e[0] + Math.cos((i * TAU) / 8 + a) * tw * 0.62, e[1] + Math.sin((i * TAU) / 8 + a) * tw * 0.62]); })); k.big = 1;
      q.forEach((u, i) => { const v = q[(i + 1) % q.length], L = dist(u, v); if (L < 46 || r() < 0.25) return; const e = lerp(u, v, 0.5), an = Math.atan2(v[1] - u[1], v[0] - u[0]), b = T.rect(e[0] - Math.sin(an) * 10, e[1] + Math.cos(an) * 10, Math.min(L * 0.5, 34), 9, an); if (!T.parts(k).some(z => T.hits(z, b, 4))) add(b, r() < 0.4 ? 'stable' : 'guard'); });
      const near = roadsOut.filter(s2 => s2.k === 'main').flatMap(s2 => s2.v).map(v => V[v]).sort((x, y) => dist(x, m) - dist(y, m))[0] || C; let e = 0, d = 1e9; q.forEach((u, i) => { const z = lerp(u, q[(i + 1) % q.length], 0.5), y = dist(z, near) + (c.e.some(x => inTown(x) === 1 && T.seg(z[0], z[1], V[x.a], V[x.b])[0] < 16) ? 400 : 0); if (y < d) { d = y; e = i; } });
      const door = lerp(q[e], q[(e + 1) % q.length], 0.5), dn = lerp(m, door, 1.28); w.roads.push({ k: 'lane', w: 6, p: T.round([lerp(m, door, 0.55), door, dn]) });
    }

    /* деревня: дома вдоль дорог, за каждым двор */
    function countryside() {
      const roadE = g.E.filter(e => isStreet(e) && !e.c.some(c => c.sea)), used = [], yards = [];
      const cell = blockOf(plaza, 2) || P(plaza), knot = roadsOut.length ? V[roadsOut[0].v[0]] : C, m = lerp(knot, center(cell), clamp(38 / Math.max(1, dist(knot, center(cell))), 0, 1)), gr = size === 'hamlet' ? 17 : 27;
      let green = Array.from({ length: 11 }, (_, i) => { const a = (i / 11) * TAU, q = gr * (0.85 + r() * 0.3); return [m[0] + Math.cos(a) * q * 1.15, m[1] + Math.sin(a) * q]; }); cell.length > 2 && T.ccw(cell).forEach((u, i, L) => { if (green.length > 2) green = cut(green, u, L[(i + 1) % L.length]); });
      if (green.length > 2) w.blocks.push({ p: T.round(T.soft(green, 1, 2)), k: 'market' }); w.props.push({ k: 'well', x: m[0], y: m[1], a: 0, s: 1 });
      used.push(T.rect(m[0], m[1], gr * 1.8, gr * 1.8, 0));
      const clash = (p, gap) => used.some(q => T.hits(p, q, gap)), seas = g.cells.filter(c => c.sea).map(P), sunk = q => seas.some(z => T.inside(z, q[0], q[1]) || T.near(z, q[0], q[1], true)[0] < 12), wetAt = p => [...p, mid(p)].some(q => T.wet(w, q[0], q[1], 9) || sunk(q)),      // море и озеро ляжет в w.water позже, поэтому смотрим и на сами участки
      on = p => p.every(q => q[0] > 14 && q[1] > 14 && q[0] < W - 14 && q[1] < H - 14);
      const roadsNow = roadsOut.map(s => ({ p: T.soft(s.v.map(v => V[v]), 0, 2), w: T.wide[s.k] })), clear = (p, d) => roadsNow.every(s => p.every(q => T.near(s.p, q[0], q[1])[0] > s.w / 2 + d));
      if (size !== 'hamlet') for (let t = 0; t < 60; t++) { const a = r() * TAU, d = 50 + t * 1.6, x = m[0] + Math.cos(a) * d, y = m[1] + Math.sin(a) * d, ang = (t % 4) * 0.4, box = T.rect(x, y, 56, 36, ang); if (!clash(box, 3) && !wetAt(box) && clear(box, 1)) { church(x, y, ang, size === 'large' ? 0.95 : 0.72); used.push(box); for (let i = 0; i < 6; i++) { const q = lerp(pick(box, r), [x, y], r() * 0.25); tree(...q, 5 + r() * 2); } if (r() < 0.75) for (let i = 0; i < 14; i++) { const u = -20 + (i % 7) * 6.5, v = 22 + ((i / 7) | 0) * 7, q = [x + u * Math.cos(ang) - v * Math.sin(ang), y + u * Math.sin(ang) + v * Math.cos(ang)]; if (clear([q], 3) && !T.wet(w, ...q, 6)) { w.props.push({ k: 'tomb', x: q[0], y: q[1], a: ang, s: 1 }); used.push(T.rect(...q, 7, 7, 0)); } } break; } }
      const spots = []; roadsNow.forEach(s => { const L = T.len(s.p); for (let d = 8; d < L - 6; d += 7) { const q = T.at(s.p, d); spots.push([dist(q, m) * (0.8 + r() * 0.5), q, s.w]); } });
      spots.sort((a, b) => a[0] - b[0]); let homes = 0;
      for (const [d, q, rd] of spots) {
        if (homes >= S.homes) break; if (size === 'hamlet' ? d > rad * 1.9 : d > rad * 2.3) break;
        for (const side of r() < 0.5 ? [1, -1] : [-1, 1]) {
          if (homes >= S.homes || r() < 0.18) continue;
          const wd = 14 + r() * 8, dp = 9.5 + r() * 3.5, ang = q[2] + (r() - 0.5) * 0.16, back = rd / 2 + dp / 2 + 4 + r() * 6, nx = -Math.sin(ang) * side, ny = Math.cos(ang) * side, turn = r() < 0.22, x = q[0] + nx * (back + (turn ? 3 : 0)), y = q[1] + ny * (back + (turn ? 3 : 0)), p = T.rect(x, y, turn ? dp : wd, turn ? wd : dp, ang);
          if (!on(p) || clash(p, 5) || wetAt(p) || !clear(p, 2)) continue;
          const ex = r() < 0.3 ? [T.rect(x + nx * 5 + Math.cos(ang) * wd * 0.27, y + ny * 5 + Math.sin(ang) * wd * 0.27, 8, 9, ang)] : null; add(p, 'house', ex); used.push(p); homes++;
          const yd = 30 + r() * 26, yw = wd + 8 + r() * 8, deep = (turn ? wd : dp) / 2 + 2.4, yc = [x + nx * (deep + yd / 2), y + ny * (deep + yd / 2)], y0 = T.rect(yc[0], yc[1], yw, yd, ang);
          if (on(y0) && !clash(y0, 0.6) && !wetAt(y0) && clear(y0, 1)) {
            w.fields.push({ p: T.round(y0), a: ang + (r() < 0.5 ? 0 : Math.PI / 2), k: pick(['garden', 'garden', 'yard', 'orchard'], r) }); const f = w.fields[w.fields.length - 1]; used.push(y0);
            if (r() < 0.5) { const e = [yc[0] + nx * (yd / 2 - 7) + Math.cos(ang) * (yw / 2 - 8) * (r() < 0.5 ? 1 : -1), yc[1] + ny * (yd / 2 - 7) + Math.sin(ang) * (yw / 2 - 8) * (r() < 0.5 ? 1 : -1)]; add(T.rect(e[0], e[1], 11, 7.5, ang), 'barn'); }
            if (f.k === 'orchard') for (let i = 0; i < 6; i++) { const u = (-0.3 + (i % 2) * 0.6) * yw, v = (-0.33 + ((i / 2) | 0) * 0.3) * yd; tree(yc[0] + u * Math.cos(ang) - v * Math.sin(ang), yc[1] + u * Math.sin(ang) + v * Math.cos(ang), 4); } else if (r() < 0.5) tree(...lerp(yc, pick(y0, r), 0.7), 4.5 + r() * 1.5);
          }
        }
      }
      if (stream) { const L = T.lineOf(w.water[0]), total = T.len(L); for (let t = 0; t < 40; t++) { const q = T.at(L, total * (0.3 + r() * 0.4)), s = r() < 0.5 ? 1 : -1, x = q[0] - Math.sin(q[2]) * s * (rw / 2 + 9), y = q[1] + Math.cos(q[2]) * s * (rw / 2 + 6), p = T.rect(x, y, 17, 11, q[2]); if (on(p) && !clash(p, 5) && clear(p, 3)) { add(p, 'mill'); w.props.push({ k: 'wheel', x: q[0] - Math.sin(q[2]) * s * (rw / 2 - 1.5), y: q[1] + Math.cos(q[2]) * s * (rw / 2 - 1.5), a: q[2], s: 1 }); used.push(p); break; } } }
      else if (size !== 'hamlet') for (let t = 0; t < 60; t++) { const a = r() * TAU, d = rad * (1 + r() * 0.5), x = m[0] + Math.cos(a) * d, y = m[1] + Math.sin(a) * d, p = T.rect(x, y, 24, 24, 0); if (on(p) && !clash(p, 4) && !wetAt(p) && clear(p, 4)) { add(Array.from({ length: 8 }, (_, i) => [x + Math.cos((i * TAU) / 8) * 6.5, y + Math.sin((i * TAU) / 8) * 6.5]), 'mill'); w.props.push({ k: 'sails', x, y, a: r() * 1.5, s: 1 }); used.push(p); break; } }
      g.used = used; g.clear = clear;
    }

    /* окрестности: поля, луга, лес; у дорог под стенами — предместья */
    const used = g.used || []; let farm = 0;
    for (const c of g.cells) {
      if (c.sea || (!land && town.has(c)) || (land && c === plaza)) continue;
      const p0 = blockOf(c, land ? 3 : 4); if (!p0) continue; const p = [[-9, -9, W + 9, -9], [W + 9, -9, W + 9, H + 9], [W + 9, H + 9, -9, H + 9], [-9, H + 9, -9, -9]].reduce((q, [a, b, d, e]) => (q.length > 2 ? cut(q, [a, b], [d, e]) : q), T.ccw(p0)); if (p.length < 3 || area(p) < 700) continue;
      const near = c.r / rad, wild = ns(c.c[0] / (S.step * 2.6), c.c[1] / (S.step * 2.6)), busy = land && used.some(q => T.hits(q, p, 2));
      const road = c.e.some(isStreet);
      if (!land && road && c.n.some(q => town.has(q)) && (o.suburb ?? 1)) { const lines = roadsOut.map(s => s.v.map(v => V[v])); const f = T.fill(p, 'suburb', r); let k = 0; for (const q of f.b) { const m2 = mid(q); if (lines.some(l => T.near(l, m2[0], m2[1])[0] < 32) && area(q) < 420) { add(q); k++; } } if (k) { for (const q of f.green) if (r() < 0.25) tree(...mid(q), 4 + r() * 2); continue; } }
      if (busy) { if (land) { const n = Math.round(area(p) / 1500); const B = T.box(p); for (let i = 0; i < n; i++) { const x = B[0] + r() * (B[2] - B[0]), y = B[1] + r() * (B[3] - B[1]); if (T.inside(p, x, y) && !used.some(q => T.hits(q, T.rect(x, y, 9, 9, 0), 1)) && !T.wet(w, x, y, 6)) tree(x, y, 5 + r() * 3); } } continue; }
      if (wild > (land ? 0.57 : 0.6) - (near > 2 ? 0.1 : 0)) { grove(p, Math.round(area(p) / 95), 7); continue; }
      if (near < (land ? 2.9 : 2.4) && wild < 0.56) {
        const a = T.angle({ p }), strips = lots(p, land ? 3600 : 4200, r, { mess: 0.35, alley: 1.5, gap: 5 }); for (const s of strips) { if (area(s) < 500) continue; w.fields.push({ p: T.round(s), a: a + (r() < 0.3 ? Math.PI / 2 : 0) + (r() - 0.5) * 0.1, k: pick(['wheat', 'wheat', 'plow', 'green', 'green', 'pasture'], r) }); }
        if (!land && r() < 0.35 && farm < 12) { const e = p.map((u, i) => [dist(u, C), i]).sort((x, y) => x[0] - y[0])[0][1], q = lerp(p[e], center(p), 0.3), h1 = T.rect(q[0], q[1], 17, 11, a); w.fields = w.fields.filter(f => !T.hits(f.p, T.rect(q[0], q[1], 40, 30, a)) || area(f.p) < 1); add(h1); add(T.rect(q[0] - Math.sin(a) * 16, q[1] + Math.cos(a) * 16, 12, 8, a), 'barn'); farm++; }
        for (const u of p) if (r() < 0.5) tree(...lerp(u, center(p), 0.02), 5 + r() * 2.5);
      } else grove(p, Math.round((area(p) / 1500) * (0.4 + wild)), 6);
    }

    /* вода, дороги, стены — в данные */
    if (water === 'coast' || water === 'lake') {
      const L = loops(shore); if (L.length && L[0].loop) L.forEach(l => { if (l.loop) w.water.push({ k: 'lake', p: T.round(T.soft(l.map(v => V[v]), 1, 2)) }); });
      else if (L.length) { const l = L.sort((a, b) => b.length - a.length)[0].map(v => V[v]), far = Math.max(W, H) * 2.2, q = T.soft(l, 0, 2), a = q[0], b = q[q.length - 1]; const one = [b[0] + sx * far, b[1] + sy * far], two = [a[0] + sx * far, a[1] + sy * far]; w.water.push({ k: 'sea', p: T.round([...q, one, two]) }); }
      const body = w.water[w.water.length - 1], port = [...cityCells].filter(c => c.e.some(e => e.c.some(q => q.sea))).sort((a, b) => a.r - b.r);
      if (body && port.length) { const n = land ? 2 : size === 'town' ? 3 : size === 'city' ? 5 : 8, line = body.p.slice(0, body.k === 'sea' ? -2 : undefined), near = line.map((q, i) => [dist(q, port[0].c), i]).sort((a, b) => a[0] - b[0])[0][1]; let put = 0; for (let k = 0; k < 60 && put < n; k++) { const i = near + ((k % 2 ? 1 : -1) * Math.ceil(k / 2)) * 2, a = line[i], b = line[i + 1]; if (!a || !b || a[0] < 10 || a[1] < 10 || a[0] > W - 10 || a[1] > H - 10) continue; let an = Math.atan2(b[1] - a[1], b[0] - a[0]) + Math.PI / 2; if (!T.inside(body.p, a[0] + Math.cos(an) * 14, a[1] + Math.sin(an) * 14)) an += Math.PI; const len = land ? 26 : 38 + r() * 26; if (!T.inside(body.p, a[0] + Math.cos(an) * len, a[1] + Math.sin(an) * len) || w.props.some(q => q.k === 'pier' && dist([q.x, q.y], a) < 34)) continue; w.props.push({ k: 'pier', x: a[0], y: a[1], a: an, s: len }); if (r() < 0.85) { const s = r() < 0.5 ? 1 : -1; w.props.push({ k: 'boat', x: a[0] + Math.cos(an) * len * 0.62 - Math.sin(an) * s * 9, y: a[1] + Math.sin(an) * len * 0.62 + Math.cos(an) * s * 9, a: an, s: land ? 0.75 : 1 + r() * 0.5 }); } put++; } }
    }
    for (const s of roadsOut) w.roads.push({ k: s.k, w: wideOf(s.k), p: T.round(s.v.map(v => V[v])) });
    if (walled) {
      const dryWall = ring.map((v, i) => !g.adj[v].find(e => (e.a === ring[(i + 1) % ring.length] || e.b === ring[(i + 1) % ring.length]))?.c.some(c => c.sea) && !isRiver(g.adj[v].find(e => (e.a === ring[(i + 1) % ring.length] || e.b === ring[(i + 1) % ring.length])))), k = size === 'town' || land ? (o.wall === 2 ? 'stone' : land ? 'wood' : 'stone') : 'stone', wv = Math.round(ww * 10) / 10;
      if (dryWall.every(Boolean)) w.walls.unshift({ k, p: T.round(ring.map(v => V[v])), loop: 1, w: wv });
      else { const n = ring.length, s0 = dryWall.findIndex((d, i) => d && !dryWall[(i + n - 1) % n]); let run = null; for (let q = 0; q < n; q++) { const i = (s0 + q) % n; if (dryWall[i]) { run = run || [ring[i]]; run.push(ring[(i + 1) % n]); } else if (run) { w.walls.unshift({ k, p: T.round(run.map(v => V[v])), w: wv }); run = null; } } if (run) w.walls.unshift({ k, p: T.round(run.map(v => V[v])), w: wv }); }
    }
    /* деревья и дома, которые задели воду, стены и дороги, убрать */
    for (const v of w.water) if (v.k === 'river') T.clear(w, T.lineOf(v), v.w + 4, 'bt'); else { const t = []; for (let i = 0; i < w.trees.length; i += 3) if (!T.inside(v.p, w.trees[i], w.trees[i + 1]) && T.near(v.p, w.trees[i], w.trees[i + 1], true)[0] > w.trees[i + 2]) t.push(w.trees[i], w.trees[i + 1], w.trees[i + 2]); w.trees = t; }
    for (const s of w.roads) T.clear(w, T.lineOf(s), s.w - 1, 'bt');
    for (const s of w.walls) if (!s.castle) T.clear(w, s.loop ? [...s.p, s.p[0]] : s.p, s.w + 3, 'bt');
    T.roles(w, r);
    w.props.forEach(q => { q.x = Math.round(q.x * 10) / 10; q.y = Math.round(q.y * 10) / 10; q.a = Math.round((q.a || 0) * 100) / 100; q.s = Math.round((q.s || 1) * 100) / 100; });
    return w;
  };

  /* ---------- для редактора: дом одной кнопкой и квартал внутри контура ---------- */
  const eight = (x, y, R, a = 0) => Array.from({ length: 8 }, (_, i) => [x + Math.cos((i * TAU) / 8 + a) * R, y + Math.sin((i * TAU) / 8 + a) * R]);
  T.SHAPES = {                               // название, вид здания, (x, y, угол) → контуры: первый — сам дом, дальше пристройки
    small: ['Дом', 'house', (x, y, a) => [T.rect(x, y, 15, 10.5, a)]],
    long: ['Длинный', 'house', (x, y, a) => [T.rect(x, y, 30, 10, a)]],
    corner: ['Угловой', 'house', (x, y, a) => { const c = Math.cos(a), s = Math.sin(a), at = (u, v) => [x + u * c - v * s, y + u * s + v * c]; return [T.rect(...at(0, -5), 26, 10, a), T.rect(...at(-8, 6), 10, 13, a)]; }],
    big: ['Большой', 'manor', (x, y, a) => { const c = Math.cos(a), s = Math.sin(a), at = (u, v) => [x + u * c - v * s, y + u * s + v * c]; return [T.rect(x, y, 32, 18, a), T.rect(...at(-14, 10), 11, 11, a), T.rect(...at(14, 10), 11, 11, a)]; }],
    tower: ['Башня', 'mage', (x, y) => [eight(x, y, 8, TAU / 16)]],
    temple: ['Храм', 'temple', (x, y, a) => { const c = Math.cos(a), s = Math.sin(a), at = (u, v) => [x + u * c - v * s, y + u * s + v * c]; return [T.rect(x, y, 40, 15, a), T.rect(...at(7, 0), 14, 33, a), T.rect(...at(-20, 0), 13, 13, a)]; }],
    castle: ['Замок', 'castle', (x, y, a) => { const c = Math.cos(a), s = Math.sin(a); return [T.rect(x, y, 46, 36, a), ...[[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([u, v]) => eight(x + u * 23 * c - v * 18 * s, y + u * 23 * s + v * 18 * c, 8, a + TAU / 16))]; }],
  };
  T.build = (w, shape, x, y, a) => { const [, k, f] = T.SHAPES[shape], p = f(x, y, a).map(T.round), b = { i: T.nextId(w), p: p[0], k }; if (p[1]) b.x = p.slice(1); w.b.push(b); return b; };
  T.hull = p => { const q = p.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]), half = L => { const h = []; for (const v of L) { while (h.length > 1 && (h[h.length - 1][0] - h[h.length - 2][0]) * (v[1] - h[h.length - 2][1]) - (h[h.length - 1][1] - h[h.length - 2][1]) * (v[0] - h[h.length - 2][0]) <= 0) h.pop(); h.push(v); } h.pop(); return h; }; return half(q).concat(half(q.reverse())); };
  /* квартал: расчистить контур и застроить. Возвращает снесённые дома */
  T.plot = (w, p, k, r) => {
    p = T.hull(p); const gone = T.clearIn(w, p), m = center(p), R = Math.sqrt(area(p) / Math.PI), near = T.nextId(w), tree = (x, y, s) => { if (T.inside(p, x, y) && !T.wet(w, x, y, 3)) w.trees.push(Math.round(x * 10) / 10, Math.round(y * 10) / 10, Math.round(s * 10) / 10); }; let id = near;
    w.blocks = w.blocks.filter(q => !T.inside(p, ...center(q.p))); if (k === 'none') return gone;
    const d = w.blocks.find(q => q.d !== undefined && dist(center(q.p), m) < R * 3)?.d, blk = { p: T.round(p), k }; if (d !== undefined) blk.d = d; w.blocks.push(blk);
    const put = (q, kind = 'house') => { q = T.round(q); if (!T.free(w, q, null, 0.2)) return null; const b = { i: id++, p: q, k: kind, d }; w.b.push(b); return b; }, grove = (n, s) => { const B = T.box(p); for (let i = 0; i < n; i++) tree(B[0] + r() * (B[2] - B[0]), B[1] + r() * (B[3] - B[1]), s * (0.7 + r() * 0.7)); }, thing = (kind, x, y, a = 0, s = 1) => w.props.push({ k: kind, x: Math.round(x * 10) / 10, y: Math.round(y * 10) / 10, a: Math.round(a * 100) / 100, s });
    if (k === 'market') { thing(R > 34 ? 'fountain' : 'well', ...m); for (let i = 0, n = Math.round(R * 0.55); i < n; i++) { const a = (i / n) * TAU, q = R * (0.45 + (i % 2) * 0.2), x = m[0] + Math.cos(a) * q, y = m[1] + Math.sin(a) * q; if (T.inside(inset(p, 7) || p, x, y)) thing('stall', x, y, a + Math.PI / 2); } return gone; }
    if (k === 'park') { grove(Math.round(area(p) / 200), 6); if (R > 28) { thing('pond', ...m, r() * 3, 1.2); w.trees = w.trees.filter((_, i, L) => { const q = i - (i % 3); return dist([L[q], L[q + 1]], m) > 19; }); } return gone; }
    if (k === 'grave') { const a = T.angle({ p }), q = inset(p, 6) || p; put(T.rect(...m, 15, 10, a), 'temple'); for (let u = -R * 1.4; u < R * 1.4; u += 8) for (let v = -R * 1.4; v < R * 1.4; v += 10) { const x = m[0] + u * Math.cos(a) - v * Math.sin(a), y = m[1] + u * Math.sin(a) + v * Math.cos(a); if (dist([x, y], m) > 14 && T.inside(q, x, y) && r() < 0.8) thing('tomb', x, y, a); } grove(6, 5); return gone; }
    const f = T.fill(p, k, r); f.b.forEach(q => put(q)); for (const q of f.green) if (r() < (HOW[k]?.green ? 0.9 : 0.3)) tree(...lerp(mid(q), pick(q, r), r() * 0.5), 3 + r() * 2.4);
    return gone;
  };

  /* ---------- кто где: таверны, кузницы, лавки ---------- */
  const NEED = {                             // вид: сколько по размерам (хутор … мегаполис), в каких кварталах, от какой площади дома
    hall: [[0, 0, 1, 1, 1, 1, 1], 'market trade', 200], tavern: [[0, 1, 2, 3, 6, 11, 20], 'trade market craft port poor', 130], inn: [[0, 0, 1, 1, 2, 4, 6], 'gate', 150], smith: [[0, 1, 1, 2, 4, 6, 11], 'craft port', 110],
    shop: [[0, 1, 2, 3, 7, 12, 22], 'trade market', 110], heal: [[0, 0, 1, 1, 2, 3, 5], 'trade craft', 100], guard: [[0, 0, 0, 1, 2, 4, 7], 'guard gate', 160], temple: [[0, 0, 0, 0, 1, 3, 6], 'craft poor rich', 220],
    guild: [[0, 0, 0, 1, 2, 4, 7], 'trade craft', 200], bank: [[0, 0, 0, 0, 1, 1, 3], 'trade market rich', 200], mage: [[0, 0, 0, 0, 1, 1, 2], 'rich trade', 110], book: [[0, 0, 0, 0, 1, 2, 4], 'temple rich trade', 200], bath: [[0, 0, 0, 1, 1, 2, 4], 'craft trade', 160],
    stage: [[0, 0, 0, 0, 1, 1, 2], 'trade rich market', 260], jail: [[0, 0, 0, 0, 1, 1, 2], 'guard castle poor', 180], store: [[0, 0, 0, 1, 3, 6, 10], 'port', 200], stable: [[0, 0, 1, 1, 2, 4, 6], 'gate', 130], craft: [[0, 1, 2, 3, 8, 14, 26], 'craft', 100], manor: [[0, 0, 1, 1, 3, 5, 9], 'rich', 280],
  };
  T.roles = (w, r) => {
    const col = Object.keys(T.SIZES).indexOf(w.size); if (col < 0) return; const land = rural(w.size), free = w.b.filter(b => b.k === 'house'), C = [w.W / 2, w.H / 2], main = w.props.find(q => q.k === 'fountain' || q.k === 'well') || { x: C[0], y: C[1] };
    const where = new Map(free.map(b => { const m = mid(b.p), blk = w.blocks.find(q => T.inside(q.p, ...m)); return [b, { k: blk?.k || 'suburb', m, a: area(b.p), c: dist(m, [main.x, main.y]) }]; })), gates = T.crossings(w).filter(q => q.wall && !q.wall.castle), put = [];
    for (const [k, [n, wards, min]] of Object.entries(NEED)) for (let i = 0; i < n[col]; i++) {
      const list = wards.split(' '); let best = null, top = -1e9;
      for (const b of free) { if (b.k !== 'house') continue; const q = where.get(b); let s = r() * 26 - Math.abs(q.a - min * 1.4) / 9; if (q.a < min * (land ? 0.8 : 1)) s -= 60; if (land) s -= q.c * (k === 'manor' ? -0.05 : 0.13); else if (list[0] === 'gate') s += gates.length ? 90 - Math.min(...gates.map(g => dist([g.x, g.y], q.m))) : 0; else { const z = list.indexOf(q.k); s += z < 0 ? -70 : 40 - z * 5; if (k === 'hall') s -= q.c * 0.6; } for (const u of put) if (u.k === k) s -= Math.max(0, 130 - dist(u.m, q.m)) * 0.7; if (s > top) { top = s; best = b; } }
      if (best) { best.k = k; put.push({ k, m: where.get(best).m }); }
    }
  };

  /* ---------- названия ---------- */
  const NAMES = {
    market: ['Рыночный квартал', 'Старый рынок', 'Торговая сторона', 'Средний город'], port: ['Гавань', 'Портовый квартал', 'Рыбацкая сторона', 'Причалы'], castle: ['Замковый холм', 'Верхний город', 'Кремль'], rich: ['Верхний город', 'Белая сторона', 'Сады', 'Серебряный холм', 'Квартал знати'],
    poor: ['Нижний город', 'Кривые переулки', 'Чёртов угол', 'Болотный конец', 'Сиротская слобода', 'Крысиные ряды', 'Зола'], temple: ['Храмовый квартал', 'Колокольный холм', 'Семь ступеней'], craft: ['Кузнечный ряд', 'Ткацкая слобода', 'Гончарный конец', 'Кожевенная слобода', 'Плотницкий конец', 'Медный ряд', 'Бондарный ряд', 'Красильный двор', 'Каменная слобода'],
    trade: ['Купеческий квартал', 'Монетный двор', 'Весовая сторона', 'Гостиный двор'], guard: ['Казарменный квартал', 'Стрелецкая слобода'], park: ['Сады', 'Зелёный холм'], grave: ['Тихий квартал', 'Вороний холм'], river: ['Заречье', 'Набережная', 'Мостовая сторона'],
  };
  T.wardName = (k, r, used, river) => { const L = mix(NAMES[k] || NAMES.craft, r).concat(river ? NAMES.river : [], mix(NAMES.craft, r), NAMES.river, ['Новый город', 'Старый город', 'Дальний конец', 'Окраина']); if (river && r() < 0.35 && !['market', 'port', 'castle'].includes(k)) L.unshift(...mix(NAMES.river, r)); const n = L.find(q => !used.has(q)) || 'Квартал'; used.add(n); return n; };
  T.STREETS = ['Большая улица', 'Королевский тракт', 'Мостовая улица', 'Кузнечная улица', 'Хлебная улица', 'Улица Трёх Фонарей', 'Соляная дорога', 'Колокольная улица', 'Мясной ряд', 'Улица Старого Короля', 'Медная улица', 'Липовая аллея', 'Рыбная улица', 'Улица Свечников', 'Прямая улица', 'Кривая улица', 'Заставная улица', 'Лунная улица', 'Перечная улица', 'Гончарная улица'];
})();
