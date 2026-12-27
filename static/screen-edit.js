/* Карандаш на ширме (только у Мастера): окно правки куска раздела, подсказки к слову, состояния, свойства оружия.
   turntables/screen_edit.py → /screen/text. Кнопка: data-scr-edit="ключ"; «Сбросить» в списке «Что изменено» — data-scr-drop.
   Своё — хоумрул строкой и свой раздел (turntables/screen_own.py → /screen/own): data-scr-own="rule|sec" [data-sec] — новый,
   data-scr-own-id — правка, data-scr-own-drop — удалить; окно то же, полей больше.
   Текст показывается кусками: абзацы — в поле, таблица — по клеткам; на сервер уходит одной строкой с разметкой
   turntables/rules_text.py (**жирное**, «- пункт», «| клетка |»). После сохранения запись на экране перечитывается сама
   (data-scr-rec — её адрес), а страница получает событие «screen:saved» {gloss, changed}. */
(function () {
  var me = document.currentScript, URL_ = me && me.dataset.url; if (!URL_) return;
  var dlg, cur, opener, focused;

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function el(html) { var t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstElementChild; }
  function ic(id) {
    var u = document.querySelector('svg use[href*="icons.svg"]'), base = u ? u.getAttribute('href').split('#')[0] : '/static/icons.svg';
    return '<svg class="ic" aria-hidden="true"><use href="' + base + '#' + id + '"></use></svg>';
  }
  function csrf() { return (window.LIVE || {}).csrf || me.dataset.csrf || ''; }
  function say(kind, text) { if (window.Toast) Toast[kind](text); }
  function sure(text, yes) { return window.sure ? window.sure(text, yes) : Promise.resolve(confirm(text)); }
  function ask(url, data) {
    var opt = {credentials: 'same-origin', cache: 'no-store'};
    if (data) { opt.method = 'POST'; opt.body = new URLSearchParams(Object.assign({csrf_token: csrf()}, data)); }
    return fetch(url, opt).then(function (r) {
      if (r.status === 400 && r.headers.get('content-type').indexOf('json') > 0 || r.status === 409 || r.status === 422) return r.json().then(function (j) { throw j; });
      if (!r.ok || r.redirected) throw r.status; return r.json();
    });
  }
  function fail() { say('error', 'Не получилось. Проверьте связь и попробуйте ещё раз.'); }

  // ---------- текст ↔ куски ----------
  function blocks(text) {
    var out = [], b = null;
    text.split('\n').forEach(function (line) {
      var table = line.charAt(0) === '|';
      if (!b || b.table !== table) { b = {table: table, lines: []}; out.push(b); }
      b.lines.push(line);
    });
    return out.map(function (x) {
      return x.table ? {rows: x.lines.map(function (l) { return l.trim().replace(/^\||\|$/g, '').split('|').map(function (c) { return c.trim(); }); })} : {text: x.lines.join('\n')};
    });
  }
  function grow(t) { t.style.height = 'auto'; t.style.height = t.scrollHeight + 2 + 'px'; }
  function cell(v, head, col) {
    return '<label class="scr-cell' + (head ? ' is-head' : '') + '"><span class="scr-cell-l" aria-hidden="true">' + esc(head ? '' : col) + '</span><textarea rows="1" maxlength="1450" aria-label="' + esc(head ? 'Название столбца' : col || 'Клетка') + '">' + esc(v) + '</textarea></label>';
  }
  function row(cells, cols, head) {
    return '<div class="scr-row" role="group">' + cols.map(function (c, i) { return cell(cells[i] || '', head, cols[i]); }).join('')
      + (head ? '<span class="scr-row-x"></span>' : '<button type="button" class="scr-row-x icon-btn" data-row-x aria-label="Убрать строку">' + ic('u-trash') + '</button>') + '</div>';
  }
  /* ширина столбцов — по самому длинному тексту, чтобы «Сл» не занимала полокна, но не уже самого длинного слова */
  function widths(t) {
    var n = t.querySelector('.scr-row').querySelectorAll('.scr-cell').length, w = [], word = [];
    t.querySelectorAll('.scr-row').forEach(function (r) { r.querySelectorAll('textarea').forEach(function (a, i) { w[i] = Math.max(w[i] || 0, Math.min(46, a.value.length)); word[i] = Math.max(word[i] || 0, Math.min(14, a.value.split(/\s+/).reduce(function (m, s) { return Math.max(m, s.length); }, 0))); }); });
    t.classList.toggle('is-slim', n === 2 && w[1] <= 14);      // «Сл», «Бонус» — и на телефоне в одну строку
    t.style.setProperty('--cols', w.slice(0, n).map(function (x, i) { return 'minmax(min(' + word[i] + 'ch + 1.6em, ' + Math.floor(88 / n) + '%), ' + Math.max(7, x) + 'fr)'; }).join(' '));
  }
  function tableEl(rows) {
    var cols = rows[0];
    var t = el('<div class="scr-table"><div class="scr-rows">' + row(cols, cols, true) + rows.slice(1).map(function (r) { return row(r, cols); }).join('') + '</div>'
      + '<div class="scr-table-acts"><button type="button" class="btn btn-small btn-ghost" data-row-add>' + ic('u-plus') + ' Строка</button>'
      + '<button type="button" class="btn btn-small btn-ghost" data-col-add>' + ic('u-plus') + ' Столбец</button>'
      + '<button type="button" class="btn btn-small btn-ghost" data-col-x' + (cols.length < 3 ? ' hidden' : '') + '>Убрать последний столбец</button>'
      + '<button type="button" class="btn btn-small btn-ghost" data-table-x>Убрать таблицу</button></div></div>');
    widths(t);
    return t;
  }
  function textEl(text, label) {
    var t = el('<textarea class="scr-text" rows="3" maxlength="10000" aria-label="' + esc(label) + '"></textarea>');
    t.value = text;
    return t;
  }
  function read(box) {
    return [].map.call(box.children, function (b) {
      if (b.matches('textarea')) return b.value.replace(/^\|/gm, '/').trim();
      return [].map.call(b.querySelectorAll('.scr-row'), function (r) {
        return '| ' + [].map.call(r.querySelectorAll('textarea'), function (c) { return c.value.replace(/\|/g, '/').replace(/\s+/g, ' ').trim(); }).join(' | ') + ' |';
      }).join('\n');
    }).filter(Boolean).join('\n');
  }
  function put(box, text, label) {
    box.innerHTML = '';
    blocks(text).forEach(function (b) { box.appendChild(b.rows ? tableEl(b.rows) : textEl(b.text, label)); });
    box.querySelectorAll('textarea').forEach(grow);
  }

  // ---------- окно ----------
  function build() {
    dlg = el('<dialog class="modal brf-dlg scr-dlg" aria-labelledby="scr-t"><h2 id="scr-t"></h2><p class="brf-where muted"></p><div class="scr-late" role="alert" hidden></div>'
      + '<div class="scr-fields"></div><p class="scr-note" hidden>' + ic('u-info') + '<span></span></p>'
      + '<p class="scr-nums-go"><button type="button" class="btn btn-small btn-ghost" data-scr-nums hidden>' + ic('u-dice') + ' Числа правил</button></p>'
      + '<label class="check scr-all"><input type="checkbox" data-scr-all> <span>Для всех кампаний<small class="muted"></small></span></label>'
      + '<p class="brf-note muted"></p><div class="brf-foot"><button type="button" class="btn btn-ghost scr-del" data-scr-del hidden>Удалить</button><span class="brf-gap"></span>'
      + '<button type="button" class="btn btn-ghost" data-scr-close>Отмена</button><button type="button" class="btn brf-save">Сохранить</button></div></dialog>');
    document.body.appendChild(dlg);
    dlg.addEventListener('input', function (e) {
      if (e.target.matches('textarea')) grow(e.target);
      var t = e.target.closest('.scr-table'); if (t) widths(t);
      if (e.target.matches('.is-head textarea')) heads(t);
      state();
    });
    dlg.addEventListener('focusin', function (e) { if (e.target.matches('.scr-text, .scr-cell textarea, .scr-one')) focused = e.target; });
    dlg.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && e.target.matches('.scr-cell textarea, .scr-one')) {      // в клетке одна строка: Enter — ниже
        e.preventDefault();
        var all = [].slice.call(e.target.closest('.scr-f').querySelectorAll('textarea')), step = e.target.closest('.scr-row') ? e.target.closest('.scr-row').querySelectorAll('textarea').length : 1;
        var next = all[all.indexOf(e.target) + step]; if (next) next.focus();
      }
    });
    dlg.addEventListener('click', click);
    dlg.addEventListener('cancel', function (e) { e.preventDefault(); leave(); });
    dlg.addEventListener('close', function () { cur = null; if (opener && opener.isConnected) opener.focus(); });
  }
  function heads(t) {       // подпись клетки на телефоне — название столбца
    var h = [].map.call(t.querySelectorAll('.is-head textarea'), function (x) { return x.value; });
    t.querySelectorAll('.scr-row').forEach(function (r) {
      r.querySelectorAll('.scr-cell:not(.is-head)').forEach(function (c, i) { c.querySelector('.scr-cell-l').textContent = h[i] || ''; c.querySelector('textarea').setAttribute('aria-label', h[i] || 'Клетка'); });
    });
  }
  function box(key) { return dlg.querySelector('[data-f="' + key + '"]'); }
  function value(f) {
    var b = box(f.key);
    if (f.type === 'check') return b.checked ? '1' : '';
    if (f.type === 'icons') return (b.querySelector(':checked') || {}).value || '';
    if (b.matches('input, select')) return b.value.replace(/\s+/g, ' ').trim();
    return b.matches('textarea') ? b.value.replace(/\s+/g, ' ').trim() : read(b);
  }
  function set(f, text) {
    var b = box(f.key), i;
    if (f.type === 'check') b.checked = !!text;
    else if (f.type === 'icons') { i = b.querySelector('[value="' + text + '"]'); if (i) i.checked = true; }
    else if (b.matches('input, select')) b.value = text;
    else if (b.matches('textarea')) { b.value = text; grow(b); } else put(b, text, f.label);
    state();
  }
  function dirty() { return cur && (cur.fields.some(function (f) { return value(f) !== f.start; }) || all() !== cur.all); }
  function all() { var a = dlg.querySelector('[data-scr-all]'); return a.closest('.scr-all').hidden ? true : a.checked; }
  function leave() {
    if (!dirty()) { dlg.close(); return; }
    sure('Закрыть без сохранения?', 'Закрыть').then(function (ok) { if (ok) dlg.close(); });
  }
  /* «Сбросить» у поля — когда текст не как на сайте; пропавшая вставка — предупреждение */
  function state() {
    if (!cur) return;
    var lost = [];
    cur.fields.forEach(function (f) {
      var v = value(f), r = dlg.querySelector('[data-reset="' + f.key + '"]');
      if (r) r.hidden = cur.own !== undefined || v === f.norm;
      cur.inserts.forEach(function (i) { var m = '{' + i.t + '}'; if (f.site.indexOf(m) >= 0 && v.indexOf(m) < 0) lost.push(i); });
    });
    var nums = lost.filter(function (i) { return i.num; });
    var n = dlg.querySelector('.scr-note'), text = [cur.note].concat(lost.filter(function (i) { return !i.num; }).map(function (i) { return 'Без «{' + i.t + '}» текст перестанет меняться вместе с настройкой кампании.'; }),
      nums.length ? ['Сайт всё равно считает по своим числам: ' + nums.slice(0, 3).map(function (i) { return i.label.charAt(0).toLowerCase() + i.label.slice(1) + ' — ' + i.v; }).join('; ') + (nums.length > 3 ? ' и ещё ' + (nums.length - 3) : '') + '.'] : []).filter(Boolean).join(' ');
    n.hidden = !text; n.classList.toggle('is-warn', !!lost.length); n.querySelector('span').textContent = text;
    dlg.querySelector('[data-scr-nums]').hidden = !cur.inserts.some(function (i) { return i.num; });
  }

  function tools() {
    return '<div class="scr-tools" role="group" aria-label="Разметка"><button type="button" class="chip" data-do="bold" aria-label="Жирным"><b>Ж</b></button>'
      + (cur.own !== undefined ? '<button type="button" class="chip" data-do="head">Подзаголовок</button>' : '')
      + '<button type="button" class="chip" data-do="item">• Пункт</button><button type="button" class="chip" data-do="table">Таблица</button>'
      + '<button type="button" class="chip" data-do="text">Текст ниже</button>'
      + (cur.inserts.length > 6 ? '<details class="scr-ins-all"><summary class="chip scr-ins">Вставки (' + cur.inserts.length + ')</summary>' + cur.inserts.map(ins).join('') + '</details>' : cur.inserts.map(ins).join('')) + '</div>';
  }
  function ins(i) { return '<button type="button" class="chip scr-ins" data-ins="' + esc(i.t) + '" data-tip="' + esc((i.label || 'Вставка из настроек') + '|' + (i.v ? 'сейчас: ' + i.v : 'сейчас выключено')) + '">{' + esc(i.t) + '}</button>'; }
  function headRow(label, key, forId) {
    return '<div class="brf-f"><' + (forId ? 'label for="' + forId + '"' : 'span') + ' class="brf-lab">' + esc(label) + '</' + (forId ? 'label' : 'span') + '><span class="scr-f-acts">'
      + (cur.versions.some(function (v) { return v.key === key; }) ? '<button type="button" class="brf-reset" data-vers="' + esc(key) + '" aria-expanded="false">Прежние</button>' : '')
      + '<button type="button" class="brf-reset" data-reset="' + esc(key) + '" aria-label="Сбросить: ' + esc(label) + '">Сбросить</button></span></div>';
  }
  function fresh(f) {
    return f.fresh ? '<div class="scr-fresh"><p><b>Сайт обновил этот текст.</b> Ваш остаётся, пока вы не решите иначе. Новый текст сайта:</p><p class="scr-fresh-t">' + esc(plain(f.site)) + '</p>'
      + '<button type="button" class="btn btn-small btn-ghost" data-take="' + esc(f.key) + '">Взять новый</button></div>' : '';
  }
  function plain(t) { return t.replace(/\*\*/g, '').replace(/^\| ?| ?\|$/gm, '').replace(/ \| /g, ' — ').replace(/^- /gm, '• '); }
  function when(at) {
    var d = new Date(at.replace(' ', 'T'));
    return isNaN(d) ? at : d.toLocaleDateString('ru-RU', {day: 'numeric', month: 'long'}) + ', ' + d.toLocaleTimeString('ru-RU', {hour: '2-digit', minute: '2-digit'});
  }
  function one(f) {      // короткий текст: подсказка к слову
    var id = 'scr-f-' + f.key.replace(/\W/g, '-');
    return '<div class="scr-f">' + headRow(f.label, f.key, id) + fresh(f) + '<textarea class="scr-one" id="' + id + '" rows="2" maxlength="1450" data-f="' + esc(f.key) + '"></textarea></div>';
  }
  /* поля своего раздела и хоумрула: по порядку, подпись над каждым */
  function ownField(f) {
    var id = 'scr-f-' + f.key, lab = '<label class="brf-lab" for="' + id + '">' + esc(f.label) + '</label>', at = ' id="' + id + '" data-f="' + esc(f.key) + '"';
    if (f.type === 'line') return '<div class="scr-f scr-own-f">' + lab + '<input type="text" maxlength="' + f.max + '"' + at + '></div>';
    if (f.type === 'note') return '<div class="scr-f">' + lab + '<textarea class="scr-one" rows="3" maxlength="' + f.max + '"' + at + '></textarea></div>';
    if (f.type === 'select') return '<div class="scr-f scr-own-f">' + lab + '<select' + at + '>' + f.opts.map(function (o) { return '<option value="' + esc(o[0]) + '">' + esc(o[1]) + '</option>'; }).join('') + '</select></div>';
    if (f.type === 'icons') return '<div class="scr-f" role="radiogroup" aria-label="' + esc(f.label) + '"><span class="brf-lab">' + esc(f.label) + '</span><div class="scr-icons" data-f="' + esc(f.key) + '">' + f.opts.map(function (o) {
      return '<label data-tip="' + esc(o[1]) + '"><input type="radio" name="scr-icon" value="' + esc(o[0]) + '" aria-label="' + esc(o[1]) + '">' + ic(o[0]) + '</label>'; }).join('') + '</div></div>';
    if (f.type === 'check') return '<label class="check scr-all scr-only"><input type="checkbox"' + at + '> <span>' + esc(f.label) + '<small class="muted">Игроки не увидят ни здесь, ни на телевизоре.</small></span></label>';
    return '<div class="scr-f">' + headRow(f.label, f.key) + tools() + '<div class="scr-blocks" data-f="' + esc(f.key) + '"></div></div>';
  }
  function fill() {
    cur.fields.forEach(function (f) {
      var b = box(f.key);
      if (f.type === 'text') put(b, f.value, f.label); else if (cur.own !== undefined) set(f, f.value); else if (b.matches('textarea')) b.value = f.value; else put(b, f.value, f.label);
      f.start = value(f);
      f.norm = b.matches('textarea') ? f.site.replace(/\s+/g, ' ').trim() : f.type === 'text' ? norm(f.site) : f.site;
    });
  }
  function render() {
    if (cur.own !== undefined) { dlg.querySelector('.scr-fields').innerHTML = cur.fields.map(ownField).join(''); fill(); return; }
    var main = cur.fields.filter(function (f) { return f.type === 'text'; }), rows = cur.fields.filter(function (f) { return f.type === 'row'; }), hints = cur.fields.filter(function (f) { return f.type === 'hint'; });
    var html = tools() + main.map(function (f) {
      return '<div class="scr-f">' + headRow(f.label, f.key) + fresh(f) + '<div class="scr-blocks" data-f="' + esc(f.key) + '"></div></div>';
    }).join('');
    if (rows.length) html += '<div class="scr-f"><div class="brf-f"><span class="brf-lab">Таблица</span></div><div class="scr-fixed">' + rows.map(function (f) {
      return '<div class="scr-fixed-row"><b>' + esc(f.label) + '</b><textarea class="scr-one" rows="1" maxlength="1450" data-f="' + esc(f.key) + '" aria-label="' + esc(f.label) + '"></textarea>'
        + '<button type="button" class="icon-btn" data-reset="' + esc(f.key) + '" aria-label="Сбросить: ' + esc(f.label) + '" data-tip="Вернуть текст сайта">' + ic('u-undo') + '</button></div>';
    }).join('') + '</div></div>';
    if (hints.length) html += '<details class="scr-hints"' + (hints.length < 3 ? ' open' : '') + '><summary>' + (hints.length === 1 ? 'Подсказка к слову' : 'Подсказки к словам (' + hints.length + ')') + '</summary>' + hints.map(one).join('') + '</details>';
    dlg.querySelector('.scr-fields').innerHTML = html;
    fill();
  }
  function norm(text) { var t = document.createElement('div'); put(t, text, ''); return read(t); }
  function fit() { dlg.querySelectorAll('textarea').forEach(grow); }

  function open(btn) {
    var d = btn.dataset, rec = btn.closest('[data-scr-camp]'), camp = rec ? rec.dataset.scrCamp : '';
    var what = d.scrEdit ? {key: d.scrEdit} : d.scrOwnId ? {id: d.scrOwnId} : {kind: d.scrOwn, sec: d.sec || ''}, base = d.scrEdit ? URL_ : me.dataset.own;
    if (camp) what.c = camp;
    ask(base + '?' + new URLSearchParams(what)).then(function (j) {
      if (!dlg) build();
      opener = btn; cur = j; cur.c = camp; cur.url = base; cur.what = what;
      dlg.querySelector('[data-scr-del]').hidden = !j.own;
      dlg.querySelector('h2').textContent = j.title;
      dlg.querySelector('.brf-where').textContent = j.where;
      dlg.querySelector('.scr-late').hidden = true;
      var mine = j.fields.filter(function (f) { return f.scope; }), a = dlg.querySelector('[data-scr-all]');
      a.closest('.scr-all').hidden = !j.camp;
      a.checked = cur.all = !!mine.length && mine.every(function (f) { return f.scope === 'all'; }) || !!j.all;
      if (!j.camp) cur.all = true;
      dlg.querySelector('[data-scr-all]').closest('.scr-all').querySelector('small').textContent = j.camp ? 'Без галочки — только «' + j.camp.name + '».' + (j.own === undefined ? ' Кампании со своим текстом его сохранят.' : '') : '';
      dlg.querySelector('.brf-note').textContent = 'Изменится везде: на ширме, в справочнике у игроков, на телевизоре и в печати.';
      if (j.own !== undefined) dlg.querySelector('.brf-note').textContent = '';
      if (/^traps\/|^xp\/diff/.test(j.key)) dlg.querySelector('.brf-note').textContent = 'Изменится на ширме и в печати.';
      render(); state();
      dlg.showModal(); fit(); dlg.scrollTop = 0;
      var first = dlg.querySelector('.scr-own-f input, .scr-text, .scr-one, .scr-cell textarea');
      if (first) { first.focus({preventScroll: true}); focused = first; }
    }).catch(function (e) { if (e && e.error) say('error', e.error); else fail(); });
  }

  function click(e) {
    var t = e.target, b;
    if (t.closest('[data-scr-close]')) return leave();
    if ((b = t.closest('.brf-save'))) return save(b);
    if (t.closest('[data-scr-del]')) return dropOwn(cur.own, cur.kind === 'rule' ? 'Удалить хоумрул?' : 'Удалить раздел «' + cur.title + '»? Вернуть его будет нельзя.', cur.c);
    if ((b = t.closest('[data-reset]'))) { var f = field(b.dataset.reset); set(f, f.site); return; }
    if ((b = t.closest('[data-take]'))) { var g = field(b.dataset.take); set(g, g.site); b.closest('.scr-fresh').remove(); return; }
    if ((b = t.closest('[data-vers]'))) return versions(b);
    if ((b = t.closest('[data-ver]'))) {
      var v = cur.versions[+b.dataset.ver]; set(field(v.key), v.text);
      b.closest('.scr-vers').remove(); say('ok', 'Прежний текст в окне. Осталось сохранить'); return;
    }
    if ((b = t.closest('[data-late]'))) return late(b.dataset.late);
    if (t.closest('[data-scr-nums]')) {      // окно чисел открывается поверх: static/rule-nums.js
      var one_ = cur.inserts.filter(function (i) { return i.num; })[0];
      document.dispatchEvent(new CustomEvent('nums:open', {detail: {num: one_ && one_.num, camp: cur.c}})); return;
    }
    var table = t.closest('.scr-table');
    if (table && t.closest('[data-row-add]')) {
      var cols = [].map.call(table.querySelectorAll('.is-head textarea'), function (x) { return x.value; }), r = el(row([], cols));
      table.querySelector('.scr-rows').appendChild(r); r.querySelector('textarea').focus(); state(); return;
    }
    if (table && t.closest('[data-row-x]')) { t.closest('.scr-row').remove(); widths(table); state(); return; }
    if (table && t.closest('[data-col-add]')) return cols_(table, 1);
    if (table && t.closest('[data-col-x]')) return cols_(table, -1);
    if (table && t.closest('[data-table-x]')) { var box_ = table.parentNode; table.remove(); if (!box_.children.length) box_.appendChild(textEl('', 'Текст')); state(); return; }
    if ((b = t.closest('[data-do]'))) return tool(b.dataset.do);
    if ((b = t.closest('[data-ins]'))) insert('{' + b.dataset.ins + '}');
  }
  function field(key) { return cur.fields.filter(function (f) { return f.key === key; })[0]; }
  function cols_(table, d) {
    var rows = [].map.call(table.querySelectorAll('.scr-row'), function (r) { return [].map.call(r.querySelectorAll('textarea'), function (x) { return x.value; }); });
    rows = rows.map(function (r) { return d > 0 ? r.concat('') : r.slice(0, -1); });
    var next = tableEl(rows); table.replaceWith(next); next.querySelectorAll('textarea').forEach(grow);
    if (d > 0) { var h = next.querySelectorAll('.is-head textarea'); h[h.length - 1].focus(); }
    state();
  }
  function versions(b) {
    var f = b.closest('.scr-f'), was = f.querySelector('.scr-vers');
    b.setAttribute('aria-expanded', was ? 'false' : 'true');
    if (was) { was.remove(); return; }
    f.querySelector('.brf-f').insertAdjacentHTML('afterend', '<ul class="scr-vers">' + cur.versions.map(function (v, i) {
      return v.key === b.dataset.vers ? '<li><button type="button" data-ver="' + i + '"><b>' + esc(when(v.at)) + (v.all ? ', все кампании' : '') + '</b><span>' + esc(plain(v.text).slice(0, 160)) + '</span></button></li>' : ''; }).join('') + '</ul>');
  }
  function insert(text) {
    var a = focused && focused.isConnected ? focused : dlg.querySelector('.scr-text, .scr-one'); if (!a) return;
    a.setRangeText(text, a.selectionStart, a.selectionEnd, 'end'); a.focus(); a.dispatchEvent(new Event('input', {bubbles: true}));
  }
  function tool(what) {
    var a = focused && focused.isConnected ? focused : dlg.querySelector('.scr-text, .scr-cell textarea'), blocks_ = (a && a.closest('.scr-blocks')) || dlg.querySelector('.scr-blocks');
    if (what === 'bold') {
      if (!a) return;
      var s = a.selectionStart, sel = a.value.slice(s, a.selectionEnd);
      insert('**' + (sel || 'текст') + '**'); a.setSelectionRange(s + 2, s + 2 + (sel || 'текст').length);
    } else if (what === 'head') {        // вся строка жирным — подзаголовок
      if (!a || !a.matches('.scr-text')) return;
      var l0 = a.value.lastIndexOf('\n', a.selectionStart - 1) + 1, l1 = (a.value + '\n').indexOf('\n', a.selectionStart), ln = a.value.slice(l0, l1), was = /^\*\*(.+)\*\*$/.exec(ln);
      a.setRangeText(was ? was[1] : '**' + (ln.replace(/\*\*|^- /g, '') || 'Подзаголовок') + '**', l0, l1, 'end'); a.focus(); a.dispatchEvent(new Event('input', {bubbles: true}));
    } else if (what === 'item') {
      if (!a || !a.matches('.scr-text')) return;
      var from = a.value.lastIndexOf('\n', a.selectionStart - 1) + 1, on = a.value.slice(from, from + 2) === '- ', pos = a.selectionStart;
      a.setRangeText(on ? '' : '- ', from, on ? from + 2 : from); a.selectionStart = a.selectionEnd = Math.max(from, pos + (on ? -2 : 2));
      a.focus(); a.dispatchEvent(new Event('input', {bubbles: true}));
    } else if (blocks_) {
      var at = a && a.closest('.scr-blocks > *') && blocks_.contains(a) ? a.closest('.scr-blocks > *') : blocks_.lastElementChild;
      var next = what === 'table' ? tableEl([['Столбец', 'Столбец'], ['', '']]) : textEl('', 'Текст');
      if (what === 'table' && at && at.matches('textarea')) {      // таблица встаёт там, где курсор: дальше — остаток текста
        var rest = at.value.slice(at.selectionStart).replace(/^\n+/, '');
        if (rest && at.selectionStart) { at.value = at.value.slice(0, at.selectionStart).replace(/\n+$/, ''); at.after(textEl(rest, 'Текст')); grow(at); grow(at.nextElementSibling); }
      }
      if (at) at.after(next); else blocks_.appendChild(next);
      next.querySelectorAll('textarea').forEach(grow);
      (next.matches('textarea') ? next : next.querySelector('textarea')).focus(); state();
    }
  }

  function save(b, force) {
    var rows = cur.fields.filter(function (f) { return value(f) !== f.start || f.fresh || all() !== cur.all && f.scope; });
    if (cur.own !== undefined && (dirty() || !cur.own)) rows = cur.fields;       // своё уходит целиком
    if (!rows.length) { dlg.close(); return; }
    b.disabled = true;
    ask(cur.url, Object.assign({}, cur.what, {data: JSON.stringify(rows.map(function (f) { return {key: f.key, text: value(f), rev: f.rev}; })), all: all() ? '1' : '', c: cur.c || '', force: force ? '1' : ''})).then(function (j) {
      dlg.close(); done(j, 'Сохранено');
    }).catch(function (e) {
      if (e && e.late) lateShow(e.late); else if (e && e.error) say('error', e.error); else fail();
    }).then(function () { b.disabled = false; });
  }
  /* пока окно было открыто, текст сохранили в другом месте */
  function lateShow(rows) {
    var l = dlg.querySelector('.scr-late');
    cur.late = rows;
    l.innerHTML = '<p><b>Пока вы правили, текст сохранили в другом окне.</b> Сейчас там:</p>' + rows.filter(function (r) { return cur.own === undefined || r.key === 'text' || r.key === 'title'; }).map(function (r) { return '<p class="scr-fresh-t">' + esc(plain(r.value)) + '</p>'; }).join('')
      + '<div class="scr-late-acts"><button type="button" class="btn btn-small" data-late="mine">Оставить мой</button><button type="button" class="btn btn-small btn-ghost" data-late="new">Взять тот</button></div>';
    l.hidden = false; dlg.scrollTo({top: 0});
  }
  function late(what) {
    cur.late.forEach(function (r) { var f = field(r.key); f.rev = r.rev; f.scope = r.scope; if (what === 'new') { set(f, r.value); f.start = value(f); } });
    dlg.querySelector('.scr-late').hidden = true;
    if (what === 'mine') save(dlg.querySelector('.brf-save'));
  }
  function dropOwn(id, question, camp) {
    sure(question, 'Удалить').then(function (ok) {
      if (ok) ask(me.dataset.own + '/drop', {id: id, c: camp || ''}).then(function (j) { if (dlg && dlg.open) dlg.close(); done(j, 'Удалено'); }).catch(fail);
    });
  }
  function done(j, text, was) {      // was — селектор кнопки, на которую вернуть выделение (окно чисел)
    if (j.kind === 'sec' && document.querySelector('[data-ref-list]')) { location.href = j.url; return; }      // справочник: другой список слева
    say('ok', text);
    document.dispatchEvent(new CustomEvent('screen:saved', {detail: j}));
    document.querySelectorAll('.scr-changed-link').forEach(function (a) {
      var n = a.querySelector('.count'); if (!n && j.changed) { n = document.createElement('span'); n.className = 'count'; a.append(' ', n); }
      if (n) { n.textContent = j.changed; n.hidden = !j.changed; }
    });
    document.querySelectorAll('[data-scr-rec]').forEach(function (rec) {        // запись перечитываем на месте, прокрутка остаётся
      if (j.kind === 'sec' && rec.dataset.refRid !== 'changes') return;          // раздел боковая ширма откроет сама
      fetch(rec.dataset.scrRec, {credentials: 'same-origin'}).then(function (r) { if (!r.ok) throw r.status; return r.text(); }).then(function (html) {
        var next = el(html), scroll = rec.closest('.gms-body'), top = scroll ? scroll.scrollTop : window.scrollY; rec.replaceWith(next);
        if (scroll) scroll.scrollTop = top; else window.scrollTo({top: top, behavior: 'instant'});
        document.dispatchEvent(new CustomEvent('gloss:scan', {detail: next}));
        var back = was ? next.querySelector(was) : opener && opener.dataset.scrEdit && next.querySelector('[data-scr-edit="' + opener.dataset.scrEdit + '"]'); if (back) back.focus({preventScroll: true});
      }).catch(function () { location.reload(); });
    });
  }
  window.ScreenEdit = {done: done, ask: ask, sure: sure, say: say, el: el};      // этим же пользуется окно чисел (static/rule-nums.js)
  document.addEventListener('click', function (e) {
    if (!e.target.closest) return;
    var b = e.target.closest('[data-scr-edit], [data-scr-own], [data-scr-own-id]'), o = e.target.closest('[data-scr-own-drop]'), d = e.target.closest('[data-scr-drop]');
    if (b) { e.preventDefault(); open(b); }
    if (o) dropOwn(o.dataset.scrOwnDrop, o.dataset.sure, (o.closest('[data-scr-camp]') || {dataset: {}}).dataset.scrCamp);
    if (d) sure(d.dataset.sure, 'Вернуть').then(function (ok) {
      if (!ok) return;
      var rec = d.closest('[data-scr-camp]');
      ask(me.dataset.drop, {key: d.dataset.scrDrop, cid: d.dataset.cid, c: rec ? rec.dataset.scrCamp : ''}).then(function (j) { done(j, 'Готово'); }).catch(fail);
    });
  });
})();
