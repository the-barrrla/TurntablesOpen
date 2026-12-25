/* Фракции (turntables/factions.py): список, страница фракции, схема связей, мастерская герба. Считает всё сервер: любое действие —
   POST, после него страница перечитывает себя и подменяет #fcn-root и закрытые окна. У игрока отсюда работает только обновление.
   Герб рисует сервер по адресу /crest/<строка>.svg, поэтому просмотр в мастерской — смена адреса картинки. */
(function () {
  'use strict';
  var doc = document, root = doc.getElementById('fcn-root');
  if (!root) return;
  var busy = null, again = false, last = root.innerHTML;
  var MINUS = '\u2212';

  function $(s, el) { return (el || doc).querySelector(s); }
  function all(s, el) { return Array.prototype.slice.call((el || doc).querySelectorAll(s)); }
  function signed(n) { return n > 0 ? '+' + n : n < 0 ? MINUS + -n : '0'; }
  function clamp(n) { return Math.max(-10, Math.min(10, n)); }
  function sure(b) { return !b.dataset.sure ? Promise.resolve(true) : window.sure ? window.sure(b.dataset.sure, b.dataset.sureYes) : Promise.resolve(confirm(b.dataset.sure)); }

  /* ---------- отправка ---------- */
  function post(url, data) {
    var fd = data instanceof FormData ? data : new FormData();
    if (fd !== data) Object.keys(data).forEach(function (k) { fd.append(k, data[k]); });
    fd.set('csrf_token', (window.LIVE || {}).csrf || '');
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) {
      return r.json().catch(function () { return {ok: false, error: 'Не получилось. Обновите страницу.'}; });
    }).catch(function () { return {ok: false, error: 'Нет связи с сайтом.'}; });
  }
  function say(j, box) {
    var e = box && $('.fcn-err', box);
    if (e) e.textContent = j.ok ? '' : j.error;
    else if (!j.ok && window.Toast) Toast.error(j.error);
    if (j.ok && j.text && window.Toast) Toast.ok(j.text);
  }
  function send(url, data, b, box) {
    if (b) {
      if (b.getAttribute('aria-busy')) return Promise.resolve({ok: false});
      b.setAttribute('aria-busy', 'true');
    }
    return post(url, data).then(function (j) {
      if (b) b.removeAttribute('aria-busy');
      say(j, box);
      if (j.ok && j.url) { location.href = j.url; return j; }
      if (j.ok) return refresh().then(function () { return j; });
      return j;
    });
  }

  /* ---------- перечитать себя: введённое, но не отправленное, остаётся ---------- */
  function refresh() {
    if (busy) { again = true; return busy; }
    busy = fetch(location.href, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.ok ? r.text() : Promise.reject(r.status); }).then(function (html) {
      var page = new DOMParser().parseFromString(html, 'text/html'), next = page.getElementById('fcn-root');
      if (!next) { location.reload(); return; }
      root.dataset.v = next.dataset.v;
      if (next.innerHTML !== last) swap(next);
      all('dialog.fcn, #fcn-lists').forEach(function (d) {
        var n = page.getElementById(d.id);
        if (n && !d.open && n.innerHTML !== d.innerHTML && d.id !== 'fcn-crest') d.innerHTML = n.innerHTML;
      });
      ready();
    }).catch(function (e) { if (e === 404) location.href = $('.cw-head-acts a[href]') ? $('.cw-head-acts a[href]').href : '/'; }).then(function () {
      busy = null;
      if (again) { again = false; return refresh(); }
    });
    return busy;
  }
  function dirty(el) {
    if (el.type === 'checkbox' || el.type === 'radio') return el.checked !== el.defaultChecked;
    if (el.tagName === 'SELECT') return el.selectedIndex > 0 && !el.options[el.selectedIndex].defaultSelected;
    return el.value !== el.defaultValue;
  }
  function swap(next) {
    var keep = {}, act = doc.activeElement, focus = act && root.contains(act) ? act.id : '', y = window.scrollY;
    all('input[id], textarea[id], select[id]', root).forEach(function (el) { if (!('sent' in el.dataset) && dirty(el)) keep[el.id] = el.value; });
    last = next.innerHTML;
    root.innerHTML = last;
    Object.keys(keep).forEach(function (id) { var el = doc.getElementById(id); if (el && root.contains(el)) el.value = keep[id]; });
    var f = focus && doc.getElementById(focus);
    if (f && !f.disabled) f.focus({preventScroll: true});
    if (Math.abs(window.scrollY - y) > 1) window.scrollTo({left: window.scrollX, top: y, behavior: 'instant'});
  }

  /* ---------- «Изменить отношение» ---------- */
  function base(f) { var w = f.elements.who, s = f.dataset.scores ? JSON.parse(f.dataset.scores) : {}; return w && w.value && w.value in s ? s[w.value] : +f.dataset.score; }
  function plan(f) {           // что станет: деление на шкале, строка под формой, кнопка
    var from = base(f), pick = $('input[name=delta]:checked', f), to = f.elements.to.value !== '' ? +f.elements.to.value : pick ? clamp(from + +pick.value) : null;
    all('[data-to]', f).forEach(function (b) {
      var n = +b.dataset.to;
      b.classList.toggle('on', n === from);
      b.classList.toggle('next', to !== null && n === to && to !== from);
      b.classList.toggle('way', to !== null && n !== from && n !== to && n > Math.min(from, to) && n < Math.max(from, to));
    });
    var line = $('[data-fcn-will]', f), hit = to !== null && $('[data-to="' + to + '"]', f);
    line.textContent = hit && to !== from ? 'Было ' + signed(from) + ', станет ' + hit.getAttribute('aria-label') : to !== null && to === from ? 'Шкала уже на краю' : '';
    $('button.btn', f).disabled = to === null || to === from;
  }
  function ready() { all('form.fcn-change').forEach(plan); all('.fcn-perk textarea').forEach(grow); }
  function grow(t) { t.style.height = 'auto'; if (t.scrollHeight) t.style.height = t.scrollHeight + 2 + 'px'; }

  /* ---------- нажатия ---------- */
  doc.addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b || !b.closest('.fcn')) return;
    var d = b.dataset, li = b.closest('li'), url = root.dataset.url;
    if (d.to !== undefined && b.closest('[data-fcn-scale]')) {
      var f = b.form, was = f.elements.to.value === d.to;
      all('input[name=delta]', f).forEach(function (i) { i.checked = false; });
      f.elements.to.value = was ? '' : d.to;
      plan(f);
    } else if (d.fcnQuick) quick(b.closest('[data-faction]'), +d.fcnQuick);
    else if (d.fcnHint) send(li.dataset.url, {action: 'hint', event: li.dataset.event, to: li.dataset.to, v: d.fcnHint}, b);
    else if (d.fcnDo) sure(b).then(function (ok) { if (ok) send(b.closest('[data-do-url]').dataset.doUrl, JSON.parse(d.fcnDo), b); });
    else if (d.fcnFill) fill(d.fcnFill, d.url, d.title, JSON.parse(d.fields || '{}'));
    else if ('fcnAsk' in d) question(li);
    else if ('fcnNobody' in d) send(url, {action: 'nobody', ask: li.dataset.ask}, b);
    else if ('fcnSkip' in d) send(url, {action: 'words', key: b.form.elements.key.value, to: 'skip'}, b);
    else if (d.fcnBack) send(url, {action: 'back', faction: d.fcnBack}, b);
    else if (d.fcnAct) sure(b).then(function (ok) { if (ok) send(url, {action: d.fcnAct, v: d.v || ''}, b); });
    else if (d.fcnOpen) send(url, {action: 'open', part: d.fcnOpen}, b);
    else if ('fcnVoid' in d) send(url, {action: 'void', event: li.dataset.event}, b);
    else if (d.fcnShow) send(url, {action: 'show', event: li.dataset.event, show: d.fcnShow}, b);
    else if (d.fcnFlip) send(url, {action: 'member_set', member: li.dataset.member, flip: d.fcnFlip}, b);
    else if ('fcnOut' in d) send(url, {action: 'member_set', member: li.dataset.member, del: 1}, b);
    else if (d.node) node(b);
    else if ('fcnLink' in d) pair(d.a, d.b, d);
    else if (d.fcnCrest) forge(d.fcnCrest, d.spec);
  });
  doc.addEventListener('change', function (e) {
    var el = e.target, f = el.closest && el.closest('form.fcn-change');
    if (f) { if (el.name === 'delta') f.elements.to.value = ''; plan(f); }
    if (el.dataset.gives) { var known = JSON.parse(el.dataset.gives); if (el.value.trim() in known) el.form.elements.gives.value = known[el.value.trim()]; }          // звание уже описывали
    if ('fcnRank' in el.dataset && el.value !== el.defaultValue) {
      el.dataset.sent = '';
      send(root.dataset.url, {action: 'member_set', member: el.closest('li').dataset.member, rank: el.value});
    }
  });
  doc.addEventListener('input', function (e) { if (e.target.closest && e.target.closest('.fcn-perk')) grow(e.target); });
  doc.addEventListener('keydown', function (e) { if (e.key === 'Enter' && 'fcnRank' in e.target.dataset) e.target.blur(); });
  doc.addEventListener('submit', function (e) {
    var f = e.target;
    if (!f.matches || !f.matches('[data-fcn-form]')) return;
    e.preventDefault();
    var box = f.closest('dialog');
    send(f.dataset.url, new FormData(f), $('button.btn:not([type=button])', f), f).then(function (j) {
      if (!j.ok) return;
      if (box) box.close();
      if (f.classList.contains('fcn-change')) clean(f);
      else if (f.classList.contains('fcn-add')) { var now = $('.fcn-add', root); if (now) { now.reset(); all('select', now).forEach(function (s) { s.dispatchEvent(new Event('change', {bubbles: true})); }); } }
    });
  });
  function clean(f) {
    var now = root.contains(f) || !f.isConnected ? $('form.fcn-change', root) : f;
    if (!now) return;
    now.reset(); now.elements.to.value = '';
    all('select', now).forEach(function (s) { s.dispatchEvent(new Event('change', {bubbles: true})); });
    plan(now);
  }

  /* ---------- список: «−» и «+» открывают то же окно ---------- */
  function quick(card, dir) {
    var dlg = $('#fcn-ch'), f = $('form', dlg);
    f.reset();
    f.dataset.url = card.dataset.edit; f.dataset.score = card.dataset.score; f.elements.to.value = '';
    $('#fcn-ch-t').textContent = card.dataset.name;
    $('[data-fcn-unknown]', dlg).hidden = !!card.dataset.known;
    $('input[name=delta][value="' + dir + '"]', f).checked = true;
    say({ok: true}, f); plan(f);
    dlg.showModal();
    if (window.matchMedia('(hover: hover)').matches) f.elements.why.focus();
  }

  /* ---------- «Кому это важно?»: окно с ответом; подсказанные фракции сверху ---------- */
  function question(li) {
    if (li.dataset.kind === 'week') { fill('fcn-week', root.dataset.url, li.dataset.title, {ask: li.dataset.ask}); return; }
    var d = li.dataset, dlg = $('#fcn-deed'), f = $('form', dlg), hint = JSON.parse(d.hint || '{}');
    f.reset();
    f.elements.ask.value = d.ask; f.elements.why.value = d.why;
    $('input[name=show][value="' + d.show + '"]', f).checked = true;
    all('[data-vote]', f).forEach(function (row) {
      var v = hint[row.dataset.vote];
      row.classList.toggle('hinted', v !== undefined);
      if (v !== undefined) $('input[value="' + v + '"]', row).checked = true;
    });
    say({ok: true}, f);
    dlg.showModal();
    $('.fcn-votes', dlg).scrollTop = 0;
  }
  /* окно с формой: заголовок, адрес и значения полей приходят с кнопки */
  function fill(id, url, title, fields) {
    var dlg = doc.getElementById(id), f = $('form', dlg), h = $('[data-fcn-title]', dlg);
    f.reset(); f.dataset.url = url;
    if (h) h.textContent = title;
    all('input[type=hidden]:not([name=action])', f).forEach(function (i) { i.value = ''; });
    Object.keys(fields).forEach(function (k) {
      var el = f.elements[k], v = fields[k];
      if (!el) return;
      if (el.type === 'checkbox') el.checked = !!v;
      else el.value = v;
      if (el.tagName === 'SELECT') el.dispatchEvent(new Event('change', {bubbles: true}));
    });
    if (id === 'fcn-rank') { f.elements.tv.closest('label').hidden = !fields.tv; $('[data-fcn-secret]', f).hidden = !!fields.tv; }
    say({ok: true}, f);
    dlg.showModal();
  }
  function asked() {                       // пришли по уведомлению: сразу открыть этот вопрос
    var id = new URLSearchParams(location.search).get('ask'), li = id && $('[data-ask="' + id + '"]', root);
    if (id) history.replaceState(null, '', location.pathname);
    if (li) question(li);
  }

  /* ---------- схема: первый герб, второй герб, связь ---------- */
  function node(b) {
    var first = $('.fcn-node[aria-pressed=true]', root), tip = $('[data-fcn-nethint]', root);
    if (first === b || !first) {
      b.setAttribute('aria-pressed', first ? 'false' : 'true');
      tip.textContent = first ? 'Нажмите на два герба, чтобы связать их.' : $('small', b).textContent + ' и кто ещё?';
      return;
    }
    first.setAttribute('aria-pressed', 'false');
    tip.textContent = 'Нажмите на два герба, чтобы связать их.';
    var x = first.dataset.node, y = b.dataset.node, old = all('[data-fcn-link]', root).filter(function (l) { return l.dataset.a === x && l.dataset.b === y || l.dataset.a === y && l.dataset.b === x; })[0];
    pair(x, y, old ? old.dataset : {});
  }
  function pair(x, y, d) {
    var dlg = $('#fcn-link'), f = $('form', dlg);
    f.reset();
    f.elements.a.value = x; f.elements.b.value = y; f.elements.note.value = d.note || ''; f.elements.shown.checked = !!d.shown;
    $('input[name=kind][value="' + (d.kind || 'ally') + '"]', f).checked = true;
    [['a', x], ['b', y]].forEach(function (p) {
      var n = $('[data-node="' + p[1] + '"]', root), box = $('[data-side=' + p[0] + ']', f), t = doc.createElement('b');
      t.textContent = $('small', n).textContent;
      box.replaceChildren($('img', n).cloneNode(), t);
    });
    say({ok: true}, f);
    dlg.showModal();
  }

  /* ---------- мастерская герба ---------- */
  var made = null, side = 'crest', shelf = '', icons = null;
  function crestDlg() { return $('#fcn-crest'); }
  function url(spec) { return crestDlg().dataset.base.replace('SPEC', spec.join('.')); }
  function draw() {
    var dlg = crestDlg();
    all('[data-crest-big], [data-crest-small], [data-crest-tiny]', dlg).forEach(function (i) { i.src = url(made); });
    all('[data-pick]', dlg).forEach(function (g) {
      all('button', g).forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.v === made[+g.dataset.pick] ? 'true' : 'false'); });
    });
  }
  function forge(which, spec) {
    side = which; made = spec.split('.');
    var dlg = crestDlg();
    $('#fcn-crest-t').textContent = which === 'mask' ? 'Ложный герб' : 'Герб';
    say({ok: true}, dlg);
    draw();
    if ($('#fcn-card').open) $('#fcn-card').close();
    dlg.showModal();
    $('.fcn-forge-opts', dlg).scrollTop = 0;
  }
  function any(list) { return list[Math.floor(Math.random() * list.length)]; }
  function values(n) { return all('[data-pick="' + n + '"] button', crestDlg()).map(function (b) { return b.dataset.v; }); }
  function chargeTile(id, name) {
    var b = doc.createElement('button'), s = doc.createElementNS('http://www.w3.org/2000/svg', 'svg'), u = doc.createElementNS('http://www.w3.org/2000/svg', 'use');
    b.type = 'button'; b.dataset.v = id; b.title = name; b.setAttribute('aria-label', name); b.setAttribute('aria-pressed', made[4] === id ? 'true' : 'false');
    s.setAttribute('aria-hidden', 'true'); u.setAttribute('href', crestDlg().dataset.icons + '#it-' + id);
    s.appendChild(u); b.appendChild(s);
    return b;
  }
  function find(q) {
    var box = $('.fcn-charges', crestDlg());
    q = q.trim().toLowerCase().replace(/ё/g, 'е');
    shelf = shelf || box.innerHTML;
    if (!q) { box.innerHTML = shelf; draw(); return; }
    (icons ? Promise.resolve(icons) : fetch(crestDlg().dataset.list).then(function (r) { return r.json(); }).then(function (j) { icons = j.icons; return icons; })).then(function (list) {
      var got = list.filter(function (i) { return (i.n + ' ' + (Array.isArray(i.w) ? i.w.join(' ') : i.w || '')).toLowerCase().replace(/ё/g, 'е').indexOf(q) >= 0; }).slice(0, 60);
      box.replaceChildren.apply(box, got.map(function (i) { return chargeTile(i.id, i.n); }));
      if (!got.length) box.textContent = 'Такой фигуры нет.';
    });
  }
  if (crestDlg()) {
    crestDlg().addEventListener('click', function (e) {
      var b = e.target.closest('button'), g = b && b.closest('[data-pick]');
      if (g) { made[+g.dataset.pick] = b.dataset.v; draw(); }
      else if (b && 'crestRandom' in b.dataset) {       // поле тёмное, фигура светлая: наугад выходит читаемо
        var dark = ['red', 'wine', 'iron', 'black', 'blue', 'teal', 'green', 'purple'], c = any(dark);
        made = [any(values(0)), any(values(1)), c, any(dark.filter(function (x) { return x !== c; })), any(values(4).filter(function (x) { return x !== 'none'; })), any(['gold', 'silver', 'sand'])];
        draw();
      } else if (b && 'crestSave' in b.dataset) save({spec: made.join('.')}, b);
    });
    $('#fcn-find').addEventListener('input', function (e) { find(e.target.value); });
    $('[data-crest-file]').addEventListener('change', function (e) { if (e.target.files[0]) save({file: e.target.files[0]}, $('[data-crest-save]')); e.target.value = ''; });
  }
  function save(data, b) {
    data.action = 'crest'; data.side = side;
    send(root.dataset.url, data, b, crestDlg()).then(function (j) { if (j.ok) crestDlg().close(); });
  }

  doc.addEventListener('live-data', function (e) {
    var v = ((e.detail || {}).v || {})[root.dataset.cid];
    if (v !== undefined && String(v) !== root.dataset.v) refresh();
  });
  ready();
  asked();
})();
