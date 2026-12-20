/* Своя строка колдовства в форме своего врага: что сайт узнал в «Особенностях» (turntables/monster_spells.py, POST
   /bestiary/spells-check). Узнанные заклинания будут у врага в бою во вкладке «Заклинание»: ячейки по кругам, «N/день»,
   заговоры; Сл и бонус атаки — из строки. Названия, которых нет в справочнике, подсвечены — с подсказкой похожего.
   «+ заклинание»: поиск по справочнику (список — bestiary.form_hints, выпадающий список — static/suggest.js); выбранное
   встаёт в свою группу строки: «Ячейки» — в «Использование заклинаний», в круг заклинания («N уровень (k ячеек)»,
   ячейки — как у полного заклинателя его уровня), заговор — в «Заговоры (неограниченно)»; «Неограниченно» и «N/день» —
   во «Врождённое колдовство». Нет строки — она дописывается по характеристикам (window.MonForm.castHead, mon-form.js).
   Отдельно от static/mon-form.js: калькулятор опасности считает на странице и сервер не спрашивает. */
(function () {
  'use strict';
  var form = document.querySelector('form.mon-form'), F = form && form.elements;
  if (!form || !F.traits) return;
  // какие заклинания сайт узнал в «Особенностях» (turntables/monster_spells.py): они будут в бою во вкладке «Заклинание»
  var spBox = document.getElementById('mon-spells'), spTimer = 0;
  function spellsCheck() {
    if (!spBox) return;
    var fd = new FormData();
    fd.append('csrf_token', form.querySelector('input[name=csrf_token]').value);
    fd.append('traits', F.traits.value);
    fetch(spBox.dataset.url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json(); }).then(showSpells).catch(function () {});
  }
  function showSpells(j) {
    spBox.innerHTML = '';
    spBox.hidden = !j || !(j.spells || []).length && !(j.unknown || []).length;
    if (spBox.hidden) return;
    var groups = {}, order = [];
    (j.spells || []).forEach(function (s) {
      var g = s.use === 'day' ? s.per_day + '/день' : s.use === 'slot' ? s.level + ' круг (' + (j.slots[s.level] || 0) + ' яч.)' : s.level ? 'неограниченно' : 'заговоры';
      if (!groups[g]) { groups[g] = []; order.push(g); }
      groups[g].push(s.name.toLowerCase());
    });
    var p = document.createElement('p'); p.className = 'muted small';
    var b = document.createElement('b'); b.textContent = 'В бою во вкладке «Заклинание»: ';
    p.appendChild(b);
    p.appendChild(document.createTextNode(order.map(function (g) { return g + ': ' + groups[g].join(', '); }).join(' · ') +
      (j.dc || j.attack ? ' · Сл ' + (j.dc || '?') + ', атака ' + (j.attack || '?') + '.' : '.')));
    spBox.appendChild(p);
    var warn = [];
    if ((j.spells || []).length && !j.dc && !j.attack) warn.push('Сл и бонус атаки не найдены: впишите «(Сл спасброска от заклинания 13, +5 к попаданию атаками заклинаниями)».');
    if ((j.unknown || []).length) warn.push('Нет в справочнике: ' + j.unknown.map(function (u) { return '«' + u.name + '»' + (u.maybe ? ' — может, «' + u.maybe + '»?' : ''); }).join('; ').replace(/([^?])$/, '$1.'));
    warn.forEach(function (t) { var w = document.createElement('p'); w.className = 'warn-text small'; w.textContent = t; spBox.appendChild(w); });
  }
  if (F.traits) {
    F.traits.addEventListener('input', function () { clearTimeout(spTimer); spTimer = setTimeout(spellsCheck, 500); });
    if (/колдовств|заклинани/i.test(F.traits.value)) spellsCheck();
  }

  // ---------- «+ заклинание» ----------
  var toggle = form.querySelector('.mon-sp-toggle'), panel = document.getElementById('mon-sp-panel');
  if (!toggle || !panel) return;
  var q = panel.querySelector('.mon-sp-input'), status = panel.querySelector('.mon-sp-status'), modeBox = panel.querySelector('.mon-sp-mode'),
      mode = 'slot', touched = false, hint = status.textContent, LIST = null;
  // ячейки полного заклинателя по уровню (1–20): «N уровень (k ячеек)» для нового круга
  var SLOTS = [null, [2], [3], [4, 2], [4, 3], [4, 3, 2], [4, 3, 3], [4, 3, 3, 1], [4, 3, 3, 2], [4, 3, 3, 3, 1], [4, 3, 3, 3, 2],
    [4, 3, 3, 3, 2, 1], [4, 3, 3, 3, 2, 1], [4, 3, 3, 3, 2, 1, 1], [4, 3, 3, 3, 2, 1, 1], [4, 3, 3, 3, 2, 1, 1, 1],
    [4, 3, 3, 3, 2, 1, 1, 1], [4, 3, 3, 3, 2, 1, 1, 1, 1], [4, 3, 3, 3, 3, 1, 1, 1, 1], [4, 3, 3, 3, 3, 2, 1, 1, 1], [4, 3, 3, 3, 3, 2, 2, 1, 1]];
  var HEAD = {slot: /^\s*Использование заклинаний/i, inn: /^\s*Врожд[её]нное колдовство/i};
  // метка группы и список после неё: «Заговоры (неограниченно):», «3 уровень (3 ячейки):», «1/день каждое:», «Неограниченно:»
  var GRP = /(Заговоры\s*\([^)]*\))\s*:|(?<=^|[\s;.])([1-9])\s*(?:-?(?:й|го|ый)\s*)?(?:уровень|уровня|круг|круга)\s*\((\d+)\s*яче[^)]*\)\s*:|(?<=^|[\s;.])([1-9])\s*(?:\/\s*день|раза? в день)(\s+кажд[а-яё]*)?\s*:|(?<=^|[\s;.])(неограниченно|по желанию)\s*:/gi;

  function low(t) { return String(t || '').toLowerCase().replace(/ё/g, 'е'); }
  function bare(t) { return low(t).replace(/\[[^\]]*\]|\([^)]*\)|\*/g, ' ').replace(/\s+/g, ' ').replace(/^[\s.:;]+|[\s.:;]+$/g, ''); }
  function cells(n) { var d = n % 10, h = n % 100; return d === 1 && h !== 11 ? 'ячейка' : d >= 2 && d <= 4 && (h < 12 || h > 14) ? 'ячейки' : 'ячеек'; }
  function rank(key) { return key === 'c' || key === 'w' ? 0 : key[0] === 's' ? +key.slice(1) : 10 - +key.slice(1); }
  function groups(line) {
    var out = [], m, re = new RegExp(GRP.source, 'gi');
    while ((m = re.exec(line))) {
      var g = {at: m.index, start: re.lastIndex, key: m[1] ? 'c' : m[2] ? 's' + m[2] : m[4] ? 'd' + m[4] : 'w', each: !!m[5]};
      var e = line.slice(g.start).search(/[;.\n]/);
      g.end = e < 0 ? line.length : g.start + e;
      g.items = line.slice(g.start, g.end).split(',').map(bare).filter(Boolean);
      out.push(g);
    }
    return out;
  }
  function list() {
    if (!LIST) { try { LIST = JSON.parse(document.getElementById('mon-suggest').textContent).spell || []; } catch (e) { LIST = []; } }
    return LIST;
  }
  function say(text, done) { status.textContent = text; status.classList.toggle('done', !!done); }

  // заклинание (пункт списка: {v, a, lv}) — в свою группу строки колдовства
  function add(sp) {
    var lines = F.traits.value.split('\n'), names = [sp.v].concat(sp.a || []).map(bare), kind = mode === 'slot' ? 'slot' : 'inn';
    var dup = lines.some(function (l) {
      return (HEAD.slot.test(l) || HEAD.inn.test(l)) && groups(l).some(function (g) { return g.items.some(function (it) { return names.indexOf(it) >= 0; }); });
    });
    if (dup) { say('«' + sp.v + '» уже есть в списке.'); return; }
    var idx = -1, made = '';
    lines.forEach(function (l, i) { if (idx < 0 && HEAD[kind].test(l)) idx = i; });
    if (idx < 0) {                                       // строки колдовства ещё нет — по характеристикам существа
      while (lines.length && !lines[lines.length - 1].trim()) lines.pop();
      lines.push(window.MonForm ? window.MonForm.castHead(kind === 'slot' ? 'spells' : 'innate') :
        (kind === 'slot' ? 'Использование заклинаний: Существо является заклинателем 5-го уровня.' : 'Врождённое колдовство:'));
      idx = lines.length - 1;
      made = kind === 'slot' ? 'Использование заклинаний' : 'Врождённое колдовство';
    }
    var line = lines[idx], gs = groups(line), name = sp.v.toLowerCase(), more = '';
    var key = kind === 'slot' ? (sp.lv ? 's' + sp.lv : 'c') : mode === 'will' ? 'w' : 'd' + mode.slice(1);
    var g = gs.filter(function (x) { return x.key === key; })[0], where;
    if (g) {                                             // группа есть — в конец её списка
      var head = line.slice(0, g.end).replace(/\s+$/, '');
      line = head + (g.items.length ? ', ' : /:$/.test(head) ? ' ' : '') + name + line.slice(g.end);
      if (key[0] === 'd' && !g.each && g.items.length) {          // «1/день: a» → «1/день каждое: a, b»
        var lab = line.slice(g.at, g.start).replace(/(\/\s*день|раза? в день)/i, '$1 каждое');
        line = line.slice(0, g.at) + lab + line.slice(g.start);
      }
      where = line.slice(g.at).match(/^[^:]*/)[0];
    } else {                                             // новая группа — по порядку кругов
      var lvl = +((/заклинателем\s+(\d+)/i.exec(line) || [])[1] || 0), table = SLOTS[Math.min(20, lvl)] || null;
      if (key[0] === 's') {
        var n = table && table[sp.lv - 1] || 1;
        where = sp.lv + ' уровень (' + n + ' ' + cells(n) + ')';
        if (table && sp.lv > table.length) more = ' У заклинателя ' + lvl + '-го уровня ячеек ' + sp.lv + ' круга по правилам нет — поправьте уровень или число ячеек.';
      } else {
        where = key === 'c' ? 'Заговоры (неограниченно)' : key === 'w' ? 'Неограниченно' : key.slice(1) + '/день';
      }
      var part = where + ': ' + name, next = gs.filter(function (x) { return rank(x.key) > rank(key); })[0];
      if (next) line = line.slice(0, next.at) + part + '; ' + line.slice(next.at);
      else if (gs.length) {
        var last = gs[gs.length - 1];
        line = line.slice(0, last.end).replace(/\s+$/, '') + '; ' + part + line.slice(last.end);
      } else {
        line = line.replace(/\s+$/, '');
        line += (/[.:]$/.test(line) ? ' ' : '. ') + part + '.';
      }
    }
    lines[idx] = line;
    F.traits.value = lines.join('\n');
    F.traits.dispatchEvent(new Event('input', {bubbles: true}));
    say('«' + sp.v + '» → ' + where + '.' + (made ? ' Строка «' + made + '» дописана по характеристикам существа.' : '') + more, true);
  }
  // Enter без выбора из списка: точное название (по-русски, по-английски), иначе первое, что начинается с введённого
  function best(text) {
    var t = bare(text), L = list(), hit = null;
    [function (n) { return n === t; }, function (n) { return n.indexOf(t) === 0; }, function (n) { return n.indexOf(t) >= 0; }].some(function (ok) {
      hit = L.filter(function (o) { return [o.v].concat(o.a || []).some(function (n) { return ok(bare(n)); }); })[0] || null;
      return hit;
    });
    return t ? hit : null;
  }

  function setMode(m) {
    mode = m;
    modeBox.querySelectorAll('button').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.mode === m ? 'true' : 'false'); });
  }
  modeBox.addEventListener('click', function (e) {
    var b = e.target.closest('button[data-mode]');
    if (!b) return;
    touched = true;
    setMode(b.dataset.mode);
    q.focus();
  });
  function open(on) {
    panel.hidden = !on;
    toggle.setAttribute('aria-expanded', on ? 'true' : 'false');
    if (!on) return;
    if (!touched) {                                      // есть только «Врождённое колдовство» — сразу «1/день»
      var t = F.traits.value.split('\n');
      setMode(!t.some(function (l) { return HEAD.slot.test(l); }) && t.some(function (l) { return HEAD.inn.test(l); }) ? 'd1' : 'slot');
    }
    say(hint);
    q.focus({preventScroll: true});
    var bar = form.querySelector('.charwin-actions'), low = Math.min(window.innerHeight, bar ? bar.getBoundingClientRect().top : Infinity),
        r = panel.getBoundingClientRect();
    if (r.bottom > low - 8) window.scrollBy(0, Math.min(r.bottom - low + 16, r.top - 72));   // панель — не под липкой «Сохранить»
  }
  toggle.addEventListener('click', function () { open(panel.hidden); });
  q.addEventListener('suggest-pick', function (e) {
    if (!e.detail || e.detail.lv == null) return;
    add(e.detail);
    q.value = '';
  });
  q.addEventListener('keydown', function (e) {
    if (e.key === 'Enter') {
      e.preventDefault();                                // не отправлять форму; выбор из списка делает suggest.js
      var v = q.value;
      setTimeout(function () {
        if (!q.value.trim() || q.value !== v) return;
        var o = best(v);
        if (o) { add(o); q.value = ''; } else say('Нет в справочнике: «' + v.trim() + '».');
      }, 0);
    } else if (e.key === 'Escape' && !q.value) {
      e.preventDefault();
      open(false);
      toggle.focus();
    }
  });
})();
