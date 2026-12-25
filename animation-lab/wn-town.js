/* Лаборатория, «Что нового»: карта города на телевизоре (25.12.2026). Город строят и рисуют файлы сайта — static/townmap/*.js, — камеру и смену картинок
   ведёт static/townmap/tv.js, разметка экрана — как в templates/_tv_body.html. Файлы города грузятся при первом нажатии: на саму вкладку они не влияют. */
(function () {
  'use strict';
  var host = document.querySelector('#wn-town');
  var DIR = '../static/', FILES = ['mapfonts.js', 'townmap/town.js', 'townmap/gen.js', 'townmap/draw.js', 'townmap/trouble.js', 'townmap/wards.js', 'townmap/walk.js', 'townmap/tv.js'];
  var W = 1920, ready = null, town = null, pics = {}, box = null, bye = null, from = null, timers = [], run = 0, lastY = 0;
  function script(src) { return new Promise(function (ok, no) { var s = document.createElement('script'); s.src = DIR + src; s.onload = ok; s.onerror = no; document.head.appendChild(s); }); }
  function load() {
    if (!ready) { var l = document.createElement('link'); l.rel = 'stylesheet'; l.href = DIR + 'fonts/all.css'; document.head.appendChild(l); }        // названия на карте — шрифтом карты, какой бы ни был у вкладки
    return ready || (ready = FILES.reduce(function (p, f) { return p.then(function () { return f === 'mapfonts.js' && window.MapFonts || f === 'townmap/tv.js' && window.TownTV ? 0 : script(f); }); }, Promise.resolve()).then(function () {
      town = TOWN.make({size: 'town', seed: 77, water: 'river', wall: 1}); town.title = 'Белоград';
    }));
  }
  function url(cv) { return new Promise(function (ok) { cv.toBlob(function (b) { ok(URL.createObjectURL(b)); }, 'image/webp', .9); }); }
  function pic(look, ev) {                               // та же картинка, что рисует браузер Мастера
    var k = look + (ev ? JSON.stringify(ev) : ''); return pics[k] || (pics[k] = TOWNS.picture(town, 'color', W, look, ev).then(url));
  }
  function close(rect, look) { var k = 'near' + look + rect.join(); return pics[k] || (pics[k] = TOWNS.closeup(town, 'color', rect, W, look).then(url)); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function f1(v) { return v.toFixed(1); }

  /* экран «Карта» телевизора: s — {src, cap: [название, где], walk: {pts, text}, focus: {x, y, z, d, title, sub, icon, pic, rect}} */
  function screen(s) {
    if (!box) return; var H = W * town.H / town.W, h = '<div class="tv-map"><div class="tv-map-box" data-map="lab-town"' + (s.focus ? " data-focus='" + JSON.stringify({x: s.focus.x, y: s.focus.y, z: s.focus.z}) + "'" : '') + ' style="--ar: ' + W + ' / ' + H + '; --pz-z: 1"><img src="' + s.src + '" alt="">';
    if (s.focus) { var r = s.focus.rect; h += '<img class="tvm-close" src="' + s.focus.pic + '" alt="" style="left:' + r[0] * 100 + '%;top:' + r[1] * 100 + '%;width:' + (r[2] - r[0]) * 100 + '%;height:' + (r[3] - r[1]) * 100 + '%">'; }
    if (s.walk) {
      var p = s.walk.pts, line = p.map(function (q) { return f1(q[0] * W) + ',' + f1(q[1] * H); }).join(' '), z = p[p.length - 1];
      h += '<svg class="tw-line" viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="none" aria-hidden="true"><polyline class="tw-l2" pathLength="1" points="' + line + '"/><polyline class="tw-l1" pathLength="1" points="' + line + '"/></svg>' +
        '<span class="tw-dot" style="left:' + p[0][0] * 100 + '%;top:' + p[0][1] * 100 + '%"></span><span class="tw-flag" style="left:' + z[0] * 100 + '%;top:' + z[1] * 100 + '%"><b>' + esc(s.walk.text) + '</b></span>';
    }
    if (s.focus) h += '<svg class="tvm-mark" viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="none" aria-hidden="true"><path d="' + s.focus.d + '"/></svg><span class="tvm-spot" style="left:' + s.focus.x * 100 + '%;top:' + s.focus.y * 100 + '%">' +
      '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><use href="' + DIR + 'icons.svg#' + s.focus.icon + '"/></svg><b>' + esc(s.focus.title) + '</b><small>' + esc(s.focus.sub) + '</small></span>';
    h += '</div>' + (s.cap ? '<div class="tv-map-cap is-ev"><b>' + esc(s.cap[0]) + '</b>' + (s.cap[1] ? '<span>' + esc(s.cap[1]) + '</span>' : '') + '</div>' : '') + '</div>';
    box.innerHTML = h; TownTV.mount();
  }
  function house(kind) {                                 // дом с вывеской: что и откуда показать крупно
    var b = town.b.filter(function (q) { return q.k === kind; })[0] || town.b[0], P = TOWN.parts(b), c = TOWN.center(b.p), B = TOWN.box(b.p), z = town.W / Math.max(260, (B[2] - B[0]) * 5, (B[3] - B[1]) * 9), k = .62 / z, H = W * town.H / town.W;
    var x = c[0] / town.W, y = c[1] / town.H, r = [Math.max(0, x - k), Math.max(0, y - k), Math.min(1, x + k), Math.min(1, y + k)];
    return {b: b, x: x, y: y, z: z, rect: r, d: P.map(function (p) { return 'M' + p.map(function (q) { return f1(q[0] / town.W * W) + ' ' + f1(q[1] / town.H * H); }).join('L') + 'Z'; }).join('')};
  }
  function fly(kind, title, sub, icon) { var q = house(kind); return close(q.rect, 'day').then(function (p) { q.pic = p; q.title = title; q.sub = sub; q.icon = icon; return q; }); }
  function way() {
    var a = house('inn').b, t = TOWN.center(a.p), far = town.b.filter(function (q) { return q.k === 'temple' || q.k === 'smith' || q.k === 'tavern'; }).sort(function (m, n) { var d = function (q) { var c = TOWN.center(q.p); return Math.hypot(c[0] - t[0], c[1] - t[1]); }; return d(n) - d(m); })[0];
    var r = TOWNWAY.find(town, a, far), m = TOWNWAY.mins(r.ft), w = m % 10 === 1 && m % 100 !== 11 ? 'минута' : m % 10 > 1 && m % 10 < 5 && (m % 100 < 12 || m % 100 > 14) ? 'минуты' : 'минут';
    return {pts: r.p.map(function (q) { return [q[0] / town.W, q[1] / town.H]; }), text: m + ' ' + w};
  }
  /* показы: список [сколько мс держать, готовый экран] */
  function event(k, v, look, where) {
    var ev = {k: k, v: v, d: 0, s: 4};
    return Promise.all([pic(look), pic(look, ev)]).then(function (p) { return [[2400, {src: p[0]}], [0, {src: p[1], cap: [TOWNE.KINDS[k].t, where]}]]; });
  }
  var SHOWS = {
    light: function () { return Promise.all([pic('day'), pic('dusk'), pic('night')]).then(function (p) { return [[3200, {src: p[0]}], [4200, {src: p[1]}], [0, {src: p[2]}]]; }); },
    fire: function () { return event('fire', 2, 'night', ''); }, siege: function () { return event('siege', 3, 'day', ''); },
    flood: function () { return event('flood', 2, 'day', ''); }, fair: function () { return event('fair', 3, 'dusk', ''); },
    fly: function () { return Promise.all([pic('day'), fly('tavern', 'Кривая кружка', 'Таверна', 'u-food'), fly('smith', 'Старый горн', 'Кузница', 'u-flame')]).then(function (p) { return [[1600, {src: p[0]}], [7000, {src: p[0], focus: p[1]}], [7500, {src: p[0], focus: p[2]}], [0, {src: p[0]}]]; }); },
    walk: function () { return pic('day').then(function (p) { return [[1400, {src: p}], [0, {src: p, walk: way()}]]; }); }
  };
  /* экран поверх вкладки: им пользуется и карта мира (wn-world.js) */
  function say(t) { if (box) box.innerHTML = '<p class="wn-map-wait" role="status">' + esc(t) + '</p>'; }
  function stop() {
    run++; timers.splice(0).forEach(clearTimeout); if (!box) return; box.remove(); box = null; bye.remove(); bye = null; if (window.TownTV) TownTV.mount(); if (window.WorldLive) WorldLive.mount();
    var el = document.documentElement; el.style.overflow = ''; el.style.fontSize = ''; scrollTo({top: lastY, behavior: 'instant'}); if (from) { from.focus({preventScroll: true}); from = null; }
  }
  function open(btn, wait) {
    stop(); from = btn; lastY = scrollY; var me = ++run, el = document.documentElement;
    box = document.createElement('div'); box.className = 'wn-map'; document.body.appendChild(box); say(wait);
    bye = document.createElement('button'); bye.type = 'button'; bye.className = 'btn wn-dt-x'; bye.textContent = 'Закрыть'; bye.onclick = stop; document.body.appendChild(bye); bye.focus({preventScroll: true});
    el.style.overflow = 'hidden'; el.style.fontSize = 'clamp(13px, min(1.2vw, 2.15vh), 46px)';          // буквы — как на телевизоре: static/tv.css
    return {on: function () { return me === run; }, show: function (html) { box.innerHTML = html; }, say: say};
  }
  window.WnMap = {open: open};
  function play(name, btn) {
    var go = open(btn, 'Рисую город…');
    load().then(function () { return SHOWS[name](); }).then(function (list) {
      if (!go.on()) return; var ms = 0; list.forEach(function (x) { timers.push(setTimeout(function () { screen(x[1]); }, ms)); ms += x[0]; });
    }).catch(function () { if (go.on()) say('Город не загрузился. Обновите страницу и нажмите ещё раз.'); });
  }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && box) stop(); });
  if (host) host.addEventListener('click', function (e) { var b = e.target.closest('button[data-town]'); if (b) play(b.dataset.town, b); });
})();
