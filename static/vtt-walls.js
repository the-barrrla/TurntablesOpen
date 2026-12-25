/* Поле, фаза 4 — стены и двери в браузере (вызывается из static/vtt.js как VTTWalls(api), после инструментов и тумана):
   у Мастера — слой преград и инструмент «Стены» (ломаная, комната, коридор, «Дверь здесь», правка: вид, галочки, состояние
   двери, концы стены; «По картинке» — касание стены на карте, и сервер находит похожие, turntables/vtt_autowalls.py);
   у всех — значки дверей (игрок открывает дверь рядом со своей фишкой); у игрока — «встать в стартовую зону».
   Игроку и телевизору стены не приходят вообще — только видимые двери. Сервер — turntables/vtt_walls.py. */
window.VTTWalls = function (api) {
  'use strict';
  var G = window.VTTGeom, S = api.S, root = api.root, stage = api.stage, U = api.urls, ic = api.ic, toast = api.toast, over = api.over;
  var GM = api.mode === 'gm', TV = api.mode === 'tv', AS_TV = root.dataset.as === 'tv', VIEW = TV || AS_TV, EDIT = GM && !VIEW;
  var NS = 'http://www.w3.org/2000/svg';
  var KIND = {wall: 'Стена', door: 'Дверь', secret: 'Тайная дверь', window: 'Окно', grate: 'Решётка, бойница', invisible: 'Невидимая стена', curtain: 'Завеса', low: 'Низкая преграда'};
  var FLAGS = [[1, 'Не пройти'], [2, 'Не видно'], [4, 'Не светит'], [8, 'Область не проходит']];
  var STATE = {open: 'Открыта', closed: 'Закрыта', locked: 'Заперта'};
  var layer = document.createElementNS(NS, 'svg'); layer.setAttribute('class', 'vtt-walls'); layer.setAttribute('aria-hidden', 'true');
  var tokens = stage.querySelector('.vtt-tokens'); tokens.parentNode.insertBefore(layer, tokens);        // над туманом, под фишками
  var doorBox = document.createElement('div'); doorBox.className = 'vtt-doors'; over.appendChild(doorBox);
  var handles = document.createElement('div'); handles.className = 'vtt-whandles'; over.appendChild(handles);
  var mode = 'line', kind = 'wall', corr = 1, doorKind = 'door', pts = null, cur = null, sel = null, hd = null;
  var auto = null;                         // черновик «По картинке»: {taps, walls: [{s, on}], doors: [{s, on}], busy}
  function grid() { return api.grid(); }
  function on() { return EDIT && api.tool && api.tool() === 'walls'; }
  function walls() { return S.walls || []; }
  function byId(id) { return walls().filter(function (w) { return w.id === id; })[0] || null; }
  function isDoor(w) { return w.k === 'door' || w.k === 'secret'; }
  function blocks(w) { return (w.f & 1) && !(isDoor(w) && (w.d === 'open' || w.d === 'broken')); }
  function same(a, b) { return Math.abs(a[0] - b[0]) < .5 && Math.abs(a[1] - b[1]) < .5; }
  function post(f) { return api.post(U.wall, f); }
  function sure(text, yes) { return window.sure ? window.sure(text, yes) : Promise.resolve(confirm(text)); }
  /* что мешает пройти — для подписи пути и умного пути у Мастера */
  api.wallSegs = function () { return walls().filter(blocks).map(function (w) { return w.s; }); };
  api.lowSegs = function () { return walls().filter(function (w) { return w.k === 'low'; }).map(function (w) { return w.s; }); };

  /* ---------- отрисовка ---------- */
  function line(s, cls) { return '<line x1="' + s[0] + '" y1="' + s[1] + '" x2="' + s[2] + '" y2="' + s[3] + '" class="' + cls + '"/>'; }
  function drawLines() {
    layer.setAttribute('viewBox', '0 0 ' + S.field.w + ' ' + S.field.h);
    var h = '';
    if (EDIT) walls().forEach(function (w) { h += line(w.s, 'vw k-' + w.k + (w.d ? ' d-' + w.d : '') + (sel === w.id ? ' sel' : '') + (w.f & 1 || w.k === 'curtain' || w.k === 'low' ? '' : ' pass')); });
    if (pts && pts.length) {
      for (var i = 1; i < pts.length; i++) h += line(pts[i - 1].concat(pts[i]), 'vw prev');
      pts.forEach(function (p, i) { h += '<circle cx="' + p[0] + '" cy="' + p[1] + '" r="' + (i ? 5 : 7) + '" class="vw-dot' + (i ? '' : ' first') + '"/>'; });
    }
    if (cur && cur.segs) cur.segs.forEach(function (s) { h += line(s, 'vw prev'); });
    if (auto && on() && mode === 'auto') {
      auto.walls.forEach(function (a) { h += line(a.s, 'vw auto' + (a.on ? '' : ' off')); });
      auto.doors.forEach(function (a) { h += line(a.s, 'vw auto door' + (a.on ? '' : ' off')); });
      auto.taps.forEach(function (p) { h += '<circle cx="' + p[0] + '" cy="' + p[1] + '" class="vw-dot tap"/>'; });
    }
    layer.innerHTML = h;
    layer.classList.toggle('on', on());
  }
  var doorKey = '';
  function doorList() {
    if (EDIT) return walls().filter(isDoor).map(function (w) { return {id: w.id, s: w.s, open: w.d === 'open' || w.d === 'broken', broken: w.d === 'broken', locked: w.d === 'locked', secret: w.k === 'secret'}; });
    return S.doors || [];
  }
  function drawDoors() {
    var list = TV ? [] : doorList(), key = JSON.stringify(list);
    if (key === doorKey) return; doorKey = key;
    doorBox.innerHTML = list.map(function (d) {
      var tip = d.broken ? 'Дверь сломана, проход свободен' : d.secret ? 'Тайная дверь, игроки её не видят' : d.mine ? 'Тайная дверь, её заметил ваш герой' : d.locked ? 'Дверь заперта' : d.open ? 'Дверь открыта. Коснитесь, чтобы закрыть' : 'Дверь закрыта. Коснитесь, чтобы открыть';
      return '<button type="button" class="vdoor' + (d.open ? ' open' : '') + (d.locked ? ' locked' : '') + (d.secret ? ' secret' : '') + (d.mine ? ' mine' : '') + '" style="left:' + (d.s[0] + d.s[2]) / 2 + 'px;top:' + (d.s[1] + d.s[3]) / 2 + 'px" data-door="' + d.id + '" aria-label="' + tip + '" data-tip="' + tip + '"' + (VIEW ? ' disabled' : '') + '>' +
        ic(d.secret ? 'u-door-secret' : d.locked ? 'u-lock' : 'u-door') + '</button>';
    }).join('');
  }
  function drawHandles() {
    var w = on() && mode === 'pick' && sel != null ? byId(sel) : null;
    if (hd) return;                // идёт перетаскивание конца стены — ручки не пересоздаём
    handles.innerHTML = w ? [0, 1].map(function (e) { return '<button type="button" class="vwh" data-wh="' + e + '" style="left:' + w.s[e * 2] + 'px;top:' + w.s[e * 2 + 1] + 'px" aria-label="Конец стены: перетащите"></button>'; }).join('') : '';
  }
  function draw() { drawLines(); drawDoors(); drawHandles(); }
  function sub() { if (api.redrawSub && !root.querySelector('[data-vtt-sub] :focus')) api.redrawSub(); }

  /* ---------- двери: касание значка ---------- */
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-door]'); if (!b || VIEW) return;
    var id = +b.dataset.door;
    if (GM) { if (on() && mode === 'pick') { select(id); return; } post({action: 'door', id: id}); return; }
    post({action: 'door', id: id}).then(function (j) { if (j && j.ok && j.locked) toast('info', 'Заперто. Мастер видит, что вы пробуете дверь.'); });
  });

  /* ---------- стартовая зона: игрок сам ставит фишку своего героя ---------- */
  if (!GM && !VIEW) {
    var startBar = document.createElement('p'); startBar.className = 'vtt-ui vtt-startbar'; startBar.hidden = true;
    startBar.innerHTML = ic('u-flag') + ' Коснитесь клетки стартовой зоны, чтобы поставить свою фишку';
    stage.appendChild(startBar);
    var startCells = function () { var z = S.terrain && S.terrain.zones && S.terrain.zones.start; return z && !api.mine() && grid().type !== 'none' ? z.cells : null; };
    var prevOnTap = api.onTap;
    api.onTap = function (pt, e, dbl) {
      var cells = startCells();
      if (cells) {
        var c = G.cellOf(grid(), pt.x, pt.y);
        if (cells.some(function (x) { return x[0] === c[0] && x[1] === c[1]; })) {
          api.post(U.token, {action: 'enter', x: pt.x, y: pt.y}).then(function (j) { if (j && j.ok) toast('ok', 'Фишка поставлена. Тяните её, чтобы ходить.'); });
          return true;
        }
      }
      return prevOnTap ? prevOnTap(pt, e, dbl) : false;
    };
    api.on('state', function () { startBar.hidden = !startCells(); });
    startBar.hidden = !startCells();
  }
  if (!EDIT) { api.on('state', draw); api.on('field', draw); draw(); return; }

  /* ================= дальше — только Мастер: инструмент «Стены» ================= */
  function cell() { var g = grid(); return g.type === 'none' ? 70 : g.px; }
  function snapPt(p, free, skip) {          // к концам стен (чтобы не было щелей), затем к углам клеток
    var g = grid(), best = null, bd = cell() * .25, list = [];
    walls().forEach(function (w) { if (w.id !== skip) { list.push([w.s[0], w.s[1]]); list.push([w.s[2], w.s[3]]); } });
    (pts || []).forEach(function (q) { list.push(q); });
    list.forEach(function (q) { var d = Math.hypot(q[0] - p.x, q[1] - p.y); if (d < bd) { bd = d; best = q; } });
    if (best) return best.slice();
    if (free || g.type !== 'square') return [Math.round(p.x), Math.round(p.y)];
    return [g.ox + Math.round((p.x - g.ox) / g.px) * g.px, g.oy + Math.round((p.y - g.oy) / (g.py || g.px)) * (g.py || g.px)];
  }
  function nearest(pt, filter) {
    var lim = Math.max(12 / api.pz.z, cell() * .35), best = null;
    walls().forEach(function (w) { if (filter && !filter(w)) return; var d = G.segDist(pt.x, pt.y, w.s[0], w.s[1], w.s[2], w.s[3]); if (d < lim) { lim = d; best = w; } });
    return best;
  }
  function select(id) { sel = id; draw(); if (api.redrawSub) api.redrawSub(); }
  function addSegs(segs, k) {
    return post({action: 'add', segs: JSON.stringify(segs), kind: k || kind});
  }
  function lineDone(close) {
    var p = pts; pts = null;
    if (p && close && p.length >= 3) p = p.concat([p[0]]);
    if (p && p.length >= 2) { var segs = []; for (var i = 1; i < p.length; i++) segs.push(p[i - 1].concat(p[i])); addSegs(segs); }
    draw(); if (api.redrawSub) api.redrawSub();
  }
  function rectSegs(a, b) {
    if (Math.abs(a[0] - b[0]) < 4 || Math.abs(a[1] - b[1]) < 4) return null;
    return [[a[0], a[1], b[0], a[1]], [b[0], a[1], b[0], b[1]], [b[0], b[1], a[0], b[1]], [a[0], b[1], a[0], a[1]]];
  }
  function corrPt(e) {                    // коридор 5 фт. идёт по центрам клеток, 10 фт. — по линиям сетки
    var p = api.toMap(e.clientX, e.clientY), g = grid();
    if (e.shiftKey || g.type !== 'square') return [Math.round(p.x), Math.round(p.y)];
    return corr === 1 ? G.cellCenter(g, G.cellOf(g, p.x, p.y)) : [g.ox + Math.round((p.x - g.ox) / g.px) * g.px, g.oy + Math.round((p.y - g.oy) / (g.py || g.px)) * (g.py || g.px)];
  }
  function corrSegs(a, b) {
    var len = Math.hypot(b[0] - a[0], b[1] - a[1]); if (len < 4) return null;
    var ux = (b[0] - a[0]) / len, uy = (b[1] - a[1]) / len, half = corr * cell() / 2, ext = corr === 1 && grid().type === 'square' ? cell() / 2 : 0;
    var A = [a[0] - ux * ext, a[1] - uy * ext], B = [b[0] + ux * ext, b[1] + uy * ext], nx = -uy * half, ny = ux * half, r = function (v) { return Math.round(v * 100) / 100; };
    return [[r(A[0] + nx), r(A[1] + ny), r(B[0] + nx), r(B[1] + ny)], [r(A[0] - nx), r(A[1] - ny), r(B[0] - nx), r(B[1] - ny)]];
  }

  /* ---------- «По картинке»: черновик стен с сервера, лишнее Мастер снимает касанием ---------- */
  function segKey(s) { return s.map(function (v) { return Math.round(v / 4); }).join(','); }
  function autoOn(list) { return list.filter(function (a) { return a.on; }); }
  function autoNearest(pt) {
    var lim = Math.max(12 / api.pz.z, cell() * .3), best = null;
    auto.walls.concat(auto.doors).forEach(function (a) { var d = G.segDist(pt.x, pt.y, a.s[0], a.s[1], a.s[2], a.s[3]); if (d < lim) { lim = d; best = a; } });
    return best;
  }
  function autoRun(taps) {
    var prev = auto, off = {};
    if (prev) prev.walls.concat(prev.doors).forEach(function (a) { if (!a.on) off[segKey(a.s)] = 1; });     // снятое Мастером не возвращаем
    var mine = auto = {taps: taps, walls: prev ? prev.walls : [], doors: prev ? prev.doors : [], busy: true};
    draw(); if (api.redrawSub) api.redrawSub();
    post({action: 'auto', taps: JSON.stringify(taps)}).then(function (j) {
      if (auto !== mine) return;                                                   // пока искали, черновик сбросили
      auto.busy = false;
      if (j && j.ok) {
        var mk = function (s) { return {s: s, on: !off[segKey(s)]}; };
        auto.walls = j.walls.map(mk); auto.doors = j.doors.map(mk);
        if (!j.walls.length && !j.doors.length) toast('info', 'Новых стен такого вида не нашлось.');
        else if (j.samples < j.taps) toast('info', 'Одно из касаний пришлось не на стену, его пропустили.');
      } else {
        auto.taps = taps.slice(0, -1);
        if (!auto.taps.length) auto = null;
      }
      draw(); if (api.redrawSub) api.redrawSub();
    });
  }
  function autoAdd() {
    var ws = autoOn(auto.walls).map(function (a) { return a.s; }), ds = autoOn(auto.doors).map(function (a) { return a.s; });
    if (!ws.length && !ds.length) return;
    post({action: 'auto_add', walls: JSON.stringify(ws), doors: JSON.stringify(ds)}).then(function (j) {
      if (!j || !j.ok) return;
      toast('ok', 'Поставлено стен: ' + ws.length + (ds.length ? ', дверей: ' + ds.length : '') + '. Вернуть — отменой поля.');
      auto = null; draw(); if (api.redrawSub) api.redrawSub();
    });
  }
  function autoSub() {
    if (!auto) return note(S.field.aligned === false ? 'Сначала выровняйте сетку: по клетке видно, какой толщины стены' : 'Коснитесь середины стены на карте, и найдутся все похожие');
    if (auto.busy) return note('Ищу стены…');
    var nw = autoOn(auto.walls).length, nd = autoOn(auto.doors).length;
    return note('Стен: ' + nw + ', дверей: ' + nd + '. Касание линии убирает её, касание стены другого вида ищет и её') +
      '<button type="button" class="btn btn-small" data-w="auto-add"' + (nw + nd ? '' : ' disabled') + '>Поставить (' + (nw + nd) + ')</button>' +
      '<button type="button" class="btn btn-small btn-ghost" data-w="auto-reset">Сбросить</button>';
  }

  /* подпанель: её рисует static/vtt-tools.js, спрашивая api.subFor (цепочка: туман → стены) */
  var prevSub = api.subFor, prevPan = api.toolBlocksPan, prevTap = api.extTap;
  function seg(items, curv, attr) { return '<div class="seg">' + items.map(function (i) { return '<button type="button" ' + attr + '="' + i[0] + '" aria-pressed="' + (String(i[0]) === String(curv)) + '">' + i[1] + '</button>'; }).join('') + '</div>'; }
  function note(t) { return '<span class="btn btn-small btn-ghost" style="cursor: default">' + t + '</span>'; }
  function kindSelect(attr, curv, list) { return '<label class="vtt-sel">Вид <select ' + attr + '>' + list.map(function (k) { return '<option value="' + k + '"' + (k === curv ? ' selected' : '') + '>' + KIND[k] + '</option>'; }).join('') + '</select></label>'; }
  function card(w) {
    var h = kindSelect('data-wedit-kind', w.k, Object.keys(KIND));
    h += '<span class="vtt-wflags">' + FLAGS.map(function (f) { return '<label class="check small"><input type="checkbox" data-wflag="' + f[0] + '"' + (w.f & f[0] ? ' checked' : '') + '> ' + f[1] + '</label>'; }).join('') + '</span>';
    if (isDoor(w)) {
      h += seg(Object.keys(STATE).map(function (k) { return [k, STATE[k]]; }), w.d, 'data-wstate');
      h += '<label class="vtt-sel">Сл взлома <input type="number" min="1" max="40" inputmode="numeric" data-wdc="pick" value="' + (w.pick || '') + '"></label><label class="vtt-sel">выбивания <input type="number" min="1" max="40" inputmode="numeric" data-wdc="brk" value="' + (w.brk || '') + '"></label>';
      if (w.k === 'secret') {
        var seen = (S.wseen || {})[w.id] || [];
        h += '<label class="vtt-sel">Сл заметить <input type="number" min="1" max="40" inputmode="numeric" data-wdc="find" value="' + (w.find || '') + '" placeholder="нет"></label>' +
          (seen.length ? note('Заметили: ' + (seen.filter(function (x) { return x.ok; }).map(function (x) { return api.esc(x.n); }).join(', ') || 'никто')) : '') +
          '<button type="button" class="btn btn-small" data-w="reveal">' + ic('u-eye') + ' Показать игрокам</button>';
      }
    }
    h += '<label class="vtt-sel">КД <input type="number" min="1" max="40" inputmode="numeric" data-wdc="ac" value="' + (w.ac || '') + '"></label><label class="vtt-sel">Хиты <input type="number" min="1" max="10000" inputmode="numeric" data-wdc="hp" value="' + (w.hpm || '') + '" placeholder="нет"></label>';
    if (w.hpm) h += note(w.d === 'broken' ? 'сломана' : 'осталось ' + w.hp + ' из ' + w.hpm) + '<label class="vtt-sel">Урон <input type="number" min="1" inputmode="numeric" data-whit></label><button type="button" class="btn btn-small" data-w="hit">Ударить</button>';
    if (api.toughBtn) h += api.toughBtn(w);                 // материал, порог и защита — static/vtt-break.js
    return h + '<button type="button" class="btn btn-small btn-ghost" data-w="del">' + ic('u-trash') + ' Удалить</button>';
  }
  api.subFor = function (tool) {
    if (tool !== 'walls') return prevSub ? prevSub(tool) : null;
    var h = seg([['line', 'Ломаная'], ['room', 'Комната'], ['corr', 'Коридор'], ['door', 'Дверь здесь'], ['pick', 'Правка']], mode, 'data-wm');
    if (mode === 'line' || mode === 'room' || mode === 'corr') h += kindSelect('data-wkind', kind, ['wall', 'window', 'grate', 'invisible', 'curtain', 'low', 'door', 'secret']);
    if (mode === 'corr') h += seg([[1, '5 фт.'], [2, '10 фт.']], corr, 'data-wcorr');
    if (mode === 'line') h += pts ? '<button type="button" class="btn btn-small" data-w="done">Готово (' + pts.length + ')</button>' + (pts.length >= 3 ? '<button type="button" class="btn btn-small btn-ghost" data-w="close">Замкнуть</button>' : '') +
      '<button type="button" class="btn btn-small btn-ghost" data-w="back">Точка назад</button><button type="button" class="btn btn-small btn-ghost" data-w="cancel">Отмена</button>' : note('Касание ставит точку, двойное касание заканчивает');
    if (mode === 'room') h += note('Проведите по диагонали, и встанут четыре стены');
    if (mode === 'corr') h += note('Проведите вдоль коридора, и встанут две стены');
    if (mode === 'door') h += seg([['door', 'Дверь'], ['secret', 'Тайная'], ['window', 'Окно']], doorKind, 'data-wdoor') + note('Коснитесь стены, чтобы сделать проём в клетку');
    if (mode === 'pick') { var w = sel != null ? byId(sel) : null; h += w ? card(w) : note(walls().length ? 'Коснитесь стены или двери' : 'Стен пока нет'); }
    if (mode === 'auto') return h + autoSub();
    if (mode !== 'pick' || !byId(sel)) h += '<button type="button" class="btn btn-small btn-ghost" data-w="rooms">Из комнат тумана</button><button type="button" class="btn btn-small btn-ghost" data-w="auto">По картинке</button>' + (walls().length ? '<button type="button" class="btn btn-small btn-ghost" data-w="clear">Убрать все (' + walls().length + ')</button>' : '');
    return h;
  };
  api.toolBlocksPan = function (tool) { return tool === 'walls' ? (mode === 'room' || mode === 'corr') : (prevPan ? prevPan(tool) : false); };
  api.extTap = function (tool, pt, e, dbl) {
    if (tool !== 'walls') return prevTap ? prevTap(tool, pt, e, dbl) : false;
    if (mode === 'line') {
      var p = snapPt(pt, e.shiftKey);
      if (pts && pts.length >= 2 && (dbl || same(p, pts[pts.length - 1]))) { lineDone(false); return true; }
      if (pts && pts.length >= 3 && same(p, pts[0])) { lineDone(true); return true; }
      if (!pts || !same(p, pts[pts.length - 1])) pts = (pts || []).concat([p]);
      draw(); if (api.redrawSub) api.redrawSub();
    } else if (mode === 'door') {
      var w = nearest(pt, function (x) { return !isDoor(x); });
      if (w) post({action: 'door_here', id: w.id, x: pt.x, y: pt.y, kind: doorKind}).then(function (j) { if (j && j.ok) toast('ok', KIND[doorKind] + ' поставлена.'); });
      else toast('info', walls().length ? 'Коснитесь стены, и в ней появится проём.' : 'Сначала нарисуйте стену.');
    } else if (mode === 'pick') {
      var hit = nearest(pt); select(hit ? hit.id : null);
    } else if (mode === 'auto') {
      if (auto && auto.busy) return true;
      var a = auto && autoNearest(pt);
      if (a) { a.on = !a.on; draw(); if (api.redrawSub) api.redrawSub(); return true; }
      if (auto && auto.taps.length >= 8) { toast('info', 'Образцов уже восемь. Сбросьте черновик, чтобы начать заново.'); return true; }
      autoRun((auto ? auto.taps : []).concat([[Math.round(pt.x), Math.round(pt.y)]]));
    }
    return true;
  };

  /* комната и коридор — протяжкой */
  stage.addEventListener('pointerdown', function (e) {
    if (!on() || (mode !== 'room' && mode !== 'corr') || e.target.closest('.vtt-ui, .vtt-over button')) return;
    if (cur) { cur.two = true; cur.segs = null; drawLines(); return; }           // второй палец — масштаб: фигуру бросаем
    cur = {pid: e.pointerId, a: mode === 'corr' ? corrPt(e) : snapPt(api.toMap(e.clientX, e.clientY), e.shiftKey), segs: null};
  });
  stage.addEventListener('pointermove', function (e) {
    if (!cur || cur.pid !== e.pointerId || cur.two) return;
    cur.segs = mode === 'room' ? rectSegs(cur.a, snapPt(api.toMap(e.clientX, e.clientY), e.shiftKey)) : corrSegs(cur.a, corrPt(e));
    drawLines();
  });
  function up(e) {
    if (!cur || cur.pid !== e.pointerId) return;
    var d = cur; cur = null;
    if (!d.two && e.type === 'pointerup' && d.segs) addSegs(d.segs);
    drawLines();
  }
  stage.addEventListener('pointerup', up); stage.addEventListener('pointercancel', up);

  /* концы выбранной стены — перетаскиванием */
  handles.addEventListener('pointerdown', function (e) {
    var b = e.target.closest('[data-wh]'), w = byId(sel); if (!b || !w) return;
    e.preventDefault(); e.stopPropagation();
    try { b.setPointerCapture(e.pointerId); } catch (_) {}
    hd = {el: b, end: +b.dataset.wh, pid: e.pointerId, id: w.id, s: w.s.slice(), moved: false};
  });
  handles.addEventListener('pointermove', function (e) {
    if (!hd || e.pointerId !== hd.pid) return;
    var w = byId(hd.id); if (!w) return;
    var p = snapPt(api.toMap(e.clientX, e.clientY), e.shiftKey, hd.id);
    w.s[hd.end * 2] = p[0]; w.s[hd.end * 2 + 1] = p[1];
    hd.el.style.left = p[0] + 'px'; hd.el.style.top = p[1] + 'px'; hd.moved = true; api.hold = true;
    drawLines();
  });
  function hEnd(e) {
    if (!hd || e.pointerId !== hd.pid) return;
    var d = hd, w = byId(d.id); hd = null; api.hold = false;
    if (!w || !d.moved) { draw(); return; }
    if (e.type !== 'pointerup' || Math.hypot(w.s[2] - w.s[0], w.s[3] - w.s[1]) < 2) { w.s = d.s; draw(); return; }
    var m = {}; m[d.id] = w.s;
    post({action: 'edit', id: d.id, pts: JSON.stringify(m)}).then(function (j) { if (!j || !j.ok) api.poll('full'); });
    draw();
  }
  handles.addEventListener('pointerup', hEnd); handles.addEventListener('pointercancel', hEnd);

  /* кнопки и поля подпанели */
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-wm], [data-wcorr], [data-wdoor], [data-wstate], [data-w]'); if (!b || !on()) return;
    var d = b.dataset;
    if (d.wm) { mode = d.wm; pts = null; cur = null; if (mode !== 'pick') sel = null; }
    else if (d.wcorr) corr = +d.wcorr;
    else if (d.wdoor) doorKind = d.wdoor;
    else if (d.wstate) { if (sel != null) post({action: 'door', id: sel, state: d.wstate}); return; }
    else if (d.w === 'done') { lineDone(false); return; } else if (d.w === 'close') { lineDone(true); return; }
    else if (d.w === 'back') { pts = pts && pts.length > 1 ? pts.slice(0, -1) : null; }
    else if (d.w === 'cancel') pts = null;
    else if (d.w === 'del') { if (sel != null) { var id = sel; sel = null; post({action: 'del', id: id}); } }
    else if (d.w === 'hit') { var hi = root.querySelector('[data-whit]'); if (sel != null && hi && +hi.value > 0) post({action: 'hit', id: sel, dmg: hi.value}).then(function () { if (api.redrawSub) api.redrawSub(); }); return; }
    else if (d.w === 'reveal') { if (sel != null) post({action: 'reveal', id: sel}).then(function (j) { if (j && j.ok) toast('ok', 'Дверь показана игрокам.'); }); return; }
    else if (d.w === 'auto') { mode = 'auto'; pts = null; cur = null; sel = null; }
    else if (d.w === 'auto-add') { if (auto && !auto.busy) autoAdd(); return; }
    else if (d.w === 'auto-reset') auto = null;
    else if (d.w === 'rooms') { post({action: 'from_rooms'}).then(function (j) { if (j && j.ok) toast('ok', 'Стены поставлены по комнатам тумана: ' + j.ids.length + '.'); }); return; }
    else if (d.w === 'clear') { sure('Убрать все стены и двери с поля? Это можно вернуть отменой поля.', 'Убрать').then(function (ok) { if (ok) { sel = null; post({action: 'clear'}); } }); return; }
    draw(); if (api.redrawSub) api.redrawSub();
  });
  root.addEventListener('change', function (e) {
    var t = e.target; if (!on()) return;
    if (t.matches('[data-wkind]')) { kind = t.value; return; }
    if (sel == null) return;
    if (t.matches('[data-wedit-kind]')) post({action: 'edit', id: sel, kind: t.value});
    else if (t.matches('[data-wflag]')) { var f = 0; root.querySelectorAll('[data-wflag]').forEach(function (c) { if (c.checked) f |= +c.dataset.wflag; }); post({action: 'edit', id: sel, flags: f}); }
    else if (t.matches('[data-wdc]')) { var m = {action: 'edit', id: sel}; m[t.dataset.wdc] = t.value || '0'; post(m); }
  });
  document.addEventListener('keydown', function (e) {
    if (!on() || document.querySelector('dialog[open]') || (e.target.closest && e.target.closest('input, textarea, select'))) return;
    var k = e.code, done = true;
    if (k === 'Escape' && (pts || cur || sel != null || auto)) { pts = null; cur = null; sel = null; auto = null; }
    else if (k === 'Enter' && pts) { lineDone(false); }
    else if (k === 'Backspace' && pts) { pts = pts.length > 1 ? pts.slice(0, -1) : null; }
    else if ((k === 'Delete' || k === 'Backspace') && sel != null && mode === 'pick') { var id = sel; sel = null; post({action: 'del', id: id}); }
    else done = false;
    if (done) { e.preventDefault(); e.stopImmediatePropagation(); draw(); if (api.redrawSub) api.redrawSub(); }
  }, true);

  var wallKey = '';
  api.on('state', function () {
    if (sel != null && !byId(sel)) sel = null;
    var key = JSON.stringify(walls());
    draw();
    if (key !== wallKey) { wallKey = key; if (on()) sub(); }
  });
  api.on('field', draw);
  api.on('tool', function () { pts = null; cur = null; sel = null; auto = null; draw(); });
  draw();
};
