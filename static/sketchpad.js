/* Листок для рисования.

   В нижнем левом углу — кружок с кистью (зона значков static/layers.js). Листочек достают, только зажав кружок: подержали —
   чистый квадратный листочек выглядывает из кружка и идёт за пальцем или мышью, отпустили на месте — ложится рядом;
   зажали и сразу повели — вытягивается из кружка. Его можно бросить куда угодно, он скользит и останавливается. Простое
   нажатие на кружок лишь подсказывает, как достать листочек (с клавиатуры Enter даёт листочек сразу). Листочки лежат
   поверх страниц своей кампании, пока их не выбросят крестиком сбоку (с подтверждением); размер меняют, потянув листочек
   за правый или нижний край или за уголок (форма при этом та же); где лежит и какой величины, помнит браузер.
   Кнопки data-sketch-open="<номер кампании>" («Отряд», журнал) дают новый листочек и сразу открывают его.

   Нажатие на листочек открывает его для рисования: на телефоне и планшете во весь экран, на компьютере — сразу большой
   лист во всю высоту окна; его таскают за шапку и тянут за любой край или угол — бумага растягивается вместе с окном, рисунок
   на ней не искажается (форма листа свободная). Цвет — любой из пикера, четыре последних цвета под рукой; кисть — перо,
   карандаш, маркер или акварель; толщина линии — ползунком. Рисуют пальцем, пером или мышью (Pointer Events): у пера толщина линии идёт от нажима,
   у пальца и мыши линия ровная. Как только сайт увидел перо, палец перестаёт рисовать («Только перо») — ладонь не
   оставляет штрихов; кнопка это отключает. «Готово» сворачивает лист обратно в листочек и сохраняет рисунок на сервере
   (стопка игрока); несохранённое переживает закрытие страницы. Рисунок видит только его автор; Мастер может
   добавить свой рисунок в материалы («⋯» под листом).
   Холст хранит бумагу и чернила одной картинкой: фактура бумаги — отдельный слой в CSS, в файл она не попадает,
   поэтому рисунок одинаково выглядит в любой теме, на телевизоре, в журнале и в материалах.
   Стили — static/sketchpad.css. При «уменьшить движение» листочки не летают и не скользят, лист сминается без анимации. */
