/* Доски вики (холсты Obsidian): показ, простой редактор и телевизор.
   Сервер — turntables/boards.py; шаблоны — templates/_board.html (сама доска), board.html (показ), board_edit.html (редактор),
   _tv_body.html (телевизор). Масштаб и сдвиг — общий static/panzoom.js (подключается перед этим файлом).

   Данные: <script type="application/json" data-board-json> — {nodes, edges} в формате JSON Canvas (https://jsoncanvas.org);
   у каждого узла ещё v — что показать: html (текст уже размечен сервером, тайное для игроков убрано), title, url, img, state,
   secret, host. Редактор получает v для новых и изменённых карточек запросом /board/render, а сохраняет доску без v.

   Вид: «мир» (.bd-world) двигает и масштабирует PanZoom; внутри — .bd-inner, сдвинутый так, что карточки стоят в своих
   координатах доски (они бывают и отрицательными); стрелки — SVG того же размера, что мир. */
(function () {
  'use strict';
  var PAD = 600;                                   // поле вокруг карточек: на столько можно увести вид за край
  var GRID = 10;                                   // шаг при перетаскивании и изменении размера
  var AS = 14;                                     // длина наконечника стрелки
  var SVGNS = 'http://www.w3.org/2000/svg';
  var NORMAL = {top: [0, -1], bottom: [0, 1], left: [-1, 0], right: [1, 0]};
  var SIDES = ['top', 'right', 'bottom', 'left'];
  var SIZE = {text: [260, 80], file: [400, 320], link: [300, 90], group: [520, 360]};
  var MIN = {text: [60, 30], file: [80, 40], link: [80, 40], group: [80, 60]};

  function icons() { return (window.MUSIC && window.MUSIC.icons) || ''; }
  function icon(name) { return icons() ? '<svg class="ic" aria-hidden="true" focusable="false"><use href="' + esc(icons()) + '#u-' + name + '"></use></svg>' : ''; }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function mk(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }
  function svg(tag, attrs) { var e = document.createElementNS(SVGNS, tag); for (var k in attrs) e.setAttribute(k, attrs[k]); return e; }
  function snap(v) { return Math.round(v / GRID) * GRID; }
  function newId(taken) {
    var id;
    do {
      var b = new Uint8Array(8); (window.crypto || window.msCrypto).getRandomValues(b);
      id = Array.prototype.map.call(b, function (x) { return ('0' + x.toString(16)).slice(-2); }).join('');
    } while (taken[id]);
    return id;
  }
  function toast(kind, msg, ms) { if (window.Toast && window.Toast[kind]) window.Toast[kind](msg, ms); }
  function sure(msg, yes) { return window.sure ? window.sure(msg, yes) : Promise.resolve(window.confirm(msg)); }
  // что на самом деле под указателем: после захвата указателя (panzoom.js, перетаскивание) click и dblclick приходят на саму сцену
  function under(e) { return document.elementFromPoint(e.clientX, e.clientY) || e.target; }
  function typing(t) { return t && (t.closest('input, textarea, select, [contenteditable="true"]')); }

  /* ---------- геометрия ---------- */
  function center(n) { return [n.x + n.width / 2, n.y + n.height / 2]; }
  function autoSide(a, b) {                       // сторона a, обращённая к b
    var ca = center(a), cb = center(b), dx = cb[0] - ca[0], dy = cb[1] - ca[1];
    if (Math.abs(dx) * a.height > Math.abs(dy) * a.width) return dx > 0 ? 'right' : 'left';
    return dy > 0 ? 'bottom' : 'top';
  }
  function sidePoint(n, side) {
    if (side === 'top') return [n.x + n.width / 2, n.y];
    if (side === 'bottom') return [n.x + n.width / 2, n.y + n.height];
    if (side === 'left') return [n.x, n.y + n.height / 2];
    return [n.x + n.width, n.y + n.height / 2];
  }
  function nearestSide(n, p) {
    var d = {top: Math.abs(p[1] - n.y), bottom: Math.abs(p[1] - n.y - n.height), left: Math.abs(p[0] - n.x), right: Math.abs(p[0] - n.x - n.width)};
    return SIDES.reduce(function (a, b) { return d[a] <= d[b] ? a : b; });
  }
  function along(p, side, k) { var nv = NORMAL[side]; return [p[0] + nv[0] * k, p[1] + nv[1] * k]; }
  function head(tip, side) {                      // наконечник: остриё в tip, смотрит внутрь карточки (против нормали стороны)
    var nv = NORMAL[side], bx = tip[0] + nv[0] * AS, by = tip[1] + nv[1] * AS, px = -nv[1] * AS * .5, py = nv[0] * AS * .5;
    return 'M' + tip[0] + ' ' + tip[1] + 'L' + (bx + px) + ' ' + (by + py) + 'L' + (bx - px) + ' ' + (by - py) + 'Z';
  }
  function bend(q0, s0, q3, s3) {
    var k = Math.max(30, Math.min(260, Math.hypot(q3[0] - q0[0], q3[1] - q0[1]) * .45));
    return [along(q0, s0, k), s3 ? along(q3, s3, k) : q3];
  }
  function pathD(q0, c, q3) { return 'M' + q0[0] + ' ' + q0[1] + 'C' + c[0][0] + ' ' + c[0][1] + ' ' + c[1][0] + ' ' + c[1][1] + ' ' + q3[0] + ' ' + q3[1]; }
  function edgeGeom(e, a, b) {
    var fs = e.fromSide || autoSide(a, b), ts = e.toSide || autoSide(b, a);
    var p0 = sidePoint(a, fs), p3 = sidePoint(b, ts), tail = e.fromEnd === 'arrow', tip = (e.toEnd || 'arrow') === 'arrow';
    var q0 = tail ? along(p0, fs, AS * .8) : p0, q3 = tip ? along(p3, ts, AS * .8) : p3, c = bend(q0, fs, q3, ts);
    return {d: pathD(q0, c, q3), heads: (tip ? head(p3, ts) : '') + (tail ? head(p0, fs) : ''),
            mid: [(q0[0] + 3 * c[0][0] + 3 * c[1][0] + q3[0]) / 8, (q0[1] + 3 * c[0][1] + 3 * c[1][1] + q3[1]) / 8]};
  }
  function inside(n, g) { return n !== g && n.x >= g.x && n.y >= g.y && n.x + n.width <= g.x + g.width && n.y + n.height <= g.y + g.height; }

  /* ---------- что в карточке ---------- */
  function sig(n) { return [n.type, n.text || '', n.file || '', n.subpath || '', n.url || '', n.tt_image || ''].join('\u0001'); }
  function spec(n) { var o = {}; for (var k in n) if (k !== 'v') o[k] = n[k]; return o; }
  function name(n) {                              // короткое имя карточки: для списка и подписей связей
    var v = n.v || {};
    if (n.type === 'group') return n.label || 'Рамка';
    if (n.type === 'link') return v.host || 'Ссылка';
    if (n.type === 'file') return v.title || n.file || 'Файл';
    var t = (mk('div', '', v.html || '').textContent || n.text || '').replace(/\s+/g, ' ').trim();
    return t ? (t.length > 60 ? t.slice(0, 58) + '…' : t) : 'Пустая карточка';
  }
  function fileCard(n, edit) {
    var v = n.v || {}, title = esc(v.title || n.file || 'файл');
    var tag = v.url && !edit ? 'a' : 'span', href = v.url ? ' href="' + esc(v.url) + '"' : '';
    if (v.img) return '<img class="bd-img" src="' + esc(v.img) + '" alt="' + title + '" loading="lazy" draggable="false">';
    if (v.html != null && !v.state)
      return '<div class="bd-ftitle">' + icon('book') + '<' + tag + href + '>' + title + '</' + tag + '>' + (v.secret ? ' <span class="bd-lock" title="Статья скрыта от игроков">' + icon('lock') + '</span>' : '') +
        '</div><div class="bd-body wiki">' + v.html + '</div>';
    var sub = {board: 'доска', hidden: 'скрытая статья', missing: n.file ? (v.url ? 'ещё не написана — создать' : 'ещё не написана') : 'выберите статью',
               file: 'файл из Obsidian, на сайт не переносится'}[v.state] || '';
    var ic = {board: 'map', hidden: 'lock', file: 'scroll'}[v.state] || 'book';
    return '<' + (v.url && !edit ? 'a' : 'div') + ' class="bd-fcard"' + (v.url && !edit ? href : '') + '>' + icon(ic) + '<span><b>' + title + '</b><small>' + sub + '</small></span></' + (v.url && !edit ? 'a' : 'div') + '>';
  }
  function linkCard(n, edit) {
    var v = n.v || {};
    if (!n.url) return '<div class="bd-fcard">' + icon('pin') + '<span><b>Ссылка</b><small>адрес не задан</small></span></div>';
    var t = edit ? 'div' : 'a';
    return '<' + t + ' class="bd-fcard bd-lcard"' + (edit ? '' : ' href="' + esc(n.url) + '" target="_blank" rel="noopener noreferrer"') + '>' + icon('pin') +
      '<span><b>' + esc(v.host || n.url) + '</b><small>' + esc(n.url) + '</small></span></' + t + '>';
  }

  /* ---------- доска ---------- */
  function Board(root) {
    var mode = root.dataset.mode || 'view', EDIT = mode === 'edit', TV = mode === 'tv';
    var data = JSON.parse(root.querySelector('[data-board-json]').textContent || '{}');
    var S = {nodes: data.nodes || [], edges: data.edges || []}, byId = {};
    var stage = root.querySelector('.bd-stage'), world = root.querySelector('.bd-world');
    var inner = mk('div', 'bd-inner'), lines = svg('svg', {'class': 'bd-edges', 'aria-hidden': 'true'}), labels = mk('div', 'bd-labels'), layer = mk('div', 'bd-nodes');
    inner.appendChild(lines); inner.appendChild(layer); inner.appendChild(labels); world.appendChild(inner);
    var ox = 0, oy = 0, W = 1, H = 1, pz = null, els = {};
    var api = {root: root, S: S};

    function index() { byId = {}; S.nodes.forEach(function (n) { byId[n.id] = n; }); }
    function bounds() {
      var b = {x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity};
      S.nodes.forEach(function (n) {
        b.x0 = Math.min(b.x0, n.x); b.y0 = Math.min(b.y0, n.y);
        b.x1 = Math.max(b.x1, n.x + n.width); b.y1 = Math.max(b.y1, n.y + n.height - (n.type === 'group' && n.label ? 0 : 0));
        if (n.type === 'group' && n.label) b.y0 = Math.min(b.y0, n.y - 40);       // подпись рамки — над ней
      });
      if (b.x0 === Infinity) b = {x0: -400, y0: -300, x1: 400, y1: 300};
      return b;
    }
    function layout() {                            // размер мира по карточкам; вид на экране при этом не прыгает
      var b = bounds(), pad = TV ? 60 : PAD, nox = b.x0 - pad, noy = b.y0 - pad;
      if (pz) { pz.tx += (nox - ox) * pz.z; pz.ty += (noy - oy) * pz.z; }
      ox = nox; oy = noy; W = b.x1 - b.x0 + pad * 2; H = b.y1 - b.y0 + pad * 2;
      world.style.width = W + 'px'; world.style.height = H + 'px';
      inner.style.transform = 'translate(' + (-ox) + 'px,' + (-oy) + 'px)';
      lines.setAttribute('viewBox', ox + ' ' + oy + ' ' + W + ' ' + H);
      lines.setAttribute('width', W); lines.setAttribute('height', H);
      lines.style.left = ox + 'px'; lines.style.top = oy + 'px';
      if (pz) { pz.size(W, H); pz.apply(); }
    }
    function place(e, n) { e.style.left = n.x + 'px'; e.style.top = n.y + 'px'; e.style.width = n.width + 'px'; e.style.height = n.height + 'px'; }
    function nodeEl(n) {
      var v = n.v || {}, t = n.type, c = n.color || '';
      var e = mk('div', 'bd-node bd-' + t + (c && c.charAt(0) !== '#' ? ' c' + c : '') + (c.charAt(0) === '#' ? ' cx' : '') +
        (v.state ? ' st-' + v.state : '') + (v.secret ? ' is-secret' : '') + (v.img ? ' bd-pic' : ''));
      e.dataset.id = n.id;
      if (c.charAt(0) === '#') e.style.setProperty('--bd-c', c);
      if (t === 'text') {
        e.appendChild(mk('div', 'bd-body wiki', v.html || ''));
        if (v.secret) e.appendChild(mk('span', 'bd-lock', icon('lock'))).title = 'Есть тайное: игроки его не видят';
      } else if (t === 'group') {
        var lb = mk('div', 'bd-glabel'); lb.textContent = n.label || (EDIT ? 'Рамка' : '');
        if (!n.label) lb.classList.add('is-empty');
        e.appendChild(lb);
      } else if (t === 'link') e.innerHTML = linkCard(n, EDIT);
      else e.innerHTML = fileCard(n, EDIT);
      if (EDIT) {
        SIDES.forEach(function (s) { var d = mk('span', 'bd-h bd-dot'); d.dataset.h = s; d.title = 'Тяните к другой карточке — будет стрелка'; e.appendChild(d); });
        var rs = mk('span', 'bd-h bd-rs'); rs.dataset.h = 'rs'; rs.title = 'Тяните — изменить размер'; e.appendChild(rs);
      } else if (!TV && (t === 'text' || (t === 'file' && v.html != null && !v.state))) {
        var more = mk('button', 'bd-more', icon('book') + '<span>Развернуть</span>'); more.type = 'button'; more.dataset.more = n.id;
        more.setAttribute('aria-label', 'Развернуть карточку «' + name(n) + '»'); e.appendChild(more);
      }
      place(e, n);
      return e;
    }
    function drawNodes() {
      layer.textContent = ''; els = {};
      // рамки — под карточками, как в Obsidian
      S.nodes.filter(function (n) { return n.type === 'group'; }).concat(S.nodes.filter(function (n) { return n.type !== 'group'; })).forEach(function (n) {
        var e = nodeEl(n); els[n.id] = e; layer.appendChild(e);
      });
      if (api.sel) api.mark();
      requestAnimationFrame(longs);
    }
    function redrawNode(n) {
      var old = els[n.id]; if (!old) return;
      var e = nodeEl(n); old.replaceWith(e); els[n.id] = e;
      if (api.sel) api.mark();
      requestAnimationFrame(longs);
    }
    function longs() {                              // длинный текст в карточке: затухание внизу и кнопка «Развернуть»
      if (EDIT || TV) return;
      Object.keys(els).forEach(function (id) {
        var b = els[id].querySelector('.bd-body'); if (!b) return;
        els[id].classList.toggle('is-long', b.scrollHeight > b.clientHeight + 4);
      });
    }
    function drawEdges() {
      lines.textContent = ''; labels.textContent = '';
      S.edges.forEach(function (e) {
        var a = byId[e.fromNode], b = byId[e.toNode]; if (!a || !b) return;
        var gm = edgeGeom(e, a, b), c = e.color || '';
        var grp = svg('g', {'class': 'bd-edge' + (c && c.charAt(0) !== '#' ? ' c' + c : ''), 'data-eid': e.id});
        if (c.charAt(0) === '#') grp.style.setProperty('--bd-c', c);
        if (EDIT) grp.appendChild(svg('path', {'class': 'bd-ehit', d: gm.d}));
        grp.appendChild(svg('path', {'class': 'bd-line', d: gm.d}));
        if (gm.heads) grp.appendChild(svg('path', {'class': 'bd-head', d: gm.heads}));
        lines.appendChild(grp);
        if (e.label) {
          var lb = mk('div', 'bd-elabel' + (c && c.charAt(0) !== '#' ? ' c' + c : '')); lb.textContent = e.label; lb.dataset.eid = e.id;
          if (c.charAt(0) === '#') lb.style.setProperty('--bd-c', c);
          lb.style.left = gm.mid[0] + 'px'; lb.style.top = gm.mid[1] + 'px'; labels.appendChild(lb);
        }
      });
      if (api.sel && api.sel.t === 'edge') api.mark();
    }
    function draw() { index(); layout(); drawNodes(); drawEdges(); }
    api.draw = draw; api.drawEdges = drawEdges; api.redrawNode = redrawNode; api.layout = layout; api.place = place;
    api.els = function () { return els; }; api.byId = function () { return byId; };
    api.world = function (cx, cy) { var p = pz.toWorld(cx, cy); return [p.x + ox, p.y + oy]; };   // точка экрана → координаты доски
    api.screen = function (x, y) { var r = stage.getBoundingClientRect(); return [r.left + pz.tx + (x - ox) * pz.z, r.top + pz.ty + (y - oy) * pz.z]; };
    api.centerPoint = function () { var c = pz.center(); return [c.x + ox, c.y + oy]; };

    /* ---------- вид ---------- */
    function frame(b, anim, maxZ) {                // показать прямоугольник доски целиком
      var sw = stage.clientWidth, sh = stage.clientHeight, m = TV ? 30 : sw < 600 ? 12 : 40, mt = TV ? 30 : EDIT ? m : 64;   // сверху в показе — кнопки «Доской / Списком»
      if (!sw || !sh) return;
      var z = Math.min((sw - m * 2) / Math.max(1, b.x1 - b.x0), (sh - m - mt) / Math.max(1, b.y1 - b.y0), maxZ || 1);
      z = Math.max(z, pz.minZ());
      pz.set(z, sw / 2 - ((b.x0 + b.x1) / 2 - ox) * z, mt + (sh - m - mt) / 2 - ((b.y0 + b.y1) / 2 - oy) * z, anim);
    }
    api.fit = function (anim) { frame(bounds(), anim, TV ? 2 : 1); };
    api.focusNode = function (n) { frame({x0: n.x, y0: n.y, x1: n.x + n.width, y1: n.y + n.height}, true, 1.6); };

    // сетка точек — на всей сцене, а не только под карточками; шаг редеет при отдалении, как в Obsidian
    function grid(p) {
      var step = 24; while (step * p.z < 12) step *= 4;
      var g = step * p.z, t = world.style.transition;
      stage.style.transition = !t || t === 'none' ? 'none' : t.replace('transform', 'background-size') + ', ' + t.replace('transform', 'background-position');
      stage.style.backgroundSize = g + 'px ' + g + 'px';
      stage.style.backgroundPosition = (p.tx + (-ox % step) * p.z) + 'px ' + (p.ty + (-oy % step) * p.z) + 'px';
    }

    draw();
    pz = api.pz = PanZoom(stage, world, {
      w: W, h: H, loose: true, minF: .5, maxZ: 3, keys: !EDIT && !TV,
      ignore: EDIT ? '.bd-node:not(.bd-group), .bd-glabel, .bd-h, .bd-ehit, .bd-elabel, .bd-ui, .bd-pop, textarea, input, button'
                   : 'a, button, input, textarea, .bd-node.on .bd-body, .bd-ui',
      onTap: function (e) { if (api.tap) api.tap(e); },
      onApply: grid,
      onUser: function () { root.classList.add('touched'); }
    });
    api.fit(false);
    if (TV) window.addEventListener('resize', function () { api.fit(false); });

    if (!TV) controls(api);
    if (!EDIT && !TV) viewer(api);
    return api;
  }

  /* ---------- кнопки вида: приблизить, отдалить, вся доска, во весь экран, списком ---------- */
  function controls(api) {
    var root = api.root, pz = api.pz;
    var zoom = mk('div', 'bd-ui bd-zoom');
    zoom.innerHTML = '<button type="button" class="icon-btn" data-z="in" aria-label="Приблизить" title="Приблизить (+)">' + icon('plus') + '</button>' +
      '<button type="button" class="icon-btn" data-z="out" aria-label="Отдалить" title="Отдалить (−)">' + icon('minus') + '</button>' +
      '<button type="button" class="icon-btn" data-z="fit" aria-label="Вся доска" title="Вся доска">' + icon('compass') + '</button>' +
      (root.requestFullscreen ? '<button type="button" class="icon-btn" data-z="full" aria-label="Во весь экран" title="Во весь экран" aria-pressed="false">' + icon('move') + '</button>' : '');
    root.appendChild(zoom);
    zoom.addEventListener('click', function (e) {
      var b = e.target.closest('[data-z]'); if (!b) return;
      if (b.dataset.z === 'in') pz.zoomAt(1.25, null, null, true);
      else if (b.dataset.z === 'out') pz.zoomAt(1 / 1.25, null, null, true);
      else if (b.dataset.z === 'fit') api.fit(true);
      else if (document.fullscreenElement === root) document.exitFullscreen();
      else root.requestFullscreen().catch(function () {});
    });
    document.addEventListener('fullscreenchange', function () {
      var on = document.fullscreenElement === root, b = zoom.querySelector('[data-z="full"]');
      if (b) { b.setAttribute('aria-pressed', on ? 'true' : 'false'); b.title = on ? 'Обычный размер' : 'Во весь экран'; }
      setTimeout(function () { api.fit(false); }, 60);
    });
  }

  /* ---------- показ: карточка по нажатию, «Развернуть», вид «Списком» ---------- */
  function viewer(api) {
    var root = api.root, stage = root.querySelector('.bd-stage');
    var hint = mk('p', 'bd-ui bd-hint', 'Тяните, чтобы двигать доску. Колесо или два пальца приближают. Нажмите карточку, чтобы листать её текст.');
    root.appendChild(hint);
    var seg = mk('div', 'bd-ui bd-views seg');
    seg.innerHTML = '<button type="button" data-view="board" aria-pressed="true">' + icon('map') + ' Доской</button><button type="button" data-view="list" aria-pressed="false">' + icon('book') + ' Списком</button>';
    root.appendChild(seg);
    var list = mk('div', 'bd-list'); list.hidden = true; root.appendChild(list);
    var dlg = mk('dialog', 'bd-read'); dlg.setAttribute('aria-label', 'Карточка доски'); root.appendChild(dlg);

    function activate(e) {
      Object.keys(api.els()).forEach(function (id) { if (api.els()[id] !== e) api.els()[id].classList.remove('on'); });
      if (e) e.classList.add('on');
    }
    api.tap = function (ev) {
      var t = document.elementFromPoint(ev.clientX, ev.clientY), e = t && t.closest('.bd-node:not(.bd-group)');
      activate(e && api.root.contains(e) ? e : null);
    };
    stage.addEventListener('dblclick', function (ev) {
      var e = under(ev).closest('.bd-node:not(.bd-group)'); if (!e) return;
      api.focusNode(api.byId()[e.dataset.id]);
    });
    // колесо над раскрытой карточкой листает её текст, а не приближает доску
    stage.addEventListener('wheel', function (ev) {
      var b = ev.target.closest('.bd-node.on .bd-body');
      if (b && b.scrollHeight > b.clientHeight && !(ev.deltaY < 0 && b.scrollTop <= 0) && !(ev.deltaY > 0 && b.scrollTop + b.clientHeight >= b.scrollHeight - 1)) ev.stopPropagation();
    }, {capture: true, passive: true});
    root.addEventListener('click', function (ev) {
      var m = ev.target.closest('[data-more]'); if (!m) return;
      var n = api.byId()[m.dataset.more], src = api.els()[n.id];
      dlg.innerHTML = '<div class="bd-read-head"><h2></h2><button type="button" class="icon-btn" data-close aria-label="Закрыть">' + icon('close') + '</button></div><div class="bd-read-body wiki"></div>';
      dlg.querySelector('h2').textContent = name(n);
      var body = src.querySelector('.bd-body'); dlg.querySelector('.bd-read-body').innerHTML = body ? body.innerHTML : '';
      var link = n.v && n.v.url && src.querySelector('.bd-ftitle a');
      if (link) dlg.querySelector('h2').innerHTML = '<a href="' + esc(n.v.url) + '">' + esc(n.v.title) + '</a>';
      dlg.showModal();
    });
    dlg.addEventListener('click', function (ev) { if (ev.target === dlg || ev.target.closest('[data-close]')) dlg.close(); });

    seg.addEventListener('click', function (ev) {
      var b = ev.target.closest('[data-view]'); if (!b) return;
      var asList = b.dataset.view === 'list';
      seg.querySelectorAll('[data-view]').forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      root.classList.toggle('as-list', asList); list.hidden = !asList;
      if (asList && !list.dataset.built) buildList();
      if (!asList) setTimeout(function () { api.pz.apply(); }, 0);
    });

    function buildList() {                          // те же карточки по порядку: сверху вниз, слева направо, рамками
      list.dataset.built = '1';
      var S = api.S, byId = api.byId(), groups = S.nodes.filter(function (n) { return n.type === 'group'; });
      var order = function (a, b) { return (a.y - b.y) || (a.x - b.x); };
      var home = {};
      S.nodes.forEach(function (n) {
        if (n.type === 'group') return;
        var best = null;
        groups.forEach(function (g) {
          var c = center(n);
          if (c[0] >= g.x && c[0] <= g.x + g.width && c[1] >= g.y && c[1] <= g.y + g.height && (!best || g.width * g.height < best.width * best.height)) best = g;
        });
        (home[best ? best.id : ''] = home[best ? best.id : ''] || []).push(n);
      });
      function links(n) {
        var out = [];
        S.edges.forEach(function (e) {
          var other = e.fromNode === n.id ? byId[e.toNode] : e.toNode === n.id ? byId[e.fromNode] : null;
          if (!other || other.type === 'group') return;
          out.push('<a href="#bd-li-' + esc(other.id) + '">' + (e.fromNode === n.id ? '→ ' : '← ') + esc(name(other)) + '</a>' + (e.label ? ' <span class="muted">(' + esc(e.label) + ')</span>' : ''));
        });
        return out.length ? '<p class="bd-li-links small">' + out.join(', ') + '</p>' : '';
      }
      function card(n) {
        var v = n.v || {}, inner;
        if (n.type === 'text') inner = '<div class="wiki">' + (v.html || '') + '</div>';
        else if (n.type === 'link') inner = n.url ? '<p><a href="' + esc(n.url) + '" target="_blank" rel="noopener noreferrer">' + esc(v.host || n.url) + '</a> <span class="muted small">' + esc(n.url) + '</span></p>' : '<p class="muted">Ссылка без адреса</p>';
        else if (v.img) inner = '<img class="bd-li-img" src="' + esc(v.img) + '" alt="' + esc(v.title || '') + '" loading="lazy">';
        else if (v.html != null && !v.state) inner = '<h3><a href="' + esc(v.url) + '">' + esc(v.title) + '</a></h3><div class="wiki">' + v.html + '</div>';
        else inner = fileCard(n, false);
        return '<li class="bd-li' + (n.color && n.color.charAt(0) !== '#' ? ' c' + n.color : '') + '" id="bd-li-' + esc(n.id) + '"' +
          (n.color && n.color.charAt(0) === '#' ? ' style="--bd-c: ' + esc(n.color) + '"' : '') + '>' + inner + links(n) + '</li>';
      }
      var html = '';
      groups.slice().sort(order).forEach(function (g) {
        var items = (home[g.id] || []).sort(order);
        if (!items.length && !g.label) return;
        html += '<section class="bd-lsec' + (g.color && g.color.charAt(0) !== '#' ? ' c' + g.color : '') + '"><h2>' + esc(g.label || 'Рамка') + '</h2>' +
          (items.length ? '<ol class="bd-lcards">' + items.map(card).join('') + '</ol>' : '<p class="muted small">Пустая рамка</p>') + '</section>';
      });
      var rest = (home[''] || []).sort(order);
      if (rest.length) html += '<section class="bd-lsec">' + (groups.length ? '<h2>Вне рамок</h2>' : '') + '<ol class="bd-lcards">' + rest.map(card).join('') + '</ol></section>';
      list.innerHTML = html || '<p class="empty-state">Доска пустая.</p>';
    }
  }

  /* ---------- редактор ---------- */
  function editor(api) {
    var root = api.root, stage = root.querySelector('.bd-stage'), S = api.S, pz = api.pz;
    var cfg = JSON.parse(document.querySelector('[data-bde-cfg]').textContent);
    var form = document.querySelector('[data-bde-form]'), status = document.querySelector('[data-bde-status]');
    var tools = document.querySelector('.bde-tools');
    var titles = {}; (cfg.titles || []).forEach(function (t) { titles[t.t.toLowerCase()] = t; });
    var undo = [], redo = [], dirty = false, saving = null, base = cfg.base, editing = null, drag = null, pending = {}, timer = null;
    var cache = {};                                 // что показать в карточке — по её содержимому (для отмены и повтора)
    S.nodes.forEach(function (n) { if (n.v) cache[sig(n)] = n.v; });
    api.sel = null;

    function snapshot() { return JSON.stringify({nodes: S.nodes.map(spec), edges: S.edges}); }
    function restore(json) {
      var d = JSON.parse(json);
      S.nodes.length = 0; S.edges.length = 0;
      d.nodes.forEach(function (n) { n.v = cache[sig(n)] || null; if (!n.v) want(n); S.nodes.push(n); });
      d.edges.forEach(function (e) { S.edges.push(e); });
      if (api.sel && !(api.sel.t === 'node' ? d.nodes.some(function (n) { return n.id === api.sel.id; }) : d.edges.some(function (e) { return e.id === api.sel.id; }))) api.sel = null;
      api.draw(); state();
    }
    function remember(before) { undo.push(before || snapshot()); if (undo.length > 200) undo.shift(); redo.length = 0; touch(); }
    function touch() { dirty = true; say('Есть несохранённые изменения'); state(); }
    function say(t) { status.textContent = t; }
    function taken() { var t = {}; S.nodes.forEach(function (n) { t[n.id] = 1; }); S.edges.forEach(function (e) { t[e.id] = 1; }); return t; }
    function selNode() { return api.sel && api.sel.t === 'node' ? api.byId()[api.sel.id] : null; }
    function selEdge() { return api.sel && api.sel.t === 'edge' ? S.edges.filter(function (e) { return e.id === api.sel.id; })[0] : null; }

    api.mark = function () {
      root.querySelectorAll('.sel').forEach(function (x) { x.classList.remove('sel'); });
      if (!api.sel) return;
      if (api.sel.t === 'node') { var e = api.els()[api.sel.id]; if (e) e.classList.add('sel'); }
      else root.querySelectorAll('[data-eid="' + api.sel.id + '"]').forEach(function (x) { x.classList.add('sel'); });
    };
    function select(t, id) { api.sel = t ? {t: t, id: id} : null; api.mark(); state(); }
    function state() {                              // кнопки панели — по выбранному
      var n = selNode(), e = selEdge(), any = !!(n || e), c = (n || e || {}).color || '';
      tools.querySelectorAll('[data-act="edit"], [data-act="delete"], [data-color]').forEach(function (b) { b.disabled = !any; });
      tools.querySelectorAll('[data-color]').forEach(function (b) { b.setAttribute('aria-pressed', any && b.dataset.color === c ? 'true' : 'false'); });
      var ends = tools.querySelector('[data-act="ends"]');
      ends.hidden = !e;
      if (e) ends.textContent = e.fromEnd === 'arrow' && (e.toEnd || 'arrow') === 'arrow' ? '↔ Стрелка' : (e.toEnd || 'arrow') === 'none' ? '— Линия' : '→ Стрелка';
      tools.querySelector('[data-act="undo"]').disabled = !undo.length;
      tools.querySelector('[data-act="redo"]').disabled = !redo.length;
    }

    /* что показать в карточке: сервер прогоняет текст через разметку статей и находит статью по названию */
    function want(n) { pending[n.id] = 1; clearTimeout(timer); timer = setTimeout(fetchViews, 250); }
    function fetchViews() {
      var ids = Object.keys(pending), nodes = ids.map(function (id) { return api.byId()[id]; }).filter(Boolean).map(spec);
      pending = {}; if (!nodes.length) return;
      var fd = new FormData(); fd.append('csrf_token', cfg.csrf);
      fd.append('nodes', new Blob([JSON.stringify(nodes)], {type: 'application/json'}), 'nodes.json');
      fetch(cfg.urls.render, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
        .then(function (r) { return r.json(); })
        .then(function (j) {
          if (!j.ok) throw j.error;
          Object.keys(j.nodes).forEach(function (id) {
            var n = api.byId()[id]; if (!n) return;
            n.v = j.nodes[id]; cache[sig(n)] = n.v;
            if (!editing || editing.n !== n) api.redrawNode(n);
          });
        })
        .catch(function (err) { toast('error', typeof err === 'string' ? err : 'Не получилось обновить карточки: нет связи с сайтом.'); });
    }

    /* ---------- изменения ---------- */
    function add(type, at, extra) {
      var sz = SIZE[type], c = at || api.centerPoint(), n = {id: newId(taken()), type: type, x: snap(c[0] - sz[0] / 2), y: snap(c[1] - sz[1] / 2), width: sz[0], height: sz[1]};
      while (S.nodes.some(function (o) { return o.x === n.x && o.y === n.y; })) { n.x += 30; n.y += 30; }
      if (type === 'text') n.text = '';
      if (type === 'file') n.file = '';
      if (type === 'link') n.url = '';
      for (var k in extra || {}) n[k] = extra[k];
      n.v = type === 'text' ? {html: ''} : type === 'group' ? {} : type === 'link' ? {state: 'missing'} : {title: '', state: 'missing'};
      if (type === 'group') S.nodes.unshift(n); else S.nodes.push(n);
      api.draw(); select('node', n.id);
      return n;
    }
    function remove() {
      var n = selNode(), e = selEdge(); if (!n && !e) return;
      remember();
      if (n) {
        S.nodes.splice(S.nodes.indexOf(n), 1);
        for (var i = S.edges.length - 1; i >= 0; i--) if (S.edges[i].fromNode === n.id || S.edges[i].toNode === n.id) S.edges.splice(i, 1);
      } else S.edges.splice(S.edges.indexOf(e), 1);
      select(null); api.draw();
    }
    function recolor(c) {
      var o = selNode() || selEdge(); if (!o || (o.color || '') === c) return;
      remember();
      if (c) o.color = c; else delete o.color;
      if (selNode()) api.redrawNode(o);
      api.drawEdges(); state();
    }
    function cycleEnds() {
      var e = selEdge(); if (!e) return;
      remember();
      var both = e.fromEnd === 'arrow' && (e.toEnd || 'arrow') === 'arrow', none = (e.toEnd || 'arrow') === 'none';
      if (none) { delete e.fromEnd; delete e.toEnd; }                       // линия → стрелка
      else if (both) { e.fromEnd = 'none'; e.toEnd = 'none'; }              // в обе стороны → линия
      else { e.fromEnd = 'arrow'; e.toEnd = 'arrow'; }                      // стрелка → в обе стороны
      api.drawEdges(); state();
    }
    function step(history, other) {
      if (editing) finishText();
      if (!history.length) return;
      other.push(snapshot()); restore(history.pop()); touch();
    }

    /* ---------- правка текста и полей ---------- */
    function editSelected() {
      var n = selNode(), e = selEdge();
      if (e) return ask(e, {value: e.label || '', placeholder: 'Подпись стрелки (необязательно)', label: 'Подпись стрелки'}, function (val) {
        val = val.trim(); if (val === (e.label || '')) return;
        remember(); if (val) e.label = val.slice(0, 300); else delete e.label; api.drawEdges();
      });
      if (!n) return;
      if (n.type === 'text') return editText(n);
      if (n.type === 'group') return ask(n, {value: n.label || '', placeholder: 'Название рамки', label: 'Название рамки'}, function (val) {
        val = val.trim(); if (val === (n.label || '')) return;
        remember(); if (val) n.label = val.slice(0, 300); else delete n.label; api.redrawNode(n); api.layout();
      });
      if (n.type === 'link') return ask(n, {value: n.url || '', placeholder: 'https://…', label: 'Адрес сайта', type: 'url'}, function (val) {
        val = val.trim();
        if (val && !/^https?:\/\/\S+$/i.test(val)) { toast('error', 'Адрес должен начинаться с http:// или https://'); return; }
        if (val === (n.url || '')) return;
        remember(); n.url = val; n.v = {state: val ? '' : 'missing', host: val ? val.replace(/^https?:\/\/([^/:?#]+).*$/i, '$1') : '', url: val};
        api.redrawNode(n); want(n);
      });
      if (n.type === 'file') return pickArticle(n);
    }
    function pickArticle(n, fresh) {
      var cur = n.file ? (n.v && n.v.title) || n.file.replace(/^.*\//, '').replace(/\.(md|canvas)$/i, '') : '';
      if (/\.(png|jpe?g|gif|webp)$/i.test(n.file || '')) { toast('info', 'Картинку на доске можно передвинуть или удалить, а заменить — только в Obsidian.'); return; }
      ask(n, {value: cur, placeholder: 'Название статьи или доски', label: 'Статья вики', list: 'bde-titles'}, function (val) {
        val = val.replace(/\s+/g, ' ').trim().replace(/\.(md|canvas)$/i, '');
        if (!val) { if (fresh) { var i = S.nodes.indexOf(n); if (i >= 0) { S.nodes.splice(i, 1); undo.pop(); select(null); api.draw(); state(); } } return; }
        if (val === cur && !fresh) return;
        if (!fresh) remember();
        var t = titles[val.toLowerCase()];
        n.file = (t ? t.t : val) + (t && t.b ? '.canvas' : '.md'); delete n.subpath;
        n.v = cache[sig(n)] || {title: t ? t.t : val, state: 'missing'};
        api.redrawNode(n); want(n);
      }, function () {
        if (fresh) { var i = S.nodes.indexOf(n); if (i >= 0) { S.nodes.splice(i, 1); undo.pop(); select(null); api.draw(); state(); } }
      });
    }
    function ask(target, o, done, cancel) {        // поле ввода поверх карточки или стрелки
      var old = root.querySelector('.bd-pop'); if (old) old.remove();
      var pop = mk('form', 'bd-ui bd-pop'), r, rr = root.getBoundingClientRect();
      pop.innerHTML = '<label><span>' + esc(o.label) + '</span><input type="' + (o.type || 'text') + '" maxlength="' + (o.type === 'url' ? 2000 : 300) + '"' + (o.list ? ' list="' + o.list + '"' : '') + ' placeholder="' + esc(o.placeholder) + '"></label>' +
        '<button type="submit" class="btn btn-small">Готово</button>';
      var input = pop.querySelector('input'); input.value = o.value;
      if (target.type) { r = api.els()[target.id].getBoundingClientRect(); }
      else { var lb = root.querySelector('.bd-elabel[data-eid="' + target.id + '"]') || root.querySelector('g[data-eid="' + target.id + '"] .bd-line'); r = lb.getBoundingClientRect(); }
      root.appendChild(pop);
      var left = Math.max(8, Math.min(rr.width - pop.offsetWidth - 8, r.left - rr.left)), top = r.top - rr.top - pop.offsetHeight - 8;
      if (top < 8) top = Math.min(rr.height - pop.offsetHeight - 8, r.bottom - rr.top + 8);
      pop.style.left = left + 'px'; pop.style.top = Math.max(8, top) + 'px';
      var closed = false;
      function close(ok) {
        if (closed) return; closed = true; pop.remove(); stage.focus({preventScroll: true});
        if (ok) done(input.value); else if (cancel) cancel();
      }
      pop.addEventListener('submit', function (e) { e.preventDefault(); close(true); });
      input.addEventListener('keydown', function (e) { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(false); } });
      pop.addEventListener('focusout', function () { setTimeout(function () { if (!pop.contains(document.activeElement)) close(true); }, 0); });
      input.focus(); input.select();
    }
    function editText(n) {
      if (editing) finishText();
      var e = api.els()[n.id]; if (!e) return;
      select('node', n.id);
      var ta = mk('textarea', 'bd-ta'); ta.value = n.text || ''; ta.spellcheck = true;
      ta.setAttribute('aria-label', 'Текст карточки: Markdown, как в статьях. Esc или Ctrl+Enter — готово');
      ta.placeholder = 'Текст, как в статьях: **жирный**, [[ссылка]], - список…';
      var body = e.querySelector('.bd-body'); if (body) body.hidden = true;
      e.classList.add('editing'); e.appendChild(ta);
      editing = {n: n, ta: ta, before: snapshot(), text: n.text || '', h: n.height};
      ta.addEventListener('input', function () { n.text = ta.value; grow(); });
      ta.addEventListener('keydown', function (ev) {
        ev.stopPropagation();
        if (ev.key === 'Escape' || (ev.key === 'Enter' && (ev.ctrlKey || ev.metaKey))) { ev.preventDefault(); finishText(); }
        if (ev.code === 'KeyS' && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); save(); }
      });
      ta.addEventListener('wheel', function (ev) { ev.stopPropagation(); }, {passive: true});
      ta.addEventListener('blur', function () { setTimeout(function () { if (editing && editing.ta === ta) finishText(); }, 0); });
      function grow() {
        if (ta.scrollHeight > ta.clientHeight + 2) { n.height = Math.min(4000, Math.ceil((ta.scrollHeight + 6) / GRID) * GRID); api.place(e, n); api.drawEdges(); }
      }
      ta.focus(); ta.setSelectionRange(ta.value.length, ta.value.length); grow();
    }
    function finishText() {
      var ed = editing; if (!ed) return; editing = null;
      var n = ed.n;
      if ((n.text || '') !== ed.text || n.height !== ed.h) { remember(ed.before); api.layout(); }
      n.v = cache[sig(n)] || {html: n.v && n.v.html || ''};
      api.redrawNode(n);
      if (!cache[sig(n)]) want(n);
    }

    /* ---------- мышь и пальцы ---------- */
    stage.addEventListener('pointerdown', function (e) {
      if (e.pointerType === 'mouse' && e.button !== 0) return;
      var t = e.target;
      if (t.closest('.bd-ta, .bd-pop, .bd-ui')) return;
      var hit = t.closest('.bd-ehit, .bd-elabel');
      if (hit) { if (editing) finishText(); select('edge', hit.closest('[data-eid]').dataset.eid); return; }
      var ne = t.closest('.bd-node'); if (!ne || (ne.classList.contains('bd-group') && !t.closest('.bd-glabel, .bd-h'))) return;
      if (editing && editing.n.id === ne.dataset.id) return;
      if (editing) finishText();
      var n = api.byId()[ne.dataset.id], h = t.closest('[data-h]');
      select('node', n.id);
      e.preventDefault();
      try { stage.setPointerCapture(e.pointerId); } catch (_) {}
      var at = api.world(e.clientX, e.clientY);
      if (h && h.dataset.h === 'rs') drag = {k: 'rs', n: n, w: n.width, h: n.height, at: at, before: snapshot(), moved: false, id: e.pointerId};
      else if (h) {
        var temp = svg('path', {'class': 'bd-line bd-temp'}); lines().appendChild(temp);
        drag = {k: 'link', n: n, side: h.dataset.h, at: at, temp: temp, moved: false, id: e.pointerId};
      } else {
        var group = n.type === 'group' ? S.nodes.filter(function (o) { return inside(o, n); }) : [];
        drag = {k: 'move', n: n, x: n.x, y: n.y, items: [n].concat(group).map(function (o) { return [o, o.x, o.y]; }), at: at, before: snapshot(), moved: false, id: e.pointerId};
      }
    });
    function lines() { return root.querySelector('.bd-edges'); }
    stage.addEventListener('pointermove', function (e) {
      if (!drag || e.pointerId !== drag.id) return;
      var p = api.world(e.clientX, e.clientY), dx = p[0] - drag.at[0], dy = p[1] - drag.at[1];
      if (!drag.moved && Math.abs(dx) + Math.abs(dy) < 4 / pz.z) return;
      if (!drag.moved && drag.before) remember(drag.before);
      drag.moved = true;
      if (drag.k === 'move') {
        var sx = snap(drag.x + dx) - drag.x, sy = snap(drag.y + dy) - drag.y;
        drag.items.forEach(function (it) { it[0].x = it[1] + sx; it[0].y = it[2] + sy; api.place(api.els()[it[0].id], it[0]); });
        api.drawEdges();
      } else if (drag.k === 'rs') {
        var mn = MIN[drag.n.type] || MIN.text;
        drag.n.width = Math.max(mn[0], snap(drag.w + dx)); drag.n.height = Math.max(mn[1], snap(drag.h + dy));
        api.place(api.els()[drag.n.id], drag.n); api.drawEdges();
      } else {
        var p0 = sidePoint(drag.n, drag.side), c = bend(p0, drag.side, p, null);
        drag.temp.setAttribute('d', pathD(p0, c, p));
      }
    });
    function up(e) {
      if (!drag || e.pointerId !== drag.id) return;
      var d = drag; drag = null;
      if (d.k === 'link') {
        d.temp.remove();
        if (!d.moved || e.type === 'pointercancel') return;
        var p = api.world(e.clientX, e.clientY), under = document.elementFromPoint(e.clientX, e.clientY), te = under && under.closest('.bd-node');
        var to = te && root.contains(te) ? api.byId()[te.dataset.id] : null;
        if (to === d.n) return;
        remember();
        if (!to) {                                  // отпустили на пустом месте — там новая карточка
          to = add('text', [p[0] + SIZE.text[0] / 2 * (d.side === 'left' ? -1 : d.side === 'right' ? 1 : 0), p[1] + SIZE.text[1] / 2 * (d.side === 'top' ? -1 : d.side === 'bottom' ? 1 : 0)]);
        }
        var edge = {id: newId(taken()), fromNode: d.n.id, fromSide: d.side, toNode: to.id, toSide: nearestSide(to, p)};
        S.edges.push(edge); api.drawEdges();
        if (to.type === 'text' && !to.text) editText(to); else state();
        return;
      }
      if (d.moved) { api.layout(); state(); }
    }
    stage.addEventListener('pointerup', up); stage.addEventListener('pointercancel', up);
    stage.addEventListener('dblclick', function (e) {
      var t = under(e);
      if (t.closest('.bd-ta, .bd-pop, .bd-ui')) return;
      var hit = t.closest('.bd-ehit, .bd-elabel'); if (hit) { select('edge', hit.closest('[data-eid]').dataset.eid); editSelected(); return; }
      var ne = t.closest('.bd-node');
      if (ne && !(ne.classList.contains('bd-group') && !t.closest('.bd-glabel'))) { select('node', ne.dataset.id); editSelected(); return; }
      remember();
      editText(add('text', api.world(e.clientX, e.clientY)));
    });
    api.tap = function () { if (!drag) { if (editing) finishText(); select(null); } };
    // ссылки в карточках в редакторе не открываются: карточку здесь двигают
    stage.addEventListener('click', function (e) { if (e.target.closest('a')) e.preventDefault(); });

    /* ---------- панель и клавиши ---------- */
    tools.addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b || b.disabled) return;
      if (b.dataset.add) {
        if (editing) finishText();
        remember();
        var n = add(b.dataset.add, null, b.dataset.add === 'group' ? {label: 'Новая рамка'} : null);
        if (n.type === 'text') editText(n);
        else if (n.type === 'file') pickArticle(n, true);
        else editSelected();
      } else if (b.dataset.color != null) recolor(b.dataset.color);
      else if (b.dataset.act === 'edit') editSelected();
      else if (b.dataset.act === 'delete') remove();
      else if (b.dataset.act === 'ends') cycleEnds();
      else if (b.dataset.act === 'undo') step(undo, redo);
      else if (b.dataset.act === 'redo') step(redo, undo);
    });
    document.addEventListener('keydown', function (e) {
      var k = e.key, ctrl = e.ctrlKey || e.metaKey, code = e.code;
      if (ctrl && (code === 'KeyS')) { e.preventDefault(); save(); return; }
      if (typing(e.target) || editing || document.querySelector('dialog[open]')) return;
      if (ctrl && code === 'KeyZ') { e.preventDefault(); if (e.shiftKey) step(redo, undo); else step(undo, redo); return; }
      if (ctrl && code === 'KeyY') { e.preventDefault(); step(redo, undo); return; }
      if (ctrl || e.altKey) return;
      if (k === 'Delete' || k === 'Backspace') { if (api.sel) { e.preventDefault(); remove(); } return; }
      if (k === 'Enter' && api.sel) { e.preventDefault(); editSelected(); return; }
      if (k === 'Escape') { select(null); return; }
      if (k === '+' || k === '=') { pz.zoomAt(1.25, null, null, true); return; }
      if (k === '-') { pz.zoomAt(1 / 1.25, null, null, true); return; }
      var dir = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[k]; if (!dir) return;
      e.preventDefault();
      var n = selNode();
      if (!n) { pz.tx -= dir[0] * 60; pz.ty -= dir[1] * 60; pz.apply(); return; }
      remember();
      var s = e.shiftKey ? 1 : GRID, items = [n].concat(n.type === 'group' ? S.nodes.filter(function (o) { return inside(o, n); }) : []);
      items.forEach(function (o) { o.x += dir[0] * s; o.y += dir[1] * s; api.place(api.els()[o.id], o); });
      api.drawEdges(); api.layout();
    });

    /* ---------- сохранение ---------- */
    form.addEventListener('input', touch);
    form.addEventListener('submit', function (e) { e.preventDefault(); save(); });
    function save(force) {
      if (editing) finishText();
      if (saving) return saving;
      if (!form.title.value.trim()) { toast('error', 'Укажите название доски.'); form.title.focus(); return Promise.resolve(false); }
      say('Сохраняю…');
      var fd = new FormData();
      fd.append('csrf_token', cfg.csrf); fd.append('title', form.title.value); fd.append('category', form.category.value);
      if (form.is_secret.checked) fd.append('is_secret', '1');
      fd.append('base', base); if (force) fd.append('force', '1');
      var sent = snapshot();
      fd.append('board', new Blob([sent], {type: 'application/json'}), 'board.json');
      saving = fetch(cfg.urls.save, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
        .then(function (r) { return r.json(); })
        .then(function (j) {
          saving = null;
          if (j.ok) {
            base = j.updated_at;
            dirty = snapshot() !== sent;
            var d = new Date(); say(dirty ? 'Есть несохранённые изменения' : 'Сохранено в ' + ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2));
            if (j.edit && location.pathname !== decodeURI(j.edit)) history.replaceState(null, '', j.edit);
            document.querySelectorAll('[data-bde-view]').forEach(function (a) { a.href = j.view; });
            var crumb = document.querySelector('.crumbs [data-bde-view]'); if (crumb) crumb.textContent = j.title;
            cfg.urls.view = j.view;
            return true;
          }
          say('Не сохранено');
          if (j.conflict) return sure(j.error + ' Сохранить вашу версию поверх? Чужие правки останутся в истории изменений.', 'Сохранить поверх')
            .then(function (ok) { return ok ? save(true) : false; });
          toast('error', j.error || 'Не получилось сохранить доску.');
          return false;
        })
        .catch(function () {
          saving = null; say('Не сохранено');
          toast('error', 'Не получилось сохранить доску: нет связи с сайтом. Изменения остались на странице — попробуйте ещё раз.');
          return false;
        });
      return saving;
    }
    document.querySelectorAll('[data-bde-view]').forEach(function (a) {
      a.addEventListener('click', function (e) {
        if (!dirty) return;
        e.preventDefault();
        Promise.resolve(save()).then(function (ok) { if (ok) location.href = cfg.urls.view; });
      });
    });
    window.addEventListener('beforeunload', function (e) { if (dirty || editing) { e.preventDefault(); e.returnValue = ''; } });
    state();
    if (!S.nodes.length) say('Доска пустая: добавьте первую карточку');
  }

  function init(root) {
    if (root.dataset.ready || !window.PanZoom) return;
    root.dataset.ready = '1';
    var api = Board(root);
    if (root.dataset.mode === 'edit') editor(api);
  }
  function scan() { document.querySelectorAll('[data-board]').forEach(init); }
  scan();
  document.addEventListener('live:refreshed', scan);          // телевизор перерисовал экран (static/tv.js)
})();
