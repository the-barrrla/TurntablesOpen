/* Таблицы вики (turntables/sheets.py): вкладки листов, закреплённые строки и столбцы, поиск строк.
   HTML таблиц готовит сервер; здесь только то, что зависит от экрана. Подключён на всех страницах (base.html, tv.html):
   кусок таблицы бывает вставлен в любую статью. */
(function () {
  'use strict';

  // закреплённые строки и столбцы, как в Excel: position: sticky, отступ каждой — по размерам предыдущих
  function pin(wrap) {
    var t = wrap.querySelector('table.xs');
    if (!t || !wrap.getClientRects().length) return;
    var x = wrap.scrollLeft, y = wrap.scrollTop;
    wrap.scrollLeft = 0; wrap.scrollTop = 0;
    var top = 0;
    t.querySelectorAll('tr[data-fr]').forEach(function (tr) {
      for (var i = 0; i < tr.cells.length; i++) tr.cells[i].style.top = top + 'px';
      top += tr.offsetHeight;
    });
    t.querySelectorAll('td.xs-fc').forEach(function (td) { td.style.left = ''; });
    t.querySelectorAll('td.xs-fc').forEach(function (td) { td.style.left = td.offsetLeft + 'px'; });
    wrap.scrollLeft = x; wrap.scrollTop = y;
  }
  function pinAll(scope) { (scope || document).querySelectorAll('.xs-wrap').forEach(pin); }

  function book(el) {
    var tabs = Array.prototype.slice.call(el.querySelectorAll('.xs-tab'));
    var panels = Array.prototype.slice.call(el.querySelectorAll('.xs-sheet'));
    var find = el.querySelector('.xs-find'), input = el.querySelector('[data-xs-find]'), found = el.querySelector('[data-xs-found]');
    function active() { return panels.filter(function (p) { return !p.hidden; })[0] || panels[0]; }
    function rowsOf(panel) {
      var t = panel && panel.querySelector('table.xs, table.bs-table');
      return t ? Array.prototype.slice.call(t.tBodies[0].rows).filter(function (tr) { return !tr.hasAttribute('data-fr'); }) : [];
    }
    function filter() {
      if (!input) return;
      var q = input.value.trim().toLocaleLowerCase(), rows = rowsOf(active()), n = 0;
      rows.forEach(function (tr) {
        var hit = !q || tr.textContent.toLocaleLowerCase().indexOf(q) >= 0;
        tr.hidden = !hit; if (hit) n++;
      });
      found.textContent = q ? (n ? 'Найдено строк: ' + n : 'Ничего не нашлось') : '';
    }
    function show(i, focus) {
      tabs.forEach(function (b, j) {
        b.setAttribute('aria-selected', i === j ? 'true' : 'false'); b.tabIndex = i === j ? 0 : -1;
      });
      panels.forEach(function (p, j) { p.hidden = i !== j; });
      panels.forEach(function (p) { rowsOf(p).forEach(function (tr) { tr.hidden = false; }); });
      if (focus) tabs[i].focus();
      pinAll(panels[i]);
      filter();
      if (el.getAttribute('data-xs-book') === 'inline') return;   // база внутри статьи — адрес не трогаем
      var u = new URL(location.href);
      u.searchParams.set('sheet', tabs[i].dataset.sheet);
      history.replaceState(history.state, '', u.pathname + u.search + u.hash);
    }
    tabs.forEach(function (b, i) {
      b.addEventListener('click', function () { show(i); });
      b.addEventListener('keydown', function (e) {
        var k = {ArrowRight: 1, ArrowLeft: -1, Home: -1e9, End: 1e9}[e.key];
        if (!k) return;
        e.preventDefault();
        show(Math.max(0, Math.min(tabs.length - 1, k === 1 || k === -1 ? i + k : k < 0 ? 0 : tabs.length - 1)), true);
      });
    });
    // поиск строк — когда листу есть что искать
    if (find && panels.some(function (p) { return rowsOf(p).length > 12; })) {
      find.hidden = false;
      input.addEventListener('input', filter);
      input.addEventListener('keydown', function (e) { if (e.key === 'Escape' && input.value) { input.value = ''; filter(); } });
    }
  }

  function scan() {
    document.querySelectorAll('[data-xs-book]').forEach(function (el) {
      if (!el.dataset.ready) { el.dataset.ready = '1'; book(el); }
    });
    pinAll();
  }
  function init() {
    scan();
    document.addEventListener('live:refreshed', scan);          // телевизор перерисовал экран (static/tv.js)
    // «Новая версия из файла»: файл выбран — отправить
    document.querySelectorAll('[data-xs-replace] input[type=file]').forEach(function (inp) {
      inp.addEventListener('change', function () { if (inp.files.length) inp.form.submit(); });
    });
    var t = 0;
    window.addEventListener('resize', function () { clearTimeout(t); t = setTimeout(function () { pinAll(); }, 150); });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { pinAll(); });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
  window.XSheets = {pin: pinAll};
})();
