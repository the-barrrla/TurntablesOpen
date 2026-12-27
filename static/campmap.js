/* Карта кампании (templates/campaign_map.html): масштаб и сдвиг (колесо, перетаскивание, два пальца), места с карточкой
   статьи вики, фишка отряда и пунктир пути с датами календаря. У Мастера — режимы «+ Место» и «Отряд сюда»,
   перетаскивание мест, отмена шага. Игроки видят изменения сами: данные обновляются раз в несколько секунд.
   Масштаб и сдвиг — общий static/panzoom.js (подключается перед этим файлом). Маршрут и день пути — static/journey.js:
   он берёт отсюда window.CampMap и отвечает window.CMJourney (tap, draw, undo). */
(function () {
  'use strict';
  var wrap = document.querySelector('[data-cm]'); if (!wrap) return;
  var ADMIN = wrap.dataset.admin === '1', CSRF = wrap.dataset.csrf, URLS = JSON.parse(wrap.dataset.urls);
  var data = JSON.parse(wrap.querySelector('[data-cm-json]').textContent);
  var stage = wrap.querySelector('.cm-stage'), world = wrap.querySelector('.cm-world'), pins = wrap.querySelector('.cm-pins');
  var trail = wrap.querySelector('.cm-trail'), glow = wrap.querySelector('.cm-trail-glow');
  var W = data.w, H = data.h, src = data.src, mode = 'view', pop = null, first = true, ruler = null, marks = null;   // ruler — линейка масштаба Мастера: {a, b}; marks — метки игроков
  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('fx-reduced'); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function ic(name) {
    var u = document.querySelector('svg use[href*="icons.svg"]'), base = u ? u.getAttribute('href').split('#')[0] : '/static/icons.svg';
    return '<svg class="ic" aria-hidden="true"><use href="' + base + '#' + name + '"></use></svg>';
  }
  function post(url, fields) {
    var fd = new FormData(); fd.set('csrf_token', CSRF);
    Object.keys(fields).forEach(function (k) { if (fields[k] != null) fd.set(k, fields[k]); });
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json(); }).then(function (j) {
        if (!j.ok) { if (window.Toast) Toast.error(j.error || 'Не получилось.'); return; }
        if (j.data) { data = j.data; render(); }
        return j;
      });
  }

  function herePos() {                    // отряд в пути: где он сейчас. Мастеру — на самом деле, игрокам — сколько прошли за день
    var j = data.journey, r = data.road;
    return j && j.status === 'road' ? {x: j.at[0], y: j.at[1], way: j.trail} : r ? {x: r.x, y: r.y, way: r.trail} : null;
  }
  function party() { return herePos() || data.path[data.path.length - 1] || null; }

  /* ---------- масштаб и сдвиг — общий код static/panzoom.js ---------- */
  var moves = [];                         // кому сообщать о сдвиге и масштабе (шторка сравнения, static/maplinks.js)
  var pz = PanZoom(stage, world, {w: W, h: H, ignore: '.cm-zoom, .cm-tools, .cm-pop, .cm-pin, .cm-hint, .mp-pin, .cm-reg, .cm-curtain, .tw-way, .ml-panel, .ml-h, .dip-ring',
    canDrag: function () { return !grabs.some(function (f) { return f(); }); },     // палец занят инструментом (туман, рамка обрывка): рисует один, двигают два
    onApply: function () { if (pop) place(pop.el, pop.p); moves.forEach(function (f) { f(); }); }, onTap: function (e) { tap(e); },
    onPast: function (f, cx, cy, held) { pasts.forEach(function (q) { q(f, cx, cy, held); }); }});
  var thin = PanZoom.thin(world, '.cm-pin.k-house', '.cm-pin-t', '.cm-pin-ic'); moves.push(function () { thin(); });      // вывески города не ложатся друг на друга
  var pasts = [];                         // кому сообщать, что масштаб тянут за предел: вход в место и выход из него (static/mapdive.js, mapup.js)
  var grabs = [], draws = [];              // draws — кому перерисоваться вместе с картой (static/townmap/life.js)
  function flyTo(x, y, nz) { pz.flyTo(x * W, y * H, nz); }
  wrap.addEventListener('click', function (e) {
    var b = e.target.closest('[data-cm-zoom]'); if (!b) return;
    var k = b.dataset.cmZoom;
    if (k === 'in') pz.zoomAt(1.4, null, null, true); else if (k === 'out') pz.zoomAt(1 / 1.4, null, null, true);
    else if (k === 'fit') pz.fit(true);
    else if (k === 'party') { var l = party(); if (l) flyTo(l.x, l.y); else if (window.Toast) Toast.info('Путь отряда ещё не отмечен.'); }
  });

  function frac(e) {
    var r = world.getBoundingClientRect();
    return {x: Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)), y: Math.max(0, Math.min(1, (e.clientY - r.top) / r.height))};
  }

  /* ---------- нажатие на карту ---------- */
  function tap(e) {
    closePop();
    if (ruler) { rulerTap(frac(e)); return; }
    if (marks && marks.tap(frac(e))) return;
    if (window.CMLife && CMLife.tap(frac(e))) return;                    // город: выбираем, откуда и куда идти (static/townmap/life.js)
    if (ADMIN && mode === 'view' && window.CMTown && CMTown.tap(frac(e))) return;      // город: нажали на дом (static/townmap/live.js)
    if (!ADMIN || mode === 'view') return;
    var p = frac(e);
    if (mode === 'place') openPlace(null, p);
    else if (mode === 'step') openStep(p);
    else if (mode === 'route' && window.CMJourney) CMJourney.tap(p);
    else if (mode === 'land' && window.CMLands) CMLands.tap(p);
    else if (mode === 'label' && window.CMLabels) CMLabels.tap(p);
  }

  /* ---------- метки, путь, фишка отряда ---------- */
  function render() {
    if (data.src !== src) {                                              // карту перерисовали: новая картинка встаёт, когда загрузится
      var next = new Image(), s = src = data.src;
      next.onload = function () { if (s === src) swap(s); }; next.src = s;
    }
    var pill = wrap.querySelector('.world-clock'), wc = data.clock;
    if (pill && wc) { pill.className = 'world-clock sky-' + wc.sky; pill.children[0].textContent = wc.icon; pill.children[1].textContent = wc.date; pill.children[2].textContent = wc.time; }
    pins.innerHTML = '';
    data.places.forEach(function (p) {
      var el = document.createElement('button'); el.type = 'button';
      el.className = 'cm-pin k-' + p.kind + (p.hidden ? ' hidden-p' : '') + (p.drawn ? ' drawn' : '') + (p.open && !p.open.on ? ' shut' : '');      // нарисовано на самой карте: остаётся только зона нажатия
      el.style.left = (p.x * 100) + '%'; el.style.top = (p.y * 100) + '%';
      el.innerHTML = '<span class="cm-pin-ic">' + ic(p.icon) + '</span><span class="cm-pin-t">' + esc(p.title) + '</span>' + (p.own ? '<img class="cm-own" src="' + esc(p.own.crest) + '" alt="" draggable="false">' : '');
      el.setAttribute('aria-label', p.title + ' — ' + p.kind_name);
      el._p = p; pins.appendChild(el);
    });
    thin(true);
    var here = herePos(), path = here ? data.path.concat([here]) : data.path;
    path.forEach(function (s, i) {
      if (i === path.length - 1) return;
      var d = document.createElement('span'); d.className = 'cm-step'; d.style.left = (s.x * 100) + '%'; d.style.top = (s.y * 100) + '%';
      d.setAttribute('data-tip', (s.label || 'Шаг ' + (i + 1)) + (s.when ? '|' + s.when : '')); pins.appendChild(d);
    });
    var pts2 = path.reduce(function (l, s, i) { return l.concat(i ? s.way || [] : [], [[s.x, s.y]]); }, []).map(function (q) { return (q[0] * W).toFixed(1) + ',' + (q[1] * H).toFixed(1); }).join(' ');
    trail.setAttribute('points', pts2); glow.setAttribute('points', pts2);
    var last = path[path.length - 1];
    if (last) {
      var t = document.createElement('span'); t.className = 'cm-party'; t.style.left = (last.x * 100) + '%'; t.style.top = (last.y * 100) + '%';
      t.innerHTML = '<span class="cm-party-ring"></span><span class="cm-party-ic">' + ic('u-shield') + '</span>';
      t.setAttribute('data-tip', 'Отряд здесь' + (last.label ? ' — ' + last.label : '') + (last.when ? '|' + last.when : ''));
      pins.appendChild(t);
    }
    if (first && !reduced() && path.length > 1) {          // путь прорисовывается при открытии карты
      var len = trail.getTotalLength ? trail.getTotalLength() : 0;
      if (len) [trail, glow].forEach(function (l) { l.animate([{strokeDashoffset: len, strokeDasharray: len + ' ' + len}, {strokeDashoffset: 0, strokeDasharray: len + ' ' + len}], {duration: 1600, easing: 'cubic-bezier(.4, 0, .2, 1)'}); });
    }
    first = false;
    if (!window.CMLife || !CMLife.busy()) way(data.walk);
    side();
    if (window.CMJourney) CMJourney.draw();
    if (window.CMFog) CMFog.draw();
    if (window.CMLands) CMLands.draw();
    draws.forEach(function (f) { f(); });
    if (!window.CMLabels) letters(data.labels.rows);                    // у Мастера надписи рисует их редактор (static/maplabels-edit.js)
  }
  var lab = '';
  function letters(rows) {                                               // надписи поверх карты (static/maplabels.js)
    var key = JSON.stringify(rows); if (key === lab || !window.MapLabels) return; lab = key;
    var el = world.querySelector('.cm-labels'); MapFonts.add(data.labels.fonts); MapLabels.show(el, rows, W, H);
    el.setAttribute('aria-label', 'Надписи на карте: ' + rows.map(function (l) { return l.t; }).join(', ')); el.style.display = rows.length ? '' : 'none';
  }
  /* путь по городу (static/townmap/walk.js): линия от порога до порога и флажок со временем. Мастер водит её сам, игроки видят, когда он показал */
  var line = null, lineKey = '';
  function way(v) {
    var key = v ? JSON.stringify(v) : ''; if (key === lineKey) return; lineKey = key;
    if (line) { line.forEach(function (el) { el.remove(); }); line = null; }
    if (!v) return;
    var ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg'), end = v.pts[v.pts.length - 1], a = v.pts[0], pts = v.pts.map(function (q) { return (q[0] * W).toFixed(1) + ',' + (q[1] * H).toFixed(1); }).join(' ');
    svg.setAttribute('class', 'cm-svg tw-line'); svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); svg.setAttribute('aria-hidden', 'true');
    svg.innerHTML = '<polyline class="tw-l2" pathLength="1" points="' + pts + '"/><polyline class="tw-l1" pathLength="1" points="' + pts + '"/>'; pins.before(svg);
    var dot = document.createElement('span'), flag = document.createElement('span'); dot.className = 'tw-dot'; flag.className = 'tw-flag';
    dot.style.cssText = 'left:' + a[0] * 100 + '%;top:' + a[1] * 100 + '%'; flag.style.cssText = 'left:' + end[0] * 100 + '%;top:' + end[1] * 100 + '%';
    flag.innerHTML = '<b>' + esc(v.text) + '</b>'; flag.setAttribute('role', 'img'); flag.setAttribute('aria-label', 'Путь: ' + v.a + ' → ' + v.b + ', ' + v.text); world.append(dot, flag); line = [svg, dot, flag];
  }
  function swap(s) {                                                     // новая картинка проявляется поверх прежней: открылся кусок карты, сменилось время года
    var im = wrap.querySelector('.cm-img'), old = im.cloneNode();
    im.src = s;
    if (reduced() || !old.animate) return;
    old.className += ' old'; im.after(old);
    old.animate([{opacity: 1}, {opacity: 0}], {duration: 900, easing: 'ease-in-out'}).onfinish = function () { old.remove(); };
  }
  function side() {
    var last = data.path[data.path.length - 1], where = wrap.querySelector('[data-cm-where]');
    var near = last ? nearest(last) : null, road = data.road, goal = (data.journey && data.journey.goal) || (road && road.goal);
    where.innerHTML = road || (data.journey && data.journey.status === 'road') ? '<b>' + esc((last && last.label) || 'В пути') + (goal ? ' → ' + esc(goal) : '') + '</b><small>В пути, день ' + (road || data.journey).day + '</small>' : last ? '<b>' + esc(last.label || (near ? 'у места «' + near.title + '»' : 'на карте')) + '</b>' + (last.when ? '<small>' + esc(last.when) + '</small>' : '')
      : '<span class="muted">' + (ADMIN ? 'Включите «Отряд сюда» и нажмите на карту: там появится фишка отряда и его путь.' : 'Мастер ещё не отметил, где отряд.') + '</span>';
    var q = (wrap.querySelector('[data-cm-q]').value || '').trim().toLowerCase(), ul = wrap.querySelector('[data-cm-plist]');
    var list = data.places.filter(function (p) { return !q || (p.title + ' ' + p.note + ' ' + p.article + ' ' + (p.people || []).map(function (q) { return q.name + ' ' + q.who; }).join(' ')).toLowerCase().indexOf(q) >= 0; });
    wrap.querySelector('[data-cm-pn]').textContent = data.places.length;
    ul.innerHTML = list.map(function (p) {
      return '<li><button type="button" class="cm-li k-' + p.kind + '" data-cm-go="' + p.id + '"><span class="cm-li-ic">' + ic(p.icon) + '</span><span><b>' + esc(p.title) + '</b><small>' +
        esc(p.kind_name) + (p.hidden ? ' · скрыто' : '') + (p.href ? ' · есть статья' : '') + '</small></span></button></li>';
    }).join('') || '<li class="muted small">' + (data.places.length ? 'Ничего не нашлось.' : ADMIN ? 'Включите «Место» и нажмите на карту.' : 'Мест пока нет.') + '</li>';
    var ol = wrap.querySelector('[data-cm-trail]');
    ol.innerHTML = data.path.slice().reverse().map(function (s, i) {
      return '<li' + (i === 0 ? ' class="now"' : '') + '><button type="button" data-cm-fly="' + s.x + ',' + s.y + '"><b>' + esc(s.label || (i === 0 ? 'Отряд сейчас здесь' : 'Шаг ' + (data.path.length - i))) + '</b>' +
        (s.when ? '<small>' + esc(s.when) + '</small>' : '') + '</button></li>';
    }).join('') || '<li class="muted small">Путь ещё не отмечен.</li>';
  }
  function nearest(s) {
    var best = null, bd = .04;
    data.places.forEach(function (p) { var d = Math.hypot(p.x - s.x, (p.y - s.y) * H / W); if (d < bd) { bd = d; best = p; } });
    return best;
  }
  wrap.addEventListener('input', function (e) { if (e.target.matches('[data-cm-q]')) side(); });
  wrap.addEventListener('click', function (e) {
    var g = e.target.closest('[data-cm-go]');
    if (g) { var p = data.places.filter(function (x) { return x.id === +g.dataset.cmGo; })[0]; if (p) { flyTo(p.x, p.y); setTimeout(function () { openPop(p); }, 380); } return; }
    var f = e.target.closest('[data-cm-fly]');
    if (f) { var xy = f.dataset.cmFly.split(','); flyTo(+xy[0], +xy[1]); }
  });

  /* ---------- карточка места ----------
     Карточка всегда целиком внутри окна карты: над меткой, под ней, справа или слева — где помещается. Выше окна
     карты она не бывает (campmap.css), длинный текст прокручивается внутри, заголовок и кнопки остаются на виду. */
  function pinOf(p) {
    for (var i = 0; i < pins.children.length; i++) { var c = pins.children[i]; if (c._p && c._p.id === p.id) return c; }
    return null;
  }
  function place(el, p) {
    var M = 8, sw = stage.clientWidth, sh = stage.clientHeight, w = el.offsetWidth, h = el.offsetHeight;
    var x = pz.tx + p.x * W * pz.z, y = pz.ty + p.y * H * pz.z;          // остриё метки на экране
    var pin = pinOf(p), ph = pin ? pin.offsetHeight : 56;                // метка не масштабируется: на экране она размером с offset
    var half = Math.max(pin ? pin.offsetWidth / 2 : 0, 24);              // повёрнутая капля шире своей рамки
    function cl(v, a, b) { return Math.max(a, Math.min(b, v)); }
    var left = cl(x - w / 2, M, sw - w - M), top;
    if (y - ph - 8 - h >= M) top = y - ph - 8 - h;                       // над меткой с подписью
    else if (y + 16 + h <= sh - M) top = y + 16;                         // под остриём
    else {                                                               // сбоку, напротив метки
      top = cl(y - ph / 2 - h / 2, M, sh - h - M);
      if (x + half + 8 + w <= sw - M) left = x + half + 8;
      else if (x - half - 8 - w >= M) left = x - half - 8 - w;
    }
    el.style.left = left + 'px'; el.style.top = top + 'px';
    more(el);
  }
  function more(el) {                                                    // текст не уместился — низ тает, пока его не долистали
    var b = el.querySelector('.cm-pop-b'); if (b) b.classList.toggle('more', b.scrollTop + b.clientHeight < b.scrollHeight - 2);
  }
  function who(q) {                                                       // жилец дома: Мастеру — глазок «игроки знают» и карточка НПС
    return '<li><span><b>' + esc(q.name) + '</b><small>' + esc(q.who) + '</small></span>' + (!ADMIN ? '' :
      '<button type="button" class="icon-btn" data-folk-npc="' + q.id + '"' + (q.npc ? ' data-href="' + esc(q.npc) + '"' : '') + ' aria-label="' + (q.npc ? 'Открыть карточку НПС' : 'Завести карточку НПС') + '" data-tip="' + (q.npc ? 'Карточка НПС' : 'Завести НПС') + '">' + ic(q.npc ? 'u-user' : 'u-plus') + '</button>' +
      '<button type="button" class="icon-btn" data-folk-eye="' + q.id + '" aria-pressed="' + !q.hidden + '" aria-label="Игроки знают" data-tip="' + (q.hidden ? 'Знаете только вы' : 'Игроки знают') + '">' + ic(q.hidden ? 'u-eye-off' : 'u-eye') + '</button>') + '</li>';
  }
  stage.addEventListener('click', function (e) {
    var b = e.target.closest('[data-folk-eye], [data-folk-npc]'); if (!b || !data.town) return;
    if (b.dataset.href) { location.href = b.dataset.href; return; }
    var eye = b.dataset.folkEye;
    post(data.town.house, eye ? {act: 'show', id: eye, on: b.getAttribute('aria-pressed') === 'true' ? 0 : 1} : {act: 'npc', id: b.dataset.folkNpc}).then(function (j) {
      if (j && j.card) openPop(j.card); if (j && j.url && window.Toast) Toast.ok('Карточка НПС готова. Игроки её пока не видят.');
    });
  });
  function seen(p) { var f = data.town && data.town.focus; return !!f && (p.spot ? f.spot === p.spot : f.id === p.id); }      // этот дом сейчас крупно на телевизоре (turntables/town_focus.py)
  function openPop(p) {
    closePop();
    var folk = p.people || [];
    var el = document.createElement('div'); el.className = 'cm-pop k-' + p.kind;
    el.innerHTML = '<div class="cm-pop-h"><span class="cm-pop-ic">' + ic(p.icon) + '</span><div><b>' + esc(p.title) + '</b><small>' + (p.title === p.kind_name ? (p.hidden ? 'Скрыто от игроков' : '') : esc(p.kind_name) + (p.hidden ? ' · скрыто от игроков' : '')) + '</small></div>' +
      '<button type="button" class="cm-pop-x" aria-label="Закрыть">×</button></div>' +
      (p.open ? '<p class="tw-open' + (p.open.on ? '' : ' no') + '">' + esc(p.open.text) + '</p>' : '') +      // город: часы работы дома (turntables/town_look.py)
      (p.own ? '<a class="cm-own-l"' + (p.own.url ? ' href="' + esc(p.own.url) + '"' : '') + '><img src="' + esc(p.own.crest) + '" alt=""><span>' + (p.own.seat ? 'Штаб: ' : p.country ? 'Фракция: ' : 'Хозяин: ') + esc(p.own.name) + (p.own.quiet ? '<small>Отряд эту фракцию не знает</small>' : '') + '</span></a>' : '') +
      (p.ties && p.ties.length ? '<ul class="cm-ties">' + p.ties.map(function (t) { return '<li class="' + t.kind + '"><b>' + esc(t.word) + '</b><img src="' + esc(t.crest) + '" alt="">' + esc(t.name) + '</li>'; }).join('') + '</ul>' : '') +      // страна: с кем союз и вражда (turntables/faction_realms.py)
      (p.note || p.excerpt || p.secret || folk.length ? '<div class="cm-pop-b">' + (p.note ? '<p class="cm-pop-note">' + esc(p.note) + '</p>' : '') +
        (p.excerpt ? '<p class="cm-pop-ex">' + esc(p.excerpt) + '</p>' : '') + (p.secret ? '<p class="cm-pop-secret"><b>Тайна.</b> ' + esc(p.secret) + '</p>' : '') +
        (folk.length ? '<ul class="cm-folk">' + folk.map(who).join('') + '</ul>' : '') + '</div>' : '') +
      '<div class="cm-pop-f">' + (p.dive ? '<button type="button" class="btn btn-small" data-dip-in="' + p.id + '">' + ic('u-door') + ' Войти</button>' : '') + (p.goto ? '<a class="btn btn-small" href="' + esc(p.goto.url) + '">' + ic(p.goto.icon) + ' ' + ({map: 'Открыть карту', field: 'Открыть поле', shop: 'Открыть лавку'})[p.goto.to.split(':')[0]] + '</a>' : '') +
      (p.found ? '<a class="btn btn-small btn-ghost" href="' + esc(p.found) + '">' + ic('u-home') + ' Нарисовать город</a>' : '') + (p.href ? '<a class="btn btn-small" href="' + esc(p.href) + '">' + ic('u-book') + ' Открыть статью</a>' : '') +
      (ADMIN && data.town ? '<button type="button" class="btn btn-ghost btn-small" data-tw-to>' + ic('u-footprints') + ' Как пройти</button>' + (data.town.fly && !p.land ? '<button type="button" class="btn btn-ghost btn-small" data-tw-tv>' + ic('u-tv') + (seen(p) ? ' Вся карта' : ' На ТВ') + '</button>' : '') : '') +
      (ADMIN && p.spot && data.town ? '<a class="btn btn-ghost btn-small" href="' + esc(data.town.inside) + p.spot + '">' + ic('u-door') + ' Изнутри</a><a class="btn btn-ghost btn-small" href="' + esc(data.town.edit) + '?house=' + p.spot + '">' + ic('u-edit') + ' Изменить</a>' : ADMIN && !p.country ? '<button type="button" class="btn btn-ghost btn-small" data-cm-edit>' + ic('u-edit') + ' Изменить</button>' : '') + '</div>';
    if (window.CMTalk) CMTalk.pop(el, p);                                 // город: слухи жильцов и связи с другими домами (static/townmap/talk.js)
    stage.appendChild(el); pop = {el: el, p: p}; place(el, p);
    el.querySelector('.cm-pop-x').onclick = closePop;
    el.addEventListener('wheel', function (e) {                          // колесо над длинным текстом листает его, а не масштаб карты
      var b = el.querySelector('.cm-pop-b'); if (b && b.scrollHeight > b.clientHeight + 1) e.stopPropagation();
    });
    var body = el.querySelector('.cm-pop-b'); if (body) body.addEventListener('scroll', function () { more(el); }, {passive: true});
    var tv = el.querySelector('[data-tw-tv]'); if (tv) tv.onclick = function () { tv.disabled = true; CMTown.tv(seen(p) ? null : p).then(function (j) { if (pop && pop.el === el) openPop(p); if (j && window.Toast) Toast.ok(seen(p) ? 'Телевизор летит к дому.' : 'На телевизоре снова вся карта.'); }); };
    var to = el.querySelector('[data-tw-to]'); if (to) to.onclick = function () { closePop(); CMLife.walk(p); };
    var ed = el.querySelector('[data-cm-edit]'); if (ed) ed.onclick = function () { closePop(); if (p.land) CMLands.edit(p.land); else openPlace(p); };
  }
  function closePop() { if (pop) { pop.el.remove(); pop = null; if (window.CMTalk) CMTalk.pop(null); } }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && pop) closePop(); });

  /* ---------- нажатие и перетаскивание меток ---------- */
  var pdrag = null;
  pins.addEventListener('pointerdown', function (e) {
    var el = e.target.closest('.cm-pin'); if (!el || (e.pointerType === 'mouse' && e.button !== 0)) return;
    e.stopPropagation();
    pdrag = {el: el, x: e.clientX, y: e.clientY, moved: false}; el.setPointerCapture(e.pointerId);
  });
  pins.addEventListener('pointermove', function (e) {
    if (!pdrag || !ADMIN || pdrag.el._p.spot || pdrag.el._p.land) return;                    // дом стоит на своём месте: его двигают в редакторе города
    if (Math.abs(e.clientX - pdrag.x) + Math.abs(e.clientY - pdrag.y) > 6) pdrag.moved = true;
    if (pdrag.moved) { var f = frac(e); pdrag.el.style.left = f.x * 100 + '%'; pdrag.el.style.top = f.y * 100 + '%'; pdrag.el.classList.add('moving'); closePop(); }
  });
  pins.addEventListener('pointerup', function (e) {
    if (!pdrag) return;
    var d = pdrag; pdrag = null; d.el.classList.remove('moving');
    if (d.moved && ADMIN && !d.el._p.spot) { var f = frac(e); post(URLS.place, {action: 'move', id: d.el._p.id, x: f.x, y: f.y}); }
    else if (marks && marks.tap({x: d.el._p.x, y: d.el._p.y})) return;    // игрок подписывает само место
    else if (window.CMLife && CMLife.tap({x: d.el._p.x, y: d.el._p.y}, d.el._p)) return;
    else if (ruler) rulerTap({x: d.el._p.x, y: d.el._p.y});             // линейку можно протянуть и между двумя местами
    else if (ADMIN && mode === 'route' && window.CMJourney) CMJourney.tap({x: d.el._p.x, y: d.el._p.y});      // место на карте — точка маршрута
    else if (ADMIN && mode === 'land' && window.CMLands) CMLands.tap(frac(e));
    else openPop(d.el._p);
  });

  /* ---------- Мастер: режимы, окна, отмена ---------- */
  if (ADMIN) {
    var hint = wrap.querySelector('[data-cm-hint]'), seg = wrap.querySelector('.cm-mode');
    var HINT = {place: 'Нажмите на карту, чтобы поставить место. Метки можно перетаскивать.', step: 'Нажмите на карту, и фишка отряда переместится туда, продолжив путь.', route: 'Нажимайте на карту по порядку: через какие места идёт отряд. Нажатие на метку берёт её имя.',
                woe: 'Обведите область одним движением.', label: 'Нажмите туда, где нужна надпись. Готовую можно двигать и менять.'};
    seg.addEventListener('click', function (e) {
      var b = e.target.closest('[data-cm-mode]'); if (!b) return;
      if (ruler) { ruler = null; rDraw(); }
      mode = b.dataset.cmMode;
      seg.querySelectorAll('button').forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      stage.classList.toggle('picking', mode !== 'view');
      hint.hidden = mode === 'view'; hint.textContent = HINT[mode] || '';
      if (mode === 'route') pz.fit(true);                                // маршрут ставят по всей карте
      closePop(); if (window.CMFog) CMFog.draw(); if (window.CMLands) CMLands.trace(); if (window.CMLabels) CMLabels.mode(); if (window.CMWoes) CMWoes.mode();
    });
    setMode = function (k) { var b = seg.querySelector('[data-cm-mode="' + k + '"]'); if (b) b.click(); };
    wrap.querySelector('[data-cm-undo]').addEventListener('click', function () {
      if (mode === 'route' && window.CMJourney && CMJourney.undo()) return;
      if (mode === 'fog' && window.CMFog) return CMFog.undo();
      if (mode === 'land' && window.CMLands) return CMLands.undo();
      if (mode === 'label' && window.CMLabels) return CMLabels.undo();
      if (!data.path.length) { if (window.Toast) Toast.info('Отменять нечего.'); return; }
      post(URLS.path, {action: 'undo'});
    });
    // «Стереть путь отряда» (меню «⋯»): отправляется отсюда, как и отмена точки, — карта перерисовывается на месте
    var clr = wrap.querySelector('[data-cm-clear]');
    if (clr) clr.addEventListener('submit', function (e) {               // сюда доходит уже после «Стереть?» (base.html)
      e.preventDefault();
      var menu = clr.closest('details'); if (menu) menu.open = false;
      if (!data.path.length) { if (window.Toast) Toast.info('Стирать нечего: пути на этой карте нет.'); return; }
      post(URLS.path, {action: 'clear'}).then(function (j) { if (j && window.Toast) Toast.ok('Путь отряда стёрт.'); });
    });
    var dp = document.getElementById('cm-place'), fp = dp.querySelector('form'), cur = null;
    function openPlaceImpl(p, at) {
      cur = {p: p, at: at}; fp.reset();
      dp.querySelector('[data-cm-place-h]').textContent = p ? 'Место: ' + p.title : 'Новое место';
      dp.querySelector('[data-cm-del]').hidden = !p;
      if (p) {
        fp.title.value = p.title; fp.article.value = p.article || ''; fp.note.value = p.note || ''; fp.secret.value = p.secret || ''; fp.hidden.checked = p.hidden;
        if (fp.owner && p.own && !p.own.seat) fp.owner.value = p.own.id;
        var r = fp.querySelector('input[name=kind][value="' + p.kind + '"]'); if (r) r.checked = true;
      }
      if (fp.owner) fp.owner.dispatchEvent(new Event('change', {bubbles: true}));          // свой вид списка подхватит значение
      dp.showModal(); fp.title.focus();
    }
    openPlace = openPlaceImpl;
    fp.addEventListener('submit', function (e) {
      e.preventDefault();
      var f = {action: cur.p ? 'edit' : 'add', id: cur.p ? cur.p.id : null, x: cur.at ? cur.at.x : null, y: cur.at ? cur.at.y : null,
               title: fp.title.value, kind: (fp.querySelector('input[name=kind]:checked') || {}).value, article: fp.article.value, note: fp.note.value, secret: fp.secret.value,
               hidden: fp.hidden.checked ? '1' : null, owner: fp.owner ? fp.owner.value : null, tell: fp.tell && fp.tell.checked ? '1' : null};
      post(URLS.place, f).then(function (j) { if (j) dp.close(); if (j && j.note && window.Toast) Toast.info(j.note); });
    });
    dp.querySelector('[data-cm-del]').addEventListener('click', function () {
      if (!cur || !cur.p) return;
      (window.sure ? window.sure('Удалить место «' + cur.p.title + '»?') : Promise.resolve(confirm('Удалить?'))).then(function (ok) {
        if (ok) post(URLS.place, {action: 'delete', id: cur.p.id}).then(function () { dp.close(); });
      });
    });
    var ds = document.getElementById('cm-step'), fs = ds.querySelector('form'), stepAt = null;
    function openStepImpl(p) {
      stepAt = p; fs.reset();
      var n = nearest(p); if (n) fs.label.value = n.title;
      ds.showModal(); fs.label.focus(); fs.label.select();
      if (window.CMTravel) CMTravel.open(fs, p, URLS);           // расчёт перехода: мили, дни пути, прибытие (static/travel.js)
    }
    openStep = openStepImpl;
    fs.addEventListener('submit', function (e) {
      e.preventDefault();
      var extra = window.CMTravel ? CMTravel.fields(fs) : {}, fields = {x: stepAt.x, y: stepAt.y, label: fs.label.value};
      Object.keys(extra).forEach(function (k) { fields[k] = extra[k]; });
      post(URLS.path, fields).then(function (j) { if (j) { ds.close(); if (window.FX && FX.sig) FX.sig('steps'); if (window.Toast) Toast.ok('Отряд переместился.'); } });
    });

    /* ---------- линейка масштаба: два конца шкалы на карте и мили между ними (turntables/travel.py, mode=line) ----------
       Кнопка — в меню «⋯». Нажатия на карту ставят концы (нажатие на метку — точно в место), мышью линия тянется за
       указателем. После второго конца — окно «сколько миль»; приблизить карту и сдвинуть её можно как обычно. */
    var NS = 'http://www.w3.org/2000/svg', rsvg = document.createElementNS(NS, 'svg'), rlines = ['cm-ruler-glow', 'cm-ruler-line'].map(function (c) {
      var l = document.createElementNS(NS, 'line'); l.setAttribute('class', c); rsvg.appendChild(l); return l;
    });
    rsvg.setAttribute('class', 'cm-svg cm-ruler-svg'); rsvg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); rsvg.setAttribute('aria-hidden', 'true');
    world.appendChild(rsvg);
    var rEnds = [0, 1].map(function () { var s = document.createElement('span'); s.className = 'cm-ruler-end'; world.appendChild(s); return s; });
    var dr = document.getElementById('cm-ruler'), fr = dr.querySelector('form'), rAgain = false;
    var R1 = 'Линейка: приблизьте шкалу масштаба на карте и нажмите на её начало.', R2 = 'Теперь нажмите на конец шкалы.';
    function rDraw(cur) {
      var a = ruler && ruler.a, b = ruler && (ruler.b || cur);
      rsvg.style.display = a && b ? '' : 'none';
      [a, ruler && ruler.b].forEach(function (p, i) { rEnds[i].hidden = !p; if (p) { rEnds[i].style.left = p.x * 100 + '%'; rEnds[i].style.top = p.y * 100 + '%'; } });
      if (a && b) rlines.forEach(function (l) { l.setAttribute('x1', a.x * W); l.setAttribute('y1', a.y * H); l.setAttribute('x2', b.x * W); l.setAttribute('y2', b.y * H); });
    }
    function rHint(t) { hint.hidden = false; hint.innerHTML = esc(t) + ' <button type="button" class="linkbtn" data-cm-ruler-off>Отмена</button>'; }
    function rulerOn() {
      closePop(); ruler = {a: null, b: null}; stage.classList.add('picking'); rHint(R1); rDraw();
      var det = document.querySelector('.cm-more[open]'); if (det) det.open = false;
      var r = stage.getBoundingClientRect();
      if (r.top < 0 || r.bottom > innerHeight) stage.scrollIntoView({block: 'center', behavior: reduced() ? 'auto' : 'smooth'});
    }
    function rulerOff() {
      ruler = null; rDraw();
      stage.classList.toggle('picking', mode !== 'view'); hint.hidden = mode === 'view'; hint.textContent = HINT[mode] || '';
    }
    rulerTap = function (f) {
      if (!ruler.a || ruler.b) { ruler.a = f; ruler.b = null; rHint(R2); rDraw(); return; }
      if (Math.hypot((f.x - ruler.a.x) * W, (f.y - ruler.a.y) * H) < 2) return;          // то же место ещё раз — ждём второй конец
      ruler.b = f; rDraw();
      fr.reset(); rSum(); dr.showModal(); fr.miles.focus();
    };
    function milesW(x) {                                                 // «91,6 мили», «1 миля», «24 мили», «600 миль» — как miles_text в travel.py
      var n = Math.round(x * 10) / 10, k = n % 10, h = n % 100;
      return String(n).replace('.', ',') + ' ' + (n % 1 ? 'мили' : h > 10 && h < 20 ? 'миль' : k === 1 ? 'миля' : k > 1 && k < 5 ? 'мили' : 'миль');
    }
    function rNum(v) { var x = parseFloat(String(v || '').replace(',', '.').replace(/\s/g, '')); return isFinite(x) && x > 0 ? x : 0; }
    function rSum() {
      var mi = rNum(fr.miles.value), px = ruler && ruler.b ? Math.hypot((ruler.b.x - ruler.a.x) * W, (ruler.b.y - ruler.a.y) * H) : 0;
      dr.querySelector('[data-cm-ruler-sum]').textContent = mi && px ? 'Тогда от левого края карты до правого ≈ ' + milesW(mi / px * W) + '.'
        : '';
    }
    function scaleNow() {                                                // раздел «Масштаб карты» в меню «⋯» — без перезагрузки страницы
      var across = data.mpp ? Math.round(data.mpp * W * 10) / 10 : 0, now = document.querySelector('[data-cm-scale-now]'), w = document.querySelector('[data-cm-scale-w]');
      if (now && across) now.textContent = 'Сейчас от левого края до правого ' + milesW(across) + '.';
      if (w && across) w.value = String(across);
    }
    fr.miles.addEventListener('input', rSum);
    dr.querySelector('[data-cm-ruler-again]').addEventListener('click', function () { rAgain = true; dr.close(); });
    dr.addEventListener('close', function () {
      if (rAgain && ruler) { rAgain = false; ruler.a = ruler.b = null; rHint(R1); rDraw(); } else rulerOff();
    });
    fr.addEventListener('submit', function (e) {
      e.preventDefault();
      post(URLS.scale, {mode: 'line', x1: ruler.a.x, y1: ruler.a.y, x2: ruler.b.x, y2: ruler.b.y, miles: fr.miles.value}).then(function (j) {
        if (!j) return;
        data.mpp = j.mpp; scaleNow(); dr.close();
        if (window.Toast) Toast.ok(j.text);
      });
    });
    document.addEventListener('click', function (e) {
      if (e.target.closest('[data-cm-ruler]')) rulerOn();
      else if (e.target.closest('[data-cm-ruler-off]')) rulerOff();
    });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && ruler && !dr.open) rulerOff(); });
    stage.addEventListener('pointermove', function (e) {               // мышью линия тянется за указателем до второго нажатия
      if (ruler && ruler.a && !ruler.b && e.pointerType === 'mouse' && !pz.busy()) rDraw(frac(e));
    });
    rDraw();
  }
  function setMode() {}
  function openPlace() {}
  function openStep() {}
  function rulerTap() {}

  /* ---------- живое обновление для игроков и других вкладок ---------- */
  setInterval(function () {
    if (document.hidden || pdrag || document.querySelector('dialog[open]:not([data-cm-live])')) return;
    fetch(URLS.data, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      if (!j || j.ver === data.ver) return;
      var moved = j.path.length > data.path.length;
      data = j; render();
      if (moved && window.FX && FX.sig) FX.sig('steps');
      if (moved && window.Toast && !ADMIN) Toast.info('Отряд переместился' + (j.path[j.path.length - 1].label ? ': ' + j.path[j.path.length - 1].label : '') + '.');
    }).catch(function () {});
  }, 4000);

  window.CampMap = {wrap: wrap, world: world, pins: pins, W: W, H: H, admin: ADMIN, esc: esc, ic: ic, post: post, fly: flyTo, nearest: nearest,
    open: openPop, close: closePop, data: function () { return data; }, set: function (d) { data = d; render(); }, mode: function () { return mode; }, setMode: function (k) { setMode(k); },
    grabs: grabs, moves: moves, draws: draws, pasts: pasts, pz: pz, way: way, letters: letters, hint: function (html, on) { var h = wrap.querySelector('[data-cm-hint]'); h.innerHTML = html; if (on != null) h.hidden = !on; }};
  /* ---------- метки игроков: общий код с картами-раздатками, static/mappins.js ---------- */
  var img = wrap.querySelector('.cm-img');
  document.addEventListener('DOMContentLoaded', function () {             // mappins.js подключает base.html, он идёт после этого файла
    if (!window.MapPins) return;
    var mcard = wrap.querySelector('[data-cm-marks]');
    marks = MapPins.mount(img, 0, {world: true, url: URLS.marks, button: wrap.querySelector('[data-cm-mark]'), list: mcard.querySelector('ul'),
      fly: function (x, y) { flyTo(x, y); }, count: function (n) { mcard.hidden = !n; mcard.querySelector('.sec-n').textContent = n || ''; },
      hint: function (on) { var h = wrap.querySelector('[data-cm-hint]'); h.hidden = !on; h.textContent = 'Нажмите на карту, где поставить метку.'; stage.classList.toggle('picking', on); closePop(); }});
  });
  function start() { pz.fit(); render(); var l = party(); if (l && pz.minZ() < .6) flyTo(l.x, l.y, pz.minZ() * 1.8); }
  if (img.complete) start(); else img.addEventListener('load', start, {once: true});
})();
