/* Геометрия поля — та же логика, что на сервере (turntables/vtt_geom.py): клетки и гексы, расстояния по правилам диагоналей,
   «от края до края», путь по клеткам и его стоимость. Браузер считает для мгновенного отклика, решает сервер.
   Совпадение проверяется общими эталонами tests/fixtures/vtt_geom.json (Python и Node). Только здесь — умный путь (astar).
   Сетка g: {type: square | hex_flat | hex_pointy | none, px, py, ox, oy, ft}. Клетка — [столбец, ряд] или осевые [q, r] у гексов. */
(function (root) {
  'use strict';
  var EPS = 1e-6, SQ3 = Math.sqrt(3);
  var SIZES = {tiny: .5, small: 1, medium: 1, large: 2, huge: 3, gargantuan: 4};
  var HEX_R = {tiny: .1, small: .1, medium: .1, large: .6, huge: 1.05, gargantuan: 1.6};
  var HEX_DIRS = [[1, 0], [1, -1], [0, -1], [-1, 0], [-1, 1], [0, 1]];
  var SQ_DIRS = [[1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1], [1, -1]];
  function isHex(g) { return g.type === 'hex_flat' || g.type === 'hex_pointy'; }
  function rnd(v) { return Math.floor(v + .5); }
  function gpy(g) { return g.py || g.px; }
  function key(c) { return c[0] + ',' + c[1]; }
  function hexRound(q, r) {
    var x = q, z = r, y = -x - z, rx = rnd(x), ry = rnd(y), rz = rnd(z);
    var dx = Math.abs(rx - x), dy = Math.abs(ry - y), dz = Math.abs(rz - z);
    if (dx > dy && dx > dz) rx = -ry - rz; else if (dy <= dz) rz = -rx - ry;
    return [rx, rz];
  }
  function cellOf(g, x, y) {
    if (!isHex(g)) return [Math.floor((x - g.ox) / g.px + EPS), Math.floor((y - g.oy) / gpy(g) + EPS)];
    var s = g.px / SQ3, px = x - g.ox, py = y - g.oy;
    if (g.type === 'hex_pointy') return hexRound((SQ3 / 3 * px - py / 3) / s, (2 / 3 * py) / s);
    return hexRound((2 / 3 * px) / s, (-px / 3 + SQ3 / 3 * py) / s);
  }
  function cellCenter(g, c) {
    if (!isHex(g)) return [g.ox + (c[0] + .5) * g.px, g.oy + (c[1] + .5) * gpy(g)];
    var s = g.px / SQ3;
    if (g.type === 'hex_pointy') return [g.ox + s * SQ3 * (c[0] + c[1] / 2), g.oy + s * 1.5 * c[1]];
    return [g.ox + s * 1.5 * c[0], g.oy + s * SQ3 * (c[1] + c[0] / 2)];
  }
  function neighbors(g, c) { return (isHex(g) ? HEX_DIRS : SQ_DIRS).map(function (d) { return [c[0] + d[0], c[1] + d[1]]; }); }
  function metric(g, dx, dy, diag) {
    if (isHex(g)) return Math.max(Math.abs(dx), Math.abs(dy), Math.abs(dx + dy));
    dx = Math.abs(dx); dy = Math.abs(dy);
    if (diag === '5105') return Math.max(dx, dy) + Math.floor(Math.min(dx, dy) / 2);
    if (diag === 'euclid') return Math.sqrt(dx * dx + dy * dy);
    return Math.max(dx, dy);
  }
  function cellsDist(g, a, b, diag) { return metric(g, b[0] - a[0], b[1] - a[1], diag); }
  function feet(g, cells) { return Math.floor(cells * (g.ft || 5) / 5 + .5 + EPS) * 5; }
  function snap(g, x, y, size) {
    if (g.type === 'none') return [x, y];
    if (isHex(g)) {
      var c = cellCenter(g, cellOf(g, x, y));
      if (size !== 'large' && size !== 'gargantuan') return c;
      var s = g.px / SQ3, best = null, bd = null;
      for (var i = 0; i < 6; i++) {
        var ang = Math.PI / 180 * (60 * i + (g.type === 'hex_pointy' ? 30 : 0)), vx = c[0] + s * Math.cos(ang), vy = c[1] + s * Math.sin(ang);
        var d = (vx - x) * (vx - x) + (vy - y) * (vy - y);
        if (bd === null || d < bd - EPS) { best = [vx, vy]; bd = d; }
      }
      return best;
    }
    var px = g.px, py = gpy(g), n = SIZES[size] || 1;
    if (n < 1) return [g.ox + (Math.floor((x - g.ox) / (px / 2)) + .5) * px / 2, g.oy + (Math.floor((y - g.oy) / (py / 2)) + .5) * py / 2];
    if (Math.round(n) % 2) return [g.ox + (Math.floor((x - g.ox) / px) + .5) * px, g.oy + (Math.floor((y - g.oy) / py) + .5) * py];
    return [g.ox + rnd((x - g.ox) / px) * px, g.oy + rnd((y - g.oy) / py) * py];
  }
  var SLACK = .02;                      // место фишки приходит округлённым: на дробной клетке край не должен цеплять соседнюю
  function spaceCells(g, x, y, size) {
    var out = [];
    if (isHex(g)) {
      var c0 = cellOf(g, x, y), lim = (HEX_R[size] || .1) * g.px + EPS;
      for (var dq = -2; dq <= 2; dq++) for (var dr = -2; dr <= 2; dr++) {
        var c = [c0[0] + dq, c0[1] + dr], p = cellCenter(g, c);
        if (Math.hypot(p[0] - x, p[1] - y) <= lim) out.push(c);
      }
      return out.length ? out : [c0];
    }
    var n = SIZES[size] || 1, px = g.px, py = gpy(g);
    var x0 = Math.floor((x - n * px / 2 - g.ox) / px + SLACK), x1 = Math.floor((x + n * px / 2 - g.ox) / px - SLACK);
    var y0 = Math.floor((y - n * py / 2 - g.oy) / py + SLACK), y1 = Math.floor((y + n * py / 2 - g.oy) / py - SLACK);
    for (var cy = y0; cy <= Math.max(y0, y1); cy++) for (var cx = x0; cx <= Math.max(x0, x1); cx++) out.push([cx, cy]);
    return out;
  }
  function rise(g, e1, s1, e2, s2) {          // разница высот двух существ в клетках «от края до края»: 0 — на одной высоте, 1 — одно прямо над другим
    var ft = g.ft || 5, a = (e1 || 0) / ft, b = (e2 || 0) / ft;
    return Math.max(0, b - a - Math.max(1, SIZES[s1] || 1) + 1, a - b - Math.max(1, SIZES[s2] || 1) + 1);
  }
  function lift(d, up, diag) {               // расстояние по земле вместе с высотой: она считается как ещё одна диагональ
    if (!up) return d;
    if (diag === '5105') return Math.max(d, up) + Math.floor(Math.min(d, up) / 2);
    return diag === 'euclid' ? Math.sqrt(d * d + up * up) : Math.max(d, up);
  }
  function gap(g, a, b, diag, up) {
    if (up) return lift(gap(g, a, b, diag), up, diag);
    if (isHex(g)) { var m = Infinity; a.forEach(function (p) { b.forEach(function (q) { m = Math.min(m, cellsDist(g, p, q)); }); }); return m; }
    function ext(l, i) { var v = l.map(function (c) { return c[i]; }); return [Math.min.apply(null, v), Math.max.apply(null, v)]; }
    var ax = ext(a, 0), ay = ext(a, 1), bx = ext(b, 0), by = ext(b, 1);
    return metric(g, Math.max(0, bx[0] - ax[1], ax[0] - bx[1]), Math.max(0, by[0] - ay[1], ay[0] - by[1]), diag);
  }
  function lineCells(g, a, b) {
    var out = [], i, n;
    if (isHex(g)) {
      n = cellsDist(g, a, b); if (!n) return [[a[0], a[1]]];
      for (i = 0; i <= n; i++) out.push(hexRound(a[0] + (b[0] - a[0]) * i / n + 1e-6, a[1] + (b[1] - a[1]) * i / n + 2e-6));
      return out;
    }
    var dx = b[0] - a[0], dy = b[1] - a[1];
    n = Math.max(Math.abs(dx), Math.abs(dy)); if (!n) return [[a[0], a[1]]];
    for (i = 0; i <= n; i++) out.push([a[0] + rnd(dx * i / n), a[1] + rnd(dy * i / n)]);
    return out;
  }
  function pathCells(g, pts) {
    var cells = [];
    pts.forEach(function (p) {
      var c = cellOf(g, p[0], p[1]), last = cells[cells.length - 1];
      if (!last) cells.push(c);
      else if (c[0] !== last[0] || c[1] !== last[1]) cells.push.apply(cells, lineCells(g, last, c).slice(1));
    });
    return cells;
  }
  /* o: {diag, dd, used_diag, difficult: [[cx, cy]…] или объект-набор ключей «cx,cy», extra} → {ft, diag, steps} */
  function pathCost(g, cells, o) {
    o = o || {};
    var ft = g.ft || 5, hexg = isHex(g), total = 0, steps = [], nd = o.used_diag || 0, diag = o.diag || '555', hard = {};
    if (Array.isArray(o.difficult)) o.difficult.forEach(function (c) { hard[key(c)] = 1; }); else if (o.difficult) hard = o.difficult;
    for (var i = 1; i < cells.length; i++) {
      var a = cells[i - 1], b = cells[i], isDiag = !hexg && a[0] !== b[0] && a[1] !== b[1], base = ft;
      if (isDiag && diag === '5105') { nd++; base = nd % 2 === 0 ? ft * 2 : ft; }
      else if (isDiag && diag === 'euclid') base = ft * Math.SQRT2;
      var add = (o.extra || 0) + (hard[key(b)] ? 1 : 0);
      var cost = (o.dd === '+5' && diag === '5105') ? base + ft * add : base * (1 + add);
      steps.push(cost); total += cost;
    }
    if (diag === 'euclid' && !hexg) { total = Math.floor(total / 5 + .5 + EPS) * 5; steps = steps.map(function (s) { return Math.round(s * 1000) / 1000; }); }
    return {ft: Math.round(total), diag: nd, steps: steps};
  }
  /* Умный путь Мастера: A* по клеткам. stepCost(a, b) → футы шага или null (нельзя). Возвращает клетки от start до goal или null. */
  function astar(g, start, goal, stepCost, limit) {
    var open = [{c: start, g: 0, f: 0}], best = {}, from = {}, seen = 0, ft = g.ft || 5;
    best[key(start)] = 0;
    while (open.length && seen++ < (limit || 20000)) {
      var bi = 0;
      for (var i = 1; i < open.length; i++) if (open[i].f < open[bi].f) bi = i;
      var cur = open.splice(bi, 1)[0];
      if (cur.c[0] === goal[0] && cur.c[1] === goal[1]) {
        var path = [cur.c], k = key(cur.c);
        while (from[k]) { path.unshift(from[k]); k = key(from[k]); }
        return path;
      }
      if (cur.g > best[key(cur.c)]) continue;
      neighbors(g, cur.c).forEach(function (n) {
        var w = stepCost(cur.c, n); if (w == null) return;
        var ng = cur.g + w, nk = key(n);
        if (best[nk] != null && best[nk] <= ng) return;
        best[nk] = ng; from[nk] = cur.c;
        open.push({c: n, g: ng, f: ng + cellsDist(g, n, goal, '555') * ft});
      });
    }
    return null;
  }
  /* ---------- туман: фигуры и «закрыта ли точка» (как in_shape / fog_closed / shape_center на сервере) ---------- */
  function inShape(s, x, y) {
    var t = s.t, i;
    if (t === 'all') return true;
    if (t === 'rect') return s.x - EPS <= x && x <= s.x + s.w + EPS && s.y - EPS <= y && y <= s.y + s.h + EPS;
    if (t === 'circle') return (x - s.x) * (x - s.x) + (y - s.y) * (y - s.y) <= s.r * s.r + EPS;
    if (t === 'cells') {
      var cx = Math.floor((x - s.ox) / s.px + EPS), cy = Math.floor((y - s.oy) / s.py + EPS);
      for (i = 0; i < s.c.length; i++) if (s.c[i][0] === cx && s.c[i][1] === cy) return true;
      return false;
    }
    if (t === 'poly') {
      var p = s.p, inside = false, n = p.length;
      for (i = 0; i < n; i++) {
        var x1 = p[i][0], y1 = p[i][1], x2 = p[(i + 1) % n][0], y2 = p[(i + 1) % n][1];
        if ((y1 > y) !== (y2 > y) && x < (x2 - x1) * (y - y1) / (y2 - y1) + x1) inside = !inside;
      }
      return inside;
    }
    return false;
  }
  function fogClosed(ops, x, y) {
    var closed = true;
    for (var i = 0; i < ops.length; i++) if (inShape(ops[i].s, x, y)) closed = ops[i].op === 'hide';
    return closed;
  }
  function shapeCenter(s) {
    if (s.t === 'rect') return [s.x + s.w / 2, s.y + s.h / 2];
    if (s.t === 'circle') return [s.x, s.y];
    if (s.t === 'poly' && s.p.length) return [s.p.reduce(function (v, q) { return v + q[0]; }, 0) / s.p.length, s.p.reduce(function (v, q) { return v + q[1]; }, 0) / s.p.length];
    if (s.t === 'cells' && s.c.length) return [s.ox + (s.c[0][0] + .5) * s.px, s.oy + (s.c[0][1] + .5) * s.py];
    return [0, 0];
  }
  /* ---------- стены: пересечение отрезков, запрет шага (как seg_hit / space_offs / step_wall / path_wall / seg_dist на сервере) ---------- */
  function segHit(ax, ay, bx, by, cx, cy, dx, dy) {
    function orient(px, py, qx, qy, rx, ry) { return (qx - px) * (ry - py) - (qy - py) * (rx - px); }
    function within(px, py, qx, qy, rx, ry) { return Math.min(px, qx) - 1e-4 <= rx && rx <= Math.max(px, qx) + 1e-4 && Math.min(py, qy) - 1e-4 <= ry && ry <= Math.max(py, qy) + 1e-4; }
    var tol = 1e-7 * (Math.abs(bx - ax) + Math.abs(by - ay) + 1) * (Math.abs(dx - cx) + Math.abs(dy - cy) + 1);
    var d1 = orient(cx, cy, dx, dy, ax, ay), d2 = orient(cx, cy, dx, dy, bx, by), d3 = orient(ax, ay, bx, by, cx, cy), d4 = orient(ax, ay, bx, by, dx, dy);
    if (((d1 > tol && d2 < -tol) || (d1 < -tol && d2 > tol)) && ((d3 > tol && d4 < -tol) || (d3 < -tol && d4 > tol))) return true;
    return (Math.abs(d1) <= tol && within(cx, cy, dx, dy, ax, ay)) || (Math.abs(d2) <= tol && within(cx, cy, dx, dy, bx, by)) ||
      (Math.abs(d3) <= tol && within(ax, ay, bx, by, cx, cy)) || (Math.abs(d4) <= tol && within(ax, ay, bx, by, dx, dy));
  }
  function spaceOffs(g, x, y, size) {
    var c0 = cellCenter(g, cellOf(g, x, y));
    return spaceCells(g, x, y, size).map(function (c) { var p = cellCenter(g, c); return [Math.round((p[0] - c0[0]) * 1e6) / 1e6, Math.round((p[1] - c0[1]) * 1e6) / 1e6]; });
  }
  function stepWall(g, a, b, walls, offs) {
    var p = cellCenter(g, a), q = cellCenter(g, b);
    offs = offs || [[0, 0]];
    for (var i = 0; i < walls.length; i++) for (var j = 0; j < offs.length; j++) {
      var w = walls[i], o = offs[j];
      if (segHit(p[0] + o[0], p[1] + o[1], q[0] + o[0], q[1] + o[1], w[0], w[1], w[2], w[3])) return i;
    }
    return -1;
  }
  function pathWall(g, cells, walls, offs) {
    if (!walls || !walls.length) return null;
    for (var i = 1; i < cells.length; i++) { var w = stepWall(g, cells[i - 1], cells[i], walls, offs); if (w >= 0) return [i, w]; }
    return null;
  }
  function segDist(px, py, ax, ay, bx, by) {
    var vx = bx - ax, vy = by - ay, ln = vx * vx + vy * vy;
    var t = ln < EPS ? 0 : Math.max(0, Math.min(1, ((px - ax) * vx + (py - ay) * vy) / ln));
    return Math.hypot(px - (ax + vx * t), py - (ay + vy * t));
  }
  /* ---------- области заклинаний (как aoe_px / aoe_has / aoe_cells на сервере) ---------- */
  function aoePx(g, s) {
    var k = g.px / (g.ft || 5), a = (s.a || 0) * Math.PI / 180, size = (s.size || 0) * k;
    var out = {t: s.t, x: s.x, y: s.y, dx: Math.round(Math.cos(a) * 1e12) / 1e12, dy: Math.round(Math.sin(a) * 1e12) / 1e12};
    if (s.t === 'sphere' || s.t === 'cylinder') out.r = size + (s.pad || 0) * k;          // pad — от края фишки, с которой область ездит
    else if (s.t === 'line') { out.l = size; out.hw = (s.w || 5) * k / 2; }
    else if (s.t === 'cube') { out.l = size; out.hw = size / 2; }
    else { out.l = size; out.hw = null; }
    return out;
  }
  function aoeHas(p, x, y) {
    var vx = x - p.x, vy = y - p.y;
    if (p.r != null) return vx * vx + vy * vy <= p.r * p.r + EPS;
    var along = vx * p.dx + vy * p.dy, perp = Math.abs(vx * p.dy - vy * p.dx);
    if (along < -EPS || along > p.l + EPS) return false;
    return perp <= (p.hw == null ? along / 2 : p.hw) + EPS;
  }
  function auraCells(g, space, ft, diag) {          // клетки не дальше ft футов от пространства фишки — тем же счётом, что и расстояние между фишками
    var xs = space.map(function (c) { return c[0]; }), ys = space.map(function (c) { return c[1]; }), n = Math.ceil(ft / (g.ft || 5)) + 1, out = [];
    if (g.type !== 'square' || n > 60) return out;
    for (var y = Math.min.apply(null, ys) - n; y <= Math.max.apply(null, ys) + n; y++) for (var x = Math.min.apply(null, xs) - n; x <= Math.max.apply(null, xs) + n; x++)
      if (feet(g, gap(g, space, [[x, y]], diag)) <= ft) out.push([x, y]);
    return out;
  }
  function edges(g, cells) {          // обвод набора клеток: только внешние стороны
    var has = {}, w = g.px, h = gpy(g), d = '';
    cells.forEach(function (c) { has[key(c)] = 1; });
    cells.forEach(function (c) {
      var x = g.ox + c[0] * w, y = g.oy + c[1] * h;
      if (!has[(c[0]) + ',' + (c[1] - 1)]) d += 'M' + x + ' ' + y + 'h' + w;
      if (!has[(c[0]) + ',' + (c[1] + 1)]) d += 'M' + x + ' ' + (y + h) + 'h' + w;
      if (!has[(c[0] - 1) + ',' + c[1]]) d += 'M' + x + ' ' + y + 'v' + h;
      if (!has[(c[0] + 1) + ',' + c[1]]) d += 'M' + (x + w) + ' ' + y + 'v' + h;
    });
    return d;
  }
  function aoeCells(g, s, rule, n) {
    if (g.type !== 'square') return [];
    rule = rule || 'half'; n = n || 8;
    var p = aoePx(g, s), px = g.px, py = g.py || g.px, x0, x1, y0, y1;
    if (p.r != null) { x0 = p.x - p.r; x1 = p.x + p.r; y0 = p.y - p.r; y1 = p.y + p.r; }
    else {
      var hw = p.hw == null ? p.l / 2 : p.hw, ex = p.x + p.dx * p.l, ey = p.y + p.dy * p.l;
      var xs = [p.x - p.dy * hw, p.x + p.dy * hw, ex - p.dy * hw, ex + p.dy * hw], ys = [p.y + p.dx * hw, p.y - p.dx * hw, ey + p.dx * hw, ey - p.dx * hw];
      x0 = Math.min.apply(null, xs); x1 = Math.max.apply(null, xs); y0 = Math.min.apply(null, ys); y1 = Math.max.apply(null, ys);
    }
    var cx0 = Math.floor((x0 - g.ox) / px) - 1, cx1 = Math.floor((x1 - g.ox) / px) + 1, cy0 = Math.floor((y0 - g.oy) / py) - 1, cy1 = Math.floor((y1 - g.oy) / py) + 1, out = [];
    if ((cx1 - cx0) * (cy1 - cy0) > 40000) return out;
    for (var cy = cy0; cy <= cy1; cy++) for (var cx = cx0; cx <= cx1; cx++) {
      var bx = g.ox + cx * px, by = g.oy + cy * py;
      if (rule === 'center') { if (aoeHas(p, bx + px / 2, by + py / 2)) out.push([cx, cy]); continue; }
      var cnt = 0;
      for (var i = 0; i < n; i++) for (var j = 0; j < n; j++) if (aoeHas(p, bx + (i + .5) * px / n, by + (j + .5) * py / n)) cnt++;
      if (rule === 'half' ? cnt * 2 >= n * n : cnt > 0) out.push([cx, cy]);
    }
    return out;
  }
  root.VTTGeom = {EPS: EPS, SIZES: SIZES, isHex: isHex, key: key, cellOf: cellOf, cellCenter: cellCenter, neighbors: neighbors, metric: metric,
    cellsDist: cellsDist, feet: feet, snap: snap, spaceCells: spaceCells, gap: gap, rise: rise, lift: lift, lineCells: lineCells, pathCells: pathCells, pathCost: pathCost, astar: astar,
    inShape: inShape, fogClosed: fogClosed, shapeCenter: shapeCenter,
    segHit: segHit, spaceOffs: spaceOffs, stepWall: stepWall, pathWall: pathWall, segDist: segDist,
    aoePx: aoePx, aoeHas: aoeHas, aoeCells: aoeCells, auraCells: auraCells, edges: edges};
})(typeof window !== 'undefined' ? window : globalThis);
