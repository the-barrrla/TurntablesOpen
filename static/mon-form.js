/* Форма своего врага (templates/bestiary_edit.html).
   1. Калькулятор опасности (ПО) — блок [data-crcalc]: считает static/mon-cr.js по полям формы на каждую правку;
      свои числа Мастера (урон за раунд, бонус атаки, Сл) вписываются в поля калькулятора — пустое поле = оценка
      из действий (она же в подсказке поля). «Поставить» переносит итог в «Опасность».
   2. Подсказки полей с числами из формы — для static/suggest.js (список «mon-suggest»): спасброски и навыки
      (модификатор + бонус мастерства), кости хитов по размеру и ТЕЛ, пассивное Восприятие, КД доспеха (выбор
      доспеха ставит КД), опасность с опытом. Остальные списки — из bestiary.form_hints (#mon-suggest).
   3. Заготовки строк ([data-tpl]): мультиатака, удар, выстрел, дыхание, особенности, реакция, легендарные действия —
      с бонусами и уроном по характеристикам и опасности. Строка дописывается в конец поля.
   Бонус мастерства — по «Опасности» в форме, а пока там 0 — по расчёту. Поля калькулятора без name: на сервер
   не уходят и не считаются несохранёнными. */
(function () {
  'use strict';
  var form = document.querySelector('form.mon-form'), src = document.getElementById('mon-suggest');
  if (!form || !src || !window.MonCR) return;
  var C = window.MonCR, H = JSON.parse(src.textContent), F = form.elements, calc = form.querySelector('[data-crcalc]');
  var AB = ['СИЛ', 'ЛОВ', 'ТЕЛ', 'ИНТ', 'МДР', 'ХАР'];
  var DIE = {'Крошечный': 4, 'Маленький': 6, 'Средний': 8, 'Большой': 10, 'Огромный': 12, 'Громадный': 20};
  var MUL = {'Большой': 2, 'Огромный': 3, 'Громадный': 4};      // кости урона оружия по размеру (Руководство Мастера)
  var LISTS = H, BASE = {senses: H.senses, armor: H.armor};       // основа списков, которые дополняются числами
  window.SUGGEST_LISTS = window.SUGGEST_LISTS || {};
  window.SUGGEST_LISTS['mon-suggest'] = function () { return LISTS; };   // тот же объект: числа в нём обновляются

  function v(n) { return F[n] ? F[n].value : ''; }
  function mod(s) { return Math.floor(((+s || 10) - 10) / 2); }
  function sign(n) { return n >= 0 ? '+' + n : '−' + Math.abs(n); }
  function plus(n) { return n > 0 ? ' + ' + n : n < 0 ? ' − ' + -n : ''; }
  function q(s) { return '«' + s + '»'; }
  function xp(n) { return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ' '); }
  function stepsWord(n) {
    var a = Math.abs(n), d = a % 10, h = a % 100;
    return a + ' ' + (d === 1 && h !== 11 ? 'ступень' : d >= 2 && d <= 4 && (h < 12 || h > 14) ? 'ступени' : 'ступеней');
  }
  function shiftText(n) { return n ? (n > 0 ? 'выше' : 'ниже') + ' на ' + stepsWord(n) : 'без сдвига'; }
  function hits(n) {
    var d = n % 10, h = n % 100;
    return n + ' ' + (d === 1 && h !== 11 ? 'хит' : d >= 2 && d <= 4 && (h < 12 || h > 14) ? 'хита' : 'хитов');
  }
  function monster() {
    return {
      name: v('name'), size: v('size'), hp: +v('hp') || 0, ac: +v('ac') || 0, saves: v('saves'), skills: v('skills'),
      res: v('res'), imm: v('imm'), vuln: v('vuln'), speed: v('speed'), traits: v('traits'), actions: v('actions'),
      reactions: v('reactions'), legendary: v('legendary'), notes: v('notes'), cr: v('cr'),
      ab: [0, 1, 2, 3, 4, 5].map(function (i) { return +v('ab' + i) || 10; })
    };
  }

  // ---------- калькулятор ----------
  var own = {resist: null, by: null};
  function el(k) { return calc ? calc.querySelector('[data-cr-' + k + ']') : null; }
  function numIn(k) { var e = el(k); return e && e.value.trim() !== '' && !isNaN(+e.value) ? +e.value : null; }
  function put(k, html) { var e = el(k); if (e) e.innerHTML = html; }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  var last = null;
  function estimate(m) {
    return C.estimate(m, {dpr: numIn('dpr'), atk: numIn('atk'), dc: numIn('dc'), by: own.by, resist: own.resist});
  }
  function render(m, r) {
    if (!calc) return;
    var d = r.def, o = r.off, field = (m.cr || '').trim(), same = field === r.row.cr;
    put('sum', 'по расчёту <b>' + r.row.cr + '</b>' + (field && field !== '0' ? same ? ' · совпадает с полем' : ' · в поле ' + esc(field) : ''));
    // защита
    var hpLine = 'Хиты <b>' + d.hp + '</b>';
    if (d.mult > 1) hpLine += ' × ' + String(d.mult).replace('.', ',') + ' за защиты';
    d.plusHow.forEach(function (p) { hpLine += ' + ' + p.n + ' (' + esc(p.t) + ')'; });
    if (d.effHp !== d.hp) hpLine += ' = <b>' + d.effHp + '</b>';
    put('hp', hpLine + ' → ПО <b>' + d.hpRow.cr + '</b>');
    var acLine = 'КД <b>' + d.ac + '</b>' + (d.acHow.length ? ' ' + esc(d.acHow.join(' ')) + ' = <b>' + d.effAc + '</b>' : '');
    put('ac', acLine + ' — для ПО ' + d.hpRow.cr + ' обычно ' + d.hpRow.ac + ': ' + shiftText(d.acShift));
    put('def', d.row.cr);
    var box = el('resist'), wrap = calc.querySelector('[data-cr-resist-row]');
    if (wrap) wrap.hidden = !d.canResist;
    if (box) box.checked = d.useResist;
    put('mult', '× ' + String(d.multIf).replace('.', ','));
    // нападение
    var e = o.est;
    el('dpr').placeholder = '≈ ' + e.dpr;
    el('atk').placeholder = o.atkEst === null ? '—' : '≈ ' + sign(o.atkEst);
    el('dc').placeholder = o.dcEst === null ? '—' : '≈ ' + o.dcEst;
    var how = e.how.length ? 'Оценка по действиям: ' + e.how.map(esc).join('<br>') :
      'В «Действиях» нет урона вида «5 (1к6 + 2)» — впишите урон за раунд сами.';
    if (numIn('dpr') !== null) how = 'Свой урон за раунд. Оценка по действиям — ' + e.dpr + '.';
    r.notes.forEach(function (t) { how += '<br>' + esc(t); });
    put('how', how);
    var have = o.by === 'dc' ? o.dc : o.atk;
    put('dmg', 'Урон за раунд <b>' + o.dpr + '</b> → ПО <b>' + o.dmgRow.cr + '</b>');
    put('hit', (o.by === 'dc' ? 'Сл спасброска ' : 'Бонус атаки ') + '<b>' + (have === null || have === undefined ? '—' : o.by === 'dc' ? have : sign(have)) +
        '</b> — для ПО ' + o.dmgRow.cr + ' обычно ' + (o.by === 'dc' ? o.want : sign(o.want)) + ': ' + shiftText(o.shift));
    put('off', o.row.cr);
    calc.querySelectorAll('[data-cr-by]').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.crBy === o.by)); });
    // итог
    put('total', r.row.cr);
    put('meta', xp(r.row.xp) + ' опыта · бонус мастерства +' + r.row.pb + ' · (' + d.row.cr + ' + ' + o.row.cr + ') / 2');
    var set = el('set');
    set.textContent = same ? 'Стоит в поле ✓' : 'Поставить ' + r.row.cr;
    set.disabled = same;
  }

  // ---------- подсказки с числами ----------
  function lists(m, r) {
    var fr = C.row(m.cr), row = fr && fr.cr !== '0' ? fr : r.row, pb = row.pb, md = m.ab.map(mod);
    LISTS.saves = AB.map(function (a, i) {
      return {v: a + ' ' + sign(md[i] + pb), k: a, h: 'модификатор ' + sign(md[i]) + ' и бонус мастерства +' + pb};
    });
    LISTS.skills = H.skills_ab.map(function (s) {
      return {v: s[0] + ' ' + sign(md[s[1]] + pb), k: s[0], h: AB[s[1]] + ' ' + sign(md[s[1]]) + ' и бонус мастерства +' + pb +
              ' · с двойным бонусом ' + sign(md[s[1]] + 2 * pb)};
    });
    var die = DIE[m.size] || 8, per = (die + 1) / 2 + md[2], n0 = Math.max(1, Math.min(40, Math.round(m.hp / Math.max(1, per)))), hd = [];
    [n0, n0 - 1, n0 + 1].forEach(function (n) {
      if (n < 1 || n > 40) return;
      var avg = Math.max(1, Math.floor(n * (die + 1) / 2) + n * md[2]), extra = n * md[2];
      hd.push({v: n + 'к' + die + (extra ? (extra > 0 ? '+' : '−') + Math.abs(extra) : ''),
               h: 'в среднем ' + hits(avg) + (avg === m.hp ? ', как сейчас' : ' — поставит в «Хиты»'),
               f: avg === m.hp ? null : {hp: avg}});
    });
    LISTS.hd = hd;
    var pm = /Восприятие\s*([+−-])\s*(\d+)/.exec(m.skills), pp = 10 + (pm ? (pm[1] === '+' ? 1 : -1) * +pm[2] : md[4]);
    LISTS.senses = [{v: 'пассивное Восприятие ' + pp, k: 'пассивное Восприятие',
                     h: '10 + ' + (pm ? 'навык Восприятие ' + pm[1] + pm[2] : 'МДР ' + sign(md[4]))}].concat(BASE.senses);
    var note = v('ac_note').toLowerCase(), body = null, shield = /(^|[,;]\s*)щит\s*($|[,;(])/.test(note);
    BASE.armor.forEach(function (a) { if (!a.shield && note.indexOf(a.v) >= 0) body = a; });
    function acOf(a) { return a.ac + (a.dex ? a.max == null ? md[1] : Math.min(md[1], a.max) : 0); }
    var armor = [{v: 'природный доспех', h: 'КД впишите сами: обычно 11–19'}];
    var withShield = (body ? acOf(body) : +v('ac') || 10) + 2;
    armor.push({v: 'щит', h: 'КД станет ' + withShield + ' (+2)', f: {ac: withShield}});
    BASE.armor.forEach(function (a) {
      if (a.shield) return;
      var ac = acOf(a) + (shield ? 2 : 0), dex = a.dex ? (a.max == null ? md[1] : Math.min(md[1], a.max)) : 0;
      armor.push({v: a.v, k: a.v, h: 'КД станет ' + ac + ' = ' + a.ac + (a.dex ? ' + ЛОВ ' + sign(dex) + (a.max != null ? ' (не больше +' + a.max + ')' : '') : '') + (shield ? ' + щит 2' : ''),
                  f: {ac: ac}});
    });
    LISTS.armor = armor;
    var crs = C.rows.map(function (x) { return {v: x.cr, h: xp(x.xp) + ' опыта · бонус мастерства +' + x.pb}; });
    var mine = crs.splice(r.row.i, 1)[0];
    mine.h = 'по расчёту · ' + mine.h;
    LISTS.cr = [mine].concat(crs);
    return {pb: pb, md: md, row: row};
  }

  // ---------- заготовки строк ----------
  function attacks() {
    return C.lines(v('actions')).filter(function (a) { return a.n && /к\s+попаданию/.test(a.l); }).map(function (a) { return a.n; });
  }
  var TPL = {
    multi: function (c) {
      var at = attacks().slice(0, 3);
      if (!at.length) return 'Мультиатака: ' + c.N + ' совершает две атаки оружием.';
      if (at.length === 1) return 'Мультиатака: ' + c.N + ' совершает две атаки ' + q(at[0]) + '.';
      var list = at.map(q), lastOne = list.pop();
      return 'Мультиатака: ' + c.N + ' совершает ' + (at.length === 2 ? 'две' : 'три') + ' атаки: ' + list.join(', ') + ' и ' + lastOne + '.';
    },
    melee: function (c) {
      var m = Math.max(c.md[0], c.md[1]), k = MUL[c.size] || 1;
      return 'Удар: Рукопашная атака оружием: ' + sign(m + c.pb) + ' к попаданию, досягаемость ' + (k >= 3 ? 10 : 5) +
             ' фт., одна цель. Попадание: ' + Math.max(1, Math.floor(k * 4.5) + m) + ' (' + k + 'к8' + plus(m) + ') дробящего урона.';
    },
    ranged: function (c) {
      var m = c.md[1], k = MUL[c.size] || 1;
      return 'Выстрел: Дальнобойная атака оружием: ' + sign(m + c.pb) + ' к попаданию, дистанция 80/320 фт., одна цель. Попадание: ' +
             Math.max(1, Math.floor(k * 3.5) + m) + ' (' + k + 'к6' + plus(m) + ') колющего урона.';
    },
    area: function (c) {
      var n = Math.max(2, Math.round(c.row.dmg / 3.5)), ft = c.pb >= 5 ? 60 : c.pb >= 3 ? 30 : 15;
      return 'Дыхание (перезарядка 5–6): ' + c.N + ' выдыхает огонь ' + ft + '-футовым конусом. Каждое существо в этой области ' +
             'совершает спасбросок Ловкости Сл ' + (8 + c.pb + c.md[2]) + ', получая ' + Math.floor(n * 3.5) + ' (' + n +
             'к6) урона огнём при провале или половину этого урона при успехе.';
    },
    magic: function (c) { return 'Сопротивление магии: ' + c.N + ' совершает с преимуществом спасброски от заклинаний и других магических эффектов.'; },
    legres: function () { return 'Легендарное сопротивление (3/день): Если существо проваливает спасбросок, оно может вместо этого преуспеть.'; },
    pack: function (c) {
      return 'Тактика стаи: ' + c.N + ' совершает с преимуществом броски атаки по цели, если в пределах 5 фт. от неё есть хотя бы один ' +
             'его дееспособный союзник.';
    },
    regen: function (c) {
      return 'Регенерация: ' + c.N + ' восстанавливает ' + 5 * c.pb + ' хитов в начале своего хода, если у него есть хотя бы 1 хит. ' +
             'Урон огнём или кислотой отключает регенерацию до конца следующего хода существа.';
    },
    amphib: function (c) { return 'Амфибия: ' + c.N + ' может дышать и воздухом, и под водой.'; },
    sun: function () {
      return 'Чувствительность к солнечному свету: На солнечном свету существо совершает с помехой броски атаки и проверки ' +
             'Мудрости (Восприятие), полагающиеся на зрение.';
    },
    parry: function (c) {
      return 'Парирование: ' + c.N + ' добавляет ' + c.pb + ' к КД против одной рукопашной атаки, которая попала бы по нему. ' +
             'Для этого существо должно видеть атакующего и держать рукопашное оружие.';
    },
    detect: function (c) { return 'Обнаружение: ' + c.N + ' совершает проверку Мудрости (Восприятие).'; },
    attack: function (c) {
      var a = attacks()[0];
      return 'Атака: ' + c.N + ' совершает одну атаку ' + (a ? q(a) : 'оружием') + '.';
    },
    move: function (c) { return 'Перемещение: ' + c.N + ' перемещается на расстояние до половины своей скорости, не провоцируя атак.'; },
    spells: function (c) {
      var k = caster(c), slots = SLOTS[casterLevel(c)], L = SPELL_PICK[k.i], parts = ['Заговоры (неограниченно): ' + L[0].join(', ')];
      slots.forEach(function (n, i) { parts.push((i + 1) + ' уровень (' + n + ' ' + (n === 1 ? 'ячейка' : n < 5 ? 'ячейки' : 'ячеек') + '): ' + L[i + 1].join(', ')); });
      return castHead(c, 'spells') + ' ' + parts.join('; ') + '.';
    },
    innate: function (c) {
      var k = caster(c), L = SPELL_PICK[k.i];
      return castHead(c, 'innate') + ' Неограниченно: ' + L[0].slice(0, 2).join(', ') + '; 1/день каждое: ' +
             L[2].concat(L[c.pb >= 3 ? 3 : 1].slice(0, 1)).join(', ') + '.';
    }
  };
  // начало строки колдовства — Сл и бонус атаки по лучшей из ИНТ, МДР, ХАР; без заклинаний его дописывает и «+ заклинание»
  function casterLevel(c) { return c.pb >= 4 ? 9 : c.pb === 3 ? 7 : 3; }
  function castHead(c, kind) {
    var k = caster(c), nums = ' (Сл спасброска от заклинания ' + (8 + c.pb + k.m) + ', ' + sign(c.pb + k.m) + ' к попаданию атаками заклинаниями).';
    return kind === 'innate' ? 'Врождённое колдовство: Базовой характеристикой существа является ' + k.ab + nums
      : 'Использование заклинаний: ' + c.N + ' является заклинателем ' + casterLevel(c) + '-го уровня. Его базовой характеристикой является ' + k.ab + nums;
  }
  // заклинатель: самая высокая из ИНТ, МДР, ХАР; ячейки полного заклинателя 3, 7 и 9 уровня (до 5 круга); примеры — из справочника
  var SLOTS = {3: [4, 2], 7: [4, 3, 3, 1], 9: [4, 3, 3, 3, 1]};
  var SPELL_PICK = {
    3: [['огненный снаряд', 'свет', 'волшебная рука'], ['волшебная стрела', 'щит'], ['туманный шаг', 'удержание личности'], ['огненный шар', 'контрзаклинание'], ['град', 'высшая невидимость'], ['конус холода']],
    4: [['священное пламя', 'указание', 'свет'], ['лечение ран', 'щит веры'], ['удержание личности', 'божественное оружие'], ['духовные стражи', 'рассеивание магии'], ['изгнание', 'страж веры'], ['небесный огонь']],
    5: [['мистический заряд', 'пляшущие огоньки'], ['очарование личности', 'огненные ладони'], ['тьма', 'отражения'], ['молния', 'контрзаклинание'], ['изгнание', 'высшая невидимость'], ['подчинение личности']]
  };
  function caster(c) {
    var i = [3, 4, 5].reduce(function (b, j) { return c.md[j] > c.md[b] ? j : b; }, 3);
    return {i: i, m: c.md[i], ab: {3: 'Интеллект', 4: 'Мудрость', 5: 'Харизма'}[i]};
  }
  function tplCtx() {
    var m = monster(), r = last || estimate(m), info = lists(m, r);
    return {N: (m.name.replace(/\s*\(.*\)\s*$/, '').trim() || 'Существо'), pb: info.pb, md: info.md, row: info.row, size: m.size};
  }
  // для «+ заклинание» (static/mon-spells.js): строка колдовства без заклинаний — «spells» или «innate»
  window.MonForm = {castHead: function (kind) { return castHead(tplCtx(), kind); }};
  form.addEventListener('click', function (ev) {
    var b = ev.target.closest('[data-tpl]');
    if (!b || !TPL[b.dataset.tpl]) return;
    var ta = F[b.closest('[data-tpl-for]').dataset.tplFor], c = tplCtx();
    var line = TPL[b.dataset.tpl](c), cur = ta.value.replace(/\s+$/, '');
    ta.value = (cur ? cur + '\n' : '') + line;
    ta.dispatchEvent(new Event('input', {bubbles: true}));
    var menu = b.closest('details');
    if (menu) menu.open = false;
    ta.focus();
    ta.setSelectionRange(ta.value.length, ta.value.length);
    if (ta.scrollHeight > ta.clientHeight) ta.scrollTop = ta.scrollHeight;
    var bar = form.querySelector('.charwin-actions'), low = Math.min(window.innerHeight, bar ? bar.getBoundingClientRect().top : Infinity),
        bottom = ta.getBoundingClientRect().bottom;
    if (bottom > low - 8) window.scrollBy(0, bottom - low + 16);   // новая строка — не под липкой панелью «Сохранить»
  });

  // ---------- обновление ----------
  function update() {
    var m = monster(), r = estimate(m);
    last = r;
    lists(m, r);
    render(m, r);
  }
  var queued = false;
  function later() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(function () { queued = false; update(); });
  }
  form.addEventListener('input', later);
  form.addEventListener('change', later);
  if (calc) {
    el('resist').addEventListener('change', function (e) { own.resist = e.target.checked; later(); });
    calc.addEventListener('click', function (e) {
      var b = e.target.closest('[data-cr-by]');
      if (b) { own.by = b.dataset.crBy; later(); return; }
      if (e.target.closest('[data-cr-set]') && last) {
        F.cr.value = last.row.cr;
        F.cr.dispatchEvent(new Event('input', {bubbles: true}));
        F.cr.dispatchEvent(new Event('change', {bubbles: true}));
      }
    });
    var KEY = 'tt-mon-crcalc';
    try { if (localStorage.getItem(KEY) === '1') calc.open = true; } catch (e) { /* без памяти */ }
    calc.addEventListener('toggle', function () { try { localStorage.setItem(KEY, calc.open ? '1' : '0'); } catch (e) { /* без памяти */ } });
  }
  update();
})();
