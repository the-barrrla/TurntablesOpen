/* Свой выпадающий список вместо системного <select>: тот же вид, что у кнопок сайта, строки разворачиваются свитком,
   у выбранного — галочка, в длинных списках — поиск. Системный список остаётся в форме (невидимым) — отправка формы,
   onchange="…" и скрипты страниц работают как раньше: при выборе на нём срабатывают input и change.
   Не трогаются: multiple, size > 1, [data-native] и всё внутри .no-pretty.
   [data-ps-fluid] — обёртка не закрепляет ширину списка (min-width): может сжиматься по раскладке, как обычный блок. */
(function () {
  'use strict';
  var SEARCH_FROM = 12, openBox = null;

  function skip(sel) {
    return sel.multiple || sel.size > 1 || sel.hasAttribute('data-native') || sel.closest('.no-pretty') || sel.dataset.ps;
  }
  function label(sel) {
    var o = sel.options[sel.selectedIndex];
    return o ? o.textContent.trim() : '';
  }
  function enhance(sel) {
    if (skip(sel)) return;
    sel.dataset.ps = '1';
    var cs = getComputedStyle(sel), parent = sel.parentElement;
    var box = document.createElement('span'); box.className = 'ps';
    var btn = document.createElement('button'); btn.type = 'button'; btn.className = 'ps-btn';
    btn.setAttribute('aria-haspopup', 'listbox'); btn.setAttribute('aria-expanded', 'false');
    var lab = sel.labels && sel.labels[0], labText = '';
    if (lab) { var cl = lab.cloneNode(true); cl.querySelectorAll('select, .ps, input, textarea').forEach(function (x) { x.remove(); }); labText = cl.textContent.replace(/\s+/g, ' ').trim(); }
    var aria = sel.getAttribute('aria-label') || sel.getAttribute('title') || labText || '';
    if (aria) btn.setAttribute('aria-label', aria);
    if (sel.title) btn.title = sel.title;
    btn.innerHTML = '<span class="ps-val"></span><span class="ps-chev" aria-hidden="true"></span>';
    // раскладка: обёртка встаёт на место списка и берёт его размеры в потоке
    box.style.flex = cs.flex; box.style.alignSelf = cs.alignSelf; box.style.gridColumn = cs.gridColumn;
    box.style.marginTop = cs.marginTop; box.style.marginBottom = cs.marginBottom;
    var full = sel.offsetWidth && parent && sel.offsetWidth >= parent.clientWidth - 4 && getComputedStyle(parent).display.indexOf('flex') < 0;
    if (full) box.style.width = '100%';
    else if (sel.offsetWidth && !sel.hasAttribute('data-ps-fluid')) box.style.minWidth = Math.min(sel.offsetWidth, parent ? parent.clientWidth : 9999) + 'px';
    if (cs.maxWidth !== 'none') box.style.maxWidth = cs.maxWidth;
    sel.parentNode.insertBefore(box, sel);
    box.appendChild(sel); box.appendChild(btn);
    sel.classList.add('ps-native'); sel.tabIndex = -1; sel.setAttribute('aria-hidden', 'true');
    function sync() { btn.querySelector('.ps-val').textContent = label(sel) || '—'; btn.disabled = sel.disabled; }
    sync();
    sel.addEventListener('change', sync);
    // скрипт страницы ставит значение сам (sel.value = '3' — ячейка под заклинание), change при этом не срабатывает:
    // подпись кнопки всё равно следует за значением
    ['value', 'selectedIndex'].forEach(function (k) {
      var d = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, k);
      if (d && d.get && d.set) Object.defineProperty(sel, k, {configurable: true,
        get: function () { return d.get.call(this); }, set: function (v) { d.set.call(this, v); sync(); }});
    });
    new MutationObserver(sync).observe(sel, {childList: true, subtree: true, attributes: true, attributeFilter: ['disabled', 'selected']});
    if (sel.form) sel.form.addEventListener('reset', function () { setTimeout(sync, 0); });
    btn.addEventListener('click', function () { if (box.classList.contains('open')) close(); else open(box); });
    btn.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); open(box); }
    });
  }

  function open(box) {
    close();
    var sel = box.querySelector('select'), btn = box.querySelector('.ps-btn');
    var list = document.createElement('div'); list.className = 'ps-list'; list.setAttribute('role', 'listbox');
    var many = sel.options.length > SEARCH_FROM, q = null;
    if (many) {
      q = document.createElement('input'); q.type = 'search'; q.className = 'ps-q'; q.placeholder = 'Найти…'; q.setAttribute('aria-label', 'Найти в списке');
      list.appendChild(q);
    }
    var rows = document.createElement('div'); rows.className = 'ps-rows'; list.appendChild(rows);
    Array.prototype.forEach.call(sel.children, function (ch) {
      if (ch.tagName === 'OPTGROUP') {
        var h = document.createElement('div'); h.className = 'ps-group'; h.textContent = ch.label; rows.appendChild(h);
        Array.prototype.forEach.call(ch.children, function (o) { rows.appendChild(row(sel, o)); });
      } else rows.appendChild(row(sel, ch));
    });
    box.appendChild(list); box.classList.add('open'); btn.setAttribute('aria-expanded', 'true'); openBox = box;
    // список — поверх всего (не обрезается карточками и окнами); вверх, если внизу мало места
    var r = btn.getBoundingClientRect(), h = Math.min(list.offsetHeight, 360);
    list.style.minWidth = r.width + 'px';
    list.style.left = Math.max(8, Math.min(r.left, innerWidth - list.offsetWidth - 8)) + 'px';
    if (innerHeight - r.bottom < h + 12 && r.top > innerHeight - r.bottom) { box.classList.add('up'); list.style.bottom = (innerHeight - r.top + 6) + 'px'; }
    else list.style.top = (r.bottom + 6) + 'px';
    var room = (box.classList.contains('up') ? r.top : innerHeight - r.bottom) - 14;
    if (list.offsetHeight > room) list.style.maxHeight = Math.max(room, 120) + 'px';      // не помещается ни вверх, ни вниз — короче, строки листаются
    var cur = rows.querySelector('[aria-selected="true"]') || rows.querySelector('.ps-opt:not([aria-disabled])');
    if (q) {
      q.focus();
      q.addEventListener('input', function () {
        var n = q.value.trim().toLowerCase();
        rows.querySelectorAll('.ps-opt').forEach(function (o) { o.hidden = n && o.textContent.toLowerCase().indexOf(n) < 0; });
        rows.querySelectorAll('.ps-group').forEach(function (g) {
          var s = g.nextElementSibling, any = false;
          while (s && !s.classList.contains('ps-group')) { if (!s.hidden) any = true; s = s.nextElementSibling; }
          g.hidden = !any;
        });
      });
    } else if (cur) cur.focus();
    if (cur) cur.scrollIntoView({block: 'nearest'});
  }
  function row(sel, o) {
    var d = document.createElement('div'); d.className = 'ps-opt'; d.setAttribute('role', 'option'); d.tabIndex = -1;
    d.textContent = o.textContent.trim() || '—';
    d._opt = o;
    if (o.selected) d.setAttribute('aria-selected', 'true');
    if (o.disabled) d.setAttribute('aria-disabled', 'true');
    if (o.hidden) d.hidden = true;
    return d;
  }
  function pick(d) {
    if (!d || d.getAttribute('aria-disabled')) return;
    var box = d.closest('.ps'), sel = box.querySelector('select');
    var changed = !d._opt.selected;
    d._opt.selected = true;
    close(true);
    if (changed) { sel.dispatchEvent(new Event('input', {bubbles: true})); sel.dispatchEvent(new Event('change', {bubbles: true})); }
  }
  function close(focusBtn) {
    if (!openBox) return;
    var box = openBox; openBox = null;
    var list = box.querySelector('.ps-list'); if (list) list.remove();
    box.classList.remove('open', 'up');
    var btn = box.querySelector('.ps-btn'); btn.setAttribute('aria-expanded', 'false');
    if (focusBtn) btn.focus();
  }

  document.addEventListener('click', function (e) {
    var d = e.target.closest && e.target.closest('.ps-opt'); if (d) { pick(d); return; }
    if (openBox && !openBox.contains(e.target)) close();
  });
  document.addEventListener('keydown', function (e) {
    if (!openBox) return;
    var opts = Array.prototype.filter.call(openBox.querySelectorAll('.ps-opt'), function (o) { return !o.hidden && !o.getAttribute('aria-disabled'); });
    var i = opts.indexOf(document.activeElement);
    if (e.key === 'Escape') { e.preventDefault(); close(true); }
    else if (e.key === 'ArrowDown') { e.preventDefault(); (opts[i + 1] || opts[0]).focus(); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); (opts[i - 1] || opts[opts.length - 1]).focus(); }
    else if (e.key === 'Enter') { e.preventDefault(); pick(i >= 0 ? opts[i] : opts[0]); }
    else if (e.key === 'Tab') close();
    else if (e.key.length === 1 && document.activeElement && !document.activeElement.classList.contains('ps-q')) {
      var k = e.key.toLowerCase(), hit = opts.filter(function (o) { return o.textContent.trim().toLowerCase().indexOf(k) === 0; })[0];
      if (hit) hit.focus();
    }
  });
  window.addEventListener('resize', function () { close(); });
  window.addEventListener('scroll', function (e) { if (openBox && !(e.target.closest && e.target.closest('.ps-list'))) close(); }, true);

  function scan(root) { (root || document).querySelectorAll('select').forEach(enhance); }
  scan();
  document.addEventListener('live:refreshed', function () { scan(); });
  new MutationObserver(function (muts) {
    muts.forEach(function (m) { m.addedNodes.forEach(function (n) { if (n.nodeType !== 1) return; if (n.tagName === 'SELECT') enhance(n); else if (n.querySelectorAll) scan(n); }); });
  }).observe(document.body, {childList: true, subtree: true});
  window.prettySelects = {scan: scan};
})();
