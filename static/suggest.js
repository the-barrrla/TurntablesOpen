/* Поле с подсказками: <input data-suggest="race">, списки — в <script type="application/json" id="suggest-data">
   ({race: [{v: "Эльф", a: ["псевдоним", …]}, …]}). До 8 пунктов: сначала то, что начинается с введённого
   (название или псевдоним), потом — где оно в середине. Можно вписать и своё, не из списка.
   data-suggest-start — только совпадения с начала слова (имена людей). «ё» и «е» при поиске — одна буква.
   data-suggest-list="id" — свой источник списков вместо #suggest-data (на странице их может быть несколько); большой
   список может прийти отдельным скриптом: window.SUGGEST_LISTS[id] — функция, которая его возвращает (ritual-names.js).
   У пункта можно указать h — пояснение второй строкой и f — поля той же формы, которые заполняются при выборе
   ({max: 10, reset: "none"}: так «Свой ресурс» трекера подставляет количество и «вручную»).
   <input data-suggest-src="/url">: список берётся с сервера один раз ({monsters: [{name, en, cr, hp, …}]} — бестиарий),
   подсказки показываются только по введённому; Enter без выбора берёт первую. При выборе поле шлёт событие
   «suggest-pick» с выбранным пунктом в detail. */
(function () {
  'use strict';
  var MAX = 8, data = {}, box = null, cur = null, items = [], active = -1, srcs = {};
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); };
  function lists(id) {
    id = id || 'suggest-data';
    if (!data[id]) {
      var el = document.getElementById(id), own = (window.SUGGEST_LISTS || {})[id];
      try { data[id] = own ? own() : el ? JSON.parse(el.textContent) : {}; } catch (e) { data[id] = {}; }
    }
    return data[id];
  }
  function low(s) { return s.toLowerCase().replace(/ё/g, 'е'); }
  function match(list, q, startOnly) {
    q = low(q.trim());
    var starts = [], inside = [];
    list.some(function (o) {
      if (starts.length >= MAX) return true;       // первые места уже заняты — дальше список не нужен
      if (!q) { starts.push({o: o}); return; }
      var names = [o.v].concat(o.a || []), best = null;
      names.forEach(function (n) {
        var i = low(n).indexOf(q);
        if (i < 0 || (startOnly && i)) return;
        var rank = i === 0 ? 0 : 1;
        if (!best || rank < best.rank || (rank === best.rank && n === o.v)) best = {rank: rank, via: n === o.v ? null : n};
      });
      if (best) (best.rank ? inside : starts).push({o: o, via: best.via});
    });
    return starts.concat(inside).slice(0, MAX);
  }
  function hide() { if (box) box.hidden = true; items = []; active = -1; }
  // список с сервера (бестиарий): грузится один раз на адрес, потом ищем у себя
  function fromSrc(url) {
    if (!srcs[url]) srcs[url] = fetch(url, {credentials: 'same-origin'}).then(function (r) { return r.json(); }).then(function (j) {
      return (j.monsters || j.items || j).map(function (m) {
        var name = String(m.name || m.v || ''), mine = / ★$/.test(name);
        return {v: name.replace(/ ★$/, ''), a: m.en ? [m.en] : [], ref: m.ref || '', mine: mine,
                note: [mine ? 'ваше' : '', m.cr !== undefined && m.cr !== '' ? 'опасность ' + m.cr : '', m.hp ? 'хиты ' + m.hp : '', m.ac ? 'КД ' + m.ac : ''].filter(Boolean).join(' · ')};
      });
    }).catch(function () { delete srcs[url]; return []; });
    return srcs[url];
  }
  var timer = null;
  function show(input) {
    cur = input;
    if (input.dataset.suggestUrl) { remote(input); return; }
    if (input.dataset.suggestSrc) {
      var q = input.value;
      if (!q.trim()) { hide(); return; }
      fromSrc(input.dataset.suggestSrc).then(function (list) {
        if (input !== cur || input.value !== q) return;
        items = match(list, q);
        render(input);
      });
      return;
    }
    var list = lists(input.dataset.suggestList)[input.dataset.suggest] || [];
    items = match(list, input.value, input.hasAttribute('data-suggest-start'));
    if (items.length === 1 && items[0].o.v.toLowerCase() === input.value.trim().toLowerCase() && !items[0].via) items = [];
    render(input);
  }
  // подсказки с сервера (поле поиска шапки): до трёх совпадений, выбор ведёт по ссылке
  function remote(input) {
    clearTimeout(timer);
    var q = input.value.trim();
    if (!q) { hide(); return; }
    timer = setTimeout(function () {
      fetch(input.dataset.suggestUrl + '?q=' + encodeURIComponent(q), {credentials: 'same-origin'})
        .then(function (r) { return r.ok ? r.json() : []; })
        .then(function (list) {
          if (input !== cur || input.value.trim() !== q) return;
          items = list.slice(0, 3).map(function (it) { return {o: {v: it.title}, via: it.kind, href: it.href}; });
          render(input);
        })
        .catch(function () { hide(); });
    }, 150);
  }
  function render(input) {
    if (!items.length) { hide(); return; }
    if (!box) {
      box = document.createElement('div');
      box.className = 'suggest-box';
      box.addEventListener('mousedown', function (e) {
        var li = e.target.closest('[data-i]');
        if (li) { e.preventDefault(); pick(+li.dataset.i); }
      });
    }
    var host = input.closest('dialog') || document.body;
    if (box.parentNode !== host) host.appendChild(box);
    active = -1;
    box.innerHTML = items.map(function (it, i) {
      return '<div class="suggest-item" data-i="' + i + '">' + esc(it.o.v) + (it.via ? ' <span class="muted small">(' + esc(it.via) + ')</span>' : '') +
        (it.o.note ? ' <span class="suggest-note muted small">' + esc(it.o.note) + '</span>' : '') +
        (it.o.h ? '<span class="suggest-hint">' + esc(it.o.h) + '</span>' : '') + '</div>';
    }).join('');
    var r = input.getBoundingClientRect(), hr = host === document.body ? {left: -window.scrollX, top: -window.scrollY} : host.getBoundingClientRect();
    box.style.left = (r.left - hr.left + (host === document.body ? 0 : host.scrollLeft)) + 'px';
    box.style.top = (r.bottom - hr.top + (host === document.body ? 0 : host.scrollTop)) + 'px';
    box.style.width = r.width + 'px';
    box.hidden = false;
  }
  function pick(i) {
    if (!cur || !items[i]) return;
    if (items[i].href) { location.href = items[i].href; return; }
    var o = items[i].o, el = cur, f = o.f, form = cur.form;   // до события input: оно заново строит список (items)
    el.value = o.v;
    el.dispatchEvent(new Event('input', {bubbles: true}));
    if (f && form) Object.keys(f).forEach(function (k) {     // поля той же формы: количество, «когда восстанавливается»
      var fld = form.elements[k];
      if (!fld || fld.value === String(f[k])) return;
      fld.value = f[k];
      fld.dispatchEvent(new Event('input', {bubbles: true}));
      fld.dispatchEvent(new Event('change', {bubbles: true}));   // у <select> — обновить его обёртку (selects.js)
    });
    hide();
    el.dispatchEvent(new CustomEvent('suggest-pick', {bubbles: true, detail: o}));
  }
  function mark(i) {
    active = (i + items.length) % items.length;
    box.querySelectorAll('.suggest-item').forEach(function (el, k) { el.classList.toggle('active', k === active); });
  }
  var SEL = 'input[data-suggest], input[data-suggest-url], input[data-suggest-src]';
  document.addEventListener('focusin', function (e) { if (e.target.matches && e.target.matches(SEL)) show(e.target); });
  document.addEventListener('input', function (e) { if (e.target === cur && e.target.matches(SEL)) show(e.target); });
  document.addEventListener('focusout', function (e) { if (e.target === cur) setTimeout(hide, 100); });
  document.addEventListener('keydown', function (e) {
    if (e.target !== cur || !box || box.hidden || !items.length) return;
    if (e.key === 'ArrowDown') { e.preventDefault(); mark(active + 1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); mark(active - 1); }
    else if (e.key === 'Enter' && (active >= 0 || cur.dataset.suggestSrc)) { e.preventDefault(); pick(active >= 0 ? active : 0); }
    else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); hide(); }
  });
})();
