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
  // field(подпись, элемент, {f: поле для «↺» и ошибок, help, wide, cls})
  function field(label, control, o) {
    o = o || {};
    var id = control.id || (control.querySelector && (control.querySelector('input, textarea, select') || {}).id) || '';
    var labEl = id ? h('label', {for: id, text: label}) : h('span', {class: 'hb-lab-t', text: label});
    return h('div', {class: 'hb-f' + (o.wide ? ' hb-wide' : '') + (o.cls ? ' ' + o.cls : ''), id: o.f ? 'hb-f-' + o.f : null},
      h('div', {class: 'hb-lab'}, labEl, o.f ? rev(o.f) : null),
      control,
      o.help ? h('p', {class: 'f-help', text: o.help}) : null,
      o.f ? errBox(o.f) : null);
  }
  function inp(obj, key, o) {
    o = o || {};
    // o.zb — 0 показывается пустым полем с подсказкой (o.ph): «как у расы», «нет»
    var n = h('input', {id: nid(), type: o.num ? 'number' : 'text', value: obj[key] == null || (o.zb && !obj[key]) ? '' : obj[key], inputmode: o.num ? 'numeric' : null,
      min: o.min, max: o.max, step: o.step, maxlength: o.max && !o.num ? o.max : (o.num ? null : 200), placeholder: o.ph,
      'aria-invalid': o.f && errs[o.f] ? 'true' : null, 'data-suggest': o.suggest ? 'k' : null, 'data-suggest-list': o.suggest || null,
      'data-suggest-typed': o.suggest ? true : null, autocomplete: 'off', class: o.cls,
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
    options.forEach(function (op) {
      var v = Array.isArray(op) ? op[0] : op, t = Array.isArray(op) ? op[1] : op;
      s.append(h('option', {value: v, selected: String(obj[key]) === String(v)}, t));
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
    var input = h('input', {id: nid(), type: 'text', class: 'hb-tok-in', autocomplete: 'off', placeholder: o.ph || 'Начните вводить название…',
      'data-suggest': 'k', 'data-suggest-list': tokenList(kinds, o.groups), 'data-suggest-max': '12',
      'aria-label': o.label || 'Добавить'});
    input.addEventListener('suggest-pick', function (e) {
      var id = e.detail && e.detail.id;
      setTimeout(function () { input.value = ''; }, 0);
      if (!id || obj[key].indexOf(id) >= 0) return;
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
  function asiBox(obj) {
    obj.asi = obj.asi || {};
    return h('div', {class: 'hb-abils'}, ABS.map(function (a) {
      var n = inp(obj.asi, a.id, {num: true, min: -4, max: 4, step: 1, blank: 0, cls: 'hb-num',
        after: function (v) { if (!v) delete obj.asi[a.id]; }});
      if (!obj.asi[a.id]) n.value = '';
      n.placeholder = '—';
      return h('div', {class: 'hb-abil'}, h('label', {for: n.id, title: a.name, text: a.short}), n);
    }));
  }
  function traitsBox(obj) {
    obj.traits = obj.traits || [];
    return rows(obj.traits, function (t) {
      return [field('Название', inp(t, 'name', {max: 100, ph: 'Например: Стайная тактика'})),
              field('Текст', area(t, 'text', 3, {max: 4000}), {wide: true})];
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
        field('Название', inp(r, 'name', {max: 80, ph: 'Например: Оружие дыхания'}), {cls: 'hb-span2'}),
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
        field('Заклинание', inp(r, 'spell', {max: 100, suggest: spellsList(), ph: 'Начните вводить название'}), {cls: 'hb-span3'}))];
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
          field('Подпись в листе', inp(c, 'label', {max: 80, ph: 'Например: Дополнительный язык'}), {cls: 'hb-span3'})),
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
      field('Название', inp(st, 'name', {max: 80, f: 'name'}), {f: 'name', cls: 'hb-span2'}),
      field('Вид', sel(st, 'group', O.langGroups), {f: 'group'})),
      field('Описание', area(st, 'desc', 5, {max: 3000, ph: 'Кто на нём говорит, письменность, на что похож'}), {f: 'desc', wide: true})])];
  };
  BUILD.item = function () {
    var sec = st.section, out = [];
    var main = [grid(
      field('Название', inp(st, 'name', {max: 80, f: 'name'}), {f: 'name', cls: 'hb-span2'}),
      field('Английское название', inp(st, 'en', {max: 80}), {f: 'en', cls: 'hb-span2'}),
      field('Цена', inp(st, 'cost', {max: 40, ph: 'Например: 2 см'}), {f: 'cost'}),
      field('Вес, фунтов', inp(st, 'weight', {num: true, min: 0, step: 'any', blank: null, cls: 'hb-num'}), {f: 'weight'}),
      sec === 'gear' ? field('Вид', sel(st, 'kind', O.gearKinds, {after: function () { render(); }}), {f: 'kind', cls: 'hb-span2', help: 'Инструменты сразу появляются во владениях.'}) : null,
      sec === 'gear' && st.kind === 'tool' ? field('Вид инструмента', sel(st, 'tool_group', O.toolGroups), {f: 'tool_group', cls: 'hb-span2',
        help: 'Музыкальный — подходит к выбору «музыкальный инструмент» у барда и предысторий.'}) : null),
      field('Описание', area(st, 'desc', 4, {max: 4000}), {f: 'desc', wide: true,
        help: 'Всё, что сайт не посчитает сам: свет, запах, особые свойства. Его прочтут в справочнике и в инвентаре.'})];
    out.push(card(init.itemSec[sec] || 'Вещь', main));
    if (sec === 'weapons') {
      out.push(card('Урон и свойства', [grid(
        field('Категория', seg(st, 'category', O.weaponCats, {label: 'Категория'}), {f: 'category'}),
        field('Дальность', seg(st, 'ranged', [[false, 'Рукопашное'], [true, 'Дальнобойное']], {label: 'Дальность'}), {f: 'ranged'}),
        field('Урон', inp(st, 'damage', {max: 20, ph: '1к6'}), {f: 'damage'}),
        field('Вид урона', sel(st, 'dtype', [['', '—']].concat(O.damage)), {f: 'dtype'}),
        field('Двумя руками', inp(st, 'versatile', {max: 20, ph: '1к8'}), {f: 'versatile', help: 'Для универсального оружия.'}),
        field('Дистанция, фт.', inp(st, 'range', {max: 30, ph: '20/60'}), {f: 'range'})),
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
          field('Что делает — коротко', inp(st, 'effect', {max: 160, ph: 'Например: светится 1 час'}), {f: 'effect', cls: 'hb-span3',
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
        sec === 'weapons' ? field('Ещё урон при попадании', inp(st, 'extra_damage', {max: 40, ph: '1к6 огнём'}), {f: 'extra_damage', cls: 'hb-span2'}) : null));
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
      field('Название', inp(st, 'name', {max: 80}), {f: 'name', cls: 'hb-span2'}),
      field('Размер', inp(st, 'size', {max: 80, suggest: sizeList()}), {f: 'size'}),
      field('Насколько часто встречается', sel(st, 'rarity', O.rarity), {f: 'rarity'}),
      field('Скорость, фт.', inp(st, 'speed', {num: true, min: 0, max: 120, step: 5, cls: 'hb-num'}), {f: 'speed'}),
      field('Тёмное зрение, фт.', inp(st, 'darkvision', {num: true, min: 0, max: 300, step: 10, cls: 'hb-num', ph: 'нет', zb: true}), {f: 'darkvision'})),
      field('Описание', area(st, 'desc', 4), {f: 'desc', wide: true}),
      field('Возраст', area(st, 'age', 2, {max: 1500}), {f: 'age', wide: true}),
      field('Языки — текст в листе', area(st, 'languages', 2, {max: 1500}), {f: 'languages', wide: true,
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
      field('Как называются', inp(st, 'subraces_label', {max: 40, ph: 'Подрасы'}), {f: 'subraces_label'}),
      subsBox()], {f: 'subraces'}));
    return out;
  };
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
          grid(field('Название', inp(s, 'name', {max: 80, after: function (v) { d.querySelector('summary b').textContent = v || 'Новая подраса'; }}), {cls: 'hb-span2'}),
            field('Скорость, фт.', inp(s, 'speed', {num: true, min: 0, max: 120, step: 5, cls: 'hb-num', ph: 'как у расы', zb: true})),
            field('Тёмное зрение, фт.', inp(s, 'darkvision', {num: true, min: 0, max: 300, step: 10, cls: 'hb-num', ph: 'как у расы', zb: true}))),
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
  BUILD.background = function () {
    st.feature = st.feature || {name: '', text: ''};
    return [card('Основное', [
      field('Название', inp(st, 'name', {max: 80}), {f: 'name'}),
      field('Описание', area(st, 'desc', 5), {f: 'desc', wide: true})]),
      card('Особенность', [field('Название особенности', inp(st.feature, 'name', {max: 100}), {f: 'feature'}),
        field('Текст', area(st.feature, 'text', 4, {max: 4000}), {wide: true})]),
      card('Владения и языки', grantsBox(st), {f: 'grants', lead: 'Что сайт выдаёт герою с этой предысторией.'}),
      card('Текст для листа', [
        field('Инструменты', inp(st, 'tools', {max: 300}), {f: 'tools', wide: true}),
        field('Языки', inp(st, 'languages', {max: 300}), {f: 'languages', wide: true}),
        field('Снаряжение', area(st, 'equipment', 3, {max: 2000}), {f: 'equipment', wide: true,
          help: st.like ? 'Вещи и монеты новый герой получает как у основы. Правка текста их не меняет, пустое поле — ничего не выдавать.' : ''})],
        {lead: 'Как это записано в книге. Выдачу владений задаёт блок выше.'})];
  };
  BUILD.feat = function () {
    return [card('Основное', [grid(
      field('Название', inp(st, 'name', {max: 80}), {f: 'name', cls: 'hb-span2'}),
      field('Требование', inp(st, 'pre', {max: 160, ph: 'Нет'}), {f: 'pre', cls: 'hb-span2',
        help: st.like && init.v.pre ? 'Сайт проверяет его сам, пока текст не изменён.' : ''})),
      field('Описание', area(st, 'desc', 6), {f: 'desc', wide: true})]),
      card('+1 к характеристике', [field('На выбор из', chips(st, 'asi_from', ABS.map(function (a) { return [a.id, a.name]; })),
        {f: 'asi_from', wide: true, help: 'Ничего не отмечено — черта характеристику не повышает.'})]),
      card('Владения и языки', grantsBox(st), {f: 'grants'}),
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
  function featNumsLine() {
    var sg = function (n) { return (n > 0 ? '+' : '−') + Math.abs(n); }, out = [];
    var sp = Number(st.speed_add) || 0, ini = Number(st.init_add) || 0, pas = Number(st.passive_add) || 0, hp = Number(st.hp_per_level) || 0;
    if (sp) out.push(sg(sp) + ' фт. к скорости');
    if (ini) out.push(sg(ini) + ' к инициативе');
    if (pas) out.push(sg(pas) + ' к пассивному Восприятию');
    if (hp) out.push(sg(hp) + ' к максимуму хитов за каждый уровень');
    return out.length ? 'В листе: ' + out.join(', ') + '.' : 'Черта ничего не прибавляет к числам листа.';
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
