/* Поле (виртуальный стол) — клиент: состояние, опрос дельт, отрисовка фишек и сетки, камера, указки, полоса ходов.
   Работает в трёх режимах (data-mode у [data-vtt]): gm — Мастер (инструменты добавляет static/vtt-tools.js),
   player — игрок (только смотрит, «Как на ТВ», указка долгим нажатием), tv — экран телевизора (без интерфейса).
   Шаблоны: templates/vtt_field.html, templates/_tv_body.html. Сервер: turntables/vtt.py. Масштаб и сдвиг — static/panzoom.js.
   Координаты — пиксели исходной картинки; у Мастера вокруг картинки «закулисье» шириной 10 клеток. */
(function () {
  'use strict';
  var SIZES = {tiny: .5, small: 1, medium: 1, large: 2, huge: 3, gargantuan: 4};
  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('fx-reduced'); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function icBase() { var u = document.querySelector('svg use[href*="icons.svg"]'); return u ? u.getAttribute('href').split('#')[0] : '/static/icons.svg'; }
  var ICONS = null;
  function ic(name) { ICONS = ICONS || icBase(); return '<svg class="ic" aria-hidden="true"><use href="' + ICONS + '#' + name + '"></use></svg>'; }
  function toast(kind, text) { if (window.Toast && Toast[kind]) Toast[kind](text); }

  /* ---------- чистые расчёты (их же проверяет tests/vtt_state.cjs) ---------- */
  function snapPoint(grid, x, y, size) {
    if (grid.type === 'none') return {x: x, y: y};
    var n = SIZES[size] || 1, px = grid.px, py = grid.py || grid.px;
    if (n < 1) return {x: grid.ox + (Math.floor((x - grid.ox) / (px / 2)) + .5) * px / 2, y: grid.oy + (Math.floor((y - grid.oy) / (py / 2)) + .5) * py / 2};
    if (Math.round(n) % 2) return {x: grid.ox + (Math.floor((x - grid.ox) / px) + .5) * px, y: grid.oy + (Math.floor((y - grid.oy) / py) + .5) * py};
    return {x: grid.ox + Math.round((x - grid.ox) / px) * px, y: grid.oy + Math.round((y - grid.oy) / py) * py};
  }
  /* применяет ответ сервера к состоянию; возвращает, что изменилось: {added, changed, removed, full} */
  function mergeState(S, j) {
    var out = {added: [], changed: [], removed: [], full: !!j.full};
    if (j.full) {
      var keep = {};
      (j.tokens || []).forEach(function (t) { keep[t.id] = 1; (S.tokens[t.id] ? out.changed : out.added).push(t.id); S.tokens[t.id] = t; });
      Object.keys(S.tokens).forEach(function (id) { if (!keep[id]) { delete S.tokens[id]; out.removed.push(+id); } });
    } else {
      (j.tokens || []).forEach(function (t) { (S.tokens[t.id] ? out.changed : out.added).push(t.id); S.tokens[t.id] = t; });
      (j.gone || []).forEach(function (id) { if (S.tokens[id]) { delete S.tokens[id]; out.removed.push(id); } });
      if (j.live) Object.keys(j.live).forEach(function (id) {
        var n = +id;
        if (out.changed.indexOf(n) < 0 && out.added.indexOf(n) < 0) (S.tokens[id] ? out.changed : out.added).push(n);
        S.tokens[id] = j.live[id];
      });
    }
    if ('combat' in j) S.combat = j.combat;
    if (j.field) S.field = j.field;
    if (j.tv) S.tv = j.tv;
    ['rev', 'lv', 'pg', 'sr', 'rl', 'fg', 'terrain', 'rulers', 'requests', 'aoo', 'fog', 'walls', 'doors', 'secrets', 'wseen', 'aoes', 'draws', 'pins', 'mats', 'sounds', 'brks'].forEach(function (k) { if (j[k] != null) S[k] = j[k]; });
    if ('undo' in j) { S.undo = j.undo; S.redo = j.redo; }
    return out;
  }
  /* камера «за ходом»: центр и масштаб так, чтобы клетка была не меньше minCell px, а участники рядом — в кадре */
  function turnCamera(tokens, combat, grid, sw, sh) {
    if (!combat || !combat.turn) return null;
    var cur = null, pts = [];
    Object.keys(tokens).forEach(function (id) { var t = tokens[id]; if (t.key === combat.turn) cur = t; });
    if (!cur) return null;
    var keys = {}; combat.order.forEach(function (o) { keys[o.key] = 1; });
    Object.keys(tokens).forEach(function (id) { var t = tokens[id]; if (keys[t.key]) pts.push(t); });
    var cell = Math.max(64, 72 * sh / 1080), z = cell / grid.px;
    var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    pts.forEach(function (t) { x0 = Math.min(x0, t.x); y0 = Math.min(y0, t.y); x1 = Math.max(x1, t.x); y1 = Math.max(y1, t.y); });
    var m = grid.px * 2;
    if ((x1 - x0 + 2 * m) * z <= sw && (y1 - y0 + 2 * m) * z <= sh) return {x: (x0 + x1) / 2, y: (y0 + y1) / 2, z: z};
    return {x: cur.x, y: cur.y, z: z};
  }
  function distFt(grid, a, b) {
    var dx = Math.abs(Math.floor((a.x - grid.ox) / grid.px) - Math.floor((b.x - grid.ox) / grid.px));
    var dy = Math.abs(Math.floor((a.y - grid.oy) / (grid.py || grid.px)) - Math.floor((b.y - grid.oy) / (grid.py || grid.px)));
    return Math.max(dx, dy) * (grid.ft || 5);
  }
  window.VTT = {snapPoint: snapPoint, mergeState: mergeState, turnCamera: turnCamera, distFt: distFt, SIZES: SIZES, ic: ic, esc: esc};
  if (typeof document === 'undefined' || !document.querySelectorAll) return;

  function init(root) {
    if (root._vtt) return; root._vtt = true;
    var MODE = root.dataset.mode || 'player', GM = MODE === 'gm', TV = MODE === 'tv', AS_TV = root.dataset.as === 'tv';
    var URLS = JSON.parse(root.dataset.urls || '{}'), CSRF = root.dataset.csrf || '';
    var first = JSON.parse(root.querySelector('[data-vtt-json]').textContent);
    var S = {tokens: {}, combat: null, field: first.field, tv: first.tv || {}, rev: 0, lv: 0, pg: 0};
    var stage = root.querySelector('.vtt-stage');
    var f = S.field, PAD = 0, els = {}, sel = {}, listeners = {}, follow = !GM, lastChange = Date.now(), offline = false, fails = 0;
    stage.insertAdjacentHTML('afterbegin',
      '<div class="vtt-world"><div class="vtt-map"><img class="vtt-img" alt="" draggable="false">' +
      '<svg class="vtt-grid" aria-hidden="true"><defs><pattern patternUnits="userSpaceOnUse"><path class="g-dark"/><path class="g-light"/></pattern></defs><rect width="100%" height="100%"/></svg>' +
      '<svg class="vtt-terrain" aria-hidden="true"></svg><canvas class="vtt-fog"></canvas><canvas class="vtt-fogd"></canvas><div class="vtt-tokens"></div><svg class="vtt-lines" aria-hidden="true"></svg><div class="vtt-over"></div></div></div>');
    var world = stage.querySelector('.vtt-world'), map = stage.querySelector('.vtt-map'), img = stage.querySelector('.vtt-img');
    var layer = stage.querySelector('.vtt-tokens'), over = stage.querySelector('.vtt-over'), gridSvg = stage.querySelector('.vtt-grid');
    var pat = gridSvg.querySelector('pattern'), patId = 'vg' + Math.random().toString(36).slice(2, 8);
    pat.id = patId; gridSvg.querySelector('rect').setAttribute('fill', 'url(#' + patId + ')');

    // сцену двигает только камера (transform): браузер не должен прокручивать её сам, когда фокус уходит на фишку или кнопку за краем
    stage.addEventListener('scroll', function () { if (stage.scrollLeft || stage.scrollTop) { stage.scrollLeft = 0; stage.scrollTop = 0; } });
    function emit(ev, a, b) { (listeners[ev] || []).forEach(function (fn) { fn(a, b); }); }
    var api = {root: root, stage: stage, world: world, map: map, layer: layer, over: over, S: S, els: els, sel: sel, mode: MODE, urls: URLS,
      on: function (ev, fn) { (listeners[ev] = listeners[ev] || []).push(fn); }, emit: emit, ic: ic, esc: esc, toast: toast, reduced: reduced};

    /* ---------- поле: размеры, картинка, сетка ---------- */
    var pz = api.pz = PanZoom(stage, world, {w: 1, h: 1, loose: true, minF: .5, maxZ: 8, keys: false, ignore: GM ? '.vtt-ui, .vt, .vtt-over button' : '.vtt-ui, .vt.mine, .vt.own, .vtt-over button',
      canDrag: function (e) { return !api.canPan || api.canPan(e); },
      onApply: function () { onView(); }, onTap: function (e) { tap(e); }, onUser: function () { userMoved(); }, onPast: function (z, x, y, held) { if (api.past) api.past(z, x, y, held); }});
    var localGrid = null, gridHidden = false;
    function grid() { return localGrid || S.field.grid; }
    api.grid = grid;
    api.setLocalGrid = function (g) { localGrid = g; drawGrid(); };
    api.toggleGrid = function () { gridHidden = !gridHidden; drawGrid(); return !gridHidden; };
    function applyField() {
      f = S.field;
      var g = f.grid, pad = GM && !AS_TV ? Math.round(10 * g.px) : 0, old = PAD;
      PAD = pad;
      world.style.width = (f.w + 2 * PAD) + 'px'; world.style.height = (f.h + 2 * PAD) + 'px';
      map.style.left = PAD + 'px'; map.style.top = PAD + 'px'; map.style.width = f.w + 'px'; map.style.height = f.h + 'px';
      gridSvg.setAttribute('viewBox', '0 0 ' + f.w + ' ' + f.h);
      pz.size(f.w + 2 * PAD, f.h + 2 * PAD);
      if (old !== PAD && pz.z) { pz.tx += (old - PAD) * pz.z; pz.ty += (old - PAD) * pz.z; }
      // размытая миниатюра — пока грузится картинка; под туманом её игроку и ТВ не показываем (она открыла бы всю карту)
      if (f.src.thumb && ((GM && !AS_TV) || !first.fog || first.fog.mode === 'none')) map.style.backgroundImage = 'url("' + f.src.thumb + '")';
      root.classList.toggle('vtt-unaligned', GM && f.aligned === false);
      root.classList.toggle('vtt-gridauto', GM && !!f.grid_auto);         // сетку нашёл сайт сам — пусть Мастер проверит
      var t = root.querySelector('[data-vtt-title]'); if (t) t.textContent = f.title;
      drawGrid(); pickImage();
      Object.keys(els).forEach(function (id) { place(els[id], S.tokens[id]); });
      emit('field', f);
    }
    function drawGrid() {
      var g = grid(), show = g.type !== 'none' && (localGrid ? true : g.show) && !gridHidden;
      gridSvg.style.display = show ? '' : 'none';
      if (!show) return;
      var px = g.px, py = g.py || g.px, d;
      if (g.type === 'hex_pointy' || g.type === 'hex_flat') {        // узор из гексов: плитка в один гекс по ширине и три «стороны» по высоте
        var s = px / Math.sqrt(3), flat = g.type === 'hex_flat', w = px, h = 3 * s;
        var P = function (x, y) { return flat ? y.toFixed(2) + ' ' + x.toFixed(2) : x.toFixed(2) + ' ' + y.toFixed(2); };
        d = 'M' + P(0, s / 2) + 'L' + P(w / 2, 0) + 'L' + P(w, s / 2) + 'M' + P(0, s / 2) + 'L' + P(0, 1.5 * s) + 'M' + P(w, s / 2) + 'L' + P(w, 1.5 * s) +
          'M' + P(0, 1.5 * s) + 'L' + P(w / 2, 2 * s) + 'L' + P(w, 1.5 * s) + 'M' + P(w / 2, 2 * s) + 'L' + P(w / 2, 3 * s);
        pat.setAttribute('x', flat ? g.ox - s : g.ox - w / 2); pat.setAttribute('y', flat ? g.oy - w / 2 : g.oy - s);
        pat.setAttribute('width', flat ? h : w); pat.setAttribute('height', flat ? w : h);
      } else {
        pat.setAttribute('x', g.ox); pat.setAttribute('y', g.oy); pat.setAttribute('width', px); pat.setAttribute('height', py);
        d = 'M' + px + ' 0H0V' + py;
      }
      pat.querySelector('.g-dark').setAttribute('d', d); pat.querySelector('.g-light').setAttribute('d', d);
      gridSvg.style.opacity = localGrid ? 1 : Math.min(1, (g.opacity || 25) / 25);
    }
    var curSrc = '', curW = 0, srcOf = '', tilesBox = null, tilesOn = {}, tilesV = '';
    function drawTiles() {            // под туманом игроку и ТВ картинка приходит плитками — только открытыми (turntables/vtt_tiles.py)
      var t = f.tiles;
      if (tilesBox && t && t.v !== tilesV) { tilesBox.remove(); tilesBox = null; tilesOn = {}; }      // картинку поля заменили (план поправили)
      tilesV = t ? t.v : '';
      if (!t) { if (tilesBox) { tilesBox.remove(); tilesBox = null; tilesOn = {}; } return false; }
      if (!tilesBox) { tilesBox = document.createElement('div'); tilesBox.className = 'vtt-tiles'; img.removeAttribute('src'); curSrc = ''; curW = 0; map.insertBefore(tilesBox, img.nextSibling); }
      var kx = f.w / t.w, ky = f.h / t.h;
      t.open.forEach(function (i) {
        if (tilesOn[i]) return; tilesOn[i] = 1;
        var tx = i % t.cols, ty = Math.floor(i / t.cols), el = document.createElement('img');
        el.alt = ''; el.draggable = false; el.decoding = 'async';
        el.style.left = (tx * t.size * kx) + 'px'; el.style.top = (ty * t.size * ky) + 'px';
        el.style.width = (Math.min(t.size, t.w - tx * t.size) * kx + .5) + 'px'; el.style.height = (Math.min(t.size, t.h - ty * t.size) * ky + .5) + 'px';
        el.addEventListener('load', function () { el.classList.add('on'); map.classList.add('loaded'); });
        el.src = t.url + '/' + tx + '/' + ty + '.webp?v=' + t.v;
        tilesBox.appendChild(el);
      });
      map.classList.add('loaded');
      return true;
    }
    function pickImage() {            // экранная копия по нужному числу пикселей; только в сторону улучшения
      if (drawTiles()) return;
      if (srcOf !== f.src.full) { srcOf = f.src.full; curSrc = ''; curW = 0; }          // картинка другая: прежняя уже не «лучше»
      var need = f.w * pz.z * (window.devicePixelRatio || 1), opts = [];
      var scale = Math.max(f.w, f.h);
      if (f.src.s2048) opts.push([f.src.s2048, 2048 * f.w / scale]);
      if (f.src.s4096) opts.push([f.src.s4096, 4096 * f.w / scale]);
      opts.push([f.src.full, f.w]);
      var pick = opts[opts.length - 1];
      for (var i = 0; i < opts.length; i++) if (opts[i][1] >= need * .8) { pick = opts[i]; break; }
      if (pick[0] !== curSrc && pick[1] > curW) { curSrc = pick[0]; curW = pick[1]; img.src = pick[0]; }
    }
    img.addEventListener('load', function () { map.classList.add('loaded'); });
    var viewTimer = null;
    function onView() {
      var cell = grid().px * pz.z;
      world.classList.toggle('names-off', cell < (TV ? 80 : 38));
      world.style.setProperty('--cs', cell.toFixed(1) + 'px');
      world.classList.toggle('tiny-cells', cell < 14);
      clearTimeout(viewTimer); viewTimer = setTimeout(pickImage, 250);
      emit('view', pz);
    }
    api.toMap = function (cx, cy) { var p = pz.toWorld(cx, cy); return {x: p.x - PAD, y: p.y - PAD}; };
    api.flyTo = function (x, y, z, anim) { pz.flyTo(x + PAD, y + PAD, z || pz.z, anim); };
    api.viewRect = function () { var c = pz.center(); return {cx: c.x - PAD, cy: c.y - PAD, w: stage.clientWidth / pz.z, h: stage.clientHeight / pz.z}; };
    api.fit = function (anim) {
      var z = Math.min(stage.clientWidth / f.w, stage.clientHeight / f.h);
      pz.set(z, (stage.clientWidth - f.w * z) / 2 - PAD * z, (stage.clientHeight - f.h * z) / 2 - PAD * z, anim);
    };
    api.snap = function (x, y, size) { var p = window.VTTGeom ? VTTGeom.snap(grid(), x, y, size) : null; return p ? {x: p[0], y: p[1]} : snapPoint(grid(), x, y, size); };

    /* ---------- фишки ---------- */
    function hpPct(l) { return l.max ? Math.max(0, Math.min(100, Math.round(100 * (l.hp || 0) / l.max))) : (l.pct != null ? l.pct : null); }
    function letter(t) { var s = (t.letter || t.name || '?').replace(/[«»"'(]/g, '').trim(); return s ? s[0].toUpperCase() : '?'; }
    function teeth() {
      var d = '';
      [45, 135, 225, 315].forEach(function (a) {
        var r = a * Math.PI / 180, c = Math.cos(r), s = Math.sin(r), p = function (rad, off) { var q = (a + off) * Math.PI / 180; return (50 + rad * Math.cos(q)).toFixed(1) + ' ' + (50 + rad * Math.sin(q)).toFixed(1); };
        d += 'M' + p(45, -11) + 'L' + (50 + 56 * c).toFixed(1) + ' ' + (50 + 56 * s).toFixed(1) + 'L' + p(45, 11) + 'Z';
      });
      return d;
    }
    var TEETH = teeth();
    var AIR = {fly: 'Летит', swim: 'Плывёт', climb: 'Лезет', burrow: 'Под землёй'};       // чем держится не на земле: видно всем
    function airText(t) { return [t.drop ? 'Падает' : AIR[t.air], !t.elev ? '' : t.elev > 0 ? 'высота ' + t.elev + ' фт.' : 'глубина ' + -t.elev + ' фт.'].filter(Boolean).join(', '); }
    function build(t) {
      var l = t.live || {}, pct = hpPct(l), conds = l.conds || [], turn = S.combat && S.combat.map === f.id ? S.combat : null;
      var prone = conds.some(function (c) { return c.k === 'prone'; });
      var cls = 'vt k-' + t.kind + ' s-' + t.side + (t.mine ? ' mine' : '') + (t.own ? ' own' : '') + (t.hidden ? ' hid' : '') + (l.dead ? ' dead' : '') + (l.down && !l.dead ? ' down' : '') +
        (prone && !l.dead ? ' prone' : '') + (sel[t.id] ? ' sel' : '') + (turn && turn.turn === t.key ? ' turn' : '') + (turn && turn.next === t.key && turn.turn !== t.key ? ' next' : '') +
        (t.locked ? ' locked' : '') + (t.tv_hide ? ' notv' : '') + (l.conc ? ' conc' : '') + (l.dodge && !l.dead ? ' dodge' : '') + (AIR[t.air] ? ' air-' + t.air : '') + (t.drop ? ' drop' : '') + (t.on && S.tokens[t.on] ? ' riding' : '') + (t.rider && S.tokens[t.rider] ? ' ridden' : '');
      var h = '<svg class="vt-ring" viewBox="-10 -10 120 120" aria-hidden="true">' +
        '<circle class="vt-turnring" cx="50" cy="50" r="54"/><circle class="vt-nextring" cx="50" cy="50" r="55"/>' +
        '<circle class="vt-halo" cx="50" cy="50" r="46"/>' + (t.side === 'enemy' ? '<path class="vt-teeth" d="' + TEETH + '"/>' : '') +
        '<circle class="vt-side" cx="50" cy="50" r="45"/>' + (t.mine || t.own ? '<circle class="vt-mine" cx="50" cy="50" r="51"/>' : '') +
        (pct != null && !l.dead ? '<circle class="vt-hpbg" cx="50" cy="50" r="38.5"/><circle class="vt-hp' + (pct <= 25 ? ' low' : pct <= 50 ? ' mid' : '') + '" cx="50" cy="50" r="38.5" pathLength="100" stroke-dasharray="' + pct + ' 100" transform="rotate(-90 50 50)"/>' : '') +
        (l.temp ? '<circle class="vt-temp" cx="50" cy="50" r="42" pathLength="100" stroke-dasharray="' + Math.min(100, Math.round(100 * l.temp / (l.max || l.temp))) + ' 100" transform="rotate(-90 50 50)"/>' : '') +
        (l.conc ? '<circle class="vt-concring" cx="50" cy="50" r="51"/>' : '') + '</svg>' +
        '<span class="vt-face" data-l="' + esc(letter(t)) + '">' + (t.img ? '<img src="' + esc(t.img) + '" alt="" draggable="false">' : '<b>' + esc(letter(t)) + '</b>') + '</span>' +
        (t.label ? '<span class="vt-num">' + esc(t.label) + '</span>' : '') +
        (l.dead ? '<span class="vt-skull">' + ic('u-skull') + '</span>' : '') +
        (l.down && !l.dead && l.death ? '<span class="vt-death">' + dots(l.death.s, 'ok') + dots(l.death.f, 'bad') + '</span>' : '') +
        (turn && turn.turn === t.key ? '<span class="vt-flag">' + ic('u-flag') + '</span>' : '') +
        (l.dodge && !l.dead ? '<span class="vt-dodge" title="Уклоняется: атаки по нему с помехой">' + ic('u-shield') + '</span>' : '') +
        (AIR[t.air] || t.elev ? '<span class="vt-air' + (t.elev ? ' high' : '') + '" title="' + esc(airText(t)) + '">' + (AIR[t.air] && !t.drop ? ic('u-' + t.air) : t.elev > 0 && !t.drop ? '↑' : '↓') + (t.elev ? '<b>' + Math.abs(t.elev) + '</b>' : '') + '</span>' : '') +
        '<span class="vt-marks">' + (t.hidden ? ic('u-eye-off') : '') + (t.locked ? ic('u-lock') : '') + (t.tv_hide ? ic('u-tv') : '') + '</span>';
      if (conds.length || l.exh || l.conc) {
        h += '<span class="vt-conds">' + conds.slice(0, 3).map(function (c) { return '<i title="' + esc(c.n) + '">' + ic('c-' + c.k) + '</i>'; }).join('') +
          (conds.length > 3 ? '<i class="more">+' + (conds.length - 3) + '</i>' : '') + (l.exh ? '<i title="Истощение ' + l.exh + '">' + ic('u-exhaustion') + '<sub>' + l.exh + '</sub></i>' : '') +
          (l.conc ? '<i class="cc" title="Концентрация: ' + esc(l.conc) + '">' + ic('u-concentration') + '</i>' : '') + '</span>';
      }
      h += '<span class="vt-name">' + esc(t.name) + (t.mine ? ' <em>Вы</em>' : '') + (l.word && !l.dead ? '<small>' + esc(l.word) + '</small>' : '') + '</span>';
      return {cls: cls, html: h};
    }
    function dots(n, cls) { var s = ''; for (var i = 0; i < 3; i++) s += '<u class="' + (i < n ? cls : '') + '"></u>'; return s; }
    function label(t) {
      var l = t.live || {}, side = {ally: 'союзник', enemy: 'враг', neutral: 'нейтральный'}[t.side] || '';
      return t.name + ', ' + side + (t.of ? ', хозяин: ' + t.of : '') + (l.dead ? ', повержен' : l.word ? ', ' + l.word : l.max ? ', хиты ' + l.hp + ' из ' + l.max : '') + (airText(t) ? ', ' + airText(t).toLowerCase() : '') + (t.hidden ? ', спрятан' : '');
    }
    function place(el, t) {
      if (!el || !t) return;
      var g = S.field.grid, d = (t.cells || 1) * g.px * .88;
      el.style.left = t.x + 'px'; el.style.top = t.y + 'px'; el.style.width = d + 'px'; el.style.height = d + 'px'; el.style.fontSize = (d * .3) + 'px';
      el.style.zIndex = (t.live && t.live.dead ? 1 : 10) + (5 - Math.min(4, Math.round(t.cells || 1))) + (sel[t.id] || t.on && sel[t.on] ? 20 : 0) + (t.elev > 0 ? 6 : 0);
      var on = t.on && S.tokens[t.on];                 // верхом: кружок всадника приподнят над скакуном, чтобы были видны оба
      var held = on && on.clings || [], row = held.length > 1 && t.foe ? (held.indexOf(t.id) - (held.length - 1) / 2) * .45 * (on.cells || 1) * g.px : 0;          // на одном враге держатся двое — рядом, а не друг на друге
      el.style.translate = on ? row.toFixed(1) + 'px ' + (-.3 * (on.cells || 1) * g.px).toFixed(1) + 'px' : '';
    }
    function draw(id, fresh) {
      var t = S.tokens[id], el = els[id];
      if (!t) { if (el) { el.remove(); delete els[id]; } return; }
      if (!el) {
        el = els[id] = document.createElement(GM ? 'button' : 'div');
        if (GM) el.type = 'button';
        el.dataset.id = id;
        if (fresh && !reduced()) el.classList.add('vt-in');
        layer.appendChild(el);
      }
      var b = build(t), keep = (el.classList.contains('vt-in') ? ' vt-in' : '') + (el.classList.contains('dragging') ? ' dragging' : '');
      if (el._html !== b.html) { el.innerHTML = b.html; el._html = b.html; }
      el.className = b.cls + keep;
      el.setAttribute('aria-label', label(t));
      if (!el.classList.contains('dragging')) { place(el, t); delete carried[id]; }
      emit('carry', +id);
    }
    /* где фишка на экране прямо сейчас: её ещё тянут — под пальцем. Вслед за ней ходят ауры и области (static/vtt-aura.js, vtt-aoe.js) */
    var carried = {};
    api.carry = function (id, x, y) { carried[id] = [x, y]; emit('carry', +id, true); };
    api.spot = function (id) { var t = S.tokens[id]; return carried[id] || (t ? [t.x, t.y] : null); };
    api.draw = draw; api.dragged = {};          // что двигали на этом экране: свою фишку вторично по пути не ведём (static/vtt-fx.js)
    api.redrawAll = function () { Object.keys(S.tokens).forEach(function (id) { draw(id); }); };
    api.select = function (ids, add) {
      var old = Object.keys(sel);
      if (!add) old.forEach(function (id) { delete sel[id]; });
      ids.forEach(function (id) { if (S.tokens[id]) sel[id] = true; });
      old.concat(ids).forEach(function (id) { draw(id); });
      emit('select', Object.keys(sel).map(Number));
    };
    api.selected = function () { return Object.keys(sel).map(Number).filter(function (id) { return S.tokens[id]; }); };

    /* ---------- применение состояния ---------- */
    function apply(j) {
      var hadCombat = S.combat && S.combat.map === f.id ? S.combat.turn : null, oldTv = JSON.stringify(S.tv || {}), oldField = JSON.stringify(S.field);
      var ch = mergeState(S, j);
      if (JSON.stringify(S.field) !== oldField) applyField();
      ch.removed.forEach(function (id) { if (sel[id]) delete sel[id]; draw(id); });
      var turnChanged = ('combat' in j) && ((S.combat && S.combat.map === f.id ? S.combat.turn : null) !== hadCombat);
      if (ch.full || 'combat' in j) api.redrawAll();
      else ch.added.concat(ch.changed).forEach(function (id) { draw(id, ch.added.indexOf(id) >= 0); });
      if (ch.added.length || ch.changed.length || ch.removed.length) lastChange = Date.now();
      if ('combat' in j) renderStrip();
      if (JSON.stringify(S.tv || {}) !== oldTv || turnChanged) applyTv(turnChanged);
      (j.pings || []).forEach(showPing);
      emit('state', ch, j);
      if (cardId != null && !api.hold && !(card && S.tokens[cardId] && card.contains(document.activeElement) && document.activeElement.matches('input'))) { if (S.tokens[cardId]) openCard(S.tokens[cardId]); else closeCard(); }       // карточка показывает свежие хиты и движение
      if (ch.removed.length) emit('select', api.selected());
    }
    api.apply = apply;
    api.farFt = function (a, b) {          // от края до края, с высотой и правилом диагоналей — как считает сервер
      var g = grid(), G = VTTGeom; return G.feet(g, G.gap(g, G.spaceCells(g, a.x, a.y, a.size), G.spaceCells(g, b.x, b.y, b.size), (S.field.rules || {}).diag, G.rise(g, a.elev, a.size, b.elev, b.size)));
    };

    /* ---------- камера: телевизор и «Как на ТВ» у игрока ---------- */
    function camTarget() {
      var v = (S.tv && S.tv.view) || {}, cam = v.camera || 'auto', sw = stage.clientWidth, sh = stage.clientHeight;
      var here = S.combat && S.combat.map === f.id;
      if (cam === 'auto' && here) { var tc = turnCamera(S.tokens, S.combat, S.field.grid, sw, sh); if (tc) return tc; }
      if (v.w && v.h) return {x: v.cx, y: v.cy, z: Math.min(sw / v.w, sh / v.h)};
      if (v.cx != null) return {x: v.cx, y: v.cy, z: pz.z};
      return null;
    }
    function applyTv(turnChanged, instant) {
      var t = S.tv || {};
      root.classList.toggle('vtt-blackout', !!t.blackout && (TV || AS_TV));
      root.classList.toggle('vtt-ontv', !!t.on);
      var chip = root.querySelector('[data-vtt-live]'); if (chip) chip.hidden = !t.on;
      emit('tv', t);
      if (TV && t.on && (t.view || {}).mode === 'table' && t.table) { pz._placed = true; return; }      // ТВ на столе: камера не двигается, вид ставит static/vtt-table.js
      if (GM && !AS_TV) return;
      var fl = root.querySelector('[data-vtt-follow]'); if (fl) { fl.hidden = !t.on; fl.setAttribute('aria-pressed', follow ? 'true' : 'false'); }
      if (!(TV || AS_TV || (follow && t.on))) return;
      if ((t.view || {}).camera === 'fixed' && !instant && !turnChanged && pz._placed) return;
      var c = camTarget();
      if (!c) { if (!pz._placed || TV) api.fit(!instant && pz._placed); }
      else api.flyTo(c.x, c.y, c.z, instant ? false : 800);
      pz._placed = true;
    }
    function userMoved() {
      if (GM || TV) return;
      if (follow && S.tv && S.tv.on) { follow = false; var fl = root.querySelector('[data-vtt-follow]'); if (fl) fl.setAttribute('aria-pressed', 'false'); }
    }

    /* ---------- указки ---------- */
    var seenPing = {};
    function showPing(p) {
      if (seenPing[p.id] || p.age > 4) return; seenPing[p.id] = 1;
      var el = document.createElement('div');
      el.className = 'vtt-ping c' + p.c + (p.kind === 'look' ? ' look' : '');
      el.style.left = p.x + 'px'; el.style.top = p.y + 'px'; el.style.setProperty('--pr', (grid().px * (api.tableOn && api.tableOn() ? 3 : TV ? 2 : 1.5)) + 'px');
      el.innerHTML = '<i></i><i></i>' + (TV || !p.who ? '' : '<span>' + esc(p.who) + '</span>');
      over.appendChild(el);
      setTimeout(function () { el.remove(); }, reduced() ? 1500 : 1900);
      if (p.kind === 'look') {
        var camFixed = TV && ((S.tv.view || {}).camera === 'fixed');
        if (api.tableOn && api.tableOn()) { /* лежащий ТВ не двигается: под миниатюрами — только крупная указка */ }
        else if ((TV || AS_TV || (follow && S.tv && S.tv.on)) && !camFixed) api.flyTo(p.x, p.y, pz.z, 800);
        else if (!GM) lookHint(p);
      }
      emit('ping', p);
    }
    function lookHint(p) {
      var b = root.querySelector('[data-vtt-look]'); if (!b) return;
      b.hidden = false; b._p = p;
      clearTimeout(b._t); b._t = setTimeout(function () { b.hidden = true; }, 6000);
    }
    api.ping = function (pt, kind) {
      if (pt.x < 0 || pt.y < 0 || pt.x > f.w || pt.y > f.h) return;
      showPing({id: 'me' + Date.now(), x: pt.x, y: pt.y, kind: kind || 'ping', who: '', c: 0, age: 0});
      post(URLS.ping, {x: pt.x.toFixed(1), y: pt.y.toFixed(1), kind: kind || 'ping'}, true).then(function (j) { if (j && j.id) seenPing[j.id] = 1; });
      if (navigator.vibrate) try { navigator.vibrate(15); } catch (_) {}
    };
    var press = null, longDone = false;
    stage.addEventListener('pointerdown', function (e) {
      if (TV || e.target.closest(GM ? '.vtt-ui, .vt' : '.vtt-ui') || api.noLongPress && api.noLongPress()) return;
      clearTimeout(press && press.t);
      var x = e.clientX, y = e.clientY;
      press = {x: x, y: y, id: e.pointerId, t: setTimeout(function () { longDone = true; api.ping(api.toMap(x, y)); press = null; }, 500)};
      longDone = false;
    });
    function unpress(e) { if (press && (e.type !== 'pointermove' || Math.abs(e.clientX - press.x) + Math.abs(e.clientY - press.y) > 6 || e.pointerId !== press.id)) { clearTimeout(press.t); press = null; } }
    ['pointermove', 'pointerup', 'pointercancel'].forEach(function (n) { stage.addEventListener(n, unpress); });
    var lastTap = 0;
    function tap(e) {
      if (longDone) { longDone = false; return; }
      var pt = api.toMap(e.clientX, e.clientY), now = Date.now(), dbl = now - lastTap < 320;
      lastTap = dbl ? 0 : now;
      if (api.onTap && api.onTap(pt, e, dbl)) return;
      if (GM || TV) return;
      var hit = document.elementFromPoint(e.clientX, e.clientY); hit = hit && hit.closest ? hit.closest('.vt') : null;
      if (hit && S.tokens[hit.dataset.id]) openCard(S.tokens[hit.dataset.id]); else closeCard();
    }

    /* ---------- запросы ---------- */
    function post(url, fields, quiet) {
      var fd = new FormData(); fd.set('csrf_token', CSRF);
      Object.keys(fields || {}).forEach(function (k) { if (fields[k] != null) fd.set(k, fields[k]); });
      if (url !== URLS.ping) fd.set('since', S.rev);
      return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
        .then(function (r) { return r.json().catch(function () { return {ok: false, error: r.status === 403 ? 'Это может только Мастер.' : 'Не получилось.'}; }); })
        .then(function (j) {
          if (!j.ok) { if (!quiet) toast('error', j.error || 'Не получилось.'); emit('refused', j); return j; }
          if (j.data) apply(j.data);
          return j;
        }).catch(function () { setOffline(true); return {ok: false, offline: true}; });
    }
    api.post = post;
    api.take = function (j) { if (j && j.data) apply(j.data); };              // ответ, пришедший не через api.post (загрузка файла)
    function setOffline(on) {
      if (on === offline) return;
      offline = on; root.classList.toggle('vtt-offline', on);
      if (!on && !TV) toast('ok', 'Связь восстановлена.');
      emit('offline', on);
    }
    api.offline = function () { return offline; };
    var pollTimer = null, polling = false;
    function poll(force) {
      clearTimeout(pollTimer);
      if (polling) return;
      if (document.hidden && !TV) { pollTimer = setTimeout(poll, 1000); return; }
      polling = true;
      var q = offline || force === 'full' ? '' : '&since=' + S.rev + '&lv=' + S.lv + '&pg=' + S.pg + '&ts=' + ((S.tv || {}).seq || 0) + '&sr=' + encodeURIComponent(S.sr || '') + '&rl=' + encodeURIComponent(S.rl || '') + '&fg=' + encodeURIComponent(S.fg || '');
      if (AS_TV) q += '&as=tv';
      if (TV) q += '&sw=' + stage.clientWidth + '&sh=' + stage.clientHeight + '&ww=' + window.innerWidth + '&wh=' + window.innerHeight;
      fetch(URLS.state + '?' + q.slice(1), {credentials: 'same-origin', cache: 'no-store'}).then(function (r) {
        if (r.status === 204) return null;
        if (r.status === 403 || r.status === 404) { emit('closed', r.status); throw 'closed'; }
        if (!r.ok || r.redirected) throw r.status;
        return r.json();
      }).then(function (j) {
        fails = 0; setOffline(false); root.classList.remove('vtt-closed');
        if (j && !api.hold) apply(j);
      }).catch(function (e) {
        if (e === 'closed') { root.classList.add('vtt-closed'); return; }
        if (++fails >= 2) setOffline(true);
      }).then(function () {
        polling = false;
        var here = S.combat && S.combat.map === f.id;
        var wait = offline ? [1000, 2000, 5000][Math.min(2, fails - 2)] || 5000 : (TV || here || Date.now() - lastChange < 60000) ? 500 : 2000;
        if (!root.isConnected) return;
        pollTimer = setTimeout(poll, wait);
      });
    }
    api.poll = poll;
    document.addEventListener('visibilitychange', function () { if (!document.hidden) poll(); });
    document.addEventListener('vtt:poke', function () { poll(); });

    /* ---------- полоса ходов ---------- */
    function chip(o) {
      var cur = S.combat.turn === o.key, nxt = S.combat.next === o.key && !cur;
      var tk = Object.keys(S.tokens).filter(function (i) { return S.tokens[i].key === o.key; })[0], ally = tk && S.tokens[tk].side === 'ally';          // свой по фишке: конь героя — не враг
      return '<button type="button" class="vs-chip k-' + o.kind + (o.of || o.kind === 'enemy' && ally ? ' pal' : '') + (cur ? ' cur' : '') + (nxt ? ' next' : '') + (o.fallen ? ' fallen' : '') + (o.hidden ? ' hid' : '') + '" data-key="' + esc(o.key) + '"' +
        ' title="' + esc(o.name + (o.of ? ', хозяин: ' + o.of : '')) + '">' + '<span class="vs-face">' + (o.img ? '<img src="' + esc(o.img) + '" alt="">' : '<b>' + esc((o.name || '?')[0].toUpperCase()) + (/(\d+)$/.test(o.name) ? '<sub>' + RegExp.$1 + '</sub>' : '') + '</b>') + '</span>' +
        '<span class="vs-name">' + esc(o.name) + (o.many ? ' ×' + o.many : '') + '</span><span class="vs-ini">' + (o.ini == null ? '—' : o.ini) + '</span>' + (o.hidden ? ic('u-eye-off') : '') + '</button>';
    }
    var tick = null;
    function timerText() {
      var t = S.combat && S.combat.timer; if (!t) return '';
      var left = t.paused ? t.left : Math.round(t.left - (Date.now() - t.at) / 1000);
      var neg = left < 0; left = Math.abs(left);
      return (neg ? '−' : '') + Math.floor(left / 60) + ':' + ('0' + left % 60).slice(-2);
    }
    function renderStrip() {
      var box = root.querySelector('[data-vtt-strip]'), plate = root.querySelector('[data-vtt-plate]');
      var c = S.combat, here = c && c.map === f.id;
      root.classList.toggle('vtt-fight', !!here);
      clearInterval(tick);
      if (box) {
        if (here) {
          box.innerHTML = '<span class="vs-round">Раунд ' + c.round + (c.timer ? ' · <b data-vtt-timer>' + timerText() + '</b>' : '') + '</span><div class="vs-list">' + c.order.map(chip).join('') + '</div>';
          var cur = box.querySelector('.vs-chip.cur'); if (cur && cur.scrollIntoView && !TV) try { cur.scrollIntoView({block: 'nearest', inline: 'center'}); } catch (_) {}
        } else box.innerHTML = '';
      }
      if (plate) {
        var who = here && c.turn ? c.order.filter(function (o) { return o.key === c.turn; })[0] : null;
        plate.hidden = !who;
        if (who) plate.innerHTML = '<span>Ход:</span> <b>' + esc(who.name) + '</b>, раунд ' + c.round + (c.timer ? ', <span data-vtt-timer>' + timerText() + '</span>' : '');
      }
      if (here && c.timer && !c.timer.paused) tick = setInterval(function () { root.querySelectorAll('[data-vtt-timer]').forEach(function (el) { el.textContent = timerText(); }); }, 1000);
      emit('combat', c);
    }
    root.addEventListener('click', function (e) {
      var b = e.target.closest('.vs-chip'); if (!b) return;
      var id = Object.keys(S.tokens).filter(function (k) { return S.tokens[k].key === b.dataset.key; })[0];
      if (id) { var t = S.tokens[id]; api.flyTo(t.x, t.y, Math.max(pz.z, 40 / grid().px), true); follow = false; if (GM) api.select([+id]); else openCard(t); }
      else if (GM) toast('info', 'У участника нет фишки на этом поле. Поставьте её во вкладке «Фишки → Бой».');
    });

    /* ---------- игрок: карточка фишки, «Как на ТВ», «К моей фишке» ---------- */
    var card = null;
    var cardId = null;
    function closeCard() { if (card) { card.remove(); card = null; } var was = cardId; cardId = null; if (was != null) emit('card', null); }
    function mine() { var id = Object.keys(S.tokens).filter(function (k) { return S.tokens[k].mine; })[0]; return id ? S.tokens[id] : null; }
    /* «Кадр фишки» (static/token-edit.js, turntables/tokens.py): у выбранной фишки, если её можно править — t.tok */
    api.tokBtn = function (t) {
      var k = t.tok; if (!k || TV || AS_TV) return '';
      return '<span data-token-for><button type="button" class="btn btn-small btn-ghost" data-token-edit data-src="' + esc(k.src) + '" data-fallback="' + esc(k.fallback) +
        '" data-crop="' + esc(k.crop) + '" data-pcrop="' + esc(k.pcrop || '') + '" data-url="' + esc(k.url) + '" data-own="' + (k.own ? '1' : '') +
        '" data-tip="Кадр фишки|подвинуть, увеличить, уменьшить; портрет не меняется">' + ic('u-portrait') + ' Кадр фишки</button></span>';
    };
    function openCard(t) {
      closeCard();
      var l = t.live || {}, me = mine(), lines = [];
      if (t.of) lines.push(t.own ? 'Ваш спутник' : 'Хозяин: ' + t.of);
      if (l.dead) lines.push('Повержен'); else if (l.max) lines.push('Хиты ' + l.hp + ' / ' + l.max + (l.temp ? ' (+' + l.temp + ' врем.)' : '')); else if (l.word) lines.push(l.word[0].toUpperCase() + l.word.slice(1));
      if (l.conds && l.conds.length) lines.push(l.conds.map(function (c) { return c.n; }).join(', '));
      if (l.conc) lines.push('Концентрация: ' + l.conc);
      if (airText(t) && !t.mine && !t.own) lines.push(airText(t));
      if (me && me.id !== t.id && grid().type !== 'none') lines.push((window.VTTGeom ? api.farFt(me, t) : distFt(grid(), me, t)) + ' фт. от вас');
      cardId = t.id;
      card = document.createElement('div'); card.className = 'vtt-card vtt-ui s-' + t.side;
      card.innerHTML = '<b>' + esc(t.name) + (t.mine ? ' (вы)' : '') + '</b>' + lines.map(function (s) { return '<span>' + esc(s) + '</span>'; }).join('') +
        (api.cardExtra ? api.cardExtra(t) : '') +
        (t.char && t.mine ? '<span class="vc-btns"><a class="btn btn-small" href="/character/' + t.char + '">Лист героя</a>' + api.tokBtn(t) + '</span>' : '') + '<button type="button" class="vtt-card-x" aria-label="Закрыть">×</button>';
      stage.appendChild(card);
      card.querySelector('.vtt-card-x').onclick = closeCard;
      placeCard(t, me);
      emit('card', t.id);
    }
    /* карточка не закрывает того, о ком она, и вашу фишку: мешает — уходит вбок (на узком экране наверх) и там остаётся */
    var cardAt = '';
    function placeCard(t, me) {
      var box = [t, me].filter(Boolean).map(function (k) { var el = layer.querySelector('.vt[data-id="' + k.id + '"]'); return el && el.getBoundingClientRect(); }).filter(Boolean);
      var over = function () { var c = card.getBoundingClientRect(); return box.reduce(function (n, r, i) { return n + (r.right > c.left && r.left < c.right && r.bottom > c.top && r.top < c.bottom ? 2 - i : 0); }, 0); };
      var at = [cardAt].concat(stage.clientWidth > 700 ? ['', 'at-l', 'at-r', 'at-t'] : ['', 'at-t']), best = null;
      at.forEach(function (k) {
        if (best && !best.n) return;
        card.classList.remove('at-l', 'at-r', 'at-t'); if (k) card.classList.add(k);
        var n = over(); if (!best || n < best.n) best = {k: k, n: n};
      });
      card.classList.remove('at-l', 'at-r', 'at-t'); if (best.k) card.classList.add(best.k);
      cardAt = best.k;
    }
    root.addEventListener('click', function (e) {
      var b = e.target.closest('[data-vtt-act]'); if (!b) return;
      var a = b.dataset.vttAct;
      if (a === 'in') pz.zoomAt(1.4, null, null, true); else if (a === 'out') pz.zoomAt(1 / 1.4, null, null, true);
      else if (a === 'fit') { api.fit(true); userMoved(); }
      else if (a === 'follow') { follow = !follow; b.setAttribute('aria-pressed', follow ? 'true' : 'false'); if (follow) applyTv(); }
      else if (a === 'me') { var t = mine(); if (t) { follow = false; api.flyTo(t.x, t.y, Math.max(pz.z, 44 / grid().px), true); applyTvButtons(); } else toast('info', 'Вашего героя нет на этом поле.'); }
      else if (a === 'look') { var p = b._p; b.hidden = true; if (p) api.flyTo(p.x, p.y, pz.z, true); }
      else if (a === 'turn') { var c = turnCamera(S.tokens, S.combat, grid(), stage.clientWidth, stage.clientHeight); if (c) api.flyTo(c.x, c.y, Math.max(pz.z, c.z * .6), true); }
      else return;
      if (a === 'in' || a === 'out') userMoved();
    });
    function applyTvButtons() { var fl = root.querySelector('[data-vtt-follow]'); if (fl) fl.setAttribute('aria-pressed', follow ? 'true' : 'false'); }

    /* ---------- запуск ---------- */
    applyField();
    api.fit(false);
    apply(first);
    applyTv(false, true);
    if (!pz._placed) { var me0 = mine(); if (me0 && !GM && pz.minZ() * grid().px < 18) api.flyTo(me0.x, me0.y, 40 / grid().px, false); pz._placed = true; }
    window.addEventListener('resize', function () { if (TV) applyTv(false, true); });
    root.classList.add('vtt-ready');
    api.mine = mine; api.cardToken = function () { return cardId == null ? null : S.tokens[cardId] || null; }; api.openCard = openCard; api.closeCard = closeCard;
    if (GM && window.VTTTools) { window.VTTTools(api); api.fit(false); }      // панель справа открылась — поле вписываем в оставшееся место
    if (window.VTTHigh) window.VTTHigh(api);
    if (window.VTTMany) window.VTTMany(api);                             // урон и состояния нескольким сразу (static/vtt-many.js)
    if (window.VTTPlay && window.VTTGeom) window.VTTPlay(api);          // движение, линейки, местность (static/vtt-play.js) — после инструментов Мастера
    if (window.VTTMount && window.VTTGeom) window.VTTMount(api);        // верхом: пара ездит вместе (static/vtt-mount.js)
    if (window.VTTFog && window.VTTGeom) window.VTTFog(api);
    if (window.VTTVideo) window.VTTVideo(api);                           // видео-карта — после тумана (static/vtt-video.js)
    if (window.VTTWalls && window.VTTGeom) window.VTTWalls(api);
    if (window.VTTBreak && window.VTTGeom) window.VTTBreak(api);        // прочность дверей и преград (static/vtt-break.js)
    if (window.VTTSound && window.VTTGeom) window.VTTSound(api);        // звук мест (static/vtt-sound.js)
    if (window.VTTLight && window.VTTGeom) window.VTTLight(api);        // свет и зрение (static/vtt-light.js)
    if (window.VTTSecret && window.VTTGeom) window.VTTSecret(api);      // скрытое: ловушки, тайники, улики, рычаги (static/vtt-secret.js)
    if (window.VTTAoe && window.VTTGeom) window.VTTAoe(api);            // области заклинаний (static/vtt-aoe.js)
    if (window.VTTAura && window.VTTGeom) window.VTTAura(api);          // ауры вокруг героев (static/vtt-aura.js)
    if (window.VTTFx) window.VTTFx(api);                                 // удары, гибель и путь на фишках (static/vtt-fx.js)
    if (window.VTTSaves) window.VTTSaves(api);                           // спасброски от области списком (static/vtt-saves.js)
    if (window.VTTDraw && window.Sketch) window.VTTDraw(api);            // рисунки, надписи, метки (static/vtt-draw.js, sketch.js)
    if (window.VTTWeather) window.VTTWeather(api);                       // погода и тонировка дня и ночи (static/vtt-weather.js)
    if (window.VTTChase) window.VTTChase(api);                           // погоня: дорожка и окно Мастера (static/vtt-chase.js)
    if (window.VTTPlan) window.VTTPlan(api);                             // поле по плану: этажи и бродячие чудовища (static/vtt-plan.js)
    if (window.MapUp) MapUp.field(api);                                  // место на карте мира: отдалить за край — выйти в мир (static/mapup.js)
    if (window.VTTFloors) window.VTTFloors(api);                         // этажи: «Перевести на поле» из зоны «Переход» (static/vtt-floors.js)
    if (window.VTTTable) window.VTTTable(api);                           // ТВ на столе: точный масштаб, подставки, калибровка (static/vtt-table.js)
    if (window.VTTReach && window.VTTGeom) window.VTTReach(api);        // куда дойдёт за ход — после режима «на столе» (static/vtt-reach.js)
    if (window.VTTTactic && window.VTTGeom) window.VTTTactic(api);      // тактика: прицел — расстояние, укрытие, подсказки атаки (static/vtt-tactic.js)        // стены и двери (static/vtt-walls.js) — после тумана: подпанели идут цепочкой            // ручной туман (static/vtt-fog.js): ложится раньше, чем проявится картинка
    pollTimer = setTimeout(poll, 500);
    root._vttApi = api;
  }
  function scan() { document.querySelectorAll('[data-vtt]').forEach(init); }
  document.addEventListener('live:refreshed', scan);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', scan); else scan();
})();
