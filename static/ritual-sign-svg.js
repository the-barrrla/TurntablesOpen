/* Знаки кампании из файлов SVG: линии файла становятся линиями знака. Подключается после ritual-sign-editor.js, нужен
   страницам «Ритуал сбора» и репетиции в лаборатории, а ещё самому окну черчения.

   RitualSignSvg.read(text) → {strokes, note} — разобрать файл; непонятный файл — ошибка с текстом для человека.
   RitualSignSvg.pick(done) — выбрать файлы на компьютере; .drop(box, done) — принимать файлы, которые перетащили на box;
   .field(done) — скрытое поле файлов для общего окна «Что сделать с файлом?» (files.js).
   RitualSignSvg.each(files, save) — каждый файл сразу новым знаком: save({name, strokes}) → Promise.

   Файл только читается: на страницу он не вставляется, поэтому скрипты и ссылки внутри него не срабатывают. У линий
   берётся их ход, у залитых фигур — контур. Невидимое, подложка во весь лист, надписи и картинки пропускаются. */
(function () {
  'use strict';
  const E = window.RitualSignEditor;
  if (!E) return;
  const K = E.kit, SIZE = 225, LONG = 2900, BIG = 4e6, SKIP = 'defs clippath mask marker pattern symbol style script title desc metadata lineargradient radialgradient filter foreignobject'.split(' ');
  const oops = text => { throw new Error(text); };
  const numbers = text => (String(text || '').match(/[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?/gi) || []).map(Number);
  const tag = el => String(el.localName || el.tagName || '').toLowerCase().replace(/^.*:/, '');

  // ---- Преобразования: [a b c d e f], как в самом SVG -------------------------------------------------------------
  const times = (m, n) => [m[0] * n[0] + m[2] * n[1], m[1] * n[0] + m[3] * n[1], m[0] * n[2] + m[2] * n[3], m[1] * n[2] + m[3] * n[3], m[0] * n[4] + m[2] * n[5] + m[4], m[1] * n[4] + m[3] * n[5] + m[5]];
  function transform(text) {
    let m = [1, 0, 0, 1, 0, 0];
    for (const [, name, inside] of String(text || '').matchAll(/([a-z]+)\s*\(([^)]*)\)/gi)) {
      const v = numbers(inside), rad = (v[0] || 0) * Math.PI / 180, kind = name.toLowerCase();
      if (kind === 'matrix' && v.length === 6) m = times(m, v);
      else if (kind === 'translate') m = times(m, [1, 0, 0, 1, v[0] || 0, v[1] || 0]);
      else if (kind === 'scale') m = times(m, [v[0], 0, 0, v.length > 1 ? v[1] : v[0], 0, 0]);
      else if (kind === 'rotate') {
        const cos = Math.cos(rad), sin = Math.sin(rad), x = v[1] || 0, y = v[2] || 0;
        m = times(m, [cos, sin, -sin, cos, x - cos * x + sin * y, y - sin * x - cos * y]);
      } else if (kind === 'skewx') m = times(m, [1, 0, Math.tan(rad), 1, 0, 0]);
      else if (kind === 'skewy') m = times(m, [1, Math.tan(rad), 0, 1, 0, 0]);
    }
    return m;
  }

  // ---- Путь: любые команды, относительные и абсолютные, → линии из узлов с рычагами, как в редакторе -----------------
  const node = (x, y) => ({x, y, i: null, o: null});
  function parse(d) {
    const out = [], text = String(d || '');
    const word = /\s*,?\s*(?:([a-z])|([-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?))/iy, flag = /\s*,?\s*([01])/y;
    let at = 0, cmd = '', x = 0, y = 0, sx = 0, sy = 0, cx = 0, cy = 0, last = '', line = null;
    const number = () => { word.lastIndex = at; const m = word.exec(text); if (!m || m[2] === undefined) return NaN; at = word.lastIndex; return Number(m[2]); };
    const bit = () => { flag.lastIndex = at; const m = flag.exec(text); if (!m) return NaN; at = flag.lastIndex; return Number(m[1]); };      // флаги дуги пишут слитно: «a1 1 0 01.5.5»
    const begin = () => { if (!line) { line = {n: [node(x, y)], z: false}; out.push(line); } };
    const curve = (x1, y1, x2, y2, x3, y3) => { begin(); line.n[line.n.length - 1].o = {x: x1, y: y1}; line.n.push({x: x3, y: y3, i: {x: x2, y: y2}, o: null}); x = x3; y = y3; };
    const straight = (nx, ny) => { begin(); line.n.push(node(nx, ny)); x = nx; y = ny; };
    for (;;) {
      word.lastIndex = at;
      const m = word.exec(text);
      if (!m) break;
      if (m[1]) { cmd = m[1]; at = word.lastIndex; } else if (!cmd || /z/i.test(cmd)) break;
      const rel = cmd === cmd.toLowerCase(), up = cmd.toUpperCase(), ox = rel ? x : 0, oy = rel ? y : 0;
      if (up === 'Z') {
        if (line) line.z = true;
        x = sx; y = sy; line = null; last = 'Z';
        continue;
      }
      const need = {M: 2, L: 2, H: 1, V: 1, C: 6, S: 4, Q: 4, T: 2, A: 7}[up];
      if (!need) break;
      const v = [];
      for (let k = 0; k < need; k++) v.push(up === 'A' && (k === 3 || k === 4) ? bit() : number());
      if (v.some(n => !Number.isFinite(n))) break;      // путь оборван: остаётся то, что уже прочитано, — так же делает браузер
      if (up === 'M') { x = sx = ox + v[0]; y = sy = oy + v[1]; line = null; cmd = rel ? 'l' : 'L'; }
      else if (up === 'L') straight(ox + v[0], oy + v[1]);
      else if (up === 'H') straight(ox + v[0], y);
      else if (up === 'V') straight(x, oy + v[0]);
      else if (up === 'C') { cx = ox + v[2]; cy = oy + v[3]; curve(ox + v[0], oy + v[1], cx, cy, ox + v[4], oy + v[5]); }
      else if (up === 'S') {
        const x1 = /[CS]/.test(last) ? 2 * x - cx : x, y1 = /[CS]/.test(last) ? 2 * y - cy : y;
        cx = ox + v[0]; cy = oy + v[1]; curve(x1, y1, cx, cy, ox + v[2], oy + v[3]);
      } else if (up === 'Q' || up === 'T') {
        const x0 = x, y0 = y, smooth = /[QT]/.test(last);
        if (up === 'Q') { cx = ox + v[0]; cy = oy + v[1]; } else { cx = smooth ? 2 * x - cx : x; cy = smooth ? 2 * y - cy : y; }
        const nx = ox + v[need - 2], ny = oy + v[need - 1];
        curve(x0 + (cx - x0) * 2 / 3, y0 + (cy - y0) * 2 / 3, nx + (cx - nx) * 2 / 3, ny + (cy - ny) * 2 / 3, nx, ny);
      } else arc(x, y, v[0], v[1], v[2], v[3], v[4], ox + v[5], oy + v[6], curve, straight);
      last = up;
    }
    return out.filter(l => l.n.length > 1);
  }
  // Дуга эллипса — кривыми, не больше четверти оборота каждая.
  function arc(x1, y1, rx, ry, tilt, large, sweep, x2, y2, curve, straight) {
    rx = Math.abs(rx); ry = Math.abs(ry);
    if (x1 === x2 && y1 === y2) return;
    if (!rx || !ry) return straight(x2, y2);
    const a = tilt * Math.PI / 180, cos = Math.cos(a), sin = Math.sin(a), dx = (x1 - x2) / 2, dy = (y1 - y2) / 2, px = cos * dx + sin * dy, py = cos * dy - sin * dx;
    const over = px * px / (rx * rx) + py * py / (ry * ry);
    if (over > 1) { rx *= Math.sqrt(over); ry *= Math.sqrt(over); }
    const low = rx * rx * py * py + ry * ry * px * px, k = (large === sweep ? -1 : 1) * Math.sqrt(Math.max(0, (rx * rx * ry * ry - low) / low));
    const qx = k * rx * py / ry, qy = -k * ry * px / rx, mx = cos * qx - sin * qy + (x1 + x2) / 2, my = sin * qx + cos * qy + (y1 + y2) / 2;
    const from = Math.atan2((py - qy) / ry, (px - qx) / rx);
    let way = Math.atan2((-py - qy) / ry, (-px - qx) / rx) - from;
    if (sweep && way < 0) way += Math.PI * 2; else if (!sweep && way > 0) way -= Math.PI * 2;
    const parts = Math.max(1, Math.ceil(Math.abs(way) / (Math.PI / 2) - 1e-6)), step = way / parts, t = 4 / 3 * Math.tan(step / 4);
    const put = (u, v) => [mx + cos * rx * u - sin * ry * v, my + sin * rx * u + cos * ry * v];
    for (let i = 0; i < parts; i++) {
      const p = from + step * i, q = p + step;
      const end = i === parts - 1 ? [x2, y2] : put(Math.cos(q), Math.sin(q));
      curve(...put(Math.cos(p) - t * Math.sin(p), Math.sin(p) + t * Math.cos(p)), ...put(Math.cos(q) + t * Math.sin(q), Math.sin(q) - t * Math.cos(q)), ...end);
    }
  }

  // ---- Стили: свойства атрибутами, в style="…" и в <style> по классу, имени или виду элемента ---------------------------
  function rules(root) {
    const out = [];
    const declarations = text => Object.fromEntries(text.split(';').map(part => part.split(/:(.*)/s).slice(0, 2).map(s => s.trim().replace(/\s*!important$/, ''))).filter(pair => pair.length === 2 && pair[0]));
    const visit = el => {
      if (tag(el) === 'style') for (const [, names, body] of String(el.textContent).replace(/\/\*.*?\*\//gs, '').matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
        for (const name of names.split(',')) {
          const m = /(?:^|[\s>+~])([a-z*][\w-]*)?((?:[.#][\w-]+)*)$/i.exec(name.trim());      // у составного правила смотрим на последний элемент
          if (m && (m[1] || m[2])) out.push({tag: m[1] === '*' ? '' : (m[1] || '').toLowerCase(), marks: m[2].match(/[.#][\w-]+/g) || [], set: declarations(body)});
        }
      }
      for (const child of el.children || []) visit(child);
    };
    visit(root);
    const weight = r => r.marks.reduce((sum, mark) => sum + (mark[0] === '#' ? 100 : 10), r.tag ? 1 : 0);
    out.sort((a, b) => weight(a) - weight(b));
    return el => {
      const id = el.getAttribute('id'), classes = String(el.getAttribute('class') || '').split(/\s+/), set = {};
      for (const name of ['fill', 'stroke', 'stroke-width', 'display', 'visibility', 'opacity', 'fill-opacity', 'stroke-opacity', 'transform']) if (el.getAttribute(name) !== null && el.getAttribute(name) !== undefined) set[name] = el.getAttribute(name);
      for (const r of out) if ((!r.tag || r.tag === tag(el)) && r.marks.every(mark => (mark[0] === '#' ? id === mark.slice(1) : classes.includes(mark.slice(1))))) Object.assign(set, r.set);
      return Object.assign(set, declarations(el.getAttribute('style') || ''));
    };
  }
  const clear = paint => /^(none|transparent)$|^rgba\(.*,\s*0(\.0+)?\s*\)$/i.test(String(paint).trim());

  // ---- Обход файла: видимые фигуры → линии в координатах листа -----------------------------------------------------------
  function gather(root) {
    const look = rules(root), names = new Map(), lines = [], met = {image: 0, text: 0};
    const index = el => { const id = el.getAttribute('id'); if (id && !names.has(id)) names.set(id, el); for (const child of el.children || []) index(child); };
    index(root);
    const view = numbers(root.getAttribute('viewBox')), sheet = view.length === 4 ? view : [0, 0, parseFloat(root.getAttribute('width')) || 0, parseFloat(root.getAttribute('height')) || 0];
    const size = (el, name, whole) => { const text = el.getAttribute(name), n = parseFloat(text); return !Number.isFinite(n) ? 0 : /%\s*$/.test(text) ? n * whole / 100 : n; };
    // viewBox вложенного листа или символа вписывается в его ширину и высоту
    const frame = (el, w, h) => {
      const box = numbers(el.getAttribute('viewBox'));
      if (box.length !== 4 || !box[2] || !box[3]) return [1, 0, 0, 1, 0, 0];
      const k = w && h ? Math.min(w / box[2], h / box[3]) : 1;
      return [k, 0, 0, k, (w ? (w - box[2] * k) / 2 : 0) - box[0] * k, (h ? (h - box[3] * k) / 2 : 0) - box[1] * k];
    };

    function shape(el, kind) {
      const n = name => size(el, name, /^(y|cy|y1|y2|height|ry)$/.test(name) ? sheet[3] : sheet[2]);
      if (kind === 'path') return parse(el.getAttribute('d'));
      if (kind === 'line') return [{n: [node(n('x1'), n('y1')), node(n('x2'), n('y2'))], z: false}];
      if (kind === 'polyline' || kind === 'polygon') {
        const v = numbers(el.getAttribute('points')), pts = [];
        for (let i = 0; i + 1 < v.length; i += 2) pts.push(node(v[i], v[i + 1]));
        return pts.length > 1 ? [{n: pts, z: kind === 'polygon'}] : [];
      }
      if (kind === 'circle' || kind === 'ellipse') {
        const r = n('r'), rx = kind === 'circle' ? r : n('rx') || n('ry'), ry = kind === 'circle' ? r : n('ry') || n('rx'), x = n('cx'), y = n('cy');
        return rx > 0 && ry > 0 ? parse(`M${x} ${y - ry}A${rx} ${ry} 0 0 1 ${x} ${y + ry}A${rx} ${ry} 0 0 1 ${x} ${y - ry}Z`) : [];
      }
      const x = n('x'), y = n('y'), w = n('width'), h = n('height'), rx = Math.min(n('rx') || n('ry'), w / 2), ry = Math.min(n('ry') || n('rx'), h / 2);
      if (!(w > 0 && h > 0)) return [];
      if (!rx || !ry) return [{n: [node(x, y), node(x + w, y), node(x + w, y + h), node(x, y + h)], z: true}];
      const round = `a${rx} ${ry} 0 0 1 `;
      return parse(`M${x + rx} ${y}h${w - 2 * rx}${round}${rx} ${ry}v${h - 2 * ry}${round}${-rx} ${ry}h${2 * rx - w}${round}${-rx} ${-ry}v${2 * ry - h}${round}${rx} ${-ry}Z`);
    }
    // Залитый прямоугольник размером с весь лист — это подложка, а не часть рисунка.
    const backdrop = made => {
      if (made.length !== 1 || !sheet[2] || !sheet[3]) return false;
      const box = K.bounds([K.fresh(made[0].n)]);
      return made[0].n.length < 10 && box.w >= sheet[2] * .97 && box.h >= sheet[3] * .97 && made[0].n.every(p => !p.i && !p.o && (Math.min(p.x - box.x0, box.x1 - p.x) < box.w * .02 || Math.min(p.y - box.y0, box.y1 - p.y) < box.h * .02));
    };

    function walk(el, m, style, deep, linked) {
      const kind = tag(el);
      if (deep > 40 || lines.length > 4000 || (SKIP.includes(kind) && !(linked && kind === 'symbol'))) return;
      const set = look(el);
      if (set.display === 'none' || parseFloat(set.opacity) === 0) return;
      style = {...style};
      for (const name of ['fill', 'stroke', 'stroke-width', 'visibility', 'fill-opacity', 'stroke-opacity']) if (set[name] !== undefined && set[name] !== 'inherit') style[name] = set[name];
      m = times(m, transform(set.transform));
      if (kind === 'image') met.image++;
      if (kind === 'text') { met.text++; return; }
      if (kind === 'use') {
        const to = names.get(String(el.getAttribute('href') || el.getAttribute('xlink:href') || '').replace(/^#/, ''));
        if (!to || linked > 6) return;
        m = times(m, [1, 0, 0, 1, size(el, 'x', sheet[2]), size(el, 'y', sheet[3])]);
        if (tag(to) === 'symbol') m = times(m, frame(to, size(el, 'width', sheet[2]), size(el, 'height', sheet[3])));
        return walk(to, m, style, deep + 1, (linked || 0) + 1);
      }
      if (kind === 'svg' && el !== root) m = times(times(m, [1, 0, 0, 1, size(el, 'x', sheet[2]), size(el, 'y', sheet[3])]), frame(el, size(el, 'width', sheet[2]), size(el, 'height', sheet[3])));
      if (/^(path|line|polyline|polygon|circle|ellipse|rect)$/.test(kind)) {
        const width = parseFloat(style['stroke-width'] ?? 1), filled = kind !== 'line' && !clear(style.fill ?? 'black') && parseFloat(style['fill-opacity'] ?? 1) > 0;
        const drawn = !clear(style.stroke ?? 'none') && width > 0 && parseFloat(style['stroke-opacity'] ?? 1) > 0;
        if (/hidden|collapse/.test(style.visibility || '') || (!filled && !drawn)) return;
        const at = p => p && {x: m[0] * p.x + m[2] * p.y + m[4], y: m[1] * p.x + m[3] * p.y + m[5]}, made = shape(el, kind).map(l => ({...l, n: l.n.map(p => ({...at(p), i: at(p.i), o: at(p.o)}))}));
        if (filled && !drawn && backdrop(made)) return;
        const pen = drawn ? width * Math.sqrt(Math.abs(m[0] * m[3] - m[1] * m[2])) : 0;
        for (const l of made) lines.push({...l, pen});
        return;
      }
      for (const child of el.children || []) walk(child, m, style, deep + 1, linked);
    }
    walk(root, [1, 0, 0, 1, 0, 0], {}, 0, 0);
    return {lines, met};
  }

  // ---- Линии листа → линии знака -------------------------------------------------------------------------------------------
  const gap = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
  const back = nodes => nodes.slice().reverse().map(p => ({...p, i: p.o, o: p.i}));
  const join = (a, b) => [...a.slice(0, -1), {...a[a.length - 1], o: b[0].o}, ...b.slice(1)];
  function ring(nodes) {      // концы сошлись — линия замкнута
    const first = nodes[0], last = nodes[nodes.length - 1];
    return nodes.length > 2 && gap(first, last) < .8 ? {n: [{...first, i: last.i}, ...nodes.slice(1, -1)], z: true} : null;
  }
  // Куски, которые встречаются концами по двое (чертёж отдельными отрезками), сшиваются в одну линию.
  function sew(list) {
    const open = list.filter(x => !x.z), done = list.filter(x => x.z);
    const ends = x => [x.n[0], x.n[x.n.length - 1]];
    for (let i = 0; i < open.length;) {
      const tail = open[i].n[open[i].n.length - 1], head = open[i].n[0], touch = p => open.flatMap((x, k) => (k === i ? [] : ends(x).map((q, side) => ({k, side, d: gap(p, q)})))).filter(t => t.d < 1);
      const after = touch(tail), before = touch(head);
      const one = after.length === 1 ? after[0] : before.length === 1 ? before[0] : null;
      if (!one || gap(tail, head) < 1) { i++; continue; }
      const other = open[one.k].n, atTail = after.length === 1;
      const n = atTail ? join(open[i].n, one.side ? back(other) : other) : join(one.side ? other : back(other), open[i].n);
      open[i] = {...open[i], n};
      open.splice(one.k, 1);
      if (one.k < i) i--;
    }
    return done.concat(open.map(x => ({...x, ...ring(x.n)})));
  }
  // Слишком подробная линия: точки, без которых форма не меняется, уходят.
  function plain(item) {
    if (K.path(item).length <= LONG) return item;
    const pts = K.dense(item).flatMap((part, k) => (k ? part.slice(1) : part));
    for (let eps = .6; eps < 30; eps *= 1.35) {
      let way = K.simplify(pts, eps);
      if (item.z && way.length > 3) way = way.slice(0, -1);
      const made = K.fresh(K.smooth(way, item.z), {z: item.z});
      if (K.path(made).length <= LONG) return made;
    }
    return null;
  }

  function convert(root) {
    if (tag(root) !== 'svg') oops('Это не файл SVG.');
    const {lines, met} = gather(root);
    if (!lines.length) oops(met.image ? 'Внутри этого SVG обычная картинка, а не линии. Нужен файл, где рисунок сделан в векторе.' : met.text ? 'В этом SVG только надпись. Переведите её в кривые и сохраните файл ещё раз.' : 'В этом SVG не нашлось ни одной видимой линии.');
    const all = lines.map(l => ({...K.fresh(l.n, {z: l.z}), pen: l.pen})), box = K.bounds(all), k = SIZE * 2 / Math.max(box.w, box.h);
    if (!Number.isFinite(k)) oops('В этом SVG не нашлось ни одной видимой линии.');
    let list = all.map(x => ({...K.moved(x, p => ({x: (p.x - box.cx) * k, y: (p.y - box.cy) * k})), pen: x.pen * k}));
    list = list.map(x => (x.z ? x : {...x, ...ring(x.n)}));
    // Повторы одной и той же линии не нужны; точка (штрих почти без длины) становится кружком, крошки пропадают.
    const seen = new Set();
    list = list.flatMap(x => {
      const d = K.path(x), b = K.bounds([x]), size = Math.hypot(b.w, b.h);
      if (seen.has(d)) return [];
      seen.add(d);
      if (size >= 10) return [x];
      return x.pen >= 10 && size < 2 ? K.shapes.ring({x: b.cx, y: b.cy}, Math.max(8, x.pen / 2), 0) : [];
    });
    list = sew(list).map(x => plain(K.fresh(x.n, {z: !!x.z}))).filter(Boolean);
    if (list.length < 300) list = list.reduce((kept, x) => (kept.some(y => K.alike(y, x)) ? kept : [...kept, x]), []);      // тень или заливка под той же обводкой
    if (!list.length) oops('Линии в этом SVG слишком мелкие: знак из них не сложится.');
    const notes = [], total = list.length;
    if (total > K.MAX) {
      const size = new Map(list.map(x => [x, K.bulk(x).length])), best = new Set(list.slice().sort((a, b) => size.get(b) - size.get(a)).slice(0, K.MAX));
      list = list.filter(x => best.has(x));
      notes.push(`Рисунок сложный: из ${total} линий взяты ${K.MAX} самых длинных.`);
    }
    if (met.text) notes.push('Надписи не перенесены: их надо заранее перевести в кривые.');
    if (met.image) notes.push('Картинки внутри файла не перенесены.');
    return {strokes: list.map(K.path), note: notes.join(' ')};
  }
  function read(text) {
    const doc = new DOMParser().parseFromString(String(text).trim(), 'image/svg+xml');
    if (!doc.documentElement || doc.querySelector('parsererror')) oops('Это не файл SVG, или он повреждён.');
    return convert(doc.documentElement);
  }

  // ---- Файлы ------------------------------------------------------------------------------------------------------------------
  async function load(file) {
    if (file.size > BIG) oops('Файл слишком большой: для знака хватит простого рисунка до 4 МБ.');
    return read(await file.text());
  }
  const title = file => file.name.replace(/\.[^.]*$/, '').replace(/[_\s-]+/g, ' ').trim().slice(0, 36);
  // Каждый файл — новый знак. Один неудачный файл не мешает остальным: что с ним не так, сказано в конце.
  async function each(files, save) {
    const saved = [], notes = [];
    for (const file of files) {
      try {
        const made = await load(file);
        saved.push(await save({name: E.spare(title(file)), strokes: made.strokes}));
        if (made.note) notes.push(`«${file.name}». ${made.note}`);
      } catch (error) { notes.push(`«${file.name}»: знак не получился. ${error.message}`); }
    }
    return {saved, notes};
  }
  function field(done) {
    const input = document.createElement('input');
    input.type = 'file'; input.accept = '.svg,image/svg+xml'; input.multiple = true; input.hidden = true;
    input.addEventListener('change', () => { const files = [...input.files]; input.value = ''; if (files.length) done(files); });
    return input;
  }
  const pick = done => field(done).click();
  function drop(box, done) {
    box.setAttribute('data-drop-here', '');      // общее окно «Что сделать с файлом?» (files.js) здесь не нужно
    const has = event => event.dataTransfer && [...event.dataTransfer.types].includes('Files');
    box.addEventListener('dragover', event => { if (has(event)) { event.preventDefault(); event.dataTransfer.dropEffect = 'copy'; box.classList.add('is-drop'); } });
    box.addEventListener('dragleave', event => { if (!box.contains(event.relatedTarget)) box.classList.remove('is-drop'); });
    box.addEventListener('drop', event => {
      box.classList.remove('is-drop');
      if (!has(event)) return;
      event.preventDefault();
      if (event.dataTransfer.files.length) done([...event.dataTransfer.files]);
    });
  }

  window.RitualSignSvg = {read, load, each, pick, field, drop, kit: {parse, convert}};
})();
