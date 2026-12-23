/* Картинка вещи (turntables/item_pics.py, templates/_item_pic.html, static/item-pic.css).
   Нажали на место картинки в строке вещи ([data-ip]) — картинка открывается крупно; если её нет, а менять можно — окно выбора.
   Окно: значок из набора (static/item-icons.json, поиск по названию) или своя картинка с подвижным кадром.
   Поле «Картинка» в формах ([data-ipf]) ничего не отправляет само: выбранное лежит в полях img и true_img этой формы.
   Строки вещей перерисовывает живое обновление, поэтому всё — делегированием от document. */
(function () {
  'use strict';
  var me = document.currentScript, SPRITE = me.dataset.sprite, LIST = me.dataset.list;
  var dlg = null, big = null, D = null, S = null, saving = false;

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function ic(name) { return window.ic ? window.ic(name) : ''; }
  function csrf() {
    var m = document.querySelector('meta[name="csrf-token"]'), i = document.querySelector('input[name="csrf_token"]');
    return (window.LIVE && window.LIVE.csrf) || (m && m.content) || (i && i.value) || '';
  }
  function low(s) { return String(s || '').toLowerCase().replace(/ё/g, 'е'); }
  function words(s) { return low(s).split(/[^a-zа-я0-9]+/).filter(Boolean); }
  function file(v, k) { return '/item-pic/f/' + v + '.' + k + '.webp'; }
  function isIcon(v) { return v && v.slice(0, 2) === 'i:'; }
  function svg(id) { return '<svg class="ic ip-svg" aria-hidden="true" focusable="false"><use href="' + SPRITE + '#it-' + esc(id) + '"></use></svg>'; }
  function art(v, fallback) { return isIcon(v) ? svg(v.slice(2)) : v ? '<img src="' + file(v, 's') + '" alt="" draggable="false">' : ic(fallback || 'u-plus'); }

  /* ---------- крупно ---------- */
  function enlarge(ctx) {
    if (!big) {
      big = document.createElement('dialog');
      big.className = 'md-lb ip-lb';
      big.innerHTML = '<figure class="md-lb-fig"><img alt="" draggable="false"><figcaption></figcaption></figure>' +
        '<button type="button" class="md-lb-x" aria-label="Закрыть">×</button><button type="button" class="btn ip-lb-ch">' + ic('u-edit') + ' Изменить</button>';
      document.body.appendChild(big);
      big.addEventListener('click', function (e) {
        if (e.target.closest('.ip-lb-ch')) { big.close(); open(big._ctx); return; }
        if (e.target.tagName !== 'IMG') big.close();
      });
    }
    big._ctx = ctx;
    big.setAttribute('aria-label', 'Картинка: ' + ctx.n);
    var img = big.querySelector('img'); img.src = ctx.f; img.alt = ctx.n;
    big.querySelector('figcaption').textContent = ctx.n;
    big.querySelector('.ip-lb-ch').hidden = !ctx.e;
    big.showModal();
  }

  /* ---------- окно выбора ---------- */
  function build() {
    dlg = document.createElement('dialog');
    dlg.className = 'modal ip-dlg';
    dlg.setAttribute('aria-labelledby', 'ip-t');
    dlg.innerHTML = '<header class="ip-head"><h2 id="ip-t">Картинка<small></small></h2><button type="button" class="shape-x" data-ip-x aria-label="Закрыть">×</button></header>' +
      '<div class="ip-tabs" role="group" aria-label="Какую картинку выбрать"><button type="button" data-ip-slot="img">Как выглядит</button><button type="button" data-ip-slot="true_img">Настоящая</button></div>' +
      '<p class="ip-note"></p>' +
      '<div class="ip-top"><div class="ip-prev"></div><div class="ip-acts">' +
      '<label class="btn btn-ghost ip-file"><input type="file" accept="image/*" data-native>' + svg('painting') + ' <span>Своя картинка</span></label>' +
      '<button type="button" class="btn btn-ghost" data-ip-move>Сдвинуть кадр</button><button type="button" class="btn btn-ghost" data-ip-none>Убрать</button>' +
      '<p class="ip-hint" aria-live="polite"></p></div></div>' +
      '<div class="ip-find"><label for="ip-q">Найти значок</label><input id="ip-q" type="search" autocomplete="off" placeholder="меч, зелье, кольцо"></div>' +
      '<div class="ip-jump" role="group" aria-label="Разделы"></div><div class="ip-list"></div><p class="ip-err" role="alert"></p>' +
      '<footer class="ip-foot"><button type="button" class="btn btn-ghost" data-ip-x>Отмена</button><button type="button" class="btn" data-ip-ok>Готово</button></footer>';
    document.body.appendChild(dlg);
    dlg.addEventListener('click', click);
    dlg.querySelector('[type=file]').addEventListener('change', function () { if (this.files[0]) own(this.files[0]); this.value = ''; });
    dlg.querySelector('#ip-q').addEventListener('input', find);
    dlg.querySelector('#ip-q').addEventListener('keydown', function (e) {
      if (e.key !== 'Enter') return;
      e.preventDefault();
      var b = this.value.trim() && dlg.querySelector('.ip-list [data-ip-i]:not([hidden])');
      if (b) pickIcon(b.dataset.ipI);
    });
    dlg.addEventListener('paste', function (e) {
      var f = Array.prototype.filter.call((e.clipboardData || {}).files || [], function (x) { return /^image\//.test(x.type); })[0];
      if (f) { e.preventDefault(); own(f); }
    });
    dlg.addEventListener('dragover', function (e) { e.preventDefault(); e.stopPropagation(); });
    dlg.addEventListener('drop', function (e) {
      e.preventDefault(); e.stopPropagation();
      if (e.dataTransfer.files[0]) own(e.dataTransfer.files[0]);
    });
    dlg.addEventListener('close', function () { drop(S.img); drop(S.true_img); });
    frame(dlg.querySelector('.ip-prev'));
  }
  function drop(s) { if (s && s.url && s.file) URL.revokeObjectURL(s.url); }

  // состояние одной картинки: v — что выбрано ("" — ничего); file или move — своя картинка с кадром x, y (0–100)
  function slot(v) { return {v: v || '', was: v || '', file: null, move: false, url: '', x: 50, y: 50}; }
  function now() { return S[S.at]; }

  function open(ctx) {
    if (!dlg) build();
    S = {ctx: ctx, at: 'img', img: slot(ctx.img), true_img: slot(ctx.t)};
    dlg.querySelector('#ip-t small').textContent = ctx.n || '';
    dlg.querySelector('.ip-tabs').hidden = !ctx.u;
    dlg.querySelector('#ip-q').value = '';
    err('');
    icons(); paint();
    dlg.showModal();
    dlg.querySelector('.ip-list').scrollTop = 0;
    if (matchMedia('(hover: hover)').matches) dlg.querySelector('#ip-q').focus();
  }
  function icons() {
    if (D) { grid(); return; }
    fetch(LIST, {credentials: 'same-origin'}).then(function (r) { return r.json(); }).then(function (j) {
      j.icons.forEach(function (i) { i.nw = words(i.n); i.ww = words(i.w); });
      D = j; if (dlg.open) grid();
    }).catch(function () { err('Значки не загрузились. Проверьте связь.'); });
  }
  // слова сравниваются без окончаний: «стрелы» и «стрела», «свитков» и «свиток»; «костюм» и «кость» — разные
  function stem(w) {
    var t = w.replace(/(ами|ями|ыми|ими|ого|его|ому|ему|ов|ев|ей|ой|ый|ий|ая|яя|ое|ее|ые|ие|ых|их|ым|им|ом|ем|ам|ям|ах|ях|ую|юю|ия|ью|[аеиоуыэюяьй])$/, '');
    if (t.length < 2) t = w;
    return t.length > 4 ? t.replace(/[оеё]([кцнл])$/, '$1') : t;             // беглая гласная: «свиток» и «свитка»
  }
  function alike(a, b) {
    a = stem(a); b = stem(b);
    var n = Math.min(a.length, b.length), k = 0;
    if (a === b) return true;
    if (Math.abs(a.length - b.length) > 1) return false;
    while (k < n && a[k] === b[k]) k++;
    return k > 4 && k >= n - 1;
  }
  // значки к названию вещи: важнее то, что после двоеточия («Священный символ: амулет»), меньше — то, что в скобках;
  // «набор», «для» и размер («длинный») сами ничего не значат; не нашлось ничего — считаются и они
  var EMPTY = /^(с|со|на|по|в|и|из|от|к|у|о|за|до|или|для|без|фут|футов|набор.*|инструмент.*|предмет.*|фокусировк.*|(длинн|коротк|больш|небольш|легк|тяжел|ручн|обычн).*)$/;
  var ADJ = /([ыиоа]й|ая|яя|ое|ее|ые|ого|его|ых|их|ую)$/;
  function fits(name) {
    var parts = [], ws = [], text = String(name || '').replace(/\(([^)]*)\)?/g, function (m, t) { parts.push([t, 1]); return ' '; }), at = text.lastIndexOf(':');
    if (at >= 0) parts.push([text.slice(0, at), 1], [text.slice(at + 1), 4]); else parts.push([text, 2]);
    parts.forEach(function (p) { words(p[0]).forEach(function (w) { ws.push([w, p[1]]); }); });
    function best(ws) {
      var out = D.icons.map(function (i) {
        return {i: i, s: ws.reduce(function (s, p) {
          var same = function (x) { return alike(p[0], x); };
          return s + p[1] * (i.nw.some(same) ? (ADJ.test(p[0]) ? 2 : 3) : i.ww.some(same) ? 1 : 0);
        }, 0)};
      }).filter(function (x) { return x.s; }).sort(function (a, b) { return b.s - a.s; });
      return out.filter(function (x) { return x.s * 3 > out[0].s; }).slice(0, 8).map(function (x) { return x.i; });
    }
    var full = best(ws.filter(function (p) { return !EMPTY.test(p[0]); }));
    return full.length ? full : best(ws);
  }
  function group(title, list) {
    return list.length ? '<section data-ip-g="' + esc(title) + '"><h3>' + esc(title) + '</h3><div class="ip-grid">' + list.map(function (i) {
      return '<button type="button" data-ip-i="' + i.id + '" aria-pressed="false">' + svg(i.id) + '<span>' + esc(i.n) + '</span></button>';
    }).join('') + '</div></section>' : '';
  }
  function grid() {
    dlg.querySelector('.ip-list').innerHTML = group('Подходят к названию', fits(S.ctx.n)) +
      D.groups.map(function (g) { return group(g[1], D.icons.filter(function (i) { return i.g === g[0]; })); }).join('') +
      '<p class="ip-none" hidden>Такого значка нет. Попробуйте другое слово или поставьте свою картинку.</p>';
    dlg.querySelector('.ip-jump').innerHTML = D.groups.map(function (g) { return '<button type="button" data-ip-to="' + esc(g[1]) + '">' + esc(g[1]) + '</button>'; }).join('');
    dlg.querySelector('.ip-jump').scrollLeft = 0;
    find(); mark();
  }
  function find() {
    if (!D) return;
    var ws = words(dlg.querySelector('#ip-q').value), any = false, by = {};
    D.icons.forEach(function (i) {
      by[i.id] = ws.every(function (w) { return i.nw.concat(i.ww).some(function (x) { return x.indexOf(w) === 0 || (w.length > 2 && x.indexOf(w) > 0) || (w.length > 3 && alike(w, x)); }); });
    });
    dlg.querySelectorAll('.ip-list section').forEach(function (s, k) {
      var n = 0, suit = !k && s.querySelector('h3').textContent === 'Подходят к названию';
      s.querySelectorAll('[data-ip-i]').forEach(function (b) { b.hidden = !by[b.dataset.ipI] || (suit && !!ws.length); if (!b.hidden) n++; });
      s.hidden = !n; any = any || !!n;
    });
    dlg.querySelector('.ip-none').hidden = any;
    dlg.querySelector('.ip-jump').hidden = !!ws.length;             // при поиске видно только найденное
    dlg.querySelector('.ip-list').scrollTop = 0;
  }
  function mark() {
    var s = now(), id = !s.file && !s.move && isIcon(s.v) ? s.v.slice(2) : '';
    dlg.querySelectorAll('[data-ip-i]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.ipI === id ? 'true' : 'false'); });
  }

  function paint() {
    var s = now(), box = dlg.querySelector('.ip-prev'), ctx = S.ctx, live = s.file || s.move, own = live || (s.v && !isIcon(s.v));
    box.classList.toggle('can-move', !!live);
    box.tabIndex = live ? 0 : -1;
    if (live) { box.setAttribute('role', 'img'); box.setAttribute('aria-label', 'Кадр картинки. Стрелки сдвигают его.'); } else { box.removeAttribute('role'); box.removeAttribute('aria-label'); }
    box.innerHTML = live ? '<img src="' + s.url + '" alt="" draggable="false">' : art(s.v, S.at === 'img' ? ctx.ic || 'u-chest' : 'u-chest');
    box.classList.toggle('is-none', !live && !s.v);
    if (live) {
      var img = box.firstChild;
      put(img, s);
      img.onload = function () { s.flat = Math.abs(img.naturalWidth - img.naturalHeight) < 4; hint(); };
      img.onerror = function () { if (!s.file) return; s.file = null; s.v = s.was; paint(); err('Этот файл не открылся. Подойдут JPG, PNG, WebP или GIF.'); };
    }
    dlg.querySelector('.ip-file span').textContent = own ? 'Другая картинка' : 'Своя картинка';
    dlg.querySelector('[data-ip-move]').hidden = live || !s.v || isIcon(s.v);
    dlg.querySelector('[data-ip-none]').hidden = !live && !s.v;
    dlg.querySelectorAll('[data-ip-slot]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.ipSlot === S.at ? 'true' : 'false'); });
    var note = dlg.querySelector('.ip-note');
    note.hidden = !ctx.u;
    note.textContent = S.at === 'img' ? 'Её игроки видят сейчас.' : 'Её видите только вы. Игроки увидят, когда вещь опознают.';
    hint(); mark();
  }
  function hint() {
    var s = now();
    dlg.querySelector('.ip-hint').textContent = (s.file || s.move) && !s.flat ? 'Потяните картинку, чтобы сдвинуть кадр.' : '';
  }
  function put(img, s) { img.style.objectPosition = s.x + '% ' + s.y + '%'; }
  function err(t) { dlg.querySelector('.ip-err').textContent = t; }

  function own(f) {
    var s = now();
    drop(s);
    s.file = f; s.move = false; s.flat = false; s.url = URL.createObjectURL(f); s.x = 50; s.y = 50;
    err(''); paint();
  }
  function pickIcon(id) { var s = now(); drop(s); s.file = null; s.move = false; s.v = 'i:' + id; err(''); paint(); }

  function click(e) {
    var t = e.target, b;
    if (t === dlg || t.closest('[data-ip-x]')) { if (!saving) dlg.close(); return; }
    if ((b = t.closest('[data-ip-i]'))) { pickIcon(b.dataset.ipI); return; }
    if ((b = t.closest('[data-ip-to]'))) {
      var list = dlg.querySelector('.ip-list'), to = list.querySelector('[data-ip-g="' + b.dataset.ipTo + '"]');
      if (to) list.scrollTo({top: to.offsetTop - list.offsetTop, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});
      return;
    }
    if ((b = t.closest('[data-ip-slot]'))) { S.at = b.dataset.ipSlot; err(''); paint(); return; }
    if (t.closest('[data-ip-none]')) { var s = now(); drop(s); s.file = null; s.move = false; s.v = ''; err(''); paint(); return; }
    if (t.closest('[data-ip-move]')) { s = now(); s.move = true; s.flat = false; s.url = file(s.v, 'v'); s.x = s.y = 50; paint(); return; }
    if (t.closest('[data-ip-ok]')) save();
  }

  // кадр: картинку двигают пальцем или мышью, с клавиатуры — стрелками
  function frame(box) {
    var from = null;
    function shift(dx, dy) {
      var s = now(), img = box.querySelector('img');
      if (!img || !img.naturalWidth) return;
      var k = Math.max(box.clientWidth / img.naturalWidth, box.clientHeight / img.naturalHeight);
      var rx = img.naturalWidth * k - box.clientWidth, ry = img.naturalHeight * k - box.clientHeight;
      if (rx > 1) s.x = Math.max(0, Math.min(100, s.x - dx / rx * 100));
      if (ry > 1) s.y = Math.max(0, Math.min(100, s.y - dy / ry * 100));
      put(img, s);
    }
    box.addEventListener('pointerdown', function (e) {
      if (!box.classList.contains('can-move')) return;
      e.preventDefault(); box.setPointerCapture(e.pointerId); box.focus({preventScroll: true});
      from = {x: e.clientX, y: e.clientY};
    });
    box.addEventListener('pointermove', function (e) {
      if (!from) return;
      shift(e.clientX - from.x, e.clientY - from.y);
      from = {x: e.clientX, y: e.clientY};
    });
    ['pointerup', 'pointercancel'].forEach(function (n) { box.addEventListener(n, function () { from = null; }); });
    box.addEventListener('keydown', function (e) {
      var d = {ArrowLeft: [6, 0], ArrowRight: [-6, 0], ArrowUp: [0, 6], ArrowDown: [0, -6]}[e.key];
      if (d && box.classList.contains('can-move')) { e.preventDefault(); shift(d[0], d[1]); }
    });
  }

  /* ---------- сохранить ---------- */
  function post(url, fields) {
    var fd = new FormData();
    fd.set('csrf_token', csrf());
    Object.keys(fields).forEach(function (k) { fd.set(k, fields[k]); });
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(function (r) {
      return r.json().catch(function () { return {ok: false, error: r.status === 413 ? 'Картинка слишком большая.' : r.status === 403 ? 'Сейчас менять нельзя.' : 'Не получилось. Попробуйте ещё раз.'}; });
    }, function () { return {ok: false, error: 'Нет связи с сайтом.'}; }).then(function (j) { if (!j.ok) throw j; return j; });
  }
  function ready(s) {                       // своя картинка сначала уходит на сервер и получает имя
    if (!s.file && !s.move) return Promise.resolve(s.v);
    var f = {cx: s.x.toFixed(1), cy: s.y.toFixed(1)};
    if (s.file) f.file = s.file; else f.base = s.v;
    return post('/item-pic', f).then(function (j) { drop(s); s.file = null; s.move = false; s.v = j.v; return j.v; });
  }
  function save() {
    if (saving) return;
    var ctx = S.ctx, ok = dlg.querySelector('[data-ip-ok]');
    saving = true; ok.setAttribute('aria-busy', 'true'); err('');
    ready(S.img).then(function () { return ctx.u ? ready(S.true_img) : ''; }).then(function () {
      if (ctx.form) {
        field(ctx.form, 'img').value = S.img.v;
        if (ctx.u) field(ctx.form, 'true_img').value = S.true_img.v;
        paintField(ctx.form);
        return null;
      }
      var f = {w: ctx.w, id: ctx.id};
      if (S.img.v !== S.img.was) f.img = S.img.v;
      if (ctx.u && S.true_img.v !== S.true_img.was) f.true_img = S.true_img.v;
      if (f.img === undefined && f.true_img === undefined) return null;
      return post('/item-pic/set', f).then(function () {
        var e = new CustomEvent('item-pic:saved', {cancelable: true, detail: f});
        if (!document.dispatchEvent(e)) return;             // страница перечитала себя сама (static/shop.js)
        if (window.liveRefreshNow) window.liveRefreshNow(); else location.reload();
      });
    }).then(function () { dlg.close(); }, function (j) { err((j && j.error) || 'Не получилось. Попробуйте ещё раз.'); paint(); })
      .then(function () { saving = false; ok.removeAttribute('aria-busy'); });
  }

  /* ---------- поле «Картинка» в формах ---------- */
  function field(box, name) { return box.querySelector('input[name$="' + (name === 'img' ? '' : 'true_') + 'img"]' + (name === 'img' ? ':not([name$="true_img"])' : '')); }
  function val(box, name) { var i = field(box, name); return i ? i.value : ''; }          // поля «Настоящая» у игрока нет
  function owner(box) { return box.closest('.la-row, form'); }
  function named(box) { var i = owner(box).querySelector('.la-name, input[name="name"]'); return i ? i.value.trim() : ''; }
  function unid(box) {
    if (box.dataset.unid) return true;
    return Array.prototype.some.call(owner(box).querySelectorAll('input[name$="unid"], input[name$="unid_name"], input[name="shown"]'), function (i) {
      return i.type === 'checkbox' ? i.checked : i.value.trim();
    });
  }
  function paintField(box) {
    var v = val(box, 'img'), t = val(box, 'true_img'), u = t && unid(box);
    box.querySelector('.ipf-t').innerHTML = art(v || (u ? t : ''), 'u-plus');
    box.querySelector('.ipf-t').classList.toggle('has', !!(v || u));
    box.querySelector('.ipf-w').textContent = box.dataset.lock ? 'Поставил Мастер' : box.closest('.la-row') ? 'Картинка' : v || u ? 'Изменить' : 'Выбрать';
    box.querySelector('.ipf-b').disabled = !!box.dataset.lock;
  }
  window.ItemPic = {
    paint: function (root) { (root || document).querySelectorAll('[data-ipf]').forEach(paintField); },
    // окно «Предмет»: d — данные вещи, admin — это Мастер
    sync: function (form, d, admin) {
      var box = form.querySelector('[data-ipf]');
      if (!box) return;
      field(box, 'img').value = d.img || '';
      if (field(box, 'true_img')) field(box, 'true_img').value = d.true_img || '';
      box.dataset.unid = admin && d.unid ? '1' : ''; box.dataset.lock = d.img_gm && !admin ? '1' : '';
      paintField(box);
    }
  };

  document.addEventListener('click', function (e) {
    var t = e.target; if (!t.closest) return;
    var b = t.closest('[data-ip]');
    if (b) {
      var ctx = JSON.parse(b.dataset.ip);
      if (ctx.f) enlarge(ctx); else if (ctx.e) open(ctx);
      return;
    }
    var m = t.closest('[data-ip-menu]');              // «Картинка» в меню вещи: сразу окно выбора
    if (m) {
      b = m.closest('li').querySelector('[data-ip]'); m.closest('details').open = false;
      if (b) open(JSON.parse(b.dataset.ip));
      return;
    }
    var f = t.closest('[data-ipf] .ipf-b');
    if (f) {
      var box = f.closest('[data-ipf]');
      open({form: box, n: named(box), img: val(box, 'img'), t: val(box, 'true_img'), u: !!field(box, 'true_img') && unid(box), e: 1});
    }
  });
  // неопознанной вещь стала или перестала быть уже после выбора — значок поля показывает нужное
  document.addEventListener('change', function (e) {
    if (!e.target.closest || !/unid$|unid_name$|^shown$/.test(e.target.name || '')) return;
    var o = e.target.closest('.la-row, form'), box = o && o.querySelector('[data-ipf]');
    if (box) paintField(box);
  });
})();
