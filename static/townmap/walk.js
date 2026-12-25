/* Как пройти по городу: из дома в дом или от отряда к дому, по улицам, мостам и через ворота.

   TOWNWAY.find(w, откуда, куда) → {p: [[x, y]…] в шагах карты, ft, roads: [названия улиц], wards: [районы], bridge, gate, wet, wall}
     откуда, куда — дом ({i, p, k}) или точка [x, y]
   TOWNWAY.mins(ft, темп) — минуты; темпы — из «Книги игрока»: 400, 300 и 200 футов в минуту.

   Город для этого — сетка: по улице идти легко, через двор трудно, дом, стена и вода закрыты. Закрыто не наглухо: на остров без
   моста путь всё равно найдётся, но wet скажет, что часть его по воде. */
(() => {
  'use strict';
  const T = window.TOWN, { dist, lerp } = T, Y = (window.TOWNWAY = {});
  Y.PACE = { fast: ['Быстро', 400], normal: ['Обычно', 300], slow: ['Не спеша', 200] };
  Y.mins = (ft, k = 'normal') => Math.max(1, Math.round(ft / (Y.PACE[k] || Y.PACE.normal)[1]));
  const HARD = 40, WARD = { market: 1.1, park: 1.5, grave: 2.2, yard: 2.6, port: 3, guard: 4 }, memo = new WeakMap();

  function grid(w) {
    const had = memo.get(w); if (had) return had;
    const S = Math.max(2.4, w.W / 960), W = Math.ceil(w.W / S), H = Math.ceil(w.H / S), cost = new Float32Array(W * H).fill(2.4), cv = document.createElement('canvas'); cv.width = W; cv.height = H;
    const c = cv.getContext('2d', { willReadFrequently: true }), cross = T.crossings(w); c.lineCap = 'round'; c.lineJoin = 'round';
    const poly = p => { c.moveTo(p[0][0], p[0][1]); for (let i = 1; i < p.length; i++) c.lineTo(p[i][0], p[i][1]); };
    const lay = (v, draw) => { c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, W, H); c.setTransform(1 / S, 0, 0, 1 / S, 0, 0); c.beginPath(); draw(); const a = c.getImageData(0, 0, W, H).data; for (let i = 0; i < cost.length; i++) if (a[i * 4 + 3] > 110) cost[i] = v; };
    const fill = L => () => { for (const p of L) if (p.length > 2) { poly(p); c.closePath(); } c.fill(); };
    const stroke = (L, add = 0) => () => { for (const [p, wide, shut] of L) { c.beginPath(); c.lineWidth = Math.max(S * 1.6, wide + add); poly(p); if (shut) c.closePath(); c.stroke(); } };
    lay(1.25, fill(w.ground)); lay(5, fill(w.blocks.filter(b => !WARD[b.k]).map(b => b.p)));
    for (const k in WARD) { const L = w.blocks.filter(b => b.k === k).map(b => b.p); if (L.length) lay(WARD[k], fill(L)); }
    const roads = w.roads.map(r => [T.lineOf(r), r.w, r.loop, r.k]); lay(1.15, stroke(roads.filter(r => r[3] === 'path'))); lay(1, stroke(roads.filter(r => r[3] !== 'path')));
    lay(70, fill(w.water.filter(v => v.k !== 'river').map(v => v.p))); lay(70, stroke(w.water.filter(v => v.k === 'river').map(v => [T.lineOf(v), v.w])));
    lay(60, stroke(w.props.filter(q => q.k === 'fountain' || q.k === 'well' || q.k === 'statue').map(q => [[[q.x, q.y], [q.x + 0.1, q.y]], q.k === 'fountain' ? 17 * (q.s || 1) : 8])));
    lay(160, stroke(w.walls.map(v => [v.p, v.w, v.loop])));
    lay(90, fill(w.b.flatMap(T.parts)));
    lay(1, stroke(cross.map(g => { const l = g.wall ? g.wall.w + 8 : g.l / 2 + 4, u = [Math.cos(g.a) * l, Math.sin(g.a) * l]; return [[[g.x - u[0], g.y - u[1]], [g.x + u[0], g.y + u[1]]], g.w * 0.7]; })));
    /* держимся середины улицы: у самых стен идти чуть дороже */
    const far = new Float32Array(W * H); for (let i = 0; i < far.length; i++) far[i] = cost[i] >= HARD ? 0 : 9;
    for (let y = 1; y < H; y++) for (let x = 1; x < W - 1; x++) { const i = y * W + x; far[i] = Math.min(far[i], far[i - 1] + 1, far[i - W] + 1, far[i - W - 1] + 1.4, far[i - W + 1] + 1.4); }
    for (let y = H - 2; y >= 0; y--) for (let x = W - 2; x > 0; x--) { const i = y * W + x; far[i] = Math.min(far[i], far[i + 1] + 1, far[i + W] + 1, far[i + W + 1] + 1.4, far[i + W - 1] + 1.4); }
    for (let i = 0; i < cost.length; i++) if (cost[i] < HARD && far[i] < 3) cost[i] *= 1 + (3 - far[i]) * 0.22;
    const g = { S, W, H, cost, cross }; memo.set(w, g); return g;
  }
  Y.fresh = w => memo.delete(w);

  /* самый дешёвый путь по клеткам: A* по восьми соседям */
  function search(g, cost, a, b) {
    const { W, H } = g, N = W * H, best = new Float32Array(N).fill(Infinity), from = new Int32Array(N).fill(-1), done = new Uint8Array(N), bx = b % W, by = (b / W) | 0;
    let hk = new Float64Array(4096), hv = new Int32Array(4096), n = 0;
    const push = (k, v) => { if (n === hk.length) { const q = new Float64Array(n * 2), z = new Int32Array(n * 2); q.set(hk); z.set(hv); hk = q; hv = z; } let i = n++; while (i) { const p = (i - 1) >> 1; if (hk[p] <= k) break; hk[i] = hk[p]; hv[i] = hv[p]; i = p; } hk[i] = k; hv[i] = v; };
    const pop = () => { const v = hv[0], k = hk[--n], e = hv[n]; let i = 0; for (;;) { let q = i * 2 + 1; if (q >= n) break; if (q + 1 < n && hk[q + 1] < hk[q]) q++; if (hk[q] >= k) break; hk[i] = hk[q]; hv[i] = hv[q]; i = q; } hk[i] = k; hv[i] = e; return v; };
    const left = i => { const x = Math.abs((i % W) - bx), y = Math.abs(((i / W) | 0) - by); return x > y ? x + y * 0.414 : y + x * 0.414; };
    best[a] = 0; push(left(a), a);
    while (n) {
      const i = pop(); if (done[i]) continue; done[i] = 1; if (i === b) break; const x = i % W, y = (i / W) | 0;
      for (let k = 0; k < 8; k++) {
        const u = x + [1, -1, 0, 0, 1, 1, -1, -1][k], v = y + [0, 0, 1, -1, 1, -1, 1, -1][k]; if (u < 0 || v < 0 || u >= W || v >= H) continue; const j = v * W + u; if (done[j]) continue;
        const s = best[i] + ((cost[i] + cost[j]) / 2) * (k > 3 ? 1.414 : 1); if (s < best[j]) { best[j] = s; from[j] = i; push(s + left(j), j); }
      }
    }
    const out = []; for (let i = b; i >= 0; i = from[i]) out.push(i); return [out.reverse(), best];
  }

  Y.find = (w, A, B) => {
    const g = grid(w), { S, W, H } = g, cost = g.cost.slice(), isHome = q => !Array.isArray(q), mid = q => (isHome(q) ? T.center(q.p) : q);
    const cell = ([x, y]) => T.clamp((y / S) | 0, 0, H - 1) * W + T.clamp((x / S) | 0, 0, W - 1), xy = i => [((i % W) + 0.5) * S, (((i / W) | 0) + 0.5) * S];
    for (const q of [A, B]) if (isHome(q)) for (const p of T.parts(q)) { const [x0, y0, x1, y1] = T.box(p); for (let y = y0 - S; y <= y1 + S; y += S * 0.7) for (let x = x0 - S; x <= x1 + S; x += S * 0.7) if (T.inside(p, x, y)) { const i = cell([x, y]); if (cost[i] >= HARD && cost[i] < 160) cost[i] = 3; } }
    const [way, best] = search(g, cost, cell(mid(A)), cell(mid(B)));
    /* углы сетки долой: натягиваем нитку, пока прямая не дороже пройденного */
    const price = (a, b) => { const u = xy(a), v = xy(b), L = dist(u, v) / S, n = Math.max(1, Math.ceil(L * 1.6)); let s = 0; for (let k = 0; k <= n; k++) { const z = cost[cell(lerp(u, v, k / n))]; if (z >= HARD) return Infinity; s += z; } return (s / (n + 1)) * L; };
    const knots = [way[0]]; for (let i = 0; i < way.length - 1; ) { let j = i + 1, k = i + 1, miss = 0; while (k < way.length - 1 && miss < 14) { k++; if (price(way[i], way[k]) <= (best[way[k]] - best[way[i]]) * 1.02 + 0.3) { j = k; miss = 0; } else miss++; } knots.push(way[j]); i = j; }
    let p = knots.map(xy); if (!isHome(A)) p[0] = A.slice(); if (!isHome(B)) p[p.length - 1] = B.slice();
    const out = (p, q) => { if (!isHome(q)) return p; const inn = z => T.parts(q).some(r => T.inside(r, z[0], z[1])); let i = 0; while (i < p.length - 2 && inn(p[i + 1])) i++; let a = p[i], b = p[i + 1]; if (!inn(a) || inn(b)) return p; for (let k = 0; k < 12; k++) { const m = lerp(a, b, 0.5); if (inn(m)) a = m; else b = m; } return [b, ...p.slice(i + 1)]; };      // линия начинается от порога, а не из-под крыши
    p = out(out(p, A).reverse(), B).reverse();
    if (p.length > 2) { const q = [p[0]]; for (let i = 1; i < p.length - 1; i++) { const r = 5, a = dist(p[i - 1], p[i]), b = dist(p[i], p[i + 1]), u = lerp(p[i], p[i - 1], Math.min(0.45, r / (a || 1))), v = lerp(p[i], p[i + 1], Math.min(0.45, r / (b || 1))); q.push(u, lerp(lerp(u, v, 0.5), p[i], 0.5), v); } q.push(p[p.length - 1]); p = q; }
    p = T.round(p.filter((q, i) => !i || dist(q, p[i - 1]) > 0.3));

    /* что по дороге: улицы, районы, мосты и ворота — в том порядке, в котором их проходят */
    const L = T.len(p), named = w.roads.map((r, k) => [r, T.lineOf(r), k]).filter(q => q[0].t), run = new Map(), wards = new Map(), ward = new Map(w.wards.map(q => [q.id, q.t])); let wet = 0, wall = 0; const step = 5;
    for (let s = 0; s <= L; s += step) {
      const [x, y] = T.at(p, s), z = g.cost[cell([x, y])]; if (z === 70) wet += step; if (z === 160) wall += step; let top = null, d = 1e9;
      for (const [r, line] of named) { const n = T.near(line, x, y)[0] - r.w / 2; if (n < 4 && n < d) { d = n; top = r.t; } } if (top) run.set(top, (run.get(top) || 0) + step);
      let bd = 26, id; for (const b of w.blocks) { if (b.d == null) continue; const q = b.p[0]; if (Math.abs(q[0] - x) > 200 || Math.abs(q[1] - y) > 200) continue; const e = T.inside(b.p, x, y) ? 0 : T.near(b.p, x, y, true)[0]; if (e < bd) { bd = e; id = b.d; } } const t = ward.get(id); if (t) wards.set(t, (wards.get(t) || 0) + step);
    }
    const past = k => g.cross.some(q => !!q.wall === k && T.near(p, q.x, q.y)[0] < 7);
    return { p, ft: Math.max(10, Math.round((L * T.FT) / 10) * 10), roads: [...run].filter(q => q[1] >= 25).map(q => q[0]), wards: [...wards].filter(q => q[1] >= 30).map(q => q[0]), bridge: past(false), gate: past(true), wet: wet > 12, wall: wall > 4 && !past(true) };
  };
})();
