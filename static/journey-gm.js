/* Дорога, окна Мастера: «Маршрут» (местность отрезков, чем идут, итог) и «День пути» (дорога, лишние часы, встреча, привал).
   Каждая правка сразу уходит на сервер (turntables/journey.py), ответ перерисовывает окно. Списки — из #journey-opts. */
(function () {
  'use strict';
  var M = window.CampMap, J = window.CMJourney, src = document.getElementById('journey-opts');
  if (!M || !J || !src) return;
  var O = JSON.parse(src.textContent), esc = M.esc, ic = M.ic;
  var dp = document.getElementById('jr-plan'), dd = document.getElementById('jr-day'), pbox = dp.querySelector('[data-jr-plan]'), dbox = dd.querySelector('[data-jr-day]');
  var field = false, crewOpen = false;            // открыты ли «На поле» и «Дела, порядок и темп»

  function send(action, f) { f = f || {}; f.action = action; return M.post(J.url, f); }
  function opt(v, t, cur) { return '<option value="' + esc(v) + '"' + (String(v) === String(cur) ? ' selected' : '') + '>' + esc(t) + '</option>'; }
  function group(list, cur) {
    return list.map(function (g) { return '<optgroup label="' + esc(g[0]) + '">' + g[1].map(function (o) { return opt(o[0], o[1], cur); }).join('') + '</optgroup>'; }).join('');
  }
  function plural(n, a, b, c) { var k = n % 10, h = n % 100; return h > 10 && h < 20 ? c : k === 1 ? a : k > 1 && k < 5 ? b : c; }
  function paint(box, html) {                     // перерисовать, не потеряв набранное и фокус
    if (box._html === html) return;
    var kept = {}, act = document.activeElement, key = act && box.contains(act) ? act.dataset.k : null;
    box.querySelectorAll('[data-k]').forEach(function (x) { if (x._typed) kept[x.dataset.k] = x.value; });
    box._html = html; box.innerHTML = html;
    Object.keys(kept).forEach(function (k) { var x = box.querySelector('[data-k="' + k + '"]'); if (x) { x.value = kept[k]; x._typed = true; } });
    if (key) { var f = box.querySelector('[data-k="' + key + '"]'); if (f) f.focus({preventScroll: true}); }
  }
  document.addEventListener('input', function (e) { if (e.target.dataset && e.target.dataset.k) e.target._typed = true; });

  /* ---------- окно «Маршрут» ---------- */
  function plan(j) {
    var legs = j.legs, t = j.total || {}, kind = j.go.split(':')[0];
    dp.querySelector('[data-jr-title]').textContent = 'Маршрут: ' + legs[legs.length - 1].label;
    var clock = !!j.now, wx = !!j.wx || O.road.weather;
    return '<div class="jr-legs"><div class="jr-legs-h" aria-hidden="true"><span></span><span>Точка</span><span>Местность до неё</span><span>Путь</span><span></span></div>' + legs.map(function (g, i) {
      return '<div class="jr-row"><i class="jr-sw" style="background:' + g.color + '"></i><input data-k="label' + i + '" data-jr-label="' + i + '" value="' + esc(g.label) + '" maxlength="60" aria-label="Точка ' + (i + 1) + '">' +
        '<select data-jr-t="' + i + '" aria-label="Местность: ' + esc(g.label) + '">' + group(O.terrains, g.t) + '</select><span class="jr-mi">' + esc(g.miles || '—') + '</span>' +
        '<button type="button" class="icon-btn" data-jr-del="' + i + '" aria-label="Убрать точку: ' + esc(g.label) + '">' + ic('u-close') + '</button>' + (g.mix ? '<small class="jr-mix">На карте: ' + esc(g.mix) + '</small>' : '') + '</div>';
    }).join('') + '</div>' +
      '<div class="jr-f">' +
      '<label class="jr-wide">Идут <select data-jr-set="go">' + group(O.goes, j.go) + '</select></label>' +
      (kind === 'own' ? '<label>Миль в час <input data-k="speed" data-jr-set="speed" inputmode="decimal" maxlength="8" value="' + esc(j.speed) + '" placeholder="8"></label>' : '') +
      '<label>Часов пути в день <input data-k="hours" type="number" min="1" max="24" data-jr-set="hours" value="' + j.hours + '"></label>' +
      '<label class="jr-long">Дорогу ищет <select data-jr-set="scout">' + opt('', 'Лучший в Выживании', j.scout) + O.people.map(function (p) { return opt(p.key, p.name, j.scout); }).join('') + '</select></label>' +
      (wx ? '<label>Климат <select data-jr-set="climate">' + (j.drawn ? opt('map', 'По карте', j.climate) : '') + O.climates.map(function (c) { return opt(c[0], c[1], j.climate); }).join('') + '</select></label>' +
        '<label>Время года <select data-jr-set="season">' + O.seasons.map(function (c) { return opt(c[0], c[1], j.season); }).join('') + '</select></label>' : '') +
      (clock ? '<label>Выйти <select data-jr-set="leave">' + opt('now', 'Сейчас, ' + j.now, j.leave) + opt('morning', 'Утром, 08:00', j.leave) + '</select></label>' : '') + '</div>' +
      '<div class="jr-checks">' + (kind === 'ride' ? '<label class="check"><input type="checkbox" data-jr-set="gallop"' + (j.gallop ? ' checked' : '') + '> Час галопа каждый день</label>' : '') +
      '<label class="check"><input type="checkbox" data-jr-set="aids"' + (j.aids ? ' checked' : '') + '> Есть карта местности: преимущество в поиске дороги</label></div>' +
      '<dl class="jr-sum"><div><dt>Путь</dt><dd>' + esc(t.miles || '—') + '</dd></div><div><dt>В дороге</dt><dd>' + esc(t.days || '—') + '</dd></div>' +
      (t.arrive ? '<div><dt>Прибытие</dt><dd>' + esc(t.arrive) + '<small>' + esc(t.time) + '</small></dd></div>' : '') + (j.wx ? '<div><dt>Первый день</dt><dd class="jr-sum-wx">' + J.wx(j.wx) + '</dd></div>' : '') +
      (j.climes && j.climes.length ? '<div class="jr-sum-cl"><dt>Климат по пути</dt><dd>' + esc(j.climes[0].charAt(0).toUpperCase() + j.climes.join(', ').slice(1)) + '</dd></div>' : '') + '</dl>' +
      (j.woes && j.woes.length ? '<p class="jr-warn">' + ic('u-warning') + '<span>По пути ' + j.woes.map(function (w) { return '<b>' + esc(w.t) + '</b>, ' + esc(w.miles); }).join('; ') + '</span></p>' : '') +
      (j.scale ? '' : '<p class="jr-warn">' + ic('u-ruler') + ' Масштаб карты не задан, поэтому мили и дни не посчитать. <button type="button" class="linkbtn" data-jr-ruler>Отмерить линейкой</button></p>') +
      '<div class="row cm-dlg-foot"><button type="button" class="linkbtn cm-danger" data-jr-drop>' + ic('u-trash') + ' Стереть маршрут</button>' +
      '<button type="button" class="btn btn-ghost" data-close-dialog>Закрыть</button><button type="button" class="btn" data-jr-leave' + (j.scale ? '' : ' disabled') + '>' + ic('u-footprints') + ' В путь</button></div>';
  }

  /* ---------- окно «День пути» ---------- */
  function row(icon, title, text, ctl, cls) {
    return '<section class="jr-ev' + (cls ? ' ' + cls : '') + '">' + ic(icon) + '<div class="jr-ev-t"><b>' + title + '</b>' + (text ? '<span>' + text + '</span>' : '') + '</div><div class="jr-ev-c">' + ctl + '</div></section>';
  }
  function num(k, label, act, ph, wide) {         // поле с числом и кнопка одной высоты, подпись над полем
    return '<form class="jr-num" data-jr-form="' + act + '"><label>' + label + ' <input data-k="' + k + '" name="n" inputmode="' + (wide ? 'text' : 'numeric') + '" maxlength="' + (wide ? 60 : 5) + '" autocomplete="off" placeholder="' + (ph || '') + '"' + (wide ? ' class="wide"' : '') + '></label><button class="btn btn-ghost">Записать</button></form>';
  }
  function people(sel, attr) {
    return '<select ' + attr + '>' + O.people.map(function (p) { return opt(p.key, p.name, sel); }).join('') + '</select>';
  }
  function navRow(j) {
    var n = j.rows.nav, base = (n.who ? esc(n.who) + ', ' : '') + 'Выживание, Сл ' + n.dc + (n.from.length ? ' <span class="jr-dim">(' + esc(n.from.join(', ')) + ')</span>' : '') + (n.aids ? ', с преимуществом' : '');
    if (n.state === 'ok') return row('u-compass', 'Дорога', base, '<span class="jr-ok">Нашли' + (n.total != null ? ': ' + n.total : '') + '</span><button type="button" class="linkbtn" data-jr-nav="">Изменить</button>');
    if (n.state === 'lost') return row('u-compass', 'Дорога', base + '<br><span class="jr-bad">Сбились' + (n.total != null ? ': ' + n.total : '') + '</span>. Это видите только вы.' + (n.lost != null ? ' Потеряно часов: <b>' + n.lost + '</b>' : ''),
      num('lost', 'Часов потеряно, 1к6', 'lost', n.lost != null ? n.lost : '') + '<button type="button" class="linkbtn" data-jr-nav="">Изменить</button>', 'hot');
    if (n.state === 'ask') return row('u-compass', 'Дорога', base + '<br>Ждём бросок от игрока', (n.url ? die(n.url, 'nav', n.aids ? 'Лучшая к20' : 'К20') : '') + '<button type="button" class="linkbtn" data-jr-nav="">Отменить</button>');
    var who = O.people.filter(function (p) { return p.name === n.who; })[0];
    return row('u-compass', 'Дорога', base, '<label class="jr-lb">Ищет ' + people(who ? who.key : '', 'data-jr-scout') + '</label><button type="button" class="btn btn-ghost jr-do" data-jr-act="nav">' + ic('u-dice') + ' Бросок</button>' +
      '<span class="jr-alt">без броска: <button type="button" class="linkbtn" data-jr-nav="ok">нашли</button> <button type="button" class="linkbtn" data-jr-nav="lost">сбились</button></span>', 'hot');
  }
  function die(url, k, label) {                   // Мастер вписывает кость за того, у кого нет игрока под рукой
    return '<form class="jr-num" data-jr-die="' + esc(url) + '"><label>' + label + ' <input data-k="die-' + k + '" name="n" inputmode="numeric" maxlength="2" autocomplete="off"></label><button class="btn btn-ghost">Записать</button></form>';
  }
  function marchRow(j) {
    var m = j.rows.march, saves = 'Спасбросок Телосложения: ' + m.saves.map(function (s) { return s.hour + '-й час Сл ' + s.dc; }).join(', ');
    var html = row('u-hourglass', 'Идут дольше ' + esc(m.usual), saves + '<br>Провал: истощение +1, встанет само', m.asked ? '<button type="button" class="linkbtn" data-jr-act="march">Спросить заново</button>' :
      '<button type="button" class="btn btn-ghost jr-do" data-jr-act="march">' + ic('u-dice') + ' Бросок всем</button>', m.asked ? '' : 'hot');
    if (!m.asked) return html;
    return html + '<ul class="jr-saves">' + m.heroes.map(function (h) {
      return '<li><b>' + esc(h.name) + '</b>' + h.rolls.map(function (r) {
        return r.url ? '<form data-jr-die="' + esc(r.url) + '"><label>' + r.hour + '-й час <input data-k="' + esc(h.name) + r.hour + '" name="n" inputmode="numeric" maxlength="2" autocomplete="off" placeholder="к20"></label></form>' :
          '<span class="' + (r.ok ? 'jr-ok' : 'jr-bad') + '">' + r.hour + '-й час: ' + r.total + (r.ok ? '' : ', истощение') + '</span>';
      }).join('') + '</li>';
    }).join('') + '</ul>';
  }
  function meetRow(j) {
    var m = j.rows.meet, next = m.next.length ? '. На следующие дни: ' + m.next.join(', ') : '';
    var again = '<button type="button" class="linkbtn" data-jr-act="meet">Бросить заново</button>';
    if (m.n == null) return row('u-combat', 'Встреча', 'К20: от ' + m.from + ' кто-то встретится. Можно вписать броски на несколько дней вперёд', num('meet', 'К20', 'meet', '12 4 19', true));
    if (!m.hit) return row('u-combat', 'Встречи нет', 'Выпало ' + m.n + ', встреча от ' + m.from + next, again);
    var far = m.dist != null ? '<b>' + m.dist + ' фт.</b> между сторонами' : m.seen ? 'расстояние по видимости' : esc(m.dice) + ' между сторонами';
    var who = m.notice.rows.map(function (r) { return esc(r.row.toLowerCase()) + ' ' + esc(r.who) + ' ' + r.pp; }).join(', ');
    var text = 'Выпало ' + m.n + ' · ' + esc(m.land) + ' · ' + far + next + '<br>' + (who ? 'Пассивное Восприятие: ' + who + (m.notice.fast ? ' (быстрый темп −' + m.notice.fast + ')' : '') : 'За опасностью никто не следит') +
      (m.notice.busy.length ? '<br><span class="jr-dim">Не следят: ' + m.notice.busy.map(esc).join(', ') + '</span>' : '');
    var html = row('u-combat', 'Встреча', text, num('dist', m.seen ? 'Футов' : 'Сумма ' + esc(m.dice.split(' ')[0]), 'dist') +
      '<div class="jr-btns"><button type="button" class="btn btn-ghost" data-rtable="cat:Встречи" data-cid="' + O.cid + '">' + ic('u-dice') + ' По таблице</button>' +
      j.woes.map(function (w) { return '<button type="button" class="btn btn-ghost" data-rtable="woe-' + w.k + '" data-cid="' + O.cid + '">' + ic('u-dice') + ' ' + esc(w.t) + '</button>'; }).join('') +
      (m.field ? '<a class="btn btn-ghost jr-do" href="' + esc(m.field.url) + '">' + ic('u-grid') + ' Открыть поле</a>' : '<a class="btn btn-ghost jr-do" href="' + esc(m.build) + '">' + ic('u-grid') + ' Построить поле</a><button type="button" class="btn btn-ghost" data-jr-field aria-expanded="' + field + '">Другое поле…</button>') + '</div>' + again, 'hot wide');
    if (field && !m.field) html += '<form class="jr-field" data-jr-form="field"><label>Поле <select name="field">' + opt('', 'Новое пустое: ' + m.land, '') + m.fields.map(function (f) { return opt(f.id, f.title, ''); }).join('') + '</select></label>' +
      '<label>Кто встретился <select name="group">' + opt('', m.groups.length ? 'Поставлю сам' : 'Наборов существ ещё нет', '') + m.groups.map(function (g) { return opt(g.id, g.title, ''); }).join('') + '</select></label>' +
      '<button class="btn btn-ghost jr-do">Поставить отряд</button></form>';
    return html;
  }
  function foodRow(j) {                          // ужин, вода и кто ищет еду (turntables/food.py)
    var f = j.rows.food, asked = f.hunt.length && f.hunt.every(function (h) { return h.state; });
    var text = (f.place ? esc(f.place) + '. ' : '') + (f.wet ? (f.water ? 'Вода рядом есть' : '<span class="jr-bad">Воды рядом нет</span>') : '');
    if (f.hunt.length && !asked) text += (text ? '<br>' : '') + 'Еду ищут: ' + f.hunt.map(function (h) { return esc(h.name); }).join(', ') + '. Выживание, Сл ' + f.dc;
    var html = row('u-food', f.text ? 'Ужин: ' + esc(f.text) : 'Еда и вода', text, (f.hunt.length && !asked ? '<button type="button" class="btn btn-ghost jr-do" data-jr-act="forage">' + ic('u-dice') + ' Бросок</button>' : '') +
      '<a class="btn btn-ghost" href="' + esc(O.party) + (f.due ? '#aff-strips' : '#food') + '">' + (f.due ? 'Решить' : 'Котёл') + '</a>', f.miss || f.due ? 'hot' : '');
    if (!asked) return html;
    return html + '<ul class="jr-saves">' + f.hunt.map(function (h) {
      return '<li><b>' + esc(h.name) + '</b>' + (h.state === 'ask' ? '<form data-jr-die="' + esc(h.url) + '"><label>Выживание <input data-k="hunt' + esc(h.key) + '" name="n" inputmode="numeric" maxlength="2" autocomplete="off" placeholder="к20"></label></form>' :
        h.state === 'none' ? '<span class="jr-bad">Ничего: ' + h.total + '</span>' : h.took ? '<span class="jr-ok">Еды ' + h.took.food + ', воды ' + esc(h.took.water) + '</span>' :
        '<form class="jr-hunt" data-jr-form="hunted" data-key="' + esc(h.key) + '"><span class="jr-ok">Нашли: ' + h.total + '</span><label>Еда, 1к6 <input data-k="hf' + esc(h.key) + '" name="n" inputmode="numeric" maxlength="1" autocomplete="off"></label>' +
        '<label>Вода, 1к6 <input data-k="hw' + esc(h.key) + '" name="w" inputmode="numeric" maxlength="1" autocomplete="off"></label><button class="btn btn-ghost">Записать</button></form>') + '</li>';
    }).join('') + '</ul>';
  }
  var NIGHT = {'': 'Долгий отдых, 8 часов', open: 'Долгий отдых идёт', closed: 'Ночь прошла спокойно', broken: 'Отдых сорван'};
  function dayHtml(j) {
    var wx = j.wx, rows = j.rows, skies = O.skies.slice();
    if (wx && !skies.some(function (s) { return s[0] === wx.kind; })) skies.splice(1, 0, [wx.kind, 'Облачно']);
    return '<div class="jr-day-h"><h2 id="jr-day-t">' + ic(wx ? wx.icon : 'u-sun') + ' День ' + j.day + ' из ' + j.days + '</h2><span>' + (j.start || j.leg ? esc(j.leg ? j.legs[j.leg - 1].label : j.start) + ' → ' : '') + '<b>' + esc(j.to) + '</b> · ' + esc([j.terrain].concat(j.woes.map(function (w) { return w.t; })).join(', ').toLowerCase()) + '</span>' +
      '<button type="button" class="icon-btn" data-close-dialog aria-label="Закрыть">' + ic('u-close') + '</button></div>' +
      (j.why.length ? '<p class="jr-why">' + j.why.map(function (w) { return '<span>' + esc(w) + '</span>'; }).join('') + '</p>' : '') +
      (wx ? row(wx.icon, 'Погода: ' + esc(wx.text), esc(wx.short.charAt(0).toUpperCase() + wx.short.slice(1)) + (wx.rules.length ? ' <span class="help-wrap"><button type="button" class="help-q" aria-label="Правила погоды" aria-expanded="false">?</button><span class="help-pop" role="note" hidden>' + wx.rules.map(esc).join('<br>') + '</span></span>' : ''), '<label class="jr-lb">Небо <select data-jr-sky>' + skies.map(function (s) { return opt(s[0], s[1], wx.kind); }).join('') + '</select></label>' +
        '<label class="jr-lb">Климат <select data-jr-clime>' + (wx.drawn ? opt('map', 'По карте: ' + wx.clime.toLowerCase(), wx.climate) : '') + O.climates.map(function (c) { return opt(c[0], c[1], wx.climate); }).join('') + '</select></label>' +
        '<label class="check"><input type="checkbox" data-jr-slow' + (wx.slow ? ' checked' : '') + '> Идут вдвое медленнее</label>', wx.hard && !wx.slow ? 'hard' : '') : '') +
      (rows.nav ? navRow(j) : '') + (rows.march ? marchRow(j) : '') + meetRow(j) + (rows.food ? foodRow(j) : '') +
      row('u-rest-long', 'Привал', NIGHT[rows.camp.state] + (rows.camp.state === '' && rows.camp.auto ? '. Спокойную ночь сайт проведёт сам' : ''), rows.camp.state === 'open' ? '<a class="btn btn-ghost" href="' + esc(rows.camp.url.split('#')[0]) + '">К отдыху</a>' :
        rows.camp.state === '' ? '<button type="button" class="btn btn-ghost" data-jr-act="camp">Встать лагерем</button>' : '') +
      '<details class="jr-more" data-jr-crew' + (crewOpen ? ' open' : '') + '><summary>Дела, порядок и темп</summary><div class="jr-f"><label class="jr-wide">Идут <select data-jr-go>' + group(O.goes.filter(function (g) { return g[0] !== 'Другое'; }), j.key) + '</select></label>' +
      '<label>Часов пути в день <input data-k="dhours" type="number" min="1" max="24" data-jr-hours value="' + j.hours + '"></label></div>' + (j.crew ? J.crew(j.crew) : '') + '</details>' +
      '<div class="jr-foot"><div class="jr-foot-t"><span>Пройдено ' + esc(j.walked) + ' из ' + esc(j.all) + '</span>' + J.bar(j) + '<span class="jr-links">' + (j.undo ? '<button type="button" class="linkbtn" data-jr-undo>' + ic('u-undo') + ' Вернуть прошлый день</button>' : '') +
      '<button type="button" class="linkbtn cm-danger" data-jr-stop>Свернуть с маршрута</button></span></div>' +
      '<button type="button" class="btn btn-ghost" data-jr-act="run">До события</button><button type="button" class="btn" data-jr-act="next">Следующий день</button></div>';
  }

  function draw(j) {
    if (dp.open) { if (j && j.status === 'plan') paint(pbox, plan(j)); else dp.close(); }
    if (dd.open) { if (j && j.status === 'road') paint(dbox, dayHtml(j)); else dd.close(); }
  }
  function open(kind) {
    var j = M.data().journey; if (!j || j.status !== (kind === 'day' ? 'road' : 'plan')) return;
    var d = kind === 'day' ? dd : dp; field = false;
    if (!d.open) d.showModal();
    (kind === 'day' ? dbox : pbox)._html = null; draw(j);
  }
  window.CMJourneyGM = {draw: draw, open: open};

  /* ---------- нажатия ---------- */
  function refresh() { return fetch(JSON.parse(M.wrap.dataset.urls).data, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); }).then(M.set); }
  var busy = false;
  function act(name) {
    if (busy) return; busy = true;
    var f = name === 'meet' ? {n: ''} : null, goal = (M.data().journey || {}).goal;
    send(name, f).then(function (r) {
      if (!r) return;
      if (name === 'camp' && r.url) { location.href = r.url; return; }
      if (r.done) { dd.close(); if (window.Toast) Toast.ok('Отряд дошёл: ' + goal); if (window.FX && FX.sig) FX.sig('steps'); }
      if (name === 'nav' && window.Toast) Toast.ok('Бросок ушёл игроку.');
      if (name === 'forage' && window.Toast) Toast.ok('Бросок ушёл тем, кто ищет еду.');
      if (name === 'march' && window.Toast) Toast.ok('Бросок ушёл всем героям.');
      if (name === 'next' || name === 'run') dd.scrollTop = 0;
    }).then(function () { busy = false; }, function () { busy = false; });
  }
  document.addEventListener('click', function (e) {
    var t = e.target, b;
    if ((b = t.closest('[data-jr-open]'))) return open(b.dataset.jrOpen);
    if ((b = t.closest('[data-jr-act]'))) return act(b.dataset.jrAct);
    if ((b = t.closest('[data-jr-nav]'))) return void send('nav-set', {v: b.dataset.jrNav});
    if ((b = t.closest('[data-jr-del]'))) return void send('leg', {i: b.dataset.jrDel, drop: '1'});
    if (t.closest('[data-jr-field]')) { field = !field; draw(M.data().journey); return; }
    if (t.closest('[data-jr-ruler]')) { dp.close(); var r = document.querySelector('[data-cm-ruler]'); if (r) r.click(); return; }
    if (t.closest('[data-jr-drop]')) return void window.sure('Стереть маршрут?', 'Стереть').then(function (ok) { if (ok) send('drop'); });
    if (t.closest('[data-jr-stop]')) return void window.sure('Закончить этот маршрут? Отряд останется там, где он сейчас.', 'Свернуть').then(function (ok) { if (ok) send('stop'); });
    if (t.closest('[data-jr-undo]')) {
      var fd = new FormData(); fd.set('csrf_token', M.wrap.dataset.csrf);
      return void fetch(O.undo, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}}).then(refresh);
    }
    if (t.closest('[data-jr-leave]')) send('leave').then(function (r) { if (r) { M.setMode('view'); open('day'); if (window.FX && FX.sig) FX.sig('steps'); } });
  });
  document.addEventListener('change', function (e) {
    var x = e.target, d = x.dataset || {}, f = {};
    x._typed = false;
    if (d.jrSet) { f[d.jrSet] = x.type === 'checkbox' ? (x.checked ? '1' : '0') : x.value; send('set', f); }
    else if (d.jrT) send('leg', {i: d.jrT, t: x.value});
    else if (d.jrLabel) send('leg', {i: d.jrLabel, label: x.value});
    else if ('jrScout' in d) send('scout', {key: x.value});
    else if ('jrSky' in d) send('sky', {kind: x.value});
    else if ('jrClime' in d) send('climate', {v: x.value});
    else if ('jrSlow' in d) send('slow', {on: x.checked ? '1' : '0'});
    else if ('jrHours' in d) send('hours', {n: x.value});
    else if ('jrGo' in d) send('go', {go: x.value});
  });
  document.addEventListener('submit', function (e) {
    var f = e.target, k = f.dataset && f.dataset.jrForm, url = f.dataset && f.dataset.jrDie, n = f.elements.n;
    if (!k && !url) return;
    e.preventDefault();
    if (n) n._typed = false;
    if (url) return void M.post(url, {die1: n.value, mode: ''}).then(function (r) { if (r) refresh(); });
    if (k === 'field') return void send('field', {field: f.elements.field.value, group: f.elements.group.value}).then(function (r) { if (r && r.url) location.href = r.url; });
    if (k === 'hunted') return void send(k, {key: f.dataset.key, n: n.value, w: f.elements.w.value});
    send(k, {n: n.value});
  });
  dbox.addEventListener('toggle', function (e) { if (e.target.matches('[data-jr-crew]')) crewOpen = e.target.open; }, true);
  if (location.hash === '#day') open('day');
})();
