/* Аукцион (turntables/auction.py): пульт Мастера и окно игрока. Цены, ставки и отсчёт считает сервер. Страница часто спрашивает номер
   версии (data-state) и, когда он сменился, перечитывает себя и подменяет #auc-root; между ответами счёт «Раз, два, три» идёт по своим часам.
   Кнопка — data-auc='{"action": …}', форма — data-auc-form="действие", поле, которое сохраняется само, — data-auc-set и data-auc-purse. */
(function () {
  'use strict';
  var doc = document, root = doc.getElementById('auc-root');
  if (!root) return;
  var busy = null, again = false, last = root.innerHTML, count = null, timer = 0, lost = 0, said = -1;

  function $(s, el) { return (el || root).querySelector(s); }
  function all(s, el) { return Array.prototype.slice.call((el || root).querySelectorAll(s)); }
  function sure(b) { return !b.dataset.sure ? Promise.resolve(true) : window.sure ? window.sure(b.dataset.sure, b.dataset.sureYes) : Promise.resolve(confirm(b.dataset.sure)); }
  function ui(kind) { if (window.FX && FX.ui) FX.ui(kind); }

  /* ---------- отправить действие ---------- */
  function errAt(from) {                    // ошибка — в своей форме, иначе рядом с кнопкой
    var box = from && from.closest('form, .auc-price, .auc-desk, .shp-foot');
    return box && ($('.shp-err', box) || null);
  }
  function say(text, id, sel) {
    var box = id ? doc.getElementById(id) : sel ? $(sel) : null, p = box && $('.shp-err', box);
    if (p) p.textContent = text;
    if (text && (!p || !p.offsetParent) && window.Toast) Toast.error(text);
  }
  function post(data) {
    var fd = data instanceof FormData ? data : new FormData();
    if (fd !== data) Object.keys(data).forEach(function (k) { fd.append(k, data[k]); });
    fd.set('csrf_token', (window.LIVE || {}).csrf || '');
    if (root.dataset.lot && !fd.has('lot')) fd.set('lot', root.dataset.lot);
    if (root.dataset.hero && !fd.has('hero')) fd.set('hero', root.dataset.hero);
    return fetch(root.dataset.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) {
      return r.json().catch(function () { return {ok: false, error: r.status === 403 ? 'Это может только владелец героя или Мастер.' : 'Не получилось. Попробуйте ещё раз.'}; });
    }).catch(function () { return {ok: false, error: 'Нет связи с сайтом.'}; });
  }
  function send(data, from) {
    var form = from && from.closest('form'), id = form && form.id, zone = from && !form ? ['.auc-price', '.auc-desk', '.shp-foot'].filter(function (s) { return from.closest(s); })[0] : '';
    if (from) from.setAttribute('aria-busy', 'true');
    if (errAt(from)) errAt(from).textContent = '';
    return post(data).then(function (j) {
      if (from) from.removeAttribute('aria-busy');
      if (j.ok && j.url && data.action === 'remove') { location.href = j.url; return j; }
      return refresh().then(function () {
        if (!j.ok) say(j.error || 'Не получилось.', id, zone);
        else if (j.text && window.Toast) Toast.ok(j.text);
        return j;
      });
    });
  }

  /* ---------- перечитать себя: введённое и раскрытое остаётся ---------- */
  function dirty(el) {
    if (el.type === 'checkbox') return el.checked !== el.defaultChecked;
    if (el.tagName === 'SELECT') { var d = all('option', el).filter(function (o) { return o.defaultSelected; })[0] || el.options[0]; return !!d && el.value !== d.value; }
    return el.value !== el.defaultValue;
  }
  function refresh() {
    if (busy) { again = true; return busy; }
    busy = fetch(location.href, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.ok ? r.text() : Promise.reject(r.status); }).then(function (html) {
      var next = new DOMParser().parseFromString(html, 'text/html').getElementById('auc-root'), was = {}, k;
      if (!next) { location.reload(); return; }
      for (k in root.dataset) was[k] = root.dataset[k];
      ['v', 'url', 'hero', 'lot', 'live', 'lead', 'won'].forEach(function (n) { if (next.dataset[n] === undefined) delete root.dataset[n]; else root.dataset[n] = next.dataset[n]; });
      if (next.innerHTML !== last) swap(next);
      if (was.lot && was.lot === root.dataset.lot) {             // тот же лот: перебили или выиграл
        if (was.lead && !root.dataset.lead && root.dataset.live) ui('ui-warn');
        if (!was.won && root.dataset.won) ui('ui-success');
      }
    }).catch(function () { /* следующий опрос попробует снова */ }).then(function () {
      busy = null;
      if (again) { again = false; return refresh(); }
    });
    return busy;
  }
  function swap(next) {
    var keep = {}, open = all('details[open][id]').map(function (d) { return d.id; }), act = doc.activeElement, focus = act && root.contains(act) ? act.id : '', sel = null, y = window.scrollY;
    try { if (focus && act.selectionStart !== null) sel = [act.selectionStart, act.selectionEnd]; } catch (e) { sel = null; }
    all('input[id], textarea[id], select[id]').forEach(function (el) { if (!('sent' in el.dataset) && dirty(el)) keep[el.id] = el.type === 'checkbox' ? el.checked : el.value; });
    last = next.innerHTML;
    root.innerHTML = last;
    Object.keys(keep).forEach(function (id) {
      var el = doc.getElementById(id);
      if (!el || !root.contains(el)) return;
      if (el.type === 'checkbox') el.checked = keep[id]; else { el.value = keep[id]; if (el.tagName === 'SELECT') el.dispatchEvent(new Event('change', {bubbles: true, cancelable: true})); }
    });
    open.forEach(function (id) { var d = doc.getElementById(id); if (d) d.open = true; });
    if (window.ItemPic) window.ItemPic.paint(root);
    var f = focus && doc.getElementById(focus);
    if (f && !f.disabled) { f.focus({preventScroll: true}); try { if (sel) f.setSelectionRange(sel[0], sel[1]); } catch (e) { /* не текстовое поле */ } }
    if (Math.abs(window.scrollY - y) > 1) window.scrollTo({left: window.scrollX, top: y, behavior: 'instant'});
    paint();
  }

  /* ---------- «Раз, два, три» ---------- */
  function paint() {
    var ol = $('[data-auc-count]'), n = count ? Math.min(3, Math.floor((performance.now() - count.at) / count.pace) + 1) : 0;
    if (ol) {
      ol.classList.toggle('on', !!n);
      all('li', ol).forEach(function (li, i) { li.classList.toggle('on', i < n); li.classList.toggle('now', i === n - 1); });
    }
    if (n !== said) { if (n > 0 && said >= 0) ui('ui-place'); said = n; }
  }
  setInterval(function () { if (count) paint(); }, 100);

  /* ---------- короткий опрос ---------- */
  function ask() {
    clearTimeout(timer);
    return fetch(root.dataset.state + (doc.hidden ? '?bg=1' : ''), {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.ok ? r.json() : Promise.reject(r.status); }).then(function (j) {
      if (lost > 2 && window.Toast) Toast.ok('Связь вернулась.');
      lost = 0;
      count = j.count ? {at: performance.now() - j.count.ms, pace: j.count.pace} : null;
      paint();
      if (j.v !== root.dataset.v) return refresh();
    }).catch(function () { lost += 1; if (lost === 3 && window.Toast) Toast.error('Нет связи с сайтом. Ставки пока не дойдут.'); }).then(function () {
      timer = setTimeout(ask, doc.hidden ? 5000 : count ? 500 : root.dataset.live ? 900 : 2000);
    });
  }
  doc.addEventListener('visibilitychange', function () { if (!doc.hidden) ask(); });

  /* ---------- нажатия ---------- */
  root.addEventListener('click', function (e) {
    var b = e.target.closest('button[data-auc]');
    if (!b || b.getAttribute('aria-busy')) return;
    var data = JSON.parse(b.dataset.auc);
    sure(b).then(function (ok) { if (ok) send(data, b).then(ask); });
  });
  root.addEventListener('submit', function (e) {
    var f = e.target;
    if (!f.dataset.aucForm) return;
    e.preventDefault();
    var b = $('button:not([type=button])', f), fd = new FormData(f), id = f.id, reset = f.dataset.reset;
    if (b.getAttribute('aria-busy')) return;
    fd.set('action', f.dataset.aucForm);
    all('input, select, textarea', f).forEach(function (el) { el.dataset.sent = ''; });        // отправленное не возвращаем в поля
    b.setAttribute('aria-busy', 'true');
    post(fd).then(function (j) {
      b.removeAttribute('aria-busy');
      all('[data-sent]', f).forEach(function (el) { delete el.dataset.sent; });
      if (j.ok) {
        f.reset();
        all('select', f).forEach(function (s) { s.dispatchEvent(new Event('change', {bubbles: true})); });
        var d = f.closest('details');
        if (reset) all('details', f).forEach(function (x) { x.open = false; });
        if (d && f.dataset.aucForm !== 'whisper' && f.dataset.aucForm !== 'line' && f.dataset.aucForm !== 'voice') d.open = false;
      }
      return refresh().then(function () {
        say(j.ok ? '' : j.error || 'Не получилось.', id);
        if (j.ok && j.text && window.Toast) Toast.ok(j.text);
        if (window.ItemPic && reset) window.ItemPic.paint(root);
      });
    }).then(ask);
  });
  root.addEventListener('change', function (e) {
    var el = e.target, d = el.dataset;
    if (!d.aucSet && !d.aucPurse || el.value === el.defaultValue && el.type !== 'checkbox' && el.tagName !== 'SELECT') return;
    if (el.tagName === 'SELECT' && !dirty(el)) return;
    var id = el.id;
    d.sent = '';
    send(d.aucSet ? {action: 'set', k: d.aucSet, v: el.type === 'checkbox' ? (el.checked ? '1' : '') : el.value} : {action: 'foe_purse', foe: d.aucPurse, v: el.value}, null).then(function (j) {
      var now = doc.getElementById(id);
      if (now) delete now.dataset.sent;
      if (!j.ok && window.Toast) Toast.error(j.error);
    });
  });
  root.addEventListener('keydown', function (e) { if (e.key === 'Enter' && (e.target.dataset.aucSet || e.target.dataset.aucPurse) && e.target.type !== 'checkbox') e.target.blur(); });
  doc.addEventListener('item-pic:saved', function (e) { e.preventDefault(); refresh(); });
  ask();
})();
