/* Geometry shared by the ritual scenes and the invitation scrolls: what part of the campaign sign belongs to
   which player, and the pictures that are cut around the sign (glass of a window, pieces of a torn map).
   Maths only, no DOM. Everything is deterministic: the same sign and party size always give the same picture,
   so a scroll printed a week ago still matches the television. Signs themselves live in ritual-signs.js. */
(function () {
  'use strict';
  const TAU = Math.PI * 2;
  const mix = (a, b, n) => a + (b - a) * n;
  function rng(seed) {
    return function () {
      seed |= 0; seed = seed + 0x6D2B79F5 | 0;
      let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }
  // A seed that depends on the figure itself: the places of the stars in the sign.
  function seedOf(made, salt) {
    let h = 2166136261 ^ salt;
    for (const p of made.pts) { h ^= Math.round(p.sx * 10); h = Math.imul(h, 16777619); h ^= Math.round(p.sy * 10); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }
  const nearest = (stars, x, y) => {
    let best = 0, far = Infinity;
    stars.forEach((s, i) => { const d = (s.x - x) * (s.x - x) + (s.y - y) * (s.y - y); if (d < far) { far = d; best = i; } });
    return best;
  };

  // ---- Polygons ------------------------------------------------------------------------------------
  // The part of a convex polygon where a·x + b·y <= c.
  function clip(poly, a, b, c) {
    const out = [];
    for (let i = 0; i < poly.length; i++) {
      const p = poly[i], q = poly[(i + 1) % poly.length], dp = a * p.x + b * p.y - c, dq = a * q.x + b * q.y - c;
      if (dp <= 0) out.push(p);
      if ((dp < 0 && dq > 0) || (dp > 0 && dq < 0)) { const t = dp / (dp - dq); out.push({x: mix(p.x, q.x, t), y: mix(p.y, q.y, t)}); }
    }
    return out;
  }
  // Voronoi cells of the sites inside a convex boundary: every cell is the boundary cut by the bisectors.
  function voronoi(sites, bound) {
    return sites.map((s, i) => {
      let poly = bound;
      for (let j = 0; j < sites.length && poly.length > 2; j++) {
        if (j === i) continue;
        const t = sites[j];
        poly = clip(poly, t.x - s.x, t.y - s.y, (t.x * t.x + t.y * t.y - s.x * s.x - s.y * s.y) / 2);
      }
      return poly;
    });
  }
  function centroid(poly) {
    let x = 0, y = 0, area = 0;
    for (let i = 0; i < poly.length; i++) {
      const p = poly[i], q = poly[(i + 1) % poly.length], w = p.x * q.y - q.x * p.y;
      x += (p.x + q.x) * w; y += (p.y + q.y) * w; area += w;
    }
    if (Math.abs(area) < 1e-9) return {x: poly[0].x, y: poly[0].y, area: 0};
    return {x: x / (3 * area), y: y / (3 * area), area: Math.abs(area) / 2};
  }
  const circle = (r, sides) => Array.from({length: sides}, (_, i) => ({x: Math.cos(i / sides * TAU) * r, y: Math.sin(i / sides * TAU) * r}));

  // ---- The marks of the players ------------------------------------------------------------------------
  // A player's own mark (a seal, a jewel, a rosette) must not lie on their place in the sign: a handful of such
  // marks would give the sign away before the whole party is here. Of the `spots` of every player this picks one
  // that lies aside from that place, off the lines of the sign and not in step with the marks of the others.
  function marks(spots, stars, ink, seed) {
    const rand = rng(seed), near = ink.flat().filter((_, k) => k % 2 === 0), out = [];
    const closest = (list, p) => { let m = 1e6; for (const q of list) { const d = (q.x - p.x) * (q.x - p.x) + (q.y - p.y) * (q.y - p.y); if (d < m) m = d; } return Math.sqrt(m); };
    spots.forEach((list, i) => {
      const star = stars[i], turn = rand() * TAU, tx = Math.cos(turn), ty = Math.sin(turn);
      let best = null, top = -Infinity;
      for (const p of list) {
        const dx = p.x - star.x, dy = p.y - star.y, d = Math.hypot(dx, dy) || 1;
        const line = closest(near, p), other = closest(out, p);
        const score = Math.min(d, 120) + Math.min(line, 46) * 2.2 + Math.min(p.rim, 60) * .9 + Math.min(other, 150) * .4 + (dx * tx + dy * ty) / d * 30;
        if (score > top) { top = score; best = p; }
      }
      out.push(best ? {x: best.x, y: best.y} : {x: star.x, y: star.y});
    });
    return out;
  }
  // Places inside a polygon, `rim` from its edge; `gap` is the least of it (less, if the polygon is too narrow).
  function spots(poly, gap, open = () => true) {
    if (poly.length < 3) return [];
    const {min, max, sqrt} = Math;
    const xs = poly.map(p => p.x), ys = poly.map(p => p.y), x0 = min(...xs) + 5, x1 = max(...xs), y0 = min(...ys) + 5, y1 = max(...ys), all = [];
    for (let y = y0; y < y1; y += 11) for (let x = x0; x < x1; x += 11) {
      if (!open(x, y)) continue;
      let inside = false, rim = Infinity;
      for (let a = 0, b = poly.length - 1; a < poly.length; b = a++) {
        const p = poly[a], q = poly[b], ex = q.x - p.x, ey = q.y - p.y, k = max(0, min(1, ((x - p.x) * ex + (y - p.y) * ey) / (ex * ex + ey * ey || 1)));
        if ((p.y > y) !== (q.y > y) && x < (q.x - p.x) * (y - p.y) / (q.y - p.y) + p.x) inside = !inside;
        const gx = p.x + ex * k - x, gy = p.y + ey * k - y;
        rim = min(rim, gx * gx + gy * gy);
      }
      if (inside) all.push({x, y, rim: sqrt(rim)});
    }
    for (let k = 1; k > .2; k *= .75) { const list = all.filter(p => p.rim >= gap * k); if (list.length) return list; }
    return all;
  }

  // ---- The sign, piece by piece -----------------------------------------------------------------------
  // Every stroke of the sign as a polyline, in the units of the scene (`map` moves and scales it).
  function lines(made, map, step = 8) {
    return made.trace.map(piece => {
      const len = piece.s1 - piece.s0, count = Math.max(2, Math.ceil(len / step)), line = [];
      for (let k = 0; k <= count; k++) line.push(map(piece.curve.atS(piece.s0 + len * k / count)));
      return line;
    });
  }
  // Whose part of the sign is whose: every stretch of its lines goes to the nearest star. A player's part
  // is a few polylines, each running away from the player's own star.
  function fragments(made, map = p => p, step = 6) {
    const stars = made.pts.map(p => map({x: p.sx, y: p.sy})), out = stars.map(() => []);
    for (const piece of made.trace) {
      const len = piece.s1 - piece.s0, count = Math.max(1, Math.ceil(len / step));
      let run = null, owner = -1;
      for (let k = 0; k <= count; k++) {
        const p = map(piece.curve.atS(piece.s0 + len * k / count)), best = nearest(stars, p.x, p.y);
        if (best !== owner) {
          if (run) run.push(p);      // neighbours share the point where their parts meet
          run = [p]; out[best].push(run); owner = best;
        } else run.push(p);
      }
    }
    out.forEach((runs, i) => {
      const s = stars[i], d = p => Math.hypot(p.x - s.x, p.y - s.y);
      runs.forEach(run => { if (d(run[run.length - 1]) < d(run[0])) run.reverse(); });
      runs.sort((a, b) => d(a[0]) - d(b[0]));
      for (let k = runs.length - 1; k >= 0; k--) if (runs[k].length < 2) runs.splice(k, 1);
    });
    return out;
  }

  // The first `q` (0–1) of a polyline.
  function partial(pts, q) {
    if (q >= 1) return pts;
    const last = (pts.length - 1) * Math.max(0, q), k = Math.floor(last), out = pts.slice(0, k + 1), a = pts[k], b = pts[k + 1];
    if (b) out.push({x: mix(a.x, b.x, last - k), y: mix(a.y, b.y, last - k)});
    return out;
  }

  // Which of `slots` each of `points` takes so that the picture keeps the shape of the points.
  function match(points, slots) {
    const n = points.length, seat = points.map((_, i) => i);
    const cost = (i, k) => (points[i].x - slots[k].x) ** 2 + (points[i].y - slots[k].y) ** 2;
    for (let pass = 0; pass < 16; pass++) {
      let moved = false;
      for (let a = 0; a < n; a++) for (let b = a + 1; b < n; b++) {
        if (cost(a, seat[b]) + cost(b, seat[a]) < cost(a, seat[a]) + cost(b, seat[b]) - 1e-9) { const k = seat[a]; seat[a] = seat[b]; seat[b] = k; moved = true; }
      }
      if (!moved) break;
    }
    return seat;
  }

  // ---- Tavern ---------------------------------------------------------------------------------------
  // The windows of the front, the ones next to the board first. Every player takes the window that lies
  // where their place in the sign lies; the windows nobody took stay shut.
  const TAVERN = [[-350, -198], [350, -198], [-350, 92], [350, 92], [-590, -198], [590, -198], [-590, 92], [590, 92]];
  function tavern(made) {
    const n = made.pts.length, slots = TAVERN.slice(0, n).map(([x, y]) => ({x, y}));
    const seat = match(made.pts.map(p => ({x: p.sx * 2.5, y: -53 + p.sy * .65})), slots);
    return {windows: seat.map(k => slots[k]), shut: TAVERN.slice(n).map(([x, y]) => ({x, y}))};
  }

  // ---- Beacons --------------------------------------------------------------------------------------
  // A signal fire on a peak for every player, left to right in the order of their places in the sign.
  // The peaks stand in three ranges: far (0), middle (1), near (2); `k` is the size of the tower there.
  function beacons(made) {
    const n = made.pts.length, rand = rng(seedOf(made, 41)), out = new Array(n), first = Math.floor(rand() * 3);
    const order = made.pts.map((_, i) => i).sort((a, b) => made.pts[a].sx - made.pts[b].sx || a - b);
    order.forEach((i, k) => {
      const layer = [1, 0, 2][(k + first) % 3];
      out[i] = {x: mix(-640, 640, n > 1 ? k / (n - 1) : .5) + (rand() - .5) * 30, y: [95, 168, 246][layer] + rand() * 28, layer, k: [.76, .9, 1.06][layer]};
    });
    return out;
  }

  // ---- Standing stones --------------------------------------------------------------------------------
  // The stones of the summoning circle: one for every player on an arc open towards the viewer, left to right
  // in the order of their places in the sign. `a` — the angle of the stone (0 — right, a quarter turn — towards
  // the viewer), `from`–`to` — the player's equal share of the ring, `mid` — its middle.
  function stones(made) {
    const n = made.pts.length, span = TAU * .6, share = TAU / n, out = new Array(n);
    made.pts.map((_, i) => i).sort((a, b) => made.pts[a].sx - made.pts[b].sx || made.pts[b].sy - made.pts[a].sy || a - b).forEach((i, k) => {
      // equal turns would press the stones together at the sides, where the circle runs away from the viewer:
      // between the outer two they are spread half by the turn, half by the width
      const mid = -Math.PI / 2 + (k - (n - 1) / 2) * share, turn = -Math.PI / 2 + (k / (n - 1) - .5) * span;
      const a = k % (n - 1) ? -Math.acos(mix(Math.cos(turn), Math.cos(span / 2 - Math.PI / 2) * (2 * k / (n - 1) - 1), .5)) : turn;
      out[i] = {a, mid, from: mid - share / 2, to: mid + share / 2};
    });
    return out;
  }

  // Runes: strokes in a box 10 wide and 16 tall. The rune on a player's stone is the one on their invitation.
  const RUNES = [
    [[[-4, 8], [-4, -8]], [[-4, -8], [4, -2], [-4, 3]]], [[[0, 8], [0, -8]], [[0, -8], [5, -3]], [[0, -2], [5, 3]]],
    [[[-4, 8], [-4, -8], [4, 8], [4, -8]]], [[[0, -8], [0, 8]], [[-5, -3], [0, -8], [5, -3]]],
    [[[-4, -8], [4, 8]], [[4, -8], [-4, 8]]], [[[-4, -8], [-4, 8]], [[-4, -8], [4, 0], [-4, 8]]],
    [[[0, -8], [0, 8]], [[-4, -4], [4, 4]]], [[[-4, 8], [0, -8], [4, 8]]],
    [[[-4, -8], [-4, 8]], [[-4, 0], [4, -8]], [[-4, 0], [4, 8]]], [[[0, -8], [0, 8]], [[-4, -8], [4, -8]], [[-4, 8], [4, 8]]],
    [[[0, -7], [5, 0], [0, 7], [-5, 0], [0, -7]]], [[[-4, -8], [4, -3], [-4, 2], [4, 8]]]
  ];
  const stoneRune = i => RUNES[(i * 5 + 1) % RUNES.length];

  // ---- Stained glass ------------------------------------------------------------------------------------
  // A round window whose leading follows the sign: seeds stand in pairs on both sides of every line of the
  // sign, so the borders between their cells run along the line; rings of seeds fill the rest like a rose
  // window. Units are those of the window: its centre is (0, 0). Each cell belongs to the nearest star.
  // With `plain` the panes know nothing of the sign: such is the window until the whole party is here.
  function glass(made, radius, scale, plain = false) {
    const rand = rng(seedOf(made, 0x61a55));
    const map = p => ({x: p.x * scale, y: (p.y + 2) * scale});
    const stars = made.pts.map(p => map({x: p.sx, y: p.sy}));
    const lead = lines(made, map, 8), seeds = [], near = [];
    for (const line of lead) for (const p of line) near.push(p);
    const free = (x, y, gap) => seeds.every(s => (s.x - x) * (s.x - x) + (s.y - y) * (s.y - y) >= gap * gap);
    if (!plain) for (const piece of made.trace) {
      const len = piece.s1 - piece.s0, count = Math.max(1, Math.round(len * scale / 40));
      for (let k = 0; k < count; k++) {
        const s = piece.s0 + len * (k + .5) / count;
        const p = map(piece.curve.atS(s)), a = map(piece.curve.atS(Math.max(piece.s0, s - 2))), b = map(piece.curve.atS(Math.min(piece.s1, s + 2)));
        const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1, nx = -dy / d * 15, ny = dx / d * 15;
        const one = {x: p.x + nx, y: p.y + ny}, two = {x: p.x - nx, y: p.y - ny};
        // a pair goes in whole or not at all: half a pair would pull the border off the line
        if (Math.hypot(one.x, one.y) > radius - 12 || Math.hypot(two.x, two.y) > radius - 12) continue;
        if (!free(one.x, one.y, 17) || !free(two.x, two.y, 17)) continue;
        seeds.push(one, two);
      }
    }
    const rings = [[0, 1], [.2, 7], [.4, 13], [.6, 19], [.8, 25], [.95, 33]];
    for (const [share, count] of rings) {
      const turn = rand() * TAU;
      for (let k = 0; k < count; k++) {
        const a = turn + k / count * TAU, r = share * radius + (rand() - .5) * 12;
        const x = Math.cos(a) * r + (rand() - .5) * 8, y = Math.sin(a) * r + (rand() - .5) * 8;
        if (!free(x, y, 30) || !plain && near.some(p => (p.x - x) * (p.x - x) + (p.y - y) * (p.y - y) < 26 * 26)) continue;
        seeds.push({x, y});
      }
    }
    const cells = [];
    voronoi(seeds, circle(radius, 72)).forEach(poly => {
      if (poly.length < 3) return;
      const c = centroid(poly);
      if (c.area < 30) return;
      const owner = nearest(stars, c.x, c.y);
      cells.push({poly, x: c.x, y: c.y, area: c.area, owner, shade: rand(), tone: rand()});
    });
    const mine = stars.map((_, i) => {
      const own = cells.filter(c => c.owner === i).map(c => ({x: c.x, y: c.y, rim: Math.min(60, (radius - 24 - Math.hypot(c.x, c.y)) * 2, Math.sqrt(c.area))})), inner = own.filter(c => c.rim > 15);
      return inner.length ? inner : own;
    });
    const jewels = marks(mine, stars, lead, seedOf(made, 0x1e3b));
    for (const c of cells) c.far = Math.hypot(c.x - jewels[c.owner].x, c.y - jewels[c.owner].y);
    return {radius, stars, marks: jewels, lead, cells};
  }

  // ---- A torn map ---------------------------------------------------------------------------------------
  // A sheet torn into one piece per player. The tears run between the players' places in the sign (Voronoi
  // borders); every tear is ragged, and both sides of a tear share its line exactly, so the pieces fit.
  // Units are those of the sheet: its centre is (0, 0), its half-sizes are hw and hh.
  function torn(made, hw, hh, scale) {
    const map = p => ({x: p.x * scale, y: (p.y + 2) * scale});
    const stars = made.pts.map(p => map({x: p.sx, y: p.sy})), seed = seedOf(made, 0x70a9);
    const cells = voronoi(stars, [{x: -hw, y: -hh}, {x: hw, y: -hh}, {x: hw, y: hh}, {x: -hw, y: hh}]);
    // Corners that two or three pieces share are one point, however each piece computed it.
    const corners = [];
    const corner = p => {
      let at = corners.findIndex(c => Math.abs(c.x - p.x) < .02 && Math.abs(c.y - p.y) < .02);
      if (at < 0) at = corners.push({x: p.x, y: p.y}) - 1;
      return at;
    };
    const tears = new Map();
    function ragged(a, b, owner, other) {
      const flip = a > b, id = flip ? b + '>' + a : a + '>' + b;
      let tear = tears.get(id);
      if (!tear) {
        const p = corners[flip ? b : a], q = corners[flip ? a : b], len = Math.hypot(q.x - p.x, q.y - p.y) || 1;
        const count = Math.max(1, Math.round(len / 10)), nx = -(q.y - p.y) / len, ny = (q.x - p.x) / len;
        const rough = other < 0 ? 5 : 13, rand = rng(seed ^ Math.imul((flip ? b : a) + 1, 7919) ^ Math.imul((flip ? a : b) + 1, 104729)), line = [p];
        let drift = 0;
        for (let k = 1; k < count; k++) {
          drift = drift * .72 + (rand() - .5) * rough;                 // a tear wanders, then jerks
          const taper = Math.min(1, Math.min(k, count - k) / 2.5), off = (drift + (rand() - .5) * rough * .5) * taper, along = k / count + (rand() - .5) * .35 / count;
          line.push({x: mix(p.x, q.x, along) + nx * off, y: mix(p.y, q.y, along) + ny * off});
        }
        line.push(q);
        tears.set(id, tear = {line, a: owner, b: other});
      }
      return flip ? tear.line.slice().reverse() : tear.line;
    }
    const pieces = cells.map((cell, i) => {
      const poly = [], near = [];
      for (let k = 0; k < cell.length; k++) {
        const p = cell[k], q = cell[(k + 1) % cell.length], a = corner(p), b = corner(q);
        if (a === b) continue;
        // whose bisector this side lies on; none — the edge of the sheet
        const mx = (p.x + q.x) / 2, my = (p.y + q.y) / 2, mine = Math.hypot(mx - stars[i].x, my - stars[i].y);
        let other = -1;
        stars.forEach((s, j) => { if (j !== i && other < 0 && Math.abs(Math.hypot(mx - s.x, my - s.y) - mine) < .05) other = j; });
        if (other >= 0) near.push(other);
        const line = ragged(a, b, i, other);
        for (let n = 0; n < line.length - 1; n++) poly.push(line[n]);
      }
      const c = poly.length > 2 ? centroid(poly) : {x: stars[i].x, y: stars[i].y, area: 0};
      const xs = poly.map(p => p.x), ys = poly.map(p => p.y);
      return {poly, x: c.x, y: c.y, area: c.area, near, box: {x0: Math.min(...xs), y0: Math.min(...ys), x1: Math.max(...xs), y1: Math.max(...ys)}};
    });
    return {hw, hh, stars, lines: lines(made, map, 8), pieces, seams: [...tears.values()].filter(t => t.b >= 0)};
  }

  window.RitualGeo = {rng, seedOf, nearest, clip, voronoi, centroid, circle, lines, fragments, partial, match, marks, spots, glass, torn, tavern, beacons, stones, RUNES, stoneRune};
})();
