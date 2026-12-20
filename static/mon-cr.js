/* Калькулятор опасности (ПО) своего врага — по «Руководству Мастера» 2014 года (глава 9, «Создание монстра»):
   опасность защиты — по хитам (с поправкой на сопротивления и иммунитеты) и КД, опасность нападения — по урону
   за раунд и бонусу атаки (или Сл спасброска), итог — среднее двух. На каждые 2 единицы КД, бонуса атаки или Сл
   выше или ниже ожидаемого для строки таблицы опасность сдвигается на одну строку.

   Урон за раунд, бонус атаки и Сл сайт оценивает по тексту действий («+4 к попаданию», «5 (1к6 + 2) рубящего»,
   «спасбросок Ловкости Сл 13», «Мультиатака: … две атаки: одну укусом и одну когтями», «(перезарядка 5–6)»,
   легендарные действия); Мастер может вписать свои числа. Чистый расчёт без страницы: MonCR.estimate(m, own) —
   его проверяет tests/mon_cr.cjs на всех существах бестиария. Страница — static/mon-form.js. */
(function (root) {
  'use strict';
  // ПО, бонус мастерства, КД, хиты до, бонус атаки, урон за раунд до, Сл спасброска, опыт
  var T = [
    ['0', 2, 13, 6, 3, 1, 13, 10], ['1/8', 2, 13, 35, 3, 3, 13, 25], ['1/4', 2, 13, 49, 3, 5, 13, 50],
    ['1/2', 2, 13, 70, 3, 8, 13, 100], ['1', 2, 13, 85, 3, 14, 13, 200], ['2', 2, 13, 100, 3, 20, 13, 450],
    ['3', 2, 13, 115, 4, 26, 13, 700], ['4', 2, 14, 130, 5, 32, 14, 1100], ['5', 3, 15, 145, 6, 38, 15, 1800],
    ['6', 3, 15, 160, 6, 44, 15, 2300], ['7', 3, 15, 175, 6, 50, 15, 2900], ['8', 3, 16, 190, 7, 56, 16, 3900],
    ['9', 4, 16, 205, 7, 62, 16, 5000], ['10', 4, 17, 220, 7, 68, 16, 5900], ['11', 4, 17, 235, 8, 74, 17, 7200],
    ['12', 4, 17, 250, 8, 80, 17, 8400], ['13', 5, 18, 265, 8, 86, 18, 10000], ['14', 5, 18, 280, 8, 92, 18, 11500],
    ['15', 5, 18, 295, 8, 98, 18, 13000], ['16', 5, 18, 310, 9, 104, 18, 15000], ['17', 6, 19, 325, 10, 110, 19, 18000],
    ['18', 6, 19, 340, 10, 116, 19, 20000], ['19', 6, 19, 355, 10, 122, 19, 22000], ['20', 6, 19, 400, 10, 140, 19, 25000],
    ['21', 7, 19, 445, 11, 158, 20, 33000], ['22', 7, 19, 490, 11, 176, 20, 41000], ['23', 7, 19, 535, 11, 194, 20, 50000],
    ['24', 7, 19, 580, 12, 212, 21, 62000], ['25', 8, 19, 625, 12, 230, 21, 75000], ['26', 8, 19, 670, 12, 248, 21, 90000],
    ['27', 8, 19, 715, 13, 266, 22, 105000], ['28', 8, 19, 760, 13, 284, 22, 120000], ['29', 9, 19, 805, 13, 302, 22, 135000],
    ['30', 9, 19, 850, 14, 320, 23, 155000]
  ];
  function num(cr) {
    var s = String(cr == null ? '' : cr).trim().replace(',', '.');
    if (s.indexOf('/') > 0) { var p = s.split('/'); return (+p[0]) / (+p[1]) || 0; }
    return parseFloat(s) || 0;
  }
  var ROWS = T.map(function (r, i) {
    return {i: i, cr: r[0], pb: r[1], ac: r[2], hp: r[3], atk: r[4], dmg: r[5], dc: r[6], xp: r[7], n: num(r[0])};
  });
  var LAST = ROWS.length - 1;
  function clamp(i) { return Math.max(0, Math.min(LAST, i)); }
  function by(field, v) {                         // первая строка, где «до» не меньше значения
    for (var i = 0; i < ROWS.length; i++) if (v <= ROWS[i][field]) return ROWS[i];
    return ROWS[LAST];
  }
  function steps(diff) { return (diff >= 0 ? Math.floor(diff / 2) : -Math.floor(-diff / 2)) || 0; }   // каждые 2 — строка (без «−0»)
  function nearest(n) {                           // ближайшая опасность к среднему; поровну — та, что выше
    var best = ROWS[0];
    ROWS.forEach(function (r) { if (Math.abs(r.n - n) <= Math.abs(best.n - n) + 1e-9) best = r; });
    return best;
  }
  function row(cr) {                              // строка по записи опасности («1/4», «5»), или null
    var s = String(cr == null ? '' : cr).trim();
    for (var i = 0; i < ROWS.length; i++) if (ROWS[i].cr === s) return ROWS[i];
    return null;
  }

  // ---------- разбор текста ----------
  function lines(text) {                          // «Название: описание» по строкам, как parse_lines в bestiary.py
    return String(text || '').split(/\r?\n/).map(function (s) { return s.trim(); }).filter(Boolean).map(function (s) {
      var i = s.indexOf(':');
      return i > 0 && i <= 60 ? {n: s.slice(0, i).trim(), l: s.slice(i + 1).trim()} : {n: '', l: s};
    });
  }
  var DICE = /(\d+)\s*\(\s*\d+\s*[кkdк]\s*\d+[^)]*\)/g;
  function damage(text) {    // средний урон в строке: «10 (2к6 + 3)» + «3 (1к6)»; «… или 13 (2к8 + 4)» — больший; лечение — не урон
    var s = String(text || ''), sum = 0, m, prev = 0, end = -1;
    DICE.lastIndex = 0;
    while ((m = DICE.exec(s))) {
      var after = s.slice(DICE.lastIndex, DICE.lastIndex + 24), v = +m[1];
      if (/^[\s,]*(?:временн\S*\s+)?хит/i.test(after)) continue;
      if (end >= 0 && /\sили\s/.test(s.slice(end, m.index)) && m.index - end < 40) {
        sum += Math.max(0, v - prev);
        prev = Math.max(prev, v);
      } else {
        sum += v;
        prev = v;
      }
      end = DICE.lastIndex;
    }
    var flat = /Попадание:\s*(\d+)\s+(?!\()[а-яё]+\s+урон/i.exec(s);   // «Попадание: 1 колющий урон.»
    if (flat && !sum) sum = +flat[1];
    return sum;
  }
  function atkOf(text) {
    var best = null, m, re = /([+−-])\s?(\d+)\s*к\s+попаданию/g;
    while ((m = re.exec(String(text || '')))) { var v = (m[1] === '+' ? 1 : -1) * +m[2]; if (best === null || v > best) best = v; }
    return best;
  }
  function dcOf(text) {
    var best = null, m, s = String(text || ''),
        re = /(?:спасброс\S*\s+(?:\S+\s+){0,3}?Сл\s*(\d+))|(?:Сл\s+спасброска[^0-9]{0,24}(\d+))/g;
    while ((m = re.exec(s))) { var v = +(m[1] || m[2]); if (best === null || v > best) best = v; }
    return best;
  }
  var COUNTS = [['одн', 1], ['один', 1], ['дв', 2], ['три', 3], ['тре', 3], ['четыр', 4], ['пят', 5], ['шест', 6]];
  function count(w) {
    w = String(w || '').toLowerCase().replace(/[^а-яё0-9]/g, '');
    if (/^\d+$/.test(w)) return +w;
    for (var i = 0; i < COUNTS.length; i++) if (w.indexOf(COUNTS[i][0]) === 0) return COUNTS[i][1];
    return 0;
  }
  function stem(name) {   // «Длинный меч (двуручный)» → ['длинн', 'меч']: по основам слов действие ищется в тексте
    return String(name || '').toLowerCase().replace(/\(.*?\)/g, ' ').split(/[^а-яёa-z]+/).filter(function (w) {
      return w.length >= 3;
    }).slice(0, 2).map(function (w) { return w.slice(0, Math.max(3, w.length - 2)); });
  }
  function find(text, st) {   // где в тексте упомянуто действие: все основы рядом; «коготь» — «когтями» по трём буквам
    if (!st || !st.length) return -1;
    var tries = [st, st.map(function (w) { return w.slice(0, 3); })];
    for (var t = 0; t < tries.length; t++) {
      var at = text.indexOf(tries[t][0]);
      while (at >= 0) {
        var near = text.slice(at, at + 30), ok = true;
        for (var i = 1; i < tries[t].length; i++) if (near.indexOf(tries[t][i]) < 0) ok = false;
        if (ok) return at;
        at = text.indexOf(tries[t][0], at + 1);
      }
    }
    return -1;
  }
  function recharge(a) { return /перезаряд|recharge|дыхани/i.test(a.n + ' ' + a.l.slice(0, 40)); }
  function ranged(a) { return /дальнобойн|дистанци/i.test(a.l); }

  // урон за раунд по действиям и легендарным действиям: {dpr, base, burst, leg, how: [строки пояснения], src: 'atk'|'dc'}
  function offense(actions, legendary, allText) {
    var acts = lines(actions).map(function (a) { return {n: a.n, l: a.l, d: damage(a.l), st: stem(a.n), atk: atkOf(a.l), dc: dcOf(a.l)}; }),
        multi = acts.filter(function (a) { return /мультиатак|multiattack/i.test(a.n); })[0],
        hits = acts.filter(function (a) { return a !== multi && a.d > 0 && !recharge(a); }),
        bursts = acts.filter(function (a) { return a !== multi && a.d > 0 && recharge(a); }),
        how = [], base = 0, src = 'atk', top = null;
    hits.forEach(function (a) { if (!top || a.d > top.d) top = a; });
    if (multi && hits.length) {
      var low = multi.l.toLowerCase(), total = 0, got = 0, parts = [];
      var tm = /(\S+)\s+(?:рукопашн\S*\s+|дальнобойн\S*\s+)?атак/.exec(low);
      if (tm) total = count(tm[1]);
      var named = [];
      acts.forEach(function (a) {
        if (a === multi || recharge(a) || (!a.d && a.atk === null)) return;   // щупальца без урона тоже занимают атаку
        var at = find(low, a.st);
        if (at < 0) return;
        var words = low.slice(0, at).split(/\s+/).filter(Boolean).slice(-3).reverse(), k = 0;
        for (var i = 0; i < words.length && !k; i++) k = count(words[i]);
        named.push({a: a, k: k || 1});
      });
      named.sort(function (x, y) { return y.a.d - x.a.d; });
      named.forEach(function (x) {               // «три атаки: либо мечом, либо луком» — не больше названного числа
        var k = total ? Math.min(x.k, total - got) : x.k;
        if (k <= 0) return;
        got += k;
        base += k * x.a.d;
        if (x.a.d) parts.push((k > 1 ? k + ' × ' : '') + x.a.n + ' ' + x.a.d);
      });
      if (total > got && top) {                   // «две атаки» без названий — недостающие самой сильной
        base += (total - got) * top.d;
        parts.push((total - got > 1 ? (total - got) + ' × ' : '') + top.n + ' ' + top.d);
      }
      if (!parts.length && top) { base = top.d; parts.push(top.n + ' ' + top.d); }
      how.push('Мультиатака: ' + parts.join(' + ') + ' = ' + base);
    } else if (top) {
      base = top.d;
      how.push(top.n + ': ' + top.d);
    }
    if (top && top.atk === null && top.dc !== null) src = 'dc';
    var burst = 0, bTop = null;
    bursts.forEach(function (a) { if (a.d > burst) { burst = a.d; bTop = a; } });
    var dpr = base;
    if (burst && (burst + 2 * base) / 3 > base) {
      dpr = (burst + 2 * base) / 3;
      how.push(bTop.n + ' ' + burst + ' в первом раунде, дальше по ' + base + ': (' + burst + ' + 2 × ' + base + ') / 3');
      if (bTop.atk === null && bTop.dc !== null && burst > 2 * base) src = 'dc';
    } else if (burst > base) {
      dpr = burst;
    }
    // легендарные действия: 3 за раунд (или сколько сказано), самое уронное с учётом цены
    var leg = 0, legHow = '', per = 3, pm = /(\d+)\s+легендарн\S*\s+действ/i.exec(String(allText || ''));
    if (pm) per = Math.min(5, +pm[1]) || 3;
    lines(legendary).forEach(function (l) {
      var cost = +((/(?:стоит|стоимость)\D{0,4}(\d+)/i.exec(l.n + ' ' + l.l) || [])[1] || 1),
          d = damage(l.l), what = l.n;
      if (!d) {                                    // «Дракон совершает атаку хвостом» — урон из действия «Хвост»
        var low = l.l.toLowerCase();
        acts.forEach(function (a) { if (a !== multi && a.d > d && find(low, a.st) >= 0) { d = a.d; what = l.n + ' (' + a.n + ')'; } });
      }
      var times = Math.floor(per / Math.max(1, cost)), v = d * times;
      if (v > leg) { leg = v; legHow = 'Легендарные: ' + (times > 1 ? times + ' × ' : '') + what + ' ' + d; }
    });
    if (leg) { dpr += leg; how.push(legHow); }
    return {dpr: Math.round(dpr), base: base, burst: burst, leg: leg, how: how, src: src};
  }

  var PHYS = /дробящ|колющ|рубящ/;
  var KINDS = ['огон', 'холод', 'электр', 'звук', 'кислот', 'яд', 'некрот', 'психи', 'излуч', 'силов', 'дробящ', 'колющ', 'рубящ'];
  function kinds(text) {
    var s = String(text || '').toLowerCase();
    return KINDS.filter(function (k) { return s.indexOf(k) >= 0; }).length;
  }
  function heavy(text) { return PHYS.test(String(text || '').toLowerCase()) || kinds(text) >= 3; }   // «много видов» по DMG
  // множитель хитов за сопротивления и иммунитеты по ожидаемой опасности: [сопротивления, иммунитеты]
  function mults(n) { return n <= 4 ? [2, 2] : n <= 10 ? [1.5, 2] : n <= 16 ? [1.25, 1.5] : [1, 1.25]; }

  /* m: {hp, ac, saves, res, imm, speed, traits, actions, legendary, reactions, notes}; own: свои числа Мастера
     {dpr, atk, dc, by: 'atk'|'dc', resist: true|false} (null — по оценке). */
  function estimate(m, own) {
    own = own || {};
    var hp = Math.max(0, +m.hp || 0), ac = +m.ac || 0, traits = String(m.traits || ''),
        all = [traits, m.actions, m.legendary, m.reactions, m.notes].join('\n'),
        raw = by('hp', hp), expect = Math.max(1, raw.n),
        out = {def: {}, off: {}, notes: []};
    // ---- защита ----
    var d = out.def, mm = mults(expect), auto = heavy(m.imm) ? 'imm' : heavy(m.res) ? 'res' : '';
    d.autoResist = auto;
    var useRes = own.resist == null ? !!auto : !!own.resist, kind = auto || (String(m.imm || '').trim() ? 'imm' : 'res');
    d.multIf = kind === 'imm' ? mm[1] : mm[0];
    d.mult = useRes ? d.multIf : 1;
    d.multKind = kind;
    d.useResist = useRes;
    d.canResist = !!(String(m.res || '').trim() || String(m.imm || '').trim());
    var eff = hp * d.mult, plus = [];
    var lr = /легендарное сопротивление\s*\((\d+)\s*\/\s*д/i.exec(traits);
    if (lr) { var per = expect <= 4 ? 10 : expect <= 10 ? 20 : 30; eff += +lr[1] * per; plus.push({n: +lr[1] * per, t: 'легендарное сопротивление ' + lr[1] + '/день'}); }
    var rg = /регенерац[^\n]*?восстанавливает\s+(\d+)\s+хит/i.exec(traits);
    if (rg) { eff += 3 * +rg[1]; plus.push({n: 3 * +rg[1], t: 'регенерация за 3 раунда'}); }
    d.hp = hp;
    d.effHp = Math.round(eff);
    d.hpRow = by('hp', d.effHp);
    var acPlus = 0, acHow = [];
    var saves = {};
    String(m.saves || '').replace(/(СИЛ|ЛОВ|ТЕЛ|ИНТ|МДР|ХАР)/g, function (x) { saves[x] = 1; });
    var ns = Object.keys(saves).length;
    if (ns >= 5) { acPlus += 4; acHow.push('+ 4 за ' + ns + ' спасбросков'); } else if (ns >= 3) { acPlus += 2; acHow.push('+ 2 за ' + ns + ' спасброска'); }
    if (/сопротивление магии|magic resistance/i.test(traits)) { acPlus += 2; acHow.push('+ 2 за сопротивление магии'); }
    var flies = /лета/i.test(m.speed || ''), shoots = lines(m.actions).some(function (a) { return ranged(a) && damage(a.l) > 0; });
    if (flies && shoots && expect <= 10) { acPlus += 2; acHow.push('+ 2 за полёт и дальние атаки'); }
    d.ac = ac;
    d.effAc = ac + acPlus;
    d.acHow = acHow;
    d.plusHow = plus;
    d.acShift = steps(d.effAc - d.hpRow.ac);
    d.row = ROWS[clamp(d.hpRow.i + d.acShift)];
    // ---- нападение ----
    var o = out.off, est = offense(m.actions, m.legendary, all);
    o.est = est;
    o.dpr = own.dpr == null ? est.dpr : Math.max(0, +own.dpr || 0);
    o.atkEst = atkOf(m.actions);
    o.dcEst = dcOf([m.actions, m.legendary, traits].join('\n'));
    o.atk = own.atk == null ? o.atkEst : +own.atk;
    o.dc = own.dc == null ? o.dcEst : +own.dc;
    o.by = own.by || (est.src === 'dc' && o.dc !== null ? 'dc' : o.atk !== null ? 'atk' : o.dc !== null ? 'dc' : 'atk');
    o.dmgRow = by('dmg', o.dpr);
    var have = o.by === 'dc' ? o.dc : o.atk, want = o.by === 'dc' ? o.dmgRow.dc : o.dmgRow.atk;
    o.want = want;
    o.shift = have === null || have === undefined || isNaN(have) ? 0 : steps(have - want);
    o.row = o.dpr > 0 ? ROWS[clamp(o.dmgRow.i + o.shift)] : ROWS[0];
    if (/использование заклинаний|врождённое колдовство|spellcasting/i.test(traits + '\n' + m.actions)) {
      out.notes.push('Заклинания в урон не входят: если они бьют сильнее оружия, впишите урон за раунд сами.');
    }
    out.row = nearest((d.row.n + o.row.n) / 2);
    return out;
  }

  var api = {rows: ROWS, row: row, num: num, estimate: estimate, offense: offense, damage: damage, atkOf: atkOf, dcOf: dcOf,
             lines: lines, steps: steps};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.MonCR = api;
})(this);
