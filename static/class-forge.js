/* Мастерская классов (turntables/class_forge.py, templates/class_forge_edit.html).
   Форма строится из записи (#forge-init: v). Кирпичи механики рисуются по описанию с сервера (opts.blocks,
   turntables/forge_rules.py): новый кирпич или поле появляется в форме само. Всё вводимое сразу лежит в st; при отправке
   уходит одним полем data. «Как увидит игрок» — тот же расчёт, что у листа героя: /ref/forge/look, ничего не сохраняет. */
(function () {
  'use strict';
  var el = document.getElementById('forge-init');
  if (!el) return;
  var init = JSON.parse(el.textContent), O = init.opts, KIND = init.kind, st = init.v;
  var root = document.getElementById('forge-root'), form = document.getElementById('forge-form'), side = document.getElementById('forge-look');
  var csrf = form.querySelector('[name=csrf_token]').value;
  var B = {}, cat = {}, uid = 0, open = {}, dirty = false, L = O.lists;
  O.blocks.forEach(function (b) { B[b.t] = b; });
  O.catalog.forEach(function (x) { cat[x.id] = x; });
  var AB = O.abilities, SHORT = O.short, errs = {}, BOOK = init.book, NUMS = init.nums || {};         // BOOK — правим книжный класс: каким он был
  (init.errors || []).forEach(function (e) { (errs[e[0]] = errs[e[0]] || []).push(e[1]); });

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
    var NS = 'http://www.w3.org/2000/svg', s = document.createElementNS(NS, 'svg'), u = document.createElementNS(NS, 'use');
    s.setAttribute('class', 'ic'); s.setAttribute('aria-hidden', 'true'); s.setAttribute('focusable', 'false');
    u.setAttribute('href', ICONS + '#' + id); s.append(u);
    return s;
  }
  var nid = function () { return 'fg' + (++uid); };
  var low = function (s) { return String(s).trim().toLowerCase().replace(/ё/g, 'е'); };
  var clone = function (x) { return JSON.parse(JSON.stringify(x)); };
  var name1 = function (opts, v) { var o = (opts || []).filter(function (x) { return String(x[0]) === String(v); })[0]; return o ? o[1] : ''; };
  function touch() { dirty = true; lookSoon(); }
  function freeId(list, prefix) {
    for (var n = 1; ; n++) if (!list.some(function (x) { return x.id === prefix + n; })) return prefix + n;
  }
  function word(n, one, few, many) { var d = n % 10, h2 = n % 100; return n + ' ' + (d === 1 && h2 !== 11 ? one : d > 1 && d < 5 && (h2 < 12 || h2 > 14) ? few : many); }

  // ---------- поля ----------
  function field(label, control, o) {
    o = o || {};
    var id = control.id || (control.querySelector('input:not([type=checkbox]), textarea, select') || {}).id || '';
    if (o.group) id = '';
    var t = HBTile.read(label, control), text = t.unit ? [t.name, h('span', {class: 'sr-only', text: ', ' + t.unit})] : t.name;         // плитка — static/hb-tile.js
    var box = h('div', {class: 'hb-f' + t.cls + (o.wide ? ' forge-wide' : o.two ? ' forge-two' : '') + (o.f && errs[o.f] ? ' is-bad' : ''), id: o.f ? 'forge-at-' + o.f : null},
      h('div', {class: 'hb-lab'}, id ? h('label', {for: id}, text) : h('span', {class: 'hb-lab-t'}, text), o.side || null, t.sign ? icon(t.sign) : null),
      control, t.unit ? h('span', {class: 'hb-unit', 'aria-hidden': 'true', text: t.short}) : null,
      o.help ? h('p', {class: 'f-help', text: o.help}) : null, o.f ? errBox(o.f) : null);
    HBTile.bind(box, control);
    return box;
  }
  function errBox(at) {
    return (errs[at] || []).map(function (m) { return h('p', {class: 'field-err cf-err', role: 'alert'}, icon('u-warning'), m); });
  }
  function text(obj, k, o) {
    o = o || {};
    return h('input', {id: nid(), type: 'text', value: obj[k] == null ? '' : obj[k], maxlength: o.max || 120, placeholder: o.ph, autocomplete: 'off', 'aria-label': o.aria,
      oninput: function (e) { obj[k] = e.target.value; touch(); if (o.after) o.after(e.target.value); }});
  }
  function area(obj, k, rows, o) {
    return h('textarea', {id: nid(), rows: rows, maxlength: 6000, placeholder: (o || {}).ph, oninput: function (e) { obj[k] = e.target.value; touch(); }}, obj[k] || '');
  }
  function int(obj, k, o) {
    o = o || {};
    return h('input', {id: nid(), class: 'hb-num', type: 'number', inputmode: 'numeric', min: o.lo, max: o.hi, step: o.step || 1, value: obj[k] || (o.zero || o.ph ? '' : obj[k] || 0),
      placeholder: o.zero || o.ph, 'aria-label': o.aria, oninput: function (e) { obj[k] = e.target.value === '' ? 0 : Number(e.target.value); touch(); if (o.after) o.after(); }});
  }
  function sel(obj, k, options, after, aria) {
    var s = h('select', {id: nid(), 'data-ps-fluid': true, 'aria-label': aria, onchange: function () { obj[k] = s.value; touch(); if (after) after(s.value); }});
    options.forEach(function (o) {
      if (!o.opts) { s.append(h('option', {value: o[0], selected: String(obj[k] == null ? '' : obj[k]) === String(o[0])}, o[1])); return; }
      var g = h('optgroup', {label: o.group});
      o.opts.forEach(function (x) { g.append(h('option', {value: x[0], selected: String(obj[k]) === String(x[0])}, x[1])); });
      s.append(g);
    });
    return s;
  }
  function seg(obj, k, options, after, aria) {
    var g = h('div', {class: 'seg hb-seg', role: 'group', 'aria-label': aria});
    options.forEach(function (o) {
      g.append(h('button', {type: 'button', 'aria-pressed': String(obj[k] === o[0]), onclick: function () {
        obj[k] = o[0]; touch();
        g.querySelectorAll('button').forEach(function (b, i) { b.setAttribute('aria-pressed', String(options[i][0] === obj[k])); });
        if (after) after(o[0]);
      }}, o[1]));
    });
    return g;
  }
  function check(obj, k, label, after) {
    var id = nid();
    return h('label', {class: 'check hb-check', for: id}, h('input', {type: 'checkbox', id: id, checked: !!obj[k], onchange: function (e) { obj[k] = e.target.checked; touch(); if (after) after(); }}), h('span', {text: label}));
  }
  function chips(obj, k, options, aria, after) {
    obj[k] = obj[k] || [];
    return h('div', {class: 'chips hb-chips', role: 'group', 'aria-label': aria}, options.map(function (o) {
      var on = obj[k].indexOf(o[0]) >= 0;
      return h('label', {class: 'chip' + (on ? ' on' : '')}, h('input', {type: 'checkbox', checked: on, onchange: function (e) {
        obj[k] = options.map(function (x) { return x[0]; }).filter(function (x) { return x === o[0] ? e.target.checked : obj[k].indexOf(x) >= 0; });
        e.target.parentNode.classList.toggle('on', e.target.checked); touch(); if (after) after();
      }}), o[1]);
    }));
  }
  // метки: список значений, которые добавляют из подсказок
  function tokens(obj, k, listId, items, o) {
    o = o || {};
    obj[k] = obj[k] || [];
    window.SUGGEST_LISTS = window.SUGGEST_LISTS || {};
    window.SUGGEST_LISTS[listId] = function () { return {k: items()}; };
    var list = h('div', {class: 'hb-tok-list', role: 'list'}), label = function (v) { return o.name ? o.name(v) : v; };
    function draw() {
      list.replaceChildren.apply(list, obj[k].map(function (v) {
        return h('span', {class: 'chip hb-tok', role: 'listitem'}, h('span', {text: label(v)}), h('button', {type: 'button', class: 'chip-x', 'aria-label': 'Убрать «' + label(v) + '»', onclick: function () {
          obj[k] = obj[k].filter(function (x) { return x !== v; }); draw(); touch(); }}, '×'));
      }));
      list.hidden = !obj[k].length;
    }
    function put(v) { if (v && obj[k].indexOf(v) < 0) { obj[k].push(v); draw(); touch(); } }
    var input = h('input', {id: nid(), type: 'text', autocomplete: 'off', placeholder: o.ph || 'Начните вводить…', 'data-suggest': 'k', 'data-suggest-list': listId, 'data-suggest-max': '12',
      'data-suggest-keep': true, 'data-suggest-typed': true, 'aria-label': o.aria});
    input.addEventListener('suggest-pick', function (e) { setTimeout(function () { input.value = ''; }, 0); if (e.detail) put(e.detail.id || e.detail.v); });
    function typed() {
      var q = low(input.value), hit = q && items().filter(function (x) { return low(x.v) === q; })[0];
      if (hit) { input.value = ''; put(hit.id || hit.v); }
      return !!q;
    }
    input.addEventListener('change', typed);
    input.addEventListener('keydown', function (e) { if (e.key === 'Enter' && !e.defaultPrevented && typed()) e.preventDefault(); });
    draw();
    return h('div', {class: 'hb-tokens'}, list, input);
  }
  var spellItems = function () { return O.spells; };
  var KW = {language: 'язык', skill: 'навык', tool: 'инструмент', weapon: 'оружие', armor: 'доспехи'};
  function profItems(pools) {
    return function () {
      return (pools ? O.pools.map(function (p) { return {v: p[1], h: 'любой из набора', id: p[0]}; }) : []).concat(O.catalog.map(function (x) { return {v: x.name, h: KW[x.kind] || x.kind, id: x.id}; }));
    };
  }
  var profName = function (id) { return cat[id] ? cat[id].name : name1(O.pools, id) || id; };
  function profs(obj, k, aria, pools) { return tokens(obj, k, pools ? 'forge-pools' : 'forge-profs', profItems(pools), {name: profName, aria: aria}); }

  // ---------- числа, которые растут ----------
  function colNames() { return (st.cols || []).map(function (c) { return c.name; }).filter(Boolean); }
  function growSide(obj, k, lvl, redraw, blank) {
    var v = obj[k], mode = v && v.by ? 'by' : v && v.col !== undefined ? 'col' : 'one';
    var btn = function (m, label, title) {
      return h('button', {type: 'button', class: 'forge-grow', 'aria-pressed': String(mode === m), title: title, onclick: function () {
        var first = v && v.by ? (v.by[0] || [])[1] : v && v.k ? v.plus : v && v.col !== undefined ? '' : v;
        obj[k] = mode === m ? blank(first) : m === 'by' ? {by: [[lvl, first || '']]} : {col: colNames()[0]};
        touch(); redraw();
      }}, label);
    };
    return h('span', {class: 'forge-grows'}, btn('by', 'по уровням', 'Число растёт с уровнем класса'), colNames().length ? btn('col', 'из таблицы', 'Число из столбца таблицы уровней') : null);
  }
  function steps(obj, k, num, ph) {
    var box = h('div', {class: 'forge-steps', 'data-tile': true});
    function draw() {
      box.replaceChildren();
      obj[k].by.forEach(function (row, i) {
        box.append(h('span', {class: 'forge-step'}, h('span', {text: 'с'}),
          h('input', {type: 'number', class: 'hb-num', min: 1, max: 20, value: row[0], 'aria-label': 'С какого уровня', oninput: function (e) { row[0] = Number(e.target.value) || 1; touch(); }}),
          h('span', {text: 'ур.'}),
          h('input', {type: num ? 'number' : 'text', class: 'forge-step-v', maxlength: num ? null : 40, value: row[1], placeholder: ph, 'aria-label': 'Значение с этого уровня', oninput: function (e) { row[1] = num ? Number(e.target.value) : e.target.value; touch(); }}),
          h('button', {type: 'button', class: 'chip-x', 'aria-label': 'Убрать ступень', onclick: function () { obj[k].by.splice(i, 1); touch(); draw(); }}, '×')));
      });
      box.append(h('button', {type: 'button', class: 'btn btn-ghost btn-small', onclick: function () {
        var last = obj[k].by[obj[k].by.length - 1] || [0, ''];
        obj[k].by.push([Math.min(20, last[0] + (last[0] ? 4 : 1)), last[1]]); touch(); draw();
        var f = box.querySelectorAll('.forge-step-v'); f[f.length - 1].focus();
      }}, icon('u-plus'), 'Ступень'));
    }
    if (!obj[k] || !obj[k].by) obj[k] = {by: []};
    draw();
    return box;
  }
  function colPick(obj, k) { return sel(obj[k], 'col', colNames().map(function (n) { return [n, n]; }), null, 'Столбец таблицы уровней'); }

  // ---------- поля кирпича по описанию ----------
  function owned(t) {
    var out = [];
    st.feats.forEach(function (f) { (f.blocks || []).forEach(function (b) { if (b.t === t) out.push([f.id + '.' + b.id, b.name || f.name || 'Без названия']); }); });
    return out;
  }
  function shown(fd, obj) {
    return Object.keys(fd.when || {}).every(function (k) { var v = obj[k], want = fd.when[k]; return want === '*' ? Array.isArray(v) ? v.length : !!v : want.indexOf(v === undefined ? false : v) >= 0; });
  }
  function drives(fields, k) { return fields.some(function (f) { return f.when && f.when[k] || f.help && f.help.when[k]; }); }
  function fill(fields, obj) {        // значения по умолчанию у нового кирпича
    fields.forEach(function (fd) {
      if (obj[fd.k] !== undefined) return;
      var t = fd.t;
      obj[fd.k] = fd.d !== undefined ? clone(fd.d) : t === 'many' || t === 'rows' || t === 'items' || t === 'spells' || t === 'profs' ? [] : t === 'num' ? {k: 'n', plus: 0} : t === 'count' ? 1 : t === 'int' ? fd.lo || 0
        : t === 'six' ? [10, 10, 10, 10, 10, 10] : t === 'one' ? ((typeof fd.opts === 'string' ? L[fd.opts] : fd.opts)[0] || [''])[0] : t === 'bool' ? false : '';
    });
    return obj;
  }
  // в списке есть длинное («До начала следующего хода героя») — плитка сразу широкая и не меняется от выбора
  function long(opts) { return opts.some(function (o) { return String(o[1]).length > 22; }); }
  function control(fd, fields, obj, ft, redraw) {
    var box = input(fd, fields, obj, ft, redraw);
    if (fd.help && shown(fd.help, obj)) box.append(h('p', {class: 'f-help', text: fd.help.text}));
    return box;
  }
  function input(fd, fields, obj, ft, redraw) {
    var t = fd.t, k = fd.k, opts = typeof fd.opts === 'string' ? L[fd.opts] : fd.opts || [], again = drives(fields, k) ? redraw : null;
    if (t === 'text') return field(fd.label, text(obj, k, {max: fd.max, ph: fd.ph === 'как у умения' ? ft.name || fd.ph : fd.ph, after: again && null}), fd.wide ? {wide: true} : {two: true});
    if (t === 'bool') return h('div', {class: 'hb-f forge-bool'}, check(obj, k, fd.label, again));
    if (t === 'int') return field(fd.label, int(obj, k, {lo: fd.lo, hi: fd.hi, step: fd.step, zero: fd.zero, after: null}));
    if (t === 'one') return field(fd.label, sel(obj, k, opts, again), {two: long(opts)});
    if (t === 'cond') return field(fd.label, sel(obj, k, [['', 'Нет']].concat(L.conds), again));
    if (t === 'dc') return field(fd.label, sel(obj, k, [['', 'Как у ' + (KIND === 'class' ? 'класса' : 'подкласса')]].concat(AB)));
    if (t === 'stance') return field(fd.label, sel(obj, k, [['', 'Всегда']].concat(owned('stance'))));
    if (t === 'need') {
      var own = owned('stance');
      return field(fd.label, sel(obj, k, opts.concat(own.length ? [{group: 'Пока действует', opts: own}] : []), again), {two: long(opts)});
    }
    if (t === 'six') return field(fd.label, h('div', {class: 'forge-six'}, obj[k].map(function (v, i) {
      return h('label', {}, h('span', {text: SHORT[AB[i][0]]}), h('input', {type: 'number', class: 'hb-num', min: 1, max: 30, value: v, 'aria-label': AB[i][1], oninput: function (e) { obj[k][i] = Number(e.target.value) || 10; touch(); }}));
    })), {wide: true, group: true});
    if (t === 'use') return field(fd.label, sel(obj, k, useOptions(fd.hd), again));
    if (t === 'many') {
      if (opts.length > 14) return field(fd.label, manyTokens(obj, k, opts, fd, again), {wide: true});
      return field(fd.label + (fd.empty ? ' (пусто — ' + fd.empty + ')' : ''), chips(obj, k, opts, fd.label, again), {wide: true, group: true});
    }
    if (t === 'spells') return field(fd.label, tokens(obj, k, 'forge-spells', spellItems, {aria: fd.label}), {wide: true});
    if (t === 'profs') return field(fd.label, profs(obj, k, fd.label), {wide: true});
    if (t === 'num') {
      var v = obj[k], side1 = growSide(obj, k, ft.lvl, redraw, function (x) { return {k: 'n', plus: Number(x) || 0}; });
      if (v.by) return field(fd.label, steps(obj, k, true, '0'), {wide: true, side: side1, group: true});
      if (v.col !== undefined) return field(fd.label, colPick(obj, k), {two: true, side: side1});
      return field(fd.label, h('div', {class: 'forge-pair', 'data-tile': true}, sel(v, 'k', O.num_kinds, null, fd.label), int(v, 'plus', {ph: v.k === 'n' ? '0' : '+0', aria: v.k === 'n' ? fd.label : 'И прибавить'})), {two: true, side: side1});
    }
    if (t === 'count') {
      var s2 = growSide(obj, k, ft.lvl, redraw, function (x) { return Number(x) || 1; });
      return obj[k] && obj[k].by ? field(fd.label, steps(obj, k, true, '1'), {wide: true, side: s2, group: true}) : field(fd.label, int(obj, k, {lo: 1, hi: 30}), {side: s2, two: true});
    }
    if (t === 'dice') {
      var ph = fd.ph || (fd.text ? 'например, 1к6' : '2к6'), s3 = growSide(obj, k, ft.lvl, redraw, function (x) { return x || ''; });
      if (obj[k] && obj[k].by) return field(fd.label, steps(obj, k, false, ph), {wide: true, side: s3, group: true});
      if (obj[k] && obj[k].col !== undefined) return field(fd.label, colPick(obj, k), {two: true, side: s3});
      return field(fd.label, text(obj, k, {max: 40, ph: ph}), {two: true, side: s3});
    }
    if (t === 'rows') return field(fd.label, rowsOf(fd, obj, ft, redraw), {wide: true, group: true});
    if (t === 'items') return field(fd.label, itemsOf(obj, k, ft, redraw), {wide: true, group: true});
    return null;
  }
  function manyTokens(obj, k, opts, fd, again) {
    var byName = {};
    opts.forEach(function (o) { byName[o[0]] = o[1]; });
    return tokens(obj, k, 'forge-many-' + k + '-' + opts.length, function () { return opts.map(function (o) { return {v: o[1], id: o[0]}; }); }, {name: function (v) { return byName[v] || v; }, aria: fd.label, ph: fd.empty ? 'Пусто — ' + fd.empty : 'Добавить…'});
  }
  function useOptions(hd) {
    var mine = owned('res'), base = KIND === 'class' ? st.like : st.cls, who = (O.classes.filter(function (c) { return c.id === base; })[0] || {}).name, near = [], far = [];
    L.book_res.forEach(function (r) { (who && r[2].split(',')[0] === who ? near : far).push([r[0], r[1] + ' · ' + r[2].toLowerCase()]); });
    return [['', 'Ничего']].concat(hd ? [['hd', 'Кость Хитов']] : [], mine.length ? [{group: 'Свои счётчики', opts: mine}] : [], near.length ? [{group: who, opts: near}] : [], [{group: 'Из книг', opts: far}]);
  }
  function rowsOf(fd, obj, ft, redraw) {
    var box = h('div', {class: 'forge-rows'});
    obj[fd.k] = obj[fd.k] || [];
    if (!obj[fd.k].length) obj[fd.k].push(fill(fd.of, fd.of[0].k === 'lvl' && fd.of[0].hi === 20 ? {lvl: ft.lvl} : {}));
    obj[fd.k].forEach(function (row, i) {
      box.append(h('div', {class: 'forge-line'}, h('div', {class: 'forge-line-f'}, fd.of.map(function (f2) { return control(f2, fd.of, row, ft, redraw); })), h('button', {type: 'button', class: 'icon-btn hb-row-x', 'aria-label': 'Убрать строку ' + (i + 1), title: 'Убрать',
        onclick: function () { obj[fd.k].splice(i, 1); touch(); redraw(); }}, icon('u-trash'))));
    });
    box.append(h('button', {type: 'button', class: 'btn btn-ghost btn-small hb-add', onclick: function () { obj[fd.k].push(fill(fd.of, {})); touch(); redraw(); }}, icon('u-plus'), fd.add || 'Строка'));
    return box;
  }
  function itemsOf(obj, k, ft, redraw) {
    var box = h('div', {class: 'forge-items'});
    obj[k].forEach(function (it, i) {
      it.blocks = it.blocks || [];
      var key = ft.id + '/' + it.id, kid = {id: ft.id, name: it.name, lvl: ft.lvl, blocks: it.blocks};
      var title = h('b', {class: 'forge-ft-n', text: it.name || 'Новый вариант'});
      var d = h('details', {class: 'forge-item', open: !!open[key], ontoggle: function () { open[key] = d.open; }},
        h('summary', {}, title, h('span', {class: 'forge-tags'}, it.blocks.map(function (b) { return tag(b); }))),
        h('div', {class: 'forge-item-body'},
          h('div', {class: 'forge-grid'}, field('Название', text(it, 'name', {max: 80, after: function (v) { title.textContent = v || 'Новый вариант'; kid.name = v; }}), {two: true}),
            field('Доступен с уровня', int(it, 'lvl', {lo: 1, hi: 20}))),
          field('Текст для игрока', area(it, 'desc', 3)),
          blocksOf(kid, true),
          h('div', {class: 'forge-ft-acts'}, h('button', {type: 'button', class: 'btn btn-ghost btn-small', onclick: function () { obj[k].splice(i, 1); touch(); redraw(); }}, icon('u-trash'), 'Убрать вариант'))));
      box.append(d);
    });
    box.append(h('button', {type: 'button', class: 'btn btn-ghost btn-small hb-add', onclick: function () {
      var id = freeId(obj[k], 'v'); open[ft.id + '/' + id] = true;
      obj[k].push({id: id, name: '', desc: '', lvl: 1, blocks: []}); touch(); redraw(); }}, icon('u-plus'), 'Вариант'));
    return box;
  }

  // ---------- кирпичи умения ----------
  var soft = function (s) { return /^.[а-яё]/.test(s) ? s[0].toLowerCase() + s.slice(1) : s; };          // «Модификатор МДР» → «модификатор МДР»
  function plain(v) { return v && v.by ? (v.by[0] || [])[1] + (v.by.length > 1 ? ' → ' + v.by[v.by.length - 1][1] : '') : v && v.col !== undefined ? v.col : v && v.k ? (v.k === 'n' ? String(v.plus) : soft(name1(O.num_kinds, v.k)) + (v.plus ? (v.plus < 0 ? ' − ' : ' + ') + Math.abs(v.plus) : '')) : v == null ? '' : String(v); }
  function tagText(b) {
    var t = b.t;
    if (t === 'res') return 'счётчик: ' + plain(b.max);
    if (t === 'act') return [name1(B.act.fields[0].opts, b.econ).toLowerCase(), b.dice ? plain(b.dice) : '', b.circle ? 'за ячейку' : '', b.save ? SHORT[b.save] : ''].filter(Boolean).join(', ');
    if (t === 'hit') return ['при попадании', b.dice ? '+' + plain(b.dice) : '', b.circle ? 'за ячейку' : '', b.save ? SHORT[b.save] : ''].filter(Boolean).join(', ');
    if (t === 'num') return soft(name1(B.num.fields[0].opts, b.what).split(',')[0]) + ': ' + plain(b.v);
    if (t === 'strike') return 'атака: ' + (b.name || '') + ' ' + plain(b.dice);
    if (t === 'mate') return 'спутник' + (b.name ? ': ' + b.name : '');
    if (t === 'beast') return (b.forms || []).length ? 'из бестиария: ' + word(b.forms.length, 'существо', 'существа', 'существ') : 'из бестиария';
    if (t === 'shape') return 'облики' + (b.name ? ': ' + b.name : '');
    if (t === 'sadd') return 'заклинания: ' + (b.dice ? plain(b.dice) + ' ' : b.n && !blank({t: 'num'}, b.n) ? plain(b.n) + ' ' : '') + name1(B.sadd.fields[0].opts, b.to).toLowerCase();
    if (t === 'stance') return {rage: 'облик вместе с яростью', wild: 'облик вместе с «Диким обликом»'}[b.econ] || 'облик ' + name1(B.stance.fields[1].opts, b.dur).toLowerCase();
    if (t === 'aura') return 'аура ' + b.ft + ' фт.' + (b.who === 'ally' ? ' союзникам' : '');
    if (t === 'trig') return name1(B.trig.fields[0].opts, b.on).toLowerCase();
    if (t === 'atk') return [b.n ? 'атак: ' + b.n : '', b.crit ? 'крит на ' + b.crit + '–20' : ''].filter(Boolean).join(', ') || 'атаки';
    if (t === 'grow') return (b.name || 'растёт') + ': ' + plain(b.v);
    if (t === 'pick') return 'выбор: ' + word((b.items || []).length, 'вариант', 'варианта', 'вариантов');
    return B[t].name.toLowerCase();
  }
  function tag(b) { return h('span', {class: 'forge-tag', text: tagText(b)}); }
  // пустое ли поле: необязательные (more) показываются, только когда заполнены или когда Мастер их добавил
  function blank(fd, v) {
    var t = fd.t;
    if (v == null || v === '' || v === false) return true;
    if (t === 'one') return String(v) === String(fd.d !== undefined ? fd.d : ((typeof fd.opts === 'string' ? L[fd.opts] : fd.opts)[0] || [''])[0]);
    if (t === 'int') return Number(v) === Number(fd.d !== undefined ? fd.d : fd.lo || 0);
    if (t === 'num') return !v.by && v.col === undefined && v.k === 'n' && !Number(v.plus);
    return Array.isArray(v) && !v.length;
  }
  function drawBlock(ft, b, redrawAll) {
    var spec = B[b.t], added = {};
    fill(spec.fields, b);
    var node = h('div', {class: 'forge-block', 'data-b': b.id});
    function more(rest) {
      return h('div', {class: 'forge-more', role: 'group', 'aria-label': 'Добавить в «' + spec.name + '»'}, rest.map(function (f) {
        return h('button', {type: 'button', class: 'forge-add', onclick: function () {
          added[f.k] = true; draw();
          var el = node.querySelector('[data-f="' + f.k + '"]'), inp = el && el.querySelector('input, select, textarea, button');
          if (inp) inp.focus({preventScroll: true});
        }}, icon('u-plus'), f.label);
      }));
    }
    function draw() {
      var here = spec.fields.filter(function (f) { return shown(f, b); }), hide = function (f) { return f.more && !added[f.k] && blank(f, b[f.k]); }, rest = here.filter(hide);
      node.replaceChildren(
        h('div', {class: 'forge-block-h'}, icon(spec.icon), h('b', {text: spec.name}),
          h('button', {type: 'button', class: 'icon-btn hb-row-x', 'aria-label': 'Копия: ' + spec.name, title: 'Копия', onclick: function () {
            var c = clone(b); c.id = freeId(ft.blocks, 'b'); ft.blocks.splice(ft.blocks.indexOf(b) + 1, 0, c); touch(); redrawAll(); }}, icon('u-copy')),
          h('button', {type: 'button', class: 'icon-btn hb-row-x', 'aria-label': 'Убрать: ' + spec.name, title: 'Убрать', onclick: function () { ft.blocks.splice(ft.blocks.indexOf(b), 1); touch(); redrawAll(); }}, icon('u-trash'))),
        h('div', {class: 'forge-grid'}, here.filter(function (f) { return !hide(f); }).map(function (f) { var c = control(f, spec.fields, b, ft, draw); if (c) c.dataset.f = f.k; return c; })), rest.length ? more(rest) : '');
    }
    draw();
    return node;
  }
  function blocksOf(ft, item) {
    var box = h('div', {class: 'forge-blocks'}), picker = false;
    function draw() {
      box.replaceChildren();
      ft.blocks.forEach(function (b) { box.append(drawBlock(ft, b, draw)); });
      var types = O.blocks.filter(function (b) { return !item || O.in_item.indexOf(b.t) >= 0; });
      box.append(h('button', {type: 'button', class: 'btn btn-ghost btn-small hb-add', 'aria-expanded': String(picker), onclick: function () { picker = !picker; draw(); }}, icon(picker ? 'u-close' : 'u-plus'), picker ? 'Закрыть' : 'Механика'));
      if (picker) box.append(h('div', {class: 'forge-kinds', role: 'group', 'aria-label': 'Какая механика'}, types.map(function (b) {
        return h('button', {type: 'button', class: 'forge-kind', onclick: function () {
          picker = false;
          ft.blocks.push(fill(b.fields, {t: b.t, id: freeId(ft.blocks, 'b')})); touch(); draw();
          var last = box.querySelectorAll(':scope > .forge-block'); last = last[last.length - 1];
          last.scrollIntoView({block: 'center', behavior: 'instant'});
          var f = last.querySelector('input, select, textarea'); if (f) f.focus({preventScroll: true});
        }}, icon(b.icon), h('span', {}, h('b', {text: b.name}), h('small', {text: b.hint})));
      })));
    }
    draw();
    return box;
  }

  // ---------- числа книжного умения и сверка с книгой ----------
  // поля приходят с сервера (turntables/book_numbers.py); в ft.nums лежат все, сервер оставит только отличия от книги
  var same = function (a, b) { return JSON.stringify(a) === JSON.stringify(b); };
  function saysOf(fd, v) { return fd.t === 'six' ? v.join(', ') : fd.t === 'one' ? name1(fd.opts, v).toLowerCase() || 'нет' : plain(v) || 'пусто'; }
  function changedNums(ft) {
    return (NUMS[ft.from] || []).filter(function (fd) { var v = (ft.nums || {})[fd.k]; return v !== undefined && !same(v, fd.d); });
  }
  var flat = function (s) { return String(s || '').replace(/\r/g, '').split('\n').map(function (x) { return x.trim(); }).filter(Boolean).join('\n'); };
  function wasFeat(ft) { return BOOK && ft.from ? BOOK.feats[ft.from] : null; }
  function changedFeat(ft) {
    var b = wasFeat(ft);
    return !!b && (Number(ft.lvl) !== b.lvl || ft.name !== b.name || flat(ft.desc) !== flat(b.desc) || !!ft.econ || !!(ft.blocks || []).length || !!changedNums(ft).length);
  }
  function backBtn(label, onclick, mark) {      // «Как в книге»: видна, только пока есть отличие; mark пересчитывается после каждой правки
    var b = h('button', {type: 'button', class: 'forge-back', 'data-mark': true, onclick: onclick}, icon('u-undo'), label);
    b._mark = function () { b.hidden = !mark(); };
    b._mark();
    return b;
  }
  function marks() { root.querySelectorAll('[data-mark]').forEach(function (n) { n._mark(); }); }
  ['input', 'change', 'click', 'suggest-pick'].forEach(function (ev) { root.addEventListener(ev, function () { setTimeout(marks, 0); }, true); });
  function numsOf(ft) {
    var defs = NUMS[ft.from] || [], box = h('div', {class: 'forge-nums-in'});
    if (!defs.length) return null;
    ft.nums = ft.nums || {};
    function one(fd) {
      var known = ft.nums[fd.k] !== undefined;
      if (!known && fd.d !== null) { ft.nums[fd.k] = clone(fd.d); known = true; }
      if (!known) {
        return field(fd.label, h('button', {type: 'button', class: 'forge-add', 'data-tile': true, onclick: function () { ft.nums[fd.k] = fd.t === 'dice' ? '' : fd.t === 'num' ? {k: 'n', plus: 1} : fd.t === 'one' ? fd.opts[0][0] : 1; touch(); draw(); }}, icon('u-edit'), 'По формуле книги'), {group: true, two: true});
      }
      var node = control(fd, defs, ft.nums, ft, draw);
      if (fd.hint && /99/.test(JSON.stringify(ft.nums[fd.k]))) node.append(h('p', {class: 'f-help', text: fd.hint}));
      node.append(backBtn(fd.d === null ? 'По формуле книги' : 'В книге: ' + saysOf(fd, fd.d), function () {
        if (fd.d === null) delete ft.nums[fd.k]; else ft.nums[fd.k] = clone(fd.d);
        touch(); draw(); }, function () { return !same(ft.nums[fd.k], fd.d); }));
      return node;
    }
    function fold(g, here) {      // часть умения карточкой: название, главное число, «изменено»
      var key = ft.id + '/n/' + g, body = h('div', {class: 'forge-item-body'}), main = h('span', {class: 'forge-tag'}), mark = h('span', {class: 'forge-tag forge-tag-econ', 'data-mark': true, text: 'изменено'});
      var top = here.find(function (fd) { return fd.t === 'dice'; }) || here.find(function (fd) { return fd.t === 'num'; });
      function fillIn() { if (!body.childElementCount) body.append(h('div', {class: 'forge-grid'}, here.map(one))); }
      mark._mark = function () {
        mark.hidden = !here.some(function (fd) { var v = ft.nums[fd.k]; return v !== undefined && !same(v, fd.d); });
        var v = top && (ft.nums[top.k] === undefined ? top.d : ft.nums[top.k]);
        main.textContent = v ? plain(v) : ''; main.hidden = !main.textContent;
      };
      var d = h('details', {class: 'forge-item', open: !!open[key], ontoggle: function () { open[key] = d.open; if (d.open) fillIn(); }},
        h('summary', {}, h('b', {class: 'forge-ft-n', text: g}), h('span', {class: 'forge-tags'}, main, mark)), body);
      if (open[key]) fillIn();
      mark._mark();
      return d;
    }
    function draw() {
      var groups = [], by = {};
      defs.forEach(function (fd) { var g = fd.group || ''; if (!by[g]) { by[g] = []; groups.push(g); } by[g].push(fd); });
      var folded = groups.filter(Boolean).length > 1 && defs.length > 12;          // «Токсичное ремесло»: 12 ядов — карточками, а не лентой
      box.replaceChildren(h('div', {class: 'forge-sub', text: 'Числа'}));
      groups.sort(function (a, b) { return (a ? 1 : 0) - (b ? 1 : 0); }).forEach(function (g) {
        var here = by[g].filter(function (fd) { return shown(fd, ft.nums); });
        if (!here.length) return;
        if (g && folded) { box.append(fold(g, here)); return; }
        if (g) box.append(h('div', {class: 'forge-num-g', text: g}));
        box.append(h('div', {class: 'forge-grid'}, here.map(one)));
      });
      var note = h('p', {class: 'f-help', 'data-mark': true, text: 'В тексте умения числа остались прежними: поправьте их ниже.'}), b = wasFeat(ft);
      note._mark = function () { note.hidden = !b || !changedNums(ft).length || flat(ft.desc) !== flat(b.desc); };
      note._mark(); box.append(note);
    }
    draw();
    return box;
  }
  function goneFeats() {            // убранные книжные умения: видны, пока их нет в форме
    if (!BOOK) return null;
    var refs = Object.keys(BOOK.feats).filter(function (r) { return !st.feats.some(function (f) { return f.from === r; }); });
    return refs.length ? h('div', {class: 'forge-gone'}, h('span', {text: 'Убраны:'}), refs.map(function (r) {
      return h('button', {type: 'button', class: 'forge-add', onclick: function () { var f = addFeat(BOOK.feats[r].lvl, Object.assign({from: r}, clone(BOOK.feats[r]))); touch(); render('#forge-at-' + f.id); }}, icon('u-undo'), BOOK.feats[r].name);
    })) : null;
  }
  var SETS = ['main', 'saves', 'fixed', 'skill_list', 'mc_req', 'mc_fixed'];
  function cardBack(keys) {         // то же у карточки класса: кость хитов, владения, магия…
    if (!BOOK) return null;
    var off = function (k) { var a = st[k], b = BOOK.top[k]; return SETS.indexOf(k) >= 0 ? !same(a.slice().sort(), b.slice().sort()) : typeof a === 'string' ? flat(a) !== flat(b) : !same(a, b); };
    return backBtn('Как в книге', function () { syncs = []; keys.forEach(function (k) { st[k] = clone(BOOK.top[k]); }); ownCounts = false; touch(); render(); }, function () { return keys.some(off); });
  }

  // ---------- умения лесенкой ----------
  var LEVELS = [];
  for (var i = 1; i <= 20; i++) LEVELS.push([String(i), String(i)]);
  function fromText(ref) {
    var x = O.features.filter(function (f) { return f.id === ref; })[0];
    return x ? (O.classes.filter(function (c) { return c.id === x.cls; })[0] || {}).name + (x.sub ? ', ' + x.sub : '') + ', ' + x.lvl + ' уровень: «' + x.name + '»' : ref;
  }
  function drawFeat(ft) {
    ft.blocks = ft.blocks || [];
    var title = h('b', {class: 'forge-ft-n', text: ft.name || 'Новое умение'});
    var tags = h('span', {class: 'forge-tags'});
    function retag() {
      var list = [];
      if (ft.econ) list.push(h('span', {class: 'forge-tag forge-tag-econ', text: name1(O.econ, ft.econ).toLowerCase()}));
      if (BOOK && !wasFeat(ft)) list.push(h('span', {class: 'forge-tag forge-tag-econ', text: 'новое'}));
      if (changedFeat(ft)) list.push(h('span', {class: 'forge-tag forge-tag-econ', text: 'изменено'}));
      if (ft.from && !wasFeat(ft)) list.push(h('span', {class: 'forge-tag forge-tag-book', text: 'из книги'}));
      changedNums(ft).slice(0, 3).forEach(function (fd) { list.push(h('span', {class: 'forge-tag', text: fd.label.toLowerCase() + ': ' + saysOf(fd, ft.nums[fd.k])})); });
      ft.blocks.forEach(function (b) { list.push(tag(b)); });
      if (errs[ft.id]) list.unshift(h('span', {class: 'forge-tag forge-tag-err', text: 'исправить'}));
      if (!list.length && !wasFeat(ft)) list.push(h('span', {class: 'forge-tag', text: 'только текст'}));
      tags.replaceChildren.apply(tags, list);
    }
    var lv = {v: String(ft.lvl)}, body = h('div', {class: 'forge-ft-body'});
    var d = h('details', {class: 'forge-ft', id: 'forge-at-' + ft.id, open: !!open[ft.id], ontoggle: function () {
      if (d.open && !open[ft.id] && ft.lvl !== look.level) setLevel(ft.lvl);          // открыли умение 9 уровня — справа лист на 9 уровне
      open[ft.id] = d.open; if (d.open && !body.childElementCount) build(); else if (!d.open) retag(); }},
      h('summary', {}, title, tags), body);
    function build() {
      body.replaceChildren();
      add(body, [errBox(ft.id),
        h('div', {class: 'forge-grid forge-top'},
          field('Название', text(ft, 'name', {max: 80, after: function (v) { title.textContent = v || 'Новое умение'; }}), {two: true}),
          field('Уровень', sel(lv, 'v', LEVELS, function (v) { ft.lvl = Number(v); render('#forge-at-' + ft.id); })),
          field('Применение', sel(ft, 'econ', O.econ))),
        ft.from && !wasFeat(ft) ? h('p', {class: 'forge-from'}, icon('u-book'), h('span', {text: 'Механика из книги: ' + fromText(ft.from)}), h('button', {type: 'button', class: 'btn btn-ghost btn-small', onclick: function () { ft.from = ''; ft.nums = {}; touch(); build(); }}, 'Убрать')) : null,
        numsOf(ft), field('Текст для игрока', area(ft, 'desc', 5)), h('div', {class: 'forge-sub', text: ft.from ? 'Добавить к механике книги' : 'Сайт сделает сам'}), blocksOf(ft),
        h('div', {class: 'forge-ft-acts'},
          wasFeat(ft) ? backBtn('Как в книге', function () { Object.assign(ft, clone(wasFeat(ft)), {econ: '', blocks: [], nums: {}}); touch(); render('#forge-at-' + ft.id); }, function () { return changedFeat(ft); }) : null,
          h('button', {type: 'button', class: 'btn btn-ghost btn-small', onclick: function () {
            var c = clone(ft); c.id = freeId(st.feats, 'u'); c.name = (c.name || 'Умение') + ' (копия)'; if (wasFeat(c)) { c.from = ''; c.nums = {}; } open[c.id] = true; st.feats.push(c); touch(); render('#forge-at-' + c.id); }}, icon('u-copy'), 'Копия'),
          h('button', {type: 'button', class: 'btn btn-ghost btn-small', onclick: function () { st.feats.splice(st.feats.indexOf(ft), 1); touch(); render(); if (!wasFeat(ft)) undo(ft); }}, icon('u-trash'), 'Убрать умение'))]);
    }
    if (open[ft.id]) build();
    retag();
    return d;
  }
  function undo(ft) {
    var bar = h('p', {class: 'forge-undo', role: 'status'}, 'Умение «' + (ft.name || 'без названия') + '» убрано.', h('button', {type: 'button', class: 'btn btn-ghost btn-small', onclick: function () { st.feats.push(ft); touch(); render('#forge-at-' + ft.id); }}, icon('u-undo'), 'Вернуть'));
    var at = document.getElementById('forge-at-feats');
    at.querySelector('.hb-card-head').after(bar);
  }
  function addFeat(lvl, v) {
    var ft = Object.assign({id: freeId(st.feats, 'u'), lvl: lvl, name: '', desc: '', econ: '', from: '', blocks: [], nums: {}}, v || {});
    ft.id = freeId(st.feats, 'u'); st.feats.push(ft);
    var res = (ft.blocks || []).filter(function (b) { return b.t === 'res'; })[0];
    (ft.blocks || []).forEach(function (b) { if (b.use === '@') b.use = res ? ft.id + '.' + res.id : ''; });       // разбор текста: «тратит счётчик этого же умения»
    return ft;
  }
  function firstLevel() {
    var c = O.classes.filter(function (x) { return x.id === st.cls; })[0];
    return st.feats.length ? Math.max.apply(null, st.feats.map(function (f) { return f.lvl; })) : KIND === 'class' ? 1 : c ? c.sub_level : 3;
  }
  function featsCard() {
    var by = {}, box = h('div', {class: 'forge-ladder'});
    st.feats.forEach(function (f) { (by[f.lvl] = by[f.lvl] || []).push(f); });
    Object.keys(by).map(Number).sort(function (a, b) { return a - b; }).forEach(function (lv) {
      box.append(h('div', {class: 'forge-rung'}, h('div', {class: 'forge-lv'}, h('b', {text: lv}), h('span', {text: 'ур.'})), h('div', {class: 'forge-rung-list'}, by[lv].map(drawFeat))));
    });
    return card('Умения', [st.feats.length ? box : h('p', {class: 'muted', text: 'Умений пока нет.'}), goneFeats(),
      h('div', {class: 'hb-adds'},
        h('button', {type: 'button', class: 'btn btn-ghost', onclick: function () { var f = addFeat(firstLevel()); open[f.id] = true; touch(); render('#forge-at-' + f.id, true); }}, icon('u-plus'), 'Умение'),
        h('button', {type: 'button', class: 'btn btn-ghost', onclick: bookDialog}, icon('u-book'), 'Взять из книги'),
        h('button', {type: 'button', class: 'btn btn-ghost', onclick: pasteDialog}, icon('u-copy'), 'Вставить из текста'))], {f: 'feats'});
  }

  // ---------- карточки ----------
  function card(title, body, o) {
    o = o || {};
    return h('section', {class: 'card hb-card', id: o.f ? 'forge-at-' + o.f : null}, h('div', {class: 'hb-card-head'}, h('h2', {class: 'card-title', text: title}), o.side || null), o.f ? errBox(o.f) : null, body);
  }
  var grid = function () { return h('div', {class: 'forge-grid'}, [].slice.call(arguments)); };
  var top3 = function () { var g = grid.apply(null, arguments); g.classList.add('forge-top'); return g; };          // название и два коротких — одной строкой
  function baseCard() {
    var name = field('Название', text(st, 'name', {max: 60}), {f: 'name', two: true});
    if (KIND === 'subclass') {
      var cls = O.classes.filter(function (c) { return !c.off || c.id === st.cls; }).map(function (c) { return [c.id, c.name + (c.own ? ' (свой)' : '')]; });
      return card('Основное', [top3(name, BOOK ? null : field('Класс', sel(st, 'cls', cls, function () { render(); }), {f: 'cls'}), field('Сл умений от', sel(st, 'dc', [['', 'Как у класса']].concat(AB)))),
        field('Описание', area(st, 'desc', 3))], {side: cardBack(['name', 'desc', 'dc'])});
    }
    var hd = {v: String(st.hit_die)};
    return card('Основное', [top3(name, field('Кость хитов', sel(hd, 'v', [4, 6, 8, 10, 12, 20].map(function (n) { return [String(n), 'к' + n]; }), function (v) { st.hit_die = Number(v); })),
        field('Сл умений от', sel(st, 'dc', [['', 'Главной характеристики']].concat(AB)), {two: true})),
      field('Знак', icons(), {group: true}), field('Описание', area(st, 'desc', 3)),
      field('Главная характеристика', chips(st, 'main', AB, 'Главная характеристика'), {f: 'main', group: true}), field('Владеет спасбросками', chips(st, 'saves', AB, 'Владеет спасбросками'), {f: 'saves', group: true})], {side: cardBack(['name', 'icon', 'desc', 'dc', 'main', 'hit_die', 'saves'])});
  }
  function icons() {
    var g = h('div', {class: 'forge-icons', role: 'group', 'aria-label': 'Знак класса'});
    O.icons.forEach(function (id) {
      g.append(h('button', {type: 'button', class: 'forge-icon', 'aria-pressed': String(st.icon === id), 'aria-label': 'Знак ' + (O.icons.indexOf(id) + 1), onclick: function (e) {
        st.icon = id; touch(); g.querySelectorAll('button').forEach(function (b) { b.setAttribute('aria-pressed', String(b === e.currentTarget)); }); }}, icon(id)));
    });
    return g;
  }
  function pickFixed(ids, label) {
    var part = {v: st.fixed.filter(function (x) { return ids.some(function (i) { return i[0] === x; }); })}, all = ids.map(function (i) { return i[0]; });
    return field(label, chips(part, 'v', ids, label, function () { st.fixed = part.v.concat(st.fixed.filter(function (x) { return all.indexOf(x) < 0; })); }), {group: true});
  }
  var ARMOR = [['armor:light', 'Лёгкие'], ['armor:medium', 'Средние'], ['armor:heavy', 'Тяжёлые'], ['armor:shield', 'Щиты']], ARMS = [['weapon:simple', 'Простое'], ['weapon:martial', 'Воинское']];
  function profCard() {
    var main = ARMOR.concat(ARMS).map(function (x) { return x[0]; }), rest = {v: st.fixed.filter(function (x) { return main.indexOf(x) < 0; })};
    var more = tokens(rest, 'v', 'forge-profs', profItems(), {name: profName, aria: 'Отдельное оружие, инструменты, языки'});
    var sync = function () { st.fixed = st.fixed.filter(function (x) { return main.indexOf(x) >= 0; }).concat(rest.v); };
    more.addEventListener('click', sync); more.addEventListener('suggest-pick', function () { setTimeout(sync, 0); }, true); more.addEventListener('change', function () { setTimeout(sync, 0); });
    syncs = [sync];
    return card('Владения', [h('div', {class: 'forge-half'}, pickFixed(ARMOR, 'Доспехи'), pickFixed(ARMS, 'Оружие')), field('Отдельное оружие, инструменты, языки', more),
      field('На выбор игрока', choiceRows(), {group: true}),
      grid(field('Навыков на выбор', int(st, 'skill_count', {lo: 0, hi: 18}))), field('Из каких навыков', chips(st, 'skill_list', O.skills, 'Навыки класса'), {f: 'skill_list', group: true}),
      field('Стартовое снаряжение', area(st, 'equipment', 2, {ph: 'Два коротких меча, кожаный доспех, набор путешественника'}), {help: BOOK ? 'Наборы на выбор при создании героя остаются книжными.' : null})], {side: cardBack(['fixed', 'choices', 'skill_count', 'skill_list', 'equipment'])});
  }
  var syncs = [];
  function choiceRows() {
    var box = h('div', {class: 'forge-rows'});
    st.choices.forEach(function (c, i) {
      box.append(h('div', {class: 'forge-line'}, h('div', {class: 'forge-line-f'}, field('Сколько', int(c, 'n', {lo: 1, hi: 8})), field('Из чего', profs(c, 'pool', 'Из чего выбирать', true), {two: true})),
        h('button', {type: 'button', class: 'icon-btn hb-row-x', 'aria-label': 'Убрать выбор ' + (i + 1), title: 'Убрать', onclick: function () { st.choices.splice(i, 1); touch(); render(); }}, icon('u-trash'))));
    });
    box.append(h('button', {type: 'button', class: 'btn btn-ghost btn-small hb-add', onclick: function () { st.choices.push({n: 1, pool: []}); touch(); render(); }}, icon('u-plus'), 'Выбор владения'));
    return box;
  }
  var ownCounts = false;          // «Числа как у: Свои» — ступени показаны, даже если совпали с книжными
  function magicCard() {
    var m = st.magic, sub = KIND === 'subclass', cls = O.classes.filter(function (c) { return c.id === st.cls; })[0];
    if (sub && cls && cls.magic && m.kind === 'none') return null;           // магия уже есть у класса
    var body = [sub ? field('Ячейки заклинаний', seg(m, 'kind', O.sub_magic, function () { render(); }, 'Ячейки заклинаний'), {group: true}) : grid(field('Ячейки заклинаний', sel(m, 'kind', O.magic, function () { render(); }), {two: true}))];
    if (m.kind !== 'none') {
      var asBook = !ownCounts && O.counts.filter(function (c) { return JSON.stringify(c[2]) === JSON.stringify(m.cantrips) && (m.prep !== 'known' || JSON.stringify(c[3]) === JSON.stringify(m.known)) && (c[2].by.length || c[3].by.length); })[0];
      var like = {v: asBook ? asBook[0] : ''}, one = {v: m.lists[0] || ''};
      body.push(grid(field('Базовая характеристика', sel(m, 'ability', AB)), sub ? field('Список заклинаний', sel(one, 'v', [['', 'Выберите']].concat(L.casters), function (v) { m.lists = v ? [v] : []; })) : null,
        field('Заклинания', sel(m, 'prep', sub ? O.sub_prep : O.prep, function () { render(); }), {two: true}),
        field('Числа как у', sel(like, 'v', [['', 'Свои']].concat(O.counts.map(function (c) { return [c[0], c[1]]; })), function (v) {
          var c = O.counts.filter(function (x) { return x[0] === v; })[0];
          ownCounts = !c;
          if (!c) return render();
          m.cantrips = clone(c[2]); if (c[3].by.length) m.known = clone(c[3]); touch(); render(); }))));
      if (m.kind === 'own') body.push(field('Ячейки по кругам', steps(m, 'slots', false, '4/3/2'), {group: true, help: '4/3/2 — четыре ячейки 1 круга, три 2 круга, две 3 круга.'}));
      if (!asBook) body.push(field('Заговоров', steps(m, 'cantrips', true, '2'), {group: true}));
      if (!asBook && m.prep === 'known') body.push(field('Знает заклинаний', steps(m, 'known', true, '4'), {group: true}));
      if (!sub) body.push(field('Чьи списки заклинаний', chips(m, 'lists', L.casters, 'Чьи списки'), {group: true}));
      body.push(field('Только школы (пусто — любые)', chips(m, 'schools', L.schools, 'Школы'), {group: true}));
      if (!sub) body.push(h('div', {class: 'forge-half'}, field('Добавить в список', tokens(m, 'add', 'forge-spells', spellItems, {aria: 'Добавить заклинание'})), field('Убрать из списка', tokens(m, 'drop', 'forge-spells', spellItems, {aria: 'Убрать заклинание'}))));
    }
    return card('Магия', body, {f: 'magic', side: cardBack(['magic'])});
  }
  function subCard() {
    var names = {}, items = [];
    O.classes.forEach(function (c) { if (!c.own) c.subs.forEach(function (s) { var id = c.id + '/' + s[0]; names[id] = s[1]; items.push({v: s[1], h: c.name, id: id}); }); });
    var lv = {v: String(st.sub_level)}, asi = {v: st.asi.map(String)};
    return card('Подклассы и уровни', [grid(field('Как называется подкласс', text(st, 'sub_label', {max: 60}), {two: true}), field('Выбирают на уровне', sel(lv, 'v', LEVELS, function (v) { st.sub_level = Number(v); }))),
      BOOK ? null : field('Подойдут книжные подклассы', tokens(st, 'borrow', 'forge-subs', function () { return items; }, {name: function (v) { return names[v] || v; }, aria: 'Книжный подкласс'}), {f: 'borrow'}),
      field('Увеличение характеристик на уровнях', chips(asi, 'v', LEVELS, 'Уровни увеличения характеристик', function () { st.asi = asi.v.map(Number); }), {group: true})], {side: cardBack(['sub_label', 'sub_level', 'asi'])});
  }
  function mcCard() {
    return card('Мультикласс', [h('div', {class: 'forge-half'},
        field('Нужны 13 в характеристиках', chips(st, 'mc_req', AB, 'Требование мультикласса'), {group: true, help: 'Пусто — главная характеристика.'}),
        h('div', {class: 'hb-f'}, check(st, 'mc_any', 'Хватит любой из них'))),
      field('Владения, если класс второй', profs(st, 'mc_fixed', 'Владения второго класса')), grid(field('Навыков на выбор', int(st, 'mc_skills', {lo: 0, hi: 6})))], {side: cardBack(['mc_req', 'mc_any', 'mc_fixed', 'mc_skills'])});
  }
  function tableCard() {
    var cols = st.cols, by = {};
    st.feats.forEach(function (f) { (by[f.lvl] = by[f.lvl] || []).push(f); });
    var addCol = h('button', {type: 'button', class: 'btn btn-ghost btn-small', onclick: function () { cols.push({name: '', vals: new Array(20).fill('')}); touch(); render('#forge-at-cols [data-last-col]', true); }}, icon('u-plus'), 'Столбец');
    if (KIND === 'subclass' && !cols.length) return card('Растущие числа', h('p', {class: 'muted', text: 'Кости и счётчики, которые растут с уровнем. Одну величину можно использовать в нескольких умениях.'}), {f: 'cols', side: addCol});
    var head = h('tr', {}, h('th', {text: 'Ур.'}), h('th', {text: 'БМ'}), h('th', {text: 'Умения'}), cols.map(function (c, i) {
      return h('th', {class: 'forge-col'}, h('span', {class: 'forge-col-h'}, h('input', {type: 'text', value: c.name, maxlength: 40, placeholder: 'Название', 'aria-label': 'Название столбца', 'data-last-col': i === cols.length - 1,
        oninput: function (e) { renameCol(c.name, e.target.value); c.name = e.target.value; touch(); }}), h('button', {type: 'button', class: 'chip-x', 'aria-label': 'Убрать столбец', onclick: function () { cols.splice(i, 1); touch(); render(); }}, '×')));
    }));
    var rows = LEVELS.map(function (l) {
      var n = Number(l[0]), list = (by[n] || []).map(function (f) { return h('button', {type: 'button', class: 'forge-tag forge-tag-econ', onclick: function () { open[f.id] = true; render('#forge-at-' + f.id); }}, f.name || 'Без названия'); });
      if (KIND === 'class' && st.asi.indexOf(n) >= 0) list.push(h('span', {class: 'forge-tag', text: 'увеличение характеристик'}));
      if (KIND === 'class' && st.sub_level === n) list.push(h('span', {class: 'forge-tag', text: st.sub_label || 'подкласс'}));
      return h('tr', {}, h('th', {scope: 'row', text: l[0]}), h('td', {text: '+' + (2 + Math.floor((n - 1) / 4))}), h('td', {}, h('span', {class: 'forge-tags'}, list)), cols.map(function (c) {
        return h('td', {class: 'forge-col'}, h('input', {type: 'text', class: 'forge-cell', value: n > 1 && c.vals[n - 1] === c.vals[n - 2] ? '' : c.vals[n - 1], placeholder: above(c, n) || '—', maxlength: 20, 'aria-label': (c.name || 'Столбец') + ', ' + n + ' уровень',
          oninput: function (e) { c.vals[n - 1] = e.target.value; for (var j = n; j < 20 && !filled(c, j); j++) c.vals[j] = e.target.value || above(c, n); touch(); },
          onchange: function () { render(); }}));
      }));
    });
    return card(KIND === 'class' ? 'Таблица уровней' : 'Растущие числа', [h('p', {class: 'hb-card-lead', text: 'Заполняйте только уровни, где значение меняется.'}), h('div', {class: 'forge-tablebox'}, h('table', {class: 'forge-table'}, h('thead', {}, head), h('tbody', {}, rows)))], {f: 'cols', side: addCol});
  }
  function above(c, n) { for (var j = n - 2; j >= 0; j--) if (c.vals[j]) return c.vals[j]; return ''; }
  function filled(c, j) { return c.vals[j] && c.vals[j] !== c.vals[j - 1]; }
  function renameCol(was, now) {          // кирпичи ссылаются на столбец по названию
    (function walk(x) { if (x && typeof x === 'object') { if (x.col === was && was) x.col = now; Object.keys(x).forEach(function (k) { walk(x[k]); }); } })(st.feats);
  }

  // ---------- окна ----------
  function dialog(title, body, foot, cls) {
    var d = h('dialog', {class: 'modal forge-dlg hb-tiles ' + (cls || ''), 'aria-label': title}, h('div', {class: 'forge-dlg-h'}, h('h2', {text: title}), h('button', {type: 'button', class: 'icon-btn', 'aria-label': 'Закрыть', onclick: function () { d.close(); }}, icon('u-close'))), body, foot);
    d.addEventListener('close', function () { d.remove(); });
    document.body.append(d); d.showModal();
    return d;
  }
  function ask(url, body) {
    var f = new URLSearchParams({csrf_token: csrf, body: JSON.stringify(body)});
    return fetch(url, {method: 'POST', body: f, headers: {'X-Requested-With': 'fetch'}}).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
  }
  function bookDialog() {
    var got = {}, q = {v: '', cls: KIND === 'subclass' ? (O.classes.some(function (c) { return c.id === st.cls && !c.own; }) ? st.cls : '') : st.like}, list = h('div', {class: 'forge-pick'});
    var go = h('button', {type: 'button', class: 'btn', disabled: true, onclick: function () {
      ask(init.urls.take, {refs: Object.keys(got)}).then(function (r) { Object.assign(NUMS, r.nums); r.feats.forEach(function (f) { addFeat(f.lvl, f); }); touch(); d.close(); render('#forge-at-feats'); }).catch(function () { go.textContent = 'Не вышло, ещё раз'; });
    }}, 'Взять');
    function draw() {
      var n = low(q.v), rows = O.features.filter(function (f) { return (!q.cls || f.cls === q.cls) && (!n || low(f.name).indexOf(n) >= 0 || low(f.sub).indexOf(n) >= 0); });
      list.replaceChildren.apply(list, rows.slice(0, 80).map(function (f) {
        var id = nid(), c = O.classes.filter(function (x) { return x.id === f.cls; })[0];
        return h('label', {class: 'check forge-pick-row', for: id}, h('input', {type: 'checkbox', id: id, checked: !!got[f.id], onchange: function (e) {
          if (e.target.checked) got[f.id] = 1; else delete got[f.id];
          var k = Object.keys(got).length; go.disabled = !k; go.textContent = k ? 'Взять: ' + k : 'Взять'; }}),
          h('span', {}, h('b', {text: f.name}), h('small', {text: [f.lvl + ' ур.', c.name, f.sub, f.does ? 'с механикой' : 'только текст'].filter(Boolean).join(' · ')})));
      }));
      if (!rows.length) list.append(h('p', {class: 'muted', text: 'Ничего не нашлось.'}));
      else if (rows.length > 80) list.append(h('p', {class: 'muted', text: 'И ещё ' + (rows.length - 80) + ': уточните поиск.'}));
    }
    var s = h('input', {type: 'search', id: nid(), placeholder: 'Скрытая атака', autocomplete: 'off', oninput: function (e) { q.v = e.target.value; draw(); }});
    var d = dialog('Взять из книги', [grid(field('Умение или подкласс', s, {two: true}), field('Класс', sel(q, 'cls', [['', 'Все']].concat(O.classes.filter(function (c) { return !c.own; }).map(function (c) { return [c.id, c.name]; })), draw))), list],
      h('div', {class: 'forge-dlg-f'}, go), 'forge-dlg-book');
    draw(); dirty = dirty || false;
  }
  function pasteDialog() {
    var src = {v: ''}, out = h('div', {class: 'forge-pick'}), found = null, skip = {}, again = h('button', {type: 'button', class: 'btn btn-ghost', hidden: true, onclick: function () { found = null; skip = {}; step(); }}, 'Изменить текст');
    var ta = h('textarea', {id: nid(), rows: 9, maxlength: 60000, placeholder: 'Скопируйте описание класса или подкласса целиком, с заголовками умений.', oninput: function (e) { src.v = e.target.value; go.disabled = !src.v.trim(); found = null; go.textContent = 'Разобрать'; out.replaceChildren(); }});
    var go = h('button', {type: 'button', class: 'btn', disabled: true, onclick: function () {
      if (!found) {
        go.setAttribute('aria-busy', 'true');
        ask(init.urls.parse, {text: src.v}).then(function (r) { found = r; go.removeAttribute('aria-busy'); step(); draw(); }).catch(function () { go.removeAttribute('aria-busy'); go.textContent = 'Не вышло, ещё раз'; });
        return;
      }
      var first = null;
      found.feats.forEach(function (f, i) { if (!skip[i]) { var x = addFeat(f.lvl, f); open[x.id] = false; first = first || x; } });
      if (found.name && !st.name) st.name = found.name;
      if (found.desc && !st.desc) st.desc = found.desc;
      if (KIND === 'subclass' && found.cls && st.feats.length === found.feats.filter(function (_, i) { return !skip[i]; }).length) st.cls = found.cls;
      touch(); d.close(); render('#forge-at-feats');
    }}, 'Разобрать');
    function count() { var n = found.feats.filter(function (_, i) { return !skip[i]; }).length; go.disabled = !n; go.textContent = n ? 'Добавить: ' + word(n, 'умение', 'умения', 'умений') : 'Добавить'; }
    function draw() {
      out.replaceChildren();
      if (!found.feats.length) { out.append(h('p', {class: 'field-err', text: 'Умений не нашлось. Нужны заголовки с уровнем: «Луч света, 3-й уровень» или «3-й уровень: Луч света».'})); go.disabled = true; return; }
      found.feats.forEach(function (f, i) {
        var id = nid();
        out.append(h('label', {class: 'check forge-pick-row', for: id}, h('input', {type: 'checkbox', id: id, checked: true, onchange: function (e) { skip[i] = !e.target.checked; count(); }}),
          h('span', {}, h('b', {text: f.lvl + ' ур. ' + f.name}), h('span', {class: 'forge-tags'}, f.blocks.length ? f.blocks.map(function (b) { return tag(fill(B[b.t].fields, clone(b))); }) : h('span', {class: 'forge-tag', text: 'только текст'})))));
      });
      out.append(h('p', {class: 'muted', text: 'Механику сайт угадал по тексту: проверьте каждое умение.'}));
      count();
    }
    var box = field('Текст', ta);
    function step() {            // сначала текст, потом — что из него вышло
      box.hidden = !!found; again.hidden = !found; out.replaceChildren();
      if (!found) { go.textContent = 'Разобрать'; go.disabled = !src.v.trim(); }
    }
    var d = dialog('Вставить из текста', [box, out], h('div', {class: 'forge-dlg-f'}, again, go));
    ta.focus();
  }

  // ---------- «Как увидит игрок» ----------
  var look = {level: KIND === 'class' ? 1 : (O.classes.filter(function (c) { return c.id === st.cls; })[0] || {sub_level: 3}).sub_level, hero: '', data: null, errors: []}, timer = 0, ticket = 0;
  function lookSoon() { clearTimeout(timer); timer = setTimeout(loadLook, 450); }
  function loadLook() {
    var my = ++ticket;
    syncs.forEach(function (f) { f(); });
    side.setAttribute('aria-busy', 'true');
    ask(init.urls.look, {kind: KIND, v: st, rid: init.owner, level: look.level, hero: look.hero}).then(function (r) {
      if (my !== ticket) return;
      look.data = r.look || look.data; look.errors = r.errors || []; look.fail = !r.ok; side.removeAttribute('aria-busy'); drawLook();
    }).catch(function () { if (my === ticket) { side.removeAttribute('aria-busy'); look.fail = true; drawLook(); } });
  }
  function setLevel(n) { look.level = Math.max(1, Math.min(20, n)); drawLook(); clearTimeout(timer); timer = setTimeout(loadLook, 120); }
  var moreText = {};
  function drawLook() {
    var x = look.data, box = [];
    box.push(h('div', {class: 'forge-stepper'}, h('button', {type: 'button', class: 'icon-btn', 'aria-label': 'Уровень ниже', disabled: look.level < 2, onclick: function () { setLevel(look.level - 1); }}, icon('u-minus')),
      h('span', {'aria-live': 'polite'}, h('b', {text: look.level + ' уровень'}), x ? h('small', {text: x.title.split(',')[0] + (x.sub ? ', ' + x.sub : '')}) : null),
      h('button', {type: 'button', class: 'icon-btn', 'aria-label': 'Уровень выше', disabled: look.level > 19, onclick: function () { setLevel(look.level + 1); }}, icon('u-plus'))));
    if (init.heroes.length) box.push(field('Примерить на героя', sel(look, 'hero', [['', 'Образец']].concat(init.heroes), loadLook)));
    if (look.errors.length) box.push(h('div', {class: 'forge-todo'}, h('b', {text: 'Осталось исправить: ' + look.errors.length}), h('ul', {}, look.errors.slice(0, 5).map(function (e) {
      return h('li', {}, h('button', {type: 'button', class: 'forge-link', onclick: function () { goTo(e.at); }}, e.text)); }))));
    if (x) {
      box.push(h('dl', {class: 'forge-nums'}, x.nums.map(function (n) { return h('div', {}, h('dt', {text: n[0]}), h('dd', {text: n[1]})); })));
      if (x.slots.length || x.pact) box.push(h('p', {class: 'forge-slots'}, h('b', {text: 'Ячейки: '}), x.pact ? x.pact[0] + ' по ' + x.pact[1] + ' кругу' : x.slots.map(function (n, i) { return (i + 1) + ' круг ×' + n; }).join(', ')));
      if (x.table.length) box.push(h('dl', {class: 'forge-grow-list'}, x.table.map(function (r) { return h('div', {}, h('dt', {text: r[0]}), h('dd', {text: r[1]})); })));
      x.feats.slice().reverse().forEach(function (f) {
        box.push(h('div', {class: 'forge-seen' + (f.new ? ' is-new' : '')}, h('div', {class: 'forge-seen-h'}, h('b', {text: f.name}), f.new ? h('span', {class: 'forge-tag forge-tag-econ', text: 'новое'}) : null, f.econ ? h('span', {class: 'forge-tag', text: f.econ}) : null),
          f.res.map(function (r) { return h('p', {class: 'forge-dots'}, r.max <= 10 ? h('span', {'aria-hidden': 'true'}, new Array(r.max + 1).join('●')) : null, ' ' + r.name + ': ' + r.max + ', ' + r.reset.toLowerCase()); }),
          f.does.map(function (t) { return h('p', {text: t}); }), f.pick.length ? h('p', {text: 'Выбрано: ' + f.pick.join(', ')}) : null, !f.does.length && !f.res.length ? h('p', {class: 'forge-desc', text: f.desc}) : null));
      });
      if (x.waiting.length) box.push(h('p', {class: 'muted', text: 'Игрок выберет: ' + x.waiting.join(', ')}));
    } else box.push(h('p', {class: 'muted', text: look.fail ? 'Не посчиталось: заполните название и умения.' : 'Считаю…'}));
    side.querySelector('[data-look]').replaceChildren.apply(side.querySelector('[data-look]'), box);
  }
  function goTo(at) {
    if (/^u\d+$/.test(at)) open[at] = true;
    if (at) render('#forge-at-' + at);
  }

  // ---------- сборка ----------
  function render(to, focus) {
    var y = window.scrollY;
    syncs.forEach(function (f) { f(); }); syncs = [];
    root.replaceChildren.apply(root, (KIND === 'class' ? [baseCard(), profCard(), magicCard(), featsCard(), tableCard(), subCard(), mcCard()] : [baseCard(), featsCard(), magicCard(), tableCard()]).filter(Boolean));
    var t = to && document.querySelector(to);
    if (!t) { window.scrollTo(0, y); return; }
    t.scrollIntoView({block: 'nearest', behavior: 'instant'});
    if (t.getBoundingClientRect().top < 80) window.scrollBy({top: t.getBoundingClientRect().top - 90, behavior: 'instant'});
    var f = focus && (t.matches('input') ? t : t.querySelector('input, textarea'));
    if (f) f.focus({preventScroll: true});
  }
  Object.keys(errs).forEach(function (k) { if (/^u\d+$/.test(k)) open[k] = true; });
  render(); drawLook(); loadLook();
  document.querySelectorAll('[data-forge-goto]').forEach(function (a) { a.addEventListener('click', function (e) { e.preventDefault(); goTo(a.dataset.forgeGoto); }); });
  var top = document.querySelector('[data-forge-errs]');
  if (top) { top.focus(); dirty = true; }
  form.addEventListener('submit', function () {
    syncs.forEach(function (f) { f(); });
    document.getElementById('forge-data').value = JSON.stringify(st); dirty = false;
  });
  form.addEventListener('keydown', function (e) { if (e.key === 'Enter' && e.target.matches('input')) e.preventDefault(); });       // Enter в поле не сохраняет недописанное
  window.addEventListener('beforeunload', function (e) { if (dirty) { e.preventDefault(); e.returnValue = ''; } });
})();
