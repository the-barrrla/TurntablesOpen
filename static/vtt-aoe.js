/* Поле, фаза 6 — шаблоны областей в браузере (вызывается из static/vtt.js как VTTAoe(api)):
   сфера, конус, куб, линия, цилиндр. Шаблоны видят все (и телевизор): подсвечены задетые клетки и контур фигуры.
   Режим «Область»: протянуть по полю — точка начала и направление; плашка внизу — форма, размер, цвет, «огибает углы».
   У выбранной области — кто задет (Мастеру — все, игроку — видимые) и действия: Мастер — «Открыть действие»,
   «Оставить зоной», «Принять»; игрок — предлагает («Мастер применяет»). Считает сервер (turntables/vtt_aoe.py);
   предпросмотр при перетаскивании — static/vtt-geom.js (без стен: их знает только сервер). */
window.VTTAoe = function (api) {
  'use strict';
  var G = window.VTTGeom, S = api.S, root = api.root, stage = api.stage, U = api.urls, ic = api.ic, esc = api.esc, toast = api.toast, over = api.over;
  var GM = api.mode === 'gm', TV = api.mode === 'tv', VIEW = TV || root.dataset.as === 'tv', EDIT = GM && !VIEW;
  var NS = 'http://www.w3.org/2000/svg';
  var SHAPE = {sphere: 'Сфера', cone: 'Конус', cube: 'Куб', line: 'Линия', cylinder: 'Цилиндр'};
  var SIZES = {sphere: [5, 10, 15, 20, 30], cylinder: [5, 10, 20, 40], cone: [15, 30, 60], line: [30, 60, 100], cube: [5, 10, 15, 20]};
  var COLOR = {fire: 'огонь', cold: 'холод', acid: 'кислота', lightning: 'молния', poison: 'яд', necrotic: 'некротика', radiant: 'излучение', force: 'сила', thunder: 'звук', psychic: 'психика'};
  var layer = document.createElementNS(NS, 'svg'); layer.setAttribute('class', 'vtt-aoe'); layer.setAttribute('aria-hidden', 'true');
  var tokens = stage.querySelector('.vtt-tokens'); tokens.parentNode.insertBefore(layer, tokens);
  var labels = document.createElement('div'); labels.className = 'vtt-aoelabels'; over.appendChild(labels);
  var bar = document.createElement('div'); bar.className = 'vtt-ui vtt-aoebar'; bar.hidden = true; stage.appendChild(bar);
  var mode = false, draft = {t: 'sphere', size: 20, w: 5, a: 0, color: 'fire', wrap: false, name: '', sp: '', me: false}, book = {key: null, list: []}, cur = null, pd = null, prev = null, hitsOf = null, hits = [], high = [], key = '', moreOpen = false;
  var ask = {ab: 'dex', dc: '', dice: '', dt: 'bludg', half: true, open: false};          // «Спасброски без заклинателя»: набранное не теряется, когда плашка перерисована
  var ABS = {str: 'Сила', dex: 'Ловкость', con: 'Телосложение', int: 'Интеллект', wis: 'Мудрость', cha: 'Харизма'}, DT = Object.assign({bludg: 'дробящий', pierce: 'колющий', slash: 'рубящий'}, COLOR);
  var WHEN = {enter: 'Вход', start: 'Начало хода', end: 'Конец хода', step: 'Каждые 5 фт.'}, CONDS = [], rule = null, zf = {}, zOpen = false;          // когда зона срабатывает: числа с сервера и правка Мастера
  if (EDIT) { var meta = root.querySelector('[data-vtt-meta]'); CONDS = ((meta && JSON.parse(meta.textContent).many) || {}).conds || []; }
  function grid() { return api.grid(); }
  function list() { return S.aoes || []; }
  function byId(id) { return list().filter(function (o) { return o.id === id; })[0] || null; }
  function post(f) { return api.post(U.aoe, f); }
  function on() { return mode && !VIEW; }

  /* ---------- заклинание области: форма, размер, цвет и урон приходят вместе с ним ---------- */
  function casterTok() {               // чьё заклинание: у игрока — его герой, у Мастера — выделенная фишка, иначе тот, чей ход
    if (!GM) return api.mine ? api.mine() : null;
    var s = api.selected ? api.selected() : [], t = s.length === 1 ? S.tokens[s[0]] : null;
    if (t && t.cb == null && t.kind !== 'pc' && t.kind !== 'npc') t = null;
    return t || Object.keys(S.tokens).map(function (i) { return S.tokens[i]; }).filter(function (x) { return S.combat && S.combat.turn && x.key === S.combat.turn; })[0] || null;
  }
  function casterKey() { var t = casterTok(); return t ? (GM ? t.actor : t.key) || '' : ''; }
  function loadBook() {
    var k = casterKey(); if (k === book.key) return;
    book = {key: k, list: []}; if (draft.sp) take('');
    if (!k) return;
    fetch(U.aoe + '/spells?actor=' + encodeURIComponent(k), {headers: {'X-Requested-With': 'fetch'}}).then(function (r) { return r.json(); }).then(function (j) {
      if (book.key !== k || !j || !j.ok) return; book.list = j.spells; drawBar();
    }).catch(function () { if (book.key === k) book.key = null; });
  }
  function spell(id) { return book.list.filter(function (x) { return x.id === id; })[0] || null; }
  function take(id) {
    var s = spell(id);
    if (!s) { draft.sp = ''; draft.me = draft.ride = false; draft.name = ''; return; }
    Object.assign(draft, {sp: s.id, me: s.me, ride: s.ride && (s.t === 'sphere' || s.t === 'cylinder'), name: s.name, t: s.t, size: s.size, w: s.w, color: s.color, wrap: false});
  }
  function spellPick() {
    if (!book.list.length) return ['', ''];
    var lv = {}; book.list.forEach(function (s) { (lv[s.level] = lv[s.level] || []).push(s); });
    var s = spell(draft.sp);
    return ['<select data-ab-spell aria-label="Заклинание"><option value="">Без заклинания</option>' + Object.keys(lv).map(function (l) {
      return '<optgroup label="' + (l === '0' ? 'Заговоры' : l + ' круг') + '">' + lv[l].map(function (x) { return '<option value="' + x.id + '"' + (x.id === draft.sp ? ' selected' : '') + '>' + esc(x.name) + '</option>'; }).join('') + '</optgroup>'; }).join('') +
      '</select>', s ? '<p class="va-line">' + esc([s.line, SHAPE[s.t].toLowerCase() + ' ' + s.size + ' фт.', s.conc ? 'концентрация' : ''].filter(Boolean).join(' · ')) + '</p>' : ''];
  }
  /* область ездит с фишкой: рисуем там, где фишка сейчас (её могли ещё не отпустить), клетки до ответа сервера считаем сами */
  function here(o) {
    var p = o.at != null && api.spot(o.at); if (!p) return o;
    var x = p[0] + (o.off ? o.off[0] : 0), y = p[1] + (o.off ? o.off[1] : 0);
    if (Math.abs(x - o.s.x) < 1 && Math.abs(y - o.s.y) < 1) return o;
    var s = Object.assign({}, o.s, {x: x, y: y});
    return Object.assign({}, o, {s: s, cells: grid().type === 'square' ? G.aoeCells(grid(), s, (S.field.rules || {}).aoe || 'half') : []});
  }
  function px(ft) { var g = grid(); return ft / (g.ft || 5) * (g.type === 'none' ? 70 : g.px); }
  function outline(s) {               // контур фигуры в пикселях карты
    var a = (s.a || 0) * Math.PI / 180, dx = Math.cos(a), dy = Math.sin(a), L = px(s.size + (s.pad || 0)), el;
    if (s.t === 'sphere' || s.t === 'cylinder') { el = document.createElementNS(NS, 'circle'); el.setAttribute('cx', s.x); el.setAttribute('cy', s.y); el.setAttribute('r', L); return el; }
    var hw = s.t === 'line' ? px(s.w || 5) / 2 : L / 2, ex = s.x + dx * L, ey = s.y + dy * L;
    var pts = s.t === 'cone' ? [[s.x, s.y], [ex - dy * hw, ey + dx * hw], [ex + dy * hw, ey - dx * hw]] : [[s.x - dy * hw, s.y + dx * hw], [ex - dy * hw, ey + dx * hw], [ex + dy * hw, ey - dx * hw], [s.x + dy * hw, s.y - dx * hw]];
    el = document.createElementNS(NS, 'polygon'); el.setAttribute('points', pts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' ')); return el;
  }
  function cellsPath(cells) {
    var g = grid(), w = g.px, h = g.py || g.px;
    return cells.map(function (c) { return 'M' + (g.ox + c[0] * w) + ' ' + (g.oy + c[1] * h) + 'h' + w + 'v' + h + 'h' + (-w) + 'z'; }).join('');
  }
  function drawOne(o, cls) {
    var gEl = document.createElementNS(NS, 'g'); gEl.setAttribute('class', 'va c-' + (o.color || 'fire') + ' ' + cls);
    if (o.cells && o.cells.length && grid().type === 'square') { var p = document.createElementNS(NS, 'path'); p.setAttribute('d', cellsPath(o.cells)); p.setAttribute('class', 'va-cells'); gEl.appendChild(p); }
    var out = outline(o.s); out.setAttribute('class', 'va-out'); gEl.appendChild(out);
    var dot = document.createElementNS(NS, 'circle'); dot.setAttribute('cx', o.s.x); dot.setAttribute('cy', o.s.y); dot.setAttribute('r', 5); dot.setAttribute('class', 'va-dot'); gEl.appendChild(dot);
    if (o.at != null) { gEl.dataset.at = o.at; dot.remove(); }
    layer.appendChild(gEl);
  }
  function draw(force) {
    var k = JSON.stringify([list(), list().map(function (o) { return o.at != null ? api.spot(o.at) : 0; }), grid().px, grid().ox, grid().oy, cur, prev, on()]);
    if (k === key && !force) return; key = k;
    layer.setAttribute('viewBox', '0 0 ' + S.field.w + ' ' + S.field.h);
    layer.innerHTML = ''; var h = '';
    list().forEach(function (o) {
      if (prev && prev.id === o.id) return;                     // её сейчас тянут — рисуем предпросмотр
      o = here(o); var top = o.at != null && o.s.pad != null ? o.s.y - px(o.s.size + o.s.pad) : o.s.y;          // круг на фишке подписан сверху, а не поверх неё
      drawOne(o, (o.proposed ? 'proposed' : '') + (cur === o.id ? ' sel' : '') + (o.zone ? ' zone' : ''));
      var name = (o.name || SHAPE[o.s.t] + ' ' + o.s.size + ' фт.') + (function (x) { x = x.filter(Boolean); return x.length ? ' (' + x.join(', ') + ')' : ''; })([o.proposed ? 'предлагает ' + (o.who || 'игрок') : '', left(o)]);
      h += '<button type="button" class="vaoe-label c-' + (o.color || 'fire') + (cur === o.id ? ' sel' : '') + '" style="left:' + o.s.x + 'px;top:' + top + 'px" data-aoe="' + o.id + '"' + (o.at != null ? ' data-at="' + o.at + '"' : '') + (VIEW ? ' disabled' : '') + '>' + esc(name) + '</button>';
    });
    if (prev) drawOne(prev, 'prev');
    labels.innerHTML = h;
    root.classList.toggle('vtt-aoe-on', on());
  }
  function glow() {
    Object.keys(api.els).forEach(function (id) { api.els[id].classList.toggle('aoe-hit', cur != null && hitsOf === cur && hits.some(function (x) { return x.id === +id; })); });
  }
  function loadHits() {
    var id = cur; if (id == null) { hits = []; hitsOf = null; glow(); drawBar(); return; }
    return post({action: 'targets', id: id}).then(function (j) { if (cur !== id) return; hits = (j && j.ok && j.hits) || []; high = (j && j.ok && j.high) || []; rule = (j && j.ok && j.rule) || null; hitsOf = id; glow(); drawBar(); });
  }
  function left(o) { return o.zone ? 'зона' + (o.zone.left ? ', ещё ' + o.zone.left + ' р.' : '') : ''; }
  /* «Срабатывает»: когда зона спрашивает сама и что; меняется сразу, без кнопки «Сохранить» */
  function zoneBlock(o) {
    var r = rule, f = function (k) { return zf[k] != null ? zf[k] : r[k]; };
    if (!r) return '';
    return '<details class="va-ask va-trig"' + (zOpen ? ' open' : '') + '><summary><span data-zline>' + lineOf(r) + '</span></summary>' +
      '<div class="seg va-when" role="group" aria-label="Когда срабатывает">' + Object.keys(WHEN).map(function (w) { return '<button type="button" data-zw="' + w + '" aria-pressed="' + (r.when.indexOf(w) >= 0) + '">' + WHEN[w] + '</button>'; }).join('') + '</div>' +
      '<div class="va-askrow"><label>Спасбросок<select data-zf="ab"><option value="">Без спасброска</option>' + opts(ABS, r.ab) + '</select></label>' +
      '<label>Сл<input type="number" min="1" max="40" inputmode="numeric" data-zf="dc" value="' + esc(f('dc') || '') + '" placeholder="15"></label>' +
      '<label>Урон<input data-zf="dice" maxlength="12" value="' + esc(f('dice')) + '" placeholder="2к6"></label>' +
      '<label>Вид<select data-zf="dt">' + opts(DT, r.dt) + '</select></label>' +
      '<label class="wide">Состояние<select data-zf="cond"><option value="">Нет</option>' + CONDS.map(function (c) { return '<option value="' + c[0] + '"' + (c[0] === r.cond ? ' selected' : '') + '>' + c[1] + '</option>'; }).join('') + '</select></label>' +
      (o.zone.conc ? '' : '<div class="va-rounds"><span>Срок, раундов</span><span class="stepper"><button type="button" data-zr="-1" aria-label="Срок: меньше">−</button><input type="number" min="0" max="100" inputmode="numeric" data-zround value="' + (o.zone.left || 0) + '" aria-label="Срок, раундов: 0 — без срока"><button type="button" data-zr="1" aria-label="Срок: больше">+</button></span></div>') + '</div>' +
      '<div class="row"><label class="switch"><input type="checkbox" data-zf="half"' + (r.half ? ' checked' : '') + '><span class="slider"></span> Спасся — половина</label>' +
      '<label class="switch"><input type="checkbox" data-zf="foes"' + (r.foes ? ' checked' : '') + '><span class="slider"></span> Своих не трогает</label></div></details>';
  }
  function lineOf(r) { return r.when.length ? '<b>Срабатывает:</b> ' + esc(r.line) : '<b>Сама не срабатывает</b>'; }
  function zoneSave(more) {          // сервер хранит только отличие от заклинания
    var o = cur != null ? byId(cur) : null; if (!o || !rule) return;
    var d = {when: rule.when, ab: rule.ab, dc: rule.dc, dice: rule.dice, dt: rule.dt, half: rule.half, cond: rule.cond, foes: rule.foes};
    Object.assign(d, zf, more || {});
    if (d.dice && !d.dt) d.dt = 'bludg';
    post({action: 'edit', id: o.id, zone: '1', do: JSON.stringify(d)}).then(function (j) {
      if (!j || !j.ok) return;
      zf = {}; return loadHits();
    }).then(function () { var l = bar.querySelector('[data-zline]'); if (l && rule) l.innerHTML = lineOf(rule); });
  }
  function zoneRounds(n) { var o = cur != null ? byId(cur) : null; if (o) post({action: 'edit', id: o.id, zone: '1', rounds: Math.max(0, Math.min(100, Math.round(n) || 0))}).then(function () { drawBar(); }); }
  function select(id) { cur = id; hits = []; hitsOf = null; rule = null; zf = {}; zOpen = false; draw(true); drawBar(); if (id != null) loadHits(); else glow(); }

  /* ---------- плашка ---------- */
  function seg(items, curv, attr) { return '<div class="seg">' + items.map(function (i) { return '<button type="button" ' + attr + '="' + i[0] + '" aria-pressed="' + (String(i[0]) === String(curv)) + '">' + i[1] + '</button>'; }).join('') + '</div>'; }
  function opts(m, v) { return Object.keys(m).map(function (k) { return '<option value="' + k + '"' + (k === v ? ' selected' : '') + '>' + m[k] + '</option>'; }).join(''); }
  function aloft() { return Object.keys(S.tokens).some(function (i) { return S.tokens[i].elev; }); }          // высоту точки спрашиваем, только если на поле кто-то не на земле
  function drawBar() {
    var o = cur != null ? byId(cur) : null;
    bar.hidden = !(on() || o);
    if (on()) loadBook();
    if (bar.hidden) { bar.innerHTML = ''; return; }
    if (bar.contains(document.activeElement) && document.activeElement.matches('input, select')) return;         // не сбиваем ввод
    var s = o ? o.s : draft, h = '';
    if (o) {
      var own = EDIT || o.mine;
      h += '<div class="va-head"><b>' + esc(o.name || SHAPE[s.t] + ' ' + s.size + ' фт.') + '</b>' + (function (x) { x = x.filter(Boolean); return x.length ? ' (' + x.join(', ') + ')' : ''; })([o.proposed ? 'предлагает ' + esc(o.who || 'игрок') : '', left(o)]) +
        '<button type="button" class="icon-btn" data-ab="none" aria-label="Снять выбор">×</button></div>';
      h += '<p class="va-hits">' + (hitsOf !== o.id ? 'Считаю, кто задет…' : hits.length ? 'Задеты: ' + hits.map(function (x) {
        return '<span class="' + (x.ally ? 'ally' : '') + (x.hidden ? ' hid' : '') + '">' + esc(x.name) + (x.self ? ' (сам)' : x.ally ? ' (союзник!)' : '') + (x.cover ? ' · укрытие ' + x.cover.name + (x.cover.ac ? ' (+' + x.cover.ac + ' к спасброску ЛОВ)' : '') : '') + (x.hidden ? ' · спрятан' : '') + '</span>'; }).join(', ') : 'Никто не задет.') + (hitsOf === o.id && high.length ? ' <span class="far">Не достаёт: ' + high.map(esc).join(', ') + '.</span>' : '') + '</p>';
      h += '<div class="row">';
      if (EDIT) {
        h += '<button type="button" class="btn btn-small" data-ab="apply">' + ic('u-action') + ' Открыть действие</button>' +
          (o.proposed ? '<button type="button" class="btn btn-small" data-ab="accept">Принять</button>' : '') +
          '<button type="button" class="btn btn-small btn-ghost" data-ab="zone" aria-pressed="' + !!o.zone + '">' + (o.zone ? 'Зона ✓' : 'Оставить зоной') + '</button>';
      } else if (o.mine) h += '<span class="chip on">Мастер применяет</span>';
      if (own) h += '<button type="button" class="btn btn-small btn-ghost" data-ab="del">' + ic('u-trash') + ' Убрать</button>';
      h += '</div>';
      if (own && o.at == null && api.stepper && (s.z || aloft())) h += '<div class="vtt-high" data-ab-high><span>Точка над землёй, фт.</span>' + api.stepper(0, s.z || 0, 'Высота точки') + '</div>';
      if (EDIT) h += '<label class="switch"><input type="checkbox" data-ab-at' + (o.at != null ? ' checked' : '') + '><span class="slider"></span> Ездит с фишкой' + (o.at != null && S.tokens[o.at] ? ': ' + esc(S.tokens[o.at].name) : '') + '</label>';
      if (EDIT && o.zone && !o.sp && o.actor) h += '<label class="switch"><input type="checkbox" data-ab-conc' + (o.zone.conc ? ' checked' : '') + '><span class="slider"></span> Пока концентрация</label>';
      if (EDIT && o.zone) h += zoneBlock(o);
      if (EDIT && o.zone && (!rule || !rule.ok || !rule.when.length)) h += '<label class="va-zone">Подсказка вам, когда фишка войдёт <input data-ab-ztext maxlength="200" value="' + esc(o.zone.text || '') + '" placeholder="4к4 рубящего при входе и в начале хода"></label>';
      if (EDIT && !o.sp && U.saves) h += '<details class="va-ask"' + (ask.open ? ' open' : '') + '><summary class="vtt-muted">Спасброски без заклинателя: ловушка, обвал, взрыв</summary><div class="va-askrow">' +
        '<label>Спасбросок<select data-ask="ab">' + opts(ABS, ask.ab) + '</select></label><label>Сл<input type="number" min="1" max="40" inputmode="numeric" data-ask="dc" value="' + esc(ask.dc) + '" placeholder="15"></label>' +
        '<label>Урон<input data-ask="dice" maxlength="12" value="' + esc(ask.dice) + '" placeholder="8к6"></label><label>Вид<select data-ask="dt">' + opts(DT, ask.dt) + '</select></label></div>' +
        '<div class="row"><label class="switch"><input type="checkbox" data-ask="half"' + (ask.half ? ' checked' : '') + '><span class="slider"></span> Спасся — половина</label><button type="button" class="btn btn-ghost btn-small" data-ab="ask">Просить спасброски</button></div></details>';
      if (own && on()) h += '<details class="va-more"' + (moreOpen ? ' open' : '') + '><summary class="vtt-muted">Форма, размер, цвет (или протяните по полю заново)</summary>';
    } else {
      var pick = spellPick();
      h += '<div class="va-head"><b>' + ic('u-aoe') + ' Область</b>' + pick[0] + '<button type="button" class="icon-btn" data-ab="off" aria-label="Выйти из режима «Область»">×</button></div>' + pick[1];
      if (draft.sp) h += '<details class="va-more"' + (moreOpen ? ' open' : '') + '><summary class="vtt-muted">Форма, размер, цвет</summary>';
    }
    if (on() && (!o || EDIT || o.mine)) {
      h += seg(Object.keys(SHAPE).map(function (k) { return [k, SHAPE[k]]; }), s.t, 'data-ab-t') +
        '<div class="row">' + seg(SIZES[s.t].map(function (v) { return [v, v]; }), s.size, 'data-ab-size') + '<label class="vtt-sel">фт. <input type="number" min="5" max="500" step="5" inputmode="numeric" data-ab-sizein value="' + s.size + '"></label>' +
        (s.t === 'line' ? seg([[5, 'ширина 5'], [10, '10']], s.w || 5, 'data-ab-w') : '') + '</div>' +
        '<div class="row"><label class="vtt-sel">Цвет <select data-ab-color>' + Object.keys(COLOR).map(function (k) { return '<option value="' + k + '"' + (k === ((o && o.color) || draft.color) ? ' selected' : '') + '>' + COLOR[k] + '</option>'; }).join('') + '</select></label>' +
        '<label class="switch"><input type="checkbox" data-ab-wrap' + ((o ? o.wrap : draft.wrap) ? ' checked' : '') + '><span class="slider"></span> Огибает углы</label>' +
        '<label class="vtt-sel">Название <input data-ab-name maxlength="40" value="' + esc((o && o.name) || draft.name) + '" placeholder="Огненный шар"></label></div>';
      if (o || draft.sp) h += '</details>';
      if (!o) h += '<p class="vtt-muted">' + (draft.ride && casterTok() ? 'Коснитесь поля: область встанет вокруг фишки и поедет вместе с ней. ' : draft.me && casterTok() ? 'Протяните по полю в нужную сторону: область начнётся от фишки. ' : 'Протяните по полю от точки начала в нужную сторону. ') + (draft.sp && EDIT ? '' : EDIT ? 'Чтобы «Открыть действие» знало заклинателя, сначала выделите его фишку.' : 'Область увидят все; применяет её Мастер.') + '</p>';
    }
    bar.innerHTML = h;
  }
  function setMode(v) {
    mode = v; if (!v) { prev = null; pd = null; }
    root.querySelectorAll('[data-vtt-act=aoe]').forEach(function (b) { b.setAttribute('aria-pressed', v ? 'true' : 'false'); });
    draw(true); drawBar();
  }
  function shapeFields(s) { return {t: s.t, x: s.x, y: s.y, size: s.size, w: s.w || 5, a: s.a || 0}; }
  function change(patch) {            // правка формы: у выбранной своей области — сразу на сервер, иначе — в заготовку
    var o = cur != null ? byId(cur) : null;
    if (o && (EDIT || o.mine)) { var f = shapeFields(Object.assign({}, o.s, patch.s || {})); delete f.x; delete f.y; f.action = 'edit'; f.id = o.id; ['color', 'wrap', 'name'].forEach(function (k) { if (patch[k] != null) f[k] = patch[k]; }); post(f).then(function () { loadHits(); }); return; }
    Object.assign(draft, patch.s || {}); ['color', 'name'].forEach(function (k) { if (patch[k] != null) draft[k] = patch[k]; }); if (patch.wrap != null) draft.wrap = patch.wrap === '1';
    if (SIZES[draft.t].indexOf(draft.size) < 0 && patch.s && patch.s.t) draft.size = SIZES[draft.t][Math.min(1, SIZES[draft.t].length - 1)];
    drawBar();
  }
  root.addEventListener('click', function (e) {
    var b = e.target.closest('[data-aoe], [data-ab], [data-ab-t], [data-ab-size], [data-ab-w], [data-vtt-act=aoe]'); if (!b || VIEW) return;
    var d = b.dataset, o = cur != null ? byId(cur) : null;
    if (d.vttAct) { setMode(!mode); if (mode && api.rulerOn && api.rulerOn()) api.setRuler(false); return; }
    if (d.aoe) { select(cur === +d.aoe ? null : +d.aoe); return; }
    if (d.abT) { change({s: {t: d.abT}}); return; }
    if (d.abSize) { change({s: {size: +d.abSize}}); return; }
    if (d.abW) { change({s: {w: +d.abW}}); return; }
    var k = d.ab;
    if (k === 'off') { setMode(false); if (EDIT && api.setTool) api.setTool('select'); }
    else if (k === 'none') select(null);
    else if (!o) return;
    else if (k === 'del') { var id = o.id; select(null); post({action: 'del', id: id}); }
    else if (k === 'accept') post({action: 'edit', id: o.id, accept: '1'}).then(function () { drawBar(); });
    else if (k === 'zone') post({action: 'edit', id: o.id, zone: o.zone ? '0' : '1'}).then(function () { drawBar(); });
    else if (k === 'ask') api.post(U.saves, {id: o.id, ab: ask.ab, dc: ask.dc, dice: ask.dice, dt: ask.dt, half: ask.half ? '1' : ''}).then(function (j) { if (j && j.ok) { ask.open = false; select(null); } });
    else if (k === 'apply') {
      var selTok = api.selected().length === 1 ? S.tokens[api.selected()[0]] : null;
      post({action: 'apply', id: o.id, actor: selTok && selTok.actor ? selTok.actor : ''}).then(function (j) { if (j && j.ok) location.href = j.url; });
    }
  });
  bar.addEventListener('click', function (e) {          // «Точка над землёй»: − и +
    var b = e.target.closest('[data-ab-high] [data-high-by]'), i = b && b.parentNode.querySelector('input'); if (!b || cur == null) return;
    i.value = Math.round((+i.value || 0) / 5) * 5 + +b.dataset.highBy; post({action: 'edit', id: cur, z: i.value});
  });
  bar.addEventListener('click', function (e) {          // моменты срабатывания и срок зоны
    var w = e.target.closest('[data-zw]'), r = e.target.closest('[data-zr]');
    if (w && rule) { var k = w.dataset.zw, on_ = rule.when.indexOf(k) >= 0; w.setAttribute('aria-pressed', !on_); zoneSave({when: on_ ? rule.when.filter(function (x) { return x !== k; }) : rule.when.concat(k)}); }
    if (r) zoneRounds(+r.parentNode.querySelector('input').value + +r.dataset.zr);
  });
  bar.addEventListener('toggle', function (e) { if (e.target.matches && e.target.matches('.va-trig')) zOpen = e.target.open; else if (e.target.matches && e.target.matches('.va-more')) moreOpen = e.target.open; else if (e.target.matches && e.target.matches('.va-ask')) ask.open = e.target.open; }, true);
  bar.addEventListener('input', function (e) { var k = e.target.dataset.ask; if (k) ask[k] = k === 'half' ? e.target.checked : e.target.value; var z = e.target.dataset.zf; if (z === 'dc' || z === 'dice') zf[z] = e.target.value; });
  bar.addEventListener('change', function (e) {
    var t = e.target, o = cur != null ? byId(cur) : null;
    if (t.matches('[data-high-in]') && t.closest('[data-ab-high]') && o) { var hz = Math.round((+t.value || 0) / 5) * 5; t.blur(); post({action: 'edit', id: o.id, z: hz}); }
    else if (t.matches('[data-zf]')) { var zz = {}; zz[t.dataset.zf] = t.type === 'checkbox' ? t.checked : t.value; zoneSave(zz); }
    else if (t.matches('[data-zround]')) { t.blur(); zoneRounds(+t.value); }
    else if (t.matches('[data-ab-spell]')) { take(t.value); t.blur(); drawBar(); }
    else if (t.matches('[data-ab-at]') && o) {
      var one = api.selected && api.selected().length === 1 ? api.selected()[0] : '';
      post({action: 'edit', id: o.id, at: t.checked ? '1' : '0', tok: one}).then(function (j) { if (!j || !j.ok) t.checked = !t.checked; t.blur(); drawBar(); });
    }
    else if (t.matches('[data-ab-conc]') && o) post({action: 'edit', id: o.id, zone: '1', conc: t.checked ? '1' : '0'});
    else if (t.matches('[data-ab-sizein]')) change({s: {size: Math.max(5, Math.min(500, Math.round((+t.value || 5) / 5) * 5))}});
    else if (t.matches('[data-ab-color]')) change({color: t.value});
    else if (t.matches('[data-ab-wrap]')) change({wrap: t.checked ? '1' : '0'});
    else if (t.matches('[data-ab-name]')) change({name: t.value});
    else if (t.matches('[data-ab-ztext]') && o) post({action: 'edit', id: o.id, zone: '1', text: t.value});
  });

  /* ---------- постановка протяжкой ---------- */
  function origin(e) {                // точка начала: к половинкам клеток (пересечения, середины сторон, центры); Shift — свободно
    var p = api.toMap(e.clientX, e.clientY), g = grid();
    if (e.shiftKey || g.type !== 'square') return [Math.round(p.x), Math.round(p.y)];
    var hx = g.px / 2, hy = (g.py || g.px) / 2;
    return [g.ox + Math.round((p.x - g.ox) / hx) * hx, g.oy + Math.round((p.y - g.oy) / hy) * hy];
  }
  function fromTok(s, t, p) {          // «на себя»: конус, линия и куб начинаются у края пространства заклинателя, сфера — вокруг него
    var half = (t.cells || 1) * grid().px / 2, a = Math.round(Math.atan2(p.y - t.y, p.x - t.x) * 4 / Math.PI) * 45, dx = Math.cos(a * Math.PI / 180), dy = Math.sin(a * Math.PI / 180), k = half / Math.max(Math.abs(dx), Math.abs(dy));
    if (s.t === 'sphere' || s.t === 'cylinder') { s.x = t.x; s.y = t.y; if (draft.ride) s.pad = (t.cells || 1) * (grid().ft || 5) / 2; return; }
    s.a = (a + 360) % 360; s.x = Math.round(t.x + dx * k); s.y = Math.round(t.y + dy * k);
  }
  function preview(e) {
    var p = api.toMap(e.clientX, e.clientY), s = pd.s, round = s.t === 'sphere' || s.t === 'cylinder', me = pd.id == null && draft.me ? casterTok() : null;
    if (me) fromTok(s, me, p); else
    if (round) { var c = origin(e); s.x = c[0]; s.y = c[1]; }
    else if (Math.hypot(p.x - s.x, p.y - s.y) > 6) { var a = Math.atan2(p.y - s.y, p.x - s.x) * 180 / Math.PI; s.a = ((e.shiftKey ? Math.round(a) : Math.round(a / 45) * 45) + 360) % 360; }
    var g = grid(), o = cur != null ? byId(cur) : null;
    prev = {id: pd.id, s: s, color: (o && o.color) || draft.color, cells: g.type === 'square' ? G.aoeCells(g, s, (S.field.rules || {}).aoe || 'half') : []};
    draw(true);
  }
  stage.addEventListener('pointerdown', function (e) {
    if (!on() || e.button > 0 || e.target.closest('.vtt-ui, .vtt-over button, .vt')) return;
    if (pd) { pd.two = true; prev = null; draw(true); return; }          // второй палец — масштаб
    var o = cur != null ? byId(cur) : null, mineSel = o && (EDIT || o.mine), base = mineSel ? o.s : draft, c = origin(e);
    pd = {pid: e.pointerId, id: mineSel ? o.id : null, s: {t: base.t, size: base.size, w: base.w || 5, a: base.a || 0, x: c[0], y: c[1]}};
    preview(e);
  });
  stage.addEventListener('pointermove', function (e) { if (pd && pd.pid === e.pointerId && !pd.two) preview(e); });
  function pEnd(e) {
    if (!pd || pd.pid !== e.pointerId) return;
    var d = pd; pd = null;
    if (d.two || e.type !== 'pointerup') { prev = null; draw(true); return; }
    var f = shapeFields(d.s), sel = api.selected && api.selected().length === 1 ? S.tokens[api.selected()[0]] : null;
    if (d.id) { f.action = 'edit'; f.id = d.id; }
    else { f.action = 'add'; f.color = draft.color; f.wrap = draft.wrap ? '1' : '0'; f.name = draft.name; if (draft.sp) f.sp = draft.sp; if (EDIT && (draft.sp ? casterKey() : sel && sel.actor)) f.actor = draft.sp ? casterKey() : sel.actor; }
    post(f).then(function (j) {
      prev = null;
      if (j && j.ok) { if (j.id) cur = j.id; draw(true); loadHits(); if (!EDIT && j.id) toast('info', 'Область предложена, её видят все. Применяет Мастер.'); }
      else draw(true);
    });
  }
  stage.addEventListener('pointerup', pEnd); stage.addEventListener('pointercancel', pEnd);
  if (!VIEW) {
    var prevPan = api.canPan, prevLong = api.noLongPress;
    api.canPan = function (e) { return !on() && (!prevPan || prevPan(e)); };
    api.noLongPress = function () { return on() || (prevLong ? prevLong() : false); };
  }
  if (EDIT) api.on('tool', function (t) { if ((t === 'aoe') !== mode) setMode(t === 'aoe'); });
  document.addEventListener('keydown', function (e) { if (on() && e.code === 'Escape' && !document.querySelector('dialog[open]') && cur != null) { select(null); e.preventDefault(); e.stopImmediatePropagation(); } }, true);
  api.on('select', function () { if (on() && casterKey() !== book.key) drawBar(); });
  var lkey = '';
  api.on('state', function () {
    if (cur != null && !byId(cur)) { cur = null; hits = []; hitsOf = null; glow(); }
    draw();
    var k = JSON.stringify([list(), Object.keys(S.tokens).map(function (i) { return [i, S.tokens[i].x, S.tokens[i].y, S.tokens[i].elev]; })]);
    if (k !== lkey) { lkey = k; if (cur != null) loadHits(); else drawBar(); }
  });
  api.on('field', function () { draw(true); });
  api.on('carry', function (id) { if (list().some(function (o) { return o.at === id; })) draw(); });
  api.on('walk', function (id, w) {               // чужая фишка идёт по клеткам — её область идёт с ней
    [layer, labels].forEach(function (box, i) {
      box.querySelectorAll('[data-at="' + id + '"]').forEach(function (el) {
        el.animate(w.steps.map(function (s) { return i ? {translate: s.dx + 'px ' + s.dy + 'px', offset: s.at} : {transform: 'translate(' + s.dx + 'px, ' + s.dy + 'px)', offset: s.at}; }), {duration: w.dur, easing: 'linear'});
      });
    });
  });
  draw(true); drawBar();
};
