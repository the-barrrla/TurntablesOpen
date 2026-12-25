/* Инструменты «За ширмой Мастера» (turntables/gm_tools.py, templates/_gm_tools.html): «Вид», вкладки, полки на телефоне,
   булавки и поиск в окне «Все инструменты». Всё через document: живое обновление перерисовывает панель целиком.
   Вид и булавки хранит сервер (одни на всех устройствах), открытый раздел — cookie gmt_part этого устройства: сервер сразу
   рисует нужный раздел, и при обновлении страницы он не прыгает.
   GmTools.door(el) — что нажать, чтобы увидеть спрятанный инструмент (меню, вкладку, полку, «Все инструменты»): для уроков. */
(function () {
  'use strict';
  var doc = document;
  function all(sel, root) { return [].slice.call((root || doc).querySelectorAll(sel)); }
  function panel() { return doc.querySelector('.gm-panel'); }
  function part(v) { doc.cookie = 'gmt_part=' + v + ';path=/;max-age=31536000;samesite=lax' + (location.protocol === 'https:' ? ';secure' : ''); }
  function fail() { if (window.Toast) Toast.error('Не удалось сохранить. Обновите страницу.'); }
  function post(url, data) {
    var fd = new FormData(), csrf = doc.querySelector('#gmt-view input[name=csrf_token]');
    fd.set('csrf_token', csrf ? csrf.value : '');
    Object.keys(data).forEach(function (k) { fd.set(k, data[k]); });
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { if (!r.ok || r.redirected) throw r.status; return r.json(); });
  }

  /* ---------- «Вид» ---------- */
  // меняются только шапка и инструменты: начатая заметка и карточки ниже остаются как есть
  function redraw() {
    return fetch(location.href, {credentials: 'same-origin'}).then(function (r) { if (!r.ok) throw r.status; return r.text(); }).then(function (html) {
      var fresh = new DOMParser().parseFromString(html, 'text/html').querySelector('.gm-panel'), now = panel();
      if (!fresh || !now) throw 0;
      ['.party-command-head', '.party-gm-actions'].forEach(function (s) { now.querySelector(s).replaceWith(doc.importNode(fresh.querySelector(s), true)); });
      var acts = now.querySelector('.party-gm-actions'); acts.classList.add('gmt-in');
      setTimeout(function () { acts.classList.remove('gmt-in'); }, 400);
      var sum = now.querySelector('#gmt-view > summary'); if (sum) sum.focus({preventScroll: true});
    });
  }
  doc.addEventListener('submit', function (e) {
    var f = e.target.closest && e.target.closest('[data-gmt-view]'), b = e.submitter;
    if (!f || !b || !window.fetch) return;
    e.preventDefault();
    var menu = f.closest('details');
    if (b.getAttribute('aria-pressed') === 'true') { menu.open = false; return; }
    if (f.dataset.busy) return;
    f.dataset.busy = '1';
    var was = f.querySelector('[aria-pressed="true"]');
    all('.gmt-vw', f).forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
    post(f.action, {view: b.value}).then(redraw).catch(function () {
      delete f.dataset.busy; b.setAttribute('aria-pressed', 'false'); if (was) was.setAttribute('aria-pressed', 'true'); fail();
    }).then(function () { menu.open = false; });
  });

  /* ---------- вкладки, полки, булавки ---------- */
  function tab(b) {
    var box = b.closest('.gm-tools'), n = b.dataset.gmtTab;
    all('[data-gmt-tab]', box).forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
    all('[data-gmt-part]', box).forEach(function (x) { x.hidden = x.dataset.gmtPart !== n; });
    part(n);
  }
  function shelf(b) {
    var open = b.getAttribute('aria-expanded') !== 'true';
    all('[data-gmt-shelf]', b.closest('.gmt-shelves')).forEach(function (x) {
      var on = x === b && open; x.setAttribute('aria-expanded', on ? 'true' : 'false'); x.parentNode.classList.toggle('open', on);
    });
    part(open ? b.dataset.gmtShelf : '-');
  }
  // счётчик на «Все инструменты»: сколько ждёт в кнопках, которых нет в строке
  function rest(p) {
    var btn = p.querySelector('.gmt-all'), n = 0, c = btn.querySelector('.gm-count');
    all('.gmt-q[hidden] .gm-count', p).forEach(function (x) { n += +x.dataset.n || 0; });
    if (!n) { if (c) c.remove(); return; }
    if (!c) { c = doc.createElement('span'); c.className = 'gm-count'; btn.appendChild(c); }
    c.dataset.n = c.textContent = n; c.setAttribute('aria-label', ', ждут: ' + n);
  }
  function pin(b) {
    var p = panel(), on = b.getAttribute('aria-pressed') !== 'true', q = p.querySelector('.gmt-q[data-gmt="' + b.dataset.gmtPin + '"]');
    function put(v) { b.setAttribute('aria-pressed', v ? 'true' : 'false'); q.hidden = !v; if (v) q.parentNode.insertBefore(q, q.parentNode.querySelector('.gmt-q[hidden]')); rest(p); }
    put(on); b.disabled = true;
    post(b.closest('dialog').dataset.url, {pin: b.dataset.gmtPin, on: on ? '1' : '0'}).catch(function () { put(!on); fail(); })
      .then(function () { b.disabled = false; b.focus({preventScroll: true}); });
  }
  doc.addEventListener('click', function (e) {
    var t = e.target.closest && e.target.closest('[data-gmt-tab], [data-gmt-shelf], [data-gmt-pin]'); if (!t) return;
    if (t.hasAttribute('data-gmt-tab')) tab(t); else if (t.hasAttribute('data-gmt-shelf')) shelf(t); else pin(t);
  });
  // нажали инструмент в меню или в окне: они закрываются раньше, чем откроется окно инструмента, и после него фокус вернётся
  // на кнопку меню, а не в никуда. Прочие обработчики нажатия идут следом как обычно
  doc.addEventListener('click', function (e) {
    var t = e.target.closest && e.target.closest('.gm-panel .gmt-it'); if (!t || t.disabled) return;
    var menu = t.closest('details.menu'), dlg = t.closest('dialog');
    if (menu) { menu.querySelector('summary').focus({preventScroll: true}); menu.open = false; }
    if (dlg && dlg.open) dlg.close();
  }, true);

  // на телефоне и планшете окно не должно сразу поднимать клавиатуру: поиск ждёт касания (окно к этому мигу уже открыл live.js)
  doc.addEventListener('click', function (e) {
    if (e.target.closest && e.target.closest('.gmt-all') && matchMedia('(pointer: coarse)').matches) doc.getElementById('gmt-dlg-t').focus({preventScroll: true});
  });

  /* ---------- поиск: с начала любого слова названия и пояснения ---------- */
  function find(dlg, v) {
    v = v.trim().toLowerCase().replace(/ё/g, 'е');
    var any = false;
    all('.gmt-row', dlg).forEach(function (r) { r.hidden = !!v && (' ' + r.dataset.find.replace(/ё/g, 'е')).indexOf(' ' + v) < 0; });
    all('.gmt-cols > section', dlg).forEach(function (s) { s.hidden = !s.querySelector('.gmt-row:not([hidden])'); any = any || !s.hidden; });
    dlg.querySelector('.gmt-none').hidden = any;
  }
  doc.addEventListener('input', function (e) { if (e.target.matches && e.target.matches('[data-gmt-find]')) find(e.target.closest('dialog'), e.target.value); });
  doc.addEventListener('keydown', function (e) {      // Enter в поиске открывает первый найденный
    if (e.key !== 'Enter' || !e.target.matches || !e.target.matches('[data-gmt-find]')) return;
    e.preventDefault();
    var b = e.target.value.trim() && e.target.closest('dialog').querySelector('.gmt-row:not([hidden]) .gmt-it:not(:disabled)'); if (b) b.click();
  });
  doc.addEventListener('close', function (e) { if (e.target.id === 'gmt-dlg') { var f = e.target.querySelector('[data-gmt-find]'); f.value = ''; find(e.target, ''); } }, true);

  window.GmTools = {door: function (el) {
    if (!el.closest('.gm-panel')) return null;
    var menu = el.closest('details.menu:not([open])'), p = el.closest('[data-gmt-part][hidden]'), s = el.closest('.gmt-shelf'), d = el.closest('dialog');
    return menu ? menu.querySelector('summary') : p ? doc.querySelector('[data-gmt-tab="' + p.dataset.gmtPart + '"]')
      : s ? s.querySelector('[data-gmt-shelf]') : (d && d.id === 'gmt-dlg') || el.matches('.gmt-q[hidden]') ? doc.querySelector('.gmt-all') : null;
  }};
})();
