/* Книга на телевизоре: картинки — разворотом, текст — крупно, в две колонки, по экранам. Листает Мастер (static/books-gm.js).

   tv.js на каждом опросе отдаёт сюда j.book из /tv/state: {b, v, mode, step, leaf, part, at, url}. step — сколько раз Мастер нажал
   «вперёд» и «назад», at — сколько нажатий экран уже исполнил. Сами страницы берутся отдельно, когда книга менялась (растёт v).
   Где остановился экран, он сообщает сам: POST /tv/book/pos — подпись для Мастера и место, если телевизор перезагрузят. */
(function () {
  'use strict';
  var B = window.Books, doc = document; if (!B) return;
  var host = null, stage, sp = null, book = null, cur = null, gen = 0, ver = null, mode = '', zoom = 1;
  var at = 0, part = 0, parts = 1, done = 0, odd = 0, wait = false, sent = '';      // at: 0 — обложка, дальше номер места в книге

  function leaves() { return book.leaves; }
  function spread() { return Math.ceil(at / 2); }
  function idAt() { return at ? leaves()[at - 1].id : 'cover'; }
  function find(id) { for (var i = 0, l = leaves(); i < l.length; i++) if (l[i].id === id) return i + 1; return 0; }
  function size() { sp.size(innerWidth * .875, innerHeight * .85); }

  function build() {
    host = B.el('<div class="tome-tv" aria-live="polite"><div class="tome-tv-stage"><div class="tome-tv-text"></div></div><div class="tome-tv-foot"><b></b><span class="tome-tv-cap"></span></div></div>');
    doc.body.appendChild(host); stage = host.firstChild; sp = new B.Spread(stage, {tv: true}); size();
  }
  function text(l) {                       // страница текста: сколько на неё нужно экранов, столько и «вперёд»
    var box = host.querySelector('.tome-tv-text'), f, last, r, k, gap, w; stage.classList.add('is-text'); box.classList.remove('one');
    box.innerHTML = '<div class="tome-tv-flow">' + (l.t ? '<h3>' + B.esc(l.t) + '</h3>' : '') + B.md(l.text) + '</div>'; f = box.firstChild; f.style.fontSize = '';
    last = f.lastElementChild.getClientRects(); k = f.getBoundingClientRect();
    if (last.length && last[last.length - 1].left < k.left + k.width * .4) { box.classList.add('one'); if (f.scrollWidth > f.clientWidth + 4) box.classList.remove('one'); }      // короткая — одним столбцом посередине
    w = f.clientWidth; gap = parseFloat(getComputedStyle(f).columnGap) || 0; parts = Math.max(1, Math.round((f.scrollWidth + gap) / (w + gap))); part = Math.min(part, parts - 1);
    r = -part * (w + gap); f.style.transform = r ? 'translateX(' + r + 'px)' : 'none';
  }
  function more() { [].forEach.call(sp.el.querySelectorAll('.tome-txt'), function (t) { t.classList.toggle('more', t.scrollHeight > t.clientHeight + 4); }); }
  function draw(turn) {
    var l = at ? leaves()[at - 1] : null;
    if (mode === 'text' && l && l.text) text(l);
    else {
      part = mode === 'text' ? 0 : part; parts = 1; stage.classList.remove('is-text');
      if (turn && sp.book && sp.i !== spread()) sp.go(spread(), more); else sp.draw(book, spread()); more();
    }
    say(); soon();
  }
  function soon() { leaves().slice(Math.max(0, at - 2), at + 5).forEach(function (l) { if (l.img) new Image().src = B.img(l.img); }); }      // соседние листы готовы заранее
  function say() {
    var l = leaves(), s = spread(), t, end, cap = host.querySelector('.tome-tv-cap');
    if (!at) t = 'Обложка'; else if (mode === 'text') t = B.name(l[at - 1]); else t = [l[2 * s - 2], l[2 * s - 1]].filter(Boolean).map(B.name).join(' · ');
    host.querySelector('.tome-tv-foot b').textContent = B.named(book.title); cap.textContent = at ? t : '';
    end = mode === 'text' ? at >= l.length && part >= parts - 1 : s >= Math.ceil(l.length / 2);
    post({book: cur, leaf: idAt(), part: part, step: done, label: t + (mode === 'text' && parts > 1 ? ' · ' + (part + 1) + ' из ' + parts : ''), start: at ? 0 : 1, end: end ? 1 : 0});
  }
  function post(m) {
    var key = JSON.stringify(m), fd = new FormData(); if (key === sent) return; sent = key; wait = true;
    Object.keys(m).forEach(function (k) { fd.set(k, m[k]); }); fd.set('csrf_token', (window.TV || {}).csrf || '');
    fetch('/tv/book/pos', {method: 'POST', body: fd, credentials: 'same-origin'}).then(function (r) { if (!r.ok) throw 0; }).catch(function () { sent = ''; }).then(function () { wait = false; odd = 0; });
  }
  function step(d) {
    var n = leaves().length;
    if (mode === 'text') {
      if (d > 0 && part < parts - 1) part++; else if (d < 0 && part > 0) part--;
      else if (d > 0 ? at < n : at > 0) { at += d; part = d < 0 ? 999 : 0; parts = 1; }
    } else { var s = Math.max(0, Math.min(Math.ceil(n / 2), spread() + d)); at = s ? 2 * s - 1 : 0; part = 0; }
  }
  function off() {
    if (!host) return; var h = host; host = sp = book = cur = ver = null; gen++; sent = '';
    h.classList.add('bye'); setTimeout(function () { h.remove(); }, B.calm.matches ? 0 : 420);
  }

  // вернёт true, если на экране что-то изменилось
  function update(j, z) {
    if (!j) { var was = !!host; off(); return was; }
    if (z && z !== zoom) { zoom = z; if (host) { host.style.setProperty('--z', z); if (book) draw(); } }
    if (cur !== j.b || !host) { off(); cur = j.b; build(); host.style.setProperty('--z', zoom); host.hidden = true; }
    if (ver !== j.v) {                     // книгу правили или показали впервые — свежие страницы
      var my = ++gen, first = !book; ver = j.v;
      B.get(j.url).then(function (d) {
        if (my !== gen || !host) return; var id = book ? idAt() : j.leaf, old = at;
        if (!first && JSON.stringify(d) === JSON.stringify(book)) return;
        book = d; at = find(id) || (first || id === 'cover' ? 0 : Math.min(old, d.leaves.length)); if (first) { part = j.part || 0; done = j.at; mode = j.mode; } sp.book = null; sent = ''; host.hidden = false; draw();
      }).catch(function () { if (my === gen) ver = null; });
      if (first) return true;
    }
    if (!book) return false;
    if (j.at !== done && !wait) {          // Мастер показал книгу заново или место сменил другой экран — встать туда же
      if (++odd > 1) { odd = 0; at = find(j.leaf); part = j.part || 0; done = j.at; mode = j.mode; sent = ''; draw(); return true; }
    } else odd = 0;
    if (j.mode !== mode) { mode = j.mode; part = 0; draw(); return true; }
    if (j.step === done || odd) return false;
    var d = j.step > done ? 1 : -1, n = Math.min(12, Math.abs(j.step - done)); done = j.step;
    while (n--) { step(d); if (n && mode === 'text' && at && leaves()[at - 1].text) { text(leaves()[at - 1]); } } draw(true); return true;
  }
  addEventListener('resize', function () { if (host && book) { size(); draw(); } });
  if (doc.fonts && doc.fonts.ready) doc.fonts.ready.then(function () { if (host && book && mode === 'text') draw(); });
  window.BookTV = {update: update};
})();