(function () {
  'use strict';
  if (window.Sketchpad) return;
  var doc = document, root = doc.documentElement;

  var SHEET = 1600, SHEET_MIN = 320;    // длинная сторона листа в точках холста (сервер — до 1600); короткая — не меньше этого
  // длинная сторона листочка на экране компьютера, в точках; размер меняют, потянув листочек за край или уголок
  var NOTE_DEF = 150, NOTE_MIN = 80, NOTE_MAX = 460;
  var NOTE_OLD = [130, 180, 250];       // листочки, отложенные до этого, знали только «маленький, средний, большой»
  var PHONE = 0.76;                     // на телефоне листочки во столько раз меньше
  var HOLD_MS = 280;                    // столько держат кружок, чтобы из него вылез листочек
  var WIDTH_MIN = 2, WIDTH_MAX = 48, WIDTH_DEF = 8;   // толщина линии в точках холста — ползунок
  var INK_NAMES = ['Тушь', 'Красные чернила', 'Синие чернила', 'Зелёные чернила'];      // цвета на первый раз; дальше — четыре последних своих
  var PAD_MIN = [330, 440];
  /* Кисти. Перо — линия от нажима, кусок за куском (как было). Карандаш, маркер и акварель полупрозрачные и ложатся мазком
     целиком (strokePath), иначе на стыках кусков проступали бы бусины; пока мазок ведут, он перерисовывается поверх снимка
     листа. Ложатся «умножением» — как краска на бумагу: поверх другого цвета темнее. w — во сколько раз толще ползунка;
     flat — толщина не зависит от нажима. */
  var BRUSHES = {
    pen: {name: 'Перо', w: 1},
    pencil: {name: 'Карандаш', w: 0.55, draw: drawPencil},
    marker: {name: 'Маркер', w: 1.8, flat: true, draw: drawMarker},
    water: {name: 'Акварель', w: 2.4, draw: drawWater}
  };
  var BRUSH_KEYS = ['pen', 'pencil', 'marker', 'water'];             // меньше этого лист не сжимается, когда его тянут за край
  var RUB = 3.5;                        // ластик шире линии во столько раз
  var MAX_BYTES = 1536 * 1024;          // как на сервере: листок не тяжелее 1,5 МБ
  var KEEP = 240;                       // столько последних линий можно отменить; более старые сливаются с листом
  var LIMIT = 12;                       // листочков на экране, пока сервер не сказал свой предел (у Мастера больше)

  function cfg() { return window.LIVE || {}; }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function ic(name) { return window.ic ? window.ic(name) : ''; }
  function toast(kind, text, ms) { if (text && window.Toast && Toast[kind]) Toast[kind](text, ms); }
  function calm() { return !!(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) || root.classList.contains('fx-reduced'); }
  function ask(msg, yes) { return window.sure ? window.sure(msg, yes) : Promise.resolve(window.confirm(msg)); }
  function within(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function mem(k, v) {
    try {
      if (v === undefined) return localStorage.getItem(k);
      if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v);
    } catch (e) { /* хранилище закрыто или переполнено — работаем без него */ }
    return null;
  }
  function post(url, data) {
    var fd = new FormData(); fd.set('csrf_token', cfg().csrf || '');
    Object.keys(data || {}).forEach(function (k) { var v = data[k]; if (v && v.blob) fd.append(k, v.blob, v.name); else fd.append(k, v); });
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) {
        return r.json().catch(function () {
          return {ok: false, gone: r.status === 404, error: r.status === 403 ? 'Это действие вам недоступно.' : 'Не получилось — попробуйте ещё раз.'};
        });
      })
      .catch(function () { return {ok: false, error: 'Нет связи с сайтом.'}; });
  }
  function image(src) {
    return new Promise(function (res, rej) { var i = new Image(); i.onload = function () { res(i); }; i.onerror = rej; i.src = src; });
  }

  var LY = window.Layers || {};          // зона значков в нижнем левом углу (static/layers.js): там живёт кружок с кистью

  /* ================= лист для рисования ================= */
  var pad = null, cv = null, ctx = null, stage = null, sheetEl = null;
  var S = {cid: null, open: false, note: null, id: null, w: SHEET, h: SHEET, strokes: [], base: null, dirty: false, ver: 0, loading: false,
           color: '', recent: [], size: WIDTH_DEF, brush: 'pen', eraser: false, penSeen: false, penOnly: true, list: null, admin: !!cfg().admin};
  var colors = {paper: '#f1e7d0', inks: ['#2b2622', '#96281b', '#22457a', '#35663a']};
  var act = null;                       // линия, которую ведут прямо сейчас
  var tossing = false, lastPen = 0, palmHint = 0;
  var mqFull = window.matchMedia ? matchMedia('(max-width: 900px), (pointer: coarse)') : {matches: false};
  function full() { return !!mqFull.matches; }
  function empty() { return !S.base && !S.strokes.length; }
  function busy() { return !!(S.note && S.note.saving); }
  function q(sel) { return pad.querySelector(sel); }
  function isHex(c) { return /^#[0-9a-f]{6}$/.test(String(c || '')); }

  // кисть на кружке: древко, металлическая обойма, ворс в краске и мазок под ним; цвета — из темы (sketchpad.css)
  var BRUSH = '<svg class="sk-brush" viewBox="0 0 32 32" aria-hidden="true" focusable="false">' +
    '<path class="sk-b-paint" d="M9.5 27.6c3.6-1.3 7.4-1.6 11.4-.6 2.3.6 4.4.4 6.6-.9"/>' +
    '<path class="sk-b-handle" d="M26.3 3.3a1.6 1.6 0 0 1 2.4 2.1L19.6 16.6l-3.4-3.3z"/>' +
    '<path class="sk-b-ferrule" d="M16.2 13.3l3.4 3.3-2.4 2.5-3.5-3.4z"/>' +
    '<path class="sk-b-tip" d="M13.7 15.7l3.5 3.4c.4 3.6-2.4 7.6-8 8.8-1.6.4-3.4.4-5 .1 1.3-1 2.1-2.4 2.5-4.1.9-4 3.1-7 7-8.2z"/></svg>';

  function build() {
    pad = doc.createElement('section');
    pad.className = 'sk-pad'; pad.hidden = true;
    pad.setAttribute('role', 'dialog'); pad.setAttribute('aria-label', 'Листок для рисования');
    var inks = [0, 1, 2, 3].map(function (i) {        // четыре последних цвета; подписи и цвет ставит paintInks
      return '<button type="button" class="sk-ink" data-ink="' + i + '" aria-pressed="false"><i></i></button>';
    }).join('');
    var kinds = BRUSH_KEYS.map(function (k) {          // на кнопке — образец мазка этой кистью и этим цветом (paintBrushes)
      return '<button type="button" class="sk-tool sk-kind" data-brush="' + k + '" aria-pressed="false" aria-label="' + BRUSHES[k].name + '" title="' + BRUSHES[k].name + '">' +
        '<canvas width="76" height="44" aria-hidden="true"></canvas></button>';
    }).join('');
    var edges = ['n', 's', 'e', 'w', 'ne', 'nw', 'se', 'sw'].map(function (d) { return '<i class="sk-rz" data-rz="' + d + '" aria-hidden="true"></i>'; }).join('');
    pad.innerHTML =
      '<header class="sk-head"><span class="sk-title">' + ic('u-brush') + ' Листок</span><span class="sk-state" role="status"></span>' +
        '<button type="button" class="sk-x" data-sk="close" aria-label="Свернуть в листочек" title="Свернуть в листочек">×</button></header>' +
      '<div class="sk-stage"><div class="sk-sheet"><canvas class="sk-canvas" aria-label="Лист бумаги: рисуйте пальцем, пером или мышью"></canvas><i class="sk-grain" aria-hidden="true"></i></div></div>' +
      '<div class="sk-tools" role="toolbar" aria-label="Чем рисовать">' +
        '<span class="sk-group" role="group" aria-label="Цвет чернил">' +
          '<label class="sk-pick" title="Свой цвет — любой"><input type="color" class="sk-color" aria-label="Свой цвет — любой"><i aria-hidden="true"></i></label>' + inks + '</span>' +
        '<span class="sk-group" role="group" aria-label="Кисть">' + kinds + '</span>' +
        '<label class="sk-group sk-width" title="Толщина линии"><i class="sk-dot-box" aria-hidden="true"><i class="sk-dot"></i></i>' +
          '<input type="range" class="sk-range" min="' + WIDTH_MIN + '" max="' + WIDTH_MAX + '" step="1" aria-label="Толщина линии"></label>' +
        '<span class="sk-group">' +
          '<button type="button" class="sk-tool" data-sk="eraser" aria-pressed="false" aria-label="Ластик" title="Ластик">' + ic('u-eraser') + '</button>' +
          '<button type="button" class="sk-tool" data-sk="undo" aria-label="Отменить последнюю линию" title="Отменить последнюю линию">' + ic('u-undo') + '</button>' +
          '<button type="button" class="sk-tool sk-danger" data-sk="crumple" aria-label="Смять и выбросить" title="Смять и выбросить">' + ic('u-trash') + '</button>' +
        '</span>' +
        '<button type="button" class="sk-tool sk-penonly" data-sk="pen" aria-pressed="true" title="Рисует только перо — ладонь и палец не оставляют линий" hidden>' + ic('u-quill') + '<span>Только перо</span></button>' +
      '</div>' +
      '<div class="sk-acts">' +
        '<button type="button" class="btn btn-small" data-sk="done">Готово</button>' +
        '<details class="sk-more"><summary class="btn btn-small btn-ghost" aria-label="Ещё действия" title="Ещё действия">⋯</summary><div class="sk-menu">' +
          '<button type="button" data-sk="material">' + ic('u-scroll') + ' Добавить в материалы</button>' +
        '</div></details>' +
      '</div>' + edges;
    doc.body.appendChild(pad);
    cv = q('.sk-canvas'); stage = q('.sk-stage'); sheetEl = q('.sk-sheet');
    ctx = cv.getContext('2d');
    var cs = getComputedStyle(pad), paper = cs.getPropertyValue('--sk-paper').trim();
    if (paper) colors.paper = paper;
    colors.inks = colors.inks.map(function (c, i) { var v = cs.getPropertyValue('--sk-ink-' + i).trim().toLowerCase(); return isHex(v) ? v : c; });
    S.penOnly = mem('sk-pen-only') !== '0';
    var saved = {};
    try { saved = JSON.parse(mem('sk-colors') || '{}') || {}; } catch (e) { saved = {}; }
    S.recent = (Array.isArray(saved.recent) ? saved.recent : []).filter(isHex).slice(0, 4);
    colors.inks.forEach(function (c) { if (S.recent.length < 4 && S.recent.indexOf(c) < 0) S.recent.push(c); });
    S.color = isHex(saved.cur) ? saved.cur : S.recent[0];
    S.size = within(Math.round(+mem('sk-width')) || WIDTH_DEF, WIDTH_MIN, WIDTH_MAX);
    S.brush = BRUSHES[mem('sk-brush')] ? mem('sk-brush') : 'pen';
    var pick = q('.sk-color'), range = q('.sk-range');
    pick.addEventListener('input', function () { S.color = pick.value.toLowerCase(); S.eraser = false; paint(); });      // пока выбирают — рисует этим
    pick.addEventListener('change', function () { useColor(pick.value.toLowerCase(), true); });                         // выбрали — встаёт в последние
    range.addEventListener('input', function () { S.size = +range.value; mem('sk-width', String(S.size)); paintDot(); });
    pad.querySelectorAll('.sk-rz').forEach(function (h) { h.addEventListener('pointerdown', rzStart); });

    pad.addEventListener('click', onPad);
    cv.addEventListener('pointerdown', down);
    cv.addEventListener('pointermove', move);
    cv.addEventListener('pointerup', up);
    cv.addEventListener('pointercancel', up);
    cv.addEventListener('contextmenu', function (e) { e.preventDefault(); });
    cv.addEventListener('touchstart', function (e) { e.preventDefault(); }, {passive: false});      // страница не едет и не приближается
    q('.sk-head').addEventListener('pointerdown', dragStart);
    if (window.ResizeObserver) new ResizeObserver(function () {      // чистый новый лист — всегда по месту: на телефоне боком, при сжатом окне
      fit(); paintDot();
      if (S.open && !rz && !S.loading && !S.id && empty()) follow();
    }).observe(stage);
    window.addEventListener('resize', function () { mode(); clamp(); });
    if (mqFull.addEventListener) mqFull.addEventListener('change', mode);
    doc.addEventListener('keydown', onKey);
    doc.addEventListener('click', function (e) {             // меню «⋯» закрывается по нажатию мимо
      var m = pad.querySelector('.sk-more[open]'); if (m && !m.contains(e.target)) m.open = false;
    });
  }

  /* ---------- размер и место листа ---------- */
  function fit() {               // размеры места без учёта анимации: пока лист вырастает из листочка, он ещё маленький
    if (!S.open) return;
    var k = Math.min((stage.clientWidth - 16) / S.w, (stage.clientHeight - 16) / S.h);
    if (!(k > 0)) return;
    sheetEl.style.width = Math.floor(S.w * k) + 'px'; sheetEl.style.height = Math.floor(S.h * k) + 'px';
  }
  function mode() {
    if (!S.open) return;
    root.classList.toggle('sk-full', full());
    // на весь экран: место и размер, оставленные перетаскиванием и перетягиванием за угол, снимаются
    if (full()) { pad.style.left = pad.style.top = pad.style.right = pad.style.width = pad.style.height = ''; }
    fit();
  }
  function clamp() {           // плавающий лист не уезжает за край окна
    if (!S.open || full() || !pad.style.left) return;
    var r = pad.getBoundingClientRect();
    pad.style.left = Math.max(8 - r.width + 120, Math.min(window.innerWidth - 120, r.left)) + 'px';
    pad.style.top = Math.max(8, Math.min(window.innerHeight - 56, r.top)) + 'px';
  }
  // компьютер: лист сразу большой — бумага во всю высоту окна, по ширине — по форме листка, без пустых полос вокруг бумаги
  function sizePad() {
    if (full() || !S.open) return;
    var maxW = window.innerWidth - 16, maxH = window.innerHeight - 16, r = S.w / S.h;
    pad.style.width = maxW + 'px'; pad.style.height = maxH + 'px';
    var chrome = 0;
    for (var i = 0; i < 3; i++) {     // в более узком листе инструменты ложатся в две строки — ширину считаем ещё раз
      chrome = pad.offsetHeight - stage.offsetHeight;
      pad.style.width = within(Math.round((maxH - chrome - 16) * r + 16 + pad.offsetWidth - stage.clientWidth), Math.min(maxW, 560), maxW) + 'px';
    }
    chrome = pad.offsetHeight - stage.offsetHeight;
    pad.style.height = within(Math.round(chrome + 16 + (stage.clientWidth - 16) / r), Math.min(maxH, 440), maxH) + 'px';
    if (pad.style.left) {           // лист стал шире (другая форма) — целиком остаётся в окне
      pad.style.left = within(parseFloat(pad.style.left) || 8, 8, Math.max(8, window.innerWidth - pad.offsetWidth - 8)) + 'px';
      pad.style.top = within(parseFloat(pad.style.top) || 8, 8, Math.max(8, window.innerHeight - pad.offsetHeight - 8)) + 'px';
    }
    fit();
  }
  function placePad(n) {        // компьютер: лист открывается рядом со своим листочком
    if (full() || !n || !n.el) return;
    var r = n.el.getBoundingClientRect(), pw = pad.offsetWidth, ph = pad.offsetHeight;
    pad.style.right = 'auto';
    pad.style.left = within(r.left - 24, 8, Math.max(8, window.innerWidth - pw - 8)) + 'px';
    pad.style.top = within(r.top - 60, 8, Math.max(8, window.innerHeight - ph - 8)) + 'px';
  }
  var drag = null;
  function dragStart(e) {
    if (full() || (e.target.closest && e.target.closest('button')) || (e.pointerType === 'mouse' && e.button !== 0)) return;
    var r = pad.getBoundingClientRect(), head = e.currentTarget;
    drag = {id: e.pointerId, dx: e.clientX - r.left, dy: e.clientY - r.top};
    try { head.setPointerCapture(e.pointerId); } catch (x) { /* ничего */ }
    function go(ev) {
      if (!drag || ev.pointerId !== drag.id) return;
      pad.style.right = 'auto';
      pad.style.left = (ev.clientX - drag.dx) + 'px'; pad.style.top = (ev.clientY - drag.dy) + 'px';
      clamp();
    }
    function stop(ev) {
      if (!drag || ev.pointerId !== drag.id) return;
      drag = null;
      head.removeEventListener('pointermove', go); head.removeEventListener('pointerup', stop); head.removeEventListener('pointercancel', stop);
    }
    head.addEventListener('pointermove', go); head.addEventListener('pointerup', stop); head.addEventListener('pointercancel', stop);
    e.preventDefault();
  }
  // компьютер: лист тянут за любой край или угол — он шире, уже, выше, ниже; бумага растягивается вместе с ним (follow)
  var rz = null, followRaf = 0;
  function rzStart(e) {
    if (full() || (e.pointerType === 'mouse' && e.button !== 0)) return;
    var h = e.currentTarget, r = pad.getBoundingClientRect();
    rz = {id: e.pointerId, d: h.getAttribute('data-rz'), x: e.clientX, y: e.clientY, l: r.left, t: r.top, w: r.width, h: r.height};
    try { h.setPointerCapture(e.pointerId); } catch (x) { /* ничего */ }
    pad.classList.add('sk-resizing');
    function go(ev) {
      if (!rz || ev.pointerId !== rz.id) return;
      var d = rz.d, dx = ev.clientX - rz.x, dy = ev.clientY - rz.y, l = rz.l, t = rz.t, w = rz.w, hh = rz.h;
      var W = window.innerWidth, H = window.innerHeight, mw = Math.min(PAD_MIN[0], W - 16), mh = Math.min(PAD_MIN[1], H - 16);
      if (d.indexOf('e') >= 0) w = within(rz.w + dx, mw, W - 8 - rz.l);
      if (d.indexOf('w') >= 0) { w = within(rz.w - dx, mw, rz.l + rz.w - 8); l = rz.l + rz.w - w; }
      if (d.indexOf('s') >= 0) hh = within(rz.h + dy, mh, H - 8 - rz.t);
      if (d.indexOf('n') >= 0) { hh = within(rz.h - dy, mh, rz.t + rz.h - 8); t = rz.t + rz.h - hh; }
      pad.style.right = 'auto';
      pad.style.left = Math.round(l) + 'px'; pad.style.top = Math.round(t) + 'px';
      pad.style.width = Math.round(w) + 'px'; pad.style.height = Math.round(hh) + 'px';
      fit(); followSoon();
    }
    function stop(ev) {
      if (!rz || ev.pointerId !== rz.id) return;
      rz = null; pad.classList.remove('sk-resizing');
      h.removeEventListener('pointermove', go); h.removeEventListener('pointerup', stop); h.removeEventListener('pointercancel', stop);
      cancelAnimationFrame(followRaf); followRaf = 0; follow();
    }
    h.addEventListener('pointermove', go); h.addEventListener('pointerup', stop); h.addEventListener('pointercancel', stop);
    e.preventDefault(); e.stopPropagation();
  }
  function followSoon() { if (!followRaf) followRaf = requestAnimationFrame(function () { followRaf = 0; follow(); }); }
  function follow() {           // бумага — по месту под ней: длинная сторона 1600 точек, короткая — как у места
    if (!S.open || S.loading) return;
    var sw = stage.clientWidth - 16, sh = stage.clientHeight - 16;
    if (!(sw > 40 && sh > 40)) return;
    var a = sw / sh, d = a >= 1 ? [SHEET, Math.max(SHEET_MIN, Math.round(SHEET / a))] : [Math.max(SHEET_MIN, Math.round(SHEET * a)), SHEET];
    if (Math.abs(d[0] - S.w) > 2 || Math.abs(d[1] - S.h) > 2) resheet(d[0], d[1]);
  }
  // лист вырастает из листочка и сворачивается обратно в него
  function flip(small, big, back, done) {
    if (calm() || !pad.animate || !small || !big || !big.width || !big.height) { if (done) done(); return; }
    var t = 'translate(' + (small.left - big.left) + 'px,' + (small.top - big.top) + 'px) scale(' + (small.width / big.width) + ',' + (small.height / big.height) + ')';
    var kf = [{transform: t, opacity: 0.4}, {transform: 'none', opacity: 1}];
    if (back) kf.reverse();
    var an = pad.animate(kf, {duration: back ? 220 : 280, easing: 'cubic-bezier(.2, .8, .2, 1)'});
    var over = false;
    an.onfinish = an.oncancel = function () { if (!over) { over = true; if (done) done(); } };
  }

  /* ---------- лист: чистый или с рисунком, перерисовка ---------- */
  function setSheet(id, w, h, img) {
    act = null;
    S.id = id; S.w = w; S.h = h; S.strokes = []; S.dirty = false; S.base = null; S.orig = null;
    cv.width = w; cv.height = h;
    if (img) {
      S.base = doc.createElement('canvas'); S.base.width = w; S.base.height = h;
      var b = S.base.getContext('2d'); b.fillStyle = colors.paper; b.fillRect(0, 0, w, h); b.drawImage(img, 0, 0, w, h);
    }
    redraw(); fit(); paint();
  }
  function redraw() {
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalCompositeOperation = 'source-over';
    ctx.fillStyle = colors.paper; ctx.fillRect(0, 0, S.w, S.h);
    if (S.base) ctx.drawImage(S.base, 0, 0);
    S.strokes.forEach(function (s) { drawStroke(ctx, s); });
  }
  /* Линия — список точек [x, y, толщина, …]. Между точками идёт плавная дуга через середины отрезков; толщина у каждой
     точки своя, поэтому у пера линия утолщается от нажима. Рисуется по кускам: новый кусок появляется с каждой новой точкой. */
  function dot(c, s) {
    var p = s.pts;
    c.fillStyle = s.c; c.beginPath(); c.arc(p[0], p[1], Math.max(p[2], 1) / 2, 0, 6.2832); c.fill();
  }
  function part(c, s, k) {
    var p = s.pts, a = (k - 1) * 3, b = k * 3;
    c.strokeStyle = s.c; c.lineCap = 'round'; c.lineJoin = 'round';
    c.beginPath();
    if (k === 1) {
      c.lineWidth = (p[2] + p[5]) / 2;
      c.moveTo(p[0], p[1]); c.lineTo((p[0] + p[3]) / 2, (p[1] + p[4]) / 2);
    } else {
      var z = (k - 2) * 3;
      c.lineWidth = p[a + 2];
      c.moveTo((p[z] + p[a]) / 2, (p[z + 1] + p[a + 1]) / 2);
      c.quadraticCurveTo(p[a], p[a + 1], (p[a] + p[b]) / 2, (p[a + 1] + p[b + 1]) / 2);
    }
    c.stroke();
  }
  function tail(c, s) {         // конец линии — когда перо оторвали от листа
    var p = s.pts, n = p.length / 3 - 1;
    if (n < 1) return;
    var a = (n - 1) * 3, b = n * 3;
    c.strokeStyle = s.c; c.lineCap = 'round'; c.lineWidth = p[b + 2];
    c.beginPath(); c.moveTo((p[a] + p[b]) / 2, (p[a + 1] + p[b + 1]) / 2); c.lineTo(p[b], p[b + 1]); c.stroke();
  }
  function strokePath(c, p, dx) {        // плавный путь через середины отрезков; dx — сдвиг по горизонтали (тень акварели)
    var n = p.length / 3;
    dx = dx || 0;
    c.beginPath(); c.moveTo(p[0] + dx, p[1]);
    if (n < 2) { c.lineTo(p[0] + dx + 0.01, p[1]); return; }
    for (var k = 1; k < n - 1; k++) {
      var a = k * 3, b = a + 3;
      c.quadraticCurveTo(p[a] + dx, p[a + 1], (p[a] + p[b]) / 2 + dx, (p[a + 1] + p[b + 1]) / 2);
    }
    c.lineTo(p[(n - 1) * 3] + dx, p[(n - 1) * 3 + 1]);
  }
  function meanW(p) { var t = 0, n = p.length / 3; for (var i = 2; i < p.length; i += 3) t += p[i]; return n ? t / n : 1; }
  var grains = {};
  function grain(color) {       // зерно карандаша: точки цвета разной прозрачности; «семя» постоянное — зерно всегда одно и то же
    if (grains[color]) return grains[color];
    var c = doc.createElement('canvas'); c.width = c.height = 64;
    var g = c.getContext('2d'), d = g.createImageData(64, 64), seed = 20261211;
    var r = parseInt(color.slice(1, 3), 16) || 0, gr = parseInt(color.slice(3, 5), 16) || 0, b = parseInt(color.slice(5, 7), 16) || 0;
    for (var i = 0; i < d.data.length; i += 4) {
      seed = (seed + 0x6D2B79F5) | 0;                    // mulberry32
      var t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      var v = ((t ^ (t >>> 14)) >>> 0) / 4294967296;
      d.data[i] = r; d.data[i + 1] = gr; d.data[i + 2] = b; d.data[i + 3] = v < 0.18 ? 0 : Math.round(110 + 145 * v);
    }
    g.putImageData(d, 0, 0);
    return (grains[color] = c);
  }
  function drawPencil(c, s) {
    c.save();
    c.globalCompositeOperation = 'multiply'; c.globalAlpha = 0.9;
    c.strokeStyle = c.createPattern(grain(s.c), 'repeat') || s.c;
    c.lineWidth = Math.max(1.5, meanW(s.pts)); c.lineCap = 'round'; c.lineJoin = 'round';
    strokePath(c, s.pts); c.stroke();
    c.restore();
  }
  function drawMarker(c, s) {
    c.save();
    c.globalCompositeOperation = 'multiply'; c.globalAlpha = 0.78;
    c.strokeStyle = s.c; c.lineWidth = meanW(s.pts); c.lineCap = 'round'; c.lineJoin = 'round';
    strokePath(c, s.pts); c.stroke();
    c.restore();
  }
  // акварель: размытый полупрозрачный мазок и поверх — гуще посередине; рисуется только тень линии, сама линия далеко за краем
  function drawWater(c, s) {
    var w = meanW(s.pts), off = 20000;
    c.save();
    c.globalCompositeOperation = 'multiply';
    c.shadowColor = s.c; c.shadowOffsetX = off; c.strokeStyle = s.c; c.lineCap = 'round'; c.lineJoin = 'round';
    c.globalAlpha = 0.42; c.shadowBlur = Math.max(2, w * 0.45); c.lineWidth = w;
    strokePath(c, s.pts, -off); c.stroke();
    c.globalAlpha = 0.3; c.shadowBlur = Math.max(1, w * 0.12); c.lineWidth = w * 0.5;
    c.stroke();
    c.restore();
  }
  function drawStroke(c, s) {
    var b = s.t && BRUSHES[s.t];
    if (b && b.draw) { b.draw(c, s); return; }
    dot(c, s);
    for (var k = 1; k < s.pts.length / 3; k++) part(c, s, k);
    tail(c, s);
  }
  function paperCanvas(w, h) {
    var c = doc.createElement('canvas'); c.width = w; c.height = h;
    var g = c.getContext('2d'); g.fillStyle = colors.paper; g.fillRect(0, 0, w, h);
    return c;
  }
  function trim() {             // старые линии сливаются с листом: отмена помнит последние KEEP
    if (S.strokes.length <= KEEP) return;
    if (!S.base) S.base = paperCanvas(S.w, S.h);
    var b = S.base.getContext('2d');
    S.strokes.splice(0, 60).forEach(function (s) { drawStroke(b, s); });
  }
  /* Бумага другой формы (лист растянули за край): нарисованное целиком переносится на неё — уменьшается, если не помещается,
     и встаёт посередине; больше прежнего не растёт. Линии остаются линиями, поэтому «Отменить» работает и дальше. Отсчёт —
     всегда от листа, каким он был до первой перемены (S.orig): растягивая лист туда-сюда, рисунок не мельчает. */
  function resheet(w, h) {
    if (S.loading || (w === S.w && h === S.h)) return;
    if (act) finish();
    var o = S.orig || (S.orig = {w: S.w, h: S.h, base: S.base, strokes: S.strokes.slice()});
    var k = Math.min(w / o.w, h / o.h, 1), ox = (w - o.w * k) / 2, oy = (h - o.h * k) / 2;
    S.w = w; S.h = h; cv.width = w; cv.height = h;
    S.base = null;
    if (o.base) { S.base = paperCanvas(w, h); S.base.getContext('2d').drawImage(o.base, ox, oy, o.w * k, o.h * k); }
    S.strokes = o.strokes.map(function (st) {
      var p = st.pts.slice();
      for (var i = 0; i < p.length; i += 3) { p[i] = p[i] * k + ox; p[i + 1] = p[i + 1] * k + oy; p[i + 2] *= k; }
      return {c: st.c, t: st.t, pts: p};
    });
    if (!empty()) { S.dirty = true; S.ver++; draftSoon(); }
    redraw(); fit(); paint();
  }
  function noteShape() {        // листочек на странице — той же формы, что нарисованный лист
    var n = S.note;
    if (n && !empty() && (n.w !== S.w || n.h !== S.h)) { n.w = S.w; n.h = S.h; settle(n); }
  }

  /* ---------- рисование: палец, перо, мышь ---------- */
  function point(e) {
    var r = cv.getBoundingClientRect();
    return [(e.clientX - r.left) * S.w / r.width, (e.clientY - r.top) * S.h / r.height];
  }
  function widthFor(e) {
    var b = BRUSHES[act.s.t] || BRUSHES.pen, w = S.size * (act.rub ? RUB : b.w);
    if (!b.flat && e.pointerType === 'pen' && e.pressure > 0) w *= 0.3 + 1.4 * e.pressure;       // нажим пера: от волоска до жирной линии
    return w;
  }
  var underCv = null;
  function snapshot() {         // лист до мазка: полупрозрачный мазок перерисовывается поверх него целиком
    if (!underCv) underCv = doc.createElement('canvas');
    underCv.width = S.w; underCv.height = S.h;
    underCv.getContext('2d').drawImage(cv, 0, 0);
    return underCv;
  }
  function live(a) { ctx.drawImage(a.under, 0, 0); drawStroke(ctx, a.s); }
  function liveSoon() {
    var a = act;
    if (a && !a.raf) a.raf = requestAnimationFrame(function () { a.raf = 0; if (act === a) live(a); });
  }
  function add(e) {
    var s = act.s, p = s.pts, xy = point(e), n = p.length;
    if (n) {
      var dx = xy[0] - p[n - 3], dy = xy[1] - p[n - 2];
      if (dx * dx + dy * dy < 2.25) return;            // точка почти на месте — пропускаем
    }
    var w = widthFor(e);
    act.w = act.w ? act.w * 0.6 + w * 0.4 : w;         // толщина меняется плавно, без ступенек
    p.push(xy[0], xy[1], act.w);
    if (act.under) { liveSoon(); return; }
    if (n) part(ctx, s, n / 3); else dot(ctx, s);
  }
  function cancelStroke() { if (act && act.raf) cancelAnimationFrame(act.raf); act = null; redraw(); }
  function down(e) {
    if (S.loading || tossing) return;
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    if (e.pointerType === 'pen') {
      lastPen = Date.now();
      if (!S.penSeen) { S.penSeen = true; paint(); }
    }
    if (e.pointerType === 'touch' && S.penSeen && S.penOnly) {       // рисуют пером: ладонь и палец линий не оставляют
      if (Date.now() - lastPen > 4000 && Date.now() - palmHint > 6000) { palmHint = Date.now(); toast('info', 'Палец не рисует: включено «Только перо». Кнопка — под листом.', 5000); }
      return;
    }
    if (act) {
      if (e.pointerType === 'pen' && act.type === 'touch') cancelStroke();        // ладонь легла раньше пера — её след убираем
      else return;                                                               // второй палец линию не начинает
    }
    e.preventDefault();
    try { cv.setPointerCapture(e.pointerId); } catch (x) { /* ничего */ }
    var rub = S.eraser || (e.pointerType === 'pen' && (e.button === 5 || (e.buttons & 32) === 32));     // обратный конец пера — ластик
    var kind = rub ? 'pen' : S.brush;
    act = {id: e.pointerId, type: e.pointerType, rub: rub, w: 0, s: {c: rub ? colors.paper : S.color, t: kind, pts: []}};
    if (BRUSHES[kind].draw) act.under = snapshot();
    add(e);
  }
  function move(e) {
    if (!act || e.pointerId !== act.id) return;
    e.preventDefault();
    if (e.pointerType === 'pen') lastPen = Date.now();
    var list = e.getCoalescedEvents ? e.getCoalescedEvents() : null;
    if (!list || !list.length) list = [e];
    for (var i = 0; i < list.length; i++) add(list[i]);
  }
  function up(e) {
    if (!act || e.pointerId !== act.id) return;
    finish();
  }
  function finish() {
    var a = act, s = a.s; act = null;
    if (a.raf) cancelAnimationFrame(a.raf);
    if (a.under) live(a); else tail(ctx, s);
    S.strokes.push(s); trim();
    S.dirty = true; S.ver++; S.orig = null;
    paint(); draftSoon();
  }
  function undo() {
    if (act) { cancelStroke(); return; }
    if (!S.strokes.length) return;
    S.strokes.pop(); redraw();
    S.dirty = !empty() || !!S.id; S.ver++; S.orig = null;
    if (empty() && !S.id) { clearTimeout(draftT); draftT = 0; if (S.note) clearDraft(S.note); } else draftSoon();
    paint();
  }
  function onKey(e) {
    if (!S.open || doc.querySelector('dialog[open]')) return;
    var a = doc.activeElement, typing = a && (a.tagName === 'INPUT' || a.tagName === 'TEXTAREA' || a.isContentEditable);
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.code === 'KeyZ' && !typing) { e.preventDefault(); undo(); }
    else if (e.key === 'Escape' && (pad.contains(a) || a === doc.body)) leave(true);
  }

  /* ---------- смять и выбросить ---------- */
  function toss(done) {
    if (calm()) { done(); return; }
    tossing = true;
    var over = false;
    function end() {
      if (over) return; over = true;
      sheetEl.classList.remove('sk-crumple'); tossing = false;
      done();
    }
    sheetEl.addEventListener('animationend', function h(ev) { if (ev.target === sheetEl) { sheetEl.removeEventListener('animationend', h); end(); } });
    setTimeout(end, 900);
    sheetEl.classList.add('sk-crumple');
  }
  function crumple() {
    var n = S.note;
    if (!n || busy() || tossing) return;
    ask('Смять листок и выбросить? ' + (n.id ? 'Он пропадёт из вашей стопки.' : 'Рисунок пропадёт.'), 'Смять').then(function (ok) {
      if (!ok) return;
      (n.id ? post('/sketch/' + n.id, {action: 'delete'}) : Promise.resolve({ok: true})).then(function (j) {
        if (!j.ok && !j.gone) { toast('error', j.error); return; }
        toss(function () { S.dirty = false; leave(false); removeNote(n, false); if (n.id) refresh(); });
      });
    });
  }

  /* ---------- черновик: несохранённое переживает случайное закрытие страницы ---------- */
  var draftT = 0;
  function draftSoon() { clearTimeout(draftT); draftT = setTimeout(draftSave, 1200); }
  function draftNow() { if (draftT) draftSave(); }
  function draftSave() {
    clearTimeout(draftT); draftT = 0;
    var n = S.note;
    if (!pad || !n || !S.dirty || empty()) return;
    var data = '';
    try { data = cv.toDataURL('image/png'); } catch (e) { return; }
    noteShape();
    mem(dataKey(n), null);
    mem(dataKey(n), data);
    n.draft = true; storeNotes();
  }
  function clearDraft(n) {     // листочек снова чистый: черновик и картинка на нём убираются
    n.draft = false; n.thumb = ''; mem(dataKey(n), null); storeNotes(); paintNote(n);
  }
  window.addEventListener('pagehide', function () { if (S.open && S.dirty) draftSave(); else draftNow(); });
  doc.addEventListener('visibilitychange', function () { if (doc.hidden) { if (S.open && S.dirty) draftSave(); else draftNow(); } });

  /* ---------- сохранить и распорядиться листком ---------- */
  function png() {              // картинка листка: бумага и чернила, без фактуры; слишком тяжёлая — уменьшается
    return new Promise(function (res) {
      function out(c, again) {
        c.toBlob(function (b) {
          if (b && b.size > MAX_BYTES && again) {
            var small = doc.createElement('canvas');
            small.width = Math.round(c.width * 0.7); small.height = Math.round(c.height * 0.7);
            small.getContext('2d').drawImage(c, 0, 0, small.width, small.height);
            out(small, false);
          } else res(b);
        }, 'image/png');
      }
      out(cv, true);
    });
  }
  function thumb() {            // маленькая копия рисунка для листочка на экране
    var k = 360 / Math.max(S.w, S.h), c = doc.createElement('canvas');
    c.width = Math.round(S.w * k); c.height = Math.round(S.h * k);
    c.getContext('2d').drawImage(cv, 0, 0, c.width, c.height);
    try { return c.toDataURL('image/png'); } catch (e) { return ''; }
  }
  function known(id) { return ((S.list || {}).mine || []).filter(function (s) { return s.id === id; })[0] || null; }
  function merge(sk) {          // свежие сведения о листке — в стопку
    if (!S.list) return;
    var i = -1; S.list.mine.forEach(function (s, n) { if (s.id === sk.id) i = n; });
    if (i >= 0) S.list.mine.splice(i, 1);
    S.list.mine.unshift(sk);
  }
  function save(quiet) {        // → Promise<листок или null>; чистый лист не сохраняется
    if (act) finish();
    var n = S.note;
    if (!n) return Promise.resolve(null);
    if (empty()) { if (!quiet) toast('info', 'Листок чистый — сначала нарисуйте что-нибудь.'); return Promise.resolve(null); }
    if (S.id && !S.dirty) return Promise.resolve(known(S.id) || {id: S.id});
    if (n.saving) return n.saving;
    var cid = S.cid, sid = S.id, ver = S.ver;
    noteShape();
    n.thumb = thumb(); paintNote(n);
    n.saving = png().then(function (blob) {
      if (!blob) return {ok: false, error: 'Браузер не смог собрать картинку.'};
      var data = {image: {blob: blob, name: 'sheet.png'}};
      if (sid) data.id = sid;
      return post('/campaign/' + cid + '/sketches', data);
    }).then(function (j) {
      n.saving = null;
      if (!j.ok) {
        if (S.note === n) draftSave();
        paint(); toast('error', (j.error || 'Листок не сохранился.') + ' Рисунок остался на этом устройстве.', 8000);
        return null;
      }
      n.id = j.sketch.id; n.src = j.sketch.src;
      if (S.note === n) {
        S.id = j.sketch.id; S.dirty = S.ver !== ver;
        if (!S.dirty) { n.draft = false; mem(dataKey(n), null); }
      } else { n.draft = false; mem(dataKey(n), null); }
      storeNotes(); merge(j.sketch); paint();
      return j.sketch;
    });
    paint();
    return n.saving;
  }
  function toMaterial() {
    save().then(function (s) {
      if (!s) return;
      post('/sketch/' + s.id, {action: 'material'}).then(function (j) {
        if (!j.ok) { toast('error', j.error); return; }
        toast('ok', 'Добавлено в материалы: «' + j.title + '». Показать его можно со страницы «Отряд».', 7000);
      });
    });
  }

  /* ---------- список с сервера: свои листки ---------- */
  var listing = null;
  function refresh() {
    var cid = S.cid;
    if (!cid) return Promise.resolve(null);
    if (listing && listing.cid === cid) return listing.p;
    var p = fetch('/campaign/' + cid + '/sketches', {credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json(); })
      .then(function (j) {
        listing = null;
        if (!j || !j.ok || S.cid !== cid) return null;
        S.list = j; S.admin = !!j.admin; S.uid = j.uid;
        if (S.open && S.id && !known(S.id) && !(S.note && S.note.saving)) {      // листок выбросили с другого устройства
          S.id = null; S.dirty = !empty();
          if (S.note) S.note.id = null;
        }
        if (ready) sync(j);
        paint();
        return j;
      }).catch(function () { listing = null; return null; });
    listing = {cid: cid, p: p};
    return p;
  }

  /* ---------- кнопки листа ---------- */
  function paint() {
    if (!pad || !S.open) return;
    var none = empty(), saving = busy();
    paintInks(); paintBrushes(); paintDot();
    q('[data-sk=eraser]').setAttribute('aria-pressed', String(S.eraser));
    q('[data-sk=undo]').disabled = !S.strokes.length;
    q('[data-sk=crumple]').disabled = saving || tossing;
    var pen = q('[data-sk=pen]'); pen.hidden = !S.penSeen; pen.setAttribute('aria-pressed', String(S.penOnly));
    q('.sk-more').hidden = !S.admin;          // в «⋯» только «в материалы» — это у Мастера
    q('[data-sk=material]').disabled = saving || none;
    q('.sk-state').textContent = saving ? 'сохраняю…' : none ? 'чистый лист' : (S.dirty || !S.id) ? 'сохранится по «Готово»' : 'сохранён';
    pad.classList.toggle('sk-rub', S.eraser);
  }
  // цвет: свой — из пикера; четыре последних выбранных помнит браузер; нажатие на них порядок не меняет
  function useColor(c, remember) {
    if (!isHex(c)) return;
    S.color = c; S.eraser = false;
    if (remember && S.recent.indexOf(c) < 0) S.recent = [c].concat(S.recent).slice(0, 4);
    mem('sk-colors', JSON.stringify({cur: c, recent: S.recent}));
    paint();
  }
  function inkName(c) { var i = colors.inks.indexOf(c); return i >= 0 ? INK_NAMES[i] : 'Цвет ' + c; }
  function paintInks() {
    pad.querySelectorAll('.sk-ink').forEach(function (b) {
      var c = S.recent[+b.getAttribute('data-ink')] || '';
      b.hidden = !c;
      if (!c) return;
      b.querySelector('i').style.setProperty('--c', c);
      b.setAttribute('aria-label', inkName(c)); b.title = inkName(c);
      b.setAttribute('aria-pressed', String(!S.eraser && c === S.color));
    });
    var pick = q('.sk-color');
    q('.sk-pick i').style.setProperty('--c', S.color);
    if (doc.activeElement !== pick && pick.value !== S.color) pick.value = S.color;
  }
  var brushSig = '';
  function paintBrushes() {      // кнопки кистей: нажата выбранная; на каждой — образец мазка нынешним цветом
    pad.querySelectorAll('[data-brush]').forEach(function (b) { b.setAttribute('aria-pressed', String(!S.eraser && b.getAttribute('data-brush') === S.brush)); });
    if (brushSig === S.color) return;
    brushSig = S.color;
    pad.querySelectorAll('[data-brush] canvas').forEach(function (c) {
      var k = c.parentNode.getAttribute('data-brush'), g = c.getContext('2d'), W = c.width, H = c.height, pts = [];
      g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = 'source-over'; g.globalAlpha = 1;
      g.fillStyle = colors.paper; g.fillRect(0, 0, W, H);
      for (var i = 0; i <= 14; i++) {
        var t = i / 14;
        pts.push(9 + t * (W - 18), H / 2 + Math.sin(t * 6.283) * H * 0.2, 5 * BRUSHES[k].w * (k === 'pen' ? 0.5 + Math.sin(t * 3.1416) : 1));
      }
      drawStroke(g, {c: S.color, t: k, pts: pts});
    });
  }
  function paintDot() {          // кружок у ползунка — линия такой толщины, как ляжет на лист сейчас
    if (!pad) return;
    var range = q('.sk-range'), dot = q('.sk-dot'), k = sheetEl.clientWidth / S.w || 0.4;
    if (+range.value !== S.size) range.value = S.size;
    var d = within(S.size * (S.eraser ? RUB : (BRUSHES[S.brush] || BRUSHES.pen).w) * k, 2, 26);
    dot.style.width = dot.style.height = d.toFixed(1) + 'px';
    dot.style.setProperty('--c', S.eraser ? colors.paper : S.color);
    q('.sk-width').title = 'Толщина линии: ' + S.size;
  }
  function onPad(e) {
    var b = e.target.closest('button'); if (!b || b.disabled) return;
    var more = b.closest('.sk-more'); if (more) more.open = false;
    if (b.hasAttribute('data-ink')) { useColor(S.recent[+b.getAttribute('data-ink')], false); return; }
    if (b.hasAttribute('data-brush')) { S.brush = b.getAttribute('data-brush'); S.eraser = false; mem('sk-brush', S.brush); paint(); return; }
    switch (b.getAttribute('data-sk')) {
      case 'close': case 'done': leave(true); break;
      case 'eraser': S.eraser = !S.eraser; paint(); break;
      case 'undo': undo(); break;
      case 'crumple': crumple(); break;
      case 'pen': S.penOnly = !S.penOnly; mem('sk-pen-only', S.penOnly ? '1' : '0'); paint(); break;
      case 'material': toMaterial(); break;
    }
  }

  /* ---------- открыть листочек для рисования и свернуть обратно ---------- */
  function edit(n) {
    if (!n) return;
    if (!pad) build();
    if (S.open && S.note === n) return;
    if (S.open) { leave(false); }
    stopGlide(n);
    S.note = n; S.cid = String(n.cid); S.open = true; S.loading = false;
    pad.hidden = false;
    root.classList.add('sk-on'); mode();
    var src = (n.draft && mem(dataKey(n))) || n.src || '';
    setSheet(n.id || null, n.w, n.h, null);
    if (src) {
      S.loading = true; paint();
      image(src).then(function (img) {
        if (S.note !== n) return;
        S.loading = false;
        setSheet(n.id || null, img.naturalWidth || n.w, img.naturalHeight || n.h, img);
        S.dirty = !!n.draft; paint();
      }).catch(function () {
        if (S.note !== n) return;
        S.loading = false; paint();
        toast('error', 'Не получилось открыть рисунок этого листочка.');
      });
    }
    sizePad(); placePad(n);
    if (!src) follow();             // новый чистый лист — сразу по месту (на телефоне — во весь экран)
    var small = n.el ? n.el.getBoundingClientRect() : null;
    if (n.el) n.el.classList.add('sk-editing');
    flip(small, pad.getBoundingClientRect(), false);
    paint(); fit();
    refresh();
    setTimeout(function () { if (S.open && S.note === n) { try { q('.sk-x').focus({preventScroll: true}); } catch (e) { /* ничего */ } } }, 0);
  }
  function leave(anim) {        // свернуть лист в его листочек; нарисованное сохраняется
    if (!pad || !S.open) return;
    if (act) finish();
    var n = S.note;
    noteShape();
    if (n && S.dirty && !empty()) { draftSave(); save(true); }
    else if (n && empty() && !S.id) clearDraft(n);
    S.open = false;
    var m = pad.querySelector('.sk-more[open]'); if (m) m.open = false;
    function gone() {
      if (S.open) return;           // пока лист сворачивался, открыли другой листочек
      pad.hidden = true;
      root.classList.remove('sk-on', 'sk-full');
      if (n && n.el) n.el.classList.remove('sk-editing');
    }
    if (n && n.el) n.el.classList.remove('sk-editing');
    if (anim && n && n.el && n.el.isConnected) {
      n.el.classList.add('sk-editing');
      flip(n.el.getBoundingClientRect(), pad.getBoundingClientRect(), true, gone);
    } else gone();
    if (n && n.el && n.el.isConnected) { try { n.el.querySelector('.sk-note-paper').focus({preventScroll: true}); } catch (e) { /* ничего */ } }
  }
  function close() { leave(true); }

  /* ================= листочки на экране и кружок с кистью ================= */
  // Листочки на экране — это свои сохранённые листки кампании и ещё не сохранённые на этом устройстве. Где лежит каждый,
  // помнит браузер (localStorage 'sk-notes'); нарисованное, но не сохранённое — там же, отдельным ключом на листочек.
  var notes = [], fab = null, started = false, ready = false, readyP = null, holdFab = null, grab = null, sizing = null;
  function allNotes() { try { return JSON.parse(mem('sk-notes') || '[]') || []; } catch (e) { return []; } }
  function dataKey(n) { return 'sk-note-data:' + n.k; }
  function ours(n) { return String(n.cid) === String(S.cid) && (!n.uid || !S.uid || n.uid === S.uid); }
  function storeNotes() {
    if (!ready || !S.cid) return;
    mem('sk-notes', JSON.stringify(allNotes().filter(function (n) { return !ours(n); }).concat(notes.map(function (n) {
      return {k: n.k, cid: n.cid, id: n.id || null, uid: S.uid || n.uid || null, x: Math.round(n.x), y: Math.round(n.y), L: Math.round(noteLong(n)), w: n.w, h: n.h,
              rot: Math.round((n.rot || 0) * 10) / 10, src: n.src || '', draft: !!n.draft};
    }))));
  }
  function limit() { return (S.list && S.list.limit) || LIMIT; }
  function phone() { return window.innerWidth < 600; }
  function noteLong(n) { return within(n.L || NOTE_OLD[n.s || 0] || NOTE_DEF, NOTE_MIN, NOTE_MAX); }
  function noteCap() {          // самый большой листочек, который помещается в окне вместе с крестиком сбоку
    var bar = parseFloat(getComputedStyle(root).getPropertyValue('--ly-bar')) || 0;
    return Math.max(NOTE_MIN, Math.min(window.innerWidth - 40, window.innerHeight - bar - 40));
  }
  function noteSize(n) {
    var long = Math.min(noteLong(n) * (phone() ? PHONE : 1), noteCap()), r = n.w / n.h;
    return r >= 1 ? [Math.round(long), Math.round(long / r)] : [Math.round(long * r), Math.round(long)];
  }
  function bounds(n) {          // где листочек может лежать: в окне, не на нижней панели телефона; крестик сбоку не уходит за край
    var sz = noteSize(n), bar = parseFloat(getComputedStyle(root).getPropertyValue('--ly-bar')) || 0;
    return [6, 16, Math.max(6, window.innerWidth - sz[0] - 20), Math.max(16, window.innerHeight - bar - sz[1] - 6)];
  }
  function placeNote(n) {
    if (!n.el) return;
    var sz = noteSize(n);
    n.el.style.width = sz[0] + 'px'; n.el.style.height = sz[1] + 'px';
    n.el.style.transform = 'translate(' + Math.round(n.x) + 'px,' + Math.round(n.y) + 'px) rotate(' + ((n.rot || 0) + (n.tilt || 0)).toFixed(2) + 'deg) scale(' + (n.scale || 1) + ')';
  }
  function settle(n) {          // листочек ложится: в пределах окна, ровно со своим наклоном
    var b = bounds(n);
    n.x = within(n.x, b[0], b[2]); n.y = within(n.y, b[1], b[3]); n.tilt = 0; n.scale = 1;
    placeNote(n); storeNotes();
  }
  function paintNote(n) {
    if (!n.el) return;
    var img = n.el.querySelector('img'), src = n.thumb || (n.draft && mem(dataKey(n))) || n.src || '';
    if (src && img.getAttribute('src') !== src) img.src = src;
    img.hidden = !src;
    n.el.classList.toggle('sk-unsaved', !!n.draft);
  }
  function makeNote(n) {
    var el = doc.createElement('div');
    el.className = 'sk-note'; el.dataset.k = n.k;
    el.innerHTML = '<div class="sk-note-paper" role="button" tabindex="0" aria-label="Листочек: нажмите, чтобы рисовать; перетащите, чтобы переложить; ' +
          'потяните за край или уголок — больше или меньше (клавиши плюс и минус)">' +
        '<img alt="" hidden draggable="false"><i class="sk-grain" aria-hidden="true"></i></div>' +
      '<i class="sk-note-edge" data-edge="r" aria-hidden="true"></i><i class="sk-note-edge" data-edge="b" aria-hidden="true"></i>' +
      '<i class="sk-note-grip" data-edge="c" aria-hidden="true" title="Потяните — листочек станет больше или меньше"></i>' +
      '<button type="button" class="sk-note-x" aria-label="Выбросить листочек" title="Выбросить листочек">×</button>';
    n.el = el;
    doc.body.appendChild(el);
    placeNote(n); paintNote(n);
    el.addEventListener('pointerdown', function (e) { noteDown(n, e); });
    el.addEventListener('dragstart', function (e) { e.preventDefault(); });
    el.addEventListener('contextmenu', function (e) { e.preventDefault(); });
    el.querySelector('.sk-note-x').addEventListener('click', function (e) { e.stopPropagation(); dropNote(n); });
    el.querySelector('.sk-note-paper').addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); edit(n); return; }
      var grow = e.key === '+' || e.key === '=' ? 1.15 : e.key === '-' || e.key === '_' ? 1 / 1.15 : 0;
      if (grow) { e.preventDefault(); n.L = within(noteLong(n) * grow, NOTE_MIN, NOTE_MAX); settle(n); }
    });
    return el;
  }
  function newKey() { return 'n' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6); }
  // новый листочек; o — что о нём уже известно (сохранённый листок, черновик); quiet — листочек пришёл с сервера, без предела
  function spawn(o, quiet) {
    o = o || {};
    if (!ready || !S.cid) return null;
    if (!quiet && notes.length >= limit()) {
      toast('info', 'На экране уже ' + notes.length + ' листочков — больше не помещается. Выбросьте ненужный крестиком сбоку.', 6000);
      return null;
    }
    var d = [SHEET, SHEET];
    var n = {k: newKey(), cid: S.cid, id: o.id || null, uid: S.uid || null, L: NOTE_DEF, w: o.w || d[0], h: o.h || d[1],
             rot: Math.round((Math.random() * 8 - 4) * 10) / 10, src: o.src || '', draft: !!o.draft, x: 0, y: 0};
    notes.push(n);
    var spot = nearFab(n);
    n.x = spot[0]; n.y = spot[1];
    makeNote(n); settle(n);
    return n;
  }
  function nearFab(n) {         // рядом с кружком; следующие — чуть выше и правее, чтобы не легли один на другой
    var sz = noteSize(n), r = fab && fab.isConnected && fab.getClientRects().length ? fab.getBoundingClientRect()
      : {left: 12, right: 64, top: window.innerHeight - 80, bottom: window.innerHeight - 28, width: 52, height: 52};
    var k = (notes.length - 1) % 6;
    return [r.right + 16 + k * 24, r.bottom - sz[1] - 4 - k * 30];
  }
  function fly(n, from) {       // листочек вылетает из кружка (или оттуда, где его держали) и ложится рядом
    if (calm() || !n.el || !n.el.animate || !fab) return;
    var r = fab.getBoundingClientRect(), sz = noteSize(n);
    var fx = r.left + r.width / 2 - sz[0] / 2, fy = r.top + r.height / 2 - sz[1] / 2;
    var mid = 'translate(' + Math.round((fx + n.x) / 2) + 'px,' + Math.round(Math.min(fy, n.y) - 40) + 'px) rotate(' + (n.rot - 12) + 'deg) scale(.8)';
    n.el.animate([{transform: from || 'translate(' + fx + 'px,' + fy + 'px) rotate(-30deg) scale(.15)', opacity: from ? 1 : 0.3},
                  {transform: mid, opacity: 1, offset: 0.55}, {transform: n.el.style.transform, opacity: 1}],
                 {duration: 460, easing: 'cubic-bezier(.25, .9, .3, 1.15)'});
  }
  function removeNote(n, anim) {
    notes = notes.filter(function (x) { return x !== n; });
    mem(dataKey(n), null); storeNotes();
    stopGlide(n);
    var el = n.el; n.el = null;
    if (el) {
      if (anim && !calm()) { el.classList.add('sk-gone'); setTimeout(function () { el.remove(); }, 260); }
      else el.remove();
    }
  }
  function dropNote(n) {
    if (S.open && S.note === n) { crumple(); return; }
    if (n.saving) { toast('info', 'Листочек ещё сохраняется — подождите секунду.'); return; }
    var drawn = !!(n.id || n.draft);
    ask(drawn ? 'Выбросить этот листочек? Рисунок пропадёт.' : 'Выбросить пустой листочек?', 'Выбросить').then(function (ok) {
      if (!ok) return;
      (n.id ? post('/sketch/' + n.id, {action: 'delete'}) : Promise.resolve({ok: true})).then(function (j) {
        if (!j.ok && !j.gone) { toast('error', j.error); return; }
        removeNote(n, true);
        if (n.id) refresh();
      });
    });
  }
  // сверка с сервером: листок, сохранённый с другого устройства, появляется рядом с кружком; выброшенный там — пропадает здесь
  function sync(j) {
    var byId = {};
    j.mine.forEach(function (s) { byId[s.id] = s; });
    notes.slice().forEach(function (n) {
      if (!n.id || byId[n.id] || n.saving) return;
      if (n.draft || (S.open && S.note === n)) n.id = null;        // нарисованное здесь не теряем: сохранится заново
      else removeNote(n, false);
    });
    j.mine.slice().reverse().forEach(function (s) {
      var n = notes.filter(function (x) { return x.id === s.id; })[0];
      if (!n) { spawn({id: s.id, w: s.w, h: s.h, src: s.src}, true); return; }
      if (n.src !== s.src && !n.draft && !n.saving && !(S.open && S.note === n)) { n.src = s.src; n.thumb = ''; n.w = s.w; n.h = s.h; settle(n); paintNote(n); }
    });
    storeNotes();
  }

  /* ---------- таскать и бросать ---------- */
  function velocity(g) {
    var a = g.pts[0], b = g.pts[g.pts.length - 1], dt = b[0] - a[0];
    if (dt < 12) return [0, 0];
    var vx = (b[1] - a[1]) / dt, vy = (b[2] - a[2]) / dt, v = Math.sqrt(vx * vx + vy * vy), cap = 2.4;
    if (v > cap) { vx *= cap / v; vy *= cap / v; }
    return [vx, vy];
  }
  function stopGlide(n) { if (n.anim) { cancelAnimationFrame(n.anim); n.anim = 0; } }
  function glide(n, vx, vy) {   // брошенный листочек скользит, замедляясь, и мягко отскакивает от краёв окна
    var last = performance.now();
    function step(t) {
      if (!n.el) { n.anim = 0; return; }
      var dt = Math.min(32, t - last); last = t;
      n.x += vx * dt; n.y += vy * dt;
      var b = bounds(n);
      if (n.x < b[0]) { n.x = b[0]; vx = -vx * 0.35; } else if (n.x > b[2]) { n.x = b[2]; vx = -vx * 0.35; }
      if (n.y < b[1]) { n.y = b[1]; vy = -vy * 0.35; } else if (n.y > b[3]) { n.y = b[3]; vy = -vy * 0.35; }
      var f = Math.pow(0.993, dt); vx *= f; vy *= f;
      n.tilt = (n.tilt || 0) * Math.pow(0.992, dt);
      placeNote(n);
      if (Math.sqrt(vx * vx + vy * vy) < 0.03) { n.anim = 0; settle(n); return; }
      n.anim = requestAnimationFrame(step);
    }
    n.anim = requestAnimationFrame(step);
  }
  function grabStart(n, e, o) {
    stopGlide(n);
    grab = {n: n, id: e.pointerId, x0: o.x0 != null ? o.x0 : e.clientX, y0: o.y0 != null ? o.y0 : e.clientY, dx: o.dx, dy: o.dy,
            pts: [[performance.now(), e.clientX, e.clientY]], fab: !!o.fab, held: !!o.held, s0: o.s0 || 0.3, moved: !!o.moved};
    n.el.classList.add('sk-grab');
  }
  function noteDown(n, e) {
    if (e.target.closest('.sk-note-x') || (e.pointerType === 'mouse' && e.button !== 0) || grab || sizing) return;
    e.preventDefault();
    try { n.el.setPointerCapture(e.pointerId); } catch (x) { /* ничего */ }
    var edge = e.target.closest('[data-edge]');
    if (edge) { sizeStart(n, e, edge.getAttribute('data-edge')); return; }
    grabStart(n, e, {dx: e.clientX - n.x, dy: e.clientY - n.y});
  }
  /* ---------- больше или меньше: листочек тянут за правый край, нижний край или уголок; форма та же ---------- */
  function sizeStart(n, e, edge) {
    stopGlide(n);
    var sz = noteSize(n);
    sizing = {n: n, id: e.pointerId, edge: edge, w: sz[0], h: sz[1], ox: n.x + sz[0] - e.clientX, oy: n.y + sz[1] - e.clientY};
    n.el.classList.add('sk-sizing');
  }
  function sizeMove(e) {
    var z = sizing, n = z.n, px = e.clientX + z.ox - n.x, py = e.clientY + z.oy - n.y;
    var k = z.edge === 'r' ? px / z.w : z.edge === 'b' ? py / z.h : (px * z.w + py * z.h) / (z.w * z.w + z.h * z.h);
    n.L = within(Math.min(Math.max(z.w, z.h) * k, noteCap()) / (phone() ? PHONE : 1), NOTE_MIN, NOTE_MAX);
    placeNote(n);
  }
  function sizeEnd() {
    var n = sizing.n; sizing = null;
    if (n.el) { n.el.classList.remove('sk-sizing'); settle(n); }
  }
  function grabMove(e) {
    if (sizing && e.pointerId === sizing.id) { e.preventDefault(); sizeMove(e); return; }
    if (holdFab && e.pointerId === holdFab.id && !grab) {          // кружок зажали и сразу повели — листочек вытягивается из него
      holdFab.cx = e.clientX; holdFab.cy = e.clientY;
      if (Math.hypot(e.clientX - holdFab.x, e.clientY - holdFab.y) < 8) return;
      var hold = holdFab; holdFab = null; clearTimeout(hold.t);
      fab.classList.remove('sk-press');
      var n = spawn({});
      if (!n) return;
      var sz = noteSize(n);
      n.x = e.clientX - sz[0] / 2; n.y = e.clientY - sz[1] / 2; n.scale = 0.3;
      placeNote(n);
      grabStart(n, e, {dx: sz[0] / 2, dy: sz[1] / 2, fab: true, moved: true, x0: hold.x, y0: hold.y});
    }
    if (!grab || e.pointerId !== grab.id) return;
    var g = grab, m = g.n;
    if (!g.moved) {
      if (Math.hypot(e.clientX - g.x0, e.clientY - g.y0) < 6) return;
      g.moved = true;
    }
    e.preventDefault();
    var t = performance.now();
    g.pts.push([t, e.clientX, e.clientY]);
    while (g.pts.length > 2 && t - g.pts[0][0] > 110) g.pts.shift();
    m.x = e.clientX - g.dx; m.y = e.clientY - g.dy;
    if (g.fab) m.scale = Math.min(1, g.s0 + Math.hypot(e.clientX - g.x0, e.clientY - g.y0) / 140);      // вытягивается: растёт по мере того, как его ведут
    if (!calm()) { var v = velocity(g); m.tilt = (m.tilt || 0) * 0.7 + within(v[0] * 9, -14, 14) * 0.3; }
    placeNote(m);
  }
  function grabEnd(e) {
    if (sizing && e.pointerId === sizing.id) { sizeEnd(); return; }
    if (holdFab && e.pointerId === holdFab.id) {                  // кружок только нажали — подсказка: листочек достают, зажав кружок
      clearTimeout(holdFab.t); holdFab = null; fab.classList.remove('sk-press');
      if (e.type === 'pointerup') showTip();
      return;
    }
    if (!grab || e.pointerId !== grab.id) return;
    var g = grab, m = g.n; grab = null;
    if (!m.el) return;
    m.el.classList.remove('sk-grab');
    if (m.el.nextElementSibling && m.el.nextElementSibling.classList.contains('sk-note')) doc.body.appendChild(m.el);    // взятый — поверх других листочков
    if (!g.moved) {
      if (g.held) {                 // кружок подержали и отпустили, не уводя: листочек ложится рядом с кружком
        var from = m.el.style.transform, spot = nearFab(m);
        m.x = spot[0]; m.y = spot[1]; m.scale = 1; m.tilt = 0; settle(m); fly(m, from);
        return;
      }
      m.scale = 1; m.tilt = 0; placeNote(m);
      if (e.type === 'pointerup' && !g.fab) edit(m);
      return;
    }
    m.scale = 1;
    var v = velocity(g);
    if (e.type !== 'pointerup' || calm() || performance.now() - g.pts[g.pts.length - 1][0] > 90 || Math.sqrt(v[0] * v[0] + v[1] * v[1]) < 0.25) settle(m);
    else glide(m, v[0], v[1]);
  }
  window.addEventListener('pointermove', grabMove, {passive: false});
  window.addEventListener('pointerup', grabEnd);
  window.addEventListener('pointercancel', grabEnd);
  window.addEventListener('resize', function () { notes.forEach(function (n) { if (!n.anim) settle(n); }); });

  function popOut() {            // кружок держат — из него выглядывает листочек и идёт за пальцем; отпустили — ложится рядом
    var hold = holdFab;
    if (!hold || grab) return;
    holdFab = null; fab.classList.remove('sk-press');
    var n = spawn({});
    if (!n) return;
    var sz = noteSize(n), r = fab.getBoundingClientRect(), x = hold.cx, y = hold.cy;
    n.x = r.right + 6 - sz[0] / 2; n.y = r.top - 6 - sz[1] / 2; n.scale = 0.4; n.tilt = -8;
    placeNote(n);
    if (!calm() && n.el.animate) {
      n.el.animate([{transform: 'translate(' + Math.round(r.left + r.width / 2 - sz[0] / 2) + 'px,' + Math.round(r.top + r.height / 2 - sz[1] / 2) + 'px) rotate(-24deg) scale(.1)'},
                    {transform: n.el.style.transform}], {duration: 180, easing: 'cubic-bezier(.2, .9, .3, 1.3)'});
    }
    grabStart(n, {pointerId: hold.id, clientX: x, clientY: y}, {dx: x - n.x, dy: y - n.y, fab: true, held: true, s0: 0.4, x0: x, y0: y});
    try { if (navigator.vibrate) navigator.vibrate(8); } catch (e) { /* ничего */ }
  }
  var tipT = 0;
  function showTip() {          // кружок просто нажали: подсказка рядом с ним, кисть покачивается
    var t = fab.querySelector('.sk-fab-tip');
    if (!t) {
      t = doc.createElement('span'); t.className = 'sk-fab-tip'; t.setAttribute('aria-hidden', 'true');
      t.textContent = 'Зажмите кружок и вытяните листочек';
      fab.appendChild(t);
    }
    fab.classList.remove('sk-nudge'); void fab.offsetWidth;
    fab.classList.add('sk-tip-on');
    if (!calm()) fab.classList.add('sk-nudge');
    clearTimeout(tipT); tipT = setTimeout(hideTip, 2600);
  }
  function hideTip() { clearTimeout(tipT); if (fab) fab.classList.remove('sk-tip-on', 'sk-nudge'); }
  function buildFab() {
    fab = doc.createElement('button');
    fab.type = 'button'; fab.className = 'sk-fab';
    fab.setAttribute('aria-label', 'Новый листочек для рисования'); fab.title = 'Зажмите и вытяните новый листочек';
    fab.innerHTML = BRUSH;
    fab.addEventListener('pointerdown', function (e) {
      if ((e.pointerType === 'mouse' && e.button !== 0) || grab || sizing) return;
      e.preventDefault();
      try { fab.setPointerCapture(e.pointerId); } catch (x) { /* ничего */ }
      hideTip();
      clearTimeout(holdFab && holdFab.t);
      holdFab = {id: e.pointerId, x: e.clientX, y: e.clientY, cx: e.clientX, cy: e.clientY, t: setTimeout(popOut, HOLD_MS)};
      fab.classList.add('sk-press');
    });
    fab.addEventListener('keydown', function (e) {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      e.preventDefault();
      var n = spawn({});
      if (n) { fly(n); try { n.el.querySelector('.sk-note-paper').focus({preventScroll: true}); } catch (x) { /* ничего */ } }
    });
    fab.addEventListener('contextmenu', function (e) { e.preventDefault(); });
    var dock = LY.dock ? LY.dock() : doc.body;
    dock.insertBefore(fab, dock.firstChild);            // снизу колонки значков: другие значки угла встают над кружком
    if (LY.layout) LY.layout();
  }

  // кампания листочков: на её страницах — она; на общих страницах — последняя открытая, если человек в ней состоит
  function contextCid(j) {
    var own = cfg().cid, last = mem('sk-cid'), v = (j && j.v) || {};
    if (own) return String(own);
    if (last && v[last] !== undefined) return last;
    var ids = Object.keys(v);
    return ids.length === 1 ? ids[0] : null;
  }
  function startNotes(cid) {
    started = true;
    S.cid = String(cid);
    if (cfg().cid) mem('sk-cid', String(cfg().cid));
    readyP = refresh().then(function (j) {
      if (!j) { started = false; return false; }      // список листков не пришёл (нет связи, не участник) — кружка нет; попробуем при следующем опросе
      ready = true;
      notes = allNotes().filter(ours);
      notes.forEach(function (n) { n.uid = S.uid; });
      var old = null;                   // несохранённый рисунок прежнего листка (до листочков) становится листочком
      try { old = JSON.parse(mem('sk-draft:' + S.cid) || 'null'); } catch (e) { old = null; }
      mem('sk-draft:' + S.cid, null);
      buildFab();
      notes.forEach(function (n) { makeNote(n); settle(n); });
      if (old && old.data && /^data:image\/png;base64,/.test(old.data) && (!old.name || old.name === j.name)) {
        var n = spawn({w: old.w, h: old.h, draft: true}, true);
        if (n) { mem(dataKey(n), old.data); paintNote(n); storeNotes(); }
      }
      sync(j);
      return true;
    });
    return readyP;
  }
  // кнопки «Листок для рисования» на «Отряде» и в журнале: новый листочек — и сразу рисовать
  function open(cid) {
    cid = String(cid || cfg().cid || '');
    if (!cid) return;
    (started ? readyP : startNotes(cid)).then(function (ok) {
      if (!ok || String(S.cid) !== cid) { if (!ok) toast('error', 'Листок не открылся — нет связи с сайтом.'); return; }
      var n = spawn({});
      if (n) { fly(n); edit(n); }
    });
  }

  /* ================= опрос /live: кампания листочков и ход своего героя ================= */
  var myTurn = false;
  function update(sk, j) {
    var turn = !!j && (j.turns || []).some(function (t) { return t.mine; });
    if (turn && !myTurn && S.open && full()) toast('info', 'Ваш ход! Листок можно свернуть — рисунок не пропадёт.', 6000);
    if (j) myTurn = turn;
  }
  doc.addEventListener('live-data', function (e) {
    var j = e.detail || {};
    if (!started) { var cid = contextCid(j); if (cid) startNotes(cid); }
    update(j.sketch, j);
  });
  doc.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-sketch-open]');
    if (b) { e.preventDefault(); open(b.getAttribute('data-sketch-open')); }
  });

  window.Sketchpad = {open: open, close: close, update: update};
})();
