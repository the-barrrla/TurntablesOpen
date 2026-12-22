/* Окно справочника поверх листа героя (templates/_ref_peek.html, ссылки — turntables/ref_links.py).
   Ссылка в тексте листа (a[data-ref-link]: заклинание, класс, подкласс, раса, существо) открывает запись в окне, и лист
   со всем раскрытым остаётся на месте. Запись — та же, что справа в справочнике (?frag=1), без служебного: закладки,
   заметки, фото, «Показать на ТВ» — это в самом справочнике, кнопка «Открыть в справочнике». Ссылки внутри окна
   открываются в нём же, «‹» возвращает прежнюю запись. Ctrl/⌘/Shift-щелчок и средняя кнопка — как у обычной ссылки;
   запись не загрузилась — обычный переход. */
(function () {
  var dlg = document.getElementById('ref-peek');
  if (!dlg || !window.fetch || typeof dlg.showModal !== 'function') return;
  var body = dlg.querySelector('[data-peek-body]'), kindEl = dlg.querySelector('[data-peek-kind]');
  var full = dlg.querySelector('[data-peek-full]'), fullT = dlg.querySelector('[data-peek-full-t]');
  var backBtn = dlg.querySelector('[data-peek-back]');
  var STRIP = '.ref-back, .md-box, .ref-tools, .ref-tv, .ref-actions, .ref-report-line, .ref-report, .sb-tools, script';
  var stack = [], cur = null, ctl = null, seq = 0;

  function kindOf(a) {
    var t = a.getAttribute('title') || '', i = t.indexOf(':');
    return i > 0 ? t.slice(0, i) : 'Справочник';
  }

  function openHash(hash) {
    var el = null;
    try { el = hash && hash.length > 1 && body.querySelector('#' + CSS.escape(decodeURIComponent(hash.slice(1)))); } catch (e) { el = null; }
    if (!el) { dlg.scrollTop = 0; return; }
    if (el.tagName === 'DETAILS') el.open = true;
    el.scrollIntoView({ block: 'start' });
    var s = el.querySelector('summary') || el;
    if (s.tabIndex < 0 && s.tagName !== 'SUMMARY') s.tabIndex = -1;
    s.focus({ preventScroll: true });
  }

  function show(entry, push, from) {
    var u = new URL(entry.href, location.href);
    if (u.origin !== location.origin) return Promise.reject(new Error('чужой сайт'));
    var hash = u.hash; u.hash = '';
    var my = ++seq;
    if (ctl) ctl.abort();
    ctl = window.AbortController ? new AbortController() : null;
    if (from) from.classList.add('is-loading');
    body.setAttribute('aria-busy', 'true');
    u.searchParams.set('frag', '1');
    return fetch(u.pathname + u.search, { credentials: 'same-origin', signal: ctl ? ctl.signal : undefined })
      .then(function (r) { if (!r.ok) throw new Error(String(r.status)); return r.text(); })
      .then(function (html) {
        if (my !== seq) return;
        if (push && cur) stack.push(cur);
        cur = entry;
        var tpl = document.createElement('template');
        tpl.innerHTML = html;
        tpl.content.querySelectorAll(STRIP).forEach(function (n) { n.remove(); });
        body.replaceChildren(tpl.content);
        body.removeAttribute('aria-busy');
        var h = body.querySelector('.ref-title, h2, h1');
        if (h) { h.id = 'ref-peek-t'; dlg.setAttribute('aria-labelledby', 'ref-peek-t'); }
        else { dlg.removeAttribute('aria-labelledby'); dlg.setAttribute('aria-label', entry.kind); }
        kindEl.textContent = entry.kind;
        var monster = /^\/bestiary\//.test(u.pathname);
        full.href = entry.href;
        fullT.textContent = monster ? 'Открыть в бестиарии' : 'Открыть в справочнике';
        backBtn.hidden = !stack.length;
        if (!dlg.open) dlg.showModal();
        document.dispatchEvent(new CustomEvent('gloss:scan', { detail: body }));
        if (window.clampInit) window.clampInit(body);
        openHash(hash);
        if (!hash) { var t = h || body; t.tabIndex = -1; t.focus({ preventScroll: true }); }
      })
      .finally(function () { if (from) from.classList.remove('is-loading'); });
  }

  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[data-ref-link], a[href^="#"]');
    if (!a || e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    var inside = dlg.open && dlg.contains(a), href = a.getAttribute('href') || '';
    if (href.charAt(0) === '#') {                       // якорь внутри записи (подкласс того же класса) — там же, в окне
      if (!inside) return;
      e.preventDefault(); openHash(href); return;
    }
    e.preventDefault();
    var entry = { href: a.href, kind: kindOf(a) };
    show(entry, inside, a).catch(function (err) {
      if (err && err.name === 'AbortError') return;
      location.href = entry.href;                       // не вышло показать в окне — обычный переход
    });
  });

  backBtn.addEventListener('click', function () {
    var prev = stack.pop();
    if (prev) show(prev, false).catch(function () { location.href = prev.href; });
  });
  dlg.addEventListener('click', function (e) {
    if (e.target.closest('[data-close-dialog]')) dlg.close();
  });
  dlg.addEventListener('close', function () {
    stack = []; cur = null; seq++;
    if (ctl) ctl.abort();
    body.replaceChildren();
  });
})();
