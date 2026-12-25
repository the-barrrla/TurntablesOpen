/* Обрывок карты в руки игрокам (templates/_map_extra.html, turntables/map_extra.py): Мастер обводит кусок карты, выбирает край и
   стиль, и готовая картинка уходит в материалы кампании — сразу с показом или на потом. Работает поверх window.CampMap. */
(() => {
  'use strict';
  const CM = window.CampMap, dlg = document.getElementById('cm-scrap');
  if (!CM || !CM.admin || !dlg) return;
  const wrap = CM.wrap, stage = wrap.querySelector('.cm-stage'), url = JSON.parse(wrap.dataset.urls).scrap, form = dlg.querySelector('form'), cv = dlg.querySelector('[data-ms-cv]');
  const box = Object.assign(document.createElement('div'), { className: 'cm-frame', hidden: true });
  CM.world.append(box);
  let on = false, from = null, area = null, want = null, edge = 'torn', seed = 1, turn = 0, src = null;
  CM.grabs.push(() => on);

  /* ---------- рамка на карте ---------- */
  const at = e => {
    const r = CM.world.getBoundingClientRect(), k = v => Math.max(0, Math.min(1, v));
    return [k((e.clientX - r.left) / r.width), k((e.clientY - r.top) / r.height)];
  };
  const show = () => {
    box.hidden = !area;
    if (area) Object.assign(box.style, { left: area[0] * 100 + '%', top: area[1] * 100 + '%', width: (area[2] - area[0]) * 100 + '%', height: (area[3] - area[1]) * 100 + '%' });
  };
  function start(o) {                                                      // o — рамка для другого дела: {ratio, text, done(area)}, static/maplinks.js
    want = o && o.done ? o : null;
    on = true; area = from = null; show();
    CM.setMode('view');
    stage.classList.add('picking');
    stage.scrollIntoView({ block: 'center', behavior: 'instant' });
    CM.hint((want ? want.text : 'Обведите кусок карты, который попадёт к игрокам.') + ' <button type="button" class="linkbtn" data-ms-off>Отмена</button>', true);
  }
  function stop() {
    on = false; from = null; area = null; show();
    stage.classList.remove('picking');
    CM.hint('', false);
  }
  const fingers = new Set();
  stage.addEventListener('pointerdown', e => {
    if (!on || e.button || e.target.closest('.cm-tools, .cm-zoom, .cm-hint')) return;
    fingers.add(e.pointerId);
    from = fingers.size > 1 ? null : at(e);
    area = null; show();
  });
  stage.addEventListener('pointermove', e => {
    if (!on || !from) return;
    const p = at(e);
    if (want && want.ratio) {                                              // пропорции заданы: от точки нажатия в сторону пальца, не выходя за карту
      const sx = p[0] < from[0], sy = p[1] < from[1], k = Math.min(Math.max(Math.abs(p[0] - from[0]), Math.abs(p[1] - from[1])), sx ? from[0] : 1 - from[0], sy ? from[1] : 1 - from[1]);
      p[0] = from[0] + (sx ? -k : k); p[1] = from[1] + (sy ? -k : k);
    }
    area = [Math.min(from[0], p[0]), Math.min(from[1], p[1]), Math.max(from[0], p[0]), Math.max(from[1], p[1])];
    show();
  });
  const up = e => {
    fingers.delete(e.pointerId);
    if (!on || !from) return;
    from = null;
    if (e.type === 'pointercancel' || !area || area[2] - area[0] < 0.03 || (area[3] - area[1]) * CM.H < 0.03 * CM.W) { area = null; return show(); }
    want ? want.done(area) : open();
  };
  addEventListener('pointerup', up); addEventListener('pointercancel', up);
  document.addEventListener('click', e => {
    if (e.target.closest('[data-ms-start]')) { const d = e.target.closest('details'); if (d) d.open = false; start(); }
    if (e.target.closest('[data-ms-off]')) stop();
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && on && !dlg.open) stop(); });

  CM.frame = start; CM.unframe = stop;

  /* меню «⋯» у нижнего края экрана: подвинуть страницу так, чтобы оно было видно целиком */
  const more = wrap.querySelector('.cm-more');
  if (more) more.addEventListener('toggle', () => more.open && setTimeout(() => more.querySelector('.dropdown').scrollIntoView({ block: 'nearest' }), 60));

  const hide = wrap.querySelector('[data-cm-hide]');                       // «Скрыть название от игроков»: поле «что они видят» нужно только с галочкой
  if (hide) hide.addEventListener('change', () => { wrap.querySelector('[data-cm-alias]').hidden = !hide.checked; });

  /* ---------- сам обрывок ---------- */
  const tear = pic => Tear.scrap(cv, pic, { edge, seed });                  // сам край и бумага — static/tear.js
  async function cut() {                                                   // кусок карты: нарисованную рисуем заново крупно, загруженную вырезаем
    const [a, b, c, d] = area, style = form.elements.style, now = ++turn, w = (c - a) * CM.W, h = (d - b) * CM.H, big = 1500 / Math.max(w, h), out = document.createElement('canvas');
    dlg.classList.add('busy');
    if (style && window.WorldPaint) {
      const world = await WorldPaint.world();
      await MAPS.fonts(style.value, world);
      if (now !== turn) return;
      const U = MAP.MW, V = MAP.MH, k = Math.min(6, 1500 / Math.max((c - a) * U, (d - b) * V));
      new MAPS.View(out, { S: k, x0: a * U, y0: b * V, w: (c - a) * U, h: (d - b) * V, season: CM.data().drawn.season, opt: { decor: 0 } }).set(world, style.value);
    } else {
      const im = wrap.querySelector('.cm-img');
      await im.decode();
      const kx = im.naturalWidth / CM.W, ky = im.naturalHeight / CM.H, k = Math.min(big, 1.6);
      out.width = w * k; out.height = h * k;
      out.getContext('2d').drawImage(im, a * CM.W * kx, b * CM.H * ky, w * kx, h * ky, 0, 0, out.width, out.height);
    }
    const words = CM.data().labels.rows.filter(l => !l.hidden);               // надписи Мастера, кроме тех, что видит только он
    if (words.length) {
      await MapLabels.ready(words);
      const x = out.getContext('2d'), k = out.width / w;
      x.setTransform(k, 0, 0, k, -a * CM.W * k, -b * CM.H * k); MapLabels.paint(x, words, CM.W, CM.H); x.setTransform(1, 0, 0, 1, 0, 0);
    }
    if (now !== turn) return;
    src = out; tear(out);
    dlg.classList.remove('busy');
  }
  function open() {
    const c = [(area[0] + area[2]) / 2, (area[1] + area[3]) / 2], n = CM.data().places.filter(p => p.x > area[0] && p.x < area[2] && p.y > area[1] && p.y < area[3])
      .sort((a, b) => Math.hypot(a.x - c[0], a.y - c[1]) - Math.hypot(b.x - c[0], b.y - c[1])).find(p => !p.hidden);
    seed = 1 + Math.floor(Math.random() * 1e6);
    form.title.value = 'Обрывок карты' + (n ? ': ' + n.title : '');
    if (form.elements.style) form.elements.style.value = CM.data().drawn.style;
    cv.width = Math.round(600 * Math.min(1, ((area[2] - area[0]) * CM.W) / ((area[3] - area[1]) * CM.H))) || 300; cv.height = Math.round((cv.width * (area[3] - area[1]) * CM.H) / ((area[2] - area[0]) * CM.W)) || 200;
    dlg.showModal();
    who();
    cut().catch(() => { dlg.classList.remove('busy'); Toast.error('Кусок карты не нарисовался. Попробуйте ещё раз.'); });
  }
  const who = () => { form.querySelector('[data-ms-show]').disabled = !form.querySelector('[name=uid]:checked'); };
  form.addEventListener('change', e => { if (e.target.name === 'style') cut(); if (e.target.name === 'uid') who(); });
  form.addEventListener('click', e => {
    const b = e.target.closest('[data-ms-edge]');
    if (!b) return;
    edge = b.dataset.msEdge;
    form.querySelectorAll('[data-ms-edge]').forEach(q => q.setAttribute('aria-pressed', q === b));
    if (src) tear(src);
  });
  let again = false;
  form.querySelector('[data-ms-again]').onclick = () => { again = true; dlg.close(); };
  dlg.addEventListener('close', () => { turn++; src = null; if (again) { again = false; start(); } else stop(); });
  async function send(now) {
    if (!src) return;
    const f = new FormData(), all = form.querySelectorAll('[name=uid]'), some = form.querySelectorAll('[name=uid]:checked');
    f.append('csrf_token', wrap.dataset.csrf);
    f.append('title', form.title.value);
    f.append('file', await new Promise(ok => cv.toBlob(ok, 'image/webp', 0.92)), 'map.webp');
    if (now) {
      f.append('show', '1'); f.append('until_closed', '1'); f.append('audience', some.length < all.length ? 'some' : 'all');
      some.forEach(q => f.append('uid', q.value));
    }
    form.querySelectorAll('button').forEach(b => (b.disabled = true));
    const j = await fetch(url, { method: 'POST', body: f, headers: { 'X-Requested-With': 'fetch' } }).then(r => r.json()).catch(() => ({ ok: false, error: 'Нет связи с сайтом.' }));
    form.querySelectorAll('button').forEach(b => (b.disabled = false));
    if (!j.ok) return Toast.error(j.error || 'Не получилось.');
    dlg.close();
    Toast.ok(now ? 'Обрывок у игроков. Он лежит и в «Материалах».' : 'Обрывок лежит в «Материалах».');
  }
  form.addEventListener('submit', e => { e.preventDefault(); send(true); });
  form.querySelector('[data-ms-keep]').onclick = () => send(false);
})();
