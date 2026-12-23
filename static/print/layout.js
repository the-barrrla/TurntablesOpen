/* Стили печатного листа (templates/character_print.html): раскладывает готовые блоки по колонкам, подбирает плотность,
   рисует украшения стиля. Числа и тексты не трогает. По страницам блоки разносит pages.js, выбор человека приходит из panel.js.
   Порядок: apply(st) — чистая копия листа, колонки, краски, портрет → fit() — плотность → finish() — украшения и мелочи. */
(function () {
  var R = document.documentElement, W = 210, H = 297, skin = '', probing = false, clean = null, last = null, spill = [], pack = false, wait = 0;
  var KEYS = {'Спасброски': 'saves', 'Навыки': 'skills', 'Хиты': 'hp', 'Атаки и оружие': 'atk', 'Владения и языки': 'prof', 'Умения': 'feats', 'Особые силы': 'uses'};
  var NAMES = {saves: 'Спасброски', skills: 'Навыки', trio: 'КД, инициатива, скорость', hp: 'Хиты', atk: 'Атаки и оружие', prof: 'Владения и языки', feats: 'Умения', vig: 'Рисунок',
    more: 'Умения, продолжение', spells: 'Заклинания', gear: 'Снаряжение', pers: 'Личность', story: 'Предыстория', notes: 'Заметки'};
  /* какие блоки в какой колонке; vig — место под рисунок, исчезает, когда тесно */
  var THREE = [['saves', 'skills'], ['trio', 'hp', 'atk', 'prof'], ['feats']];
  var LAY = {
    old: THREE, night: THREE, blueprint: THREE, dossier: THREE, stitch: THREE, deco: THREE, field: THREE, eclipse: THREE, arcade: THREE,
    codex:   [['trio', 'hp', 'atk', 'saves', 'prof'], ['skills', 'feats']],
    gazette: [['saves', 'skills'], ['trio', 'hp', 'atk'], ['feats', 'prof']],
    rose:    [['saves', 'skills'], ['hp', 'atk', 'prof'], ['feats']],
    chart:   [['saves', 'skills'], ['trio', 'hp', 'atk', 'prof', 'vig'], ['feats']],
    table:   [['trio', 'hp', 'saves'], ['skills'], ['atk', 'prof'], ['feats']]
  };
  var FLOW = ['more', 'spells', 'gear', 'pers', 'story', 'notes'], HALF = 'gear pers saves skills trio hp atk prof'.split(' '), PAGE1 = 'saves skills trio hp atk prof feats'.split(' ');
  function rnd(seed) { return function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }; }
  function svg(cls, body, vb) { return '<svg class="' + cls + '" viewBox="' + (vb || '0 0 ' + W + ' ' + H) + '" preserveAspectRatio="none" aria-hidden="true">' + body + '</svg>'; }
  function f(n) { return Math.round(n * 100) / 100; }
  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return [].slice.call((r || document).querySelectorAll(s)); }
  function copy(o) { return JSON.parse(JSON.stringify(o)); }
  /* клетка — линиями: тонкий повторяющийся градиент Firefox печатает широкими полосами */
  function grid(x, y, step) { var d = ''; for (x = x % step; x < W; x += step) d += 'M' + f(x) + ' 0V' + H; for (y = y % step; y < H; y += step) d += 'M0 ' + f(y) + 'H' + W; return d; }
  /* место элемента на странице — в миллиметрах листа; масштаб экрана не мешает */
  function mm(el, page) { var a = el.getBoundingClientRect(), b = page.getBoundingClientRect(), k = b.width / page.offsetWidth * 96 / 25.4; return {x: (a.left - b.left) / k, y: (a.top - b.top) / k, w: a.width / k, h: a.height / k}; }
  var DECO = {}, AFTER = {}, PRE = {}, META = {};
  /* слой поверх листа: туда рисуются скрепки, печати, скотч */
  function over(page, cls, body, css) { page.insertAdjacentHTML('beforeend', '<svg class="over ' + cls + '" style="' + (css || '') + '" viewBox="0 0 ' + W + ' ' + H + '" aria-hidden="true">' + body + '</svg>'); }
  function wipe(page, cls) { $$('.' + cls, page).forEach(function (e) { e.remove(); }); }

  function tag(root) {
    $$('.box', root).forEach(function (b) { var h = $(':scope > h3 > span', b); if (h && KEYS[h.textContent]) b.dataset.part = KEYS[h.textContent]; });
    $$('.abil', root).forEach(function (a, i) {
      var s = parseInt($('.score', a).textContent, 10) || 10; a.style.setProperty('--score', s); a.style.setProperty('--i', i);
      a.dataset.mod = Math.floor(s / 2) - 5; a.dataset.full = $('small', a).title;
    });
    $$('.pill br', root).forEach(function (b) { b.before(' '); });
    var t = $('.trio', root); if (t) t.dataset.part = 'trio';
  }
  /* портрет — в обёртке, чтобы обрабатывать его отдельно от рамки; вместо него может стоять знак класса или буква имени */
  function frame(p1, ph) {
    var img = $('.medal img', p1), box = document.createElement('span'), cls = document.getElementById('cls-sign'), kind = ph.kind || 'img'; box.className = 'ph';
    if (kind === 'sign' && cls) { box.classList.add('sign'); box.innerHTML = '<svg viewBox="' + cls.getAttribute('viewBox') + '"><use href="#cls-sign"/></svg>'; }
    else if (kind === 'letter' || !img) { box.classList.add('sign', 'let'); box.innerHTML = '<svg viewBox="0 0 24 24"><text x="12" y="17.4"></text></svg>'; $('text', box).textContent = $('.name', p1).textContent.trim().charAt(0).toUpperCase(); }
    else { img.replaceWith(box); box.appendChild(img); return; }
    (img || $('.medal-l', p1)).replaceWith(box);
  }
  function layout(st) { var k = skin || 'old', own = (st.lay || {})[k], l = copy(own || {p1: LAY[k] || THREE, flow: FLOW});
    spill.forEach(function (x) { l.p1 = l.p1.map(function (a) { return a.filter(function (y) { return y !== x; }); }); if (l.flow.indexOf(x) < 0) l.flow.splice(Math.max(l.flow.indexOf('pers'), l.flow.indexOf('gear'), l.flow.indexOf('spells')) + 1, 0, x); }); return l; }
  function arrange(st) {
    var p1 = $('.p1'), cols = $('.cols', p1), src = $('#flow-src'), lay = copy(layout(st)), N = {}; tag(p1);
    $$('[data-part]', cols).forEach(function (e) { var w = e.parentNode; N[e.dataset.part] = [w.dataset.sec || w.dataset.secOff ? w : e]; });
    N.more = $$('.skills', src); N.spells = $$('.spell-head, .fl-cols.spells', src); N.notes = $$('.notes-fl', src);
    N.gear = $$('.cols.two > [data-sec="gear"]', src); N.pers = $$('.cols.two > [data-sec="story"]', src);
    N.story = $$('.box.story', src).map(function (b) { return b.closest('.fl'); });
    var seen = {}; lay.p1.concat([lay.flow]).forEach(function (a) { a.forEach(function (k) { seen[k] = 1; }); });
    PAGE1.forEach(function (k) { if (!seen[k] && N[k]) lay.p1[0].push(k); }); FLOW.forEach(function (k) { if (!seen[k]) lay.flow.push(k); });
    if (st.notes === false) { lay.p1 = lay.p1.map(function (a) { return a.filter(function (k) { return k !== 'notes'; }); }); lay.flow = lay.flow.filter(function (k) { return k !== 'notes'; }); }
    var tmpl = lay.w ? getComputedStyle(cols).gridTemplateColumns.split(' ').map(parseFloat) : null;
    cols.textContent = ''; src.textContent = '';
    function put(k, into) { (N[k] || []).forEach(function (e) { e.classList.add('in-' + k); e.dataset.key = k; into.appendChild(e); }); if (k === 'feats' && N.uses) into.appendChild(N.uses[0]); }
    lay.p1.forEach(function (keys, i) {
      var c = document.createElement('div'); c.className = 'col col-' + 'abcd'[lay.w ? lay.w[i] : i]; c.dataset.col = i; cols.appendChild(c);
      keys.forEach(function (k) { if (k === 'vig') { var v = document.createElement('div'); v.className = 'vig'; v.dataset.key = 'vig'; c.appendChild(v); } else put(k, c); });
      if (keys.length && !/^(feats|skills|vig|notes)$/.test(keys[keys.length - 1])) c.dataset.loose = 1;
    });
    if (tmpl && tmpl.length === lay.p1.length) cols.style.gridTemplateColumns = lay.w.map(function (j) { return 'minmax(0, ' + tmpl[j] + 'fr)'; }).join(' ');
    var pair = null;
    lay.flow.forEach(function (k) {
      if (pack && N[k] && (k === 'story' || HALF.indexOf(k) >= 0)) { if (!pair) { pair = document.createElement('div'); pair.className = 'fl pack'; src.appendChild(pair); } put(k, pair); return; }
      if (!N[k] || !N[k].length || k === 'feats' || k === 'vig') return;
      if (HALF.indexOf(k) < 0) { if (!pack) pair = null; put(k, src); return; }
      if (!pair || pair.children.length > (spill.length ? 2 : 1)) { pair = document.createElement('div'); pair.className = 'fl cols two'; src.appendChild(pair); }
      put(k, pair);
    });
    $$('.cols.two', src).forEach(function (e) { if (e.children.length === 1) e.classList.add('one'); if (e.children.length === 3) e.classList.add('three'); });
    if (skin) $$('.prof dt', document).forEach(function (dt) { if (/^(Навыки|Спасброски)$/.test(dt.textContent)) { dt.nextElementSibling.remove(); dt.remove(); } });   // уже отмечены кружками рядом
    if (skin) $$('.ds small').forEach(function (e) { e.textContent = 'Спасброски смерти'; });
    last = lay;
  }
  function place(page, flow) {
    var d = document.createElement('div'); d.className = 'deco'; d.innerHTML = DECO[skin] ? DECO[skin](flow) : ''; page.insertBefore(d, page.firstChild);
  }
  function relay() { window.PrintPages.run(); trim($('#sheet')); if (!probing) finish(); }
  function pages() { return $$('#sheet > .page').length; }
  /* «Заметки» не должны тянуть за собой пустую страницу */
  function trim(sheet) {
    var all = $$('.page', sheet), p = all[all.length - 1], b = $('.flow-body', p); if (!b) return;
    var n = $('.notes-fl', p), l = n && $('.lines', n); if (l && l.offsetHeight < 34) { n.remove(); }                      // заголовок «Заметки» без единой строки не нужен
    if (all.length < 3) return;
    if (![].some.call(b.children, function (e) { return !e.classList.contains('notes-fl'); })) { p.remove(); all.pop(); $$('.page.flow .pg', sheet).forEach(function (el, i) { el.textContent = 'стр. ' + (i + 2) + ' из ' + all.length; }); }
  }
  /* выключенные детали и сдвиги, которые задал человек */
  function details(st) {
    var k = skin || 'old', off = isOff(st), mv = (st.move || {})[k] || {};
    $$('#sheet [data-d]').forEach(function (g) {
      var id = g.dataset.d, m = mv[id]; g.style.display = off(id) ? 'none' : ''; if (!('mv' in g.dataset) || !m) return;
      var s = m[2] || 1, c = {x: 0, y: 0, width: 0, height: 0}; try { g.removeAttribute('transform'); c = g.getBBox(); } catch (e) {}
      g.setAttribute('transform', 'translate(' + f((m[0] || 0) + (c.x + c.width / 2) * (1 - s)) + ' ' + f((m[1] || 0) + (c.y + c.height / 2) * (1 - s)) + ') scale(' + s + ')');
    });
  }
  function isOff(st) {
    var k = skin || 'old', by = (st.det || {})[k] || {}, ex = {}; ((META[k] || {}).details || []).concat(window.PrintStickers.list).forEach(function (d) { if (d.off) ex[d.id] = 1; });
    return function (id) { return id in by ? !by[id] : !!ex[id]; };
  }
  /* страницы разложены окончательно: имя по ширине, сдвиги, рисунки стиля, мелочи, рамка */
  function finish() {
    var sheet = $('#sheet'), st = S.state || {}, md = $('.p1 .medal', sheet), mv = ((st.move || {})[skin || 'old'] || {}).medal;
    $$('.hero.small .name', sheet).forEach(function (n) { var z = parseFloat(getComputedStyle(n).fontSize); n.style.fontSize = ''; for (var i = 0; i < 20 && n.scrollWidth > n.clientWidth + 1; i++) n.style.fontSize = (z *= .95) + 'px'; });
    if (md) { md.style.translate = mv ? f(mv[0]) + 'mm ' + f(mv[1]) + 'mm' : ''; md.style.scale = mv && mv[2] ? mv[2] : ''; }
    if (AFTER[skin]) AFTER[skin](sheet, st); window.PrintStickers.draw(sheet, st, isOff(st)); window.PrintOrn.apply(sheet, st); details(st);
    document.dispatchEvent(new Event('sheet:laid'));
  }
  /* плотность: 0 — как задумано, 1 — самое сжатое; auto подбирает наименьшую, при которой хватает двух страниц */
  function density(d) { R.style.setProperty('--d', f(d)); R.toggleAttribute('data-tight', d > .55); }          // за серединой — заклинание в одну строку, вещи в три колонки
  function lonely() { var s = $('#sheet .page.flow .fl-cols.skills'); return s && s.children.length < 7 && $('#sk-first') && !$('#sk-first').closest('[hidden]'); }
  /* на первой странице ничего не срезано снизу */
  function cut() { return $$('.p1 .col > .notes-fl').some(function (n) { return n.offsetParent && n.offsetHeight < 60; }) || $$('.p1 .col .box > :not(h3)').some(function (e) { return e.offsetParent && !e.classList.contains('sk-list') && e.scrollHeight > e.clientHeight + 3; }) || $$('.p1 .col').some(function (c) { var l = c.lastElementChild; return l && l.offsetParent && l.getBoundingClientRect().bottom > c.getBoundingClientRect().bottom + 2; }); }
  function fit(st) {
    var base = (st.d || 0) / 100, res = {d: base, pages: 0, auto: false}, best = null; probing = true; density(base); relay(); res.pages = pages();
    if (st.two !== false && (res.pages > 2 || lonely() || cut())) {
      for (var d = base; d <= 1.001; d += .1) { density(d); relay(); var n = pages(), ok = n <= 2 && !cut(); if (ok && !best) best = {d: d, pages: n}; if (ok && !lonely()) { if (d - best.d < .35) best = {d: d, pages: n}; break; } }
      if (!best) { density(1); relay(); best = {d: 1, pages: pages()}; }
      res = {d: best.d, pages: best.pages, auto: best.d > base + .001}; density(best.d);
    }
    probing = false; relay(); res.pages = pages(); return res;
  }
  /* шрифт стиля ещё скачивается — когда придёт, строки станут другой ширины: разложить заново */
  function fonts() { if (!document.fonts || document.fonts.status !== 'loading') return; var me = wait; document.fonts.ready.then(function () { if (me === wait) { S.apply(S.state); document.dispatchEvent(new Event('sheet:fit')); } }); }
  window.addEventListener('beforeprint', function () { if (S.state) relay(); });
  var S = window.PrintSkins = {
    size: function (w, h) { W = w; H = h; }, W: function () { return W; }, H: function () { return H; }, deco: DECO, after: AFTER, pre: PRE, meta: META, lays: LAY, flow: FLOW, names: NAMES, half: HALF, state: null,
    rnd: rnd, svg: svg, grid: grid, f: f, mm: mm, over: over, wipe: wipe, $: $, $$: $$, copy: copy, isOff: isOff, skin: function () { return skin; }, layout: function () { return last; },
    /* полностью перерисовать лист под настройки st */
    apply: function (st, deep) {
      if (!deep) { spill = []; pack = false; wait++; }
      var p1 = $('.p1'), tpl = $('#flow-page').content, src = $('#flow-src'), key;
      if (!clean) clean = {p1: p1.cloneNode(true), tpl: $('.page', tpl).cloneNode(true), src: src.innerHTML};
      S.state = st; skin = st.skin || ''; key = skin || 'old'; var meta = META[key] || {}, set = (st.set || {})[key] || {}, ph = Object.assign({}, meta.ph, (st.ph || {})[key]);
      p1.replaceWith(clean.p1.cloneNode(true)); p1 = $('.p1'); $('.page', tpl).replaceWith(clean.tpl.cloneNode(true)); src.innerHTML = clean.src;
      function attr(a, v) { if (v) R.setAttribute(a, v); else R.removeAttribute(a); }
      var old = skin ? {} : st.old || {}; attr('data-style', old.style || 'parchment'); attr('data-font', old.font || 'chronicle'); attr('data-paper', st.paper === 'letter' ? 'letter' : 'a4'); attr('data-pencil', st.pencil ? '1' : '0');
      var letter = R.getAttribute('data-paper') === 'letter', land = !!meta.land; W = letter ? 215.9 : 210; H = letter ? 279.4 : 297; if (land) { var t = W; W = H; H = t; }
      attr('data-skin', skin); attr('data-tone', set.tone); attr('data-port', set.port); attr('data-land', land ? '1' : ''); attr('data-fade', ph.edge > 0 ? '1' : '');
      attr('data-orn2', st.orn && st.orn.id && st.orn.id !== 'own' ? st.orn.id : ''); attr('data-ornmode', st.orn && st.orn.mode || 'frame');
      var off = isOff(st); attr('data-off', (meta.details || []).filter(function (d) { return off(d.id); }).map(function (d) { return d.id; }).join(' '));
      /* свои краски, бумага, шрифт — переменными поверх стиля */
      (S.vars || []).forEach(function (v) { R.style.removeProperty(v); }); S.vars = [];
      function vars(o) { for (var v in o || {}) { R.style.setProperty(v, o[v]); S.vars.push(v); } }
      vars(((meta.inks || [])[set.ink || 0] || {}).v); if (set.white && !S.isDark(key, set.tone)) { vars({'--paper': '#fff', '--box': 'transparent', '--tex': 'none'}); } attr('data-white', set.white && !S.isDark(key, set.tone) ? '1' : '');
      if (set.font && S.fonts[set.font]) vars({'--head': S.fonts[set.font].css, '--head-weight': S.fonts[set.font].w || 700});
      vars({'--fsu': (st.size || 100) / 100, '--fade': (ph.edge || 0) * .45 + '%', '--pz': (ph.zoom || 100) / 100}); if (ph.x != null) vars({'--px': ph.x + '%'}); if (ph.y != null) vars({'--py': ph.y + '%'});
      frame(p1, ph); arrange(st); if (PRE[skin]) PRE[skin]($('#sheet'), st); place(p1, false); place($('.page', tpl), true);
      window.PrintPhoto.apply(p1, ph); window.PrintPages.hide = st.hide || [];
      S.result = fit(st);
      if (!deep && st.two !== false) {                                              // не вошло на первую страницу — лишний блок сам уходит на вторую
        var can = ['story', 'pers', 'gear', 'notes', 'prof', 'atk'], had = S.result; while (cut() && can.length) { var x = can.shift(); if (!last.p1.some(function (a) { return a.indexOf(x) >= 0; })) continue; spill.push(x); had = S.apply(st, true); }
        if (S.result.pages > 2) { var one = S.result; pack = true; had = S.apply(st, true); if (had.pages > 2) { pack = false; had = S.apply(st, true); } }
        S.result = had; had.spill = spill.slice();
      }
      if (!deep) fonts();
      return S.result;
    },
    isDark: function (k, tone) { return k === 'night' ? tone !== 'light' : tone === 'dark'; },
    portrait: function () { var i = $('.medal img', clean.p1); return i ? i.getAttribute('src') : ''; }, hasPortrait: function () { return !!S.portrait(); }
  };
})();
