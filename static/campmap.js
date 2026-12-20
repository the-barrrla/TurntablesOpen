/* Карта кампании (templates/campaign_map.html): масштаб и сдвиг (колесо, перетаскивание, два пальца), места с карточкой
   статьи вики, фишка отряда и пунктир пути с датами календаря. У Мастера — режимы «+ Место» и «Отряд сюда»,
   перетаскивание мест, отмена шага. Игроки видят изменения сами: данные обновляются раз в несколько секунд.
   Масштаб и сдвиг — общий static/panzoom.js (подключается перед этим файлом). */
(function () {
  'use strict';
  var wrap = document.querySelector('[data-cm]'); if (!wrap) return;
  var ADMIN = wrap.dataset.admin === '1', CSRF = wrap.dataset.csrf, URLS = JSON.parse(wrap.dataset.urls);
  var data = JSON.parse(wrap.querySelector('[data-cm-json]').textContent);
  var stage = wrap.querySelector('.cm-stage'), world = wrap.querySelector('.cm-world'), pins = wrap.querySelector('.cm-pins');
  var trail = wrap.querySelector('.cm-trail'), glow = wrap.querySelector('.cm-trail-glow');
  var W = data.w, H = data.h, mode = 'view', pop = null, first = true, ruler = null;   // ruler — линейка масштаба Мастера: {a, b}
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

  /* ---------- масштаб и сдвиг — общий код static/panzoom.js ---------- */
  var pz = PanZoom(stage, world, {w: W, h: H, ignore: '.cm-zoom, .cm-tools, .cm-pop, .cm-pin, .cm-hint',
    onApply: function () { if (pop) place(pop.el, pop.p); }, onTap: function (e) { tap(e); }});
  function flyTo(x, y, nz) { pz.flyTo(x * W, y * H, nz); }
  wrap.addEventListener('click', function (e) {
    var b = e.target.closest('[data-cm-zoom]'); if (!b) return;
    var k = b.dataset.cmZoom;
    if (k === 'in') pz.zoomAt(1.4, null, null, true); else if (k === 'out') pz.zoomAt(1 / 1.4, null, null, true);
    else if (k === 'fit') pz.fit(true);
    else if (k === 'party') { var l = data.path[data.path.length - 1]; if (l) flyTo(l.x, l.y); else if (window.Toast) Toast.info('Путь отряда ещё не отмечен.'); }
  });

  function frac(e) {
    var r = world.getBoundingClientRect();
    return {x: Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)), y: Math.max(0, Math.min(1, (e.clientY - r.top) / r.height))};
  }

  /* ---------- нажатие на карту ---------- */
  function tap(e) {
    closePop();
    if (ruler) { rulerTap(frac(e)); return; }
    if (!ADMIN || mode === 'view') return;
    var p = frac(e);
    if (mode === 'place') openPlace(null, p);
    else if (mode === 'step') openStep(p);
  }

  /* ---------- метки, путь, фишка отряда ---------- */
  function render() {
    pins.innerHTML = '';
    data.places.forEach(function (p) {
      var el = document.createElement('button'); el.type = 'button';
      el.className = 'cm-pin k-' + p.kind + (p.hidden ? ' hidden-p' : '');
      el.style.left = (p.x * 100) + '%'; el.style.top = (p.y * 100) + '%';
      el.innerHTML = '<span class="cm-pin-ic">' + ic(p.icon) + '</span><span class="cm-pin-t">' + esc(p.title) + '</span>';
      el.setAttribute('aria-label', p.title + ' — ' + p.kind_name);
      el._p = p; pins.appendChild(el);
    });
    var path = data.path;
    path.forEach(function (s, i) {
      if (i === path.length - 1) return;
      var d = document.createElement('span'); d.className = 'cm-step'; d.style.left = (s.x * 100) + '%'; d.style.top = (s.y * 100) + '%';
      d.setAttribute('data-tip', (s.label || 'Шаг ' + (i + 1)) + (s.when ? '|' + s.when : '')); pins.appendChild(d);
    });
    var pts2 = path.map(function (s) { return (s.x * W).toFixed(1) + ',' + (s.y * H).toFixed(1); }).join(' ');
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
    side();
  }
  function side() {
    var last = data.path[data.path.length - 1], where = wrap.querySelector('[data-cm-where]');
    var near = last ? nearest(last) : null;
    where.innerHTML = last ? '<b>' + esc(last.label || (near ? 'у места «' + near.title + '»' : 'на карте')) + '</b>' + (last.when ? '<small>' + esc(last.when) + '</small>' : '')
      : '<span class="muted">' + (ADMIN ? 'Включите «Отряд сюда» и нажмите на карту: там появится фишка отряда и его путь.' : 'Мастер ещё не отметил, где отряд.') + '</span>';
    var q = (wrap.querySelector('[data-cm-q]').value || '').trim().toLowerCase(), ul = wrap.querySelector('[data-cm-plist]');
    var list = data.places.filter(function (p) { return !q || (p.title + ' ' + p.note + ' ' + p.article).toLowerCase().indexOf(q) >= 0; });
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
  function openPop(p) {
    closePop();
    var el = document.createElement('div'); el.className = 'cm-pop k-' + p.kind;
    el.innerHTML = '<div class="cm-pop-h"><span class="cm-pop-ic">' + ic(p.icon) + '</span><div><b>' + esc(p.title) + '</b><small>' + esc(p.kind_name) + (p.hidden ? ' · скрыто от игроков' : '') + '</small></div>' +
      '<button type="button" class="cm-pop-x" aria-label="Закрыть">×</button></div>' +
      (p.note || p.excerpt ? '<div class="cm-pop-b">' + (p.note ? '<p class="cm-pop-note">' + esc(p.note) + '</p>' : '') +
        (p.excerpt ? '<p class="cm-pop-ex">' + esc(p.excerpt) + '</p>' : '') + '</div>' : '') +
      '<div class="cm-pop-f">' + (p.href ? '<a class="btn btn-small" href="' + esc(p.href) + '">' + ic('u-book') + ' Открыть статью</a>' : '') +
      (ADMIN ? '<button type="button" class="btn btn-ghost btn-small" data-cm-edit>' + ic('u-edit') + ' Изменить</button>' : '') + '</div>';
    stage.appendChild(el); pop = {el: el, p: p}; place(el, p);
    el.querySelector('.cm-pop-x').onclick = closePop;
    el.addEventListener('wheel', function (e) {                          // колесо над длинным текстом листает его, а не масштаб карты
      var b = el.querySelector('.cm-pop-b'); if (b && b.scrollHeight > b.clientHeight + 1) e.stopPropagation();
    });
    var body = el.querySelector('.cm-pop-b'); if (body) body.addEventListener('scroll', function () { more(el); }, {passive: true});
    var ed = el.querySelector('[data-cm-edit]'); if (ed) ed.onclick = function () { closePop(); openPlace(p); };
  }
  function closePop() { if (pop) { pop.el.remove(); pop = null; } }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && pop) closePop(); });

  /* ---------- нажатие и перетаскивание меток ---------- */
  var pdrag = null;
  pins.addEventListener('pointerdown', function (e) {
    var el = e.target.closest('.cm-pin'); if (!el || (e.pointerType === 'mouse' && e.button !== 0)) return;
    e.stopPropagation();
    pdrag = {el: el, x: e.clientX, y: e.clientY, moved: false}; el.setPointerCapture(e.pointerId);
  });
  pins.addEventListener('pointermove', function (e) {
    if (!pdrag || !ADMIN) return;
    if (Math.abs(e.clientX - pdrag.x) + Math.abs(e.clientY - pdrag.y) > 6) pdrag.moved = true;
    if (pdrag.moved) { var f = frac(e); pdrag.el.style.left = f.x * 100 + '%'; pdrag.el.style.top = f.y * 100 + '%'; pdrag.el.classList.add('moving'); closePop(); }
  });
  pins.addEventListener('pointerup', function (e) {
    if (!pdrag) return;
    var d = pdrag; pdrag = null; d.el.classList.remove('moving');
    if (d.moved && ADMIN) { var f = frac(e); post(URLS.place, {action: 'move', id: d.el._p.id, x: f.x, y: f.y}); }
    else if (ruler) rulerTap({x: d.el._p.x, y: d.el._p.y});             // линейку можно протянуть и между двумя местами
    else openPop(d.el._p);
  });

  /* ---------- Мастер: режимы, окна, отмена ---------- */
  if (ADMIN) {
    var hint = wrap.querySelector('[data-cm-hint]'), seg = wrap.querySelector('.cm-mode');
    var HINT = {place: 'Нажмите на карту, чтобы поставить место. Метки можно перетаскивать.', step: 'Нажмите на карту, и фишка отряда переместится туда, продолжив путь.'};
    seg.addEventListener('click', function (e) {
      var b = e.target.closest('[data-cm-mode]'); if (!b) return;
      if (ruler) { ruler = null; rDraw(); }
      mode = b.dataset.cmMode;
      seg.querySelectorAll('button').forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      stage.classList.toggle('picking', mode !== 'view');
      hint.hidden = mode === 'view'; hint.textContent = HINT[mode] || '';
    });
    wrap.querySelector('[data-cm-undo]').addEventListener('click', function () {
      if (!data.path.length) { if (window.Toast) Toast.info('Отменять нечего.'); return; }
      post(URLS.path, {action: 'undo'});
    });
    var dp = document.getElementById('cm-place'), fp = dp.querySelector('form'), cur = null;
    function openPlaceImpl(p, at) {
      cur = {p: p, at: at}; fp.reset();
      dp.querySelector('[data-cm-place-h]').textContent = p ? 'Место: ' + p.title : 'Новое место';
      dp.querySelector('[data-cm-del]').hidden = !p;
      if (p) {
        fp.title.value = p.title; fp.article.value = p.article || ''; fp.note.value = p.note || ''; fp.hidden.checked = p.hidden;
        var r = fp.querySelector('input[name=kind][value="' + p.kind + '"]'); if (r) r.checked = true;
      }
      dp.showModal(); fp.title.focus();
    }
    openPlace = openPlaceImpl;
    fp.addEventListener('submit', function (e) {
      e.preventDefault();
      var f = {action: cur.p ? 'edit' : 'add', id: cur.p ? cur.p.id : null, x: cur.at ? cur.at.x : null, y: cur.at ? cur.at.y : null,
               title: fp.title.value, kind: (fp.querySelector('input[name=kind]:checked') || {}).value, article: fp.article.value, note: fp.note.value,
               hidden: fp.hidden.checked ? '1' : null};
      post(URLS.place, f).then(function (j) { if (j) dp.close(); });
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
  function openPlace() {}
  function openStep() {}
  function rulerTap() {}

  /* ---------- живое обновление для игроков и других вкладок ---------- */
  setInterval(function () {
    if (document.hidden || pdrag || document.querySelector('dialog[open]')) return;
    fetch(URLS.data, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      if (!j || j.ver === data.ver) return;
      var moved = j.path.length > data.path.length;
      data = j; render();
      if (moved && window.FX && FX.sig) FX.sig('steps');
      if (moved && window.Toast && !ADMIN) Toast.info('Отряд переместился' + (j.path[j.path.length - 1].label ? ': ' + j.path[j.path.length - 1].label : '') + '.');
    }).catch(function () {});
  }, 4000);

  var img = wrap.querySelector('.cm-img');
  function start() { pz.fit(); render(); var l = data.path[data.path.length - 1]; if (l && pz.minZ() < .6) flyTo(l.x, l.y, pz.minZ() * 1.8); }
  if (img.complete) start(); else img.addEventListener('load', start, {once: true});
})();
