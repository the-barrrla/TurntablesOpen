/* Редактор картинок рас и классов: «Админка» → «Игра» → «Картинки рас и классов» (templates/admin_art.html, обработчик admin_art в app.py).
   Положение картинки — то же, что читает конструктор героя (character_edit.html, artBox): картинка во всю рамку 3:4
   с object-fit: contain и transform: translate(x%, y%) scale(s). x и y — сдвиг в процентах ширины и высоты рамки,
   s — масштаб (1 — вписана целиком). Сохраняется само: через 0,4 с после последнего движения и сразу при закрытии окна. */
(function () {
  'use strict';
  var CFG = window.ART_EDITOR || {};
  var dlg = document.getElementById('art-dlg');
  if (!dlg) return;
  var S_MIN = 0.2, S_MAX = 4, FRAME_AR = 3 / 4;
  var tiles = [].slice.call(document.querySelectorAll('.art-item'));
  var q = function (s) { return dlg.querySelector(s); };
  var stage = q('.art-stage'), box = q('.art-box'), live = q('.art-live'), range = q('input[type=range]'), pct = q('.art-pct');
  var status = q('.art-status'), title = q('#art-dlg-title'), empty = q('.art-empty'), resetBtn = q('.art-reset'), fileIn = q('.art-file-input');
  var prevBtn = q('.art-prev-tile button'), prevHero = q('.art-prev-hero .pk-art'), undoBtn = q('[data-art-undo]');
  var imgs = [].slice.call(dlg.querySelectorAll('[data-art-img]'));
  var cur = null, st = {x: 0, y: 0, s: 1}, base = null, nat = null;

  var num = function (v, d) { v = parseFloat(v); return isFinite(v) ? v : d; };
  var stateOf = function (li) { return {x: num(li.dataset.x, 0), y: num(li.dataset.y, 0), s: num(li.dataset.s, 1)}; };
  var copy = function (o) { return {x: o.x, y: o.y, s: o.s}; };
  var same = function (a, b) { return a && b && Math.abs(a.x - b.x) < .005 && Math.abs(a.y - b.y) < .005 && Math.abs(a.s - b.s) < .0005; };
  var hasImg = function () { return !!(cur && cur.dataset.url); };
  var tf = function (o) { return 'translate(' + o.x.toFixed(2) + '%, ' + o.y.toFixed(2) + '%) scale(' + o.s.toFixed(3) + ')'; };
  var maskOf = function (li) { var m = /\bmk-\d+\b/.exec(li.querySelector('.pk-art').className); return m ? m[0] : ''; };

  function setStatus(text, kind) { status.textContent = text; status.className = 'art-status' + (kind ? ' ' + kind : ''); }

  // картинка не уходит из рамки целиком: сдвиг не больше половины картинки и половины рамки
  function clamp() {
    st.s = Math.min(S_MAX, Math.max(S_MIN, st.s));
    var lim = Math.min(250, 50 * (st.s + 1));
    st.x = Math.max(-lim, Math.min(lim, st.x));
    st.y = Math.max(-lim, Math.min(lim, st.y));
  }

  function paint() {
    var t = tf(st), on = hasImg();
    imgs.forEach(function (im) { im.style.transform = t; });
    [cur && cur.querySelector('.pk-art img'), prevBtn.querySelector('.pk-art img')].forEach(function (im) { if (im) im.style.transform = t; });
    var p = Math.round(st.s * 100);
    range.value = p; pct.textContent = p + '%';
    range.disabled = !on;
    dlg.querySelectorAll('[data-art-zoom], [data-art-fit]').forEach(function (b) { b.disabled = !on; });
    undoBtn.disabled = !on || same(st, base);
  }

  // размер вокруг точки рамки (ax, ay — проценты от центра рамки), которая остаётся на месте
  function zoomAt(s, ax, ay) {
    if (!hasImg()) return;
    s = Math.min(S_MAX, Math.max(S_MIN, s));
    var k = s / st.s;
    st.x = ax - k * (ax - st.x); st.y = ay - k * (ay - st.y); st.s = s;
    clamp(); paint(); save();
  }
  var zoomBy = function (d) { zoomAt(Math.round(st.s * 100 + d) / 100, 0, 0); };

  function glide() {
    dlg.classList.add('glide');
    clearTimeout(glide.t); glide.t = setTimeout(function () { dlg.classList.remove('glide'); }, 260);
  }
  function fit(kind) {
    if (!hasImg()) return;
    if (kind === 'contain') st = {x: 0, y: 0, s: 1};
    else if (kind === 'center') { st.x = 0; st.y = 0; }
    else if (kind === 'cover') {
      var ar = nat ? nat.w / nat.h : FRAME_AR;
      st = {x: 0, y: 0, s: Math.max(ar / FRAME_AR, FRAME_AR / ar)};
    }
    glide(); clamp(); paint(); save();
  }

  // ---------- сохранение ----------
  function form(li, action) {
    var fd = new FormData();
    fd.set('csrf_token', CFG.csrf); fd.set('kind', CFG.kind || 'races'); fd.set('key', li.dataset.key); fd.set('action', action);
    return fd;
  }
  function post(fd) {
    return fetch(CFG.url, {method: 'POST', body: fd, credentials: 'same-origin'}).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) { return {ok: r.ok, j: j}; });
    });
  }
  var saveT = 0, pending = false;
  function posForm() {
    var fd = form(cur, 'pos');
    fd.set('x', st.x.toFixed(2)); fd.set('y', st.y.toFixed(2)); fd.set('s', st.s.toFixed(3));
    return fd;
  }
  function save() {
    if (!cur) return;
    cur.dataset.x = st.x.toFixed(2); cur.dataset.y = st.y.toFixed(2); cur.dataset.s = st.s.toFixed(3);
    pending = true; clearTimeout(saveT); setStatus('');
    saveT = setTimeout(flush, 400);
  }
  function flush() {
    clearTimeout(saveT);
    if (!pending || !cur) return;
    pending = false;
    var li = cur;
    setStatus('Сохраняю…');
    post(posForm()).then(function (r) {
      if (li === cur) setStatus(r.ok ? '✓ Сохранено' : (r.j.error || 'Не сохранилось'), r.ok ? 'ok' : 'bad');
    }).catch(function () {
      if (li === cur) { pending = true; setStatus('Нет связи — не сохранилось. Подвиньте ещё раз, когда связь вернётся.', 'bad'); }
    });
  }
  // ушли со страницы, не дождавшись сохранения — отправить вдогонку
  window.addEventListener('pagehide', function () {
    if (pending && cur && navigator.sendBeacon) { navigator.sendBeacon(CFG.url, posForm()); pending = false; }
  });

  // ---------- плитки и окно ----------
  function tileImg(li, url) {
    var art = li.querySelector('.pk-art'), im = art.querySelector('img');
    if (!url) { if (im) im.remove(); return; }
    if (!im) { im = document.createElement('img'); im.alt = ''; im.draggable = false; art.appendChild(im); }
    im.src = url; im.style.transform = tf(stateOf(li));
  }
  function applyServer(li, j) {
    li.dataset.url = j.url || '';
    li.dataset.x = j.x || 0; li.dataset.y = j.y || 0; li.dataset.s = j.s || 1;
    li.dataset.custom = j.custom ? '1' : '0';
    li.querySelector('.art-badge').hidden = !j.custom;
    tileImg(li, li.dataset.url);
  }
  function syncPreview() {
    prevBtn.innerHTML = cur.querySelector('.art-open').innerHTML;
    var mk = maskOf(cur), letter = cur.querySelector('.pk-art b').textContent;
    live.className = 'pk-art art-live ' + mk; live.querySelector('b').textContent = letter;
    prevHero.className = 'pk-art ' + mk; prevHero.querySelector('b').textContent = letter;
    var url = cur.dataset.url;
    nat = null;
    imgs.forEach(function (im) {
      im.hidden = !url;
      if (url) { if (im.getAttribute('src') !== url) im.src = url; } else im.removeAttribute('src');
    });
    var li = live.querySelector('img');
    if (url && li.complete && li.naturalWidth) nat = {w: li.naturalWidth, h: li.naturalHeight};
    empty.hidden = !!url;
    q('.art-pick-label').textContent = url ? 'Заменить картинку…' : 'Выбрать картинку…';
    stage.classList.toggle('is-empty', !url);
    resetBtn.hidden = cur.dataset.custom !== '1';
  }
  live.querySelector('img').addEventListener('load', function () { nat = {w: this.naturalWidth, h: this.naturalHeight}; });

  function open(li, fromTile) {
    if (cur && cur !== li) flush();
    cur = li;
    st = stateOf(li); base = copy(st);
    var name = li.querySelector('.pk-name').textContent;
    title.textContent = name;
    stage.setAttribute('aria-label', name + ': картинка в рамке. Стрелки сдвигают, плюс и минус меняют размер, ноль вписывает целиком');
    syncPreview();
    setStatus('');
    stage.classList.remove('touched');
    paint();
    if (!dlg.open) dlg.showModal();
    if (fromTile) { q('.art-dlg-body').scrollTop = 0; stage.focus({preventScroll: true}); }
  }
  tiles.forEach(function (li) {
    li.querySelector('.art-open').addEventListener('click', function () { open(li, true); });
    // файл перетаскивается прямо на плитку: открывается окно этой расы (класса) с новой картинкой
    li.addEventListener('dragover', function (e) { if ([].indexOf.call(e.dataTransfer.types, 'Files') >= 0) { e.preventDefault(); li.classList.add('over'); } });
    li.addEventListener('dragleave', function () { li.classList.remove('over'); });
    li.addEventListener('drop', function (e) {
      li.classList.remove('over');
      var f = e.dataTransfer.files[0]; if (!f) return;
      e.preventDefault(); open(li, true); upload(f);
    });
  });
  dlg.querySelectorAll('[data-art-step]').forEach(function (b) {
    b.addEventListener('click', function () {
      var i = tiles.indexOf(cur), n = tiles.length;
      open(tiles[(i + +b.dataset.artStep + n) % n], false);
    });
  });
  dlg.querySelectorAll('[data-art-close]').forEach(function (b) { b.addEventListener('click', function () { dlg.close(); }); });
  dlg.addEventListener('close', function () {
    flush();
    if (cur) { var b = cur.querySelector('.art-open'); cur = null; b.focus(); }      // после ‹ › страница доезжает до последней расы
  });

  // ---------- файл ----------
  function upload(f) {
    var li = cur;
    if (!li || !f) return;
    if (!/^image\//.test(f.type)) { setStatus('Нужна картинка: JPG, PNG, WebP или GIF.', 'bad'); return; }
    flush();
    var fd = form(li, 'upload'); fd.set('file', f);
    setStatus('Загружаю картинку…'); dlg.classList.add('busy');
    post(fd).then(function (r) {
      dlg.classList.remove('busy');
      if (!r.ok) { if (li === cur) setStatus(r.j.error || 'Не удалось загрузить картинку.', 'bad'); return; }
      applyServer(li, r.j);
      if (li === cur) { st = stateOf(li); base = copy(st); syncPreview(); paint(); setStatus('✓ Картинка заменена', 'ok'); }
    }).catch(function () { dlg.classList.remove('busy'); if (li === cur) setStatus('Нет связи — картинка не загружена.', 'bad'); });
  }
  dlg.querySelectorAll('[data-art-pick]').forEach(function (b) { b.addEventListener('click', function () { fileIn.click(); }); });
  fileIn.addEventListener('change', function () { var f = fileIn.files[0]; fileIn.value = ''; upload(f); });
  dlg.addEventListener('dragover', function (e) { if ([].indexOf.call(e.dataTransfer.types, 'Files') >= 0) { e.preventDefault(); dlg.classList.add('over'); } });
  dlg.addEventListener('dragleave', function (e) { if (e.target === dlg || !dlg.contains(e.relatedTarget)) dlg.classList.remove('over'); });
  dlg.addEventListener('drop', function (e) { dlg.classList.remove('over'); var f = e.dataTransfer.files[0]; if (f) { e.preventDefault(); upload(f); } });
  resetBtn.addEventListener('click', function () {     // срабатывает после удержания (static/motion.js)
    var li = cur; if (!li) return;
    pending = false; clearTimeout(saveT);
    post(form(li, 'reset')).then(function (r) {
      if (!r.ok) { if (li === cur) setStatus(r.j.error || 'Не получилось.', 'bad'); return; }
      applyServer(li, r.j);
      if (li === cur) { st = stateOf(li); base = copy(st); syncPreview(); paint(); setStatus('✓ Исходная картинка', 'ok'); }
    }).catch(function () { if (li === cur) setStatus('Нет связи.', 'bad'); });
  });

  // ---------- размер: ползунок, кнопки (удержание повторяет), подгонка ----------
  range.addEventListener('input', function () { zoomAt(+range.value / 100, 0, 0); });
  dlg.querySelectorAll('[data-art-zoom]').forEach(function (b) {
    var d = +b.dataset.artZoom, t1 = 0, t2 = 0;
    var stop = function () { clearTimeout(t1); clearInterval(t2); };
    b.addEventListener('pointerdown', function (e) {
      if (e.button > 0 || b.disabled) return;
      zoomBy(d); stop();
      t1 = setTimeout(function () { t2 = setInterval(function () { zoomBy(d); }, 70); }, 380);
    });
    ['pointerup', 'pointerleave', 'pointercancel', 'blur'].forEach(function (ev) { b.addEventListener(ev, stop); });
    b.addEventListener('click', function (e) { if (e.detail === 0) zoomBy(d); });     // с клавиатуры
  });
  dlg.querySelectorAll('[data-art-fit]').forEach(function (b) { b.addEventListener('click', function () { fit(b.dataset.artFit); }); });
  undoBtn.addEventListener('click', function () { if (!base) return; st = copy(base); glide(); paint(); save(); });

  // ---------- сцена: мышь, палец, два пальца, колёсико, клавиатура ----------
  var pts = new Map(), g = null;
  function toPct(cx, cy) {
    var r = box.getBoundingClientRect();
    return {x: (cx - r.left - r.width / 2) / r.width * 100, y: (cy - r.top - r.height / 2) / r.height * 100};
  }
  function begin() {
    var p = Array.from(pts.values());
    if (p.length >= 2) {
      var m = toPct((p[0].x + p[1].x) / 2, (p[0].y + p[1].y) / 2);
      g = {pinch: true, d: Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y) || 1, s: st.s, px: (m.x - st.x) / st.s, py: (m.y - st.y) / st.s};
    } else if (p.length === 1) {
      var a = toPct(p[0].x, p[0].y);
      g = {px: a.x - st.x, py: a.y - st.y};
    } else g = null;
  }
  stage.addEventListener('pointerdown', function (e) {
    if (!hasImg() || e.button > 0 || (e.target.closest && e.target.closest('button'))) return;
    stage.setPointerCapture(e.pointerId);
    pts.set(e.pointerId, {x: e.clientX, y: e.clientY});
    stage.classList.add('moving', 'touched');
    begin();
  });
  stage.addEventListener('pointermove', function (e) {
    if (!pts.has(e.pointerId) || !g) return;
    pts.set(e.pointerId, {x: e.clientX, y: e.clientY});
    var p = Array.from(pts.values());
    if (g.pinch && p.length >= 2) {
      var m = toPct((p[0].x + p[1].x) / 2, (p[0].y + p[1].y) / 2);
      st.s = Math.min(S_MAX, Math.max(S_MIN, g.s * Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y) / g.d));
      st.x = m.x - st.s * g.px; st.y = m.y - st.s * g.py;
    } else if (!g.pinch) {
      var a = toPct(p[0].x, p[0].y);
      st.x = a.x - g.px; st.y = a.y - g.py;
    } else return;
    clamp(); paint();
  });
  function up(e) {
    if (!pts.has(e.pointerId)) return;
    pts.delete(e.pointerId);
    if (pts.size) { begin(); return; }      // один палец остался — двигаем дальше без скачка
    g = null; stage.classList.remove('moving'); save();
  }
  stage.addEventListener('pointerup', up);
  stage.addEventListener('pointercancel', up);
  stage.addEventListener('wheel', function (e) {
    if (!hasImg()) return;
    e.preventDefault();
    var dy = e.deltaY * (e.deltaMode === 1 ? 33 : e.deltaMode === 2 ? 400 : 1), a = toPct(e.clientX, e.clientY);
    stage.classList.add('touched');
    zoomAt(st.s * Math.exp(-dy * (e.ctrlKey ? 0.01 : 0.001)), a.x, a.y);      // щипок на тачпаде приходит колёсиком с Ctrl
  }, {passive: false});
  stage.addEventListener('keydown', function (e) {
    if (!hasImg() || e.altKey || e.ctrlKey || e.metaKey) return;
    var k = e.key, step = e.shiftKey ? 10 : 1;
    if (k === 'ArrowLeft') st.x -= step;
    else if (k === 'ArrowRight') st.x += step;
    else if (k === 'ArrowUp') st.y -= step;
    else if (k === 'ArrowDown') st.y += step;
    else if (k === '+' || k === '=') { e.preventDefault(); zoomBy(5); return; }
    else if (k === '-' || k === '_') { e.preventDefault(); zoomBy(-5); return; }
    else if (k === '0') { e.preventDefault(); fit('contain'); return; }
    else return;
    e.preventDefault();
    stage.classList.add('touched');
    clamp(); paint(); save();
  });
})();
