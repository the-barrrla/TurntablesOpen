/* Справочник-каталог (templates/ref.html, turntables/reference.py).
   Список фильтруется без перезагрузки: поиск по названию (рус./англ.), чипы-фильтры (внутри группы — «или», между группами — «и»),
   «Только разрешённое в кампании». Состояние фильтра живёт в адресе (?q=…&f=lvl:3,flag:conc&only=1) — ссылкой можно поделиться.
   Нажатие на запись подгружает её справа (?frag=1) и меняет адрес; «назад» в браузере возвращает предыдущую. */
(function () {
  var root = document.querySelector('[data-ref]');
  if (!root) return;
  var base = root.dataset.base, words = (root.dataset.word || '').split('|');
  var form = root.querySelector('[data-ref-form]'), q = root.querySelector('[data-ref-q]');
  var list = root.querySelector('[data-ref-list]'), rec = root.querySelector('[data-ref-rec]');
  var items = Array.prototype.slice.call(list.querySelectorAll('.ref-li'));
  var grps = Array.prototype.slice.call(list.querySelectorAll('[data-ref-grp]'));
  var panel = root.querySelector('[data-ref-panel]'), fbtn = root.querySelector('[data-ref-fbtn]');
  var fn = root.querySelector('[data-ref-fn]'), active = root.querySelector('[data-ref-active]');
  var only = root.querySelector('[data-ref-only]');
  var boxes = panel ? Array.prototype.slice.call(panel.querySelectorAll('input[type=checkbox][value]')) : [];
  var nEl = root.querySelector('[data-ref-n]'), wEl = root.querySelector('[data-ref-w]'), empty = root.querySelector('[data-ref-empty]');
  var narrow = window.matchMedia('(max-width: 760px)');
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)');

  // высота липкой шапки — чтобы колонка списка не пряталась под ней
  var bar = document.querySelector('.topbar');
  function measure() { if (bar) document.documentElement.style.setProperty('--topbar-h', (getComputedStyle(bar).position === 'sticky' ? bar.offsetHeight : 0) + 'px'); }
  measure(); window.addEventListener('resize', measure);

  items.forEach(function (li) { li._f = (li.dataset.f || '').split(' ').filter(Boolean); });

  function word(n) {
    var a = n % 10, b = n % 100;
    return a === 1 && b !== 11 ? words[0] : a >= 2 && a <= 4 && (b < 12 || b > 14) ? words[1] : words[2];
  }
  function chosen() { return boxes.filter(function (b) { return b.checked; }); }

  function apply(sync) {
    var terms = q.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    var groups = {};
    chosen().forEach(function (b) { var k = b.value.split(':')[0]; (groups[k] = groups[k] || []).push(b.value); });
    var keys = Object.keys(groups), hideOff = only && only.checked, total = 0;
    items.forEach(function (li) {
      var n = li.dataset.n, ok = terms.every(function (t) { return n.indexOf(t) >= 0; });
      if (ok && hideOff && li.hasAttribute('data-off')) ok = false;
      for (var i = 0; ok && i < keys.length; i++) {
        var want = groups[keys[i]];
        ok = want.some(function (v) { return li._f.indexOf(v) >= 0; });
      }
      li.hidden = !ok;
      if (ok) total++;
    });
    grps.forEach(function (g) {      // заголовок группы виден, если под ним есть видимые записи
      var el = g.nextElementSibling, any = false;
      while (el && !el.hasAttribute('data-ref-grp')) { if (!el.hidden) { any = true; break; } el = el.nextElementSibling; }
      g.hidden = !any;
    });
    nEl.textContent = total; wEl.textContent = word(total);
    empty.hidden = total > 0;
    var c = chosen();
    if (fn) { fn.hidden = !c.length && !(hideOff); fn.textContent = c.length + (hideOff ? 1 : 0); }
    active.innerHTML = '';
    c.forEach(function (b) {
      var x = document.createElement('button');
      x.type = 'button'; x.textContent = b.dataset.label + ' ';
      x.setAttribute('aria-label', 'Убрать фильтр: ' + b.dataset.label);
      var s = document.createElement('span'); s.setAttribute('aria-hidden', 'true'); s.textContent = '×'; x.appendChild(s);
      x.addEventListener('click', function () { b.checked = false; apply(true); (fbtn || q).focus(); });
      active.appendChild(x);
    });
    active.hidden = !c.length;
    if (sync) syncUrl(false);
  }

  function params() {
    var p = new URLSearchParams();
    if (q.value.trim()) p.set('q', q.value.trim());
    var f = chosen().map(function (b) { return b.value; });
    if (f.length) p.set('f', f.join(','));
    if (only && only.checked) p.set('only', '1');
    return p.toString();
  }
  function syncUrl(push, path) {
    var s = params(), url = (path || location.pathname) + (s ? '?' + s : '');
    if (push) history.pushState({ ref: 1 }, '', url); else history.replaceState(history.state, '', url);
  }

  // состояние из адреса
  (function load() {
    var p = new URLSearchParams(location.search);
    var f = (p.get('f') || '').split(',').filter(Boolean);
    boxes.forEach(function (b) { b.checked = f.indexOf(b.value) >= 0; });
    if (only) only.checked = p.get('only') === '1';
    if (p.get('q') && !q.value) q.value = p.get('q');
  })();

  var t;
  q.addEventListener('input', function () { clearTimeout(t); t = setTimeout(function () { apply(true); }, 120); });
  q.addEventListener('keydown', function (e) {
    if (e.key === 'Enter') {     // Enter открывает первую найденную запись
      e.preventDefault();
      var first = items.find(function (li) { return !li.hidden; });
      if (first) first.querySelector('a').click();
    }
  });
  boxes.forEach(function (b) { b.addEventListener('change', function () { apply(true); }); });
  if (only) only.addEventListener('change', function () { apply(true); });
  Array.prototype.forEach.call(root.querySelectorAll('[data-ref-reset]'), function (btn) {
    btn.addEventListener('click', function () {
      boxes.forEach(function (b) { b.checked = false; });
      if (only) only.checked = false;
      q.value = ''; apply(true); q.focus();
    });
  });

  function setPanel(open) {
    if (!panel) return;
    panel.hidden = !open;
    fbtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (open) { var f = panel.querySelector('input'); if (f) f.focus(); }
  }
  if (fbtn) fbtn.addEventListener('click', function () { setPanel(panel.hidden); });
  var fclose = root.querySelector('[data-ref-fclose]');
  if (fclose) fclose.addEventListener('click', function () { setPanel(false); fbtn.focus(); });
  if (panel) panel.addEventListener('keydown', function (e) { if (e.key === 'Escape') { e.stopPropagation(); setPanel(false); fbtn.focus(); } });

  // ---- запись справа ----
  function markCurrent(rid) {
    items.forEach(function (li) {
      var a = li.querySelector('a');
      if (a.dataset.id === rid) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current');
    });
  }
  function placeholder() {
    rec.innerHTML = '<div class="ref-placeholder"><p>Выберите запись в списке.</p></div>';
  }
  function ridOf(path) {
    if (path.indexOf(base + '/') !== 0) return '';
    return decodeURIComponent(path.slice(base.length + 1));
  }
  var ctl = null;
  function open(path, push, focus) {
    var rid = ridOf(path);
    if (!rid) {
      root.classList.remove('has-rec'); markCurrent(''); placeholder();
      document.title = document.title.replace(/^.*? — /, '');
      return Promise.resolve();
    }
    if (ctl) ctl.abort();
    ctl = window.AbortController ? new AbortController() : null;
    rec.setAttribute('aria-busy', 'true');
    return fetch(path + '?frag=1', { credentials: 'same-origin', signal: ctl ? ctl.signal : undefined })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
      .then(function (html) {
        rec.innerHTML = html;
        rec.removeAttribute('aria-busy');
        root.classList.add('has-rec');
        markCurrent(rid);
        if (push) syncUrl(true, path);
        var h = rec.querySelector('.ref-title');
        if (h) document.title = h.textContent.trim() + ' — ' + document.title.replace(/^.*? — /, '');
        document.dispatchEvent(new CustomEvent('gloss:scan', { detail: rec }));
        if (narrow.matches) window.scrollTo({ top: 0, behavior: 'auto' });
        else if (rec.getBoundingClientRect().top < 0) rec.scrollIntoView({ block: 'start', behavior: reduce.matches ? 'auto' : 'smooth' });
        if (focus) rec.focus({ preventScroll: true });
      })
      .catch(function (e) {
        if (e && e.name === 'AbortError') return;
        rec.removeAttribute('aria-busy');
        location.href = path;           // запасной путь — обычный переход
      });
  }

  list.addEventListener('click', function (e) {
    var a = e.target.closest('a[data-id]');
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
    e.preventDefault();
    open(a.getAttribute('href'), true, true);
  });
  // Подкласс по ссылке «#sub-…» (turntables/ref_links.py): раскрыть его и показать
  function openHash(hash) {
    var id = (hash || '').replace(/^#/, '');
    if (!/^sub-[\w-]+$/.test(id)) return false;
    var d = document.getElementById(id);
    if (!d || !rec.contains(d)) return false;
    if (d.tagName === 'DETAILS') d.open = true;
    d.scrollIntoView({ block: 'start', behavior: reduce.matches ? 'auto' : 'smooth' });
    var s = d.querySelector('summary');
    if (s) s.focus({ preventScroll: true });
    return true;
  }
  rec.addEventListener('click', function (e) {
    var l = e.target.closest('a[data-ref-link]');
    if (l && !(e.ctrlKey || e.metaKey || e.shiftKey || e.button)) {
      var href = l.getAttribute('href') || '';
      var at = href.indexOf('#'), path = at < 0 ? href : href.slice(0, at), hash = at < 0 ? '' : href.slice(at);
      if (!path && openHash(hash)) { e.preventDefault(); history.replaceState(history.state, '', hash); return; }
      if (path && ridOf(path)) {      // запись того же раздела — подгрузить справа, как из списка
        e.preventDefault();
        open(path, true, true).then(function () { if (hash) openHash(hash); });
        return;
      }
    }
    var b = e.target.closest('[data-ref-back]');
    if (!b) return;
    e.preventDefault();
    if (history.state && history.state.ref) history.back();
    else { syncUrl(true, base); open(base, false); }
    var cur = list.querySelector('a[aria-current]');
    setTimeout(function () { (cur || q).focus({ preventScroll: false }); }, 0);
  });
  window.addEventListener('popstate', function () {
    var p = new URLSearchParams(location.search);
    var f = (p.get('f') || '').split(',').filter(Boolean);
    boxes.forEach(function (b) { b.checked = f.indexOf(b.value) >= 0; });
    if (only) only.checked = p.get('only') === '1';
    q.value = p.get('q') || '';
    apply(false);
    open(location.pathname, false, false);
  });

  apply(false);
  if (location.hash) openHash(location.hash);
  var cur = list.querySelector('a[aria-current]');     // открытая запись — в середину списка (прокручивается только список)
  if (cur && !narrow.matches) list.scrollTop = Math.max(0, cur.offsetTop - list.clientHeight / 2);
})();
