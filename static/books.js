/* Книги у игроков: обложки, читалка, полка, кнопки в сумке и в добыче.

   Данные и права — turntables/books.py: сюда приходит только то, что этому человеку можно видеть. Скрытых страниц в ответе
   нет, вырванные подряд слиты в один рваный край.
   Кнопки в шаблонах (templates/_books.html): data-tome="read|sheet|insert|shelf|give|edit" и data-id. Ссылки уведомлений —
   адреса с #tome-…: читалка открывается поверх любой страницы (static/live.js → Books.link).
   На телефоне один лист и свайп, на широком экране — разворот с перелистыванием. Тот же разворот — на телевизоре
   (static/books-tv.js), правка Мастера — static/books-gm.js. Стили — static/books.css. */
(function () {
  'use strict';
  if (window.Books) return;
  var B = window.Books = {}, doc = document, root = doc.documentElement, RATIO = 888 / 1264;
  B.calm = window.matchMedia('(prefers-reduced-motion: reduce)');
  B.RATIO = RATIO;
  function live() { return window.LIVE || {}; }

  /* ================= общее ================= */
  var esc = B.esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); };
  var ic = B.ic = function (n) { return window.ic ? window.ic(n) : ''; };
  B.el = function (h) { var t = doc.createElement('template'); t.innerHTML = h.trim(); return t.content.firstChild; };
  B.plural = function (n, a, b, c) { var d = n % 10, h = n % 100; return n + ' ' + (d === 1 && h !== 11 ? a : d > 1 && d < 5 && (h < 12 || h > 14) ? b : c); };
  B.say = function (kind, text) { if (window.Toast) window.Toast[kind](text); };

  B.get = function (url) {
    return fetch(url, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) {
      if (!r.ok) throw {code: r.status};
      return r.json();
    });
  };
  // действие с книгами; отказ сервера показывается как есть, при тихом (quiet) молчим
  B.act = function (cid, what, data, quiet, leaving) {      // leaving — страницу закрывают: запрос доживёт
    var fd = new FormData();
    fd.set('csrf_token', live().csrf || ''); fd.set('do', what); fd.set('data', JSON.stringify(data || {}));
    return fetch('/campaign/' + cid + '/books/act', {method: 'POST', body: fd, credentials: 'same-origin', keepalive: !!leaving}).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) { if (!r.ok || !j.ok) throw {code: r.status, text: j.error}; return j; });
    }).then(function (j) { if (j.say && !quiet) B.say('ok', j.say); return j; }, function (e) {
      if (!quiet) B.say('error', e.text || 'Не получилось. Проверьте связь и повторите.');
      throw e;
    });
  };
  function nothing() { /* об ошибке уже сказано */ }
  function redraw() { if (window.liveRefreshNow) window.liveRefreshNow(); }

  /* ---- текст страницы: абзацы, «## заголовок», *курсив*, **жирный**, [пометка] ---- */
  B.md = function (s) {
    return String(s || '').split(/\n{2,}/).filter(function (p) { return p.trim(); }).map(function (p) {
      var x = esc(p.trim()).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/\*(.+?)\*/g, '<i>$1</i>'), l;
      if (/^##\s/.test(x)) {
        l = x.split('\n');
        return '<h4>' + l[0].replace(/^##\s*/, '') + '</h4>' + (l[1] ? '<p class="lead">' + l.slice(1).join('<br>') + '</p>' : '');
      }
      if (/^\[[^\]]*\]$/.test(x)) return '<p class="mark">' + x.slice(1, -1) + '</p>';
      return '<p>' + x.replace(/\n/g, '<br>').replace(/\[([^\]]*)\]/g, '<span class="mark">$1</span>') + '</p>';
    }).join('');
  };

  /* ---- обложка, миниатюра, рваный край ---- */
  B.img = function (k, small) { return k ? '/books/img/' + k + (small ? '-s' : '') + '.webp' : ''; };
  B.named = function (t) { return t === 'Книга без названия' || t === 'Без названия' ? '' : t || ''; };      // названия нет или Мастер его скрыл: на обложке, полке и в шапке пусто
  B.skin = function (c) {              // цвет обложки: один из готовых (класс tome-c-…) или свой «#rrggbb»; знак и название на своём — тёмные или светлые, чтобы читались
    if (!/^#[0-9a-f]{6}$/.test(c || '')) return {cls: 'tome-c-' + (c || 'slate'), css: ''};
    var v = [1, 3, 5].map(function (i) { return parseInt(c.substr(i, 2), 16); });
    return {cls: 'tome-c-own', css: '--cv:' + c + ';--cink:' + (v[0] * .299 + v[1] * .587 + v[2] * .114 > 140 ? '#2a1b10' : '#fbeed3')};
  };
  B.cover = function (b, cls) {        // та же разметка на сервере — cover_html (turntables/books.py)
    var c = b.cover || {}, name = B.named(b.title), long = Math.max.apply(0, String(name || ' ').split(/\s+/).map(function (w) { return w.length || 1; }));
    var face = c.img ? '<img class="tome-c-img" src="' + B.img(c.img, /mini/.test(cls || '')) + '" alt="">'
      : '<span class="tome-c-frame"></span><span class="tome-c-sign">' + ic(c.ic || 'u-book') + '</span>' + (name ? '<span class="tome-c-title" style="font-size:' +
        Math.max(6, Math.min(11, 112 / long)).toFixed(1) + 'cqw">' + esc(name) + '</span>' : '');
    var skin = B.skin(c.c);
    return '<span class="tome-cover ' + skin.cls + ' ' + (cls || '') + '"' + (skin.css ? ' style="' + skin.css + '"' : '') + ' aria-hidden="true"><span class="tome-c-in">' + face + '</span></span>';
  };
  B.thumb = function (p) {
    if (p.img) return '<span class="tome-th"><img src="' + B.img(p.img, true) + '" alt="" loading="lazy" draggable="false"></span>';
    var t = p.snip != null ? p.snip : String(p.text || '').replace(/[*#\[\]]/g, '').slice(0, 420);
    if (t || p.t) return '<span class="tome-th txt"><b>' + esc(p.t) + '</b><span>' + esc(t) + '</span></span>';
    return '<span class="tome-th none">' + ic('u-image') + '</span>';
  };
  function rag(id) {                   // рваный край: у одного места книги всегда один и тот же
    var h = 7, i, n = 26, pts = [];
    for (i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) % 9973;
    function r() { h = (h * 1103 + 377) % 9973; return h / 9973; }
    for (i = 0; i <= n; i++) pts.push((78 + (r() - .5) * 30 + (i % 7 === 3 ? 15 : 0)).toFixed(1) + '% ' + (i / n * 100).toFixed(1) + '%');
    return 'polygon(0% 0%, ' + pts.join(', ') + ', 0% 100%)';
  }
  B.stub = function (leaves, id, cls) {   // край бумаги — с ближайшей картинки книги, у текстовой — цветом листа
    var near = (leaves || []).filter(function (p) { return p.img; })[0];
    var bg = near ? 'background-image:url(' + B.img(near.img) + ');background-size:auto 101%;background-position:left center;' : '';
    return '<span class="tome-stub ' + (near ? 'pic ' : '') + (cls || '') + '" aria-hidden="true"><i style="' + bg + 'clip-path:' + rag(id) + '"></i></span>';
  };

  /* ---- один лист ---- */
  B.name = function (l) { return !l ? 'Обложка' : l.torn ? 'Лист вырван' : l.t || 'Без названия'; };
  B.leafHTML = function (book, l, o) {
    o = o || {};
    if (!l) return '<div class="tome-leaf blank"></div>';
    if (l.cover) return '<div class="tome-leaf cover">' + B.cover(book, 'big') + (book.author ? '<span class="tome-by">' + esc(book.author) + '</span>' : '') + '</div>';
    if (l.torn) {
      return '<div class="tome-leaf torn" data-leaf="' + l.id + '">' + B.stub(book.leaves, l.id) + '<div class="tome-gap"><span>Лист вырван</span>' +
        (l.put ? '<button type="button" class="btn tome-put" data-put="' + l.put.id + '">' + ic('u-scroll') + ' Вложить лист</button>' : '') + '</div></div>';
    }
    return '<div class="tome-leaf page' + (l.img ? ' has-img' : '') + (l.text ? ' has-txt' : '') + '" data-leaf="' + l.id + '">' +
      (l.img ? '<button type="button" class="tome-pic" data-zoom aria-label="Приблизить"><img src="' + B.img(l.img) + '" alt="' + esc(l.t) + '" draggable="false"></button>' : '') +
      (l.text || !l.img ? '<article class="tome-txt" tabindex="-1">' + (l.t ? '<h3>' + esc(l.t) + '</h3>' : '') + (l.text ? B.md(l.text) : '<p class="mark">Чистый лист</p>') + '</article>' : '') +
      (o.fresh && o.fresh[l.id] ? '<span class="tome-new">новая</span>' : '') + '</div>';
  };

  /* ---- разворот ---- */
  B.Spread = function (host, o) {
    this.o = o || {}; this.i = 0; this.busy = 0;
    this.el = B.el('<div class="tome-book"><span class="tome-board l"></span><span class="tome-board r"></span><div class="tome-slot l"></div>' +
      '<div class="tome-slot r"></div><span class="tome-gutter"></span></div>');
    host.appendChild(this.el);
    this.L = this.el.querySelector('.tome-slot.l'); this.R = this.el.querySelector('.tome-slot.r');
  };
  B.Spread.prototype = {
    size: function (w, h) {
      var ph = Math.max(80, Math.min(h, (w / 2) / RATIO));
      this.el.style.setProperty('--ph', Math.floor(ph) + 'px'); this.el.style.setProperty('--pw', Math.floor(ph * RATIO) + 'px');
    },
    pair: function (s) { return s === 0 ? [null, {cover: true}] : [this.list[2 * s - 2] || null, this.list[2 * s - 1] || null]; },
    count: function () { return Math.ceil(this.list.length / 2) + 1; },
    html: function (l) { return B.leafHTML(this.book, l, this.o); },
    look: function (s) { var k = B.skin((this.book.cover || {}).c); var st = this.el.style; ['--cv', '--cink'].forEach(function (n) { st.removeProperty(n); }); k.css.split(';').forEach(function (x) { if (x) st.setProperty(x.split(':')[0], x.split(':')[1]); }); this.el.className = 'tome-book ' + k.cls + (s === 0 ? ' closed' : ''); },
    draw: function (book, s) {
      this.book = book; this.list = book.leaves; this.i = Math.max(0, Math.min(s, this.count() - 1)); this.busy++;
      [].forEach.call(this.el.querySelectorAll('.tome-turn'), function (x) { x.remove(); });
      var p = this.pair(this.i), slots = [this.L, this.R], y = slots.map(function (c) { var t = c.querySelector('.tome-txt'); return t ? t.scrollTop : 0; });
      this.L.innerHTML = this.i ? this.html(p[0]) : ''; this.R.innerHTML = this.html(p[1]); this.look(this.i);
      slots.forEach(function (c, n) { var t = c.querySelector('.tome-txt'); if (t && y[n]) t.scrollTop = y[n]; });
    },
    top: function () { [].forEach.call(this.el.querySelectorAll('.tome-txt'), function (t) { t.scrollTop = 0; }); },
    go: function (s, done) {
      s = Math.max(0, Math.min(s, this.count() - 1)); if (s === this.i) return;
      var T = this, fwd = s > T.i, a = T.pair(T.i), b = T.pair(s), was = T.i, my, turn;
      if (B.calm.matches) { T.draw(T.book, s); T.top(); if (done) done(); return; }
      T.draw(T.book, T.i); T.i = s; my = ++T.busy;
      turn = B.el('<div class="tome-turn ' + (fwd ? 'fwd' : 'back') + '"><div class="tome-face f">' + (fwd ? T.html(a[1]) : (was ? T.html(a[0]) : '')) +
        '</div><div class="tome-face b">' + (fwd ? T.html(b[0]) : T.html(b[1])) + '</div></div>');
      if (fwd) T.R.innerHTML = T.html(b[1]); else T.L.innerHTML = s ? T.html(b[0]) : '';
      T.el.classList.toggle('closing', s === 0); T.el.classList.toggle('opening', was === 0); if (s) T.el.classList.remove('closed');
      T.el.appendChild(turn);
      function end() { if (my !== T.busy) return; T.draw(T.book, s); T.top(); if (done) done(); }
      turn.addEventListener('animationend', function (e) { if (e.target === turn) end(); }); setTimeout(end, 900);
    }
  };

  /* ================= окна поверх страницы: замок прокрутки и кнопка «Назад» телефона ================= */
  var backing = 0;
  function top() { var d = [].filter.call(doc.querySelectorAll('dialog[open]'), function (x) { return x.matches(':modal'); }); return d[d.length - 1] || doc.body; }      // открыто окно — книга ложится поверх него
  function tops() { return [].slice.call(doc.querySelectorAll('.tome-reader:not(.bye)')); }
  function lock() {
    var on = tops().length > 0, st = history.state;
    root.classList.toggle('tome-lock', on);
    if (on && !(st && st.tome)) history.pushState(Object.assign({}, st, {tome: 1}), '');
    if (!on && st && st.tome) {
      clearTimeout(backing);
      backing = setTimeout(function () { if (!tops().length && history.state && history.state.tome) history.back(); }, 0);
    }
  }
  addEventListener('popstate', function () {
    var top = tops().pop(); if (!top || (history.state && history.state.tome)) return;
    if (top._close) top._close();
  });
  // страницу перезагрузили с открытой книгой
  if (history.state && history.state.tome) history.replaceState(Object.assign({}, history.state, {tome: 0}), '');

  function trap(el) {                  // Tab не уходит под окно
    el.addEventListener('keydown', function (e) {
      if (e.key !== 'Tab') return;
      var f = [].filter.call(el.querySelectorAll('button:not([disabled])'), function (n) { return n.getClientRects().length; }), a = doc.activeElement;
      if (!f.length) return;
      if (e.shiftKey && (a === f[0] || a === el)) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && a === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
    });
  }

  /* ================= читалка ================= */
  var R = null, seq = 0, V = {}, last = null;
  var prefs = {mode: 'img', size: 0, dark: false};
  try { Object.assign(prefs, JSON.parse(localStorage.getItem('tome-prefs') || '{}')); } catch (e) { /* обычный вид */ }
  function keep() { try { localStorage.setItem('tome-prefs', JSON.stringify(prefs)); } catch (e) { /* не запомним */ } }
  function wide() { return innerWidth >= 900; }
  function single() { return R.src.k !== 'book'; }
  function url(src) { return src.k === 'book' ? '/books/' + src.id + '.json' : '/books/' + src.k + '/' + src.id + '.json'; }
  function same(a, b) { return a.k === b.k && String(a.id) === String(b.id); }
  function sign(D) {                   // изменилось ли то, что видно: закладка и отметки «новая» не в счёт
    return JSON.stringify([D.title, D.author, D.cover, D.own, D.tear, D.take, D.fit, D.leaves.map(function (l) { return [l.id, l.t, l.text, l.img, l.put]; })]);
  }
  function idx(id) {                   // место по листу, даже если его вырвали или вложили
    if (!id || id === 'cover') return 0;
    for (var i = 0; i < R.list.length; i++) {
      var l = R.list[i];
      if (l.id === id || l.id === 'x-' + id || 'x-' + l.id === id || (l.put && l.put.id === id)) return i + 1;
    }
    return -1;
  }
  function leafAt(i) { return i ? R.list[i - 1] : null; }

  // src: {k: 'book' | 'sheet' | 'shown', id}; o.page — на какой странице открыть
  function told(key) { doc.dispatchEvent(new CustomEvent('tome:open', {detail: key})); }      // уведомление об открытом больше не нужно (static/live.js)
  B.open = function (src, o) {
    told(src.k + src.id);
    o = o || {};
    if (R && same(R.src, src)) return reload().then(function () { if (R && o.page && idx(o.page) >= 0) go(idx(o.page)); });
    var my = ++seq;
    return B.get(url(src)).then(function (D) { if (my === seq) start(src, D, o); }, function (e) {
      if (my === seq) B.say('warn', e.code ? 'Сейчас это не прочитать: книги или листа рядом уже нет.' : 'Нет связи. Попробуйте ещё раз.');
    });
  };
  function start(src, D, o) {
    if (R) close(true);
    last = doc.activeElement;
    R = {src: src, D: D, list: D.leaves, sig: sign(D), i: 0, fresh: {}, pop: null, v: V[D.cid], preview: src.k === 'book' && !D.show};
    R.el = B.el('<div class="tome-reader" role="dialog" aria-modal="true" aria-label="' + esc(D.title) + '" tabindex="-1" data-no-ptr>' +
      '<header class="tome-top"><button type="button" class="icon-btn tome-x" aria-label="Закрыть книгу">' + ic('u-close') + '</button><div class="tome-ttl"><b></b><span></span></div>' +
      '<div class="tome-tools"><div class="seg tome-mode" role="group" aria-label="Как читать"><button type="button" data-mode-btn="img">' + ic('u-image') + '<span>Картинка</span></button>' +
      '<button type="button" data-mode-btn="text">' + ic('u-scroll') + '<span>Текст</span></button></div>' +
      '<button type="button" class="icon-btn" data-pop="toc" aria-label="Оглавление" aria-expanded="false">' + ic('u-book') + '</button>' +
      '<button type="button" class="icon-btn" data-pop="more" aria-label="Ещё" aria-expanded="false">⋯</button></div></header>' +
      '<div class="tome-stage"></div>' +
      '<footer class="tome-foot"><button type="button" class="icon-btn tome-nav prev" aria-label="Назад">' + ic('u-chev-l') + '</button><div class="tome-strip" role="group" aria-label="Листы"></div>' +
      '<button type="button" class="icon-btn tome-nav next" aria-label="Вперёд">' + ic('u-chev-r') + '</button></footer></div>');
    R.el._close = function () { close(); };
    top().appendChild(R.el); lock();
    R.stage = R.el.querySelector('.tome-stage'); R.el.classList.toggle('single', single());
    wire(); look();
    var news = R.list.filter(function (l) { return l.new; })[0];
    var k = single() ? 1 : idx(o.page || (news && news.id) || (R.preview ? 'cover' : D.mark));
    R.i = k < 0 ? 0 : Math.min(k, R.list.length); build(); R.el.focus({preventScroll: true}); report();
  }
  function close(quick) {
    if (!R) return;
    var was = R, el = R.el; R = null; clearTimeout(rt);
    if (quick || B.calm.matches) el.remove(); else { el.classList.add('bye'); setTimeout(function () { el.remove(); }, 200); }
    lock();
    if (was.reads) B.act(was.D.cid, 'close', {book: was.D.id}, true, true).catch(nothing);
    if (Object.keys(was.fresh).length) redraw();               // «новая страница» в сумке погасла
    if (last && doc.contains(last)) last.focus({preventScroll: true});
  }
  B.close = function () { close(true); };

  // книгу поправили, лист вложили или вырвали: перечитать, оставаясь на том же месте
  function reload(put) {
    if (!R) return Promise.resolve();
    var was = R;
    return B.get(url(R.src)).then(function (D) {
      if (R !== was || sign(D) === R.sig) return;
      var at = put || (leafAt(R.i) || {id: 'cover'}).id, t = R.el.querySelector('.tome-txt'), y = t ? t.scrollTop : 0, pp = R.pop && R.pop.getAttribute('data-kind'), k;
      R.sig = sign(D); R.D = D; R.list = D.leaves;
      k = single() ? 1 : idx(at); R.i = k < 0 ? Math.min(R.i, R.list.length) : k;
      if (pp !== 'ask') closePop();
      build(); if (pp === 'toc' || pp === 'more') pop(pp);
      t = R.el.querySelector('.tome-txt'); if (t && y && !R.wide) t.scrollTop = y;
      if (put && k > 0 && !leafAt(k).torn) landed(put);
      report();
    }, function (e) {
      if (R !== was || !e.code) return;
      close(); B.say('info', 'Книга закрыта: рядом её больше нет.');
    });
  }

  function look() {
    R.el.classList.toggle('m-text', prefs.mode === 'text'); R.el.classList.toggle('m-img', prefs.mode !== 'text'); R.el.classList.toggle('dark', !!prefs.dark);
    R.el.style.setProperty('--rd', (1 + prefs.size * .12).toFixed(2));
  }
  function build() {
    R.wide = wide() && !single(); R.stage.innerHTML = ''; R.el.classList.toggle('wide', R.wide); R.spread = R.track = null;
    R.el.classList.toggle('nomode', !R.list.some(function (p) { return p.img && p.text; }));
    R.list.forEach(function (p) { if (p.new) R.fresh[p.id] = 1; });
    var o = {fresh: R.fresh};
    if (R.wide) { R.spread = new B.Spread(R.stage, o); fit(); R.spread.draw(R.D, Math.ceil(R.i / 2)); } else {
      var tr = R.track = B.el('<div class="tome-track"></div>'), mine = R;
      tr.innerHTML = (single() ? R.list : [{cover: true}].concat(R.list)).map(function (l) { return '<div class="tome-cell">' + B.leafHTML(R.D, l, o) + '</div>'; }).join('');
      R.stage.appendChild(tr); tr.scrollLeft = (single() ? 0 : R.i) * tr.clientWidth; drag(tr);
      tr.addEventListener('scroll', function () {
        if (R !== mine || R.track !== tr || R.hold || single()) return;
        var k = Math.round(tr.scrollLeft / Math.max(1, tr.clientWidth)); if (k !== R.i) { R.i = k; chrome(); report(); }
      }, {passive: true});
    }
    chrome(); shade();
  }
  function fit() { if (R && R.spread) { var r = R.stage.getBoundingClientRect(); R.spread.size(r.width - Math.min(176, r.width * .09), r.height - 24); } }
  function shade() {                   // длинный текст: затемнение снизу, пока есть что читать
    [].forEach.call(R.el.querySelectorAll('.tome-txt'), function (t) {
      var f = function () { t.classList.toggle('more', t.scrollHeight - t.clientHeight - t.scrollTop > 8); }; t.onscroll = f; f();
    });
  }
  function shown() {                   // листы, которые сейчас на виду (обложка — null)
    if (single()) return [R.list[0]]; if (!R.wide) return [leafAt(R.i)];
    var s = Math.ceil(R.i / 2); return s ? [R.list[2 * s - 2], R.list[2 * s - 1]].filter(Boolean) : [null];
  }
  function chrome() {
    var D = R.D, v = shown(), one = v[0], on = {}, sub;
    sub = R.src.k === 'shown' ? (D.by ? 'Показывает ' + D.by : 'Показывают отряду') : R.preview ? 'Как видит игрок' : single() ? one.t : !one ? D.author : R.wide ? '' : one.torn ? 'Лист вырван' : one.t;
    R.el.querySelector('.tome-ttl b').textContent = B.named(D.title); R.el.querySelector('.tome-ttl span').textContent = sub || '';
    var both = v.some(function (l) { return l && l.img && l.text; }), seg = R.el.querySelector('.tome-mode'); seg.classList.toggle('off', !both);
    [].forEach.call(seg.querySelectorAll('button'), function (x) { x.setAttribute('aria-pressed', String(x.getAttribute('data-mode-btn') === prefs.mode)); x.disabled = !both; });
    v.forEach(function (l) { on[l ? l.id : 'cover'] = 1; });
    R.el.querySelector('.tome-strip').innerHTML = '<button type="button" class="tome-tick cov' + (on.cover ? ' on' : '') + '" data-to="0" aria-label="Обложка"><i></i></button>' + R.list.map(function (l, i) {
      return '<button type="button" class="tome-tick' + (l.torn ? ' torn' : '') + (on[l.id] ? ' on' : '') + (R.fresh[l.id] ? ' new' : '') + '" data-to="' + (i + 1) +
        '" aria-label="' + esc(B.name(l)) + '"' + (on[l.id] ? ' aria-current="true"' : '') + '><i></i></button>';
    }).join('');
    R.el.querySelector('.prev').disabled = R.i === 0;
    R.el.querySelector('.next').disabled = R.wide ? Math.ceil(R.i / 2) >= Math.ceil(R.list.length / 2) : R.i >= R.list.length;
  }

  /* ---- закладка и «кто читает»: на каждой странице и раз в полминуты, пока книга открыта ---- */
  var rt = 0;
  function report() {
    clearTimeout(rt); if (!R || single() || R.preview || live().admin) return;
    rt = setTimeout(function () {
      if (!R || doc.hidden) return;
      R.reads = true;
      B.act(R.D.cid, 'read', {book: R.D.id, page: (leafAt(R.i) || {id: 'cover'}).id,
        seen: shown().filter(function (l) { return l && R.fresh[l.id]; }).map(function (l) { return l.id; })}, true).catch(nothing);
    }, 500);
  }
  setInterval(report, 30000);
  doc.addEventListener('visibilitychange', function () { if (!doc.hidden) report(); });
  addEventListener('pagehide', function () { if (R && R.reads) B.act(R.D.cid, 'close', {book: R.D.id}, true, true).catch(nothing); });

  function go(i) {
    if (single()) return;
    i = Math.max(0, Math.min(i, R.list.length)); closePop();
    if (R.wide) { R.i = i; R.spread.go(Math.ceil(i / 2), function () { if (R) shade(); }); chrome(); report(); return; }
    R.i = i; R.hold = 1; chrome(); report(); R.track.scrollTo({left: i * R.track.clientWidth, behavior: B.calm.matches ? 'instant' : 'smooth'});
    clearTimeout(R.ht); R.ht = setTimeout(function () { if (R) R.hold = 0; }, 520);
  }
  function step(d) { if (R.wide) { var s = Math.ceil(R.i / 2) + d; go(s <= 0 ? 0 : Math.min(2 * s - 1, R.list.length)); } else go(R.i + d); }

  var pull = null;                     // мышью лист тянется так же, как пальцем
  function drag(tr) {
    tr.addEventListener('pointerdown', function (e) { if (e.pointerType === 'mouse' && !e.button && !single()) pull = {tr: tr, x: e.clientX, l: tr.scrollLeft, on: false}; });
  }
  addEventListener('pointermove', function (e) {
    if (!pull) return; var dx = e.clientX - pull.x; if (!pull.on && Math.abs(dx) < 8) return;
    pull.on = true; pull.tr.classList.add('drag'); pull.tr.scrollLeft = pull.l - dx;
  });
  addEventListener('pointerup', function (e) {
    var p = pull, dx, stop; pull = null; if (!p || !p.on || !R || R.track !== p.tr) return;
    dx = e.clientX - p.x; p.tr.classList.remove('drag'); go(Math.round(p.l / p.tr.clientWidth) + (Math.abs(dx) > 50 ? (dx < 0 ? 1 : -1) : 0));
    stop = function (ev) { ev.stopPropagation(); ev.preventDefault(); };
    p.tr.addEventListener('click', stop, {capture: true, once: true}); setTimeout(function () { p.tr.removeEventListener('click', stop, true); }, 60);
  });

  /* ---- крупно ---- */
  function zoom(pic, e) {
    var im = pic.querySelector('img'), r = im.getBoundingClientRect(), k = (im.naturalWidth || 888) / (im.naturalHeight || 1264), bw = Math.min(r.width, r.height * k), bh = bw / k;
    var fx = (e.clientX - r.left - (r.width - bw) / 2) / bw, fy = (e.clientY - r.top - (r.height - bh) / 2) / bh; if (!e.clientX && !e.clientY) { fx = .5; fy = .2; }
    var z = B.el('<div class="tome-zoom" role="dialog" aria-label="Крупно" tabindex="-1"><img src="' + im.src + '" alt="' + esc(im.alt) + '" draggable="false"><button type="button" class="icon-btn" aria-label="Обычный размер">' + ic('u-close') + '</button></div>');
    var w = Math.max(bw * 1.8, innerWidth < 700 ? 900 : Math.min(1240, innerWidth * .94)), p = null, m = false;
    R.el.appendChild(z); z.querySelector('img').style.cssText = 'width:' + Math.round(w) + 'px;height:' + Math.round(w / k) + 'px';
    z.scrollLeft = fx * w - z.clientWidth / 2; z.scrollTop = fy * w / k - z.clientHeight / 2; z.focus({preventScroll: true});
    z.onpointerdown = function (ev) { if (ev.pointerType === 'mouse') p = [ev.clientX, ev.clientY, z.scrollLeft, z.scrollTop]; m = false; };
    z.onpointermove = function (ev) {
      if (!p) return; if (Math.abs(ev.clientX - p[0]) + Math.abs(ev.clientY - p[1]) > 6) m = true;
      z.scrollLeft = p[2] - ev.clientX + p[0]; z.scrollTop = p[3] - ev.clientY + p[1];
    };
    z.onpointerup = z.onpointerleave = function () { p = null; };
    z.onclick = function () { if (!m) { z.remove(); if (R) R.el.focus({preventScroll: true}); } };
  }

  /* ---- оглавление и «ещё» ---- */
  function closePop() {
    if (!R || !R.pop) return; R.pop.remove(); R.pop = null;
    [].forEach.call(R.el.querySelectorAll('[data-pop]'), function (x) { x.setAttribute('aria-expanded', 'false'); });
  }
  function row(what, icon, text, cls) { return '<button type="button" class="tome-row ' + (cls || '') + '" data-do="' + what + '">' + ic(icon) + ' ' + esc(text) + '</button>'; }
  function pop(kind) {
    var had = R.pop && R.pop.getAttribute('data-kind') === kind; closePop(); if (had) return;
    var D = R.D, v = shown(), pg = v.filter(function (l) { return l && !l.torn; }).pop(), cur = {}, h, acts, now;
    v.forEach(function (l) { cur[l ? l.id : 'cover'] = 1; });
    if (kind === 'toc') {
      h = '<h3>Оглавление</h3><ol class="tome-toc"><li><button type="button" data-to="0"' + (cur.cover ? ' aria-current="true"' : '') + '><span class="tome-toc-th">' + B.cover(D, 'mini') + '</span><span>Обложка</span></button></li>' + R.list.map(function (l, i) {
        return '<li><button type="button" data-to="' + (i + 1) + '" class="' + (l.torn ? 'torn' : '') + '"' + (cur[l.id] ? ' aria-current="true"' : '') + '><span class="tome-toc-th">' + (l.torn ? B.stub(R.list, l.id) : B.thumb(l)) +
          '</span><span>' + esc(B.name(l)) + '</span>' + (R.fresh[l.id] ? '<em class="tome-tag">новая</em>' : '') + '</button></li>';
      }).join('') + '</ol>';
    } else {
      h = '<div class="tome-set"><span>Размер букв</span><span class="tome-ab"><button type="button" class="btn btn-ghost" data-size="-1" aria-label="Меньше"' + (prefs.size <= -1 ? ' disabled' : '') + '>А−</button>' +
        '<button type="button" class="btn btn-ghost" data-size="1" aria-label="Больше"' + (prefs.size >= 4 ? ' disabled' : '') + '>А+</button></span></div>' +
        '<div class="tome-set"><span>Лист</span><span class="seg" role="group" aria-label="Цвет листа"><button type="button" data-dark="0" aria-pressed="' + !prefs.dark + '">Светлый</button><button type="button" data-dark="1" aria-pressed="' + !!prefs.dark + '">Тёмный</button></span></div>';
      acts = (D.fit ? row('put', 'u-book', 'Вложить в книгу') : '') + (D.show && pg ? row('show', 'u-users', 'Показать лист отряду') : '') +
        ((D.take || []).length ? row('take', 'u-backpack', 'Забрать книгу с собой') : '') + (D.tear && pg ? row('tear', 'u-scroll', 'Вырвать лист', 'danger') : '');
      if (acts) h += '<hr>' + acts;
    }
    R.pop = B.el('<div class="tome-pop" data-kind="' + kind + '"><div class="tome-pop-in">' + h + '</div></div>'); R.el.appendChild(R.pop);
    R.el.querySelector('[data-pop="' + kind + '"]').setAttribute('aria-expanded', 'true');
    now = R.pop.querySelector('.tome-toc [aria-current]'); if (now) now.scrollIntoView({block: 'center', behavior: 'instant'});
    R.pop.addEventListener('click', function (e) {
      if (e.target === R.pop) return closePop();
      var x = e.target.closest('button'), d; if (!x) return;
      if (x.hasAttribute('data-to')) return go(+x.getAttribute('data-to'));
      if (x.hasAttribute('data-size')) { prefs.size += +x.getAttribute('data-size'); keep(); look(); shade(); closePop(); return pop('more'); }
      if (x.hasAttribute('data-dark')) { prefs.dark = x.getAttribute('data-dark') === '1'; keep(); look(); closePop(); return pop('more'); }
      d = x.getAttribute('data-do'); closePop();
      if (d === 'show') B.act(D.cid, 'show', {page: pg.id}).catch(nothing);
      if (d === 'put') { close(true); B.insert(D.fit, pg.id); }
      if (d === 'take') whose(R.el, D.take, function (h) { B.act(D.cid, 'take', {book: D.id, hero: h}).then(function () { redraw(); reload(); }, nothing); });
      if (d === 'tear') ask('Вырвать лист?', (pg.t ? '«' + pg.t + '»: лист' : 'Лист') + ' останется у вас отдельно, а в книге будет рваный край.', 'Вырвать', function () {
        B.act(D.cid, 'tear', {book: D.id, page: pg.id}).then(function () { redraw(); reload(); }, nothing);
      });
    });
  }
  function ask(t, s, yes, cb) {
    var d = R.pop = B.el('<div class="tome-pop ask" data-kind="ask" role="alertdialog" aria-label="' + esc(t) + '"><div class="tome-pop-in"><h3>' + esc(t) + '</h3><p>' + esc(s) + '</p><div class="tome-ask">' +
      '<button type="button" class="btn btn-ghost" data-n>Отмена</button><button type="button" class="btn btn-danger" data-y>' + esc(yes) + '</button></div></div></div>');
    R.el.appendChild(d); d.querySelector('[data-n]').onclick = closePop; d.querySelector('[data-y]').onclick = function () { closePop(); cb(); }; d.querySelector('[data-n]').focus();
  }
  function whose(host, heroes, cb) {   // у игрока несколько героев — спросить, кому забрать
    if (heroes.length < 2) return cb(heroes[0] && heroes[0].id);
    var d = B.el('<div class="tome-pop ask" data-kind="who"><div class="tome-pop-in"><h3>Кому забрать?</h3>' + heroes.map(function (h) {
      return '<button type="button" class="tome-row" data-h="' + h.id + '">' + ic('u-user') + ' ' + esc(h.name) + '</button>'; }).join('') + '</div></div>');
    host.appendChild(d); d.querySelector('button').focus();
    d.addEventListener('click', function (e) {
      var x = e.target.closest('[data-h]'); e.stopPropagation(); if (!x && e.target !== d) return;
      d.remove(); if (x) cb(+x.getAttribute('data-h'));
    });
  }

  function wire() {
    var el = R.el;
    el.addEventListener('click', function (e) {
      if (!R || (R.pop && R.pop.contains(e.target))) return; var x = e.target.closest('button'); if (!x) return;
      if (x.classList.contains('tome-x')) return close();
      if (x.classList.contains('prev')) return step(-1);
      if (x.classList.contains('next')) return step(1);
      if (x.hasAttribute('data-to')) return go(+x.getAttribute('data-to'));
      if (x.hasAttribute('data-pop')) return pop(x.getAttribute('data-pop'));
      if (x.hasAttribute('data-mode-btn')) { prefs.mode = x.getAttribute('data-mode-btn'); keep(); look(); chrome(); shade(); return; }
      if (x.hasAttribute('data-put')) return put(x.getAttribute('data-put'));
      if (x.hasAttribute('data-zoom')) return zoom(x, e);
    });
    el.addEventListener('keydown', function (e) {
      if (!R) return; var z = el.querySelector('.tome-zoom'), who = el.querySelector('[data-kind="who"]');
      if (e.key === 'Escape') {
        e.preventDefault(); e.stopPropagation();
        if (z) z.remove(); else if (who) who.remove(); else if (R.pop) closePop(); else return close();
        R.el.focus({preventScroll: true}); return;
      }
      if (z || R.pop || who) return;
      if (e.key === 'ArrowRight' || e.key === 'PageDown') { e.preventDefault(); step(1); }
      if (e.key === 'ArrowLeft' || e.key === 'PageUp') { e.preventDefault(); step(-1); }
    });
    trap(el);
  }

  /* ---- вложить лист: он ложится на место, рваный край под ним гаснет ---- */
  function put(page) { B.act(R.D.cid, 'insert', {page: page}).then(function () { redraw(); reload(page); }, nothing); }
  function landed(id) {
    var l = R.el.querySelector('.tome-leaf[data-leaf="' + id + '"]'), s; if (!l || B.calm.matches) return;
    s = B.el(B.stub(R.list, 'x-' + id, 'fade')); l.parentNode.insertBefore(s, l); l.classList.add('drop');
    setTimeout(function () { l.classList.remove('drop'); s.remove(); }, 1500);
  }
  B.insert = function (book, page) {   // из сумки: книга открывается на рваном крае, и лист встаёт в него
    function there() { return R && R.src.k === 'book' && String(R.src.id) === String(book); }
    return B.open({k: 'book', id: book}, {page: page}).then(function () { if (there()) setTimeout(function () { if (there()) put(page); }, B.calm.matches ? 60 : 620); });
  };

  addEventListener('resize', function () {
    if (!R) return; if ((wide() && !single()) !== R.wide) return build();
    fit(); shade(); if (!R.track) return;
    R.hold = 1; R.track.scrollLeft = (single() ? 0 : R.i) * R.track.clientWidth; setTimeout(function () { if (R) R.hold = 0; }, 80);
  });

  /* ================= полка ================= */
  var SH = null;
  B.shelf = function (id) {
    told('shelf' + id);
    if (SH && String(SH.id) === String(id)) return Promise.resolve();
    return B.get('/books/shelf/' + id + '.json').then(function (S) {
      shutShelf(true);
      SH = {id: id, S: S, sel: null, from: doc.activeElement};
      SH.el = B.el('<div class="tome-reader tome-shelf" role="dialog" aria-modal="true" aria-label="' + esc(S.name) + '" tabindex="-1" data-no-ptr><header class="tome-top"><button type="button" class="icon-btn tome-x" aria-label="Отойти от полки">' +
        ic('u-close') + '</button><div class="tome-ttl"><b></b><span></span></div></header><div class="tome-shelf-body"></div></div>');
      SH.el._close = function () { shutShelf(); };
      top().appendChild(SH.el); lock(); drawShelf(); SH.el.focus({preventScroll: true}); trap(SH.el);
      SH.el.addEventListener('click', function (e) {
        var x = e.target.closest('button, .tome-pop'), b; if (!x || !SH) return;
        if (x.classList.contains('tome-x')) return shutShelf();
        if (x.classList.contains('tome-pop')) { if (e.target === x) hand(null); return; }
        if (x.hasAttribute('data-pick')) return hand(x.getAttribute('data-pick'));
        b = SH.sel;
        if (x.hasAttribute('data-s-read')) { hand(null); return B.open({k: 'book', id: b}); }
        if (x.hasAttribute('data-s-take')) {
          hand(null);
          return whose(SH.el, SH.S.heroes, function (h) { B.act(SH.S.cid, 'take', {book: +b, hero: h}).then(function () { redraw(); againShelf(); }, againShelf); });
        }
      });
      SH.el.addEventListener('keydown', function (e) {
        if (e.key !== 'Escape' || !SH) return; e.preventDefault();
        var who = SH.el.querySelector('[data-kind="who"]'); if (who) who.remove(); else if (SH.sel) hand(null); else shutShelf();
      });
    }, function () { B.say('warn', 'Этой полки рядом уже нет.'); });
  };
  function shutShelf(quick) {
    if (!SH) return; var el = SH.el, from = SH.from; SH = null;
    if (quick || B.calm.matches) el.remove(); else { el.classList.add('bye'); setTimeout(function () { el.remove(); }, 200); }
    lock(); if (from && doc.contains(from)) from.focus({preventScroll: true});
  }
  function againShelf() {
    if (!SH) return; var was = SH;
    B.get('/books/shelf/' + SH.id + '.json').then(function (S) { if (SH !== was) return; SH.S = S; drawShelf(); }, function (e) {
      if (SH === was && e.code) { shutShelf(); B.say('info', 'Полка закрыта: отряд отошёл от неё.'); }
    });
  }
  B.who = function (names) {
    return names.length ? '<span class="tome-who">' + names.map(function (n) { return '<i title="Читает ' + esc(n) + '">' + esc(n.charAt(0)) + '</i>'; }).join('') + '</span>' : '';
  };
  function drawShelf() {
    var S = SH.S; SH.el.querySelector('.tome-ttl b').textContent = S.name;
    SH.el.querySelector('.tome-shelf-body').innerHTML = '<div class="tome-shelf-in">' + (S.place ? '<p class="tome-place">' + esc(S.place) + '</p>' : '') + (S.books.length ? '<ul class="tome-row-books">' + S.books.map(function (b) {
      return '<li><button type="button" class="tome-stand" data-pick="' + b.id + '" aria-label="' + esc(b.title) + '"><span class="tome-stand-c">' + B.cover(b) + B.who(b.who) + '</span><span class="tome-stand-t"><b>' + esc(B.named(b.title)) + '</b><small>' + esc(b.author) + '</small></span></button></li>';
    }).join('') + '</ul>' : '<p class="tome-none">Книг здесь больше нет.</p>') + '</div>';
    if (SH.sel && !S.books.some(function (b) { return String(b.id) === String(SH.sel); })) hand(null);
  }
  function hand(id) {                  // книга в руках: читать или забрать
    var old = SH.el.querySelector('.tome-pop'), b, p; if (old) old.remove(); SH.sel = id; if (!id) { SH.el.focus({preventScroll: true}); return; }
    b = SH.S.books.filter(function (x) { return String(x.id) === String(id); })[0];
    p = B.el('<div class="tome-pop hand" data-kind="hand"><div class="tome-pop-in"><div class="tome-hand">' + B.cover(b) + '<div>' + (B.named(b.title) ? '<h3>' + esc(b.title) + '</h3>' : '') + (b.author ? '<p class="muted">' + esc(b.author) + '</p>' : '') +
      (b.take ? '' : '<p class="tome-stay">' + ic('u-lock') + ' Остаётся на полке</p>') + '</div></div><div class="tome-hand-act">' +
      (b.take && SH.S.heroes.length ? '<button type="button" class="btn btn-ghost" data-s-take>' + ic('u-backpack') + ' Забрать</button>' : '') + '<button type="button" class="btn" data-s-read>' + ic('u-book') + ' Читать</button></div></div></div>');
    SH.el.appendChild(p); p.querySelector('[data-s-read]').focus({preventScroll: true});
  }

  /* ================= живое: правки Мастера и отряда ================= */
  doc.addEventListener('live-data', function (e) {
    var all = (e.detail || {}).books || {}, x, s;
    Object.keys(all).forEach(function (c) { V[c] = all[c].v; });
    x = R && all[R.D.cid]; if (x && x.v !== R.v) { R.v = x.v; reload(); }
    x = SH && all[SH.S.cid];
    if (x) { s = x.v + JSON.stringify(x.reading.map(function (r) { return [r.b, r.name]; })); if (SH.sig !== s) { if (SH.sig !== undefined) againShelf(); SH.sig = s; } }
    if (B.onLive) B.onLive(all);
  });

  /* ================= кнопки страниц и ссылки уведомлений ================= */
  function run(what, d) {
    var ref = {};
    if (what === 'read') return B.open({k: 'book', id: d.id}, {page: d.page});
    if (what === 'sheet') return B.open({k: 'sheet', id: d.id});
    if (what === 'shown') return B.open({k: 'shown', id: d.id});
    if (what === 'shelf') return B.shelf(d.id);
    if (what === 'insert') return B.insert(d.book, d.id);
    if (what === 'edit' && B.edit) return B.edit(+d.cid, +d.id, d.page);
    if (what === 'give') {
      if (d.kind === 'sheet') ref.sheet = d.id; else ref.book = +d.id;
      ref.loc = d.to === 'loot' ? {k: 'loot'} : {k: 'hero', id: +d.to};
      return B.act(d.cid, 'give', ref).then(redraw, nothing);
    }
  }
  doc.addEventListener('click', function (e) {
    var x = e.target.closest && e.target.closest('[data-tome]'), menu; if (!x || x.disabled) return;
    e.preventDefault(); menu = x.closest('details.menu[open]'); if (menu) menu.open = false;
    run(x.getAttribute('data-tome'), x.dataset);
  });
  var LINK = /#tome-(read|sheet|shelf|shown|book)-([0-9a-z]+)(?:-([0-9a-z]+))?$/;
  B.link = function (u) {              // уведомление ведёт к книге: {key, label, run} или null (static/live.js)
    var m = LINK.exec(u || ''), c = m && /\/campaign\/(\d+)\//.exec(u); if (!m) return null;
    return {key: m[1] + m[2], label: {shelf: 'К полке', shown: 'Смотреть'}[m[1]] || 'Открыть', run: function () {
      if (m[1] !== 'book') run(m[1], {id: m[2], page: m[3]}); else if (B.edit && c) B.edit(+c[1], +m[2], m[3]); else location.href = u;
    }};
  };
  function fromHash() {
    var u = location.href, l = B.link(u); if (!l) return;
    history.replaceState(history.state, '', location.pathname + location.search); l.run();
  }
  addEventListener('hashchange', fromHash);
  if (doc.readyState === 'complete') fromHash(); else addEventListener('load', fromHash);
})();
