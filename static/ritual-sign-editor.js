/* Редактор знаков кампании: окно, в котором Мастер чертит свой знак. Открывается со страницы «Ритуал сбора»
   (ritual-sign-picker.js) и из репетиции в лаборатории (animation-lab/ritual-lab.js).

   RitualSignEditor.open({name, strokes, base, count, save, onClose})
     name, strokes — знак, который правят (нет — чистое поле); base {id, name} — знак, который можно взять за основу;
     count — число участников для образца; save({name, strokes}) → Promise — сохранить, ошибка показывается в окне.
   RitualSignEditor.server(url, csrf) и .local(key) — где хранятся знаки: на сайте у Мастера или в этом браузере.

   Линия чертежа — узлы с рычагами: {id, n: [{x, y, i, o}], z, c, s, g}; i и o — рычаги кривой до и после узла (нет —
   отрезок прямой), z — замкнута, c — центр фигуры, s — симметрия, g — общий номер частей одной фигуры. Повторы по
   симметрии не хранятся: их рисует copies(). Линии никогда не меняются на месте, поэтому отмена — это прежний список. */
(function () {
  'use strict';
  const S = window.RitualSigns;
  if (!S) return;

  const TAU = Math.PI * 2, DEG = Math.PI / 180, HALF = 260, CELL = 20, MAX = 48, DRAFT = 'draft-sign', PREFS = 'turntables.sign-editor';
  const EDGE = HALF - 4;

  // ---- Мелочи -----------------------------------------------------------------------------------------------
  const pt = (x, y) => ({x, y});
  const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
  const mix = (a, b, t) => a + (b - a) * t;
  const between = (a, b, t) => pt(mix(a.x, b.x, t), mix(a.y, b.y, t));
  const polar = (c, r, a) => pt(c.x + r * Math.cos(a), c.y + r * Math.sin(a));
  const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));
  const r1 = n => Math.round(n * 10) / 10 || 0;
  const turn = a => ((a % TAU) + TAU) % TAU;
  const cells = n => (Math.round(n / CELL * 10) / 10).toString().replace('.', ',');
  const esc = text => String(text).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'})[c]);
  let lastId = 0;
  const fresh = (n, more) => ({id: ++lastId, n, z: false, c: null, s: '', g: 0, ...more});

  const kept = new WeakMap();
  function memo(of, key, make) {
    let box = kept.get(of);
    if (!box) kept.set(of, box = {});
    return key in box ? box[key] : (box[key] = make());
  }

  // ---- Линии чертежа ----------------------------------------------------------------------------------------
  function segs(item) {
    return memo(item, 'segs', () => {
      const n = item.n, out = [];
      for (let k = 0; k < (item.z ? n.length : n.length - 1); k++) {
        const a = n[k], b = n[(k + 1) % n.length];
        out.push({a, b, k, line: !a.o && !b.i, p: [a, a.o || a, b.i || b, b]});
      }
      return out;
    });
  }
  function along(s, t) {
    if (s.line) return between(s.a, s.b, t);
    const u = 1 - t, [a, b, c, d] = s.p, f = key => u * u * u * a[key] + 3 * u * u * t * b[key] + 3 * u * t * t * c[key] + t * t * t * d[key];
    return pt(f('x'), f('y'));
  }
  // Линия точками, по отрезкам: для поиска ближайшего места, пересечений и рамки.
  function dense(item) {
    return memo(item, 'dense', () => segs(item).map(s => (s.line ? [pt(s.a.x, s.a.y), pt(s.b.x, s.b.y)] : Array.from({length: 21}, (_, i) => along(s, i / 20)))));
  }
  function nearest(item, p) {
    let best = {d: Infinity};
    dense(item).forEach((points, k) => {
      for (let i = 1; i < points.length; i++) {
        const a = points[i - 1], b = points[i], dx = b.x - a.x, dy = b.y - a.y;
        const t = clamp(((p.x - a.x) * dx + (p.y - a.y) * dy) / (dx * dx + dy * dy || 1), 0, 1), q = pt(a.x + dx * t, a.y + dy * t), d = dist(q, p);
        if (d < best.d) best = {d, x: q.x, y: q.y, k, t: (i - 1 + t) / (points.length - 1), a: Math.atan2(dy, dx)};
      }
    });
    return best;
  }
  function bounds(items) {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const item of items) for (const part of dense(item)) for (const p of part) {
      x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y);
    }
    return {x0, y0, x1, y1, cx: (x0 + x1) / 2, cy: (y0 + y1) / 2, w: x1 - x0, h: y1 - y0};
  }
  function path(item) {
    const at = p => `${r1(p.x)} ${r1(p.y)}`;
    let d = 'M' + at(item.n[0]);
    for (const s of segs(item)) d += s.line ? ' L' + at(s.b) : ` C${at(s.p[1])} ${at(s.p[2])} ${at(s.b)}`;
    return d + (item.z ? ' Z' : '');
  }
  // Линия, у которой каждая точка сдвинута преобразованием f.
  const moved = (item, f) => ({...item, c: item.c && f(item.c), n: item.n.map(p => ({...f(p), i: p.i && f(p.i), o: p.o && f(p.o)}))});

  // ---- Симметрия: '' нет, x — слева и справа, y — сверху и снизу, xy — четыре части, r6 — шесть раз по кругу, d6 — по кругу с отражением
  function ops(mode) {
    const same = p => pt(p.x, p.y), x = p => pt(-p.x, p.y), y = p => pt(p.x, -p.y);
    if (!mode) return [same];
    if (mode === 'x') return [same, x];
    if (mode === 'y') return [same, y];
    if (mode === 'xy') return [same, x, y, p => pt(-p.x, -p.y)];
    const times = Number(mode.slice(1)), out = [];
    for (let k = 0; k < times; k++) {
      const cos = Math.cos(k * TAU / times), sin = Math.sin(k * TAU / times), spin = p => pt(p.x * cos - p.y * sin, p.x * sin + p.y * cos);
      out.push(spin);
      if (mode[0] === 'd') out.push(p => spin(x(p)));
    }
    return out;
  }
  const bulk = item => memo(item, 'bulk', () => {
    let length = 0, x = 0, y = 0;
    for (const part of dense(item)) for (let i = 1; i < part.length; i++) {
      const d = dist(part[i - 1], part[i]), m = between(part[i - 1], part[i], .5);
      length += d; x += m.x * d; y += m.y * d;
    }
    return {length, x: x / (length || 1), y: y / (length || 1)};
  });
  function alike(a, b) {      // одна и та же линия, как бы ни шли её узлы
    const p = bulk(a), q = bulk(b);
    if (Math.abs(p.length - q.length) > 2 + p.length * .01 || dist(p, q) > 2) return false;
    const on = (one, other) => dense(one).every(part => part.every((x, i) => (part.length > 2 && i % 4) || nearest(other, x).d < 2));
    return on(a, b) && on(b, a);
  }
  // Линия и её повторы по симметрии; повтор, который лёг на уже начерченное (круг в центре), не нужен.
  function copies(item) {
    return memo(item, 'copies', () => {
      const out = [item];
      ops(item.s).forEach((f, op) => {
        if (!op) return;
        const made = {...moved(item, f), op};
        if (!out.some(x => alike(x, made))) out.push(made);
      });
      return out;
    });
  }
  const everything = items => memo(items, 'all', () => items.flatMap(copies));
  // Оси симметрии: углы прямых через центр; у простого поворота — лучи, границы долей.
  function axes(mode) {
    if (!mode) return {lines: [], rays: []};
    if (mode === 'x') return {lines: [90], rays: []};
    if (mode === 'y') return {lines: [0], rays: []};
    if (mode === 'xy') return {lines: [0, 90], rays: []};
    const times = Number(mode.slice(1)), list = k => Array.from({length: times}, (_, i) => -90 + i * k / times);
    return mode[0] === 'd' ? {lines: list(180), rays: []} : {lines: [], rays: list(360)};
  }

  // ---- Фигуры: каждая возвращает список линий -----------------------------------------------------------------
  // Узлы дуги окружности: центр, радиус, начальный угол и размах со знаком.
  function arcNodes(c, r, from, sweep) {
    const parts = Math.max(1, Math.ceil(Math.abs(sweep) / (Math.PI / 2) - 1e-6)), step = sweep / parts, h = 4 / 3 * Math.tan(step / 4) * r, out = [];
    for (let k = 0; k <= parts; k++) {
      const a = from + step * k, p = polar(c, r, a), tx = -Math.sin(a) * h, ty = Math.cos(a) * h;
      out.push({...p, i: k ? pt(p.x - tx, p.y - ty) : null, o: k < parts ? pt(p.x + tx, p.y + ty) : null});
    }
    return out;
  }
  // Дуга через два конца, выгнутая на h в сторону нормали; почти плоская — отрезок.
  function bow(a, b, h) {
    const length = dist(a, b), nx = -(b.y - a.y) / (length || 1), ny = (b.x - a.x) / (length || 1);
    if (Math.abs(h) < 1) return [{...a, i: null, o: null}, {...b, i: null, o: null}];
    const r = (length * length / 4 + h * h) / (2 * h), m = between(a, b, .5), c = pt(m.x + nx * (h - r), m.y + ny * (h - r));
    const nodes = arcNodes(c, Math.abs(r), Math.atan2(a.y - c.y, a.x - c.x), -4 * Math.atan(2 * h / length));
    nodes[0] = {...nodes[0], x: a.x, y: a.y};
    nodes[nodes.length - 1] = {...nodes[nodes.length - 1], x: b.x, y: b.y};
    return nodes;
  }
  const closing = nodes => {      // последний узел совпал с первым: линия замыкается
    const last = nodes[nodes.length - 1];
    return [{...nodes[0], i: last.i}, ...nodes.slice(1, -1)];
  };
  const corner = p => ({x: p.x, y: p.y, i: null, o: null});
  const around = (c, r, a, n) => Array.from({length: n}, (_, k) => polar(c, r, a + k * TAU / n));
  const SHAPES = {
    ring: (c, r, a) => [fresh(closing(arcNodes(c, r, a, TAU)), {z: true, c})],
    rect: (c, w, h) => [fresh([[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([x, y]) => corner(pt(c.x + x * w, c.y + y * h))), {z: true, c})],
    gon: (c, r, a, o) => [fresh(around(c, r, a, o.sides).map(corner), {z: true, c})],
    star(c, r, a, o) {
      const n = o.tips, tips = around(c, r, a, n);
      if (!o.through || n < 5) {
        const deep = r * (n < 5 ? .36 : clamp(Math.cos(TAU / n) / Math.cos(Math.PI / n), .3, .58)), inner = around(c, deep, a + Math.PI / n, n);
        return [fresh(tips.flatMap((p, k) => [corner(p), corner(inner[k])]), {z: true, c})];
      }
      // Лучи продолжены насквозь: пентаграмма — одной линией, шестиконечная — двумя треугольниками.
      const jump = Math.floor((n - 1) / 2), out = [], seen = new Set(), g = ++lastId;
      for (let start = 0; start < n; start++) {
        if (seen.has(start)) continue;
        const ring = [];
        for (let k = start; !seen.has(k); k = (k + jump) % n) { seen.add(k); ring.push(corner(tips[k])); }
        out.push(fresh(ring, {z: true, c, g}));
      }
      return out;
    },
    moon(c, r, a) {
      const outer = arcNodes(c, r, a - 115 * DEG, 230 * DEG), one = outer[0], two = outer[outer.length - 1];
      const inner = bow(two, one, r * .7);
      return [fresh(closing(outer.slice(0, -1).concat([{...two, o: inner[0].o}], inner.slice(1))), {z: true, c})];
    },
    drop(c, r, a) {
      const at = (x, y) => polar(c, Math.hypot(x, y) * r, Math.atan2(y, x) + a + Math.PI / 2);
      const node = (p, i, o) => ({...at(...p), i: i && at(...i), o: o && at(...o)});
      return [fresh([node([0, -1], [-.1, -.55], [.1, -.55]), node([.6, .4], [.6, -.2], [.6, .731]), node([0, 1], [.331, 1], [-.331, 1]), node([-.6, .4], [-.6, .731], [-.6, -.2])], {z: true, c})];
    },
    spiral(c, r, a, o) {
      const full = o.turns * TAU, steps = o.turns * 8, d = full / steps, nodes = [];
      for (let k = 0; k <= steps; k++) {
        const q = k * d, w = a - full + q, rho = r * (.05 + .95 * q / full), slope = r * .95 / full;
        const p = polar(c, rho, w), tx = (slope * Math.cos(w) - rho * Math.sin(w)) * d / 3, ty = (slope * Math.sin(w) + rho * Math.cos(w)) * d / 3;
        nodes.push({...p, i: k ? pt(p.x - tx, p.y - ty) : null, o: k < steps ? pt(p.x + tx, p.y + ty) : null});
      }
      return [fresh(nodes, {c})];
    }
  };

  // ---- Линия от руки --------------------------------------------------------------------------------------------
  // Лишние точки дрожащей руки убираются: остаются только те, что держат форму линии.
  function simplify(pts, eps) {
    if (pts.length < 3) return pts.slice();
    const a = pts[0], b = pts[pts.length - 1], len = dist(a, b);
    let far = 0, at = 0;
    for (let i = 1; i < pts.length - 1; i++) {
      const d = len < 1 ? dist(pts[i], a) : Math.abs((b.x - a.x) * (a.y - pts[i].y) - (a.x - pts[i].x) * (b.y - a.y)) / len;
      if (d > far) { far = d; at = i; }
    }
    if (far <= eps) return [a, b];
    return simplify(pts.slice(0, at + 1), eps).slice(0, -1).concat(simplify(pts.slice(at), eps));
  }
  // Плавная линия через точки; резкий поворот остаётся углом.
  function smooth(pts, loop) {
    const n = pts.length, get = i => pts[(i + n) % n];
    const sharp = pts.map((p, i) => {
      if (!loop && (i === 0 || i === n - 1)) return true;
      const a = get(i - 1), b = get(i + 1), ax = p.x - a.x, ay = p.y - a.y, bx = b.x - p.x, by = b.y - p.y;
      return (ax * bx + ay * by) / ((Math.hypot(ax, ay) || 1) * (Math.hypot(bx, by) || 1)) < .45;
    });
    return pts.map((p, i) => {
      const end = side => !loop && (side < 0 ? i === 0 : i === n - 1);
      const arm = side => {
        if (end(side)) return null;
        const next = get(i + side);
        if (sharp[i] && sharp[(i + side + n) % n]) return null;      // между двумя углами — прямая
        if (sharp[i]) return pt(p.x + (next.x - p.x) / 3, p.y + (next.y - p.y) / 3);
        const a = get(i - 1), b = get(i + 1), len = dist(p, next) / (dist(a, p) + dist(p, b) || 1) * 2 / 3;
        return pt(p.x + side * (b.x - a.x) / 2 * len, p.y + side * (b.y - a.y) / 2 * len);
      };
      return {x: p.x, y: p.y, i: arm(-1), o: arm(1)};
    });
  }

  // ---- Чертёж из линий знака и обратно ---------------------------------------------------------------------------
  function read(strokes, shift) {
    const items = [];
    for (const d of strokes) {
      const parts = S.segments(d).filter(s => dist(pt(...s.p[0]), pt(...s.p[s.p.length - 1])) > .05 || !s.line);
      if (!parts.length) continue;
      const at = ([x, y]) => pt(x, y + shift), nodes = [corner(at(parts[0].p[0]))];
      for (const s of parts) {
        if (!s.line) nodes[nodes.length - 1].o = at(s.p[1]);
        nodes.push({...at(s.p[s.p.length - 1]), i: s.line ? null : at(s.p[2]), o: null});
      }
      const whole = nodes.length > 2 && dist(nodes[0], nodes[nodes.length - 1]) < .6;
      items.push(fresh(whole ? closing(nodes) : nodes, {z: whole}));
    }
    return rejoin(items);
  }
  // Повторы по симметрии снова связываются: иначе у открытого знака каждая половина правилась бы отдельно.
  function rejoin(items) {
    const modes = [], left = new Set(items), out = new Map();
    for (let n = 12; n >= 3; n--) modes.push('d' + n, 'r' + n);
    modes.push('xy', 'x', 'y');
    for (const mode of modes) for (const item of items) {
      if (!left.has(item)) continue;
      const own = {...item, s: mode}, all = copies(own);
      if (all.length < 2) continue;
      const twins = all.slice(1).map(copy => [...left].find(x => x !== item && alike(x, copy)));
      if (twins.some(x => !x) || new Set(twins).size !== twins.length) continue;
      twins.forEach(x => left.delete(x));
      left.delete(item); out.set(item, own);
    }
    return items.filter(x => out.has(x) || left.has(x)).map(x => out.get(x) || x);
  }

  // ---- Значки ----------------------------------------------------------------------------------------------------
  const ICONS = {
    select: '<path d="M6 3l12 10-5.5.8L9.6 19Z"/>', points: '<path d="M5 18C6 9 12 6 19 6"/><rect x="3" y="16" width="4" height="4"/><rect x="17" y="4" width="4" height="4"/><circle cx="10" cy="9" r="1.2"/>',
    pencil: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>', line: '<path d="M5 19 19 5"/><circle cx="4.5" cy="19.5" r="1.8"/><circle cx="19.5" cy="4.500" r="1.8"/>',
    poly: '<path d="M4 18 9 7l6 8 5-10"/><circle cx="4" cy="18" r="1.5"/><circle cx="9" cy="7" r="1.5"/><circle cx="15" cy="15" r="1.5"/><circle cx="20" cy="5" r="1.5"/>',
    arc: '<path d="M4 18A10 10 0 0 1 20 18"/><path d="m12 5.500 2.300 2.600L12 10.700 9.700 8.100Z"/>', ring: '<circle cx="12" cy="12" r="8.500"/>', rect: '<rect x="3.500" y="6" width="17" height="12"/>',
    gon: '<path d="M12 3.500 20.500 9.700 17.300 19.500H6.700L3.500 9.700Z"/>', star: '<path d="m12 3 2.700 5.900 6.300.8-4.700 4.300 1.300 6.300L12 17.200 6.400 20.300l1.300-6.300L3 9.700l6.300-.8Z"/>',
    moon: '<path d="M20 14.500A8.500 8.500 0 1 1 10.500 4 7 7 0 0 0 20 14.500Z"/>', spiral: '<path d="M12 12c0-1.500 2-1.500 2.500 0 .6 2-1.500 3.500-3.500 3-3-.8-3.600-4.300-1.800-6.500C11.500 5.700 16 6 18 9c2.200 3.500.5 8-3 10"/>',
    drop: '<path d="M12 3c1 4.500 6 7 6 12a6 6 0 0 1-12 0c0-5 5-7.500 6-12Z"/>', erase: '<path d="m8 20-4.500-4.500a1.500 1.500 0 0 1 0-2L13 4l7.500 7.500L12 20Z"/><path d="M8 9l7.500 7.500"/><path d="M8 20h13"/>',
    shut: '<path d="M6 6l12 12M18 6 6 18"/>',
    undo: '<path d="M4 9h10a6 6 0 0 1 0 12h-4"/><path d="M8 4 3.500 9 8 13.500"/>', redo: '<path d="M20 9H10a6 6 0 0 0 0 12h4"/><path d="m16 4 4.500 5L16 13.500"/>',
    none: '<circle cx="12" cy="12" r="8"/><path d="M6.500 17.500 17.500 6.500"/>', x: '<path d="M12 3v18" stroke-dasharray="2.500 2.500"/><path d="M8.500 7v10L3 12Z"/><path d="M15.500 7v10L21 12Z"/>',
    y: '<path d="M3 12h18" stroke-dasharray="2.500 2.500"/><path d="M7 8.500h10L12 3Z"/><path d="M7 15.500h10L12 21Z"/>', xy: '<path d="M12 3v18M3 12h18" stroke-dasharray="2.500 2.500"/><path d="M5 5h3v3H5ZM16 5h3v3h-3ZM5 16h3v3H5ZM16 16h3v3h-3Z"/>',
    round: '<path d="M12 12V4M12 12l7 4M12 12l-7 4" stroke-dasharray="2.500 2.500"/><circle cx="12" cy="4" r="1.800"/><circle cx="19" cy="16" r="1.800"/><circle cx="5" cy="16" r="1.800"/>'
  };
  const icon = name => `<svg class="sgn-ic" viewBox="0 0 24 24" aria-hidden="true" focusable="false">${ICONS[name]}</svg>`;

  const TOOLS = [
    ['select', 'Выбор', 'KeyV', 'V', 'Нажмите на линию и тяните её. Уголки рамки меняют размер, кружок поворачивает.'],
    ['points', 'Точки', 'KeyA', 'A', 'Выберите линию и тяните её точки. Ромбик посередине отрезка изгибает его.'],
    ['erase', 'Ластик', 'KeyE', 'E', 'Нажмите на линию или проведите по нескольким — они сотрутся.'],
    null,
    ['pencil', 'От руки', 'KeyP', 'P', 'Ведите по полю пальцем, пером или мышью: линия сама выпрямится и сгладится.'],
    ['line', 'Прямая', 'KeyL', 'L', 'Проведите отрезок или отметьте два его конца нажатиями. Углы и длина видны сразу.'],
    ['poly', 'Ломаная', 'KeyK', 'K', 'Ставьте точки одну за другой. Чтобы замкнуть фигуру, нажмите на первую точку; чтобы закончить — ещё раз на последнюю.'],
    ['arc', 'Дуга', 'KeyD', 'D', 'Проведите от конца до конца, потом тяните ромбик: дуга выгнется сильнее или слабее.'],
    null,
    ['ring', 'Круг', 'KeyC', 'C', 'Тяните от центра. Овал получится, если потом растянуть круг за сторону рамки («Выбор»).'],
    ['rect', 'Прямоугольник', 'KeyR', 'R', 'Тяните от центра к углу. Почти равные стороны сами станут квадратом.'],
    ['gon', 'Многоугольник', 'KeyG', 'G', 'Тяните от центра к вершине: куда тянете, туда вершина и смотрит.'],
    ['star', 'Звезда', 'KeyS', 'S', 'Тяните от центра к лучу: куда тянете, туда луч и смотрит.'],
    ['moon', 'Полумесяц', 'KeyM', 'M', 'Тяните от центра: выпуклая сторона смотрит туда, куда тянете.'],
    ['drop', 'Капля', 'KeyO', 'O', 'Тяните от центра к острию.'],
    ['spiral', 'Спираль', 'KeyI', 'I', 'Тяните от центра: там, где отпустите, спираль закончится.']
  ];
  const toolOf = id => TOOLS.find(t => t && t[0] === id);

  // ---- Окно --------------------------------------------------------------------------------------------------------
  let dlg = null, pad, ui = {}, opts = {}, job = null;
  const prefs = {tool: 'pencil', sym: 'x', times: 6, flip: true, snap: true, angles: false, grid: 'cells', sides: 6, tips: 5, through: false, turns: 2};
  try { Object.assign(prefs, JSON.parse(localStorage.getItem(PREFS)) || {}); } catch { /* обычные настройки */ }
  if (!toolOf(prefs.tool) || ['select', 'points', 'erase'].includes(prefs.tool)) prefs.tool = 'pencil';
  const keep = () => { try { localStorage.setItem(PREFS, JSON.stringify(prefs)); } catch { /* настройки просто не запомнятся */ } };

  let items = [], past = [], future = [], clean = null;
  let picked = new Set(), spot = null;      // выбранные линии; выбранная точка {id, k} или отрезок {id, seg}
  let act = null, chain = null, arc = null, hover = null, active = new Set();
  let unit = 1, reach = 10, free = false, strict = false, count = 6, sky = 0, drawn = 0;

  const mode = () => (prefs.sym === 'round' ? (prefs.flip ? 'd' : 'r') + prefs.times : prefs.sym);
  const view = () => (act && act.items) || items;
  const chosen = () => view().filter(x => picked.has(x.id));
  const say = text => { ui.note.textContent = text; };

  function commit(next) {
    if (everything(next).length > MAX) {
      say(`В знаке не больше ${MAX} линий вместе с повторами по симметрии. Уберите лишние или выберите симметрию попроще.`);
      return false;
    }
    past.push(items); future = []; items = next; say('');
    changed();
    return true;
  }
  function travel(from, to) {
    if (!from.length) return;
    to.push(items); items = from.pop();
    chain = arc = act = spot = null;
    changed();
  }
  function changed() {
    const ids = new Set(items.map(x => x.id));
    for (const set of [picked, active]) for (const id of [...set]) if (!ids.has(id)) set.delete(id);
    if (arc && !ids.has(arc.id)) arc = null;
    if (spot && !items.some(x => x.id === spot.id && (spot.seg === undefined ? spot.k < x.n.length : spot.seg < segs(x).length))) spot = null;
    controls(); paint(); later();
  }
  // Образец справа показывает начерченное: как знак сложится из звёзд.
  function later() { clearTimeout(sky); sky = setTimeout(sample, 70); }
  function sample() {
    let made = null;
    try {
      if (items.length && S.add({id: DRAFT, name: 'Свой знак', strokes: strokes(), hidden: true})) made = S.sketch(count, DRAFT);
    } catch { made = null; }
    ui.sky.innerHTML = made ? made.sky : '';
    ui.sign.innerHTML = made ? made.sign : '';
    ui.sample.dataset.empty = made ? '' : 'yes';
  }
  const strokes = () => everything(items).map(path);

  // ---- Прилипание ----------------------------------------------------------------------------------------------------
  // К чему прилипает точка: концы и углы, центры, середины, пересечения. Список считается один раз на чертёж.
  function targets(list) {
    return memo(list, 'targets', () => {
      const all = everything(list), out = [{x: 0, y: 0, w: 1.2, note: 'центр поля'}];
      for (const item of all) {
        item.n.forEach((p, k) => out.push({x: p.x, y: p.y, w: 1.25, id: item.id, note: item.z || (k && k < item.n.length - 1) ? 'точка линии' : 'конец линии'}));
        if (item.c) out.push({x: item.c.x, y: item.c.y, w: 1.1, id: item.id, note: 'центр фигуры'});
        for (const s of segs(item)) out.push({...along(s, .5), w: .85, id: item.id, note: 'середина'});
      }
      const boxes = all.map(x => bounds([x]));
      for (let i = 0; i < all.length; i++) for (let j = i + 1; j < all.length; j++) {
        const p = boxes[i], q = boxes[j];
        if (out.length > 1500 || p.x0 > q.x1 || q.x0 > p.x1 || p.y0 > q.y1 || q.y0 > p.y1) continue;
        for (const A of dense(all[i])) for (const B of dense(all[j])) for (let a = 1; a < A.length; a++) for (let b = 1; b < B.length; b++) {
          const x = cross(A[a - 1], A[a], B[b - 1], B[b]);
          if (x) out.push({...x, w: 1, id: all[i].id, with: all[j].id, note: 'пересечение'});
        }
      }
      return out;
    });
  }
  function cross(a, b, c, d) {
    const rx = b.x - a.x, ry = b.y - a.y, qx = d.x - c.x, qy = d.y - c.y, den = rx * qy - ry * qx;
    if (Math.abs(den) < 1e-9) return null;
    const t = ((c.x - a.x) * qy - (c.y - a.y) * qx) / den, u = ((c.x - a.x) * ry - (c.y - a.y) * rx) / den;
    return t < 0 || t > 1 || u < 0 || u > 1 ? null : pt(a.x + rx * t, a.y + ry * t);
  }
  // Лучи, которыми линии выходят из точки: угол каждого и длина, если это прямой отрезок.
  function raysAt(p, all) {
    const out = [], add = (a, length) => { if (!out.some(r => Math.abs(Math.sin((r.a - a) / 2)) < .012)) out.push({a, length}); };
    for (const item of all) for (const s of segs(item)) {
      const p1 = s.p.slice(1).find(q => dist(q, s.a) > .5) || s.b, p2 = s.p.slice(0, 3).reverse().find(q => dist(q, s.b) > .5) || s.a, length = s.line ? dist(s.a, s.b) : 0;
      if (dist(s.a, p) < 1.5) add(Math.atan2(p1.y - s.a.y, p1.x - s.a.x), length);
      if (dist(s.b, p) < 1.5) add(Math.atan2(p2.y - s.b.y, p2.x - s.b.x), length);
      if (s.line && dist(s.a, p) >= 1.5 && dist(s.b, p) >= 1.5 && Math.abs(dist(s.a, p) + dist(s.b, p) - length) < .02) {
        add(Math.atan2(s.b.y - s.a.y, s.b.x - s.a.x), 0); add(Math.atan2(s.a.y - s.b.y, s.a.x - s.b.x), 0);
      }
    }
    return out;
  }
  // from — точки, от которых тянется отрезок: углы к ним ровняются по 15° и по соседним линиям; skip — линия, которую двигают.
  function snap(p, {from = [], skip = 0, own = []} = {}) {
    const out = {x: clamp(p.x, -EDGE, EDGE), y: clamp(p.y, -EDGE, EDGE), note: '', guides: []};
    if (!prefs.snap || free) return out;
    const list = items, other = t => !skip || (t.id !== skip && t.with !== skip);
    let best = null;
    for (const t of targets(list).filter(other).concat(own)) {
      const q = dist(t, p) / t.w;
      if (q < reach && (!best || q < best.q)) best = {q, t};
    }
    if (best) return {x: best.t.x, y: best.t.y, note: best.t.note, guides: []};
    const all = everything(list).filter(x => x.id !== skip), limit = strict ? 7.6 : 3.4;

    for (const f of from) {
      const far = dist(f, p);
      if (far < reach * 1.2) continue;
      const a = Math.atan2(p.y - f.y, p.x - f.x), ways = [], rays = raysAt(f, all);
      for (let k = 0; k < 24; k++) ways.push({a: k * 15 * DEG, w: k % 3 ? .8 : 1.2});
      if (!strict) for (const r of rays) for (let k = 0; k < 4; k++) ways.push({a: r.a + k * Math.PI / 2, w: 1.1, note: k % 2 ? 'под прямым углом' : 'продолжение линии'});
      let way = null;
      for (const w of ways) {
        const off = Math.abs(Math.asin(clamp(Math.sin((a - w.a) / 2), -1, 1))) * 2 / DEG;
        if (off < limit * w.w && (!way || off < way.off)) way = {...w, off};
      }
      if (!way || (!strict && Math.sin(way.off * DEG) * far > reach * 1.4)) continue;
      const reachOut = far * Math.cos(way.off * DEG), along15 = r => polar(f, r, way.a), end = along15(HALF * 3);
      let r = reachOut, note = way.note || '', near = reach * .9;
      // На этом луче точка ещё ровняется по встречной линии, по длине соседнего отрезка и по оси.
      for (const item of all) for (const part of dense(item)) for (let i = 1; i < part.length; i++) {
        const x = cross(f, end, part[i - 1], part[i]);
        if (x && dist(x, f) > 4 && Math.abs(dist(x, f) - reachOut) < near) { r = dist(x, f); near = Math.abs(r - reachOut); note = 'на линии'; }
      }
      for (const ray of rays) if (ray.length && Math.abs(ray.length - reachOut) < Math.min(near, reach * .7)) { r = ray.length; near = Math.abs(r - reachOut); note = 'та же длина'; }
      for (const l of axes(mode()).lines) {
        const x = cross(f, end, polar(pt(0, 0), -HALF * 2, l * DEG), polar(pt(0, 0), HALF * 2, l * DEG));
        if (x && dist(x, f) > 4 && Math.abs(dist(x, f) - reachOut) < near) { r = dist(x, f); near = Math.abs(r - reachOut); note = 'на оси'; }
      }
      const q = along15(r);
      if (Math.abs(q.x) > EDGE + 1 || Math.abs(q.y) > EDGE + 1) continue;
      return {...q, note, guides: [[f, along15(r + 26 * unit)]]};
    }

    let on = null;
    for (const item of all) { const q = nearest(item, p); if (q.d < reach * .75 && (!on || q.d < on.d)) on = q; }
    if (on) return {x: on.x, y: on.y, note: 'на линии', guides: []};

    const marks = axes(mode());
    for (const a of marks.lines.filter(l => l % 90).concat(marks.rays)) {
      const r = p.x * Math.cos(a * DEG) + p.y * Math.sin(a * DEG), q = polar(pt(0, 0), r, a * DEG);
      if (dist(q, p) < reach * .7 && (r > 0 || marks.lines.length)) return {...q, note: 'на оси', guides: []};
    }
    const lined = {};
    for (const key of ['x', 'y']) {
      const straight = key === 'x' ? 90 : 0;
      if (marks.lines.some(l => Math.abs(l % 180) === straight) && Math.abs(p[key]) < reach * .8) { out[key] = 0; lined[key] = true; out.note = 'на оси'; continue; }
      let near = null;
      for (const t of targets(list)) if (other(t) && t.w > 1 && Math.abs(t[key] - p[key]) < reach * .5 && (!near || Math.abs(t[key] - p[key]) < Math.abs(near[key] - p[key]) - .01)) near = t;
      if (near) { out[key] = near[key]; lined[key] = near; }
    }
    if (prefs.grid === 'cells') {
      for (const key of ['x', 'y']) { const g = Math.round(p[key] / CELL) * CELL; if (!lined[key] && Math.abs(g - p[key]) < reach * .6) out[key] = g; }
    } else if (prefs.grid === 'rings' && !lined.x && !lined.y) {
      const r = Math.hypot(p.x, p.y), a = Math.atan2(p.y, p.x), ring = Math.round(r / CELL / 2) * CELL * 2, way = Math.round(a / DEG / 15) * 15 * DEG;
      const q = polar(pt(0, 0), Math.abs(ring - r) < reach * .6 ? ring : r, Math.abs(way - a) * r < reach * .6 ? way : a);
      out.x = q.x; out.y = q.y;
    }
    for (const key of ['x', 'y']) if (lined[key] && lined[key] !== true) out.guides.push([lined[key], pt(out.x, out.y)]);
    return out;
  }

  // ---- Что под указателем -----------------------------------------------------------------------------------------------
  function hit(p) {
    let best = null;
    for (const item of everything(items)) { const q = nearest(item, p); if (q.d < reach * 1.2 && (!best || q.d < best.d - .01)) best = {d: q.d, item}; }
    return best && best.item;
  }
  // Вид указателя: сами линии мыши не видят (см. .sgn-pad * в стилях), поэтому место под ним узнаём по чертежу.
  function pointer(p) {
    if (prefs.tool === 'select') {
      const f = frame(), grip = f && f.grips.find(g => dist(p, g) < reach * 1.2);
      if (f && dist(p, f.knob) < reach * 1.4) return 'grab';
      if (grip) return !grip.sx ? 'ns-resize' : !grip.sy ? 'ew-resize' : grip.sx === grip.sy ? 'nwse-resize' : 'nesw-resize';
      const copy = hit(p);
      return copy ? (picked.has(copy.id) ? 'move' : 'pointer') : f && p.x > f.box[0] && p.x < f.box[2] && p.y > f.box[1] && p.y < f.box[3] ? 'move' : '';
    }
    if (prefs.tool === 'points' && chosen().some(x => x.n.some(q => dist(q, p) < reach * 1.2) || segs(x).some(s => dist(along(s, .5), p) < reach * 1.2))) return 'grab';
    return hit(p) ? 'pointer' : '';
  }
  const family = id => { const g = items.find(x => x.id === id).g; return items.filter(x => x.id === id || (g && x.g === g)).map(x => x.id); };
  // Нажали на повтор — он и становится тем, который двигают; остальные следуют за ним.
  function lead(copy) {
    const ids = family(copy.id);
    if (copy.op) {
      const same = items === clean;
      items = items.map(x => (ids.includes(x.id) ? moved(x, ops(x.s)[copy.op] || (p => p)) : x));
      if (same) clean = items;      // на вид ничего не изменилось
    }
    return ids;
  }
  function frame() {
    const list = chosen();
    if (!list.length) return null;
    const b = bounds(list), gap = 9 * unit, x0 = b.x0 - gap, y0 = b.y0 - gap, x1 = b.x1 + gap, y1 = b.y1 + gap;
    const above = y0 - 26 * unit > -HALF + 8 * unit;
    return {...b, box: [x0, y0, x1, y1], knob: pt(b.cx, above ? y0 - 26 * unit : y1 + 26 * unit), root: pt(b.cx, above ? y0 : y1), grips: [
      {x: x0, y: y0, sx: -1, sy: -1}, {x: x1, y: y0, sx: 1, sy: -1}, {x: x1, y: y1, sx: 1, sy: 1}, {x: x0, y: y1, sx: -1, sy: 1},
      ...(b.h > 4 ? [{x: b.cx, y: y0, sx: 0, sy: -1}, {x: b.cx, y: y1, sx: 0, sy: 1}] : []), ...(b.w > 4 ? [{x: x0, y: b.cy, sx: -1, sy: 0}, {x: x1, y: b.cy, sx: 1, sy: 0}] : [])
    ]};
  }

  // ---- Действия указателя: каждое знает, что делать при движении и когда отпустили ------------------------------------------
  const replace = (list, ids, f) => list.map(x => (ids.has(x.id) ? f(x) : x));

  function press(p) {
    say('');
    if (prefs.tool === 'select') return pressSelect(p);
    if (prefs.tool === 'points') return pressPoints(p);
    if (prefs.tool === 'erase') return pressErase(p);
    if (prefs.tool === 'pencil') return pressPencil(p);
    if (prefs.tool === 'line' || prefs.tool === 'poly') return pressChain(p);
    if (prefs.tool === 'arc') return pressArc(p);
    return pressShape(p);
  }

  function pressPencil(p) {
    const raw = [p];
    return {
      live: () => raw,
      move(q) { if (dist(q, raw[raw.length - 1]) >= 2) raw.push(q); },
      up() {
        let length = 0;
        for (let i = 1; i < raw.length; i++) length += dist(raw[i], raw[i - 1]);
        if (length < 20) return;
        const loop = raw.length > 6 && dist(raw[0], raw[raw.length - 1]) < reach * 1.6 && length > 90;
        let pts, item, eps = 5;
        do {
          pts = simplify(raw, eps).map(q => pt(clamp(q.x, -EDGE, EDGE), clamp(q.y, -EDGE, EDGE)));
          const tie = q => { const s = snap(q); return s.note && s.note !== 'центр поля' ? pt(s.x, s.y) : q; };
          if (loop && pts.length > 3) { pts.pop(); item = fresh(smooth(pts, true), {z: true}); }
          else { pts[0] = tie(pts[0]); pts[pts.length - 1] = tie(pts[pts.length - 1]); item = fresh(smooth(pts, false)); }
          eps *= 1.5;
        } while (path(item).length > 2800);
        // Линия вдоль оси зеркала ложится точно на ось — иначе рядом встанет её двойник.
        for (const l of axes(mode()).lines) {
          const nx = -Math.sin(l * DEG), ny = Math.cos(l * DEG);
          if (pts.every(q => Math.abs(q.x * nx + q.y * ny) < 9)) item = moved(item, q => { const off = q.x * nx + q.y * ny; return pt(q.x - nx * off, q.y - ny * off); });
        }
        add([item]);
      }
    };
  }
  function add(made) {
    made = made.map(x => ({...x, s: mode()}));
    if (!commit(items.concat(made))) return false;
    active = new Set(made.map(x => x.id));
    paint();
    return made;
  }

  // Прямая и ломаная: точки ставят нажатиями, а первый отрезок можно и протянуть.
  function pressChain(p) {
    const limit = prefs.tool === 'line' ? 2 : 200;
    if (!chain) { const s = snap(p); chain = {pts: [pt(s.x, s.y)], at: s, limit}; } else chain.at = chainAt(p);
    const started = chain.pts.length;
    controls();
    return {
      move(q) { if (chain) chain.at = chainAt(q); },
      up() {
        if (!chain) return;
        const last = chain.pts[chain.pts.length - 1], first = chain.pts[0], at = pt(chain.at.x, chain.at.y);
        if (dist(at, last) < 3) { if (started > 1) finishChain(); return; }      // нажали на последнюю точку ещё раз
        if (chain.pts.length > 2 && dist(at, first) < 3) return finishChain(true);
        chain.pts.push(at);
        if (chain.pts.length >= chain.limit) finishChain(); else paint();
      }
    };
  }
  const chainAt = p => {
    const pts = chain.pts, last = pts[pts.length - 1];
    const own = pts.slice(0, -1).map((q, i) => ({x: q.x, y: q.y, w: 1.25, note: i ? '' : pts.length > 2 ? 'замкнуть' : ''}));
    if (dist(p, last) < reach * .8) return {x: last.x, y: last.y, note: pts.length > 1 ? 'закончить' : '', guides: []};
    return snap(p, {from: [last], own});
  };
  function finishChain(loop) {
    const pts = chain ? chain.pts : [];
    chain = null;
    if (pts.length > 1) add([fresh(pts.map(corner), {z: !!loop})]);
    controls(); paint();
  }

  function pressArc(p) {
    const live = arc && items.find(x => x.id === arc.id);
    if (live && dist(p, arc.top) < reach * 1.5) {
      const {a, b} = arc, length = dist(a, b), nx = -(b.y - a.y) / length, ny = (b.x - a.x) / length, m = between(a, b, .5);
      return {
        items,
        move(q) {
          let h = (q.x - m.x) * nx + (q.y - m.y) * ny, sweep = 4 * Math.atan(2 * h / length) / DEG;
          if (prefs.snap && !free) { const even = Math.round(sweep / 15) * 15; if (strict || Math.abs(even - sweep) < 4) { sweep = even; h = length / 2 * Math.tan(sweep * DEG / 4); } }
          if (Math.abs(sweep) > 330) return;
          this.items = replace(items, new Set([arc.id]), x => ({...x, n: bow(a, b, h)}));
          arc.top = pt(m.x + nx * h, m.y + ny * h); arc.sweep = Math.abs(sweep);
        },
        up: function () { if (this.items !== items) commit(this.items); }
      };
    }
    arc = null;
    const start = snap(p), a = pt(start.x, start.y);
    let at = start;
    return {
      draw: () => line(a, at),
      move(q) { at = snap(q, {from: [a]}); },
      up() {
        const b = pt(at.x, at.y), length = dist(a, b);
        if (length < 10) return;
        // выгибается наружу — от центра знака, а через центр — вверх
        const m = between(a, b, .5), nx = -(b.y - a.y) / length, ny = (b.x - a.x) / length, out = m.x * nx + m.y * ny || -ny, h = length * Math.tan(30 * DEG) / 2 * (out < 0 ? -1 : 1);
        const made = add([fresh(bow(a, b, h))]);
        if (made) { arc = {id: made[0].id, a, b, top: pt(m.x + nx * h, m.y + ny * h), sweep: 120}; paint(); }
      }
    };
  }

  function pressShape(p) {
    const s = snap(p), c = pt(s.x, s.y), tool = prefs.tool;
    let at = null, made = [];
    // Многоугольник и звезда с центром на оси встают ровно по ней: иначе поверх них ляжет отражение, чуть повёрнутое.
    const on = tool === 'gon' || tool === 'star' ? axes(mode()).lines.find(l => Math.abs(c.y * Math.cos(l * DEG) - c.x * Math.sin(l * DEG)) < .5) : undefined;
    const upright = a => { const step = Math.PI / (tool === 'gon' ? prefs.sides : prefs.tips), l = on * DEG; return on === undefined || free ? a : l + Math.round((a - l) / step) * step; };
    const build = q => {
      at = q;
      const r = dist(q, c), a = Math.atan2(q.y - c.y, q.x - c.x);
      if (tool === 'rect') {
        let w = Math.max(4, Math.abs(q.x - c.x)), h = Math.max(4, Math.abs(q.y - c.y));
        if (strict || (prefs.snap && !free && !q.note && Math.abs(w - h) < reach * .8)) w = h = Math.max(w, h);
        at.size = w === h ? `квадрат ${cells(w * 2)}` : `${cells(w * 2)} × ${cells(h * 2)}`;
        made = SHAPES.rect(c, w, h);
      } else { at.size = `радиус ${cells(r)}`; made = SHAPES[tool](c, r, upright(a), prefs); }
    };
    return {
      draw: () => (at ? made.map(x => ghost({...x, s: mode()})).join('') + label(at, [at.size, at.note].filter(Boolean).join(', ')) + guides(at) + dot(c) : dot(c)),
      angles: () => made,
      move(q) { if (at || dist(q, c) > reach * .6) build(snap(q, {from: [c]})); },
      up() {
        if (!at || dist(at, c) < 6) build({x: c.x + (tool === 'rect' ? 80 : 0), y: c.y - 80, note: '-'});      // просто нажали — фигура обычного размера
        add(made);
      }
    };
  }

  function pressErase(p) {
    let left = items;
    const wipe = q => { const copy = hitIn(left, q); if (copy) { const g = left.find(x => x.id === copy.id).g; left = left.filter(x => x.id !== copy.id && !(g && x.g === g)); } };
    wipe(p);
    return {items: left, move(q) { wipe(q); this.items = left; }, up() { if (left !== items) commit(left); }};
  }
  const hitIn = (list, p) => { let best = null; for (const x of everything(list)) { const d = nearest(x, p).d; if (d < reach && (!best || d < best.d)) best = {d, x}; } return best && best.x; };

  function pressSelect(p) {
    const f = frame();
    if (f) {
      if (dist(p, f.knob) < reach * 1.4) return spin(p, f);
      const grip = f.grips.find(g => dist(p, g) < reach * 1.2);
      if (grip) return stretch(p, f, grip);
    }
    const copy = hit(p);
    if (!copy && f && p.x > f.box[0] && p.x < f.box[2] && p.y > f.box[1] && p.y < f.box[3] && !strict) return drag(p, true);
    if (!copy) return lasso(p);
    const ids = lead(copy);
    if (strict) { const off = picked.has(copy.id); ids.forEach(id => (off ? picked.delete(id) : picked.add(id))); }
    else if (!picked.has(copy.id)) picked = new Set(ids);
    active = new Set(); controls();
    return drag(p);
  }
  function lasso(p) {
    let at = p;
    const before = strict ? new Set(picked) : new Set();
    picked = new Set(before); controls();
    return {
      draw: () => `<rect class="sgn-lasso" x="${Math.min(p.x, at.x)}" y="${Math.min(p.y, at.y)}" width="${Math.abs(at.x - p.x)}" height="${Math.abs(at.y - p.y)}"/>`,
      move(q) {
        at = q;
        const inside = r => r.x > Math.min(p.x, q.x) && r.x < Math.max(p.x, q.x) && r.y > Math.min(p.y, q.y) && r.y < Math.max(p.y, q.y);
        picked = new Set(before);
        for (const x of items) if (dense(x).flat().some(inside)) family(x.id).forEach(id => picked.add(id));
      },
      up() { controls(); }
    };
  }
  function drag(p, empty) {      // empty — взялись за пустое место внутри рамки: без движения это снимает выбор
    const base = items, ids = new Set(picked), mine = base.filter(x => ids.has(x.id)), keys = mine.flatMap(x => x.n.concat(x.c ? [x.c] : [])).slice(0, 80);
    let shown = null, going = false;
    if (mine.length) { const b = bounds(mine); keys.push(pt(b.cx, b.cy)); }
    return {
      items: base, draw: () => (shown ? guides(shown) : ''),
      move(q) {
        if (!going && dist(p, q) < reach * .4) return;
        going = true;
        let dx = q.x - p.x, dy = q.y - p.y;
        shown = {guides: []};
        if (prefs.snap && !free) {
          const still = targets(base).filter(t => !ids.has(t.id) && !ids.has(t.with));
          let best = null;
          const by = {x: null, y: null};
          for (const k of keys) for (const t of still) {
            const ox = t.x - k.x - dx, oy = t.y - k.y - dy, d = Math.hypot(ox, oy);
            if (d < reach * .9 && (!best || d < best.d)) best = {d, ox, oy};
            if (t.w > 1 && Math.abs(ox) < reach * .45 && (!by.x || Math.abs(ox) < Math.abs(by.x.o) - .01)) by.x = {o: ox, k, t};
            if (t.w > 1 && Math.abs(oy) < reach * .45 && (!by.y || Math.abs(oy) < Math.abs(by.y.o) - .01)) by.y = {o: oy, k, t};
          }
          if (best) { dx += best.ox; dy += best.oy; }
          else {
            if (by.x) dx += by.x.o;
            if (by.y) dy += by.y.o;
            for (const line of [by.x, by.y]) if (line) shown.guides.push([line.t, pt(line.k.x + dx, line.k.y + dy)]);
            const k = keys[keys.length - 1];
            if (prefs.grid === 'cells' && k) for (const [key, has] of [['x', by.x], ['y', by.y]]) {
              const to = k[key] + (key === 'x' ? dx : dy), off = Math.round(to / CELL) * CELL - to;
              if (!has && Math.abs(off) < reach * .45) { if (key === 'x') dx += off; else dy += off; }
            }
          }
        }
        this.items = replace(base, ids, x => moved(x, r => pt(r.x + dx, r.y + dy)));
      },
      up: function () { if (this.items !== base) commit(this.items); else if (empty) picked = new Set(); }
    };
  }
  function spin(p, f) {
    const base = items, ids = new Set(picked), c = pt(f.cx, f.cy), a0 = Math.atan2(p.y - c.y, p.x - c.x);
    let by = 0, at = p;
    return {
      items: base, draw: () => `<line class="sgn-guide" x1="${c.x}" y1="${c.y}" x2="${at.x}" y2="${at.y}"/>` + dot(c) + label(at, `${by > 0 ? '+' : by < 0 ? '−' : ''}${Math.abs(Math.round(by))}°`),
      move(q) {
        at = q; by = turn(Math.atan2(q.y - c.y, q.x - c.x) - a0) / DEG;
        if (by > 180) by -= 360;
        if (prefs.snap && !free) { const even = Math.round(by / 15) * 15; if (strict || Math.abs(even - by) < 3.5) by = even; }
        this.items = replace(base, ids, x => moved(x, rotation(c, by * DEG)));
      },
      up: function () { if (by) commit(this.items); }
    };
  }
  const rotation = (c, a) => { const cos = Math.cos(a), sin = Math.sin(a); return r => pt(c.x + (r.x - c.x) * cos - (r.y - c.y) * sin, c.y + (r.x - c.x) * sin + (r.y - c.y) * cos); };
  function stretch(p, f, grip) {
    const base = items, ids = new Set(picked), o = pt(grip.sx < 0 ? f.x1 : grip.sx > 0 ? f.x0 : f.cx, grip.sy < 0 ? f.y1 : grip.sy > 0 ? f.y0 : f.cy);
    let kx = 1, ky = 1, at = p;
    return {
      items: base, draw: () => label(at, kx === ky ? `${Math.round(kx * 100)}%` : `${cells(f.w * kx)} × ${cells(f.h * ky)}`),
      move(q) {
        at = q;
        const dx = (q.x - p.x) * grip.sx, dy = (q.y - p.y) * grip.sy;
        if (grip.sx && grip.sy) { const size = Math.hypot(f.w, f.h) || 1; kx = ky = Math.max(.08, 1 + (dx * f.w + dy * f.h) / (size * size)); }
        else if (grip.sx) kx = Math.max(.08, 1 + dx / (f.w || 1));
        else ky = Math.max(.08, 1 + dy / (f.h || 1));
        this.items = replace(base, ids, x => moved(x, r => pt(o.x + (r.x - o.x) * kx, o.y + (r.y - o.y) * ky)));
      },
      up: function () { if (kx !== 1 || ky !== 1) commit(this.items); }
    };
  }

  // Точки линии: тянуть узел или изгибать отрезок за середину.
  function pressPoints(p) {
    const item = picked.size === 1 || chosen().length ? items.find(x => picked.has(x.id)) : null;
    if (item) {
      const own = items.filter(x => picked.has(x.id));
      let best = null;
      for (const x of own) x.n.forEach((q, k) => { const d = dist(q, p); if (d < reach * 1.2 && (!best || d < best.d)) best = {d, x, k}; });
      if (best) { spot = {id: best.x.id, k: best.k}; controls(); return dragNode(best.x, best.k); }
      for (const x of own) for (const s of segs(x)) { const d = dist(along(s, .5), p); if (d < reach * 1.2 && (!best || d < best.d)) best = {d, x, s}; }
      if (best) { spot = {id: best.x.id, seg: best.s.k}; controls(); return bend(best.x, best.s); }
    }
    const copy = hit(p);
    spot = null;
    picked = new Set(copy ? lead(copy) : []);
    active = new Set(); controls();
    return {move() {}, up() {}};
  }
  function dragNode(item, k) {
    const base = items, n = item.n, count = n.length, at0 = n[k];
    const from = [item.z || k > 0 ? n[(k - 1 + count) % count] : null, item.z || k < count - 1 ? n[(k + 1) % count] : null].filter(Boolean);
    const end = !item.z && count > 2 && (k === 0 || k === count - 1) ? n[k ? 0 : count - 1] : null;
    let shown = null;
    return {
      items: base, draw: () => (shown ? guides(shown) + label(shown, shown.note) : ''), angles: () => [],
      move(q) {
        shown = snap(q, {from, skip: item.id, own: end ? [{x: end.x, y: end.y, w: 1.25, note: 'замкнуть'}] : []});
        const dx = shown.x - at0.x, dy = shown.y - at0.y, shift = r => r && pt(r.x + dx, r.y + dy);
        this.items = replace(base, new Set([item.id]), x => ({...x, n: x.n.map((r, j) => (j === k ? {x: shown.x, y: shown.y, i: shift(r.i), o: shift(r.o)} : r))}));
      },
      up: function () {
        if (this.items === base) return;
        if (end && dist(shown, end) < .5) {
          spot = null;
          this.items = replace(this.items, new Set([item.id]), x => ({...x, z: true, n: closing(x.n)}));
        }
        commit(this.items);
      }
    };
  }
  function bend(item, s) {
    const base = items, m = along(s, .5), [a, b] = [s.a, s.b], one = s.line ? between(a, b, 1 / 3) : s.p[1], two = s.line ? between(a, b, 2 / 3) : s.p[2];
    let flat = false, at = m;
    return {
      items: base, draw: () => (flat ? label(at, 'прямая') : ''),
      move(q) {
        at = q;
        const dx = (q.x - m.x) * 4 / 3, dy = (q.y - m.y) * 4 / 3, length = dist(a, b) || 1;
        flat = prefs.snap && !free && Math.abs((b.x - a.x) * (a.y - q.y) - (a.x - q.x) * (b.y - a.y)) / length < reach * .5;
        const o = flat ? null : pt(one.x + dx, one.y + dy), i = flat ? null : pt(two.x + dx, two.y + dy), next = (s.k + 1) % item.n.length;
        this.items = replace(base, new Set([item.id]), x => ({...x, n: x.n.map((r, j) => ({...r, o: j === s.k ? o : r.o, i: j === next ? i : r.i}))}));
      },
      up: function () { if (this.items !== base) commit(this.items); }
    };
  }

  // ---- Кнопки над полем: что можно сделать с выбранным ------------------------------------------------------------------------
  const DO = {
    copy() {
      const groups = new Map(), shift = p => pt(p.x + CELL, p.y + CELL);
      const made = chosen().map(x => ({...moved(x, shift), id: ++lastId, g: x.g && (groups.get(x.g) || groups.set(x.g, ++lastId).get(x.g))}));
      if (commit(items.concat(made))) { picked = new Set(made.map(x => x.id)); controls(); paint(); }
    },
    flipX() { const b = bounds(chosen()); commit(replace(items, picked, x => moved(x, p => pt(2 * b.cx - p.x, p.y)))); },
    flipY() { const b = bounds(chosen()); commit(replace(items, picked, x => moved(x, p => pt(p.x, 2 * b.cy - p.y)))); },
    turn() { const b = bounds(chosen()); commit(replace(items, picked, x => moved(x, rotation(pt(b.cx, b.cy), 15 * DEG)))); },
    centre() { const b = bounds(chosen()); commit(replace(items, picked, x => moved(x, p => pt(p.x - b.cx, p.y - b.cy)))); },
    drop() { commit(items.filter(x => !picked.has(x.id))); },
    split() {
      commit(replace(items, new Set([spot.id]), x => {
        const s = segs(x)[spot.seg], n = x.n.slice(), m = along(s, .5);
        if (s.line) n.splice(s.k + 1, 0, corner(m));
        else {
          const [a, b, c, d] = s.p, ab = between(a, b, .5), bc = between(b, c, .5), cd = between(c, d, .5), l = between(ab, bc, .5), r = between(bc, cd, .5), next = (s.k + 1) % x.n.length;
          n[s.k] = {...n[s.k], o: ab}; n[next] = {...n[next], i: cd}; n.splice(s.k + 1, 0, {...m, i: l, o: r});
        }
        return {...x, n};
      }));
    },
    straight() { commit(replace(items, new Set([spot.id]), x => ({...x, n: x.n.map((p, j) => ({...p, o: j === spot.seg ? null : p.o, i: j === (spot.seg + 1) % x.n.length ? null : p.i}))}))); },
    remove() {
      commit(items.flatMap(x => {
        if (x.id !== spot.id) return [x];
        const n = x.n.filter((_, j) => j !== spot.k);
        if (n.length < 2) return [];
        if (!x.z) { n[0] = {...n[0], i: null}; n[n.length - 1] = {...n[n.length - 1], o: null}; }
        return [{...x, n, z: x.z && n.length > 2}];
      }));
    },
    soft() {
      commit(replace(items, new Set([spot.id]), x => {
        const size = x.n.length, p = x.n[spot.k], a = x.n[(spot.k - 1 + size) % size], b = x.n[(spot.k + 1) % size], way = dist(a, b) || 1, tx = (b.x - a.x) / way, ty = (b.y - a.y) / way;
        const i = dist(a, p) * .36, o = dist(p, b) * .36;
        return {...x, n: x.n.map((q, j) => (j === spot.k ? {...q, i: pt(p.x - tx * i, p.y - ty * i), o: pt(p.x + tx * o, p.y + ty * o)} : q))};
      }));
    },
    sharp() { commit(replace(items, new Set([spot.id]), x => ({...x, n: x.n.map((q, j) => (j === spot.k ? corner(q) : q))}))); },
    done() { finishChain(); },
    base() { take(opts.base); },
    svg() { Svg().pick(insert); }
  };
  const Svg = () => window.RitualSignSvg;      // разбор файлов SVG (ritual-sign-svg.js)
  // Рисунок из файла или скопированный в графической программе ложится в чертёж выбранным: его сразу можно двигать и растягивать.
  async function insert(files) {
    const notes = [];
    for (const file of files) {
      try {
        const made = typeof file === 'string' ? Svg().read(file) : await Svg().load(file), list = read(made.strokes, 0);
        if (!commit(items.concat(list))) return;
        setTool('select'); picked = new Set(list.map(x => x.id)); controls(); paint();
        if (made.note) notes.push(made.note);
      } catch (error) { notes.push(error.message); }
    }
    say(notes.join(' '));
  }
  function take(base) {
    const made = read(S.lines(base.id), S.list.some(s => s.id === base.id && s.drawn) ? 0 : 2);
    if (commit(items.concat(made))) { active = new Set(); if (!ui.name.value && !opts.name) ui.name.placeholder = base.name; }
  }

  // ---- Рисунок поля -----------------------------------------------------------------------------------------------------------
  const line = (a, b, cls = 'sgn-live') => `<line class="${cls}" x1="${r1(a.x)}" y1="${r1(a.y)}" x2="${r1(b.x)}" y2="${r1(b.y)}"/>` + (cls === 'sgn-live' ? guides(b) + measure(a, b) : '');
  const ghost = item => copies(item).map((x, k) => `<path class="${k ? 'sgn-twin' : 'sgn-live'}" d="${path(x)}"/>`).join('');
  const dot = p => `<circle class="sgn-dot" cx="${r1(p.x)}" cy="${r1(p.y)}" r="${r1(3.5 * unit)}"/>`;
  const guides = at => (at.guides || []).map(([a, b]) => `<line class="sgn-guide" x1="${r1(a.x)}" y1="${r1(a.y)}" x2="${r1(b.x)}" y2="${r1(b.y)}"/>`).join('')
    + (at.note && at.note !== '-' ? `<circle class="sgn-lock" cx="${r1(at.x)}" cy="${r1(at.y)}" r="${r1(7 * unit)}"/>` : '');
  function label(at, text) {
    if (!text || text === '-') return '';
    const size = 14.5 * unit, left = at.x > HALF - 150 * unit, y = at.y < -HALF + 40 * unit ? at.y + 26 * unit : at.y - 14 * unit;
    return `<text class="sgn-text" font-size="${r1(size)}" x="${r1(at.x + (left ? -12 : 12) * unit)}" y="${r1(y)}"${left ? ' text-anchor="end"' : ''}>${esc(text)}</text>`;
  }
  // Угол между двумя лучами: дужка (прямой — квадратик) и градусы. Подписи не налезают друг на друга: второй на том же месте нет.
  let labels = [];
  function wedge(p, a0, a1, quiet) {
    let d = turn(a1 - a0);
    if (d > Math.PI) { a0 = a1; d = TAU - d; }
    const deg = d / DEG;
    if (deg < 4 || deg > 179) return '';
    const r = (deg < 35 ? 26 : 17) * unit, a = polar(p, r, a0), b = polar(p, r, a0 + d), far = polar(p, r + 15 * unit, a0 + d / 2), right = Math.abs(deg - 90) < .6;
    const m = polar(p, r * .72 * Math.SQRT2, a0 + d / 2), s = polar(p, r * .72, a0), e = polar(p, r * .72, a0 + d);
    if (labels.some(q => Math.abs(q.x - far.x) < 30 * unit && Math.abs(q.y - far.y) < 14 * unit)) quiet = true; else labels.push(far);
    return (right ? `<path class="sgn-angle" d="M${r1(s.x)} ${r1(s.y)} L${r1(m.x)} ${r1(m.y)} L${r1(e.x)} ${r1(e.y)}"/>` : `<path class="sgn-angle" d="M${r1(a.x)} ${r1(a.y)} A${r1(r)} ${r1(r)} 0 0 1 ${r1(b.x)} ${r1(b.y)}"/>`)
      + (quiet ? '' : `<text class="sgn-deg" font-size="${r1(13.5 * unit)}" x="${r1(far.x)}" y="${r1(far.y + 4.6 * unit)}" text-anchor="middle">${Math.round(deg)}°</text>`);
  }
  // Все углы при точке: между соседними лучами.
  function corners(p, all) {
    const rays = raysAt(p, all).map(r => turn(r.a)).sort((a, b) => a - b);
    if (rays.length < 2 || rays.length > 8) return [];
    if (rays.length === 2) return [[rays[0], rays[1]]];
    const gaps = rays.map((a, k) => [a, rays[(k + 1) % rays.length]]).filter(([a, b]) => turn(b - a) < Math.PI - .02);
    // Крест из двух прямых: напротив — такие же углы, хватит двух подписей, а у прямого креста одной.
    const wide = ([a, b]) => turn(b - a);
    if (gaps.length === 4 && Math.abs(wide(gaps[0]) - wide(gaps[2])) < .02 && Math.abs(wide(gaps[1]) - wide(gaps[3])) < .02) return gaps.slice(0, Math.abs(wide(gaps[0]) - Math.PI / 2) < .02 ? 1 : 2);
    return gaps;
  }
  function angles(list, all) {
    const seen = [], tally = {};
    let h = '', total = 0;
    for (const x of list) if (x.n.length > 6) total += x.n.length;
    for (const x of list) for (const p of x.n) {
      if (seen.some(q => dist(p, q) < 1.5)) continue;
      seen.push(p);
      for (const [a, b] of corners(p, all)) {
        const deg = Math.round(Math.min(turn(b - a), TAU - turn(b - a)) / DEG);
        tally[deg] = (tally[deg] || 0) + 1;
        if (total && tally[deg] > 2) continue;      // у многолучевой фигуры одинаковые углы подписаны дважды, не двенадцать раз
        h += wedge(p, a, b);
      }
    }
    return h;
  }
  // Строящийся отрезок: длина, наклон и углы к соседним линиям.
  function measure(a, b) {
    const length = dist(a, b);
    if (length < 12 * unit) return '';
    const all = everything(view()).concat(chain && chain.pts.length > 1 ? [{n: chain.pts.map(corner), z: false}] : []), way = Math.atan2(b.y - a.y, b.x - a.x);
    const beside = (p, dir) => {
      const rays = raysAt(p, all).map(r => r.a).filter(r => Math.abs(Math.sin((r - dir) / 2)) > .02).sort((x, y) => turn(x - dir) - turn(y - dir));
      if (!rays.length) return '';
      const list = rays.length > 1 ? [rays[0], rays[rays.length - 1]] : rays;
      return list.map(r => wedge(p, dir, r)).join('');
    };
    let h = beside(a, way);
    if (!h) h = `<line class="sgn-guide" x1="${a.x}" y1="${a.y}" x2="${r1(a.x + (Math.cos(way) < 0 ? -1 : 1) * 44 * unit)}" y2="${a.y}"/>` + wedge(a, way, Math.cos(way) < 0 ? Math.PI : 0);
    h += beside(b, way + Math.PI);
    return h + label(b, `${cells(length)}${b.note && b.note !== '-' ? ', ' + b.note : ''}`);
  }
  function field() {
    let h = '';
    if (prefs.grid === 'cells') for (let k = -HALF + CELL; k < HALF; k += CELL) h += `<path class="sgn-grid${k % (CELL * 4) ? '' : ' is-main'}" d="M${k} ${-HALF}V${HALF}M${-HALF} ${k}H${HALF}"/>`;
    if (prefs.grid === 'rings') {
      for (let r = CELL * 2; r < HALF * 1.4; r += CELL * 2) h += `<circle class="sgn-grid${r % (CELL * 4) ? '' : ' is-main'}" r="${r}"/>`;
      for (let a = 0; a < 180; a += 15) { const p = polar(pt(0, 0), HALF * 1.5, a * DEG); h += `<path class="sgn-grid${a % 45 ? '' : ' is-main'}" d="M${r1(-p.x)} ${r1(-p.y)}L${r1(p.x)} ${r1(p.y)}"/>`; }
    }
    const own = chosen(), shared = own.length && own.every(x => x.s === own[0].s) ? own[0].s : mode(), marks = axes(prefs.tool === 'select' || prefs.tool === 'points' ? shared : mode());
    for (const a of marks.lines) { const p = polar(pt(0, 0), HALF * 1.5, a * DEG); h += `<path class="sgn-axis" d="M${r1(-p.x)} ${r1(-p.y)}L${r1(p.x)} ${r1(p.y)}"/>`; }
    for (const a of marks.rays) { const p = polar(pt(0, 0), HALF * 1.5, a * DEG); h += `<path class="sgn-axis" d="M0 0L${r1(p.x)} ${r1(p.y)}"/>`; }
    return h + `<circle class="sgn-heart" r="${r1(2.5 * unit)}"/>`;
  }
  function handles() {
    if (prefs.tool === 'select') {
      const f = frame();
      if (!f || (act && act.items && act.items !== items)) return '';
      const s = 4.5 * unit;
      return `<rect class="sgn-frame" x="${r1(f.box[0])}" y="${r1(f.box[1])}" width="${r1(f.box[2] - f.box[0])}" height="${r1(f.box[3] - f.box[1])}"/>` + line(f.root, f.knob, 'sgn-frame')
        + f.grips.map(g => `<rect class="sgn-grip" x="${r1(g.x - s)}" y="${r1(g.y - s)}" width="${r1(s * 2)}" height="${r1(s * 2)}"/>`).join('') + `<circle class="sgn-grip" cx="${r1(f.knob.x)}" cy="${r1(f.knob.y)}" r="${r1(6 * unit)}"/>`;
    }
    if (prefs.tool === 'points') return chosen().map(x => segs(x).map(s => diamond(along(s, .5), spot && spot.id === x.id && spot.seg === s.k)).join('')
      + x.n.map((p, k) => `<circle class="sgn-node${spot && spot.id === x.id && spot.k === k ? ' is-on' : ''}" cx="${r1(p.x)}" cy="${r1(p.y)}" r="${r1(6 * unit)}"/>`).join('')).join('');
    if (prefs.tool === 'arc' && arc) return `<line class="sgn-guide" x1="${arc.a.x}" y1="${arc.a.y}" x2="${arc.b.x}" y2="${arc.b.y}"/>` + diamond(arc.top, true) + label(arc.top, `дуга ${Math.round(arc.sweep)}°`);
    return '';
  }
  const diamond = (p, on) => { const s = 6 * unit; return `<path class="sgn-bend${on ? ' is-on' : ''}" d="M${r1(p.x)} ${r1(p.y - s)}L${r1(p.x + s)} ${r1(p.y)}L${r1(p.x)} ${r1(p.y + s)}L${r1(p.x - s)} ${r1(p.y)}Z"/>`; };

  function paint() { if (!drawn) drawn = requestAnimationFrame(() => { drawn = 0; render(); }); }
  function render() {
    if (!dlg || !dlg.open) return;
    const list = view(), all = everything(list);
    let h = field();
    labels = [];
    for (const x of all) h += `<path class="sgn-line${x.op ? ' is-twin' : ''}${picked.has(x.id) ? ' is-on' : ''}" d="${path(x)}"/>`;
    if (!['select', 'points', 'erase'].includes(prefs.tool)) for (const x of all) if (!x.z && !x.op) for (const p of [x.n[0], x.n[x.n.length - 1]]) h += dot(p);
    // Углы: у всех линий — по галочке, а у той, что строят или правят, — всегда.
    const busy = act && act.angles ? act.angles() : null;
    if (prefs.angles) h += angles(list, all);
    else if (busy) h += angles(busy, all.concat(busy));
    else if (!chain) h += angles(list.filter(x => active.has(x.id) || (prefs.tool === 'points' && picked.has(x.id))), all);
    if (chain) {
      h += `<polyline class="sgn-live" points="${chain.pts.map(p => `${r1(p.x)},${r1(p.y)}`).join(' ')}"/>` + chain.pts.map(dot).join('') + line(chain.pts[chain.pts.length - 1], chain.at);
      const item = fresh(chain.pts.concat([chain.at]).map(corner), {s: mode()});
      h += copies(item).slice(1).map(x => `<path class="sgn-twin" d="${path(x)}"/>`).join('');
      if (chain.pts.length > 2) h += angles([{n: chain.pts.slice(1, -1)}], all.concat([{n: chain.pts.map(corner), z: false}]));
    }
    if (act && act.live) {
      const raw = act.live();
      for (const [k, f] of ops(mode()).entries()) h += `<polyline class="${k ? 'sgn-twin' : 'sgn-live'}" points="${raw.map(f).map(p => `${r1(p.x)},${r1(p.y)}`).join(' ')}"/>`;
    }
    if (act && act.draw) h += act.draw();
    else if (!act && !chain && hover && hover.note) h += guides(hover) + label(hover, hover.note);
    pad.innerHTML = h + handles();
    const total = all.length;
    ui.total.textContent = total ? `Линий: ${total}${total > MAX * .6 ? ` из ${MAX}` : ''}` : '';
  }

  // ---- Управление ---------------------------------------------------------------------------------------------------------------
  const button = (act, text, more = '') => `<button type="button" class="btn btn-ghost btn-small" data-do="${act}"${more}>${text}</button>`;
  const stepper = (key, text, lo, hi) => `<span class="sgn-step"><span>${text}</span><button type="button" class="btn btn-ghost btn-small" data-step="${key}" data-by="-1" aria-label="Меньше"${prefs[key] <= lo ? ' disabled' : ''}>−</button><output>${prefs[key]}</output><button type="button" class="btn btn-ghost btn-small" data-step="${key}" data-by="1" aria-label="Больше"${prefs[key] >= hi ? ' disabled' : ''}>+</button></span>`;
  const LIMITS = {sides: [3, 12], tips: [3, 12], turns: [1, 4], times: [3, 12]};
  function controls() {
    for (const b of dlg.querySelectorAll('[data-tool]')) b.setAttribute('aria-pressed', String(b.dataset.tool === prefs.tool));
    ui.undo.disabled = !past.length; ui.redo.disabled = !future.length;
    const own = chosen(), shared = own.length && own.every(x => x.s === own[0].s) ? own[0].s : own.length ? null : mode();
    const kind = shared === null ? null : /^[rd]\d/.test(shared) ? 'round' : shared;
    if (own.length && kind === 'round') { prefs.times = Number(shared.slice(1)); prefs.flip = shared[0] === 'd'; }
    for (const b of dlg.querySelectorAll('[data-sym]')) b.setAttribute('aria-pressed', String(b.dataset.sym === kind));
    ui.round.hidden = kind !== 'round';
    if (kind === 'round') { ui.round.querySelector('[data-times]').innerHTML = stepper('times', 'Повторов', 3, 12); ui.flip.checked = prefs.flip; }
    const word = {x: 'Слева и справа', y: 'Сверху и снизу', xy: 'В четырёх частях', round: 'По кругу'}[kind];
    ui.symNote.textContent = own.length ? `${word || (kind === '' ? 'Без симметрии' : 'У линий она разная')} — так у выбранных линий.` : kind ? `${word}: новые линии сразу повторяются вокруг пунктира.` : 'Нет: линии рисуются без повторов.';
    for (const b of dlg.querySelectorAll('[data-grid]')) b.setAttribute('aria-pressed', String(b.dataset.grid === prefs.grid));
    for (const b of dlg.querySelectorAll('[data-count]')) b.setAttribute('aria-pressed', String(Number(b.dataset.count) === count));
    ui.snap.checked = prefs.snap; ui.angles.checked = prefs.angles;

    const tool = toolOf(prefs.tool);
    let h = '';
    if (prefs.tool === 'gon') h = stepper('sides', 'Углов', 3, 12);
    if (prefs.tool === 'star') h = stepper('tips', 'Лучей', 3, 12) + `<label class="check"><input type="checkbox" data-through${prefs.through ? ' checked' : ''}${prefs.tips < 5 ? ' disabled' : ''}> Линии насквозь</label>`;
    if (prefs.tool === 'spiral') h = stepper('turns', 'Витков', 1, 4);
    if (chain && chain.limit > 2 && chain.pts.length > 1) h = button('done', 'Закончить ломаную');
    if (prefs.tool === 'select' && own.length) h = button('copy', 'Дублировать') + button('flipX', '↔', ' aria-label="Отразить слева направо" title="Отразить слева направо"') + button('flipY', '↕', ' aria-label="Отразить сверху вниз" title="Отразить сверху вниз"') + button('turn', '↻ 15°', ' aria-label="Повернуть на 15 градусов" title="Повернуть на 15 градусов"') + button('centre', 'В центр') + button('drop', 'Удалить');
    if (prefs.tool === 'points' && spot) h = spot.seg === undefined
      ? (() => { const x = items.find(y => y.id === spot.id), inner = x && (x.z || (spot.k > 0 && spot.k < x.n.length - 1)); return (inner ? button('soft', 'Скруглить') + button('sharp', 'Сделать углом') : '') + button('remove', 'Убрать точку'); })()
      : button('split', 'Добавить точку') + button('straight', 'Выпрямить');
    if (!items.length && !chain && opts.base) h += button('base', `Взять за основу «${esc(opts.base.name)}»`);
    if (Svg() && !chain && (!items.length || (prefs.tool === 'select' && !own.length))) h += button('svg', 'Вставить из файла SVG');
    ui.extra.innerHTML = h;
    ui.hint.innerHTML = `<b>${tool[1]}.</b> ${tool[4]}`;
    pad.dataset.tool = prefs.tool; pad.style.cursor = '';
  }
  function setTool(id) {
    if (chain) finishChain();
    if (id !== 'select' && id !== 'points') picked = new Set();
    prefs.tool = id; arc = spot = hover = null; active = new Set();
    keep(); controls(); paint();
  }
  function setSym(next) {
    prefs.sym = next; keep();
    if (picked.size) commit(replace(items, picked, x => ({...x, s: mode()})));
    controls(); paint();
  }

  function build() {
    dlg = document.createElement('dialog');
    dlg.className = 'modal sgn-dlg';
    dlg.setAttribute('aria-labelledby', 'sgn-title');
    const tools = TOOLS.map(t => (t ? `<button type="button" class="sgn-tool" data-tool="${t[0]}" aria-pressed="false" title="${t[1]} (${t[3]})">${icon(t[0])}<span>${t[1]}</span></button>` : '<i class="sgn-gap" aria-hidden="true"></i>')).join('');
    const sym = [['', 'none', 'Нет', 'Без симметрии'], ['x', 'x', '↔', 'Зеркально слева и справа'], ['y', 'y', '↕', 'Зеркально сверху и снизу'], ['xy', 'xy', '✚', 'Зеркально в четырёх частях'], ['round', 'round', '', 'По кругу']];
    dlg.innerHTML = `<header class="sgn-head"><h2 id="sgn-title"></h2><div class="sgn-history"><button type="button" class="btn btn-ghost btn-small" data-undo title="Отменить (Ctrl+Z)">${icon('undo')}<span>Отменить</span></button><button type="button" class="btn btn-ghost btn-small" data-redo title="Вернуть (Ctrl+Y)">${icon('redo')}<span>Вернуть</span></button><button type="button" class="btn btn-ghost btn-small sgn-x" data-close aria-label="Закрыть" title="Закрыть">${icon('shut')}</button></div></header>
<div class="sgn-tools" role="toolbar" aria-label="Инструменты">${tools}</div>
<div class="sgn-body"><div class="sgn-main">
<p class="sgn-hint"></p><div class="sgn-extra"></div>
<div class="sgn-stage" tabindex="-1"><svg class="sgn-pad" viewBox="${-HALF} ${-HALF} ${HALF * 2} ${HALF * 2}" role="img" aria-label="Поле для черчения знака"></svg></div>
<p class="sgn-keys">Shift — углы ровно по 15°, Alt — без прилипания, Delete — удалить выбранное.</p></div>
<div class="sgn-side">
<fieldset><legend>Симметрия</legend><div class="seg" role="group" aria-label="Симметрия">${sym.map(([id, ic, , full]) => `<button type="button" data-sym="${id}" aria-pressed="false" aria-label="${full}" title="${full}">${icon(ic)}</button>`).join('')}</div>
<div class="sgn-round" hidden><span data-times></span><label class="check"><input type="checkbox" data-flip> С отражением</label></div><p class="sgn-sym-note"></p></fieldset>
<fieldset><legend>Помощь при построении</legend><div class="seg" role="group" aria-label="Сетка">${[['none', 'Без сетки'], ['cells', 'Клетка'], ['rings', 'Круги']].map(([id, text]) => `<button type="button" data-grid="${id}" aria-pressed="false">${text}</button>`).join('')}</div>
<label class="check"><input type="checkbox" data-snap> Прилипание к точкам, углам и осям</label><label class="check"><input type="checkbox" data-angles> Подписывать углы у всех линий</label></fieldset>
<fieldset class="sgn-sample"><legend>Как знак сложится из звёзд</legend><div class="seg" role="group" aria-label="Число участников">${[3, 4, 5, 6, 7, 8].map(n => `<button type="button" data-count="${n}" aria-pressed="false" title="Участников: ${n}">${n}</button>`).join('')}</div>
<div class="sgn-figures"><figure><svg viewBox="-300 -300 600 600" role="img" aria-label="Небо сбора"></svg><figcaption>Небо сбора</figcaption></figure><figure><svg viewBox="-300 -300 600 600" role="img" aria-label="Знак в финале"></svg><figcaption>Знак в финале</figcaption></figure></div></fieldset>
</div></div>
<footer class="sgn-foot"><label><span>Название знака</span><input data-name maxlength="40" autocomplete="off"></label><span class="sgn-total"></span><p class="sgn-note" role="status"></p>
<div class="row"><button type="button" class="btn btn-ghost" data-close>Закрыть</button><button type="button" class="btn" data-save>Сохранить<span>знак</span></button></div></footer>`;
    document.body.appendChild(dlg);
    const q = s => dlg.querySelector(s), figures = dlg.querySelectorAll('.sgn-figures svg');
    pad = q('.sgn-pad');
    ui = {title: q('h2'), stage: q('.sgn-stage'), hint: q('.sgn-hint'), extra: q('.sgn-extra'), round: q('.sgn-round'), flip: q('[data-flip]'), symNote: q('.sgn-sym-note'),
      snap: q('[data-snap]'), angles: q('[data-angles]'), sample: q('.sgn-sample'), sky: figures[0], sign: figures[1], name: q('[data-name]'), note: q('.sgn-note'), total: q('.sgn-total'), undo: q('[data-undo]'), redo: q('[data-redo]'), save: q('[data-save]')};

    dlg.addEventListener('click', event => {
      const b = event.target.closest('button');
      if (!b || b.disabled) return;
      const d = b.dataset;
      if (d.tool) setTool(d.tool);
      else if (d.sym !== undefined) setSym(d.sym);
      else if (d.grid) { prefs.grid = d.grid; keep(); controls(); paint(); }
      else if (d.count) { count = Number(d.count); controls(); later(); }
      else if (d.step) { prefs[d.step] = clamp(prefs[d.step] + Number(d.by), ...LIMITS[d.step]); keep(); if (d.step === 'times') setSym('round'); else controls(); }
      else if (d.do) { DO[d.do](); ui.stage.focus({preventScroll: true}); }
      else if ('undo' in d) travel(past, future);
      else if ('redo' in d) travel(future, past);
      else if ('close' in d) leave();
      else if ('save' in d) store();
    });
    dlg.addEventListener('change', event => {
      const box = event.target;
      if (box === ui.flip) { prefs.flip = box.checked; setSym('round'); }
      else if (box === ui.snap) prefs.snap = box.checked;
      else if (box === ui.angles) prefs.angles = box.checked;
      else if (box.hasAttribute('data-through')) prefs.through = box.checked;
      keep(); paint();
    });
    document.addEventListener('keydown', event => { if (dlg.open) keys(event); }, true);
    if (Svg()) {
      Svg().drop(dlg, insert);
      document.addEventListener('paste', event => {      // «Скопировать как SVG» в Figma, Illustrator и Inkscape
        const text = dlg.open && event.target !== ui.name && event.clipboardData ? event.clipboardData.getData('text/plain') : '';
        if (/<svg[\s>]/i.test(text)) { event.preventDefault(); insert([text]); }
      });
    }
    dlg.addEventListener('touchstart', event => event.stopPropagation(), {passive: true});      // окно на весь экран не смахивают вниз (motion.js): чертёж пропал бы без вопроса
    dlg.addEventListener('cancel', event => { event.preventDefault(); leave(); });
    dlg.addEventListener('close', () => { S.remove(DRAFT); clearTimeout(sky); if (opts.onClose) opts.onClose(); });

    const place = event => {
      const box = pad.getBoundingClientRect();
      unit = HALF * 2 / (box.width || HALF * 2);
      reach = (event.pointerType === 'touch' ? 17 : 10) * unit;
      free = event.altKey; strict = event.shiftKey;
      return pt(-HALF + (event.clientX - box.left) * unit, -HALF + (event.clientY - box.top) * unit);
    };
    pad.addEventListener('pointerdown', event => {
      if (event.button || act || !event.isPrimary) return;
      event.preventDefault();
      ui.stage.focus({preventScroll: true});
      pad.setPointerCapture(event.pointerId);
      hover = null;
      act = press(place(event)) || null;
      paint();
    });
    pad.addEventListener('pointermove', event => {
      if (!event.isPrimary) return;
      const p = place(event);
      if (act) act.move(p);
      else if (chain && event.pointerType !== 'touch') chain.at = chainAt(p);
      else if (event.pointerType !== 'touch' && !['select', 'points', 'erase', 'pencil'].includes(prefs.tool)) hover = snap(p);
      else { hover = null; if (prefs.tool !== 'pencil' && event.pointerType !== 'touch') pad.style.cursor = pointer(p); return; }
      paint();
    });
    const lift = event => {
      if (!act) return;
      const now = act;
      if (event.type === 'pointercancel') { act = null; controls(); return paint(); }
      now.up(place(event));
      act = null;
      controls(); paint();
    };
    pad.addEventListener('pointerup', lift);
    pad.addEventListener('pointercancel', lift);
    pad.addEventListener('pointerleave', () => { hover = null; paint(); });
    pad.addEventListener('dblclick', event => { event.preventDefault(); if (chain && chain.pts.length > 1) finishChain(); });
    new ResizeObserver(() => { const w = pad.clientWidth; if (w) { unit = HALF * 2 / w; paint(); } }).observe(pad);
  }

  function keys(event) {
    const typing = event.target === ui.name, code = event.code;
    if (code === 'Escape') {
      event.preventDefault(); event.stopPropagation();
      if (act) { act = null; paint(); } else if (chain) { chain = null; controls(); paint(); } else if (picked.size && !typing) { picked = new Set(); spot = null; controls(); paint(); } else leave();
      return;
    }
    if (typing) { if (code === 'Enter') { event.preventDefault(); store(); } event.stopPropagation(); return; }
    if (event.ctrlKey || event.metaKey) {
      if (code === 'KeyZ' || code === 'KeyY') { event.preventDefault(); if (code === 'KeyY' || event.shiftKey) travel(future, past); else travel(past, future); }
      else if (code === 'KeyD' && picked.size) { event.preventDefault(); DO.copy(); }
      else if (code === 'KeyA') { event.preventDefault(); setTool('select'); picked = new Set(items.map(x => x.id)); controls(); paint(); }
      event.stopPropagation();
      return;
    }
    if (event.altKey && code !== 'AltLeft' && code !== 'AltRight') return;
    const tool = TOOLS.find(t => t && t[2] === code), step = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[code];
    if (code === 'Enter' && chain) finishChain();
    else if ((code === 'Delete' || code === 'Backspace') && prefs.tool === 'points' && spot && spot.seg === undefined) DO.remove();
    else if ((code === 'Delete' || code === 'Backspace') && picked.size) DO.drop();
    else if (step && picked.size && !event.target.closest('.seg, .sgn-tools')) {
      const by = event.shiftKey ? CELL : 2;
      commit(replace(items, picked, x => moved(x, p => pt(p.x + step[0] * by, p.y + step[1] * by))));
    } else if (tool) setTool(tool[0]);
    else if (code === 'AltLeft' || code === 'AltRight') { /* Alt не должен уводить в меню браузера посреди черчения */ } else return;
    event.preventDefault(); event.stopPropagation();
  }

  function leave() {
    if (items !== clean && !confirm('Закрыть без сохранения? Начерченное пропадёт.')) return;
    dlg.close();
  }
  async function store() {
    if (chain) finishChain();
    if (!items.length) return say('Сначала начертите знак: хотя бы одну линию.');
    if (job) return;
    ui.save.disabled = true;
    try {
      await (job = opts.save({name: ui.name.value.trim() || opts.name || opts.spare || 'Свой знак', strokes: strokes()}));
      dlg.close();
    } catch (error) { say(error.message || 'Не получилось сохранить знак.'); }
    job = null; ui.save.disabled = false;
  }

  function open(options) {
    if (!dlg) build();
    if (dlg.open) return;
    opts = {...options};
    items = opts.strokes && opts.strokes.length ? read(opts.strokes, 0) : [];
    clean = items; past = []; future = []; picked = new Set(); active = new Set();
    act = chain = arc = spot = hover = job = null;
    count = opts.count >= 3 && opts.count <= 8 ? opts.count : 6;
    ui.title.textContent = items.length ? `Изменить знак «${opts.name}»` : 'Новый знак';
    ui.name.value = opts.name || '';
    ui.name.placeholder = opts.spare || 'Например, Герб отряда';
    say('');
    dlg.showModal();
    ui.stage.focus({preventScroll: true});
    dlg.scrollTop = 0;
    unit = HALF * 2 / (pad.clientWidth || HALF * 2);
    controls(); render(); sample();
  }

  // ---- Где хранятся знаки ----------------------------------------------------------------------------------------------------------
  const wrong = 'Не получилось. Обновите страницу и попробуйте ещё раз.';
  function server(url, csrf) {
    async function post(values) {
      const data = new FormData();
      data.set('csrf_token', csrf);
      for (const key in values) if (values[key]) data.set(key, values[key]);
      let response, answer = {};
      try { response = await fetch(url, {method: 'POST', body: data, headers: {Accept: 'application/json'}}); } catch { throw new Error('Нет связи с сайтом. Попробуйте ещё раз.'); }
      try { answer = await response.json(); } catch { /* не JSON — ошибка ниже */ }
      if (!response.ok || answer.error) throw new Error(answer.error || wrong);
      return answer;
    }
    // Рисунок знака для сайта (знак кампании у «Отряда», на телевизоре, в летописи): звёзды знака зависят от его имени,
    // поэтому рисунок считается уже после сохранения, когда имя известно. Не дошёл — на сайте будет заглушка.
    async function mark(def) {
      const S = window.RitualSigns;
      let made;
      try { if (!S || !S.add(def)) return; made = S.mark(def.id); } catch { return; }
      try { await post({action: 'sign_mark', sign: def.id, mark: JSON.stringify(made)}); } catch { /* пришлём в следующий раз */ }
    }
    return {
      async save(def) {
        const saved = await post({action: 'sign_save', sign: def.id, name: def.name, strokes: JSON.stringify(def.strokes)});
        await mark(saved);
        return saved;
      },
      remove: id => post({action: 'sign_delete', sign: id}),
      mark
    };
  }
  function local(key) {
    const list = () => { try { const all = JSON.parse(localStorage.getItem(key)); return Array.isArray(all) ? all : []; } catch { return []; } };
    const put = all => { try { localStorage.setItem(key, JSON.stringify(all)); } catch { throw new Error('Браузер не разрешил сохранить знак.'); } };
    return {
      list,
      async save(def) {
        const all = list();
        let id = def.id, stamp = Date.now();
        while (!id || (!def.id && all.some(x => x.id === id))) id = 'l' + (stamp++).toString(36);      // несколько файлов сразу — номера разные
        const made = {id, name: def.name, strokes: def.strokes}, at = all.findIndex(x => x.id === id);
        if (at >= 0) all[at] = made; else all.push(made);
        put(all);
        return made;
      },
      async remove(id) { put(list().filter(x => x.id !== id)); }
    };
  }

  window.RitualSignEditor = {
    open, server, local,
    // Название, которого ещё нет в списке: «Свой знак», «Свой знак 2»… или так же от данного.
    spare(base) { const word = base || 'Свой знак', names = new Set(S.list.map(s => s.name)); let n = 1; while (names.has(n > 1 ? `${word} ${n}` : word)) n++; return n > 1 ? `${word} ${n}` : word; },
    kit: {read, strokesOf: list => everything(list).map(path), copies, shapes: SHAPES, fresh, bow, smooth, simplify, bounds, moved, path, dense, bulk, alike, MAX}
  };
})();
