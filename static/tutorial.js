/* Туториал: окошко с заданием и подсветка того, что нужно нажать. Ничего не блокирует — человек всё делает сам.
   Шаг засчитывает сервер (/tutorial/state) или нажатие на нужный элемент (event). Главы — turntables/learn.py.
   Настройки — window.TUT = {ritual, state, step, csrf, skipAfter}. */
(function () {
  'use strict';
  var CFG = window.TUT; if (!CFG) return;
  var st = null, card, ring, timer = null, seek = null, aside = null, bound = null, scrolled = {}, sig = '', skipTimer = null, placed = '';
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); };
  var path = function () { return location.pathname + location.search; };

  function onPage(j) { return !j.page || !j.at || new RegExp(j.at).test(path()); }
  /* «Свёрнуто» помнится между страницами, пока идёт это обучение (как «пауза»), — отдельно для учебной кампании и для
     остальных: в настоящей игре окошко само встаёт значком и не закрывает добычу и кнопки, пока его не развернут. */
  function away() { return !!(st && st.cid && window.LIVE && LIVE.cid && +LIVE.cid !== +st.cid); }
  function minKey() { return 'tut-min:' + st.started + (away() ? ':away' : ''); }
  function minWanted() {
    var v = null; try { v = localStorage.getItem(minKey()); } catch (e) {}
    return v === null ? away() : v === '1';
  }
  function minSet(on) {
    card.classList.toggle('min', on);
    try { localStorage.setItem(minKey(), on ? '1' : '0'); } catch (e) {}
    place(true);
  }
  function minForget() {
    try { Object.keys(localStorage).forEach(function (k) { if (k.indexOf('tut-min:') === 0) localStorage.removeItem(k); }); } catch (e) {}
  }
  // видно ли: содержимое свёрнутого раздела (details) занимает место, но на экране его нет
  function seen(e) {
    if (!e.getClientRects().length) return false;
    for (var d = (e.tagName === 'DETAILS' ? e.parentElement : e).closest('details:not([open])'); d; d = d.parentElement && d.parentElement.closest('details:not([open])')) {
      var head = d.querySelector(':scope > summary');
      if (!head || !head.contains(e)) return false;
    }
    return true;
  }
  function target() {
    if (!st || !st.target || !onPage(st)) return null;
    var list = st.target.split(',');
    for (var i = 0; i < list.length; i++) {
      var all = document.querySelectorAll(list[i].trim());
      for (var k = 0; k < all.length; k++) if (seen(all[k])) return all[k];
    }
    // инструмент Мастера спрятан в меню, вкладке или окне панели — подсвечиваем то, что его открывает (static/gm-tools.js)
    for (i = 0; window.GmTools && i < list.length; i++) {
      all = document.querySelectorAll(list[i].trim());
      for (k = 0; k < all.length; k++) { var door = GmTools.door(all[k]); if (door && seen(door)) return door; }
    }
    return null;
  }
  function build() {
    card = document.createElement('div');
    card.className = 'tut-card'; card.setAttribute('role', 'status'); card.setAttribute('aria-live', 'polite');
    document.body.classList.add('tutorial-running');
    document.body.appendChild(card);
    ring = document.createElement('div');
    ring.className = 'tut-ring'; ring.hidden = true;
    document.body.appendChild(ring);
    card.addEventListener('click', function (e) {
      var b = e.target.closest('[data-tut]');
      if (!b && card.classList.contains('min')) { minSet(false); return; }   // нажали на значок — развернуть
      if (!b) return;
      var a = b.dataset.tut;
      if (a === 'min') { minSet(!card.classList.contains('min')); return; }
      if (a === 'skip-ask') { ask(true); return; }
      if (a === 'skip-no') { ask(false); return; }
      b.disabled = true;
      send(a === 'skip-all' ? {action: 'skip', what: 'all'} : a === 'skip-chapter' ? {action: 'skip', what: 'chapter'} : {action: a, key: st.key})
        .catch(function () { b.disabled = false; });
    });
  }
  function go(url) {
    var u = new URL(url, location.href);
    if (u.pathname + u.search === path()) { if (u.hash) location.hash = u.hash; location.reload(); } else location.href = url;
  }
  function send(data) {
    var fd = new FormData(); fd.set('csrf_token', CFG.csrf); fd.set('path', path());
    Object.keys(data).forEach(function (k) { fd.set(k, data[k]); });
    return fetch(CFG.step, {method: 'POST', body: fd, credentials: 'same-origin'}).then(function (r) {
      if (!r.ok || r.redirected) throw new Error('tutorial ' + r.status);
      return r.json();
    }).then(function (j) {
      if (j.go) { go(j.go); return; }
      var was = st && st.key;
      apply(j);
      // «Дальше» ведёт на другую страницу — открываем её сразу, без лишнего нажатия
      if (data.action === 'next' && j.on && j.key !== was && j.url && !onPage(j)) { location.href = j.url; return; }
      // страница «Отряда» обновится сама (живое обновление); остальные перезагружаем
      if (data.action === 'act') { if (window.livePoll && document.getElementById('live-root')) window.livePoll(true); else location.reload(); }
    });
  }

  /* «Пропустить»: маленькая серая кнопка внизу; появляется не сразу, а через CFG.skipAfter секунд после того, как окошко
     туториала выскочило впервые. Переход на другую страницу отсчёт не начинает заново. */
  function skipLater() {
    var key = 'tut-skip:' + st.started, first = Date.now();
    try { first = +sessionStorage.getItem(key) || first; sessionStorage.setItem(key, first); } catch (e) {}
    var left = first + CFG.skipAfter * 1000 - Date.now();
    clearTimeout(skipTimer);
    if (left <= 0) { card.classList.add('can-skip'); return; }
    skipTimer = setTimeout(function () { card.classList.add('can-skip'); }, left);
  }
  function ask(on) {
    var box = card.querySelector('.tut-skip-ask'), btn = card.querySelector('.tut-skip');
    if (!box) return;
    box.hidden = !on; btn.hidden = on;
    var f = (on ? box : btn.parentNode).querySelector('button'); if (f) f.focus();
    place(true);
  }
  function skipHtml() {
    var all = st.run === 'all';
    return '<div class="tut-foot"><button type="button" class="tut-skip" data-tut="skip-ask">Пропустить</button></div>' +
      '<div class="tut-skip-ask" hidden><p>' + (all ? 'Что пропустить? Всё это остаётся на странице «Обучение» — вернуться можно когда угодно.'
        : 'Выйти из главы? Начать её заново можно на странице «Обучение».') + '</p><div class="tut-btns">' +
      (all && st.next ? '<button type="button" class="btn btn-small btn-ghost" data-tut="skip-chapter">Эту главу</button>' : '') +
      '<button type="button" class="btn btn-small btn-ghost" data-tut="skip-all">' + (all ? 'Всё обучение' : 'Выйти') + '</button>' +
      '<button type="button" class="linkbtn small" data-tut="skip-no">отмена</button></div></div>';
  }
  function render() {
    var here = onPage(st), pct = Math.round(100 * st.i / Math.max(1, st.total - 1)), all = st.run === 'all';
    var h = '<div class="tut-top"><span class="tut-badge">' + (all ? 'Глава ' + st.n + ' из ' + st.chapters + ' · ' : 'Обучение: ') + esc(st.chapter) + '</span>' +
      '<span class="tut-mini" title="Развернуть туториал">🎓 Шаг ' + (st.i + 1) + '/' + st.total + '</span>' +
      '<button type="button" class="tut-x" data-tut="min" title="Свернуть / развернуть" aria-label="Свернуть или развернуть окошко туториала">▾</button></div>' +
      '<div class="tut-bar"><i style="width:' + pct + '%"></i></div>';
    if (st.kind === 'intro') h += '<div class="tut-camp"><span class="tut-sign" aria-hidden="true">' + (st.sign || '') + '</span><span><small>Учебная кампания</small><b>' + esc(st.camp) + '</b></span></div>';
    else h += '<h3>' + esc(st.title) + '</h3>';
    h += '<div class="tut-text">' + st.text + '</div><div class="tut-btns">';
    if (st.kind === 'intro') h += '<button type="button" class="btn btn-small" data-tut="next">Начать главу →</button>';
    else if (st.kind === 'outro') h += st.last ? '<button type="button" class="btn btn-small" data-tut="finish">Закончить</button>'
      : '<button type="button" class="btn btn-small" data-tut="next">Дальше: ' + esc(st.next) + ' →</button>';
    else if (!here) h += st.url ? '<a class="btn btn-small" href="' + esc(st.url) + '">Перейти →</a>' : '';
    else {
      if (st.act) h += '<button type="button" class="btn btn-small" data-tut="act">' + esc(st.act) + '</button>';
      if (st.manual) h += '<button type="button" class="btn btn-small' + (st.act ? ' btn-ghost' : '') + '" data-tut="next">Дальше →</button>';
    }
    if (!CFG.ritual && !st.last) h += '<button type="button" class="linkbtn small tut-pause" data-tut="pause" title="Продолжить можно на странице «Обучение»">пауза</button>';
    h += '</div>' + (st.last ? '' : skipHtml());
    var mini = card.classList.contains('min');
    card.innerHTML = h;
    card.classList.toggle('min', mini);
    card.classList.toggle('tut-intro', st.kind === 'intro');
  }
  function over(a, b) {      // площадь, которую окошко закрывает у цели
    return Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
  }
  function place(again) {
    document.body.style.setProperty('--tutorial-space', (card.offsetHeight + 32) + 'px');
    if (window.Layers && Layers.layout) Layers.layout();      // значки слева внизу (кружок листочков) сразу встают над окошком, без рывка через миг
    var el = target();
    clearTimeout(seek);
    if (!el && st && st.target && onPage(st)) seek = setTimeout(function () { if (st) place(); }, 300);      // цель ещё не нарисована (панель хода приходит позже страницы)
    if (!el || card.classList.contains('hush')) { ring.hidden = true; return; }
    var r = el.getBoundingClientRect();
    // окошко закрывает то, что нужно нажать, — переезжает в другой угол, если там оно мешает меньше
    var now = over(r, card.getBoundingClientRect()), where = st.key + '|' + Math.round(r.top / 24) + '|' + Math.round(r.left / 24);
    if (now && (again || placed !== where)) {
      placed = where;
      card.classList.toggle('alt');
      if (over(r, card.getBoundingClientRect()) >= now) card.classList.toggle('alt');
    }
    ring.hidden = false;
    ring.style.cssText = 'top:' + (r.top - 6) + 'px;left:' + (r.left - 6) + 'px;width:' + (r.width + 12) + 'px;height:' + (r.height + 12) + 'px';
    if (!scrolled[st.key] && (r.top < 60 || r.bottom > innerHeight - 40 || (r.width < innerWidth && (r.left < 0 || r.right > innerWidth)))) {
      scrolled[st.key] = 1;
      el.scrollIntoView({block: r.height > innerHeight * .6 ? 'start' : 'center', inline: 'center', behavior: glide()});
    }
  }
  function glide() { return window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'; }
  // страница дорисовалась: если картинка раздвинула её и цель уехала — возвращаемся к цели; если окошко закрывает цель в обоих
  // углах (телефон) — страница один раз сдвигается, и цель встаёт на свободное место
  function clear() {
    var el = st && target();
    if (!el || ring.hidden) return;
    var r = el.getBoundingClientRect(), c = card.getBoundingClientRect();
    if (r.bottom < 60 || r.top > innerHeight - 40) el.scrollIntoView({block: 'center', inline: 'center', behavior: glide()});
    else if (over(r, c) > .3 * r.width * r.height) window.scrollBy({top: r.top - (card.classList.contains('alt') ? c.bottom + 16 : 72), behavior: glide()});
  }
  function bindEvent() {
    if (bound === st.key) return;
    bound = st.key;
    if (!st.event) return;
    var key = st.key, sel = st.event;
    var h = function (e) {
      if (!e.target.closest(sel) || !st || st.key !== key) return;
      document.removeEventListener('click', h, true);
      var fd = new FormData(); fd.set('csrf_token', CFG.csrf); fd.set('action', 'next'); fd.set('key', key); fd.set('path', path());
      // ссылка уведёт на другую страницу — отправляем так, чтобы запрос не потерялся
      if (navigator.sendBeacon) navigator.sendBeacon(CFG.step, fd); else fetch(CFG.step, {method: 'POST', body: fd, credentials: 'same-origin', keepalive: true});
      setTimeout(poll, 600);
    };
    document.addEventListener('click', h, true);
  }
  function apply(j) {
    if (!j.on) { document.body.classList.remove('tutorial-running'); document.body.style.removeProperty('--tutorial-space'); card.remove(); ring.remove(); clearInterval(timer); clearTimeout(skipTimer); clearTimeout(seek); clearTimeout(aside); st = null; minForget(); return; }
    var first = !st;
    st = j;
    if (first) card.classList.toggle('min', minWanted());
    var s2 = j.key + '|' + onPage(j) + '|' + (j.act || '');
    if (s2 !== sig) { sig = s2; render(); bindEvent(); place(true); clearTimeout(aside); aside = setTimeout(clear, 600); } else place();
    if (first) skipLater();
  }
  function poll() {
    return fetch(CFG.state + '?path=' + encodeURIComponent(path()), {credentials: 'same-origin'}).then(function (r) {
      if (CFG.ritual && r.redirected) { location.replace(r.url); return {on: false}; }
      return r.json();
    }).then(apply).catch(function () {});
  }
  build();
  poll();
  timer = setInterval(poll, 2000);
  // менеджер слоёв (static/layers.js): открылось важное окно — карточка становится значком и не подсвечивает цель
  function hush() {
    var on = !!(window.Layers && Layers.busy());
    if (card.classList.contains('hush') === on) return;
    card.classList.toggle('hush', on);
    if (st) { place(); if (!on) setTimeout(function () { if (st) place(); }, 450); }      // панель хода и строка боя выезжают следом за окном
  }
  document.addEventListener('layers:change', hush);
  hush();
  window.addEventListener('scroll', function () { if (st) place(); }, {passive: true, capture: true});      // и прокрутка внутри панелей
  ['resize', 'hashchange'].forEach(function (ev) { window.addEventListener(ev, function () { if (st) place(); }); });
  document.addEventListener('live:refreshed', function () { if (st) place(); });
  document.addEventListener('toggle', function (e) { if (st && e.target.closest && e.target.closest('.gm-panel')) setTimeout(function () { if (st) place(); }, 200); }, true);      // раскрыли меню инструментов
})();
