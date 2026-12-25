/* Надписи поверх карты: одна и та же строка рисуется в SVG (экран, телевизор, печать, сцена «Отряд в пути») и на холсте (обрывок,
   порванная карта). Правит их Мастер — static/maplabels-edit.js, хранит turntables/map_labels.py.
   Надпись: {t, x, y — середина в долях карты, f — шрифт, s — размер в тысячных ширины карты, c — цвет, h — цвет обводки или '',
   hw — толщина обводки и sp — разрядка в сотых размера, a — наклон, b — изгиб в градусах (больше нуля — горкой), w — жирная, i — курсив, o — видна на столько процентов}. */
window.MapLabels = (() => {
  'use strict';
  const DROP = 0.34;                       // на столько размера основание строки ниже её середины
  const pen = document.createElement('canvas').getContext('2d'), rad = d => (d * Math.PI) / 180, f1 = v => (+v).toFixed(1);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const face = (l, px) => `${l.i ? 'italic ' : ''}${l.w ? 700 : 400} ${px}px ${MapFonts.stack(l.f)}`;
  let uid = 0;

  /* размеры надписи в точках карты шириной W; у изогнутой ещё и дуга: r — радиус по основанию букв, up — горкой, cy — где её центр */
  function box(l, W) {
    const s = (l.s * W) / 1000, n = [...l.t].length, gap = (l.sp * s) / 100;
    pen.font = face(l, 100);
    const w = Math.max(s * 0.3, (pen.measureText(l.t).width * s) / 100 + gap * (n - 1)), out = { s, w, h: s * 1.2, gap, arc: null };
    if (Math.abs(l.b) >= 2 && n > 1) {
      const up = l.b > 0, r = Math.max(w / rad(Math.abs(l.b)), s * (up ? 0.7 : 1.3)), cy = DROP * s + (up ? r : -r);
      out.arc = { r, up, cy, mid: up ? r + DROP * s : r - DROP * s, half: Math.min(w / r / 2, Math.PI * 0.98) };
    }
    return out;
  }
  /* точка на дуге: t — угол от середины, r — радиус */
  const on = (q, t, r) => [r * Math.sin(t), q.up ? q.cy - r * Math.cos(t) : q.cy + r * Math.cos(t)];

  function one(l, W, H, cls) {
    const m = box(l, W), q = m.arc, ink = `font-family="${esc(MapFonts.stack(l.f))}" font-size="${f1(m.s)}" font-weight="${l.w ? 700 : 400}"${l.i ? ' font-style="italic"' : ''} letter-spacing="${f1(m.gap)}" fill="${esc(l.c)}"` +
      (l.h && l.hw ? ` stroke="${esc(l.h)}" stroke-width="${f1((l.hw * m.s) / 100)}" stroke-linejoin="round" paint-order="stroke"` : '') + ' text-anchor="middle"';
    let body;
    if (q) {
      const id = 'ml-arc-' + ++uid, t = Math.min(Math.PI * 0.995, q.half + 0.35), a = on(q, -t, q.r), b = on(q, t, q.r), at = q.r * t + m.gap / 2;
      body = `<path id="${id}" fill="none" d="M${f1(a[0])} ${f1(a[1])}A${f1(q.r)} ${f1(q.r)} 0 ${t > Math.PI / 2 ? 1 : 0} ${q.up ? 1 : 0} ${f1(b[0])} ${f1(b[1])}"/><text ${ink}><textPath href="#${id}" startOffset="${f1(at)}">${esc(l.t)}</textPath></text>`;
    } else body = `<text x="${f1(m.gap / 2)}" y="${f1(DROP * m.s)}" ${ink}>${esc(l.t)}</text>`;
    return `<g class="ml${cls ? ' ' + cls : ''}" transform="translate(${f1(l.x * W)} ${f1(l.y * H)}) rotate(${l.a})"${l.o < 100 ? ` opacity="${l.o / 100}"` : ''}>${body}</g>`;
  }
  const svg = (rows, W, H) => rows.map(l => one(l, W, H, l.hidden ? 'off' : '')).join('');

  /* на холст, где точка карты (0, 0) уже в начале координат, а масштаб — точки картинки шириной W */
  function paint(c, rows, W, H) {
    for (const l of rows) {
      const m = box(l, W), q = m.arc, edge = l.h && l.hw;
      c.save();
      c.translate(l.x * W, l.y * H); c.rotate(rad(l.a)); c.globalAlpha = l.o / 100;
      c.font = face(l, m.s); c.textAlign = 'center'; c.textBaseline = 'alphabetic'; c.lineJoin = 'round'; c.fillStyle = l.c; c.strokeStyle = l.h || l.c; c.lineWidth = (l.hw * m.s) / 100;
      const ch = [...l.t], bits = [];
      if (!q && !m.gap) bits.push([l.t, 0, DROP * m.s, 0]);
      else {
        let run = '', was = 0;
        ch.forEach((g, i) => { run += g; const now = c.measureText(run).width, s = (was + now) / 2 + i * m.gap - m.w / 2; was = now; if (q) { const t = s / q.r, p = on(q, t, q.r); bits.push([g, p[0], p[1], q.up ? t : -t]); } else bits.push([g, s, DROP * m.s, 0]); });
      }
      for (const how of edge ? ['strokeText', 'fillText'] : ['fillText']) for (const [g, x, y, t] of bits) { c.save(); c.translate(x, y); c.rotate(t); c[how](g, 0, 0); c.restore(); }
      c.restore();
    }
  }

  const ready = rows => MapFonts.load(rows.map(l => l.f)), got = new Set();        // got — шрифты, которые уже пришли
  const node = markup => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); s.innerHTML = markup; return s.firstChild; }, bones = n => [...n.querySelectorAll('*')].map(q => q.localName).join();
  /* узел правим на месте: вставка нового заставляет браузер заново разметить все тексты карты, а смена свойств — только этот */
  function tune(a, b) {
    if (a.nodeType === 3) { if (a.data !== b.data) a.data = b.data; return; }
    for (const { name, value } of [...b.attributes]) if (name !== 'id' && name !== 'href' && a.getAttribute(name) !== value) a.setAttribute(name, value);
    for (const { name } of [...a.attributes]) if (!b.hasAttribute(name)) a.removeAttribute(name);
    a.childNodes.forEach((n, i) => tune(n, b.childNodes[i]));
  }
  const redo = (old, l, W, H) => { const n = node(svg([l], W, H)); if (bones(old) === bones(n)) tune(old, n); else old.replaceWith(n); };
  /* слой надписей на странице: рисуем сразу, а когда шрифты дойдут, ещё раз — ширина букв изменится. Слой помнит, что на нём нарисовано,
     и меняет только то, что изменилось: Мастер двигает одну надпись, остальные сотни стоят как стояли */
  function show(el, rows, W, H) {
    const was = el._ml, now = (el._ml = { size: W + ' ' + H, keys: rows.map(l => JSON.stringify(l)) }), wait = new Set(rows.map(l => l.f).filter(f => !got.has(f)));
    if (was && was.size === now.size && was.keys.length === rows.length && el.children.length === rows.length) now.keys.forEach((k, i) => k !== was.keys[i] && redo(el.children[i], rows[i], W, H));
    else el.innerHTML = svg(rows, W, H);
    if (wait.size) ready(rows).then(() => { wait.forEach(f => document.fonts.check(`30px ${MapFonts.stack(f)}`, 'Я') && got.add(f)); if (el._ml && el._ml.size === now.size && el.children.length === rows.length) rows.forEach((l, i) => wait.has(l.f) && el._ml.keys[i] === now.keys[i] && redo(el.children[i], l, W, H)); });
  }
  /* слои из разметки: <svg data-map-labels='{rows, fonts}' viewBox> — телевизор (templates/_tv_body.html) */
  function mount() {
    document.querySelectorAll('svg[data-map-labels]').forEach(el => {
      if (el._ml) return;
      const d = JSON.parse(el.dataset.mapLabels), v = el.viewBox.baseVal;
      MapFonts.add(d.fonts); show(el, d.rows, v.width, v.height);
    });
  }
  document.addEventListener('live:refreshed', mount);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount); else mount();
  return { box, on, one, svg, paint, ready, show, mount };
})();
