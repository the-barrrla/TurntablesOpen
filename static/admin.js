/* Пульт Мастера.
   Разделы: показывается один — по адресу (#adm-users и т. п.; старые якоря #members, #backup, #all-users, #world-name тоже ведут
   в свой раздел); без скрипта видны все подряд. Состав кампаний сохраняется сразу при каждой галочке. */
(function () {
  'use strict';
  var root = document.querySelector('.adm'); if (!root) return;
  var panels = Array.prototype.slice.call(root.querySelectorAll('.adm-panel'));
  var links = Array.prototype.slice.call(root.querySelectorAll('.adm-nav a[href^="#"]'));
  root.classList.add('js');
  function panelFor(hash) {
    var el = hash && hash.length > 1 ? document.getElementById(decodeURIComponent(hash.slice(1))) : null;
    return el ? (el.classList.contains('adm-panel') ? el : el.closest('.adm-panel')) : null;
  }
  function show(hash, focus) {
    var p = panelFor(hash) || panels[0];
    panels.forEach(function (x) { x.hidden = x !== p; });
    links.forEach(function (a) { if (a.getAttribute('href') === '#' + p.id) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
    var target = hash && document.getElementById(decodeURIComponent(hash.slice(1)));
    if (focus) { var h = p.querySelector('h2'); if (h) { h.setAttribute('tabindex', '-1'); h.focus({preventScroll: true}); } }
    if (target && target !== p) target.scrollIntoView({block: 'start'}); else window.scrollTo(0, 0);
  }
  root.addEventListener('click', function (e) {
    var a = e.target.closest('a[href^="#"]'); if (!a) return;
    var p = panelFor(a.getAttribute('href')); if (!p) return;
    e.preventDefault();
    history.replaceState(null, '', a.getAttribute('href'));
    show(a.getAttribute('href'), a.closest('.adm-nav'));
  });
  window.addEventListener('hashchange', function () { show(location.hash); });
  show(location.hash);

  // приглашение по шагам: имя и логин → пароль и роль → кампании; без скрипта видны все шаги сразу
  var steps = root.querySelector('.inv-steps');
  if (steps) {
    steps.classList.add('js');
    var go = function (n) {
      steps.dataset.step = n;
      steps.querySelectorAll('.inv-rail li').forEach(function (li) { li.classList.toggle('on', +li.dataset.s === n); li.classList.toggle('done', +li.dataset.s < n); });
      var f = steps.querySelector('.inv-step[data-s="' + n + '"] input:not([type=hidden])'); if (f) f.focus({preventScroll: true});
    };
    steps.addEventListener('click', function (e) {
      var cur = +steps.dataset.step;
      if (e.target.closest('[data-inv-next]')) {
        var bad = Array.prototype.filter.call(steps.querySelectorAll('.inv-step[data-s="' + cur + '"] input'), function (i) { return !i.checkValidity(); })[0];
        if (bad) { bad.reportValidity(); return; }
        go(Math.min(3, cur + 1));
      }
      if (e.target.closest('[data-inv-back]')) go(Math.max(1, cur - 1));
    });
    var WORDS = ['volk', 'lis', 'sova', 'drakon', 'orel', 'rys', 'bars', 'voron', 'yastreb', 'medved', 'grifon', 'feniks'];
    var gl = document.getElementById('gen-login');
    if (gl) gl.addEventListener('click', function () {
      var a = new Uint32Array(2); crypto.getRandomValues(a);
      steps.querySelector('[name=login]').value = WORDS[a[0] % WORDS.length] + (10 + a[1] % 90);
    });
    var gp = document.getElementById('gen-pw');
    if (gp) gp.addEventListener('click', function () {
      var abc = 'abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789', a = new Uint32Array(10), p = '';
      crypto.getRandomValues(a); a.forEach(function (n) { p += abc[n % abc.length]; });
      document.getElementById('new-pw').value = p;
    });
    go(1);
    // ошибка сервера у поля (feedback.js) — открыть шаг, где это поле
    setTimeout(function () { var bad = steps.querySelector('[aria-invalid="true"]'); if (bad) go(+bad.closest('.inv-step').dataset.s); }, 150);
  }
  // карточка-приглашение: QR со ссылкой входа (static/vendor/qrcode.js), «показать крупно»
  var card = document.getElementById('inv-card');
  if (card) {
    location.hash = '#adm-invite';
    var drawQr = function () {
      if (!window.qrcode) return setTimeout(drawQr, 100);
      var q = window.qrcode(0, 'M'); q.addData(card.dataset.url); q.make();
      card.querySelector('.inv-qr').innerHTML = q.createSvgTag({cellSize: 6, margin: 2, scalable: true});
    };
    drawQr();
    card.querySelector('[data-inv-big]').addEventListener('click', function () { card.classList.toggle('big'); });
  }
  // кампании в карточке участника: нажатие включает и выключает, сохраняется сразу
  root.addEventListener('click', function (e) {
    var c = e.target.closest('.adm-camp'); if (!c) return;
    var on = c.getAttribute('aria-pressed') !== 'true', fd = new FormData();
    var csrf = root.querySelector('input[name=csrf_token]'); fd.set('csrf_token', csrf ? csrf.value : '');
    fd.set('action', 'member_toggle'); fd.set('uid', c.dataset.uid); fd.set('cid', c.dataset.cid); fd.set('on', on ? '1' : '0');
    c.setAttribute('aria-pressed', on ? 'true' : 'false');
    fetch(location.pathname, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { if (!r.ok) throw r.status; })
      .catch(function () { c.setAttribute('aria-pressed', on ? 'false' : 'true'); if (window.Toast) Toast.error('Не сохранилось. Проверьте связь.'); });
    // та же галочка в таблице «Кампании»
    var box = root.querySelector('input[name=m][value="' + c.dataset.cid + ':' + c.dataset.uid + '"]'); if (box) box.checked = on;
  });
  // состав кампаний: галочка сохраняется сразу (та же форма, что и кнопка «Сохранить состав»)
  var form = root.querySelector('form[data-adm-autosave]');
  if (form) form.addEventListener('change', function () {
    fetch(form.action || location.pathname, {method: 'POST', body: new FormData(form), credentials: 'same-origin'})
      .then(function (r) { if (!r.ok) throw r.status; if (window.Toast) Toast.ok('Состав кампаний сохранён'); })
      .catch(function () { if (window.Toast) Toast.error('Не сохранилось. Нажмите «Сохранить состав».'); });
  });
})();
