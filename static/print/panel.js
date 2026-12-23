/* Панель оформления печатного листа. Состояние — один объект st, каждое изменение перерисовывает лист целиком.
   Краски, детали, перестановки и обработка портрета — отдельно для каждого стиля. Помнит браузер: у каждого героя свой вид,
   новый герой начинает с последнего выбранного. */
(function () {
  var S = window.PrintSkins, $ = S.$, $$ = S.$$, R = document.documentElement, FX = window.PrintPhoto.list, thumbs = window.PrintThumbs || {}, ASIDE = $('#pp');
  var KEY = 'sheetprint', MINE = KEY + ':' + ASIDE.dataset.hero, LAST = KEY + ':last', st = load(), tab = memo('get') || 'style', edit = false, sel = null, job = 0;
  function read(k) { try { return JSON.parse(localStorage.getItem(k)); } catch (e) { return null; } }
  function memo(how, v) { try { return sessionStorage[how + 'Item'](KEY + ':tab', v); } catch (e) { return null; } }
  function load() {
    var own = read(MINE), o = own || read(LAST); if (!o) return classic(read(KEY) || {});
    if (!own) { delete o.move; Object.keys(o.ph || {}).forEach(function (k) { ['zoom', 'x', 'y', 'kind'].forEach(function (p) { delete o.ph[k][p]; }); }); }      // чужой кадр портрета и сдвиги другому герою не нужны
    return o;
  }
  /* настройки, сделанные до появления стилей: бумага, шрифт, орнамент, формат, разделы */
  function classic(o) {
    var s = {skin: '', old: {}, hide: (o.hide || '').split(',').filter(Boolean)}; if (o.style) s.old.style = o.style; if (o.font) s.old.font = o.font; if (o.paper) s.paper = o.paper; if (o.pencil === '1') s.pencil = true;
    var id = {celtic: 'celtic', runes: 'runes', none: 'plain'}[o.orn]; if (id) s.orn = {id: id, mode: 'frame'}; return s;
  }
  function save() { try { var s = JSON.stringify(st); localStorage.setItem(MINE, s); localStorage.setItem(LAST, s); } catch (e) { /* без памяти браузера — до закрытия вкладки */ } }
  function key() { return st.skin || 'old'; }
  function meta() { return S.meta[key()] || {}; }
  function box(name) { st[name] = st[name] || {}; return st[name][key()] = st[name][key()] || {}; }
  function set(name) { return (st[name] || {})[key()] || {}; }
  function ph() { return Object.assign({}, meta().ph, set('ph')); }
  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }

  /* ---------- перерисовка ---------- */
  function apply(keep) { save(); cancelAnimationFrame(job); job = requestAnimationFrame(function () { S.apply(st); status(); if (!keep) pane(); }); }
  function status() {
    var r = S.result || {}, n = $$('#sheet > .page').length, s = $('.pp-pages'), word = n % 10 === 1 && n !== 11 ? 'страница' : n < 5 ? 'страницы' : 'страниц';
    s.textContent = n + ' ' + word; s.classList.toggle('bad', n > 2);
    var note = $('.pp-fit'); if (note) note.textContent = r.auto ? (n > 2 ? 'Даже самый плотный лист занимает ' + n + ' ' + word + '. Уберите часть разделов ниже.' : 'Сжато на ' + Math.round(r.d * 100) + ' %, чтобы хватило двух страниц.') : n > 2 ? 'Сейчас ' + n + ' ' + word + '.' : 'Места хватает, сжимать не нужно.';
    if (note && r.spill && r.spill.length) note.textContent += ' На первой не хватило места: ' + r.spill.map(function (k) { return '«' + S.names[k] + '»'; }).join(', ') + ' — на второй странице.';
    zoom();
  }
  /* лист целиком по ширине окна; раскладка от масштаба не меняется */
  function zoom() {
    var sh = $('#sheet'), p = $('.page', sh); if (!p) return;
    var win = R.clientWidth, side = innerWidth >= 1000, room = win - (side ? 356 : 0) - 24, w = p.offsetWidth, k = Math.min(1, room / w), left = side ? 344 + Math.max(0, (room - w * k) / 2) : Math.max(12, (win - w * k) / 2);
    R.style.setProperty('--pp-k', k); R.style.setProperty('--pp-x', Math.round(left) + 'px'); R.style.setProperty('--pp-b', Math.round(sh.offsetHeight * (k - 1)) + 'px');
  }

  /* ---------- кирпичики панели ---------- */
  function group(title, node, cls) { var g = el('section', 'pp-g ' + (cls || '')); if (title) g.appendChild(el('h3', '', esc(title))); if (node) g.appendChild(node); return g; }
  function chips(list, val, pick, cls) {
    var w = el('div', 'pp-chips ' + (cls || '')); list.forEach(function (o) { var b = el('button', '', o.html || esc(o.n)); b.type = 'button'; b.dataset.k = o.id; b.setAttribute('aria-pressed', String(o.id) === String(val)); if (o.title) b.title = o.title; b.onclick = function () { pick(o.id); }; w.appendChild(b); }); return w;
  }
  function checks(list, on, flip) {
    var w = el('div', 'pp-checks'); list.forEach(function (o) { var l = el('label', '', '<input type="checkbox"' + (on(o.id) ? ' checked' : '') + '><span>' + esc(o.n) + '</span>'); l.firstChild.dataset.k = 'c-' + o.id; l.firstChild.onchange = function () { flip(o.id, this.checked); }; w.appendChild(l); }); return w;
  }
  function slider(name, min, max, val, unit, on) {
    var l = el('label', 'pp-range', '<span>' + esc(name) + '</span><output>' + val + unit + '</output><input type="range" min="' + min + '" max="' + max + '" value="' + val + '">'), i = l.lastChild; i.style.setProperty('--p', (val - min) / (max - min) * 100 + '%'); i.dataset.k = 's-' + name;
    i.oninput = function () { l.children[1].textContent = i.value + unit; i.style.setProperty('--p', (i.value - min) / (max - min) * 100 + '%'); on(+i.value); }; return l;
  }
  function button(name, fn, cls) { var b = el('button', 'pp-btn ' + (cls || ''), esc(name)); b.type = 'button'; b.onclick = fn; b.dataset.k = 'b-' + name; return b; }

  /* ---------- вкладки ---------- */
  var OLD = {style: [['parchment', 'Пергамент'], ['royal', 'Королевский'], ['grimoire', 'Гримуар'], ['clean', 'Чистый лист']], font: [['chronicle', 'Летопись'], ['book', 'Книга'], ['script', 'Каллиграфия'], ['clear', 'Ясность']]};
  function objs(a) { return a.map(function (x) { return {id: x[0], n: x[1]}; }); }
  function oldAttr(k) { return chips(objs(OLD[k]), R.getAttribute('data-' + k), function (v) { st.old = st.old || {}; st.old[k] = v; apply(); }); }
  var PANES = {
    style: function (w) {
      var keys = ['old'].concat(S.order), g = el('div', 'pp-cards');
      keys.forEach(function (k) { var m = S.meta[k], b = el('button', '', '<img src="' + esc(thumbs[k]) + '" alt="" width="230" height="263">' + '<span>' + esc(m.n) + '</span>'); b.type = 'button'; b.dataset.k = 'k-' + k; b.title = m.say; b.setAttribute('aria-pressed', k === key()); b.onclick = function () { st.skin = k === 'old' ? '' : k; sel = null; apply(); }; g.appendChild(b); });
      w.appendChild(group('', g)); var m = meta(), s = set('set');
      if (key() === 'old') { w.appendChild(group('Бумага', oldAttr('style'))); w.appendChild(group('Шрифт', oldAttr('font'))); return; }
      if (m.tones) w.appendChild(group('Тон', chips(objs(m.tones), s.tone || '', function (v) { box('set').tone = v; apply(); })));
      if (m.inks && m.inks.length > 1) w.appendChild(group('Краски', chips(m.inks.map(function (x, i) { return {id: i, n: x.n}; }), s.ink || 0, function (v) { box('set').ink = +v; apply(); })));
      if (!S.isDark(key(), s.tone)) w.appendChild(group('Бумага', chips([{id: '', n: 'Своя'}, {id: '1', n: 'Белая, бережёт краску'}], s.white ? '1' : '', function (v) { box('set').white = !!v; apply(); })));
      w.appendChild(group('Шрифт заголовков', chips([{id: '', n: 'Свой'}].concat(Object.keys(S.fonts).map(function (k) { return {id: k, n: S.fonts[k].n, html: '<span style="font-family:' + S.fonts[k].css.replace(/"/g, '') + ';font-weight:' + S.fonts[k].w + '">' + S.fonts[k].n + '</span>'}; })), s.font || '', function (v) { box('set').font = v; apply(); })));
    },
    photo: function (w) {
      var p = ph(), has = S.hasPortrait(), img = has && clean(), kind = p.kind || 'img'; if (!has && kind === 'img') kind = 'letter';
      w.appendChild(group('В рамке', chips((has ? [{id: 'img', n: 'Портрет'}] : []).concat([{id: 'sign', n: 'Знак класса'}, {id: 'letter', n: 'Буква'}, {id: 'none', n: 'Пусто'}]), hidden('portrait') ? 'none' : kind, function (v) { if (v === 'none') return section('portrait', false); if (hidden('portrait')) section('portrait', true); box('ph').kind = v; apply(); })));
      if (has && kind === 'img' && !hidden('portrait')) {
        var g = el('div', 'pp-fx'), cur = p.fx || 'raw';
        FX.forEach(function (f) { var b = el('button', '', '<canvas width="96" height="96"></canvas><span>' + f[1] + '</span>'); b.type = 'button'; b.dataset.k = 'f-' + f[0]; b.setAttribute('aria-pressed', f[0] === cur); b.onclick = function () { var q = box('ph'); q.fx = f[0]; if (q.pow == null) q.pow = 100; apply(); }; g.appendChild(b); if (img) thumb(b.firstChild, img, f[0]); });
        w.appendChild(group('Обработка', g));
        var r = el('div', 'pp-ranges');
        if (cur !== 'raw') r.appendChild(slider('Сила обработки', 0, 100, p.pow == null ? 100 : p.pow, ' %', function (v) { box('ph').pow = v; apply(true); }));
        r.appendChild(slider('Растворить края', 0, 100, p.edge || 0, ' %', function (v) { box('ph').edge = v; apply(true); }));
        r.appendChild(slider('Крупнее', 100, 220, p.zoom || 100, ' %', function (v) { box('ph').zoom = v; apply(true); }));
        r.appendChild(slider('Выше или ниже', 0, 100, p.y == null ? 10 : p.y, '', function (v) { box('ph').y = v; apply(true); }));
        r.appendChild(slider('Левее или правее', 0, 100, p.x == null ? 50 : p.x, '', function (v) { box('ph').x = v; apply(true); }));
        w.appendChild(group('', r)); w.appendChild(button('Вернуть портрет как в стиле', function () { if (st.ph) delete st.ph[key()]; apply(); }));
      }
      if (meta().port) w.appendChild(group('Место портрета', chips([{id: 'left', n: 'Слева'}, {id: 'right', n: 'Справа'}], set('set').port || meta().port, function (v) { box('set').port = v; apply(); })));
    },
    parts: function (w) {
      var off = S.isOff(st), m = meta(); function flip(id, on) { box('det')[id] = on; apply(true); if (edit) setTimeout(layer, 60); }
      if ((m.details || []).length) w.appendChild(group('Детали стиля', checks(m.details, function (id) { return !off(id); }, flip)));
      w.appendChild(group('Положить на лист', checks(window.PrintStickers.list, function (id) { return !off(id); }, flip)));
      w.appendChild(button(edit ? 'Готово' : 'Двигать на листе', function () { mode(!edit); }, 'main'));
    },
    orn: function (w) {
      var o = st.orn || {}, L = window.PrintOrn.list, own = 'Как в стиле';
      function put(v) { st.orn = Object.assign({}, st.orn, v); apply(); }
      w.appendChild(group('', chips([{id: 'own', n: own}].concat(Object.keys(L).map(function (k) { return {id: k, n: L[k].n, html: window.PrintOrn.sample(k) + '<span>' + L[k].n + '</span>'}; })), o.id || 'own', function (v) { put({id: v}); }, 'pics')));
      if (o.id && o.id !== 'own') {
        w.appendChild(group('Где', chips([{id: 'frame', n: 'Рамка'}, {id: 'corners', n: 'Уголки'}, {id: 'ends', n: 'Сверху и снизу'}], o.mode || 'frame', function (v) { put({mode: v}); })));
        w.appendChild(group('', slider('Толщина', 60, 125, o.k || 100, ' %', function (v) { st.orn.k = v; apply(true); })));
      }
    },
    place: function (w) {
      var cur = JSON.stringify((st.lay || {})[key()] || null), list = S.presets(key()), id = '';
      list.forEach(function (p) { if (JSON.stringify(p.v) === cur) id = p.id; });
      w.appendChild(group('Готовые расстановки', chips(list, id, function (v) { st.lay = st.lay || {}; var p = list.filter(function (x) { return x.id === v; })[0]; if (p.v) st.lay[key()] = S.copy(p.v); else delete st.lay[key()]; apply(); })));
      w.appendChild(group('Своя расстановка', button(edit ? 'Готово' : 'Двигать на листе', function () { mode(!edit); }, 'main')));
      w.appendChild(el('p', 'pp-say', 'Блоки переносятся между колонками и страницами. Портрет, печать, скрепка и другие мелочи двигаются свободно.'));
      if ((st.lay || {})[key()] || (st.move || {})[key()]) w.appendChild(button('Вернуть всё на места', function () { if (st.lay) delete st.lay[key()]; if (st.move) delete st.move[key()]; sel = null; apply(); }));
    },
    fit: function (w) {
      w.appendChild(group('', checks([{id: 'two', n: 'Уместить на двух страницах'}], function () { return st.two !== false; }, function (id, on) { st.two = on; apply(); })));
      var r = el('div', 'pp-ranges'); r.appendChild(slider('Компактность', 0, 100, st.d || 0, ' %', function (v) { st.d = v; apply(true); })); r.appendChild(slider('Размер букв', 90, 110, st.size || 100, ' %', function (v) { st.size = v; apply(true); }));
      w.appendChild(group('', r)); w.appendChild(el('p', 'pp-say pp-fit'));
      w.appendChild(group('Что печатать', checks([{id: 'portrait', n: 'Портрет'}, {id: 'features', n: 'Умения'}, {id: 'spells', n: 'Заклинания'}, {id: 'gear', n: 'Снаряжение'}, {id: 'story', n: 'Личность и предыстория'}, {id: 'notes', n: 'Место для заметок'}, {id: 'pencil', n: 'Пустые хиты под карандаш'}],
        function (id) { return id === 'notes' ? st.notes !== false : id === 'pencil' ? !!st.pencil : !hidden(id); }, function (id, on) { if (id === 'notes' || id === 'pencil') { st[id] = on; apply(); } else section(id, on); })));
      var a = el('a', 'pp-btn', 'Какие умения печатать'); a.href = ASIDE.dataset.skills; w.appendChild(a);
      w.appendChild(group('Бумага', chips([{id: 'a4', n: 'A4'}, {id: 'letter', n: 'Letter'}], st.paper || 'a4', function (v) { st.paper = v; apply(); })));
    }
  };
  if ($('#pp-text')) PANES.text = function (w) { w.appendChild($('#pp-text').content.cloneNode(true)); };
  var TABS = [['style', 'Стиль'], ['photo', 'Портрет'], ['parts', 'Детали'], ['orn', 'Рамка'], ['place', 'Места'], ['fit', 'Плотность']].concat(PANES.text ? [['text', 'Правка']] : []); if (!PANES[tab]) tab = 'style';
  function hidden(id) { return (st.hide || []).indexOf(id) >= 0; }
  function section(id, on) { st.hide = (st.hide || []).filter(function (x) { return x !== id; }).concat(on ? [] : [id]); apply(); }
  /* образцы обработки — на лице этого же героя */
  var face = null; function clean() { if (face) return face.complete && face.naturalWidth ? face : null; var src = S.portrait(); if (!src) return null; face = new Image(); face.onload = function () { if (tab === 'photo') pane(); }; face.src = src; return null; }
  function thumb(c, img, fx) { var g = c.getContext('2d'), z = Math.min(img.naturalWidth, img.naturalHeight), o = new Image(); o.onload = function () { var k = Math.min(o.naturalWidth, o.naturalHeight) * .78; g.drawImage(o, (o.naturalWidth - k) / 2, 0, k, k, 0, 0, 96, 96); }; o.src = fx === 'raw' || !z ? img.src : window.PrintPhoto.render(img, fx, 100, 200, true); }
  function pane() {
    var w = $('.pp-body'), top = w.scrollTop, act = document.activeElement, k = act && act.dataset && act.dataset.k; w.textContent = ''; PANES[tab](w); w.scrollTop = top; status();
    if (k && w.closest('.pp')) { var b = $$('[data-k]', w).filter(function (x) { return x.dataset.k === k; })[0]; if (b) b.focus({preventScroll: true}); }
    $$('.pp-tabs button').forEach(function (b) { b.setAttribute('aria-selected', b.dataset.t === tab); });
  }

  /* ---------- перестановка на листе ---------- */
  function mode(on) { edit = on; R.toggleAttribute('data-edit', on); sel = null; layer(); pane(); if (on && innerWidth < 1000) scrollTo({top: 0}); }
  var P1 = 'saves skills trio hp atk prof feats gear pers story notes vig'.split(' ');
  function canP1(k) { return P1.indexOf(k) >= 0; } function canFlow(k) { return k !== 'feats' && k !== 'vig'; }
  function lay() { var l = S.copy(S.layout()); delete l.undefined; return l; }
  function put(l) { st.lay = st.lay || {}; st.lay[key()] = l; apply(); }
  function layer() {
    $$('.pp-layer').forEach(function (e) { e.remove(); }); tools(); if (!edit) return;
    $$('#sheet > .page').forEach(function (p) {
      var L = el('div', 'pp-layer'), W = S.W(), H = S.H(); function at(e, q) { e.style.cssText = 'left:' + q.x / W * 100 + '%;top:' + q.y / H * 100 + '%;width:' + q.w / W * 100 + '%;height:' + q.h / H * 100 + '%'; }
      var seen = {}; $$('[data-key]', p).forEach(function (b) {
        var k = b.dataset.key, q = S.mm(b, p); if (!q.w || q.h < 2 && k !== 'vig') return; if (seen[k]) { return; } seen[k] = 1;
        if (k === 'spells') { var s = $('.fl-cols.spells', p); if (s) { var z = S.mm(s, p); q.h = z.y + z.h - q.y; q.x = Math.min(q.x, z.x); q.w = Math.max(q.w, z.w); } }
        var o = el('div', 'pp-out' + (sel === 'b:' + k ? ' on' : '')); at(o, q); var g = el('button', 'pp-grip'); g.type = 'button'; g.title = S.names[k]; g.dataset.block = k; g.setAttribute('aria-label', 'Передвинуть: ' + S.names[k]); o.appendChild(g); L.appendChild(o);
      });
      $$('[data-mv]', p).concat($$('.medal', p)).map(function (g) { return {g: g, q: S.mm(g, p)}; }).sort(function (a, b) { return b.q.w * b.q.h - a.q.w * a.q.h; }).forEach(function (o) {   // мелкое поверх крупного, иначе скрепку закроет портрет
        var g = o.g, q = o.q; if (g.style.display === 'none' || g.hidden || !q.w) return; var id = g.dataset.d || 'medal', b = el('button', 'pp-mv' + (sel === 'd:' + id ? ' on' : '')); b.type = 'button'; b.dataset.mv = id; b.setAttribute('aria-label', 'Передвинуть: ' + title(id)); at(b, {x: q.x - 1, y: q.y - 1, w: q.w + 2, h: q.h + 2}); L.appendChild(b);
      });
      p.appendChild(L);
    });
  }
  function title(id) { if (id === 'medal') return 'Портрет'; var d = (meta().details || []).concat(window.PrintStickers.list).filter(function (x) { return x.id === id; })[0]; return d ? d.n : id; }
  function shift(id, dx, dy, k) { var m = box('move'), a = m[id] || [0, 0, 1]; m[id] = [S.f(a[0] + dx), S.f(a[1] + dy), Math.max(.4, Math.min(2.4, S.f((a[2] || 1) * (k || 1))))]; }
  function step(k, dir) {                                      // ↑ ↓ внутри колонки, ← → в соседнюю, page — на другую страницу
    var l = lay(), c = -1, i; l.p1.forEach(function (a, j) { if (a.indexOf(k) >= 0) c = j; }); var a = c >= 0 ? l.p1[c] : l.flow; i = a.indexOf(k); if (i < 0) return;
    if (dir === 'up' && i) { a.splice(i, 1); a.splice(i - 1, 0, k); } else if (dir === 'down' && i < a.length - 1) { a.splice(i, 1); a.splice(i + 1, 0, k); }
    else if ((dir === 'left' || dir === 'right') && c >= 0) { var n = c + (dir === 'left' ? -1 : 1); if (!l.p1[n]) return; a.splice(i, 1); l.p1[n].splice(Math.min(i, l.p1[n].length), 0, k); }
    else if (dir === 'page') { a.splice(i, 1); if (c >= 0) { if (!canFlow(k)) return; l.flow.splice(l.flow.indexOf('spells') + 1, 0, k); } else { if (!canP1(k)) return; l.p1[Math.min(1, l.p1.length - 1)].push(k); } } else return;
    put(l);
  }
  function tools() {                                           // кнопки выбранного: для блока — направления, для мелочи — размер
    var t = $('.pp-tools'); if (t) t.remove(); if (!edit || !sel) return; var id = sel.slice(2), blk = sel[0] === 'b'; t = el('div', 'pp-tools'); t.appendChild(el('b', '', esc(blk ? S.names[id] : title(id))));
    function b(txt, lab, fn) { var x = el('button', '', txt); x.type = 'button'; x.setAttribute('aria-label', lab); x.title = lab; x.onclick = fn; t.appendChild(x); }
    if (blk) { var on1 = S.layout().p1.some(function (a) { return a.indexOf(id) >= 0; }); b('↑', 'Выше', function () { step(id, 'up'); }); b('↓', 'Ниже', function () { step(id, 'down'); }); if (on1) { b('←', 'В колонку слева', function () { step(id, 'left'); }); b('→', 'В колонку справа', function () { step(id, 'right'); }); } if (on1 ? canFlow(id) : canP1(id)) b(on1 ? 'На страницу 2' : 'На страницу 1', 'На другую страницу', function () { step(id, 'page'); }); }
    else { b('−', 'Меньше', function () { shift(id, 0, 0, .9); apply(true); }); b('+', 'Больше', function () { shift(id, 0, 0, 1.11); apply(true); }); b('На место', 'Вернуть на место', function () { delete box('move')[id]; apply(true); }); if (id !== 'medal') b('Убрать', 'Убрать с листа', function () { box('det')[id] = false; sel = null; apply(); }); }
    document.body.appendChild(t);
  }
  document.addEventListener('sheet:laid', function () { if (!edit) return; layer(); if (sel && !drag) { var b = $(sel[0] === 'b' ? '[data-block="' + sel.slice(2) + '"]' : '.pp-mv[data-mv="' + sel.slice(2) + '"]'), a = document.activeElement; if (b && (!a || a === document.body)) b.focus({preventScroll: true}); } });
  var drag = null;
  function dropAt(k, x, y) {                                   // куда упадёт блок: колонка первой страницы или место в потоке
    var best = null; $$('#sheet > .page').forEach(function (p) {
      var r = p.getBoundingClientRect(); if (y < r.top || y > r.bottom || x < r.left - 40 || x > r.right + 40) return;
      if (p.classList.contains('p1')) {
        if (!canP1(k)) return; var cols = $$('.cols > .col', p), c = cols[0]; cols.forEach(function (e) { var q = e.getBoundingClientRect(); if (x >= q.left - 8) c = e; }); var kids = [].filter.call(c.children, function (e) { return e.dataset.key && e.dataset.key !== k; }), i = 0, q = c.getBoundingClientRect(), line = q.top;
        kids.forEach(function (e) { var z = e.getBoundingClientRect(); if (y > (z.top + z.bottom) / 2) { i++; line = z.bottom; } }); best = {col: +c.dataset.col, before: kids[i] ? kids[i].dataset.key : null, x: q.left, y: line, w: q.width};
      } else {
        if (!canFlow(k)) return; var seen = {}, items = $$('.flow-body [data-key], .flow-body[data-key]', p).filter(function (e) { var id = e.dataset.key; if (id === k || seen[id]) return false; return seen[id] = 1; }), next = null, bd = $('.flow-body', p).getBoundingClientRect(), ly = bd.top;
        items.some(function (e) { var z = e.getBoundingClientRect(), half = z.width < bd.width * .6; if (e.dataset.key === 'spells') { var s = $('.fl-cols.spells', p); if (s) z = {top: z.top, bottom: s.getBoundingClientRect().bottom, left: z.left, right: z.right}; } if (y < (z.top + z.bottom) / 2 || half && y < z.bottom && x < (z.left + z.right) / 2) { next = e.dataset.key; ly = z.top; return true; } ly = z.bottom; });
        best = {flow: 1, before: next, x: bd.left, y: ly, w: bd.width};
      }
    }); return best;
  }
  function down(e) {
    if (!edit || e.button) return; var m = e.target.closest('.pp-mv'), g = e.target.closest('.pp-grip'); if (!m && !g) { if (!e.target.closest('.pp, .pp-tools')) { sel = null; layer(); } return; }
    e.preventDefault(); var id = m ? m.dataset.mv : g.dataset.block; sel = (m ? 'd:' : 'b:') + id; drag = {id: id, mv: !!m, x: e.clientX, y: e.clientY, el: m || g, on: false, k: $('.p1').getBoundingClientRect().width / S.W()};
    $$('.pp-out.on, .pp-mv.on').forEach(function (x) { x.classList.remove('on'); }); (m || g.parentNode).classList.add('on'); tools(); drag.el.focus({preventScroll: true}); try { drag.el.setPointerCapture(e.pointerId); } catch (er) {}
  }
  function move(e) {
    if (!drag) return; var dx = e.clientX - drag.x, dy = e.clientY - drag.y; if (!drag.on && Math.abs(dx) + Math.abs(dy) < 5) return; drag.on = true;
    if (drag.mv) { drag.el.style.translate = dx / drag.k * 96 / 25.4 + 'px ' + dy / drag.k * 96 / 25.4 + 'px'; var id = drag.id, a = (box('move')[id] || [0, 0, 1]); if (id === 'medal') { $('.p1 .medal').style.translate = S.f(a[0] + dx / drag.k) + 'mm ' + S.f(a[1] + dy / drag.k) + 'mm'; } else $$('#sheet [data-d="' + id + '"]').forEach(function (n) { n.style.translate = S.f(dx / drag.k * unit(n)) + 'px ' + S.f(dy / drag.k * unit(n)) + 'px'; }); return; }
    if (!drag.ghost) { drag.ghost = el('div', 'pp-ghost', esc(S.names[drag.id])); drag.line = el('div', 'pp-drop'); document.body.append(drag.ghost, drag.line); R.classList.add('pp-drag'); }
    drag.ghost.style.transform = 'translate(' + (e.clientX + 12) + 'px,' + (e.clientY + 12) + 'px)'; var d = drag.to = dropAt(drag.id, e.clientX, e.clientY); drag.line.style.cssText = d ? 'left:' + d.x + 'px;top:' + (d.y - 2) + 'px;width:' + d.w + 'px' : 'display:none';
    var edge = 60, b = innerWidth < 1000 ? $('.pp').getBoundingClientRect().top : innerHeight; if (e.clientY < edge) scrollBy(0, -14); else if (e.clientY > b - edge) scrollBy(0, 14);
  }
  function unit(n) { var s = n.ownerSVGElement; return s ? s.viewBox.baseVal.width / (s.getBoundingClientRect().width / drag.k) : 1; }          // миллиметры листа → единицы рисунка
  function up(e) {
    if (!drag) return; var g = drag; drag = null; R.classList.remove('pp-drag'); if (g.ghost) { g.ghost.remove(); g.line.remove(); } if (!g.on || e.type === 'pointercancel') { if (g.on) apply(true); return; }
    if (g.mv) { var n = $('#sheet [data-d="' + g.id + '"]'), u = 1; if (n && n.ownerSVGElement) { var s = n.ownerSVGElement; u = s.viewBox.baseVal.width / (s.getBoundingClientRect().width / g.k); } shift(g.id, (e.clientX - g.x) / g.k * u, (e.clientY - g.y) / g.k * u); apply(true); return; }
    if (!g.to) return; var l = lay(); l.p1 = l.p1.map(function (a) { return a.filter(function (k) { return k !== g.id; }); }); l.flow = l.flow.filter(function (k) { return k !== g.id; });
    var a = g.to.flow ? l.flow : l.p1[g.to.col], i = g.to.before ? a.indexOf(g.to.before) : a.length; a.splice(i < 0 ? a.length : i, 0, g.id); put(l);
  }
  function keys(e) {
    if (!edit) return; if (e.key === 'Escape') { mode(false); return; } var t = e.target.closest && e.target.closest('.pp-mv, .pp-grip'), D = {ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right'}[e.key]; if (!t || !D) return; e.preventDefault();
    if (t.dataset.block) { sel = 'b:' + t.dataset.block; step(t.dataset.block, D); } else { var n = e.shiftKey ? 5 : 1, id = t.dataset.mv; sel = 'd:' + id; shift(id, D === 'left' ? -n : D === 'right' ? n : 0, D === 'up' ? -n : D === 'down' ? n : 0); apply(true); }
  }

  /* ---------- запуск ---------- */
  var ACT = {
    done: function () { mode(false); },
    print: function () { mode(false); setTimeout(function () { window.print(); }, 80); },
    hint: function (b) { var h = $('.pp-hint'); h.hidden = !h.hidden; b.setAttribute('aria-expanded', String(!h.hidden)); },
    reset: function () { ['set', 'ph', 'det', 'lay', 'move'].forEach(function (n) { if (st[n]) delete st[n][key()]; }); if (key() === 'old') st.old = {}; st.orn = null; st.d = 0; st.size = 100; sel = null; apply(); }
  };
  TABS.forEach(function (t) { var b = el('button', '', t[1]); b.type = 'button'; b.dataset.t = t[0]; b.setAttribute('role', 'tab'); b.onclick = function () { tab = t[0]; memo('set', tab); $('.pp-body').scrollTop = 0; pane(); }; $('.pp-tabs').appendChild(b); });
  $$('[data-act]', ASIDE).forEach(function (b) { b.onclick = function () { ACT[b.dataset.act](b); }; });
  document.addEventListener('sheet:fit', status); addEventListener('resize', zoom);
  addEventListener('pointerdown', down); addEventListener('pointermove', move); addEventListener('pointerup', up); addEventListener('pointercancel', up); addEventListener('keydown', keys);
  document.addEventListener('click', function (e) { if (edit && e.target.closest('.sheet')) { e.preventDefault(); e.stopPropagation(); } }, true);      // пока двигают, строка не открывает окно правки
  S.apply(st); pane(); R.classList.remove('pp-wait');
  window.PrintPanel = {state: st, apply: apply, mode: mode, tab: function (t) { tab = t; pane(); }};
})();
