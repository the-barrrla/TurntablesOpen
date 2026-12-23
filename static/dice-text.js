/* Кости в текстах.

   Запись костей в справочных текстах — «1к6 + 2», «2к8+3», «2d6» — становится кнопкой. Нажатие открывает окно броска
   уже заполненным: кости, модификатор, вид урона и источник. Сайт не бросает: человек бросает настоящие кости и
   вписывает сумму, сайт прибавляет модификатор. Итог можно сразу вписать в «Действие»:
     • на странице «Действие» (подсказки «Бросайте: …», открытый оттуда статблок) — в поля «Сколько» и «Вид урона»;
     • в статблоке врага в бою и на листе своего героя — кнопкой «Открыть «Действие» с этим числом»;
     • в справочнике и бестиарии действовать некому — окно только считает итог.
   Размечаются тексты в контейнерах SCOPE; ссылки, кнопки, подписи полей и заголовки сворачивающихся блоков не трогаются.
   Разбор текста (find, context, …) — без DOM, его проверяет tests/dice_text.cjs. Стили — static/dice-text.css. */
(function (root) {
  'use strict';

  // ---------- разбор текста ----------
  var SIZES = {2: 1, 3: 1, 4: 1, 6: 1, 8: 1, 10: 1, 12: 1, 20: 1, 100: 1};
  var SEP = '[кКkKdDдД]';
  var RX = new RegExp('(\\d{1,3})\\s?' + SEP + '(\\d{1,3})(?:\\s?([+\\-−–])\\s?(\\d{1,3})(?!\\d|\\s?' + SEP + '\\s?\\d))?', 'g');
  var WORD = /[0-9A-Za-zА-Яа-яЁё_]/;
  var TYPES = [
    ['рубящий', /рубящ|slashing/i], ['колющий', /колющ|piercing/i], ['дробящий', /дробящ|bludgeoning/i],
    ['огонь', /огн[её]м|огня|огненн|огонь|\bfire\b/i], ['холод', /холод|\bcold\b/i], ['электричество', /электрич|молни|lightning/i],
    ['звук', /звук|thunder/i], ['кислота', /кислот|\bacid\b/i], ['яд', /(?:^|[^а-яё])яд(?:ом|а|у)?(?![а-яё])|ядовит|poison/i],
    ['некротический', /некротич|necrotic/i], ['излучение', /излучени|radiant/i], ['силовое поле', /силов\S*\s+пол|\bforce\b/i],
    ['психический', /психич|psychic/i]
  ];
  var DMG = /урон|damage/i, HEAL = /восстанавлива|восстанов|исцел|лечени|лечит|regain|restore/i, TEMP = /временн\S*\s+хит|temporary hit/i;

  /* Все записи костей в строке: [{i, len, raw, n, die, mod}]. Кость — только настоящая (к4 … к20, к100), перед записью
     и после неё не должно быть буквы или цифры; «+ 3» не забирается, если дальше идёт ещё одна кость («1к6 + 2к8»). */
  function find(text) {
    var out = [], m;
    text = String(text || '');
    RX.lastIndex = 0;
    while ((m = RX.exec(text))) {
      var n = +m[1], die = +m[2], end = m.index + m[0].length;
      if (!SIZES[die] || n < 1 || n > 99) continue;
      if (m.index && WORD.test(text.charAt(m.index - 1))) continue;
      if (end < text.length && WORD.test(text.charAt(end))) continue;
      out.push({i: m.index, len: m[0].length, raw: m[0], n: n, die: die, mod: m[3] ? (m[3] === '+' ? 1 : -1) * +m[4] : 0});
    }
    return out;
  }

  function clauseAfter(s) {       // до конца фразы, слова «плюс» или следующей записи костей
    s = String(s || '').slice(0, 90);
    var cut = /[.;!?\n]|\sплюс\s|\splus\s/i.exec(s), next = find(s)[0], at = s.length;
    if (cut) at = Math.min(at, cut.index);
    if (next) at = Math.min(at, next.i);
    return s.slice(0, at);
  }
  function clauseBefore(s) {      // от начала фразы или предыдущей записи костей
    s = String(s || '').slice(-70);
    var list = find(s), from = 0, rx = /[.;!?\n]/g, m;
    while ((m = rx.exec(s))) from = m.index + 1;
    if (list.length) from = Math.max(from, list[list.length - 1].i + list[list.length - 1].len);
    return s.slice(from);
  }
  function typeOf(s) {
    var best = '', at = Infinity;
    TYPES.forEach(function (t) { var m = t[1].exec(s); if (m && m.index < at) { at = m.index; best = t[0]; } });
    return best;
  }

  /* Что это за бросок, по словам вокруг записи: {kind: damage | heal | temp | roll, dtype}. */
  function context(before, after) {
    var raw = String(after || ''), a = clauseAfter(raw), b = clauseBefore(before);
    if (/^[\s+]*$/.test(a)) {       // «1к6 + 2к8 урона огнём»: первая кость — того же броска, что и следующая
      var nx = find(raw.slice(0, 90))[0];
      if (nx && nx.i === a.length) return context(before, raw.slice(nx.i + nx.len));
    }
    if (DMG.test(a)) return {kind: 'damage', dtype: typeOf(a)};
    if (TEMP.test(a) || TEMP.test(b)) return {kind: 'temp', dtype: ''};
    if (HEAL.test(b) || HEAL.test(a)) return {kind: 'heal', dtype: ''};
    if (DMG.test(b)) return {kind: 'damage', dtype: typeOf(b)};
    return {kind: 'roll', dtype: ''};
  }

  function label(d, crit) {
    return d.n * (crit ? 2 : 1) + 'к' + d.die + (d.mod ? (d.mod > 0 ? ' + ' : ' − ') + Math.abs(d.mod) : '');
  }
  function range(d, crit) { var n = d.n * (crit ? 2 : 1); return {n: n, min: n, max: n * d.die}; }
  function total(d, sum, kind) { var t = sum + d.mod; return kind === 'roll' ? t : Math.max(0, t); }
  function average(d) { return Math.floor(d.n * (d.die + 1) / 2 + d.mod); }

  /* Крит по правилу кампании: dice — костей вдвое больше (label, range), max — к обычному броску максимум костей,
     double — итог вдвое. sum — что выпало; для dice — на удвоенных костях. */
  function critTotal(d, sum, mode) {
    var t = total(d, sum, 'damage');
    return mode === 'max' ? t + d.n * d.die : mode === 'double' ? 2 * t : t;
  }

  var api = {critTotal: critTotal, find: find, context: context, label: label, range: range, total: total, average: average};
  if (typeof module !== 'undefined' && module.exports) { module.exports = api; return; }
  root.DiceText = api;
  var doc = root.document;
  if (!doc || !doc.createTreeWalker) return;

  // ---------- разметка страницы ----------
  var SCOPE = '.statblock, .en-desc, .ref-rec, .ref-text, .rt, .feat-brief, .src-hint, .spell-nums-hint, .spell-nums-line, [data-dice-text]';
  var SKIP = 'a, button, summary, label, select, option, textarea, input, script, style, code, kbd, .xv, [contenteditable], [data-dice-skip]';
  var QUICK = new RegExp('\\d\\s?' + SEP + '\\s?\\d');
  var KIND = {damage: 'Урон', heal: 'Лечение', temp: 'Временные хиты', roll: 'Бросок костей'};
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); };
  var icon = function (n) { return typeof root.ic === 'function' ? root.ic(n) : ''; };
  var clean = function (s) { return String(s || '').replace(/\s+/g, ' ').trim(); };
  var busy = false, mo = null;

  function mark(box) {
    if (!box || !box.isConnected || !QUICK.test(box.textContent)) return;
    var w = doc.createTreeWalker(box, NodeFilter.SHOW_TEXT, null), nodes = [], n;
    while ((n = w.nextNode())) if (QUICK.test(n.nodeValue)) nodes.push(n);
    nodes.forEach(function (node) {
      var p = node.parentElement;
      if (!p || p.closest(SKIP) || p.closest('.dice-tap')) return;
      var text = node.nodeValue, list = find(text), last = 0;
      if (!list.length) return;
      var frag = doc.createDocumentFragment();
      list.forEach(function (d) {
        frag.appendChild(doc.createTextNode(text.slice(last, d.i)));
        var b = doc.createElement('button');
        b.type = 'button'; b.className = 'dice-tap'; b.textContent = d.raw;
        b.dataset.n = d.n; b.dataset.die = d.die; b.dataset.mod = d.mod;
        b.setAttribute('aria-haspopup', 'dialog');
        b.title = 'Открыть окно броска: ' + label(d);
        frag.appendChild(b);
        last = d.i + d.len;
      });
      frag.appendChild(doc.createTextNode(text.slice(last)));
      node.parentNode.replaceChild(frag, node);
    });
  }
  function markAll(scope) {
    busy = true;
    try {
      if (scope && scope.closest && scope.closest(SCOPE)) mark(scope.closest(SCOPE));
      Array.prototype.forEach.call((scope || doc).querySelectorAll ? (scope || doc).querySelectorAll(SCOPE) : [], mark);
    } finally { if (mo) mo.takeRecords(); busy = false; }
  }

  // ---------- что вокруг записи ----------
  function around(btn) {
    var block = btn.closest('p, li, dd, dt, td, th, div, article, section, blockquote') || btn.parentNode, out = {before: '', after: ''};
    try {
      var r = doc.createRange();
      r.selectNodeContents(block); r.setEndBefore(btn); out.before = r.toString();
      r.selectNodeContents(block); r.setStartAfter(btn); out.after = r.toString();
    } catch (e) { /* без окружения — просто «бросок» */ }
    return out;
  }
  function headText(el) {
    if (!el) return '';
    var c = el.cloneNode(true);
    Array.prototype.forEach.call(c.querySelectorAll('span, small, svg, button, a, .badge'), function (x) { x.remove(); });
    return clean(c.textContent).replace(/[.:]$/, '').slice(0, 70);
  }
  /* Источник: {title — что именно (действие существа, заклинание, умение), sub — чьё оно или с какой страницы}. */
  function source(btn) {
    var sb = btn.closest('.statblock'), title = '', sub = '';
    if (sb) {
      sub = headText(sb.querySelector('.sb-name'));
      var feat = btn.closest('.sb-feat');
      title = feat ? headText(feat.querySelector('.sb-fn')) : btn.closest('.sb-core') ? 'Хиты' : '';
      return title ? {title: title, sub: sub} : {title: sub, sub: ''};
    }
    if (btn.closest('.src-hint, .spell-nums-hint')) {       // подсказка «Бросайте: …» на «Действии»: источник уже вписан в подпись действия
      var af = actionForm(), named0 = af && clean(af.elements.desc.value);
      if (named0) return {title: named0.slice(0, 70), sub: ''};
    }
    var rules = btn.closest('.ref-rec-rules');
    if (rules) {                                            // ширма: имя — только у карточки ловушки и у подраздела с названием
      var trap = btn.closest('.trp-card'), part = btn.closest('.ref-part'), first = part && part.firstElementChild;
      title = trap ? headText(trap.querySelector('.ref-card-h b')) : first && first.matches('.rt-h') ? headText(first) : '';
      if (part && !title) return {title: '', sub: ''};      // пример без названия: чужое имя (кампании, страницы) не подставляем
      sub = headText(rules.querySelector('.ref-title'));
      return title && title !== sub ? {title: title, sub: sub} : {title: sub, sub: ''};
    }
    var holder = btn.closest('article, section, dialog, .card, main'), dd = btn.closest('dd');
    // заголовки чужих окон внутри записи («Фото» у Мастера стоит раньше названия) не в счёт
    var head = holder && Array.prototype.filter.call(holder.querySelectorAll('.ref-title, h1, h2, h3'), function (h) {
      var d = h.closest('dialog'); return !d || d.contains(btn);
    })[0];
    sub = headText(head) || headText(doc.querySelector('main h1')) || clean(doc.title).slice(0, 70);
    var named = btn.closest('details.spell, details.ref-feat, .sheet-features > li');
    if (named) title = headText(named.querySelector('summary b, .sheet-feature-title > b'));
    else if (dd && dd.previousElementSibling && dd.previousElementSibling.tagName === 'DT') title = headText(dd.previousElementSibling);
    return title && title !== sub ? {title: title, sub: sub} : {title: sub, sub: ''};
  }

  // ---------- куда вписать итог ----------
  var lastStatblock = null;        // кнопка «Статблок», с которой открыли окно статблока: рядом с ней — «Действие» этого существа
  function nearAction(el) {
    for (var i = 0, p = el && el.parentElement; p && p !== doc.body && i < 7; i++, p = p.parentElement) {
      var seen = {}, list = [];
      Array.prototype.forEach.call(p.querySelectorAll('a[href*="/action?actor="]'), function (a) { if (!seen[a.href]) { seen[a.href] = 1; list.push(a); } });
      if (list.length === 1) return list[0].href;
      if (list.length > 1) return '';
    }
    return '';
  }
  function ownHeroAction() {       // лист своего героя: «Действие» доступно, когда доступна запись проверок (can_log)
    var m = /^\/character\/(\d+)\/?$/.exec(root.location.pathname), cid = root.LIVE && root.LIVE.cid, src = m && doc.getElementById('chk-' + m[1]);
    if (!m || !cid || !src) return '';
    try { if (!JSON.parse(src.textContent).can_log) return ''; } catch (e) { return ''; }
    return '/campaign/' + cid + '/action?actor=pc:' + m[1];
  }
  function actionForm() { var a = doc.getElementById('amount'); return a && a.form && a.form.elements.desc ? a.form : null; }
  function destination(btn) {
    var f = actionForm();
    if (f) return {mode: 'fill', form: f};
    var from = btn.closest('#statblock-dialog') && lastStatblock && lastStatblock.isConnected ? lastStatblock : btn;
    var url = nearAction(from) || (btn.closest('#statblock-dialog') ? '' : ownHeroAction());
    return url ? {mode: 'go', url: url} : {mode: 'none'};
  }

  function setRadio(f, name, v) {
    var el = f.querySelector('input[name="' + name + '"][value="' + v + '"]');
    if (!el || el.disabled || el.closest('[hidden]')) return false;
    if (!el.checked) { el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true})); }
    return true;
  }
  /* Вписать итог в форму «Действие»: число, вид урона, эффект, подпись (если пустая). Возвращает сумму, которая стоит в поле. */
  function fill(f, res, add) {
    var eff = {heal: 'heal', temp: 'temp', damage: 'damage'}[res.kind];
    // лечить можно и своими словами: если чем действуют, ещё не выбрано, — вкладка «Другое»
    if (eff && eff !== 'damage' && !f.classList.contains('is-src')) setRadio(f, 'type', 'other');
    if (eff) setRadio(f, 'effect', eff);
    var a = f.elements.amount, was = add ? Math.max(0, parseInt(a.value, 10) || 0) : 0, put = res.total;
    var fc = f.elements.crit, fm = f.elements.crit_max;
    if (res.raw != null && fc && !fc.disabled && !fc.closest('[hidden]')) {       // крит «максимум» или «вдвое» досчитает само «Действие»
      put = res.raw;
      fc.checked = true; fc.dispatchEvent(new Event('change', {bubbles: true}));
      if (root.DamageParts && root.DamageParts.critMax && res.max) root.DamageParts.critMax((add ? parseInt(fm.value, 10) || 0 : 0) + res.max);
    }
    a.value = was + put;
    a.dispatchEvent(new Event('input', {bubbles: true}));
    a.dispatchEvent(new Event('change', {bubbles: true}));
    var dt = f.elements.dtype;
    if (res.kind === 'damage' && res.dtype && dt && !dt.disabled && !add && (!dt.value || res.force)) (root.ActionForm ? root.ActionForm.setDt : function (v) { dt.value = v; })(res.dtype);
    if (res.title && f.elements.desc && !f.elements.desc.value.trim()) f.elements.desc.value = res.title.slice(0, 120);
    return was + put;
  }
  /* После перехода на «Действие»: выбрать тот же источник в списках страницы (действие существа, оружие, заклинание, умение),
     если он там есть под тем же названием, и вписать итог. */
  function pickSource(f, title) {
    var want = clean(title).toLowerCase(), found = false;
    if (!want) return false;
    [['src-monster', 'attack', function (o) { return clean(o.dataset.name).toLowerCase().replace(/^(легендарное|реакция): /, ''); }],
     ['src-weapon', 'attack', function (o) { return clean(o.dataset.name).toLowerCase(); }],
     ['src-spell', 'spell', function (o) { return clean(o.textContent).toLowerCase().replace(/\s*[(\[·—].*$/, ''); }],
     ['src-feature', 'feature', function (o) { return clean(o.value).toLowerCase(); }]].forEach(function (row) {
      var sel = doc.getElementById(row[0]);
      if (found || !sel) return;
      var opt = Array.prototype.filter.call(sel.options, function (o) { return o.value && row[2](o) === want; })[0];
      if (!opt) return;
      setRadio(f, 'type', row[1]);
      sel.value = opt.value;
      sel.dispatchEvent(new Event('change', {bubbles: true}));
      found = true;
    });
    return found;
  }
  var KEY = 'dice-text:go';
  function arrive() {
    var raw = null, f = actionForm();
    try { raw = JSON.parse(sessionStorage.getItem(KEY) || 'null'); sessionStorage.removeItem(KEY); } catch (e) { raw = null; }
    if (!raw || !f || Date.now() - raw.t > 120000 || root.location.href.indexOf(raw.url) < 0) return;
    var picked = pickSource(f, raw.title);
    raw.force = !picked;
    fill(f, raw, false);
    if (root.Toast) root.Toast.info('Из текста вписано: ' + (raw.title ? raw.title + ' — ' : '') + result(raw) + '. Выберите цель и проверьте остальное.', 8000);
  }

  // ---------- окно ----------
  function result(r) {
    if (r.kind === 'damage') return r.total + (r.dtype ? ' (' + r.dtype + ')' : '') + ' урона';
    if (r.kind === 'heal') return r.total + ' — лечение';
    if (r.kind === 'temp') return r.total + ' — временные хиты';
    return String(r.total);
  }
  var dlg = null;
  function close() { if (dlg) { if (dlg.open) dlg.close(); dlg.remove(); dlg = null; } }

  function open(btn) {
    var d = {n: +btn.dataset.n, die: +btn.dataset.die, mod: +btn.dataset.mod};
    if (!(d.n > 0) || !SIZES[d.die]) return;
    var near = around(btn), ctx = btn.closest('.sb-core') ? {kind: 'roll', dtype: ''} : context(near.before, near.after);
    var src = source(btn), dest = destination(btn), kind = ctx.kind;
    var MODE = dest.mode === 'fill' && dest.form.dataset.crit || root.LIVE && root.LIVE.crit || 'dice';
    var CRIT = {dice: 'Критическое попадание — костей вдвое больше', max: 'Критическое попадание — плюс максимум костей (' + d.n * d.die + ')',
      double: 'Критическое попадание — итог вдвое больше'}[MODE];
    close();
    dlg = doc.createElement('dialog');
    dlg.className = 'dice-dlg'; dlg.id = 'dice-modal';
    dlg.setAttribute('aria-labelledby', 'dice-h');
    // заклинание со спасброском («Действие» погасило у него галочку крита): крита не бывает
    // и у правил ширмы: падение, ловушки и погода критом не бьют
    var noCrit = btn.closest('.ref-rec-rules') || dest.mode === 'fill' && btn.closest('.spell-nums-hint') && dest.form.elements.crit && dest.form.elements.crit.disabled;
    var word = kind === 'damage' ? 'в урон' : kind === 'heal' ? 'в лечение' : kind === 'temp' ? 'во временные хиты' : 'в «Сколько»';
    var main = dest.mode === 'fill' ? '<button class="btn" data-dice-do="fill">Вписать ' + word + '</button>'
      : dest.mode === 'go' ? '<button class="btn" data-dice-do="go">' + icon('u-action') + ' Открыть «Действие» с этим числом</button>' : '';
    var what = KIND[kind] + (kind === 'damage' && ctx.dtype ? ' (' + esc(ctx.dtype) + ')' : '');
    dlg.innerHTML = '<div class="check-card roll-card rq-card dice-card">' +
      '<button type="button" class="roll-x" aria-label="Закрыть">×</button>' +
      (src.title ? '<div class="rq-eyebrow">' + icon('u-dice') + '<span>' + what + '</span></div>' : '') +
      '<h2 id="dice-h">' + (src.title ? esc(src.title) : what) + '</h2>' +
      (src.sub ? '<p class="rq-hero">' + esc(src.sub) + '</p>' : '') +
      '<div class="rq-who"><span class="rq-bonus"><small>Кости</small><b class="dice-f"></b></span></div>' +
      '<p class="roll-how"></p>' +
      (kind === 'damage' && !noCrit ? '<label class="check small dice-crit"><input type="checkbox" name="crit"> <span>' + CRIT + '</span></label>' : '') +
      '<form class="roll-form rq-form" novalidate>' +
      '<div class="rq-dice"><label class="rq-die"><span class="dice-l"></span><input name="sum" type="number" inputmode="numeric" autocomplete="off" placeholder="—"></label></div>' +
      '<p class="rq-sum" aria-live="polite"></p>' +
      '<div class="row check-btns">' + main + '<button type="button" class="btn btn-ghost roll-close">Закрыть</button></div>' +
      (dest.mode === 'fill' ? '<p class="small dice-add" hidden><button type="button" class="linkbtn" data-dice-do="add"></button></p>' : '') +
      '<p class="muted small roll-msg" role="status"></p></form></div>';
    (btn.closest('dialog[open]') || doc.body).appendChild(dlg);
    var f = dlg.querySelector('form'), inp = f.elements.sum, sumEl = dlg.querySelector('.rq-sum'), msg = dlg.querySelector('.roll-msg');
    var critEl = dlg.querySelector('input[name=crit]'), addP = dlg.querySelector('.dice-add');
    var critNow = function () { return !!(critEl && critEl.checked); };
    var crit = function () { return MODE === 'dice' && critNow(); };          // вдвое больше костей — только по правилам книги
    var sumOf = function (v) { return critNow() && MODE !== 'dice' ? critTotal(d, v, MODE) : total(d, v, kind); };
    // в «Действии» крит уже отмечен: кости атаки там удвоены в самой подсказке, а у заклинания — нет
    if (critEl && (MODE !== 'dice' || btn.closest('.spell-nums-hint')) && dest.mode === 'fill' && dest.form.elements.crit && dest.form.elements.crit.checked && !dest.form.elements.crit.disabled) critEl.checked = true;
    var value = function () { var r = range(d, crit()), v = parseInt(inp.value, 10); return v >= r.min && v <= r.max ? v : null; };
    var res = function () { return {kind: kind, dtype: ctx.dtype, title: src.title, total: sumOf(value()),
      raw: critNow() && MODE !== 'dice' ? total(d, value(), kind) : null, max: MODE === 'max' ? d.n * d.die : 0}; };
    // одна подсказка внизу — что делать с итогом; «бросайте за столом» уже сказано строкой «Бросьте …» сверху
    msg.textContent = dest.mode === 'none'
      ? 'Итог назовите вслух' + (root.LIVE && root.LIVE.admin ? ' или впишите в «Действие».' : ': урон и лечение записывает тот, кто действует.') : '';
    function update() {
      var r = range(d, crit()), v = value(), dice = r.n + 'к' + d.die;
      dlg.querySelector('.dice-f').textContent = label(d, crit());
      dlg.querySelector('.dice-l').textContent = r.n > 1 ? 'Сумма на костях' : 'Выпало на к' + d.die;
      inp.min = r.min; inp.max = r.max;
      dlg.querySelector('.roll-how').innerHTML = 'Бросьте <b>' + dice + '</b> и впишите ' + (r.n > 1 ? 'сумму' : 'результат') +
        (d.mod ? ' — <b>' + (d.mod > 0 ? '+' : '−') + Math.abs(d.mod) + '</b> сайт прибавит сам.' : '.');
      if (addP) {
        var cur = parseInt(dest.form.elements.amount.value, 10) || 0;
        addP.hidden = !(cur > 0);
        addP.firstChild.textContent = 'Прибавить к уже вписанному (' + cur + ')';
      }
      if (v == null) {
        sumEl.classList.remove('ready');
        sumEl.textContent = inp.value === '' ? 'Впишите, что выпало, — итог посчитает сайт.' : 'На ' + dice + ' выпадает от ' + r.min + ' до ' + r.max + '.';
        return;
      }
      var t = sumOf(v), boost = critNow() && MODE !== 'dice' ? (MODE === 'max' ? ' <i>+' + d.n * d.die + '</i>' : ' <i>× 2</i>') : '';
      sumEl.classList.add('ready');
      sumEl.innerHTML = '<span class="rq-eq">' + (boost && MODE === 'double' && d.mod ? '(' : '') + v + (d.mod ? ' <i>' + (d.mod > 0 ? '+' : '−') + Math.abs(d.mod) + '</i>' : '') + (boost && MODE === 'double' && d.mod ? ')' : '') + boost + '</span> = <b>' + t + '</b>' +
        (kind === 'damage' ? '<span class="dice-unit">урон' + (ctx.dtype ? ' (' + esc(ctx.dtype) + ')' : '') + '</span>' : kind === 'heal' ? '<span class="dice-unit">лечение</span>' :
          kind === 'temp' ? '<span class="dice-unit">временные хиты</span>' : '');
    }
    function act(how) {
      if (value() == null) { var r = range(d, crit()); msg.textContent = 'Впишите, что выпало на костях: от ' + r.min + ' до ' + r.max + '.'; msg.className = 'small roll-msg bad'; inp.focus(); return; }
      var out = res();
      if (how === 'go') {
        out.t = Date.now(); out.url = dest.url.replace(/^https?:\/\/[^/]+/, '');
        try { sessionStorage.setItem(KEY, JSON.stringify(out)); } catch (e) { /* хранилище недоступно — «Действие» откроется пустым */ }
        root.location.href = dest.url;
        return;
      }
      var now = fill(dest.form, out, how === 'add'), a = dest.form.elements.amount, sd = btn.closest('#statblock-dialog');
      close();
      if (sd && sd.open) sd.close();
      if (root.Toast) root.Toast.ok('Вписано в «Сколько»: ' + now + (out.kind === 'damage' && out.dtype && how !== 'add' ? ' (' + out.dtype + ')' : ''), 4000);
      if (!a.closest('[hidden]')) { a.focus(); if (a.scrollIntoView) a.scrollIntoView({block: 'center'}); }
    }
    dlg.addEventListener('input', update);
    dlg.addEventListener('change', update);
    dlg.addEventListener('cancel', function (e) { e.preventDefault(); e.stopPropagation(); close(); btn.focus(); });
    dlg.addEventListener('click', function (e) {
      if (e.target === dlg || e.target.closest('.roll-close, .roll-x')) { e.preventDefault(); e.stopPropagation(); close(); btn.focus(); return; }
      var b = e.target.closest('[data-dice-do]');
      if (b) { e.preventDefault(); e.stopPropagation(); act(b.dataset.diceDo); }
    });
    f.addEventListener('submit', function (e) { e.preventDefault(); if (dest.mode === 'none') { close(); btn.focus(); } else act(dest.mode); });
    update();
    try { dlg.showModal(); } catch (e) { dlg.setAttribute('open', ''); }
    setTimeout(function () { if (dlg) inp.focus(); }, 30);
  }

  // ---------- события ----------
  doc.addEventListener('click', function (e) {
    var t = e.target;
    if (!t || !t.closest) return;
    var sb = t.closest('[data-statblock]');
    if (sb) lastStatblock = sb;
    var b = t.closest('.dice-tap');
    if (b) { e.preventDefault(); open(b); }
  });

  var pending = [], timer = null;
  function flush() {
    timer = null;
    var list = pending; pending = [];
    busy = true;
    try {
      list.forEach(function (el) {
        if (!el.isConnected) return;
        var box = el.closest(SCOPE);
        if (box) mark(box);
        else Array.prototype.forEach.call(el.querySelectorAll(SCOPE), mark);
      });
    } finally { if (mo) mo.takeRecords(); busy = false; }
  }
  function start() {
    markAll();
    if (!root.MutationObserver) { arrive(); markAll(); return; }
    mo = new MutationObserver(function (recs) {
      if (busy) return;
      recs.forEach(function (r) {
        if (!r.addedNodes.length) return;
        var el = r.target.nodeType === 1 ? r.target : r.target.parentElement;
        if (!el || el.closest('.dice-dlg') || pending.indexOf(el) >= 0) return;
        if (el.closest(SCOPE)) { pending.push(el); return; }
        for (var i = 0; i < r.addedNodes.length; i++) {
          var n = r.addedNodes[i];
          if (n.nodeType === 1 && (n.matches(SCOPE) || n.querySelector(SCOPE))) { pending.push(el); return; }
        }
      });
      if (pending.length && !timer) timer = setTimeout(flush, 60);
    });
    mo.observe(doc.body, {childList: true, subtree: true});
    // после перехода из окна броска на «Действие»: ждём, пока загрузятся остальные скрипты страницы (тосты)
    var done = false, late = function () { if (!done) { done = true; arrive(); } };
    if (doc.readyState === 'complete') late();
    else { doc.addEventListener('DOMContentLoaded', late); root.addEventListener('load', late); }
  }
  doc.addEventListener('gloss:scan', function (e) { if (e.detail && e.detail.nodeType === 1) markAll(e.detail); });
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', start); else start();
})(typeof window !== 'undefined' ? window : globalThis);
