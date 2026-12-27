/* Правка записи справочника и своё Мастера (turntables/homebrew.py, templates/ref_edit.html).
   Форма строится из вида записи (#hb-init: v — текущие значения, base — справочные или null у своего). Всё, что
   вводится, сразу пишется в состояние st; перед отправкой оно уходит одним полем data (JSON), сервер проверяет его.
   У изменённого поля справочной записи — кнопка «↺» (data-rev): вернуть справочное значение. Добавление и удаление
   строк перестраивает форму целиком (открытые подрасы и фокус сохраняются). Подсказки полей — static/suggest.js. */
(function () {
  'use strict';
  var el = document.getElementById('hb-init');
  if (!el) return;
  var init = JSON.parse(el.textContent);
  var K = init.kind, O = init.opts, BASE = init.base, NAMES = init.names || {};
  var st = init.v, root = document.getElementById('hb-root'), form = document.getElementById('hb-form');
  var errs = {};
  (init.errors || []).forEach(function (e) { (errs[e[0]] = errs[e[0]] || []).push(e[1]); });
  var byId = {};
  O.catalog.forEach(function (x) { byId[x.id] = x; });
  var poolName = {};
  O.pools.forEach(function (x) { poolName[x.id] = x.name; });
  var KIND_WORD = {language: 'язык', skill: 'навык', tool: 'инструмент', weapon: 'оружие', armor: 'доспехи'};
  var ABS = O.abilities, uid = 0, openSubs = {}, dirty = false;

  // ---------- мелочи ----------
  function h(tag, attrs) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      var v = attrs[k];
      if (v == null || v === false) return;
      if (k === 'class') n.className = v;
      else if (k === 'text') n.textContent = v;
      else if (k.slice(0, 2) === 'on') n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v === true ? '' : v);
    });
    for (var i = 2; i < arguments.length; i++) add(n, arguments[i]);
    return n;
  }
  function add(n, kid) {
    if (kid == null || kid === false) return;
    if (Array.isArray(kid)) kid.forEach(function (k) { add(n, k); });
    else n.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  var ICONS = (function () { var u = document.querySelector('svg use[href*="icons.svg"]'); return u ? u.getAttribute('href').split('#')[0] : '/static/icons.svg'; })();
  function icon(id) {
    var s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    s.setAttribute('class', 'ic'); s.setAttribute('aria-hidden', 'true'); s.setAttribute('focusable', 'false');
    var u = document.createElementNS('http://www.w3.org/2000/svg', 'use');
    u.setAttribute('href', ICONS + '#' + id);
    s.append(u);
    return s;
  }
  var same = function (a, b) { return JSON.stringify(a) === JSON.stringify(b); };
  var clone = function (x) { return JSON.parse(JSON.stringify(x)); };
  var nid = function () { return 'hb-' + (++uid); };
  function changed(f) { return !!BASE && Object.prototype.hasOwnProperty.call(BASE, f) && !same(st[f], BASE[f]); }
  function touch() {
    dirty = true;
    root.querySelectorAll('[data-rev]').forEach(function (b) { b.hidden = !changed(b.dataset.rev); });
    root.querySelectorAll('.hb-live').forEach(function (p) { if (p._live) p.textContent = p._live(); });
    root.querySelectorAll('[data-hb-sync]').forEach(function (n) { if (n._sync) n._sync(); });      // блоки, что зависят от других полей
  }
  // строка-итог «как это будет в листе»: пересчитывается при каждой правке формы
  function live(fn, cls) {
    var p = h('p', {class: 'hb-live' + (cls ? ' ' + cls : ''), 'aria-live': 'polite'});
    p._live = fn; p.textContent = fn();
    return p;
  }

  // ---------- кнопка «↺ как в справочнике» ----------
  function rev(f) {
    if (!BASE || !Object.prototype.hasOwnProperty.call(BASE, f)) return null;
    var b = h('button', {type: 'button', class: 'hb-rev', 'data-rev': f, title: 'Вернуть справочное значение',
      'aria-label': 'Вернуть справочное: ' + (NAMES[f] || f), onclick: function () {
        st[f] = clone(BASE[f]); dirty = true; render(); }}, icon('u-undo'), h('span', {text: 'как в справочнике'}));
    b.hidden = !changed(f);
    return b;
  }
  function errBox(f) {
    return (errs[f] || []).map(function (m) { return h('p', {class: 'field-err', role: 'alert'}, icon('u-warning'), m); });
  }

  // ---------- поля ----------
  // Одно поле — плитка (static/hb-tile.js): подпись, значение и черта под ним; единица из подписи встаёт рядом с числом.
  // field(подпись, элемент, {f: поле для «↺» и ошибок, help, wide, cls})
  function field(label, control, o) {
    o = o || {};
    var id = control.id || (control.querySelector && (control.querySelector('input, textarea, select') || {}).id) || '';
    var t = HBTile.read(label, control), text = t.unit ? [t.name, h('span', {class: 'sr-only', text: ', ' + t.unit})] : t.name;
    var labEl = id ? h('label', {for: id}, text) : h('span', {class: 'hb-lab-t'}, text);
    var box = h('div', {class: 'hb-f' + t.cls + (o.wide ? ' hb-wide' : '') + (o.cls ? ' ' + o.cls : '') + (o.f && errs[o.f] ? ' is-bad' : ''),
      id: o.f ? 'hb-f-' + o.f : null},
      h('div', {class: 'hb-lab'}, labEl, o.f ? rev(o.f) : null, t.sign ? icon(t.sign) : null),
      control,
      t.unit ? h('span', {class: 'hb-unit', 'aria-hidden': 'true', text: t.short}) : null,
      o.help ? h('p', {class: 'f-help', text: o.help}) : null,
      o.f ? errBox(o.f) : null);
    HBTile.bind(box, control);
    return box;
  }
  function inp(obj, key, o) {
    o = o || {};
    // o.zb — 0 показывается пустым полем с подсказкой (o.ph): «как у расы», «нет»
    var n = h('input', {id: nid(), type: o.num ? 'number' : 'text', value: obj[key] == null || (o.zb && !obj[key]) ? '' : obj[key], inputmode: o.num ? 'numeric' : null,
      min: o.min, max: o.max, step: o.step, maxlength: o.max && !o.num ? o.max : (o.num ? null : 200), placeholder: o.ph,
      'aria-invalid': o.f && errs[o.f] ? 'true' : null, 'data-suggest': o.suggest ? 'k' : null, 'data-suggest-list': o.suggest || null,
      'data-suggest-typed': o.suggest && !o.all ? true : null, autocomplete: 'off', class: o.cls,
      oninput: function () {
        var v = n.value;
        if (o.num) v = v === '' ? (o.blank === undefined ? 0 : o.blank) : Number(v);
        obj[key] = v; touch(); if (o.after) o.after(v);
      }});
    if (o.suggest) n.addEventListener('suggest-pick', function (e) { obj[key] = e.detail.v; n.value = e.detail.v; touch(); });
    return n;
  }
  function area(obj, key, rows, o) {
    o = o || {};
    return h('textarea', {id: nid(), rows: rows || 4, maxlength: o.max || 6000, placeholder: o.ph,
      oninput: function (e) { obj[key] = e.target.value; touch(); }}, obj[key] || '');
  }
  function sel(obj, key, options, o) {
    o = o || {};
    var s = h('select', {id: nid(), 'data-ps-fluid': true, onchange: function () {
      var v = s.value; obj[key] = o.num ? Number(v) : v; touch(); if (o.after) o.after(v); }});
    var put = function (to, op) {
      var v = Array.isArray(op) ? op[0] : op, t = Array.isArray(op) ? op[1] : op;
      to.append(h('option', {value: v, selected: String(obj[key]) === String(v)}, t));
    };
    options.forEach(function (op) {
      if (!op || !op.opts) { put(s, op); return; }
      var g = h('optgroup', {label: op.group});       // {group, opts} — раздел списка
      op.opts.forEach(function (x) { put(g, x); });
      s.append(g);
    });
    return s;
  }
  function seg(obj, key, options, o) {
    o = o || {};
    var g = h('div', {class: 'seg hb-seg', role: 'group', 'aria-label': o.label || null});
    options.forEach(function (op) {
      g.append(h('button', {type: 'button', 'aria-pressed': String(same(obj[key], op[0])), onclick: function () {
        obj[key] = op[0]; touch();
        if (o.rerender) render();
        else g.querySelectorAll('button').forEach(function (b, i) { b.setAttribute('aria-pressed', String(same(obj[key], options[i][0]))); });
      }}, op[1]));
    });
    return g;
  }
  function check(obj, key, label) {
    var id = nid();
    return h('label', {class: 'check hb-check', for: id},
      h('input', {type: 'checkbox', id: id, checked: !!obj[key], onchange: function (e) { obj[key] = e.target.checked; touch(); }}),
      h('span', {text: label}));
  }
  // чипы-флажки: obj[key] — список значений
  function chips(obj, key, options, o) {
    o = o || {};
    obj[key] = obj[key] || [];
    return h('div', {class: 'chips hb-chips', role: 'group', 'aria-label': o.label || null}, options.map(function (op) {
      var v = Array.isArray(op) ? op[0] : op, t = Array.isArray(op) ? op[1] : op;
      var on = obj[key].indexOf(v) >= 0;
      return h('label', {class: 'chip' + (on ? ' on' : '')},
        h('input', {type: 'checkbox', value: v, checked: on, onchange: function (e) {
          var list = obj[key].filter(function (x) { return x !== v; });
          if (e.target.checked) list.push(v);
          var order = options.map(function (x) { return Array.isArray(x) ? x[0] : x; });
          obj[key] = list.sort(function (a, b) { return order.indexOf(a) - order.indexOf(b); });
          e.target.parentNode.classList.toggle('on', e.target.checked); touch(); }}), t);
    }));
  }

  // владения: список id каталога (и наборов «любой язык», если groups)
  var tokenLists = {};
  function tokenList(kinds, groups) {
    var id = 'hb-tok-' + kinds.join('-') + (groups ? '-g' : '');
    if (!tokenLists[id]) {
      tokenLists[id] = true;
      window.SUGGEST_LISTS = window.SUGGEST_LISTS || {};
      window.SUGGEST_LISTS[id] = function () {
        var list = [];
        if (groups) O.pools.forEach(function (p) { list.push({v: p.name, h: 'любой из набора', id: p.id}); });
        O.catalog.forEach(function (x) {
          if (kinds.indexOf(x.kind) >= 0) list.push({v: x.name, h: KIND_WORD[x.kind] + (x.group ? ' · ' + x.group : ''), id: x.id});
        });
        return {k: list};
      };
    }
    return id;
  }
  // метка добавляется щелчком по подсказке; вписанное целиком название — ещё и Enter-ом или уходом из поля
  function tokInput(label, listId, ph, find, put) {
    var input = h('input', {id: nid(), type: 'text', class: 'hb-tok-in', autocomplete: 'off', placeholder: ph || 'Начните вводить название…',
      'data-suggest': 'k', 'data-suggest-list': listId, 'data-suggest-max': '12', 'data-suggest-keep': true, 'aria-label': label});
    input.addEventListener('suggest-pick', function (e) {
      setTimeout(function () { input.value = ''; }, 0);
      if (e.detail) put(e.detail.id || e.detail.v);
    });
    var typed = function () {
      var v = low(input.value), id = v && find(v);
      if (id) { input.value = ''; put(id); }
      return !!v;
    };
    input.addEventListener('change', typed);
    input.addEventListener('keydown', function (e) { if (e.key === 'Enter' && !e.defaultPrevented && typed()) e.preventDefault(); });
    return input;
  }
  var low = function (s) { return String(s).trim().toLowerCase().replace(/ё/g, 'е'); };
  function tokName(id) { return poolName[id] ? poolName[id] : byId[id] ? byId[id].name : id; }
  function tokens(obj, key, kinds, o) {
    o = o || {};
    obj[key] = obj[key] || [];
    var box = h('div', {class: 'hb-tokens'});
    var list = h('div', {class: 'hb-tok-list', role: 'list'});
    function draw() {
      list.replaceChildren();
      obj[key].forEach(function (id) {
        var kind = poolName[id] ? 'pool' : (byId[id] || {}).kind || 'other';
        list.append(h('span', {class: 'chip hb-tok hb-tok-' + kind, role: 'listitem'},
          h('span', {text: tokName(id)}),
          h('button', {type: 'button', class: 'chip-x', 'aria-label': 'Убрать «' + tokName(id) + '»', onclick: function () {
            obj[key] = obj[key].filter(function (x) { return x !== id; }); draw(); touch(); }}, '×')));
      });
      list.hidden = !obj[key].length;
    }
    var input = tokInput(o.label || 'Добавить', tokenList(kinds, o.groups), o.ph, function (v) {
      var x = (o.groups ? O.pools : []).concat(O.catalog.filter(function (y) { return kinds.indexOf(y.kind) >= 0; }))
        .filter(function (y) { return low(y.name) === v; })[0];
      return x && x.id;
    }, function (id) {
      if (!(byId[id] || poolName[id]) || obj[key].indexOf(id) >= 0) return;
      obj[key].push(id); draw(); touch();
    });
    draw();
    box.append(list, input);
    return box;
  }

  // строки: arr — список в состоянии; make() — новая строка
  function rows(arr, draw, make, addText, o) {
    o = o || {};
    var box = h('div', {class: 'hb-rows'});
    arr.forEach(function (it, i) {
      box.append(h('div', {class: 'hb-row' + (o.cls ? ' ' + o.cls : '')},
        h('div', {class: 'hb-row-body'}, draw(it, i)),
        h('button', {type: 'button', class: 'icon-btn hb-row-x', 'aria-label': (o.removeText || 'Убрать строку') + ' ' + (i + 1),
          title: o.removeText || 'Убрать', onclick: function () { arr.splice(i, 1); dirty = true; render(); }}, icon('u-trash'))));
    });
    box.append(h('button', {type: 'button', class: 'btn btn-ghost btn-small hb-add', onclick: function () {
      arr.push(make()); dirty = true; render('[data-last-row]'); }}, icon('u-plus'), addText));
    var last = box.querySelectorAll('.hb-row');
    if (last.length) last[last.length - 1].setAttribute('data-last-row', '');
    return box;
  }

  function card(title, body, o) {
    o = o || {};
    return h('section', {class: 'card hb-card', id: o.f ? 'hb-f-' + o.f : null, 'aria-labelledby': o.id || null},
      h('div', {class: 'hb-card-head'}, h('h2', {class: 'card-title', id: o.id || null, text: title}),
        (o.revs || (o.f ? [o.f] : [])).map(rev)),
      o.lead ? h('p', {class: 'hb-card-lead', text: o.lead}) : null,
      body, (o.revs || (o.f ? [o.f] : [])).map(errBox));
  }
  var grid = function () { return h.apply(null, ['div', {class: 'hb-grid'}].concat([].slice.call(arguments))); };

  // ---------- общие блоки ----------
  function asiBox(obj, lo) {
    obj.asi = obj.asi || {};
    return h('div', {class: 'hb-abils'}, ABS.map(function (a) {
      var n = inp(obj.asi, a.id, {num: true, min: lo === undefined ? -4 : lo, max: 4, step: 1, blank: 0, cls: 'hb-num',
        after: function (v) { if (!v) delete obj.asi[a.id]; }});
      if (!obj.asi[a.id]) n.value = '';
      n.placeholder = '—';
      return h('div', {class: 'hb-abil'}, h('label', {for: n.id, title: a.name, text: a.short}), n);
    }));
  }
  function traitsBox(obj, key) {
    key = key || 'traits';
    obj[key] = obj[key] || [];
    return rows(obj[key], function (t) {
      return [field('Название', inp(t, 'name', {max: 120, ph: 'Например: Стайная тактика'})),
              field('Текст', area(t, 'text', 3, {max: 5000}), {wide: true})];
    }, function () { return {name: '', text: ''}; }, 'Особенность', {removeText: 'Убрать особенность'});
  }
  function resBox(obj) {
    obj.res = obj.res || [];
    var maxOpts = [];
    for (var i = 1; i <= 10; i++) maxOpts.push([String(i), String(i)]);
    O.resMax.forEach(function (m) { maxOpts.push(m); });
    return rows(obj.res, function (r) {
      var mx = {v: String(r.max)};
      return [h('div', {class: 'hb-grid hb-grid-res'},
        field('Название', inp(r, 'name', {max: 100, ph: 'Например: Оружие дыхания'}), {cls: 'hb-span2'}),
        field('Сколько раз', sel(mx, 'v', maxOpts, {after: function (v) { r.max = /^\d+$/.test(v) ? Number(v) : v; }})),
        field('Восстанавливается', sel(r, 'reset', O.resets)),
        field('С уровня', inp(r, 'lvl', {num: true, min: 1, max: 20, blank: 1, cls: 'hb-num'})))];
    }, function () { return {key: '', name: '', max: 1, reset: 'long', lvl: 1}; }, 'Ресурс', {removeText: 'Убрать ресурс'});
  }
  var spellsList = function () {
    if (!window.SUGGEST_LISTS || !window.SUGGEST_LISTS['hb-spells']) {
      window.SUGGEST_LISTS = window.SUGGEST_LISTS || {};
      window.SUGGEST_LISTS['hb-spells'] = function () { return {k: O.spells}; };
    }
    return 'hb-spells';
  };
  function innateBox(obj) {
    obj.innate = obj.innate || [];
    return rows(obj.innate, function (r) {
      return [h('div', {class: 'hb-grid hb-grid-innate'},
        field('С уровня', inp(r, 'lvl', {num: true, min: 1, max: 20, blank: 1, cls: 'hb-num'})),
        field('Заклинание', inp(r, 'spell', {max: 120, suggest: spellsList(), ph: 'Начните вводить название'}), {cls: 'hb-span3'}))];
    }, function () { return {lvl: 1, spell: ''}; }, 'Заклинание', {removeText: 'Убрать заклинание'});
  }
  function resistBox(obj) { return chips(obj, 'resist', O.damage, {label: 'Сопротивление урону'}); }
  // ресурсы: умения «N раз до отдыха» — у героя станут счётчиком в листе и в «Отряде»
  function resHead(f) {
    return [h('div', {class: 'hb-sub-h'}, 'Ресурсы: сколько раз до отдыха', f ? rev(f) : null),
      h('p', {class: 'hb-sub-lead', text: 'Умение, которым пользуются ограниченно, — например «Оружие дыхания» раз за короткий отдых. '
        + 'У героя появится счётчик в листе и в «Отряде»: тратится в окне «Действие», возвращается на отдыхе.'})];
  }
  function grantsBox(obj) {
    obj.grants = obj.grants || {fixed: [], choices: []};
    var g = obj.grants;
    return [
      field('Сразу', tokens(g, 'fixed', ['language', 'skill', 'tool', 'weapon', 'armor'], {label: 'Добавить владение или язык'}),
        {wide: true, help: 'Языки, навыки, инструменты, оружие и доспехи, которые герой получает без выбора.'}),
      h('div', {class: 'hb-sub-h', text: 'На выбор'}),
      h('p', {class: 'hb-sub-lead', text: 'Это герой выбирает сам, в своём листе. Один блок — один выбор: сколько штук и из каких вариантов. '
        + 'Вариантов в блоке может быть сколько угодно. Нужен отдельный выбор (например, язык и ещё инструмент) — добавьте второй блок.'}),
      rows(g.choices, function (c) {
        return [h('div', {class: 'hb-grid hb-grid-choice'},
          field('Сколько выбрать', inp(c, 'n', {num: true, min: 1, max: 10, blank: 1, cls: 'hb-num'})),
          field('Подпись в листе', inp(c, 'label', {max: 100, ph: 'Например: Дополнительный язык'}), {cls: 'hb-span3'})),
          field('Варианты', tokens(c, 'pool', ['language', 'skill', 'tool', 'weapon', 'armor'], {groups: true,
            ph: '«любой язык» или название', label: 'Добавить вариант'}), {wide: true,
            help: 'Целая группа («любой язык», «любой музыкальный инструмент») или несколько названий.'}),
          live(function () { return choiceLine(c); }, 'hb-choice-sum'),
          check(c, 'optional', 'Можно не выбирать (выбор не считается недоделанным)')];
      }, function () { return {key: '', n: 1, pool: [], label: '', optional: false}; }, g.choices.length ? 'Ещё выбор' : 'Добавить выбор',
        {removeText: 'Убрать выбор', cls: 'hb-row-choice'})];
  }
  function choiceLine(c) {
    var names = (c.pool || []).map(tokName);
    if (!names.length) return 'Добавьте варианты — иначе герою не из чего выбирать.';
    return 'В листе: «' + (c.label || 'На выбор') + '» — выбрать ' + (Number(c.n) || 1) + ' из: ' + names.join(', ')
      + (c.optional ? '. Можно не выбирать.' : '.');
  }

  // ---------- виды записей ----------
  var BUILD = {};
  BUILD.language = function () {
    return [card('Язык', [grid(
      field('Название', inp(st, 'name', {max: 100, f: 'name'}), {f: 'name', cls: 'hb-span2'}),
      field('Вид', sel(st, 'group', O.langGroups), {f: 'group', cls: 'hb-span2'}),
      field('Кто говорит', inp(st, 'who', {max: 200, ph: 'пусто — расы, которые знают язык'}), {f: 'who', cls: 'hb-span2'}),
      field('Письменность', inp(st, 'script', {max: 75, ph: 'например, эльфийская'}), {f: 'script', cls: 'hb-span2'})),
      field('Описание', area(st, 'desc', 5, {max: 3600, ph: 'Где на нём говорят, на что похож'}), {f: 'desc', wide: true})])];
  };
  // ---------- магический предмет (turntables/magic_items.py, заготовки — magic_templates.py) ----------
  var baseName = {};
  (O.magicBases || []).forEach(function (g) { g.opts.forEach(function (o) { baseName[o[0]] = o[1]; }); });
  function baseIs(what) {
    var g = (O.magicBases || []).filter(function (x) { return x.opts.some(function (o) { return o[0] === st.base; }); })[0];
    if (!st.base || !g) return false;
    var armor = /-armor$/.test(st.base) && g.group === 'Группой' || g.group === 'Доспехи и щиты';
    return what === 'armor' ? armor : what === 'ammo' ? g.group === 'Боеприпасы' || st.base === 'any-ammo' : !armor;
  }
  // заготовка «+1, +2, +3»: название и редкость складываются сами, пока их не поменяли
  var AUTO_RAR = {weapon: ['', 'необычный', 'редкий', 'очень редкий'], armor: ['', 'редкий', 'очень редкий', 'легендарный']};
  var auto = {on: init.auto && init.isNew, name: null, rarity: null};
  function autoFill() {
    if (!auto.on) return;
    var n = Number(st.magic_bonus) || 0, group = (O.magicBases || []).some(function (g) { return g.group === 'Группой' && g.opts.some(function (o) { return o[0] === st.base; }); });
    var name = n && st.base && !group ? baseName[st.base] + ' +' + n : '';
    var rar = AUTO_RAR[st.mtype === 'armor' && st.base !== 'shield' ? 'armor' : 'weapon'][n] || st.rarity;
    if (auto.name === null ? !st.name : st.name === auto.name) st.name = auto.name = name;
    if (auto.rarity === null || st.rarity === auto.rarity) st.rarity = auto.rarity = rar;
  }
  function magicLine() {
    var out = [], n = Number(st.magic_bonus) || 0, arm = baseIs('armor');
    if (n && st.base) out.push('+' + n + (arm ? ' к КД' : ' к атаке и урону'));
    if (st.extra_damage && st.base && !arm) out.push('ещё ' + st.extra_damage + ' при попадании');
    if (Number(st.ac_bonus)) out.push('+' + st.ac_bonus + ' к КД');
    if (Number(st.save_bonus)) out.push('+' + st.save_bonus + ' к спасброскам');
    var sa = Number(st.spell_atk) || 0, sd = Number(st.spell_dc) || 0;
    if (sa && sa === sd) out.push('+' + sa + ' к атаке заклинаниями и Сл');
    else { if (sa) out.push('+' + sa + ' к атаке заклинаниями'); if (sd) out.push('+' + sd + ' к Сл заклинаний'); }
    ABS.forEach(function (a) { if (st.abil[a.id]) out.push(a.name + ' ' + st.abil[a.id]); });
    if (Number(st.charges)) out.push('заряды: ' + st.charges);
    return out.length ? 'В листе героя: ' + out.join(', ') + (st.attune ? '; действует, пока герой настроен' : '') + '.'
      : 'Чисел нет: герой увидит название, строку эффекта и описание.';
  }
  function abilBox() {
    return h('div', {class: 'hb-abils'}, ABS.map(function (a) {
      var id = nid();
      return h('div', {class: 'hb-abil'}, h('label', {for: id, text: a.short}),
        h('input', {id: id, value: st.abil[a.id] || '', placeholder: '—', maxlength: 3, autocomplete: 'off', 'aria-label': a.name, oninput: function (e) {
          var v = e.target.value.trim();
          if (v) st.abil[a.id] = /^\d+$/.test(v) ? Number(v) : v; else delete st.abil[a.id];
          touch(); }}));
    }));
  }
  function buildMagic() {
    st.abil = st.abil || {};
    autoFill();
    var weap = st.mtype === 'weapon', arm = st.mtype === 'armor', based = weap || arm || st.mtype === 'staff' || !!st.base;
    var again = function () { autoFill(); render(); };
    var allBases = O.magicBases || [], pick = allBases;
    if (arm) pick = allBases.map(function (g) { return {group: g.group, opts: g.opts.filter(function (o) { return g.group === 'Доспехи и щиты' || /-armor$/.test(o[0]) && g.group === 'Группой'; })}; });
    if (weap) pick = allBases.map(function (g) { return {group: g.group, opts: g.opts.filter(function (o) { return g.group !== 'Доспехи и щиты' && !(g.group === 'Группой' && /-armor$/.test(o[0])); })}; });
    pick = pick.filter(function (g) { return g.opts.length; });
    var noBase = (weap || arm) && !st.base;       // мушкет из книги: такого оружия в справочнике нет
    var top = card('Предмет', [grid(
      field('Название', inp(st, 'name', {max: 100, f: 'name'}), {f: 'name', cls: 'hb-span2'}),
      field('Английское название', inp(st, 'en', {max: 100}), {f: 'en', cls: 'hb-span2'}),
      field('Тип', sel(st, 'mtype', O.mtypes, {after: function (v) { if (v !== 'weapon' && v !== 'armor' && v !== 'staff' || v === 'armor' !== baseIs('armor')) st.base = v === 'weapon' ? 'longsword' : v === 'armor' ? 'chain-mail' : v === 'staff' ? 'quarterstaff' : ''; again(); }}), {f: 'mtype'}),
      field('Редкость', sel(st, 'rarity', O.magicRarity), {f: 'rarity'}),
      based ? field('На чём сделан', sel(st, 'base', (weap || arm ? noBase ? [['', 'Как в книге']] : [] : [['', 'Ни на чём']]).concat(pick), {after: again}), {f: 'base',
        help: 'Урон, КД и свойства берутся у этой вещи.'}) : null,
      field('Вес, фунтов', inp(st, 'weight', {num: true, min: 0, step: 'any', blank: null, cls: 'hb-num', ph: based ? 'как у основы' : ''}), {f: 'weight'})),
      field('Описание', area(st, 'desc', 5, {max: 5000}), {f: 'desc', wide: true, help: 'Полностью видно в справочнике; до 1000 знаков попадает и в инвентарь.'})]);

    var nums = [], bw = st.base && baseIs('weapon'), ba = st.base && baseIs('armor');
    if (st.base) nums.push(grid(
      field('Магическое +', inp(st, 'magic_bonus', {num: true, min: 0, max: 3, cls: 'hb-num', ph: 'нет', zb: true, after: function () {
        if (!auto.on) return;
        autoFill();
        var n = document.querySelector('#hb-f-name input'), r = document.querySelector('#hb-f-rarity select');
        if (n) n.value = st.name;
        if (r && r.value !== st.rarity) { r.value = st.rarity; r.dispatchEvent(new Event('change', {bubbles: true})); }
      }}), {f: 'magic_bonus', help: ba ? 'К КД.' : 'К атаке и урону.'}),
      bw && !baseIs('ammo') ? field('Ещё урон при попадании', inp(st, 'extra_damage', {max: 50, ph: '1к6 огонь'}), {f: 'extra_damage', cls: 'hb-span2'}) : null,
      bw && !baseIs('ammo') ? field('Вид урона', sel(st, 'dtype', [['', 'Как у оружия']].concat(O.damage)), {f: 'dtype'}) : null));
    if (ba) nums.push(h('div', {class: 'hb-checks'}, h('div', {class: 'hb-checkrow'}, check(st, 'quiet', 'Без помехи к Скрытности и требования Силы'), rev('quiet'))));
    var when = field('Когда действует + к КД', sel(st, 'ac_condition', O.acWhen), {f: 'ac_condition', cls: 'hb-span2'});
    var whenOn = function () { when.hidden = !(Number(st.ac_bonus) > 0); };
    nums.push(grid(
      field('+ к КД', inp(st, 'ac_bonus', {num: true, min: 0, max: 5, cls: 'hb-num', ph: 'нет', zb: true, after: whenOn}), {f: 'ac_bonus'}),
      field('+ к спасброскам', inp(st, 'save_bonus', {num: true, min: 0, max: 5, cls: 'hb-num', ph: 'нет', zb: true}), {f: 'save_bonus'}),
      field('+ к атаке заклинаниями', inp(st, 'spell_atk', {num: true, min: 0, max: 3, cls: 'hb-num', ph: 'нет', zb: true}), {f: 'spell_atk'}),
      field('+ к Сл заклинаний', inp(st, 'spell_dc', {num: true, min: 0, max: 3, cls: 'hb-num', ph: 'нет', zb: true}), {f: 'spell_dc'}), when));
    whenOn();
    nums.push(field('Характеристики', abilBox(), {f: 'abil', wide: true, help: '19 — станет 19, если своя ниже. +2 — прибавка, но не выше 20.'}));
    var by = field('Кто может настроиться', inp(st, 'attune_by', {max: 100, ph: 'любой; например: жрецом'}), {f: 'attune_by', wide: true});
    by.hidden = !st.attune;
    var att = check(st, 'attune', 'Нужна настройка: числа действуют, только пока герой настроен');
    att.querySelector('input').addEventListener('change', function () { by.hidden = !st.attune; });
    nums.push(h('div', {class: 'hb-checks'}, h('div', {class: 'hb-checkrow'}, check(st, 'cursed', 'Проклятый: при выдаче герою отметка уже будет стоять'), rev('cursed')),
      h('div', {class: 'hb-checkrow'}, att, rev('attune'))), by);

    var u = st.use || '', dice = u === 'heal' || u === 'damage' || u === 'temp', use = [
      h('p', {class: 'hb-sub-lead', text: 'Строка эффекта видна в инвентаре. Кости лечения и урона окно «Действие» подставит само.'}),
      seg(st, 'use', O.useKinds, {rerender: true, label: 'Что делает при использовании'}), errBox('use')];
    if (dice) use.push(grid(
      field(u === 'heal' ? 'Сколько лечит' : u === 'temp' ? 'Сколько временных хитов' : 'Сколько урона', inp(st, 'use_dice', {max: 20, ph: '1к4+1'}), {f: 'use_dice'}),
      u === 'damage' ? field('Вид урона', sel(st, 'use_dtype', [['', '—']].concat(O.damage)), {f: 'use_dtype'}) : null,
      field('Чем тратится', sel(st, 'action', O.actions), {f: 'action'})), live(useLine, 'hb-choice-sum'));
    else if (u === 'text') use.push(grid(
      field('Что делает — коротко', inp(st, 'effect', {max: 150, ph: 'Например: заклинание «Полёт» на себя'}), {f: 'effect', cls: 'hb-span3'}),
      field('Чем тратится', sel(st, 'action', O.actions), {f: 'action'})));
    var more = [field('На рассвете возвращается', inp(st, 'recharge', {max: 20, ph: 'не возвращаются'}), {f: 'recharge', cls: 'hb-span2'}),
      field('Когда', sel(st, 'recharge_when', O.rechargeWhen), {f: 'recharge_when'})];
    more[0].querySelector('label').textContent = 'Сколько возвращается';
    var risk = h('div', {class: 'hb-checks'}, h('div', {class: 'hb-checkrow'}, check(st, 'charge_risk', 'На последнем заряде может разрушиться (к20, на «1»)'), rev('charge_risk')));
    var shown = function () { more.concat([risk]).forEach(function (x) { x.hidden = !(Number(st.charges) > 0); }); };
    use.push(h('div', {class: 'hb-sub-h', text: 'Заряды'}),
      grid(field('Сколько зарядов', inp(st, 'charges', {num: true, min: 0, max: 50, cls: 'hb-num', ph: 'нет', zb: true, after: shown}), {f: 'charges'}), more), risk);
    shown();
    if (!based && st.mtype !== 'potion' && st.mtype !== 'scroll')
      use.push(h('div', {class: 'hb-checks'}, h('div', {class: 'hb-checkrow'}, check(st, 'single', 'Одноразовый: после использования его станет на один меньше'), rev('single'))));
    return [top, card('Что сайт посчитает сам', nums.concat([live(magicLine, 'hb-choice-sum')])), card('Когда его используют', use)];
  }
  BUILD.item = function () {
    if (st.section === 'magic') return buildMagic();
    var sec = st.section, out = [];
    var main = [grid(
      field('Название', inp(st, 'name', {max: 100, f: 'name'}), {f: 'name', cls: 'hb-span2'}),
      field('Английское название', inp(st, 'en', {max: 100}), {f: 'en', cls: 'hb-span2'}),
      field('Цена', inp(st, 'cost', {max: 50, ph: 'Например: 2 см'}), {f: 'cost'}),
      field('Вес, фунтов', inp(st, 'weight', {num: true, min: 0, step: 'any', blank: null, cls: 'hb-num'}), {f: 'weight'}),
      sec === 'gear' ? field('Вид', sel(st, 'kind', O.gearKinds, {after: function () { if (st.kind === 'tool' && !st.tool_group) st.tool_group = 'artisan'; render(); }}), {f: 'kind', cls: 'hb-span2', help: 'Инструменты сразу появляются во владениях.'}) : null,
      sec === 'gear' && st.kind === 'tool' ? field('Вид инструмента', sel(st, 'tool_group', O.toolGroups), {f: 'tool_group', cls: 'hb-span2',
        help: 'Музыкальный — подходит к выбору «музыкальный инструмент» у барда и предысторий.'}) : null),
      field('Описание', area(st, 'desc', 4, {max: 5000}), {f: 'desc', wide: true,
        help: 'Всё, что сайт не посчитает сам: свет, запах, особые свойства. Его прочтут в справочнике и в инвентаре.'})];
    out.push(card(init.itemSec[sec] || 'Вещь', main));
    if (sec === 'weapons') {
      out.push(card('Урон и свойства', [grid(
        field('Категория', seg(st, 'category', O.weaponCats, {label: 'Категория'}), {f: 'category', cls: 'hb-span2'}),
        field('Дальность', seg(st, 'ranged', [[false, 'Рукопашное'], [true, 'Дальнобойное']], {label: 'Дальность'}), {f: 'ranged', cls: 'hb-span2'}),
        field('Урон', inp(st, 'damage', {max: 20, ph: '1к6'}), {f: 'damage'}),
        field('Вид урона', sel(st, 'dtype', [['', '—']].concat(O.damage)), {f: 'dtype'}),
        field('Двумя руками', inp(st, 'versatile', {max: 20, ph: '1к8'}), {f: 'versatile', help: 'Для универсального оружия.'}),
        field('Дистанция, фт.', inp(st, 'range', {max: 36, ph: '20/60'}), {f: 'range'})),
        field('Свойства', chips(st, 'props', O.props), {f: 'props', wide: true})], {}));
    } else if (sec === 'armor') {
      out.push(card('Защита', [grid(
        field('Категория', sel(st, 'category', O.armorCats), {f: 'category'}),
        field('КД', inp(st, 'ac', {num: true, min: 0, max: 30, cls: 'hb-num'}), {f: 'ac', help: 'У щита — прибавка к КД.'}),
        field('Предел Ловкости', inp(st, 'dex_max', {num: true, min: 0, max: 10, blank: null, cls: 'hb-num', ph: 'нет'}), {f: 'dex_max'}),
        field('Нужна Сила', inp(st, 'str_min', {num: true, min: 0, max: 30, cls: 'hb-num'}), {f: 'str_min'})),
        h('div', {class: 'hb-checks'}, h('div', {class: 'hb-checkrow'}, check(st, 'dex', 'Ловкость прибавляется к КД'), rev('dex')),
          h('div', {class: 'hb-checkrow'}, check(st, 'stealth_dis', 'Помеха к Скрытности'), rev('stealth_dis')))]));
    }
    if (sec === 'gear') {                        // еда (turntables/food_rules.py): 0 очков — вещь не съедобна
      var fd = st.food = st.food || {pts: 0, days: 0, q: 2}, own = [
        field('Срок хранения, дней', inp(fd, 'days', {num: true, min: 0, max: 9999, cls: 'hb-num', ph: 'не портится', zb: true})),
        field('Качество', sel(fd, 'q', O.foodQ, {num: true}))], drink = h('div', {class: 'hb-checks'}, check(fd, 'drink', 'Напиток: в котёл сам не попадает'));
      var eats = function () { own.concat([drink]).forEach(function (x) { x.hidden = !(Number(fd.pts) > 0); }); };
      out.push(card('Еда', [grid(field('Сытость, очков', inp(fd, 'pts', {num: true, min: 0, max: 999, cls: 'hb-num', ph: 'не еда', zb: true, after: eats}), {f: 'food', help: 'Герою нужно 10 в день.'}), own), drink]));
      eats();
    }
    out.push(itemMech(sec));
    return out;
  };
  // «Что вещь делает сама»: только то, что сайт считает (inventory.py, окно «Действие»); остальное — в описании
  function itemMech(sec) {
    var kids = [];
    if (sec === 'gear') {
      var u = st.use || '', dice = u === 'heal' || u === 'damage' || u === 'temp';
      kids.push(h('div', {class: 'hb-sub-h hb-sub-first'}, 'Когда её используют', rev('use')),
        h('p', {class: 'hb-sub-lead', text: 'В окне «Действие» сайт сам выберет вид эффекта и спишет вещь или заряд.'}),
        seg(st, 'use', O.useKinds, {rerender: true, label: 'Что делает при использовании'}), errBox('use'));
      if (dice) {
        kids.push(grid(
          field(u === 'heal' ? 'Сколько лечит' : u === 'temp' ? 'Сколько временных хитов' : 'Сколько урона',
            inp(st, 'use_dice', {max: 20, ph: '1к4+1'}), {f: 'use_dice'}),
          u === 'damage' ? field('Вид урона', sel(st, 'use_dtype', [['', '—']].concat(O.damage)), {f: 'use_dtype'}) : null,
          field('Чем тратится', sel(st, 'action', O.actions), {f: 'action'})), live(useLine, 'hb-choice-sum'));
      } else if (u === 'text') {
        kids.push(grid(
          field('Что делает — коротко', inp(st, 'effect', {max: 200, ph: 'Например: светится 1 час'}), {f: 'effect', cls: 'hb-span3',
            help: 'Строка появится в инвентаре и в окне «Действие», но сайт её не посчитает.'}),
          field('Чем тратится', sel(st, 'action', O.actions), {f: 'action'})));
      }
      if (u) {
        var rf = field('На рассвете возвращается', inp(st, 'recharge', {max: 20, ph: '1к6+1'}), {f: 'recharge'});
        var risk = h('div', {class: 'hb-checks'}, h('div', {class: 'hb-checkrow'},
          check(st, 'charge_risk', 'На последнем заряде может разрушиться (к20, на «1»)')));
        var shown = function () { rf.hidden = risk.hidden = !(Number(st.charges) > 0); };
        kids.push(grid(field('Заряды', inp(st, 'charges', {num: true, min: 0, max: 50, cls: 'hb-num', ph: 'нет', zb: true, after: shown}),
          {f: 'charges', help: 'Без зарядов тратится сама вещь: −1 шт.'}), rf), risk);
        shown();
      }
    }
    kids.push(h('div', {class: 'hb-sub-h' + (sec === 'gear' ? '' : ' hb-sub-first')}, sec === 'gear' ? 'Пока надета' : 'Пока в руках или надет'));
    if (sec === 'gear') {
      kids.push(grid(
        field('+ к КД', inp(st, 'ac_bonus', {num: true, min: 0, max: 5, cls: 'hb-num', ph: 'нет', zb: true}), {f: 'ac_bonus'}),
        field('+ к спасброскам', inp(st, 'save_bonus', {num: true, min: 0, max: 5, cls: 'hb-num', ph: 'нет', zb: true}), {f: 'save_bonus',
          help: 'Ко всем спасброскам.'})));
    } else {
      kids.push(grid(
        field('Магическое +', inp(st, 'magic_bonus', {num: true, min: 0, max: 3, cls: 'hb-num', ph: 'нет', zb: true}), {f: 'magic_bonus',
          help: sec === 'weapons' ? 'К атаке и урону.' : 'К КД.'}),
        sec === 'weapons' ? field('Ещё урон при попадании', inp(st, 'extra_damage', {max: 50, ph: '1к6 огнём'}), {f: 'extra_damage', cls: 'hb-span2'}) : null));
    }
    kids.push(h('div', {class: 'hb-checks'}, h('div', {class: 'hb-checkrow'},
      check(st, 'attune', 'Нужна настройка: прибавки действуют, только пока герой настроен на вещь'), rev('attune'))));
    return card('Что вещь делает сама', kids, {lead: 'Это сайт посчитает сам — в листе, в атаках и в окне «Действие».'});
  }
  function useLine() {
    var u = st.use, d = (st.use_dice || '').replace(/d/gi, 'к').replace(/\s+/g, '');
    if (!d) return 'Впишите кости или число — например 1к4+1.';
    var dt = O.dtIn[st.use_dtype] || ['', false];      // как в turntables/homebrew.use_effect
    var what = u === 'heal' ? d + ' лечения' : u === 'temp' ? d + ' временных хитов'
      : dt[1] ? d + ' ' + dt[0] + ' урона' : (d + ' урона ' + dt[0]).trim();
    var act = (O.actions.filter(function (a) { return a[0] === (st.action || 'action'); })[0] || ['', ''])[1].toLowerCase();
    return 'В инвентаре и в окне «Действие»: ' + what + ', тратится ' + act + '.';
  }
  BUILD.race = function () {
    var ac = st.asi_choice;
    var out = [card('Основное', [grid(
      field('Название', inp(st, 'name', {max: 100}), {f: 'name', cls: 'hb-span2'}),
      field('Размер', inp(st, 'size', {max: 100, suggest: sizeList()}), {f: 'size'}),
      field('Встречается', sel(st, 'rarity', O.rarity), {f: 'rarity'}),
      field('Скорость, фт.', inp(st, 'speed', {num: true, min: 0, max: 120, step: 5, cls: 'hb-num'}), {f: 'speed'}),
      field('Тёмное зрение, фт.', inp(st, 'darkvision', {num: true, min: 0, max: 300, step: 10, cls: 'hb-num', ph: 'нет', zb: true}), {f: 'darkvision'})),
      moveBox(st, 'нет', 'move'),
      field('Описание', area(st, 'desc', 4), {f: 'desc', wide: true}),
      field('Возраст', area(st, 'age', 2, {max: 1800}), {f: 'age', wide: true}),
      field('Языки — текст в листе', area(st, 'languages', 2, {max: 1800}), {f: 'languages', wide: true,
        help: 'Только описание. Какие языки сайт выдаёт герою — в блоке «Владения и языки».'})])];
    out.push(card('Характеристики', [
      field('Прибавки', asiBox(st), {f: 'asi', wide: true}),
      field('Ещё на выбор', seg(ac, 'mode', [['none', 'Нет'], ['same', 'Одинаковые'], ['tasha', '+2 и +1 или три +1']], {rerender: true, label: 'Прибавки на выбор'}),
        {f: 'asi_choice', wide: true}),
      ac.mode === 'same' ? grid(field('Сколько характеристик', inp(ac, 'count', {num: true, min: 1, max: 6, cls: 'hb-num'})),
        field('Прибавка к каждой', seg(ac, 'amount', [[1, '+1'], [2, '+2']], {label: 'Прибавка'}))) : null,
      ac.mode !== 'none' ? field('Кроме', chips(ac, 'exclude', ABS.map(function (a) { return [a.id, a.short]; })), {wide: true,
        help: 'Эти характеристики выбрать нельзя.'}) : null]));
    out.push(card('Владения и языки', grantsBox(st), {f: 'grants', lead: 'Что сайт выдаёт герою этой расы. Своё у героя меняется в его листе.'}));
    out.push(card('Особенности', [traitsBox(st)], {f: 'traits'}));
    out.push(card('Сопротивления и ресурсы', [
      field('Сопротивление урону', resistBox(st), {f: 'resist', wide: true}),
      resHead('res'), resBox(st), errBox('res')]));
    out.push(card('Расовые заклинания', [innateBox(st)], {f: 'innate', lead: 'Заклинания расы по уровню героя: лист покажет их в магии.'}));
    out.push(card('Подрасы', [
      field('Как называются', inp(st, 'subraces_label', {max: 50, ph: 'Подрасы'}), {f: 'subraces_label'}),
      subsBox()], {f: 'subraces'}));
    return out;
  };
  // полёт, плавание, лазание, копание (turntables/race_moves.py): число футов или «как ходьба»; у полёта — доспех и зависание
  function moveBox(obj, ph, f) {
    var mv = obj.move = obj.move || {fly: '', swim: '', climb: '', burrow: '', armor: '', hover: false};
    window.SUGGEST_LISTS = window.SUGGEST_LISTS || {};
    window.SUGGEST_LISTS['hb-moves'] = function () { return {k: ['как ходьба', '15', '20', '25', '30', '40', '50', '60'].map(function (v) { return {v: v}; })}; };
    var more = grid(field('Полёт в доспехе', sel(mv, 'armor', O.fly_armor), {cls: 'hb-span2'}), h('div', {class: 'hb-f'}, check(mv, 'hover', 'Парит')));
    more.classList.add('hb-fly');
    more.hidden = !mv.fly;
    var one = function (k, label) {
      var n = inp(mv, k, {suggest: 'hb-moves', all: true, ph: ph, max: 14, after: k === 'fly' ? function (v) { more.hidden = !v; } : null});
      if (k === 'fly') n.addEventListener('suggest-pick', function () { more.hidden = false; });
      return field(label, n);
    };
    return h('div', {class: 'hb-moves', id: f ? 'hb-f-' + f : null, role: 'group', 'aria-label': 'Другие скорости'},
      grid(one('fly', 'Полёт, фт.'), one('swim', 'Плавание, фт.'), one('climb', 'Лазание, фт.'), one('burrow', 'Копание, фт.')), more, f ? rev(f) : null, f ? errBox(f) : null);
  }
  function sizeList() {
    window.SUGGEST_LISTS = window.SUGGEST_LISTS || {};
    window.SUGGEST_LISTS['hb-sizes'] = window.SUGGEST_LISTS['hb-sizes'] || function () { return {k: O.sizes.map(function (s) { return {v: s}; })}; };
    return 'hb-sizes';
  }
  function subsBox() {
    st.subraces = st.subraces || [];
    var box = h('div', {class: 'hb-subs'});
    st.subraces.forEach(function (s, i) {
      var key = s.id || ('new' + i);
      var d = h('details', {class: 'hb-subrace', open: openSubs[key] || !s.name ? true : null,
        ontoggle: function () { openSubs[key] = d.open; }},
        h('summary', {}, h('b', {text: s.name || 'Новая подраса'}), h('span', {class: 'muted small', text: subLine(s)})),
        h('div', {class: 'hb-subrace-body'},
          grid(field('Название', inp(s, 'name', {max: 100, after: function (v) { d.querySelector('summary b').textContent = v || 'Новая подраса'; }}), {cls: 'hb-span2'}),
            field('Скорость, фт.', inp(s, 'speed', {num: true, min: 0, max: 120, step: 5, cls: 'hb-num', ph: 'как у расы', zb: true})),
            field('Тёмное зрение, фт.', inp(s, 'darkvision', {num: true, min: 0, max: 300, step: 10, cls: 'hb-num', ph: 'как у расы', zb: true}))),
          moveBox(s, 'как у расы'),
          field('Описание', area(s, 'desc', 3), {wide: true}),
          field('Прибавки', asiBox(s), {wide: true}),
          h('div', {class: 'hb-sub-h', text: 'Владения и языки'}), grantsBox(s),
          h('div', {class: 'hb-sub-h', text: 'Особенности'}), traitsBox(s),
          field('Сопротивление урону', resistBox(s), {wide: true}),
          resHead(), resBox(s),
          h('div', {class: 'hb-sub-h', text: 'Заклинания подрасы'}), innateBox(s),
          h('p', {class: 'hb-sub-foot'}, h('button', {type: 'button', class: 'btn btn-small btn-danger-ghost', onclick: function () {
            st.subraces.splice(i, 1); dirty = true; render(); }}, icon('u-trash'), 'Убрать подрасу'))));
      box.append(d);
    });
    box.append(h('button', {type: 'button', class: 'btn btn-ghost btn-small hb-add', onclick: function () {
      st.subraces.push({id: '', name: '', desc: '', asi: {}, speed: 0, darkvision: 0, traits: [], resist: [], res: [], innate: [],
        grants: {fixed: [], choices: []}});
      dirty = true; render('.hb-subrace:last-of-type input'); }}, icon('u-plus'), 'Подраса'));
    return box;
  }
  function subLine(s) {
    var asi = Object.keys(s.asi || {}).map(function (a) { var x = ABS.find(function (y) { return y.id === a; }); return (x ? x.short : a) + ' ' + (s.asi[a] > 0 ? '+' : '') + s.asi[a]; });
    return asi.join(', ');
  }
  // ---------- предыстория (turntables/background_edit.py) ----------
  // метки из готового списка: items — [{v: название, h: подпись, id}]; в состоянии — id или само название
  function pickTokens(obj, key, listId, items, o) {
    var name = {}, list = h('div', {class: 'hb-tok-list', role: 'list'});
    items.forEach(function (x) { name[x.id || x.v] = x.v; });
    window.SUGGEST_LISTS = window.SUGGEST_LISTS || {};
    window.SUGGEST_LISTS[listId] = function () { return {k: items}; };
    function set(v) { obj[key] = v; draw(); touch(); if (o.after) o.after(); }
    function draw() {
      list.replaceChildren.apply(list, obj[key].map(function (id) {
        var t = name[id] || id;
        return h('span', {class: 'chip hb-tok', role: 'listitem'}, h('span', {text: t}),
          h('button', {type: 'button', class: 'chip-x', 'aria-label': 'Убрать «' + t + '»', onclick: function () {
            set(obj[key].filter(function (x) { return x !== id; })); }}, '×'));
      }));
      list.hidden = !obj[key].length;
    }
    var input = tokInput(o.label, listId, '', function (v) {
      var x = items.filter(function (y) { return low(y.v) === v; })[0];
      return x && (x.id || x.v);
    }, function (id) { if (name[id] && obj[key].indexOf(id) < 0) set(obj[key].concat(id)); });
    draw();
    return h('div', {class: 'hb-tokens'}, list, input);
  }
  // варианты на выбор: Дом, фракция, специализация — у каждого своя подпись и свои владения
  function specBox() {
    var s = st.spec, box = h('div', {class: 'hb-subs'});
    s.options.forEach(function (op, i) {
      var key = 'spec-' + (op.id || 'new' + i), sum;
      var line = function () {
        var n = op.grants.fixed.map(tokName).concat(op.grants.choices.map(function (c) { return c.label || 'выбор'; }));
        return op.note || n.join(', ');
      };
      var d = h('details', {class: 'hb-subrace', open: openSubs[key] || !op.name ? true : null, 'data-hb-sync': true, ontoggle: function () { openSubs[key] = d.open; }},
        h('summary', {}, h('b', {text: op.name || 'Новый вариант'}), sum = h('span', {class: 'muted small', text: line()})),
        h('div', {class: 'hb-subrace-body'},
          grid(field('Название', inp(op, 'name', {max: 150, after: function (v) { d.querySelector('summary b').textContent = v || 'Новый вариант'; }}), {cls: 'hb-span2'}),
            field('Подпись под названием', inp(op, 'note', {max: 360, ph: 'Пусто — перечислить владения'}), {cls: 'hb-span2'})),
          h('div', {class: 'hb-sub-h', text: 'Что даёт этот вариант'}), grantsBox(op),
          h('p', {class: 'hb-sub-foot'}, h('button', {type: 'button', class: 'btn btn-small btn-danger-ghost', onclick: function () {
            s.options.splice(i, 1); dirty = true; render(); }}, icon('u-trash'), 'Убрать вариант'))));
      d._sync = function () { sum.textContent = line(); };
      box.append(d);
    });
    box.append(h('button', {type: 'button', class: 'btn btn-ghost btn-small hb-add', onclick: function () {
      s.options.push({id: '', name: '', note: '', grants: {fixed: [], choices: []}});
      dirty = true; render('.hb-subs > .hb-subrace:last-of-type input'); }}, icon('u-plus'), s.options.length ? 'Вариант' : 'Добавить варианты'));
    return [s.options.length ? grid(
      field('Как называется выбор', inp(s, 'label', {max: 75, ph: 'Например: Дом, Фракция, Специализация'}), {cls: 'hb-span3'}),
      field('Сколько выбрать', inp(s, 'count', {num: true, min: 1, max: 20, blank: 1, cls: 'hb-num'}))) : null,
      s.options.length ? h('div', {class: 'hb-checks'}, h('div', {class: 'hb-checkrow'}, check(s, 'required', 'Выбрать обязательно'))) : null, box];
  }
  // черта сверх положенных; у черты со своими выборами их можно сузить («Посвящённый в магию» — только жрец)
  function featBox() {
    var f = st.feats, lim = h('div', {class: 'hb-more'});
    function limits() {
      lim.replaceChildren.apply(lim, [].concat.apply([], f.ids.map(function (id) {
        var x = O.bg.feats.filter(function (y) { return y.id === id; })[0];
        return (x ? x.sets : []).map(function (s) {
          var pick = {v: (f.only[s[0]] || []).slice()}, c = chips(pick, 'v', s[2], {label: s[1]});
          c.addEventListener('change', function () { if (pick.v.length) f.only[s[0]] = pick.v; else delete f.only[s[0]]; touch(); });
          return field(s[1] + ' — только', c, {wide: true, help: 'Ничего не отмечено — герой выбирает любой вариант.'});
        });
      })));
    }
    limits();
    return [field('Черты', pickTokens(f, 'ids', 'hb-feats', O.bg.feats, {label: 'Добавить черту', after: function () {
      Object.keys(f.only).forEach(function (k) {
        if (!O.bg.feats.some(function (x) { return f.ids.indexOf(x.id) >= 0 && x.sets.some(function (s) { return s[0] === k; }); })) delete f.only[k];
      });
      limits(); touch(); }}), {wide: true}), lim,
      live(function () {
        var n = f.ids.map(function (id) { var x = O.bg.feats.filter(function (y) { return y.id === id; })[0]; return x ? x.v : id; });
        return !n.length ? 'Черты предыстория не даёт.' : n.length === 1 ? 'Герой получает черту «' + n[0] + '».' : 'Герой выбирает одну из черт: ' + n.join(', ') + '.';
      }, 'hb-choice-sum')];
  }
  function magicBox() {
    return [rows(st.magic, function (r) {
      return h('div', {class: 'hb-grid hb-grid-magic'},
        field('Заклинание', inp(r, 'spell', {max: 120, suggest: spellsList(), ph: 'Начните вводить название'})),
        field('Как накладывается', sel(r, 'way', O.bg.ways)),
        field('С уровня', inp(r, 'lvl', {num: true, min: 1, max: 20, blank: 1, cls: 'hb-num'})));
    }, function () { return {lvl: 1, spell: '', way: 'long'}; }, 'Заклинание', {removeText: 'Убрать заклинание'}),
      st.magic.length ? grid(field('Характеристика для Сл и атаки', sel(st, 'cast', O.bg.cast), {f: 'cast', cls: 'hb-span2'})) : null];
  }
  // стартовые вещи и монеты нового героя
  function toolChoices() {
    var words = ['tool', 'games', 'music', 'artisan'], list = st.grants.choices, keys = list.map(function (c) { return c.key; });
    return list.filter(function (c) {
      return c.pool.some(function (x) { return words.indexOf(x) >= 0 || (byId[x] || {}).kind === 'tool'; });
    }).map(function (c) {
      for (var n = 1; !c.key; n++) if (keys.indexOf('tools' + (n > 1 ? '-' + n : '')) < 0) keys.push(c.key = 'tools' + (n > 1 ? '-' + n : ''));
      return [c.key, c.label || 'На выбор'];
    });
  }
  function kitBox() {
    var k = st.kit, box = h('div', {'data-hb-sync': true}), sig;
    var things = 'hb-things';
    window.SUGGEST_LISTS = window.SUGGEST_LISTS || {};
    window.SUGGEST_LISTS[things] = function () { return {k: O.bg.things}; };
    function draw() {
      var picks = toolChoices(), used = k.items.some(function (it) { return it.pick; });
      sig = JSON.stringify(picks);
      var list = rows(k.items, function (it) {
        if (it.pick) {
          var have = picks.some(function (p) { return p[0] === it.pick; });
          return field('Инструмент по выбору героя', sel(it, 'pick', have ? picks : [[it.pick, 'Такого выбора уже нет']].concat(picks)));
        }
        return h('div', {class: 'hb-grid hb-grid-kit'},
          field('Вещь', inp(it, 'name', {max: 150, suggest: things, ph: 'Из справочника или своё название', after: function () { it.id = ''; }})),
          field('Сколько', inp(it, 'qty', {num: true, min: 1, max: 999, blank: 1, cls: 'hb-num'})),
          field('Пояснение', inp(it, 'note', {max: 360})));
      }, function () { return {id: '', name: '', qty: 1, note: '', pick: ''}; }, 'Вещь', {removeText: 'Убрать вещь'});
      if (picks.length && !used) list.append(h('button', {type: 'button', class: 'btn btn-ghost btn-small hb-add', onclick: function () {
        k.items.push({id: '', name: '', qty: 1, note: '', pick: picks[0][0]}); dirty = true; render(); }}, icon('u-plus'), 'Инструмент по выбору героя'));
      box.replaceChildren(list);
    }
    box._sync = function () { if (JSON.stringify(toolChoices()) !== sig) draw(); };
    draw();
    return [h('div', {class: 'hb-sub-h hb-sub-first', text: 'Монеты'}),
      h('div', {class: 'hb-abils hb-coins'}, O.bg.coins.map(function (c) {
        var n = inp(k.coins, c[0], {num: true, min: 0, max: 100000, cls: 'hb-num', ph: '—', zb: true, after: function (v) { if (!v) delete k.coins[c[0]]; touch(); }});
        return h('div', {class: 'hb-abil'}, h('label', {for: n.id, text: c[1]}), n);
      })), h('div', {class: 'hb-sub-h', text: 'Вещи'}), box];
  }
  BUILD.background = function () {
    st.feature = st.feature || {name: '', text: ''};
    return [card('Основное', [
      field('Название', inp(st, 'name', {max: 100}), {f: 'name'}),
      field('Описание', area(st, 'desc', 5), {f: 'desc', wide: true})]),
      card('Особенность', [field('Название особенности', inp(st.feature, 'name', {max: 120}), {f: 'feature'}),
        field('Текст', area(st.feature, 'text', 4, {max: 5000}), {wide: true}),
        h('div', {class: 'hb-sub-h', id: 'hb-f-more'}, 'Ещё особенности', rev('more')), traitsBox(st, 'more'), errBox('more')]),
      card('Владения и языки', grantsBox(st), {f: 'grants', lead: 'Что сайт выдаёт герою с этой предысторией.'}),
      card('Варианты на выбор', specBox(), {f: 'spec',
        lead: 'Дом, фракция или специализация: герой выбирает вариант в разделе «Выборы», и вариант может дать свои владения.'}),
      card('Характеристики', [
        field('Прибавки', asiBox(st, 0), {f: 'asi', wide: true}),
        field('Ещё +1 на выбор из', chips(st, 'asi_from', ABS.map(function (a) { return [a.id, a.name]; })), {f: 'asi_from', wide: true,
          help: 'Ничего не отмечено — выбора нет.'})]),
      card('Прибавки к листу', [grid(
        field('+ к скорости, фт.', inp(st, 'speed_add', {num: true, min: -30, max: 60, step: 5, cls: 'hb-num', ph: 'нет', zb: true}), {f: 'speed_add'}),
        field('+ к инициативе', inp(st, 'init_add', {num: true, min: -10, max: 20, cls: 'hb-num', ph: 'нет', zb: true}), {f: 'init_add'}),
        field('+ к пасс. Восприятию', inp(st, 'passive_add', {num: true, min: -10, max: 20, cls: 'hb-num', ph: 'нет', zb: true}), {f: 'passive_add'}),
        field('+ хитов за уровень', inp(st, 'hp_per_level', {num: true, min: 0, max: 10, cls: 'hb-num', ph: 'нет', zb: true}), {f: 'hp_per_level'}),
        field('Тёмное зрение, фт.', inp(st, 'darkvision', {num: true, min: 0, max: 300, step: 10, cls: 'hb-num', ph: 'нет', zb: true}), {f: 'darkvision',
          help: 'Если у расы дальше — останется её.'})),
        live(function () { return featNumsLine('Предыстория'); }, 'hb-choice-sum')]),
      card('Сопротивления и ресурсы', [field('Сопротивление урону', resistBox(st), {f: 'resist', wide: true}),
        resHead('res'), resBox(st), errBox('res')]),
      card('Черта', featBox(), {f: 'feats', lead: 'Сверх черт, положенных по уровню.'}),
      card('Заклинания', [
        h('div', {class: 'hb-sub-h hb-sub-first', id: 'hb-f-magic'}, 'Даёт сама предыстория', rev('magic')), magicBox(), errBox('magic'),
        h('div', {class: 'hb-sub-h', id: 'hb-f-spells'}, 'Дополнительный список заклинаний', rev('spells')),
        h('p', {class: 'hb-sub-lead', text: 'Для героев с магией: эти заклинания добавляются к списку класса, и герой может их выучить.'}),
        pickTokens(st, 'spells', 'hb-spells-more', O.spells, {label: 'Добавить заклинание в список'})]),
      card('Стартовые вещи и монеты', kitBox(), {f: 'kit', lead: 'Кладутся в инвентарь и кошелёк нового героя вместе со снаряжением класса.'}),
      card('Текст для листа', [
        field('Инструменты', inp(st, 'tools', {max: 360}), {f: 'tools', wide: true}),
        field('Языки', inp(st, 'languages', {max: 360}), {f: 'languages', wide: true}),
        field('Снаряжение', area(st, 'equipment', 3, {max: 2400}), {f: 'equipment', wide: true,
          help: 'Только текст. Что герой получит на самом деле, задают блоки выше.'})],
        {lead: 'Как это записано в книге. Пустое поле сайт заполнит сам — по владениям и стартовым вещам.'})];
  };
  // ---------- черта: заклинания, добавки к удару, реакции и условия (turntables/feat_edit.py) ----------
  // поле видно, только пока верно test(): от чего зависит, меняется в этой же форме (touch)
  function shown(node, test) {
    node._sync = function () { node.hidden = !test(); };
    node.setAttribute('data-hb-sync', '');
    node._sync();
    return node;
  }
  var has = function (list, v) { return list.indexOf(v) >= 0; };
  var nameIn = function (list, v) { var x = list.filter(function (o) { return String(o[0]) === String(v); })[0]; return x ? x[1] : ''; };
  function usesFields(r) {
    var max = [['', 'Без ограничений']];
    for (var i = 1; i <= 10; i++) max.push([String(i), String(i)]);
    r.uses = String(r.uses == null ? '' : r.uses);
    return [field('Сколько раз', sel(r, 'uses', max.concat(O.resMax))),
      shown(field('Восстанавливается', sel(r, 'reset', O.resets)), function () { return r.uses !== ''; })];
  }
  function featMagicBox() {
    var levels = [['0', 'Заговор']];
    for (var i = 1; i <= 9; i++) levels.push([String(i), i + ' круг']);
    var cantrip = function (r) {        // у заговора нет ни ячеек, ни счётчика
      if (r.kind === 'pick') return Number(r.level) === 0;
      var x = O.spells.filter(function (s) { return low(s.v) === low(r.spell || ''); })[0];
      return !!x && x.h.indexOf('заговор') === 0;
    };
    var since = function (r) { return field('С уровня', inp(r, 'lvl', {num: true, min: 1, max: 20, blank: 1, cls: 'hb-num'})); };
    var way = function (r) { return shown(field('Как накладывается', sel(r, 'way', O.fe.ways), {cls: 'hb-span2'}), function () { return !cantrip(r); }); };
    var box = rows(st.magic, function (r) {
      if (r.kind === 'pick') return h('div', {class: 'hb-grid'},
        field('Сколько выбрать', inp(r, 'n', {num: true, min: 1, max: 5, blank: 1, cls: 'hb-num'})),
        field('Круг', sel(r, 'level', levels, {num: true})),
        field('Из списка', sel(r, 'cls', [['', 'Любого класса']].concat(O.fe.classes))),
        field('Школа', sel(r, 'school', [['', 'Любая']].concat(O.fe.schools))), way(r), since(r));
      return h('div', {class: 'hb-grid hb-grid-magic'},
        field('Заклинание', inp(r, 'spell', {max: 120, suggest: spellsList(), ph: 'Начните вводить название'})), way(r), since(r));
    }, function () { return {key: '', kind: 'one', spell: '', way: 'long', lvl: 1}; }, 'Заклинание', {removeText: 'Убрать заклинание'});
    var one = box.lastChild, foot = h('div', {class: 'hb-adds'});
    box.append(foot);
    foot.append(one, h('button', {type: 'button', class: 'btn btn-ghost btn-small hb-add', onclick: function () {
      st.magic.push({key: '', kind: 'pick', n: 1, level: 1, cls: '', school: '', way: 'long', lvl: 1}); dirty = true; render('[data-last-row]');
    }}, icon('u-plus'), 'Заклинание на выбор'));
    return box;
  }
  function hitsBox() {
    return rows(st.hits, function (r) {
      var saving = function () { return !!r.save; };
      return [h('div', {class: 'hb-grid'},
          field('Название', inp(r, 'name', {max: 75, ph: 'Например: Удар грома'}), {cls: 'hb-span2'}),
          field('Когда попал', sel(r, 'when', O.fe.when)), field('Как часто', sel(r, 'per', O.fe.per)),
          field('Ещё урон', inp(r, 'dice', {max: 12, ph: 'Нет или 1к6'})),
          field('Прибавить к нему', sel(r, 'plus', O.fe.plus)),
          field('Вид урона', sel(r, 'dt', [['weapon', 'Как у атаки']].concat(O.damage)))),
        h('div', {class: 'hb-grid'}, usesFields(r)),
        check(r, 'crit', 'Только при критическом попадании'),
        h('div', {class: 'hb-grid'},
          field('Спасбросок цели', sel(r, 'save', [['', 'Не нужен']].concat(ABS.map(function (a) { return [a.id, a.name]; })))),
          shown(field('При провале цель', sel(r, 'cond', [['', 'Без состояния']].concat(O.fe.conds))), saving),
          shown(field('Как долго', sel(r, 'until', O.fe.until), {cls: 'hb-span2'}), function () { return saving() && !!r.cond; })),
        shown(field('Что ещё при провале', inp(r, 'fail', {max: 100, ph: 'Например: отброшена на 10 фт.'}), {wide: true}), saving),
        shown(check(r, 'gate', 'И этот урон — только при провале'), function () { return saving() && !!r.dice; })];
    }, function () {
      return {key: '', name: '', when: 'weapon', per: 'turn', crit: false, dice: '', plus: '', dt: 'weapon', uses: '', reset: 'long',
        save: '', cond: '', until: 'start', fail: '', gate: false};
    }, 'Добавка к удару', {removeText: 'Убрать добавку', cls: 'hb-row-tall'});
  }
  function reactsBox() {
    var acOpts = [];
    for (var i = 1; i <= 10; i++) acOpts.push([String(i), '+' + i]);
    acOpts.push(['prof', 'Бонус мастерства']);
    return rows(st.reacts, function (r) {
      var is = function () { var list = [].slice.call(arguments); return function () { return has(list, r.effect); }; };
      r.add = String(r.add || 2);
      return [h('div', {class: 'hb-grid'},
          field('Название', inp(r, 'name', {max: 75, ph: 'Например: Ответный огонь'}), {cls: 'hb-span2'}),
          field('Что делает', sel(r, 'effect', O.fe.effects)),
          shown(field('Когда попали', sel(r, 'on', O.fe.on)), function () { return !has(['take', 'vanish'], r.effect); }),
          shown(field('Кости', inp(r, 'dice', {max: 12, ph: '1к8'})), is('reduce', 'back', 'minus')),
          shown(field('Прибавить к ним', sel(r, 'plus', O.fe.plus)), is('reduce', 'back', 'minus')),
          shown(field('К КД', sel(r, 'add', acOpts)), is('ac')),
          shown(field('Вид урона', sel(r, 'dt', O.damage)), is('back')),
          shown(field('Спасбросок обидчика', sel(r, 'save', ABS.map(function (a) { return [a.id, a.name]; }))), is('back')),
          usesFields(r)),
        shown(check(r, 'half', 'При успехе — половина урона'), is('back')),
        shown(field('Виды урона', chips(r, 'dts', O.damage, {label: 'Виды урона'}), {wide: true, help: 'Ничего не отмечено — любой урон.'}), is('resist')),
        shown(check(r, 'any', 'И от урона без броска атаки: заклинание по области, дыхание, ловушка'), is('resist', 'reduce', 'half', 'back', 'take', 'vanish')),
        field('Пояснение', inp(r, 'note', {max: 150, ph: 'Например: союзник в 30 фт., которого вы видите'}), {wide: true})];
    }, function () {
      return {key: '', name: '', effect: 'resist', on: 'me', dice: '', plus: '', dt: O.damage[0], dts: [], any: false, add: 2, save: 'dex',
        half: false, note: '', uses: '', reset: 'long'};
    }, 'Реакция', {removeText: 'Убрать реакцию', cls: 'hb-row-tall'});
  }
  function actsBox() {
    return rows(st.acts, function (r) {
      var number = function () { return r.effect !== 'none'; }, mayS = function () { return has(['damage', 'none'], r.effect); };
      var saving = function () { return mayS() && !!r.save; };
      r.half = r.half ? '1' : '';
      return [h('div', {class: 'hb-grid'},
          field('Название', inp(r, 'name', {max: 75, ph: 'Например: Огненное дыхание'}), {cls: 'hb-span2'}),
          field('Чем тратится ход', sel(r, 'econ', O.fe.econ)), field('Что делает', sel(r, 'effect', O.fe.does)),
          shown(field('Кости', inp(r, 'dice', {max: 12, ph: '2к6'})), number),
          shown(field('Прибавить к ним', sel(r, 'plus', O.fe.plus)), number),
          shown(field('Вид урона', sel(r, 'dt', O.damage)), function () { return r.effect === 'damage'; })),
        shown(h('div', {class: 'hb-grid'},
          field('Спасбросок цели', sel(r, 'save', [['', 'Не нужен']].concat(ABS.map(function (a) { return [a.id, a.name]; })))),
          shown(field('При успехе', sel(r, 'half', [['1', 'Половина урона'], ['', 'Без урона']])), function () { return saving() && r.effect === 'damage'; })), mayS),
        h('div', {class: 'hb-grid'},
          field('Состояние цели', sel(r, 'cond', [['', 'Без состояния']].concat(O.fe.conds))),
          shown(field('Как долго', sel(r, 'dur', O.fe.dur), {cls: 'hb-span2'}), function () { return !!r.cond; }),
          shown(field('Повторный спасбросок', sel(r, 'again', O.fe.again)), function () { return saving() && !!r.cond && has(O.fe.long, r.dur); })),
        h('div', {class: 'hb-grid'}, field('Кто цели', inp(r, 'area', {max: 100, ph: 'Например: все в конусе 15 фт.'}), {cls: 'hb-span2'}), usesFields(r)),
        field('Пояснение', inp(r, 'note', {max: 150, ph: 'Например: провал — отброшены на 10 фт.'}), {wide: true})];
    }, function () {
      return {key: '', name: '', econ: 'action', effect: 'damage', dice: '', plus: '', dt: O.damage[0], save: '', half: true, cond: '', dur: 'start', again: '',
        area: '', note: '', uses: '', reset: 'long'};
    }, 'Действие', {removeText: 'Убрать действие', cls: 'hb-row-tall'});
  }
  function needBox() {
    var words = {race: 'Добавить расу', cls: 'Добавить класс', bg: 'Добавить предысторию', feat: 'Добавить черту'};
    return rows(st.need, function (r) {
      var what = field('Что нужно', sel(r, 'kind', O.fe.needs, {after: function (v) {
        r.ids = []; r.n = v === 'lvl' ? 4 : v === 'ability' ? 13 : 0; render(); }}));
      if (r.kind === 'lvl') return h('div', {class: 'hb-grid hb-grid-need'}, what, field('Не ниже', inp(r, 'n', {num: true, min: 1, max: 20, blank: 1, cls: 'hb-num'})));
      if (r.kind === 'ability') return [h('div', {class: 'hb-grid hb-grid-need'}, what, field('Не ниже', inp(r, 'n', {num: true, min: 1, max: 30, blank: 13, cls: 'hb-num'}))),
        field('Любая из', chips(r, 'ids', ABS.map(function (a) { return [a.id, a.name]; }), {label: 'Любая из характеристик'}), {wide: true})];
      if (r.kind === 'cast') return h('div', {class: 'hb-grid hb-grid-need'}, what);
      return [h('div', {class: 'hb-grid hb-grid-need'}, what),
        field('Любое из', r.kind === 'prof' ? tokens(r, 'ids', ['armor', 'weapon', 'skill', 'tool', 'language'], {label: 'Добавить владение'})
          : pickTokens(r, 'ids', 'hb-need-' + r.kind, O.fe.lists[r.kind], {label: words[r.kind]}), {wide: true})];
    }, function () { return {kind: 'lvl', n: 4, ids: []}; }, st.need.length ? 'Ещё условие' : 'Условие', {removeText: 'Убрать условие'});
  }
  BUILD.feat = function () {
    var saves = function () {
      return st.magic.length || st.hits.some(function (r) { return r.save; }) || st.reacts.some(function (r) { return r.effect === 'back'; }) ||
        st.acts.some(function (r) { return r.save && has(['damage', 'none'], r.effect); });
    };
    return [card('Основное', [
      field('Название', inp(st, 'name', {max: 100}), {f: 'name', wide: true}),
      field('Описание', area(st, 'desc', 6), {f: 'desc', wide: true})]),
      card('Требование', [needBox(),
        field('Своими словами', inp(st, 'pre', {max: 200, ph: 'Нет'}), {f: 'pre', wide: true,
          help: st.like && init.v.pre || BASE && BASE.pre ? 'Требование из книги сайт проверяет сам, пока текст не изменён.' : 'Этот текст сайт не проверяет — решаете вы.'})],
        {f: 'need', lead: 'Условия сайт проверяет сам, нужны все сразу. Пока они не выполнены, игрок черту не возьмёт.'}),
      card('+1 к характеристике', [field('На выбор из', chips(st, 'asi_from', ABS.map(function (a) { return [a.id, a.name]; })),
        {f: 'asi_from', wide: true, help: 'Ничего не отмечено — черта характеристику не повышает.'})]),
      card('Владения и языки', grantsBox(st), {f: 'grants'}),
      card('Заклинания', featMagicBox(), {f: 'magic',
        lead: 'Появятся в листе сами; для «раз за отдых» — и счётчик.'}),
      card('После попадания', hitsBox(), {f: 'hits',
        lead: 'Строка в окне атаки: игрок отмечает её, когда попал. Спасбросок у цели сайт попросит сам.'}),
      card('Реакции', reactsBox(), {f: 'reacts',
        lead: 'Когда по герою или союзнику попали, у игрока откроется окно «Использовать реакцию?».'}),
      card('Действия', actsBox(), {f: 'acts',
        lead: 'Игрок выбирает черту в окне «Действие», вид «Умение»: поля уже заполнены, счётчик спишется сам.'}),
      shown(card('Сложность спасброска', [field('Характеристика', sel(st, 'cast', O.fe.cast), {f: 'cast', wide: true,
        help: 'Сл — 8 + бонус мастерства + модификатор. Для заклинаний, спасбросков целей и урона обидчику.'})]), saves),
      card('Прибавки к листу', [grid(
        field('+ к скорости, фт.', inp(st, 'speed_add', {num: true, min: -30, max: 60, step: 5, cls: 'hb-num'}), {f: 'speed_add'}),
        field('+ к инициативе', inp(st, 'init_add', {num: true, min: -10, max: 20, cls: 'hb-num'}), {f: 'init_add'}),
        field('+ к пассивному Восприятию', inp(st, 'passive_add', {num: true, min: -10, max: 20, cls: 'hb-num'}), {f: 'passive_add'}),
        field('+ хитов за уровень', inp(st, 'hp_per_level', {num: true, min: 0, max: 10, cls: 'hb-num'}), {f: 'hp_per_level'})),
        live(featNumsLine, 'hb-choice-sum')],
        {lead: 'Это прибавки к тому, что лист уже считает: 5 — значит «+5». Минус отнимает, 0 — без прибавки.'}),
      card('Сопротивления и ресурсы', [field('Сопротивление урону', resistBox(st), {f: 'resist', wide: true}),
        resHead('res'), resBox(st), errBox('res')])];
  };
  function featNumsLine(who) {
    var sg = function (n) { return (n > 0 ? '+' : '−') + Math.abs(n); }, out = [];
    if (Number(st.darkvision)) out.push('тёмное зрение ' + st.darkvision + ' фт.');
    var sp = Number(st.speed_add) || 0, ini = Number(st.init_add) || 0, pas = Number(st.passive_add) || 0, hp = Number(st.hp_per_level) || 0;
    if (sp) out.push(sg(sp) + ' фт. к скорости');
    if (ini) out.push(sg(ini) + ' к инициативе');
    if (pas) out.push(sg(pas) + ' к пассивному Восприятию');
    if (hp) out.push(sg(hp) + ' к максимуму хитов за каждый уровень');
    return out.length ? 'В листе: ' + out.join(', ') + '.' : (typeof who === 'string' ? who : 'Черта') + ' ничего не прибавляет к числам листа.';
  }

  // ---------- сборка ----------
  function render(focusSel) {
    var y = window.scrollY;
    root.replaceChildren.apply(root, BUILD[K]());
    root.querySelectorAll('[data-rev]').forEach(function (b) { b.hidden = !changed(b.dataset.rev); });
    if (focusSel) {
      var t = root.querySelector(focusSel);
      var f = t && (t.matches('input, textarea') ? t : t.querySelector('input, textarea'));
      if (f) { f.focus({preventScroll: true}); f.scrollIntoView({block: 'center', behavior: 'instant'}); return; }
    }
    window.scrollTo(0, y);
  }
  render();
  document.querySelectorAll('[data-hb-goto]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      var t = document.getElementById('hb-f-' + a.dataset.hbGoto);
      if (!t) return;
      e.preventDefault();
      t.scrollIntoView({block: 'center'});
      var f = t.querySelector('input, textarea, select'); if (f) f.focus({preventScroll: true});
    });
  });
  var errBoxTop = document.querySelector('[data-hb-errs]');
  if (errBoxTop) errBoxTop.focus();
  form.addEventListener('submit', function () {
    document.getElementById('hb-data').value = JSON.stringify(st);
    dirty = false;
    var b = form.querySelector('[data-hb-save]');
    b.setAttribute('aria-busy', 'true'); b.textContent = 'Сохраняю…';
  });
  window.addEventListener('beforeunload', function (e) { if (dirty) { e.preventDefault(); e.returnValue = ''; } });
})();
