/* Ширма Мастера на «Отряде».
   Кнопка «Ширма» открывает боковую панель, страница остаётся рабочей (панель не модальная). В панели — поиск по разделам
   и терминам глоссария, раздел подгружается из справочника (/ref/rules/<id>?frag=1). «Закрепить раздел» поднимает его
   наверх списка, а закреплённый раздел, открытый последним, ширма показывает сразу при следующем открытии
   (запоминается в этом браузере). Esc закрывает термин, потом раздел, потом ширму. */
(function () {
  var dlg = document.querySelector('[data-gms]');
  if (!dlg) return;
  var me = document.currentScript, glossUrl = me && me.dataset.glossJson;
  var toggles = document.querySelectorAll('[data-gms-toggle]');
  var q = dlg.querySelector('[data-gms-q]'), index = dlg.querySelector('[data-gms-index]'), view = dlg.querySelector('[data-gms-view]');
  var content = dlg.querySelector('[data-gms-content]'), pinBtn = dlg.querySelector('[data-gms-pin]');
  var list = dlg.querySelector('[data-gms-list]'), pinned = dlg.querySelector('[data-gms-pinned]'), pinnedH = dlg.querySelector('[data-gms-pinned-h]');
  var termsUl = dlg.querySelector('[data-gms-terms]'), termsH = dlg.querySelector('[data-gms-terms-h]'), emptyP = dlg.querySelector('[data-gms-empty]');
  var rulesBase = dlg.dataset.rules, glossBase = dlg.dataset.glossUrl, camp = dlg.dataset.camp;
  var KEY = 'gms:pinned', LAST = 'gms:last', current = '', terms = null;

  function store(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }
  function pins() { try { return JSON.parse(store(KEY) || '[]'); } catch (e) { return []; } }

  function renderPins() {
    var ids = pins();
    pinned.innerHTML = '';
    ids.forEach(function (id) {
      var li = list.querySelector('[data-gms-sec="' + id + '"]');
      if (!li) return;
      var copy = li.cloneNode(true);
      copy.removeAttribute('data-gms-sec');
      pinned.appendChild(copy);
    });
    Array.prototype.forEach.call(list.querySelectorAll('[data-gms-sec]'), function (li) {
      li.querySelector('.gms-pin-ic').hidden = ids.indexOf(li.dataset.gmsSec) < 0;
    });
    Array.prototype.forEach.call(pinned.querySelectorAll('.gms-pin-ic'), function (i) { i.hidden = false; });
    pinnedH.hidden = !pinned.children.length || !!q.value.trim();
    pinned.hidden = !!q.value.trim();
  }

  function setOpen(open) {
    if (open) {
      if (!dlg.open) dlg.show();
      var last = store(LAST);
      if (last && !current && pins().indexOf(last) >= 0 && list.querySelector('[data-gms-sec="' + last + '"]')) show('rules/' + last, false);
      setTimeout(function () { (view.hidden ? q : content.querySelector('.ref-title') || q).focus({ preventScroll: true }); }, 0);
    } else if (dlg.open) dlg.close();
    Array.prototype.forEach.call(toggles, function (b) { b.setAttribute('aria-expanded', open ? 'true' : 'false'); });
    if (!open && toggles[0]) toggles[0].focus();
  }

  function show(path, focus) {
    var url = path.indexOf('rules/') === 0 ? rulesBase + '/' + path.slice(6) : glossBase + '/' + path.slice(path.indexOf('/') + 1);
    current = path;
    view.hidden = false; index.hidden = true;
    content.setAttribute('aria-busy', 'true');
    var isRule = path.indexOf('rules/') === 0, id = path.slice(path.indexOf('/') + 1);
    pinBtn.hidden = !isRule || id === 'changes';
    pinBtn.setAttribute('aria-pressed', pins().indexOf(id) >= 0 ? 'true' : 'false');
    pinBtn.textContent = pins().indexOf(id) >= 0 ? '★ Закреплено' : 'Закрепить раздел';
    if (isRule) store(LAST, id);
    return fetch(url + '?frag=1&c=' + camp, { credentials: 'same-origin' }).then(function (r) { return r.text(); }).then(function (html) {
      content.innerHTML = html;
      content.removeAttribute('aria-busy');
      document.dispatchEvent(new CustomEvent('gloss:scan', { detail: content }));
      dlg.querySelector('.gms-body').scrollTop = 0;
      if (focus) { var h = content.querySelector('.ref-title'); if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); } }
    });
  }

  function back() {
    current = ''; store(LAST, '');
    view.hidden = true; index.hidden = false; content.innerHTML = '';
    q.focus();
  }

  function loadTerms() {
    if (terms || !glossUrl) return Promise.resolve(terms || []);
    return fetch(glossUrl, { credentials: 'same-origin' }).then(function (r) { return r.json(); }).then(function (d) { terms = d.terms; return terms; });
  }

  function filter() {
    var s = q.value.trim().toLowerCase(), shown = 0;
    Array.prototype.forEach.call(list.children, function (li) {
      if (li.hasAttribute('data-gms-grp')) return;
      var ok = !s || li.dataset.n.indexOf(s) >= 0;
      li.hidden = !ok; if (ok) shown++;
    });
    var grp = null;
    Array.prototype.forEach.call(list.children, function (li) {
      if (li.hasAttribute('data-gms-grp')) { grp = li; li.hidden = true; return; }
      if (!li.hidden && grp) grp.hidden = false;
    });
    renderPins();
    termsUl.innerHTML = ''; termsH.hidden = true;
    if (!s) { emptyP.hidden = true; return; }
    loadTerms().then(function (all) {
      var hits = all.filter(function (t) { return t.term.toLowerCase().indexOf(s) >= 0 || t.forms.some(function (f) { return f.replace(/=$/, '').indexOf(s) === 0; }); }).slice(0, 12);
      hits.forEach(function (t) {
        var li = document.createElement('li'), b = document.createElement('button');
        b.type = 'button'; b.className = 'gms-item'; b.dataset.gmsOpen = 'glossary/' + t.id;
        var sp = document.createElement('span'), bb = document.createElement('b'), sm = document.createElement('small');
        bb.textContent = t.term; sm.textContent = t.group + ': ' + t.text;
        sp.appendChild(bb); sp.appendChild(sm); b.appendChild(sp); li.appendChild(b); termsUl.appendChild(li);
      });
      termsH.hidden = !hits.length;
      emptyP.hidden = shown + hits.length > 0;
    });
  }

  document.addEventListener('screen:saved', function (e) {      // текст поправили карандашом (static/screen-edit.js)
    terms = null; if (e.detail.gloss) glossUrl = e.detail.gloss;
    var n = dlg.querySelector('[data-gms-changed]');
    if (n) { n.textContent = e.detail.changed; n.hidden = !e.detail.changed; }
    if (!e.detail.list) return;                                   // свой раздел или хоумрул: список и рамка — заново
    list.innerHTML = e.detail.list; dlg.querySelector('[data-gms-camp]').innerHTML = e.detail.camp; filter();
    if (!dlg.open || !e.detail.kind || e.detail.kind !== 'sec') return;
    if (e.detail.open) show('rules/' + e.detail.open, true);
    else if (!view.hidden && !/changes$/.test(current)) back();
  });
  Array.prototype.forEach.call(toggles, function (b) { b.addEventListener('click', function () { setOpen(!dlg.open); }); });
  dlg.querySelector('[data-gms-close]').addEventListener('click', function () { setOpen(false); });
  dlg.querySelector('[data-gms-back]').addEventListener('click', back);
  q.addEventListener('input', filter);
  q.addEventListener('keydown', function (e) {
    if (e.key === 'Enter') { e.preventDefault(); var f = index.querySelector('li:not([hidden]) > [data-gms-open]'); if (f) f.click(); }
  });
  dlg.addEventListener('click', function (e) {
    var b = e.target.closest('[data-gms-open]');
    if (b) { show(b.dataset.gmsOpen, true); return; }
    var a = e.target.closest('a[href]');       // ссылки на разделы ширмы и термины — внутри панели
    if (a && content.contains(a)) {
      var href = a.getAttribute('href');
      if (href.indexOf(rulesBase + '/') === 0) { e.preventDefault(); show('rules/' + href.slice(rulesBase.length + 1), true); }
      else if (href.indexOf(glossBase + '/') === 0) { e.preventDefault(); show('glossary/' + href.slice(glossBase.length + 1), true); }
    }
  });
  pinBtn.addEventListener('click', function () {
    var id = current.slice(current.indexOf('/') + 1), ids = pins(), i = ids.indexOf(id);
    if (i >= 0) ids.splice(i, 1); else ids.push(id);
    store(KEY, JSON.stringify(ids));
    pinBtn.setAttribute('aria-pressed', i < 0 ? 'true' : 'false');
    pinBtn.textContent = i < 0 ? '★ Закреплено' : 'Закрепить раздел';
    renderPins();
  });
  dlg.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape' || e.defaultPrevented) return;
    e.preventDefault();
    if (!view.hidden) back(); else setOpen(false);
  });
  dlg.addEventListener('cancel', function (e) { e.preventDefault(); });
  renderPins();
})();
