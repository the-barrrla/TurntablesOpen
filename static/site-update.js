/* Обновление сайта прямо с сайта — только Мастеру и только когда сайт запущен окном запуска (turntables/site_update.py).
   Сервер сам раз в 3,5 минуты смотрит, не вышла ли новая версия. Если вышла: зелёный «!» на кнопке «Перезапустить сайт»
   и окошко «Обновление доступно» вверху, в стопке сообщений. «Обновить» — сайт скачивает архив (полоска), перезапускается,
   окно запуска меняет файлы, страница ждёт и обновляется сама; после этого покажется «Что нового».
   «Позже» — окошко не всплывает 12 часов (значок остаётся, нажатие на кнопку открывает окошко снова). */
(function () {
  var C = window.SITE_UPDATE;
  if (!C || !C.state) return;
  var LATER = 'tt-update-later', FAILED = 'tt-update-failed-seen';
  var state = C.state, card = null, busy = false;
  var btn = document.getElementById('restart-site');

  function store(key, val) { try { if (val === undefined) return JSON.parse(localStorage.getItem(key) || 'null'); localStorage.setItem(key, JSON.stringify(val)); } catch (e) { return null; } }
  function later() { var s = store(LATER); return !!(s && s.v === state.version && s.until > Date.now()); }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function icon(name) { return window.ic ? window.ic(name) : ''; }
  // мегабайты: до 10 МБ — с одним знаком после запятой
  function mb(bytes, scale) { var v = Math.max((bytes || 0) / 1048576, bytes > 0 ? 0.1 : 0); return (scale || 0) < 10 * 1048576 ? v.toFixed(1).replace('.', ',') : String(Math.round(v)); }
  function plural(n, one, few, many) { var a = n % 10, b = n % 100; return a === 1 && b !== 11 ? one : a >= 2 && a <= 4 && (b < 12 || b > 14) ? few : many; }

  /* ---------- значок на кнопке ---------- */
  function mark() {
    if (!btn) return;
    var badge = btn.querySelector('.upd-alert');
    if (state.available) {
      if (!badge) { badge = el('i', 'upd-alert', '!'); badge.setAttribute('aria-hidden', 'true'); btn.appendChild(badge); }
      btn.dataset.update = state.version;
      btn.setAttribute('data-tip', 'Обновление доступно|' + state.title + ': нажмите, чтобы посмотреть и обновить');
      btn.setAttribute('aria-label', 'Обновление доступно: ' + state.title);
    } else if (badge) {
      badge.remove(); delete btn.dataset.update;
      btn.setAttribute('data-tip', 'Перезапустить сайт|если что-то зависло');
      btn.setAttribute('aria-label', 'Перезапустить сайт');
    }
  }

  /* ---------- окошко ---------- */
  function stack() {
    var box = document.getElementById('toasts');
    if (!box) { box = el('div', 'toasts'); box.id = 'toasts'; box.setAttribute('aria-live', 'polite'); document.body.appendChild(box); }
    return box;
  }
  function close(snooze) {
    if (busy || !card) return;
    if (snooze) store(LATER, {v: state.version, until: Date.now() + 12 * 3600e3});
    var c = card; card = null;
    c.classList.add('out');
    var reduce = matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('fx-reduced');
    setTimeout(function () { c.remove(); }, reduce ? 0 : 320);
  }
  function open() {
    if (!state.available) return;
    if (card) { card.classList.remove('upd-nudge'); void card.offsetWidth; card.classList.add('upd-nudge'); return; }
    card = el('section', 'upd-offer');
    card.setAttribute('role', 'dialog'); card.setAttribute('aria-labelledby', 'upd-offer-title');
    var head = el('div', 'upd-offer-head');
    var ico = el('span', 'upd-offer-ic'); ico.innerHTML = icon('u-download'); head.appendChild(ico);
    var h = el('h2', 'upd-offer-title', 'Обновление доступно'); h.id = 'upd-offer-title'; head.appendChild(h);
    head.appendChild(el('span', 'upd-offer-ver', state.title));
    var x = el('button', 'fb-x upd-offer-x', '×'); x.type = 'button'; x.setAttribute('aria-label', 'Закрыть'); x.onclick = function () { close(true); };
    head.appendChild(x);
    card.appendChild(head);

    var items = state.items || [], SHOW = 4;
    if (items.length) {
      var ul = el('ul', 'upd-offer-items');
      items.slice(0, SHOW).forEach(function (it) {
        if (typeof it === 'string') it = {text: it, more: []};
        var li = el('li', null, it.text);
        if (it.more && it.more.length) {          // общий пункт: подробности — подсказкой (static/tips.js), как на странице «Обновления»
          li.className = 'upd-more'; li.tabIndex = 0; li.setAttribute('data-tip-card', '');
          var src = el('span', 'tip-card-src'); src.hidden = true;
          var box = el('span', 'upd-tip'), sub = el('ul');
          it.more.forEach(function (m) { sub.appendChild(el('li', null, m)); });
          box.appendChild(sub); src.appendChild(box); li.appendChild(src);
        }
        ul.appendChild(li);
      });
      card.appendChild(ul);
      if (items.length > SHOW) {
        var rest = items.length - SHOW;
        card.appendChild(el('p', 'upd-offer-more', 'и ещё ' + rest + ' ' + plural(rest, 'пункт', 'пункта', 'пунктов')));
      }
    }
    var note = (state.size ? 'Размер обновления: ' + mb(state.size, state.size) + ' МБ. ' : '') + 'Данные в /data не изменятся.';
    card.appendChild(el('p', 'upd-offer-note', note));
    var bar = el('div', 'upd-offer-bar'); bar.hidden = true; bar.appendChild(el('i'));
    bar.setAttribute('role', 'progressbar'); bar.setAttribute('aria-valuemin', '0'); bar.setAttribute('aria-valuemax', '100');
    card.appendChild(bar);
    card.appendChild(el('p', 'upd-offer-status')).setAttribute('aria-live', 'polite');
    var row = el('div', 'row upd-offer-btns');
    var go = el('button', 'btn upd-offer-go', 'Обновить'); go.type = 'button'; go.onclick = start;
    var no = el('button', 'btn btn-ghost', 'Позже'); no.type = 'button'; no.onclick = function () { close(true); };
    row.appendChild(go); row.appendChild(no);
    card.appendChild(row);
    stack().prepend(card);
    card.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(true); });
  }

  /* ---------- «Обновить»: скачивание, перезапуск, ожидание ---------- */
  function show(text, pct) {
    if (!card) return;
    card.querySelector('.upd-offer-status').textContent = text;
    var bar = card.querySelector('.upd-offer-bar');
    bar.hidden = pct == null;
    if (pct != null) { bar.firstChild.style.width = pct + '%'; bar.setAttribute('aria-valuenow', String(pct)); }
  }
  function fail(why) {
    busy = false;
    if (card) { card.classList.remove('upd-busy'); show('', null); }
    if (window.Toast) Toast.error('Обновить не вышло: ' + why + '. Сайт работает в прежней версии.');
  }
  function start() {
    if (busy) return;
    busy = true; card.classList.add('upd-busy');
    show(state.kind === 'git' ? 'Скачиваю изменения…' : 'Начинаю скачивать…', state.kind === 'git' ? null : 0);
    fetch(C.start, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/x-www-form-urlencoded', 'X-Requested-With': 'fetch'},
                    body: 'csrf_token=' + encodeURIComponent(C.csrf)})
      .then(function (r) { return r.json(); })
      .then(function (j) { if (!j.ok) return fail(j.error || 'сайт отказался'); poll(); })
      .catch(function () { fail('нет связи с сайтом'); });
  }
  function poll() {
    fetch(C.status, {cache: 'no-store', credentials: 'same-origin'})
      .then(function (r) { return r.json(); })
      .then(function (s) {
        var p = s.progress || {};
        if (p.state === 'error') return fail(p.error || 'ошибка при скачивании');
        if (p.state === 'ready') return installing();
        var pct = p.total ? Math.floor(100 * p.done / p.total) : 0;
        show('Скачано ' + pct + '%: ' + mb(p.done, p.total) + ' из ' + mb(p.total, p.total) + ' МБ', pct);
        setTimeout(poll, 700);
      })
      .catch(installing);     // сайт уже выключился: значит, всё скачано и окно запуска меняет файлы
  }
  function installing() {
    show('Скачано. Ставлю новую версию: сайт перезапустится, страница обновится сама.', state.kind === 'git' ? null : 100);
    var t0 = Date.now(), hinted = false;
    function again() {
      var waited = Date.now() - t0;
      if (!hinted && waited > 90000) { hinted = true; show('Ещё ставится… Если долго, загляните в окно Turntables: там видно, что происходит.', null); }
      if (waited > 15 * 60000) return fail('сайт так и не ответил, посмотрите, что пишет окно Turntables');
      setTimeout(wait, 1500);
    }
    function wait() {
      fetch(C.status, {cache: 'no-store', credentials: 'same-origin'}).then(function (r) {
        if (r.status >= 500) return again();
        return r.json().then(function (s) {
          if (s.progress && s.progress.state) return again();   // ещё старый сайт, не успел выключиться
          location.reload();
        }, function () { location.reload(); });
      }).catch(again);
    }
    setTimeout(wait, 3000);
  }

  /* ---------- кнопка «Перезапустить сайт» при доступном обновлении открывает окошко (base.html спрашивает SiteUpdate.offer) ---------- */
  window.SiteUpdate = {offer: function () { if (!state.available) return false; open(); return true; }};

  function refresh(then) {
    if (busy) return;
    fetch(C.status, {cache: 'no-store', credentials: 'same-origin'}).then(function (r) { return r.ok ? r.json() : null; }).then(function (s) {
      if (!s || busy) return;
      var was = state.version; state = s; mark();
      if (state.available && state.version !== was && !later()) open();
      if (!state.available && card) close(false);
    }).catch(function () {}).then(function () { if (then) then(); });
  }
  // сайт только что запущен и ещё не успел спросить GitHub: переспросить через 15 секунд, а дальше — раз в минуту
  var tries = 0;
  function soon() { refresh(function () { if (!state.checked && ++tries < 8) setTimeout(soon, 15000); }); }

  mark();
  if (state.failed && window.Toast) {
    var seen = store(FAILED);
    if (seen !== state.failed.at) {
      store(FAILED, state.failed.at);
      Toast.error('Обновить до версии ' + state.failed.version + ' не вышло: ' + (state.failed.why || 'неизвестная ошибка') +
                  '. Сайт работает в прежней версии; можно попробовать ещё раз или скачать архив вручную со страницы Releases на GitHub.');
    }
  }
  if (state.available && !later() && !/\/updates$/.test(location.pathname)) setTimeout(open, 600);
  if (!state.checked) setTimeout(soon, 15000);
  setInterval(function () { refresh(); }, 60000);
})();
