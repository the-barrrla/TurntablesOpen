/* Наборы снаряжения (turntables/packs.py): окно «Распаковать набор», всплывашка «Набор разложен… Вернуть набор»
   и подсветка новых вещей в сумке. Кнопка — [data-pack-open] со ссылкой распаковки и составом в data-pack
   (в меню «⋯» — [data-pack-ref], она берёт состав у кнопки своей строки). Окно — templates/_pack_dialog.html.
   Распакованное «+ Предметом» сообщает static/hero-inv.js событием item:saved — подсветка та же. */
(function () {
  'use strict';
  var dlg = document.getElementById('pack-dialog');
  if (!dlg) return;
  var form = dlg.querySelector('form'), list = dlg.querySelector('.pk-list'), url = '', busy = false;
  var SPRITE = dlg.dataset.sprite || '';
  var KEY = 'pk-fresh', FRESH_MS = 6000;

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function ic(n) { return '<svg class="ic" aria-hidden="true" focusable="false"><use href="' + SPRITE + '#' + n + '"></use></svg>'; }
  function plural(n, one, few, many) {
    var a = Math.abs(n) % 100, b = a % 10;
    return a > 10 && a < 20 ? many : b === 1 ? one : b >= 2 && b <= 4 ? few : many;
  }
  function things(n) { return n + ' ' + plural(n, 'вещь', 'вещи', 'вещей'); }
  function lower(s) { return s.charAt(0).toLowerCase() + s.slice(1); }

  function open(btn) {
    var pk;
    try { pk = JSON.parse(btn.dataset.pack); } catch (e) { return; }
    url = btn.dataset.packOpen;
    var showW = btn.dataset.packW === '1';
    dlg.querySelector('.pk-title').textContent = 'Распаковать ' + lower(pk.name);
    list.innerHTML = pk.lines.map(function (l) {
      return '<li>' + ic(l.icon) + '<span>' + esc(l.name) + (l.qty > 1 ? ' <b>×' + l.qty + '</b>' : '') +
        (l.have ? '<span class="pk-merge">у вас уже ' + l.have + ' → станет <em>' + (l.have + l.qty) + '</em></span>' : '') + '</span>' +
        (showW ? '<span class="pk-w">' + esc(l.weight) + '</span>' : '<span></span>') + '</li>';
    }).join('');
    var m = pk.merges, words = ['', 'одна', 'две', 'три', 'четыре'];
    dlg.querySelector('.pk-sum-n').innerHTML = '<b>' + things(pk.kinds) + '</b>' +
      (m ? ', ' + (words[m] || m) + ' из них ' + (m === 1 ? 'добавится к той, что уже есть' : 'добавятся к тем, что уже есть') : '');
    dlg.querySelector('.pk-sum-w').innerHTML = showW ? 'Вес не изменится: <b>' + esc(pk.weight) + ' фнт.</b>' : '';
    if (typeof dlg.showModal === 'function') dlg.showModal(); else dlg.setAttribute('open', '');
  }

  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-pack-open], [data-pack-ref]');
    if (!b) return;
    e.preventDefault();
    var menu = b.closest('details.menu[open]');
    if (menu) menu.open = false;
    if (b.hasAttribute('data-pack-ref')) b = document.querySelector('.pk-unpack[data-iid="' + b.dataset.packRef + '"]');
    if (b) open(b);
  });

  function refresh() { if (window.liveRefreshNow) window.liveRefreshNow(); else location.reload(); }
  function post(to, ok) {
    var fd = new FormData();
    fd.set('csrf_token', form.elements.csrf_token.value);
    return fetch(to, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json().catch(function () { throw r.status; }); })
      .then(function (j) { if (j.error) throw j.error; ok(j); })
      .catch(function (err) {
        if (window.Toast) Toast.error(typeof err === 'string' ? err : 'Не удалось — проверьте связь и повторите.');
      });
  }

  // подсветка: новые строки — «из набора» и кольцо на несколько секунд, прибавленные — «+10 из набора»
  function remember(j) {
    if (!(j.fresh && j.fresh.length) && !(j.merged && Object.keys(j.merged).length)) return;
    try { sessionStorage.setItem(KEY, JSON.stringify({fresh: j.fresh || [], merged: j.merged || {}, until: Date.now() + FRESH_MS})); } catch (e) { /* без хранилища — без подсветки */ }
  }
  function mark() {
    var s;
    try { s = JSON.parse(sessionStorage.getItem(KEY) || 'null'); } catch (e) { s = null; }
    if (!s) return;
    var left = s.until - Date.now();
    if (left < -60000) { sessionStorage.removeItem(KEY); return; }
    function tag(li, text) {
      var nm = li.querySelector('.hi-name, .inv-main > b');
      if (!nm || li.querySelector('.pk-from')) return;
      var t = document.createElement('span');
      t.className = 'hi-tag pk-tag pk-from';
      t.textContent = text;
      if (nm.classList.contains('hi-name')) nm.appendChild(t); else nm.insertAdjacentElement('afterend', t);
    }
    function row(id) { return document.querySelector('li[data-iid="' + id + '"]'); }
    var rows = [];
    s.fresh.forEach(function (id) { var li = row(id); if (li) { tag(li, 'из набора'); rows.push(li); } });
    Object.keys(s.merged).forEach(function (id) { var li = row(id); if (li) { tag(li, '+' + s.merged[id] + ' из набора'); rows.push(li); } });
    if (left <= 0) return;
    rows.forEach(function (li) { li.classList.add('pk-fresh'); });
    setTimeout(function () {
      rows.forEach(function (li) { li.classList.add('pk-fading'); li.classList.remove('pk-fresh'); });
      setTimeout(function () { rows.forEach(function (li) { li.classList.remove('pk-fading'); }); }, 900);
    }, left);
  }
  document.addEventListener('live:refreshed', mark);
  document.addEventListener('item:saved', function (e) { remember(e.detail || {}); });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mark); else mark();

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (busy || !url) return;
    busy = true;
    var go = form.querySelector('.pk-go');
    go.disabled = true;
    post(url, function (j) {
      dlg.close();
      remember(j);
      if (window.Toast) {
        var t = Toast.ok(j.message, j.undo ? 10000 : 5000);
        if (j.undo && t) {
          var u = document.createElement('button');
          u.type = 'button';
          u.className = 'linkbtn pk-undo';
          u.innerHTML = ic('u-undo') + ' Вернуть набор';
          u.addEventListener('click', function () {
            u.disabled = true;
            post(j.undo, function (r) {
              try { sessionStorage.removeItem(KEY); } catch (err) { /* нет хранилища */ }
              Toast.ok(r.message);
              var x = t.querySelector('.fb-x');
              if (x) x.click();
              refresh();
            });
          });
          t.querySelector('.fb-msg').appendChild(document.createTextNode(' '));
          t.querySelector('.fb-msg').appendChild(u);
        }
      }
      refresh();
    }).then(function () { busy = false; go.disabled = false; });
  });
})();
