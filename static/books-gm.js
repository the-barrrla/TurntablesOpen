/* Книги у Мастера: раздел «Книги» (templates/books.html) и та же правка окном — из сумки героя, из добычи, из уведомления.

   Всё, что меняет Мастер, уходит на сервер сразу (POST /campaign/<id>/books/act, turntables/books.py) и возвращается свежим
   состоянием; набранный текст — через полсекунды тишины. Запросы идут по очереди: порядок правок не перепутается.
   Обложки, миниатюры, читалка «Как видит игрок» — static/books.js, стили — static/books.css. */
(function () {
  'use strict';
  var B = window.Books; if (!B || B.edit) return;
  var esc = B.esc, ic = B.ic, doc = document;
  function q(s, r) { return (r || doc).querySelector(s); }
  function qa(s, r) { return [].slice.call((r || doc).querySelectorAll(s)); }
  var COLORS = {wine: 'Вино', umber: 'Кожа', ink: 'Чернила', pine: 'Хвоя', plum: 'Слива', slate: 'Сланец', black: 'Ночь',
    rose: 'Роза', copper: 'Медь', gold: 'Золото', olive: 'Олива', sea: 'Море', violet: 'Фиалка'};
  var SIGNS = {'u-book': 'Книга', 'u-eye': 'Глаз', 'u-flame': 'Пламя', 'u-leaf': 'Лист', 'u-moon': 'Луна', 'u-sun': 'Солнце', 'u-skull': 'Череп', 'u-door-secret': 'Дверь', 'u-coins': 'Монеты', 'u-torch': 'Факел', 'u-crown': 'Корона', 'u-gem': 'Самоцвет'};
  var ST = {on: 'Есть', torn: 'Вырвана', hidden: 'Скрыта'};
  var DATA = {}, eds = [], page = null;             // состояние по кампаниям, открытые правки, раздел «Книги»
  function narrow() { return innerWidth < 900; }
  function nothing() { /* об ошибке уже сказано */ }

  /* ================= состояние и очередь запросов ================= */
  var line = Promise.resolve(), PEND = {}, pt = 0;
  function queue(fn) { var r = line.then(fn, fn); line = r.catch(nothing); return r; }
  function merge(cid, s, fresh) {
    var old = DATA[cid], full = fresh ? {} : Object.assign({}, old && old.full);
    Object.assign(full, s.full || {}); Object.keys(full).forEach(function (k) { if (!s.books[k]) delete full[k]; });
    s.full = full; DATA[cid] = s;
    Object.keys(PEND).forEach(function (uid) {      // набранное, но ещё не сохранённое, главнее пришедшего
      var p = PEND[uid], b = p.cid === cid && full[p.book]; if (!b) return;
      b.pages.forEach(function (x) { if (x.id === uid) Object.assign(x, p.set); });
    });
    draw(cid);
  }
  function load(cid) {
    var ids = eds.filter(function (E) { return E.cid === cid; }).map(function (E) { return E.id; });
    return queue(function () { return B.get('/campaign/' + cid + '/books/state?full=' + ids.join(',')).then(function (s) { merge(cid, s, true); }); });
  }
  function act(cid, what, data, quiet) {
    data = data || {}; if (what !== 'page' || !data.typed) flush();
    delete data.typed;
    return queue(function () { return B.act(cid, what, data, quiet).then(function (j) { if (j.state) merge(cid, j.state); return j; }); });
  }
  function draw(cid) {
    if (page && page.cid === cid) { page.list(); page.pane(); }
    eds.slice().forEach(function (E) { if (E.cid === cid) E.draw(); });
  }
  B.onLive = function (all) {
    Object.keys(DATA).forEach(function (k) {
      var x = all[k], S = DATA[k]; if (!x || !x.reading) return;
      var sig = JSON.stringify([x.reading, x.tv]), v = x.v !== S.v;
      if (sig !== S.sig || (S.tv && !S.tv.on)) { S.sig = sig; S.reading = x.reading; S.tv = x.tv; if (!v) draw(+k); }
      if (v && !S.busy) { S.busy = 1; load(+k).catch(function () { S.busy = 0; }); }
    });
  };

  /* набранный текст: сохраняется сам; не вышло — остаётся на экране и уходит со следующей попыткой */
  function typed(E, uid, name, val) {
    var p = PEND[uid] = PEND[uid] || {cid: E.cid, book: E.id, set: {}}; p.set[name] = val;
    qa('.tome-saved', E.insp).forEach(function (s) { s.textContent = ''; }); clearTimeout(pt); pt = setTimeout(flush, 500);
  }
  function flush() {
    clearTimeout(pt);
    Object.keys(PEND).forEach(function (uid) {
      var p = PEND[uid], set = Object.assign({}, p.set); if (p.sent === JSON.stringify(set)) return; p.sent = JSON.stringify(set);
      queue(function () { return B.act(p.cid, 'page', {book: p.book, page: uid, set: set}, true); }).then(function (j) {
        Object.keys(set).forEach(function (k) { if (p.set[k] === set[k]) delete p.set[k]; });
        if (!Object.keys(p.set).length && PEND[uid] === p) delete PEND[uid];
        merge(p.cid, j.state); note(uid, 'Сохранено');
      }, function (e) {
        p.sent = null; if (e.code === 400) { delete PEND[uid]; B.say('error', e.text); return; }
        note(uid, 'Не сохранено, повторяю', true); clearTimeout(pt); pt = setTimeout(flush, 5000);
      });
    });
  }
  function note(uid, t, stay) {
    eds.forEach(function (E) {
      var s = E.page === uid && q('.tome-saved', E.insp); if (!s) return; s.textContent = t; s.classList.toggle('bad', !!stay); clearTimeout(E.nt);
      if (!stay) E.nt = setTimeout(function () { s.textContent = ''; }, 1800);
    });
  }
  doc.addEventListener('visibilitychange', function () { if (doc.hidden) flush(); });
  addEventListener('pagehide', function () {
    Object.keys(PEND).forEach(function (uid) { var p = PEND[uid]; B.act(p.cid, 'page', {book: p.book, page: uid, set: p.set}, true, true).catch(nothing); });
  });

  // перерисовать кусок, только если он изменился; фокус остаётся на той же кнопке
  function put(el, html) {
    if (el._html === html) return false; var a = doc.activeElement, key = null;
    if (a && a !== el && el.contains(a)) key = [].map.call(a.attributes, function (x) { return /^(data-|name)/.test(x.name) ? x.name + '=' + x.value : ''; }).join('|') + a.className + ((a.closest('[data-page]') || el).getAttribute('data-page') || '');
    el._html = html; el.innerHTML = html;
    if (key) qa('button, input, textarea', el).some(function (n) {
      if ([].map.call(n.attributes, function (x) { return /^(data-|name)/.test(x.name) ? x.name + '=' + x.value : ''; }).join('|') + n.className + ((n.closest('[data-page]') || el).getAttribute('data-page') || '') !== key) return false;
      n.focus({preventScroll: true}); return true;
    });
    return true;
  }

  /* ================= меню у кнопки ================= */
  var mn = null;
  function unmenu() { if (mn) { mn.remove(); mn = null; } }
  function menu(a, html, cb) {
    var was = mn && mn._a === a; unmenu(); if (was) return;
    mn = B.el('<div class="dropdown tome-menu" role="menu">' + html + '</div>'); mn._a = a; (a.closest('dialog') || doc.body).appendChild(mn);
    var r = a.getBoundingClientRect(), w = mn.offsetWidth, h = mn.offsetHeight, x = Math.min(Math.max(8, r.right - w), innerWidth - w - 8);
    mn._y = r.top; mn.style.left = x + 'px'; mn.style.top = (r.bottom + 6 + h > innerHeight - 8 ? Math.max(8, r.top - h - 6) : r.bottom + 6) + 'px';
    mn.addEventListener('click', function (e) { var b = e.target.closest('button'), v; if (!b) return; e.stopPropagation(); v = b.getAttribute('data-v'); unmenu(); a.focus({preventScroll: true}); cb(v); });
    mn.addEventListener('keydown', function (e) {
      var l = qa('button', mn), i = l.indexOf(doc.activeElement);
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); l[(i + (e.key === 'ArrowDown' ? 1 : l.length - 1)) % l.length].focus(); }
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); unmenu(); a.focus({preventScroll: true}); }
    });
    q('button', mn).focus({preventScroll: true});
  }
  doc.addEventListener('click', function (e) { if (mn && !mn.contains(e.target) && !mn._a.contains(e.target)) unmenu(); });
  addEventListener('scroll', function (e) { if (mn && !mn.contains(e.target) && Math.abs(mn._a.getBoundingClientRect().top - mn._y) > 24) unmenu(); }, true);      // кнопка уехала — меню закрывается
  addEventListener('resize', unmenu);
  function mi(v, icon, t, cls) { return '<button type="button" role="menuitem" class="linkbtn ' + (cls || '') + '" data-v="' + v + '">' + (icon ? ic(icon) + ' ' : '') + esc(t) + '</button>'; }
  function mh(t) { return '<p class="tome-mh">' + t + '</p>'; }
  function places(S, sheet) {
    var h = (S.heroes.length ? mh('Герою') + S.heroes.map(function (x) { return mi('hero:' + x.id, 'u-user', x.name); }).join('') + mh('Место') : '') + mi('loot', 'u-chest', 'Общая добыча');
    if (!sheet) h += S.shelves.map(function (s) { return mi('shelf:' + s.id, 'u-book', s.name); }).join('') + mi('gm', 'u-eye-off', 'У вас, игроки не видят');
    return h;
  }
  function loc(v) { var p = v.split(':'); return {k: p[0], id: p[1] ? +p[1] : null}; }
  function where(l) { return l.k === 'loot' ? 'Общая добыча' : l.k === 'gm' ? 'У вас, игроки не видят' : l.name || (l.k === 'shelf' ? 'Полка' : 'Герой'); }
  function count(b) { return !b.n ? 'пустая' : b.on === b.n ? B.plural(b.n, 'страница', 'страницы', 'страниц') : b.on + ' из ' + b.n + ' открыто'; }
  function readers(S, id) { return S.reading.filter(function (r) { return r.b === id; }); }

  /* ================= картинки с компьютера: по одной, по порядку ================= */
  function pick(many, cb) { var i = doc.createElement('input'); i.type = 'file'; i.accept = 'image/*'; i.multiple = !!many; i.onchange = function () { cb([].slice.call(i.files)); }; i.click(); }
  function upload(cid, file) {
    var fd = new FormData(); fd.set('csrf_token', (window.LIVE || {}).csrf || ''); fd.set('image', file);
    return fetch('/campaign/' + cid + '/books/upload', {method: 'POST', body: fd, credentials: 'same-origin'}).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) { if (j.ok) return j; throw {text: j.error || '«' + file.name + '» не загрузилась. Возможно, файл слишком большой.'}; });
    }, function () { throw {text: 'Нет связи: «' + file.name + '» не загрузилась.'}; }).catch(function (e) { B.say('error', e.text || 'Картинка не загрузилась.'); throw e; });
  }

  /* ================= правка одной книги ================= */
  function Editor(host, cid, id, dlg) {
    var E = this; E.host = host; E.cid = cid; E.id = id; E.dlg = dlg; E.page = null; E.drag = null; E.up = ''; eds.push(E);
    host.innerHTML = '<div class="tome-ed"><header class="tome-ed-head"></header><div class="tome-ed-body"><div class="tome-ed-pages"><p class="tome-up" role="status" hidden></p><ul class="tome-pgs"></ul></div>' +
      '<aside class="tome-insp" aria-label="Страница"></aside></div><div class="tome-tvbar" hidden></div></div>';
    E.head = q('.tome-ed-head', host); E.grid = q('.tome-pgs', host); E.insp = q('.tome-insp', host); E.bar = q('.tome-tvbar', host); wire(E);
    if (E.book()) E.draw(); load(cid).catch(function () { B.say('error', 'Книга не загрузилась. Проверьте связь.'); });
  }
  Editor.prototype = {
    off: function () { var E = this; flush(); eds = eds.filter(function (x) { return x !== E; }); },
    book: function () { var S = DATA[this.cid]; return S && S.full[this.id]; },
    act: function (what, data) { data = data || {}; if (data.book === undefined) data.book = this.id; return act(this.cid, what, data).catch(nothing); },
    cur: function () { var E = this, b = E.book(); return b && b.pages.filter(function (p) { return p.id === E.page; })[0] || null; },
    open: function (uid, focus) {           // показать страницу справа (на телефоне — во весь экран)
      var E = this; E.page = uid; E.draw(); show(E.host, 'insp');
      if (focus) { var i = q('[name=t]', E.insp); if (i) i.focus({preventScroll: true}); }
    },
    draw: function () {
      var E = this, S = DATA[E.cid], b = E.book();
      if (!b) { if (S && !S.books[E.id]) { E.off(); if (E.dlg) E.dlg.close(); } return; }
      if (E.want && b.pages.some(function (p) { return p.id === E.want; })) { E.page = E.want; E.want = null; }
      if (!E.cur()) E.page = b.pages.length ? (b.pages.filter(function (p) { return p.st !== 'on'; })[0] || b.pages[0]).id : null;
      var rd = readers(S, b.id).map(function (r) { return r.name + (r.t ? ' · ' + r.t.split(/\.\s/)[0] : ''); }).join(', ');
      put(E.head, '<button type="button" class="tome-cov-btn" data-e="cover" aria-label="Обложка и правила">' + B.cover(b) + '<span class="tome-cov-ed">' + ic('u-edit') + '</span></button><div class="tome-ed-tt"><h2>' + esc(b.title) + '</h2><p class="muted">' + esc(b.author || 'Автор не указан') + '</p>' + (b.hid ? '<p class="muted tome-hid">' + ic('u-eye-off') + ' Игроки видят: ' + esc(b.alias || 'обложку без названия') + '</p>' : '') +
        (rd ? '<p class="tome-live" title="Читает ' + esc(rd) + '"><span class="tome-dot"></span><span>Читает ' + esc(rd) + '</span></p>' : '') + '</div>' +
        '<div class="tome-ed-ctl"><div class="tome-f"><span class="tome-l">Где книга</span><button type="button" class="ps-btn tome-ps" data-e="where" aria-haspopup="menu"><span class="ps-val">' + esc(where(b.loc)) + '</span><span class="ps-chev" aria-hidden="true"></span></button></div>' +
        '<div class="tome-f"><span class="tome-l">Кто может читать</span><div class="seg" role="group" aria-label="Кто может читать"><button type="button" data-acc="owner" aria-pressed="' + (b.access !== 'party') + '">У кого она</button><button type="button" data-acc="party" aria-pressed="' + (b.access === 'party') + '">Весь отряд</button></div></div>' +
        '<div class="tome-ed-btns"><button type="button" class="btn btn-ghost" data-e="preview">' + ic('u-eye') + ' Как видит игрок</button><button type="button" class="btn btn-ghost tome-tv-btn" data-e="tv" aria-pressed="' + !!(S.tv && S.tv.b === b.id) + '">' + ic('u-tv') + ' На телевизор</button>' +
        '<button type="button" class="icon-btn" data-e="more" aria-label="Ещё" aria-haspopup="menu">⋯</button></div></div>');
      if (!E.drag) put(E.grid, b.pages.map(function (p, i) {
        var sh = p.sheet ? '<span class="tome-pg-note">' + ic('u-scroll') + ' ' + esc(p.sheet.k === 'loot' ? 'Добыча' : p.sheet.name) + '</span>' : '';
        return '<li class="tome-pg st-' + p.st + (p.id === E.page ? ' sel' : '') + '" data-page="' + p.id + '" draggable="true"><button type="button" class="tome-ins" data-at="' + i + '" aria-label="Вставить сюда" tabindex="-1">' + ic('u-plus') + '</button>' +
          '<button type="button" class="tome-pg-b" aria-label="' + esc((p.t || 'Без названия') + ', ' + ST[p.st]) + '" aria-pressed="' + (p.id === E.page) + '">' + B.thumb(p) + (p.st === 'torn' ? B.stub(b.pages, 'x-' + p.id) : '') + (p.st === 'hidden' ? '<span class="tome-pg-eye">' + ic('u-eye-off') + '</span>' : '') + '</button>' +
          (p.st !== 'on' ? sh || '<button type="button" class="btn btn-small btn-ghost tome-open-btn" data-openpg="' + p.id + '">Открыть</button>' : '') + '<span class="tome-pg-t">' + esc(p.t || 'Без названия') + '</span></li>';
      }).join('') + '<li class="tome-pg add"><button type="button" class="tome-add" data-at="' + b.pages.length + '">' + ic('u-plus') + '<span>Страница</span></button></li>');
      E.grid.parentNode.classList.toggle('empty', !b.pages.length && !E.up);
      var u = q('.tome-up', E.host); u.hidden = !E.up; u.textContent = E.up; E.drawInsp(); E.drawTv();
    },
    drawInsp: function () {
      var E = this, p = E.cur(), b = E.book(), I = E.insp, a, f, i; I.classList.toggle('none', !p);
      if (!p) {
        put(I, '<div class="tome-drop"><b>В книге пока пусто</b><p class="muted">Перетащите сюда картинки страниц или добавьте первую.</p><button type="button" class="btn" data-up>' + ic('u-image') + ' Выбрать картинки</button>' +
          '<button type="button" class="btn btn-ghost" data-up-text>' + ic('u-quill') + ' Написать текстом</button></div>');
        I._k = null; return;
      }
      i = b.pages.indexOf(p); a = doc.activeElement; f = I.contains(a) && /INPUT|TEXTAREA/.test(a.tagName) ? {n: a.name, s: a.selectionStart, e: a.selectionEnd, y: a.scrollTop} : null;
      var key = JSON.stringify([p.id, p.st, p.img, p.sheet, i, b.pages.length]);
      if (I._k === key) { if (!f) { q('[name=t]', I).value = p.t; if (q('[name=text]', I).value !== p.text) q('[name=text]', I).value = p.text; } return; }
      var same = I._k && JSON.parse(I._k)[0] === p.id; I._k = key; I._html = null;
      I.innerHTML = '<div class="tome-insp-top"><button type="button" class="icon-btn tome-insp-x" aria-label="Закрыть страницу">' + ic('u-chev-l') + '</button><h3>Страница</h3>' +
        '<button type="button" class="icon-btn" data-mv="-1" title="Сдвинуть к началу" aria-label="Сдвинуть к началу"' + (i ? '' : ' disabled') + '>' + ic('u-chev-l') + '</button><span class="tome-no" title="Место в книге">' + (i + 1) + '</span>' +
        '<button type="button" class="icon-btn" data-mv="1" title="Сдвинуть к концу" aria-label="Сдвинуть к концу"' + (i < b.pages.length - 1 ? '' : ' disabled') + '>' + ic('u-chev-r') + '</button><button type="button" class="icon-btn" data-del title="Удалить" aria-label="Удалить страницу">' + ic('u-trash') + '</button></div>' +
        '<div class="tome-f"><span class="tome-l">Для игроков</span><div class="seg tome-st" role="group" aria-label="Для игроков">' + Object.keys(ST).map(function (s) { return '<button type="button" data-st="' + s + '" aria-pressed="' + (p.st === s) + '">' + ST[s] + '</button>'; }).join('') + '</div></div>' +
        '<label class="tome-f"><span class="tome-l">Название</span><input name="t" maxlength="90" autocomplete="off" value="' + esc(p.t) + '"></label>' +
        '<div class="tome-f"><span class="tome-l">Картинка</span><div class="tome-imgrow">' + (p.img ? '<span class="tome-imgrow-th">' + B.thumb(p) + '</span><button type="button" class="btn btn-ghost" data-img>Заменить</button><button type="button" class="btn btn-ghost" data-noimg>Убрать</button>'
          : '<button type="button" class="btn btn-ghost" data-img>' + ic('u-image') + ' Выбрать картинку</button>') + '</div></div>' +
        '<label class="tome-f grow"><span class="tome-l">Текст<span class="tome-saved" aria-live="polite"></span></span><textarea name="text" maxlength="20000" placeholder="' + (p.img ? 'То же, что на картинке, обычным шрифтом' : 'Текст страницы') + '">\n' + esc(p.text) + '</textarea></label>' +
        '<div class="tome-insp-foot">' + (p.sheet ? '<span class="tome-sheet-at">' + ic('u-scroll') + ' Лист: ' + esc(where(p.sheet)) + '</span><button type="button" class="btn btn-ghost" data-back>Вернуть</button>'
          : '<button type="button" class="btn btn-ghost" data-sheet aria-haspopup="menu">' + ic('u-scroll') + ' Выдать отдельным листом</button>') + '</div>';
      if (f && same) { a = q('[name=' + f.n + ']', I); a.focus({preventScroll: true}); a.setSelectionRange(f.s, f.e); a.scrollTop = f.y; }
    },
    drawTv: function () {
      var E = this, t = DATA[E.cid].tv, on = t && t.b === E.id, b = E.book(); E.bar.hidden = !on; if (!on) { E.since = 0; put(E.bar, ''); return; }
      E.since = E.since || Date.now(); var off = !t.on && Date.now() - E.since > 9000;
      put(E.bar, '<span class="tome-tvbar-t">' + ic('u-tv') + ' <b>На телевизоре</b> <span>' + esc(off ? 'Телевизор сейчас не открыт' : t.label || b.title) + '</span></span>' +
        (['img', 'text'].every(function (k) { return b.pages.some(function (p) { return p.st === 'on' && p[k]; }); }) ? '<div class="seg" role="group" aria-label="Вид на телевизоре"><button type="button" data-tvm="img" aria-pressed="' + (t.mode === 'img') + '">Картинка</button><button type="button" data-tvm="text" aria-pressed="' + (t.mode === 'text') + '">Текст</button></div>' : '') +
        '<div class="tome-tvnav"><button type="button" class="btn btn-ghost" data-tvgo="-1" aria-label="Назад"' + (t.start ? ' disabled' : '') + '>' + ic('u-chev-l') + '</button><button type="button" class="btn btn-ghost" data-tvgo="1" aria-label="Вперёд"' + (t.end ? ' disabled' : '') + '>' + ic('u-chev-r') + '</button></div>' +
        '<button type="button" class="btn btn-ghost tome-tvoff" data-tvoff>Убрать</button>');
    },
    add: function (at, items) { var E = this; E.act('addPages', {at: at, items: items}).then(function (j) { if (j && j.added) E.open(j.added, true); }); },
    files: function (list, at) {            // каждая картинка встаёт в книгу сразу, как загрузилась
      var E = this, a = list.filter(function (f) { return /^image\//.test(f.type) || !f.type; }), n = 0, bad = 0, first = null; if (!a.length) { if (list.length) B.say('warn', 'Это не картинки. Подойдут JPG, PNG, WebP или GIF.'); return; }
      (function next() {
        if (n === a.length) { E.up = ''; E.draw(); if (first) E.open(first); return; }
        E.up = a.length > 1 ? 'Загружается: ' + (n + 1) + ' из ' + a.length : 'Загружается…'; if (E.book()) E.draw(); var f = a[n++];
        upload(E.cid, f).then(function (j) { return act(E.cid, 'addPages', {book: E.id, at: at + n - 1 - bad, items: [{t: j.t, img: j.img}]}); }).then(function (j) { first = first || j.added; }, function () { bad++; }).then(next);
      })();
    }
  };

  function wire(E) {
    var H = E.host;
    H.addEventListener('click', function (e) {
      var x = e.target.closest('button'), b = E.book(), p = E.cur(), S = DATA[E.cid], v; if (!x || !b) return;
      if ((v = x.getAttribute('data-openpg'))) { E.page = v; E.act('page', {page: v, set: {st: 'on'}}); return; }
      if (x.classList.contains('tome-pg-b')) return E.open(x.closest('li').getAttribute('data-page'));
      if (x.classList.contains('tome-ins') || x.classList.contains('tome-add')) {
        v = +x.getAttribute('data-at');
        return menu(x, mi('img', 'u-image', 'Картинки с компьютера') + mi('text', 'u-quill', 'Страница текстом') + mi('torn', 'u-scroll', 'Вырванное место'), function (w) {
          if (w === 'img') pick(true, function (l) { E.files(l, v); }); else E.add(v, [w === 'torn' ? {st: 'torn'} : {}]);
        });
      }
      if (x.classList.contains('tome-insp-x')) return hide(E.host, 'insp');
      if ((v = x.getAttribute('data-acc'))) return E.act('bookSet', {set: {access: v}});
      if ((v = x.getAttribute('data-st'))) { if (v !== p.st) E.act('page', {page: p.id, set: {st: v}}); return; }
      if ((v = x.getAttribute('data-mv'))) return E.act('movePage', {page: p.id, to: b.pages.indexOf(p) + +v});
      if (x.hasAttribute('data-del')) return ask('Удалить страницу?', '«' + (p.t || 'Без названия') + '» исчезнет из книги вместе с картинкой и текстом.', 'Удалить', function () { hide(E.host, 'insp'); delete PEND[p.id]; E.act('delPage', {page: p.id}); });
      if (x.hasAttribute('data-img')) return pick(false, function (l) { if (l[0]) upload(E.cid, l[0]).then(function (j) { E.act('page', {page: p.id, set: {img: j.img}}); }, nothing); });
      if (x.hasAttribute('data-noimg')) return E.act('page', {page: p.id, set: {img: ''}});
      if (x.hasAttribute('data-sheet')) return menu(x, places(S, true), function (w) { E.act('giveSheet', {page: p.id, loc: loc(w)}); });
      if (x.hasAttribute('data-back')) return E.act('page', {page: p.id, set: {back: 1}});
      if (x.hasAttribute('data-up')) return pick(true, function (l) { E.files(l, 0); });
      if (x.hasAttribute('data-up-text')) return E.add(0, [{}]);
      if ((v = x.getAttribute('data-tvm'))) return E.act('tvmode', {mode: v});
      if ((v = x.getAttribute('data-tvgo'))) return E.act('tvgo', {dir: +v});
      if (x.hasAttribute('data-tvoff')) return E.act('tv', {book: null});
      v = x.getAttribute('data-e');
      if (v === 'cover') return coverDlg(E.cid, E.id);
      if (v === 'where') return menu(x, places(S), function (w) { E.act('move', {loc: loc(w)}); });
      if (v === 'preview') { flush(); return line.then(function () { B.open({k: 'book', id: E.id}, {page: p && p.st === 'on' ? p.id : null}); }); }
      if (v === 'tv') return E.act('tv', {book: S.tv && S.tv.b === E.id ? null : E.id, page: p && p.st === 'on' ? p.id : 'cover'});
      if (v === 'more') return menu(x, mi('cover', 'u-edit', 'Обложка и правила') + mi('copy', 'u-copy', 'Сделать копию') + (S.camps && S.camps.length ? mi('away', 'u-move', 'Скопировать в другую кампанию') : '') + mi('del', 'u-trash', 'Удалить книгу', 'danger'), function (w) {
        if (w === 'cover') coverDlg(E.cid, E.id);
        if (w === 'copy') E.act('copyBook').then(function (j) { if (!j) return; B.say('ok', 'Копия лежит у вас'); if (page && !E.dlg) page.pick('book', j.made.id); });
        if (w === 'away') menu(x, mh('Скопировать в кампанию') + S.camps.map(function (c) { return mi(c.id, 'u-map', c.name); }).join(''), function (to) {
          var c = S.camps.filter(function (k) { return String(k.id) === to; })[0]; flush();
          E.act('copyBook', {to: +to}).then(function (j) { if (j) B.say('ok', 'Книга скопирована в кампанию «' + c.name + '». Там она лежит у вас, игроки её не видят.'); });
        });
        if (w === 'del') ask('Удалить книгу?', '«' + b.title + '» исчезнет у всех вместе со страницами. Вернуть её будет нельзя.', 'Удалить', function () { E.act('delBook').then(function (j) { if (j && window.liveRefreshNow) window.liveRefreshNow(); }); });
      });
    });
    H.addEventListener('input', function (e) {
      var n = e.target.name, p = E.cur(); if ((n !== 't' && n !== 'text') || !p) return; p[n] = e.target.value; typed(E, p.id, n, e.target.value);
    });
    /* порядок страниц мышью, картинки — прямо из папки */
    function clear() { qa('.dragged, .drop-l, .drop-r', E.grid).forEach(function (x) { x.classList.remove('dragged', 'drop-l', 'drop-r'); }); }
    E.grid.addEventListener('dragstart', function (e) {
      var li = e.target.closest && e.target.closest('.tome-pg[data-page]'); if (!li) return;
      E.drag = li.getAttribute('data-page'); li.classList.add('dragged'); e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', '');
    });
    E.grid.addEventListener('dragend', function () { E.drag = null; clear(); E.draw(); });
    H.addEventListener('dragover', function (e) {
      if (!E.drag && ![].some.call(e.dataTransfer.types, function (t) { return t === 'Files'; })) return;
      e.preventDefault(); if (!E.drag) H.classList.add('file-over');
      var li = e.target.closest('.tome-pg'), r; qa('.drop-l, .drop-r', E.grid).forEach(function (x) { x.classList.remove('drop-l', 'drop-r'); }); if (!li) return;
      r = li.getBoundingClientRect(); li.classList.add(e.clientX < r.left + r.width / 2 || li.classList.contains('add') ? 'drop-l' : 'drop-r');
    });
    H.addEventListener('dragleave', function (e) { if (!H.contains(e.relatedTarget)) H.classList.remove('file-over'); });
    H.addEventListener('drop', function (e) {
      var li = e.target.closest('.tome-pg'), b = E.book(), to = b.pages.length, was = E.drag, f, r; e.preventDefault(); H.classList.remove('file-over'); clear();
      if (li && li.hasAttribute('data-page')) { to = b.pages.findIndex(function (p) { return p.id === li.getAttribute('data-page'); }); r = li.getBoundingClientRect(); if (e.clientX >= r.left + r.width / 2) to++; }
      if (!was) return E.files([].slice.call(e.dataTransfer.files), to);
      E.drag = null; f = b.pages.findIndex(function (p) { return p.id === was; }); if (to > f) to--; if (to !== f) E.act('movePage', {page: was, to: to});
    });
  }

  /* ================= телефон: список → книга → страница; назад — кнопкой телефона ================= */
  function show(host, what) {
    var cls = what === 'insp' ? 'insp-open' : 'pane-open'; if (host.classList.contains(cls)) return; host.classList.add(cls);
    if (narrow()) history.pushState(Object.assign({}, history.state, {tomeAt: what}), '');
  }
  function hide(host, what) {
    var cls = what === 'insp' ? 'insp-open' : 'pane-open'; if (!host.classList.contains(cls)) return;
    if (narrow() && history.state && history.state.tomeAt === what) history.back(); else host.classList.remove(cls);
  }
  addEventListener('popstate', function () {
    var at = history.state && history.state.tomeAt; if (at === 'insp') return;
    eds.forEach(function (E) { E.host.classList.remove('insp-open'); }); if (page && !at) page.root.classList.remove('pane-open');
  });

  /* ================= окна ================= */
  function dialog(cls, html, label) {
    var d = B.el('<dialog class="modal ' + cls + '" aria-label="' + esc(label) + '">' + html + '</dialog>'); doc.body.appendChild(d); d.showModal();
    d.addEventListener('close', function (e) { if (e.target !== d) return; unmenu(); d.remove(); });
    d.addEventListener('click', function (e) {
      if (e.target.closest('[data-close]')) return d.close(); if (e.target !== d) return;
      var r = d.getBoundingClientRect(); if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) d.close();
    });
    return d;
  }
  function ask(t, s, yes, cb) {
    var d = dialog('modal-sm tome-ask-dlg', '<h2>' + esc(t) + '</h2><p>' + esc(s) + '</p><div class="tome-dlg-foot"><button type="button" class="btn btn-ghost" data-close>Отмена</button><button type="button" class="btn btn-danger" data-y>' + esc(yes) + '</button></div>', t);
    q('[data-y]', d).onclick = function () { d.close(); cb(); };
  }
  function coverDlg(cid, id) {
    var S = DATA[cid], b = S.full[id] || S.books[id], c = Object.assign({}, b.cover), last = '';
    var d = dialog('tome-cover-dlg', '<h2>Обложка и правила</h2><div class="tome-cd"><div class="tome-cd-l"><div class="tome-cd-pv"></div><div class="tome-cd-b"><button type="button" class="btn btn-ghost" data-ci>' + ic('u-image') + ' <span></span></button><button type="button" class="btn btn-ghost" data-cn>' + ic('u-trash') + ' Убрать</button></div></div><div class="tome-cd-f"><label class="tome-f"><span class="tome-l">Название</span><input name="title" maxlength="80" autocomplete="off" value="' + esc(b.title) + '"></label>' +
      '<label class="check tome-chk"><input type="checkbox" name="hide"' + (b.hid ? ' checked' : '') + '> Скрыть название и автора от игроков</label>' +
      '<label class="tome-f" data-alias><span class="tome-l">Что они видят вместо названия</span><input name="alias" maxlength="80" autocomplete="off" placeholder="Пусто: обложка без надписи" value="' + esc(b.alias || '') + '"></label>' +
      '<label class="tome-f"><span class="tome-l">Автор</span><input name="author" maxlength="80" autocomplete="off" value="' + esc(b.author) + '"></label>' +
      '<div class="tome-f"><span class="tome-l">Цвет</span><div class="tome-sw">' + Object.keys(COLORS).map(function (k) { return '<button type="button" class="tome-c-' + k + '" data-c="' + k + '" title="' + COLORS[k] + '" aria-label="' + COLORS[k] + '"></button>'; }).join('') +
        '<label class="tome-own" title="Свой цвет"><input type="color" data-cown aria-label="Свой цвет">' + ic('u-palette') + '</label></div></div>' +
      '<div class="tome-f"><span class="tome-l">Знак</span><div class="tome-sg">' + Object.keys(SIGNS).map(function (k) { return '<button type="button" data-g="' + k + '" title="' + SIGNS[k] + '" aria-label="' + SIGNS[k] + '">' + ic(k) + '</button>'; }).join('') + '</div></div>' +
      '<label class="check tome-chk"><input type="checkbox" name="tear"' + (b.tear ? ' checked' : '') + '> Игроки могут вырывать листы</label></div></div>' +
      '<div class="tome-dlg-foot"><button type="button" class="btn btn-ghost" data-close>Отмена</button><button type="button" class="btn" data-ok>Сохранить</button></div>', 'Обложка и правила');
    function val(n) { return q('[name=' + n + ']', d).value.trim(); }
    function pv() {
      var hide = q('[name=hide]', d).checked; q('[data-alias]', d).hidden = !hide;
      q('.tome-cd-pv', d).innerHTML = B.cover({title: hide ? val('alias') : val('title'), cover: c}); q('[data-cn]', d).hidden = !c.img; q('[data-ci] span', d).textContent = c.img ? 'Заменить' : 'Своя обложка';
      var own = q('[data-cown]', d), mine = c.c && c.c[0] === '#' ? c.c : ''; own.parentNode.classList.toggle('on', !!mine); own.parentNode.style.cssText = B.skin(mine || 'slate').css; if (mine) own.value = last = mine;
      qa('[data-c]', d).forEach(function (x) { x.setAttribute('aria-pressed', String(x.getAttribute('data-c') === c.c)); }); qa('[data-g]', d).forEach(function (x) { x.setAttribute('aria-pressed', String(x.getAttribute('data-g') === c.ic)); });
    }
    function save() { act(cid, 'bookSet', {book: id, set: {title: val('title'), author: val('author'), hide: q('[name=hide]', d).checked, alias: val('alias'), cover: c, tear: q('[name=tear]', d).checked}}).then(function () { d.close(); }, nothing); }
    q('[data-cown]', d).value = '#7a4a2b';
    function mix(e) { if (e.target.matches('[data-cown]')) c.c = e.target.value.toLowerCase(); pv(); }      // цвет меняется на обложке, пока его выбирают
    pv(); d.addEventListener('input', mix);
    q('[data-cown]', d).addEventListener('click', function () { if (last) { c.c = last; pv(); } });      // вернуться к своему цвету после готового
    if (b.title === 'Новая книга') q('[name=title]', d).select();
    d.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.target.matches('input:not([type=checkbox])')) { e.preventDefault(); save(); } });
    d.addEventListener('click', function (e) {
      var x = e.target.closest('button'), v; if (!x) return;
      if ((v = x.getAttribute('data-c'))) { c.c = v; pv(); }
      if ((v = x.getAttribute('data-g'))) { c.ic = v; pv(); }
      if (x.hasAttribute('data-ci')) pick(false, function (l) { if (l[0]) upload(cid, l[0]).then(function (j) { c.img = j.img; pv(); }, nothing); });
      if (x.hasAttribute('data-cn')) { c.img = ''; pv(); }
      if (x.hasAttribute('data-ok')) save();
    });
  }
  // править книгу из любого места: в разделе «Книги» — на месте, иначе окном
  B.edit = function (cid, id, uid) {
    B.close(); if (page && page.cid === cid) return page.pick('book', id, uid);
    var d = dialog('tome-dlg', '<div class="tome-dlg-top"><h2>Книга</h2><button type="button" class="icon-btn" data-close aria-label="Закрыть">' + ic('u-close') + '</button></div><div class="tome-dlg-ed"></div>', 'Книга'), E = new Editor(q('.tome-dlg-ed', d), cid, id, d);
    if (uid) E.want = uid;
    d.addEventListener('close', function (e) {
      if (e.target !== d) return; E.off(); if (history.state && history.state.tomeAt === 'insp') history.back();
      if (window.liveRefreshNow) line.then(window.liveRefreshNow);
    });
  };

  /* ================= раздел «Книги» ================= */
  function Page(root, S) {
    var P = this, KEY = 'tome-sel-' + S.cid, was = null; P.cid = S.cid; P.root = root; P.l = q('.tome-list', root); P.p = q('.tome-pane', root); P.ed = null; P.key = KEY;
    S.full = {}; DATA[S.cid] = S; try { was = JSON.parse(sessionStorage.getItem(KEY)); } catch (e) { /* с начала */ }
    P.sel = was && was.k ? was : null; P.list(); P.pane(); P.wire();
  }
  Page.prototype = {
    ok: function (s) { var S = DATA[this.cid]; return s && (s.k === 'book' ? !!S.books[s.id] : S.shelves.some(function (x) { return x.id === s.id; })); },
    pick: function (k, id, uid) {
      var P = this; P.sel = {k: k, id: id}; try { sessionStorage.setItem(P.key, JSON.stringify(P.sel)); } catch (e) { /* не запомним */ }
      P.list(); P.pane(); show(P.root, 'pane'); if (narrow()) scrollTo({top: 0, behavior: 'instant'});
      if (uid && P.ed) { P.ed.want = uid; P.ed.draw(); }
    },
    list: function () {
      var P = this, S = DATA[P.cid], h = ''; if (!P.ok(P.sel)) P.sel = S.order.length ? {k: 'book', id: S.order[0]} : S.shelves.length ? {k: 'shelf', id: S.shelves[0].id} : null;
      function on(k, id) { return P.sel && P.sel.k === k && P.sel.id === id ? ' aria-current="true"' : ''; }
      function row(id) {
        var b = S.books[id];
        return '<li><button type="button" class="tome-row-b" data-book="' + id + '"' + on('book', id) + '><span class="tome-row-c">' + B.cover(b, 'mini') + '</span><span class="tome-row-t"><b>' + esc(b.title) + '</b><small>' + esc(b.loc.k === 'hero' ? b.loc.name + ' · ' : '') + count(b) + '</small></span>' +
          (readers(S, id).length ? '<span class="tome-dot" title="Читают сейчас"></span>' : '') + '</button></li>';
      }
      function group(t, l, head) { return l.length || head ? '<section>' + (head || '<h3 class="tome-gh">' + t + '</h3>') + (l.length ? '<ul>' + l.map(row).join('') + '</ul>' : '<p class="tome-none">Книг пока нет</p>') + '</section>' : ''; }
      function by(k) { return S.order.filter(function (id) { return S.books[id].loc.k === k; }); }
      h += group('У героев', by('hero')) + group('В общей добыче', by('loot'));
      S.shelves.forEach(function (s) {
        h += group('', s.books.map(function (x) { return x.b; }).filter(function (id) { return S.books[id]; }), '<button type="button" class="tome-gh shelf" data-shelf="' + s.id + '"' + on('shelf', s.id) + '><span>' + esc(s.name) + '</span><em class="' + (s.open ? 'on' : '') + '">' + (s.open ? 'открыта' : 'закрыта') + '</em></button>');
      });
      put(P.l, h + group('У вас, игроки не видят', by('gm'))); P.root.classList.toggle('none', !P.sel);
    },
    pane: function () {
      var P = this, s = P.sel, host;
      if (P.ed && (!s || s.k !== 'book' || s.id !== P.ed.id)) { P.ed.off(); P.ed = null; P.p.innerHTML = ''; P.p._html = null; }
      if (!s) {
        put(P.p, '<div class="tome-drop"><b>Книг пока нет</b><p class="muted">Книгу можно дать герою, положить в общую добычу или поставить на полку. Страницы бывают картинкой, текстом или и тем и другим.</p><button type="button" class="btn" data-first="new">' + ic('u-plus') + ' Пустая книга</button>' +
          '<button type="button" class="btn btn-ghost" data-first="gen">' + ic('u-dice') + ' Придумать за меня</button></div>');
      } else if (s.k === 'shelf') P.shelf(); else if (!P.ed) { P.p.innerHTML = '<div class="tome-host"></div>'; P.p._html = null; host = P.p.firstChild; P.ed = new Editor(host, P.cid, s.id); }
    },
    shelf: function () {
      var P = this, S = DATA[P.cid], s = S.shelves.filter(function (x) { return x.id === P.sel.id; })[0], box = q('.tome-she', P.p), t = doc.activeElement;
      if (!box || box.getAttribute('data-id') !== String(s.id)) {
        P.p._html = null; P.p.innerHTML = '<div class="tome-she" data-id="' + s.id + '"><div class="tome-she-top"><label class="tome-f"><span class="tome-l">Полка</span><input name="name" maxlength="60" autocomplete="off" value="' + esc(s.name) + '"></label><label class="tome-f wide"><span class="tome-l">Что рядом с ней</span>' +
          '<input name="place" maxlength="160" autocomplete="off" placeholder="Третий этаж башни, пахнет воском" value="' + esc(s.place) + '"></label><div class="tome-she-act"></div></div><ul class="tome-she-books"></ul></div>';
        box = q('.tome-she', P.p);
      } else if (!P.typing && !(box.contains(t) && /^(name|place)$/.test(t.name))) { q('[name=name]', box).value = s.name; q('[name=place]', box).value = s.place; }
      put(q('.tome-she-act', box), '<button type="button" class="icon-btn" data-sm aria-label="Ещё" aria-haspopup="menu">⋯</button><button type="button" class="btn ' + (s.open ? 'btn-ghost' : '') + '" data-toggle>' + ic(s.open ? 'u-lock' : 'u-users') + (s.open ? ' Закрыть полку' : ' Открыть отряду') + '</button>');
      put(q('.tome-she-books', box), s.books.map(function (x) {
        var b = S.books[x.b]; if (!b) return '';
        return '<li><button type="button" class="tome-she-c" data-edit="' + x.b + '" aria-label="Изменить: ' + esc(b.title) + '">' + B.cover(b) + B.who(readers(S, x.b).map(function (r) { return r.name; })) + '</button><b>' + esc(b.title) + '</b><label class="switch tome-sw-take"><input type="checkbox" data-take="' + x.b + '"' + (x.take ? ' checked' : '') + '>' +
          '<span class="slider"></span><span>Можно забрать</span></label><button type="button" class="btn btn-small btn-ghost" data-rm="' + x.b + '">Снять с полки</button></li>';
      }).join('') + '<li class="add"><button type="button" class="tome-add" data-addb aria-haspopup="menu">' + ic('u-plus') + '<span>Книга</span></button></li>');
    },
    make: function (gen, to) {              // новая книга; пустая сразу спрашивает название
      var P = this; act(P.cid, 'newBook', {gen: gen, loc: to || {k: 'gm'}}).then(function (j) { if (!to) P.pick('book', j.made.id); if (!gen) coverDlg(P.cid, j.made.id); }, nothing);
    },
    wire: function () {
      var P = this, tt = 0, wait = null;
      function send() { clearTimeout(tt); if (!wait) return; var w = wait; wait = null; act(P.cid, 'shelfSet', w).catch(nothing).then(function () { P.typing = !!wait; }); }
      P.p.addEventListener('input', function (e) {
        if (!P.sel || P.sel.k !== 'shelf' || !/^(name|place)$/.test(e.target.name)) return; clearTimeout(tt); P.typing = true;
        wait = wait || {id: P.sel.id, set: {}}; wait.set[e.target.name] = e.target.value; tt = setTimeout(send, 500);
      });
      P.p.addEventListener('focusout', send); addEventListener('pagehide', send);
      P.p.addEventListener('change', function (e) { var k = e.target.getAttribute && e.target.getAttribute('data-take'); if (k) act(P.cid, 'shelfTake', {id: P.sel.id, book: +k, take: e.target.checked}).catch(nothing); });
      P.p.addEventListener('click', function (e) {
        var x = e.target.closest('button'), S = DATA[P.cid], id, s, v; if (!x) return;
        if ((v = x.getAttribute('data-first'))) return P.make(v === 'gen');
        if (!P.sel || P.sel.k !== 'shelf') return; id = P.sel.id; s = S.shelves.filter(function (y) { return y.id === id; })[0];
        if (x.hasAttribute('data-toggle')) return act(P.cid, 'shelfSet', {id: id, set: {open: !s.open}}).catch(nothing);
        if ((v = x.getAttribute('data-edit'))) return P.pick('book', +v);
        if ((v = x.getAttribute('data-rm'))) return act(P.cid, 'move', {book: +v, loc: {k: 'gm'}}).catch(nothing);
        if (x.hasAttribute('data-sm')) return menu(x, mi('del', 'u-trash', 'Убрать полку', 'danger'), function () {
          ask('Убрать полку?', 'Книги с неё останутся у вас.', 'Убрать', function () { hide(P.root, 'pane'); act(P.cid, 'delShelf', {id: id}).catch(nothing); });
        });
        if (x.hasAttribute('data-addb')) {
          var my = S.order.filter(function (k) { return S.books[k].loc.k === 'gm'; });
          menu(x, (my.length ? mh('Из ваших') + my.map(function (k) { return mi('b:' + k, 'u-book', S.books[k].title); }).join('') + mh('Новая') : '') + mi('new', 'u-plus', 'Пустая книга') + mi('gen', 'u-dice', 'Придумать за меня'), function (w) {
            if (w.indexOf('b:') === 0) act(P.cid, 'move', {book: +w.slice(2), loc: {k: 'shelf', id: id}}).catch(nothing); else P.make(w === 'gen', {k: 'shelf', id: id});
          });
        }
      });
      P.l.addEventListener('click', function (e) {
        var x = e.target.closest('button'); if (!x) return; if (x.hasAttribute('data-shelf')) P.pick('shelf', +x.getAttribute('data-shelf')); else P.pick('book', +x.getAttribute('data-book'));
      });
      qa('[data-new]').forEach(function (x) {
        x.addEventListener('click', function () {
          if (x.getAttribute('data-new') === 'book') return menu(x, mi('new', 'u-plus', 'Пустая книга') + mi('gen', 'u-dice', 'Придумать за меня'), function (w) { P.make(w === 'gen'); });
          act(P.cid, 'newShelf').then(function (j) { P.pick('shelf', j.made.id); var i = q('.tome-she [name=name]', P.p); if (i) { i.focus(); i.select(); } }, nothing);
        });
      });
      q('.tome-crumb-b').addEventListener('click', function () { hide(P.root, 'pane'); });
    }
  };
  var state = doc.getElementById('tome-state'), root = q('.tome-page');
  if (state && root) page = new Page(root, JSON.parse(state.textContent));
})();
